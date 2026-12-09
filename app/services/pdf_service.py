"""Professional A4 Arabic PDF document engine (ReportLab).

Renders a polished, RTL-aware financial notice/invoice using:
  * ReportLab canvas (exact A4 control)
  * arabic_reshaper + python-bidi for connected, correctly ordered Arabic
  * the bundled Amiri font for Arabic typography
  * a Windows system font fallback for the shekel glyph (U+20AA)

This module only *renders* PDFs. Persistence/DB bookkeeping lives in
``document_service``.
"""
from __future__ import annotations

import os
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
from typing import List, Optional, Sequence, Tuple

from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas

from app.core import pricing
from app.core.config import PATHS
from app.services.pricing_service import format_amount
from app.services.settings_service import settings_service
from app.utils.arabic import amount_to_arabic_words, shape

PAGE_W, PAGE_H = A4  # 595.2756 x 841.8898

# Palette -------------------------------------------------------------------
NAVY = "#14263B"
ACCENT = "#1E6FD9"
ACCENT_DARK = "#0F4C9A"
MUTED = "#5B6B80"
LINE = "#DCE3EC"
LIGHT = "#F5F8FC"
TINT = "#E9F1FC"
WHITE = "#FFFFFF"
INK = "#1B2733"
SUCCESS_TINT = "#EAF7EF"

FONT_REGULAR = "Amiri"
FONT_BOLD = "Amiri-Bold"
FALLBACK_REGULAR = "SysFallback"
FALLBACK_BOLD = "SysFallback-Bold"

SHEKEL = "\u20aa"

_fonts_registered = False
_has_fallback = False


def _find_system_font(names: Sequence[str]) -> Optional[Path]:
    windir = os.environ.get("WINDIR", r"C:\Windows")
    candidates = [Path(windir) / "Fonts"]
    candidates += [Path.home() / "AppData/Local/Microsoft/Windows/Fonts"]
    for base in candidates:
        for name in names:
            p = base / name
            if p.exists():
                return p
    return None


def register_fonts() -> None:
    """Register Amiri (bundled) plus an optional system fallback for ₪."""
    global _fonts_registered, _has_fallback
    if _fonts_registered:
        return

    regular = PATHS.fonts_dir / "Amiri-Regular.ttf"
    bold = PATHS.fonts_dir / "Amiri-Bold.ttf"
    if not regular.exists():
        raise FileNotFoundError(f"Arabic font missing: {regular}")
    pdfmetrics.registerFont(TTFont(FONT_REGULAR, str(regular)))
    if bold.exists():
        pdfmetrics.registerFont(TTFont(FONT_BOLD, str(bold)))
    else:  # pragma: no cover - fallback
        pdfmetrics.registerFont(TTFont(FONT_BOLD, str(regular)))

    fallback_reg = _find_system_font(["arial.ttf", "tahoma.ttf", "segoeui.ttf", "calibri.ttf"])
    fallback_bold = _find_system_font(
        ["arialbd.ttf", "tahomabd.ttf", "segoeuib.ttf", "calibrib.ttf"]
    )
    if fallback_reg is not None:
        pdfmetrics.registerFont(TTFont(FALLBACK_REGULAR, str(fallback_reg)))
        pdfmetrics.registerFont(
            TTFont(FALLBACK_BOLD, str(fallback_bold or fallback_reg))
        )
        _has_fallback = True

    _fonts_registered = True


def _font_for(display_text: str, base_font: str) -> str:
    """Pick the fallback font when the text needs a glyph Amiri lacks (₪)."""
    if _has_fallback and SHEKEL in display_text:
        if base_font in (FONT_BOLD, FALLBACK_BOLD):
            return FALLBACK_BOLD
        return FALLBACK_REGULAR
    return base_font


@dataclass
class DocumentData:
    document_number: str
    registration_date: date
    generated_at: datetime
    subscriber_name: str
    subscription_type_label: str
    duration_label: str
    requesting_person: str
    distributor_name: str
    documentation_type_label: str
    price: Decimal
    notes: str = ""
    company: Optional[dict] = None
    logo_path: Optional[str] = None
    footer_text: str = ""
    signature_label: str = "توقيع قسم المالية"
    document_title: str = "إشعار تسجيل اشتراك"

    @property
    def price_display(self) -> str:
        return f"{format_amount(self.price)} {SHEKEL}"

    @property
    def price_words(self) -> str:
        return amount_to_arabic_words(float(self.price))

    @property
    def registration_date_str(self) -> str:
        return self.registration_date.strftime("%Y-%m-%d")

    @property
    def generated_at_str(self) -> str:
        return self.generated_at.strftime("%Y-%m-%d %H:%M")


class PdfService:
    MARGIN_X = 44
    TOP_BAR = 7

    def __init__(self) -> None:
        register_fonts()
        self.left = self.MARGIN_X
        self.right = PAGE_W - self.MARGIN_X
        self.content_w = self.right - self.left

    # -- low level text -----------------------------------------------------
    def _baseline(self, top: float, size: float) -> float:
        return PAGE_H - top - size

    def _text(
        self,
        c: canvas.Canvas,
        text: str,
        x: float,
        top: float,
        size: float,
        font: str = FONT_REGULAR,
        color: str = INK,
        align: str = "right",
    ) -> None:
        if text is None:
            text = ""
        disp = shape(str(text))
        f = _font_for(disp, font)
        c.setFont(f, size)
        c.setFillColor(HexColor(color))
        y = self._baseline(top, size)
        if align == "right":
            c.drawRightString(x, y, disp)
        elif align == "center":
            c.drawCentredString(x, y, disp)
        else:
            c.drawString(x, y, disp)

    def _wrap(self, text: str, font: str, size: float, max_w: float) -> List[str]:
        text = str(text or "").strip()
        if not text:
            return [""]
        words = text.split()
        lines: List[str] = []
        current = ""
        for word in words:
            trial = f"{current} {word}".strip()
            disp = shape(trial)
            width = pdfmetrics.stringWidth(disp, _font_for(disp, font), size)
            if width <= max_w or not current:
                if width > max_w and not current:
                    # Hard-break an over-long single token.
                    chunk = ""
                    for ch in word:
                        test = chunk + ch
                        w2 = pdfmetrics.stringWidth(
                            shape(test), _font_for(shape(test), font), size
                        )
                        if w2 > max_w and chunk:
                            lines.append(chunk)
                            chunk = ch
                        else:
                            chunk = test
                    current = chunk
                else:
                    current = trial
            else:
                lines.append(current)
                current = word
        if current:
            lines.append(current)
        return lines or [""]

    def _paragraph(
        self,
        c: canvas.Canvas,
        text: str,
        x_right: float,
        top: float,
        max_w: float,
        size: float = 10.5,
        font: str = FONT_REGULAR,
        color: str = INK,
        leading: float = 15,
        align: str = "right",
    ) -> float:
        for line in self._wrap(text, font, size, max_w):
            self._text(c, line, x_right, top, size, font, color, align)
            top += leading
        return top

    # -- blocks -------------------------------------------------------------
    def _measure(self, text: str, font: str, size: float) -> float:
        disp = shape(str(text or ""))
        return pdfmetrics.stringWidth(disp, _font_for(disp, font), size)

    def _header(self, c: canvas.Canvas, data: DocumentData) -> float:
        # Top accent strip + hairline.
        c.setFillColor(HexColor(ACCENT))
        c.rect(0, PAGE_H - self.TOP_BAR, PAGE_W, self.TOP_BAR, fill=1, stroke=0)
        c.setFillColor(HexColor(NAVY))
        c.rect(0, PAGE_H - self.TOP_BAR - 2.5, PAGE_W, 2.5, fill=1, stroke=0)

        top = 18
        logo_size = 52
        logo_top = top
        logo_x = self.left
        logo_y = PAGE_H - logo_top - logo_size
        drawn_logo = False
        if data.logo_path and Path(data.logo_path).exists():
            try:
                c.drawImage(
                    data.logo_path,
                    logo_x,
                    logo_y,
                    width=logo_size,
                    height=logo_size,
                    preserveAspectRatio=True,
                    anchor="sw",
                    mask="auto",
                )
                drawn_logo = True
            except Exception:  # pragma: no cover - bad image file
                drawn_logo = False
        if not drawn_logo:
            c.setStrokeColor(HexColor(LINE))
            c.setFillColor(HexColor(LIGHT))
            c.setLineWidth(1)
            c.roundRect(logo_x, logo_y, logo_size, logo_size, 10, fill=1, stroke=1)
            self._text(
                c, "الشعار", logo_x + logo_size / 2, logo_top + 16, 9.5, FONT_REGULAR, MUTED, "center"
            )
            self._text(
                c, "LOGO", logo_x + logo_size / 2, logo_top + 29, 7.5, FONT_REGULAR, MUTED, "center"
            )

        # Issuing company identity (RTL leading edge, right side).
        company = data.company or {}
        name = (company.get("company_name") or "").strip()
        subtitle = (company.get("company_subtitle") or "").strip()
        text_right = self.right
        text_w = self.content_w - logo_size - 28

        y = top
        if name:
            self._text(c, "الجهة المُصدِرة", text_right, y, 8, FONT_BOLD, ACCENT, "right")
            y += 13
            for line in self._wrap(name, FONT_BOLD, 16, text_w):
                self._text(c, line, text_right, y, 16, FONT_BOLD, NAVY, "right")
                y += 21
        if subtitle:
            for line in self._wrap(subtitle, FONT_REGULAR, 9.5, text_w):
                self._text(c, line, text_right, y, 9.5, FONT_REGULAR, MUTED, "right")
                y += 13

        # SPACE TV brand lockup beside the identity block.
        brand_y = y + 5
        self._text(c, "سبيس تڤ", text_right, brand_y, 11.5, FONT_BOLD, ACCENT, "right")
        ar_w = self._measure("سبيس تڤ", FONT_BOLD, 11.5)
        self._text(c, "SPACE TV", text_right - ar_w - 9, brand_y, 11.5, FONT_BOLD, ACCENT, "right")
        identity_bottom = brand_y + 15

        header_bottom = max(logo_top + logo_size, identity_bottom)
        divider_top = header_bottom + 12
        c.setStrokeColor(HexColor(LINE))
        c.setLineWidth(1)
        c.line(self.left, PAGE_H - divider_top, self.right, PAGE_H - divider_top)

        # Document title (standalone, centred) with a short accent rule.
        title_top = divider_top + 16
        self._text(c, data.document_title, PAGE_W / 2, title_top, 15, FONT_BOLD, NAVY, "center")
        rule_w = 64
        c.setStrokeColor(HexColor(ACCENT))
        c.setLineWidth(2)
        c.line(
            PAGE_W / 2 - rule_w / 2,
            PAGE_H - (title_top + 21),
            PAGE_W / 2 + rule_w / 2,
            PAGE_H - (title_top + 21),
        )

        # Separate metadata card: document number, date, documentation type.
        meta_top = title_top + 32
        meta_h = 46
        c.setFillColor(HexColor(LIGHT))
        c.setStrokeColor(HexColor(LINE))
        c.setLineWidth(1)
        c.roundRect(
            self.left, PAGE_H - meta_top - meta_h, self.content_w, meta_h, 8, fill=1, stroke=1
        )

        items = [
            ("رقم المستند", data.document_number),
            ("تاريخ التسجيل", data.registration_date_str),
            ("نوع التوثيق", data.documentation_type_label),
        ]
        col_w = self.content_w / len(items)
        x_edge = self.right
        for idx, (label, value) in enumerate(items):
            center_x = x_edge - col_w / 2
            self._text(c, label, center_x, meta_top + 9, 8.5, FONT_REGULAR, MUTED, "center")
            self._text(c, value, center_x, meta_top + 24, 10.5, FONT_BOLD, NAVY, "center")
            x_edge -= col_w
            if idx < len(items) - 1:
                c.setStrokeColor(HexColor(LINE))
                c.setLineWidth(0.7)
                c.line(
                    x_edge,
                    PAGE_H - (meta_top + 9),
                    x_edge,
                    PAGE_H - (meta_top + meta_h - 9),
                )

        return meta_top + meta_h + 18

    def _section_title(self, c: canvas.Canvas, title: str, top: float) -> float:
        c.setFillColor(HexColor(ACCENT))
        c.roundRect(self.right - 4, PAGE_H - top - 14, 4, 14, 2, fill=1, stroke=0)
        self._text(c, title, self.right - 12, top - 1, 12.5, FONT_BOLD, NAVY, "right")
        return top + 20

    def _subscriber_block(self, c: canvas.Canvas, data: DocumentData, top: float) -> float:
        top = self._section_title(c, "بيانات المشترك", top)
        rows = [
            ("اسم المشترك", data.subscriber_name),
            ("نوع الاشتراك", data.subscription_type_label),
            ("مدة الاشتراك", data.duration_label),
            ("بناءً على طلب", data.requesting_person or "—"),
            ("الحساب المسجل عليه", data.distributor_name),
        ]
        pad = 12
        label_w = 132
        gap = 12
        value_w = self.content_w - 2 * pad - label_w - gap

        # Pre-compute heights.
        row_heights: List[float] = []
        for _label, value in rows:
            lines = self._wrap(value, FONT_REGULAR, 10.5, value_w)
            row_heights.append(max(24, len(lines) * 15 + 10))
        content_h = sum(row_heights)
        card_h = content_h + 2 * pad

        # Card background.
        c.setFillColor(HexColor(LIGHT))
        c.setStrokeColor(HexColor(LINE))
        c.setLineWidth(1)
        c.roundRect(self.left, PAGE_H - top - card_h, self.content_w, card_h, 10, fill=1, stroke=1)

        y_top = top + pad
        label_x = self.right - pad
        value_x = self.right - pad - label_w - gap
        for idx, ((label, value), rh) in enumerate(zip(rows, row_heights)):
            mid_top = y_top + (rh - 15) / 2
            self._text(c, label, label_x, mid_top, 10.5, FONT_BOLD, MUTED, "right")
            self._paragraph(
                c, value, value_x, mid_top, value_w, 10.5, FONT_REGULAR, INK, 15, "right"
            )
            if idx < len(rows) - 1:
                line_y = PAGE_H - (y_top + rh)
                c.setStrokeColor(HexColor(LINE))
                c.setLineWidth(0.6)
                c.line(self.right - pad, line_y, self.left + pad, line_y)
            y_top += rh

        return top + card_h + 18

    def _financial_table(self, c: canvas.Canvas, data: DocumentData, top: float) -> float:
        top = self._section_title(c, "التفاصيل المالية", top)
        # Columns in visual right-to-left order.
        columns = [
            ("البيان", 214, "right"),
            ("المدة", 78, "center"),
            ("الكمية", 62, "center"),
            ("السعر", 78, "center"),
            ("الإجمالي", 79, "center"),
        ]
        # Normalize widths to content width.
        total_w = sum(w for _, w, _ in columns)
        scale = self.content_w / total_w
        columns = [(h, w * scale, a) for h, w, a in columns]

        header_h = 26
        row_h = 30
        table_top = top
        table_h = header_h + row_h + 4

        # Clip framework.
        c.setStrokeColor(HexColor(LINE))
        c.setLineWidth(1)
        c.setFillColor(HexColor(WHITE))
        c.roundRect(self.left, PAGE_H - table_top - table_h, self.content_w, table_h, 8, fill=1, stroke=1)

        # Header band.
        c.setFillColor(HexColor(NAVY))
        c.roundRect(
            self.left, PAGE_H - table_top - header_h, self.content_w, header_h, 8,
            fill=1, stroke=0,
        )
        c.rect(
            self.left, PAGE_H - table_top - header_h, self.content_w, 8,
            fill=1, stroke=0,
        )  # square off bottom of rounded header

        x_edge = self.right
        header_mid = table_top + header_h / 2 - 4
        for header, width, align in columns:
            x_center = x_edge - width / 2
            if align == "right":
                self._text(c, header, x_edge - 12, header_mid, 10.5, FONT_BOLD, WHITE, "right")
            elif align == "center":
                self._text(c, header, x_center, header_mid, 10.5, FONT_BOLD, WHITE, "center")
            else:
                self._text(c, header, x_edge - width + 12, header_mid, 10.5, FONT_BOLD, WHITE, "left")
            x_edge -= width

        # Row.
        row_top = table_top + header_h
        values = [
            "اشتراك سبيس تڤ شامل",
            data.duration_label,
            "1",
            data.price_display,
            data.price_display,
        ]
        x_edge = self.right
        row_mid = row_top + row_h / 2 - 4
        total_col_index = len(columns) - 1
        for i, ((header, width, align), value) in enumerate(zip(columns, values)):
            x_center = x_edge - width / 2
            if i == total_col_index:
                color = ACCENT_DARK
                font = FONT_BOLD
            else:
                color = INK
                font = FONT_REGULAR if i == 0 else FONT_BOLD
            if align == "right":
                self._text(c, value, x_edge - 12, row_mid, 11, font, color, "right")
            elif align == "center":
                self._text(c, value, x_center, row_mid, 11, font, color, "center")
            else:
                self._text(c, value, x_edge - width + 12, row_mid, 11, font, color, "left")
            x_edge -= width

        # Vertical separators.
        c.setStrokeColor(HexColor(LINE))
        c.setLineWidth(0.6)
        x_edge = self.right
        for header, width, align in columns[:-1]:
            x_edge -= width
            c.line(x_edge, PAGE_H - table_top, x_edge, PAGE_H - table_top - header_h - row_h)
        # Row bottom line
        c.line(
            self.left + 8,
            PAGE_H - table_top - header_h - row_h,
            self.right - 8,
            PAGE_H - table_top - header_h - row_h,
        )

        return table_top + table_h + 16

    def _totals(self, c: canvas.Canvas, data: DocumentData, top: float) -> float:
        box_h = 46
        c.setFillColor(HexColor(TINT))
        c.setStrokeColor(HexColor(ACCENT))
        c.setLineWidth(1)
        c.roundRect(self.left, PAGE_H - top - box_h, self.content_w, box_h, 10, fill=1, stroke=1)
        # Accent strip on the right (RTL leading edge).
        c.setFillColor(HexColor(ACCENT))
        c.roundRect(self.right - 6, PAGE_H - top - box_h, 6, box_h, 3, fill=1, stroke=0)

        self._text(
            c, "إجمالي قيمة التسجيل", self.right - 20, top + 10, 11, FONT_BOLD, MUTED, "right"
        )
        self._text(
            c, f"{data.price_display}", self.right - 20, top + 24, 18, FONT_BOLD, ACCENT_DARK, "right"
        )
        # Words on the left.
        words_w = self.content_w - 220
        self._paragraph(
            c, data.price_words, self.right - 210, top + 14, words_w,
            10.5, FONT_REGULAR, INK, 15, "right",
        )
        top += box_h + 8

        top = self._paragraph(
            c,
            "قيمة التسجيل الموثّقة — لا تعني تحصيل الدفع.",
            self.right, top, self.content_w, 8.8, FONT_REGULAR, MUTED, 12, "right",
        )
        return top + 8

    def _notes(self, c: canvas.Canvas, data: DocumentData, top: float) -> float:
        if not (data.notes or "").strip():
            return top
        top = self._section_title(c, "ملاحظات", top)
        top = self._paragraph(
            c, data.notes, self.right, top, self.content_w, 10.5, FONT_REGULAR, INK, 15, "right"
        )
        return top + 6

    def _footer(self, c: canvas.Canvas, data: DocumentData) -> None:
        base = 40
        line_y = base + 92
        c.setStrokeColor(HexColor(LINE))
        c.setLineWidth(1)
        c.line(self.left, line_y, self.right, line_y)

        # Top of footer band, measured from page top.
        footer_top = PAGE_H - line_y + 12

        # Row 1: internal documentation note, centered across full width.
        if data.footer_text:
            self._paragraph(
                c, data.footer_text, PAGE_W / 2, footer_top, self.content_w,
                8.8, FONT_REGULAR, MUTED, 11, "center",
            )

        # Row 2: meta (left) + signature box (right) - non-overlapping columns.
        row_top = footer_top + 32
        self._text(
            c, f"أُنشئ في: {data.generated_at_str}", self.left, row_top, 9,
            FONT_REGULAR, MUTED, "left",
        )
        self._text(
            c, f"رقم المرجع: {data.document_number}", self.left, row_top + 14, 9,
            FONT_REGULAR, MUTED, "left",
        )
        extra_top = row_top + 28
        company = data.company or {}
        if company.get("company_phone"):
            self._text(
                c, f"هاتف: {company['company_phone']}", self.left, extra_top, 9,
                FONT_REGULAR, MUTED, "left",
            )
            extra_top += 13
        if company.get("company_address"):
            self._paragraph(
                c, company["company_address"], self.left + 240, extra_top, 230,
                8.5, FONT_REGULAR, MUTED, 11, "left",
            )

        # Signature box (visual right).
        sig_w = 176
        sig_h = 54
        sig_top = row_top - 4
        box_x = self.right - sig_w
        box_y = PAGE_H - sig_top - sig_h
        c.setStrokeColor(HexColor(LINE))
        c.setFillColor(HexColor(LIGHT))
        c.setLineWidth(1)
        c.roundRect(box_x, box_y, sig_w, sig_h, 8, fill=1, stroke=1)
        self._text(
            c, data.signature_label, self.right - 10, sig_top + 7, 9.5, FONT_BOLD, NAVY, "right"
        )
        c.setStrokeColor(HexColor("#9AA7B8"))
        c.setLineWidth(0.8)
        c.line(
            box_x + 14, PAGE_H - (sig_top + 38),
            self.right - 14, PAGE_H - (sig_top + 38),
        )
        self._text(
            c, "الاسم والتاريخ", self.right - 10, sig_top + 41, 8, FONT_REGULAR, MUTED, "right"
        )

    # -- public -------------------------------------------------------------
    def render(self, data: DocumentData, output_path: str | Path) -> Path:
        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        c = canvas.Canvas(str(output_path), pagesize=A4)
        c.setTitle(f"{data.document_title} - {data.document_number}")
        c.setAuthor("Space TV")
        c.setSubject(data.document_number)

        top = self._header(c, data)
        top = self._subscriber_block(c, data, top)
        top = self._financial_table(c, data, top)
        top = self._totals(c, data, top)
        top = self._notes(c, data, top)
        self._footer(c, data)

        c.showPage()
        c.save()
        return output_path


def build_document_data(
    subscription, generated_at: Optional[datetime] = None
) -> DocumentData:
    """Assemble DocumentData from a Subscription ORM row + settings."""
    settings = settings_service
    settings_data = settings.all()
    company = {
        "company_name": settings_data.get("company_name", ""),
        "company_subtitle": settings_data.get("company_subtitle", ""),
        "company_phone": settings_data.get("company_phone", ""),
        "company_email": settings_data.get("company_email", ""),
        "company_address": settings_data.get("company_address", ""),
        "company_tax_id": settings_data.get("company_tax_id", ""),
    }
    logo_path = settings_data.get("logo_path", "") or None
    if not logo_path:
        default_logo = PATHS.images_dir / "logo.png"
        if default_logo.exists():
            logo_path = str(default_logo)
    return DocumentData(
        document_number=subscription.document_number,
        registration_date=subscription.registration_date,
        generated_at=generated_at or datetime.now(),
        subscriber_name=subscription.subscriber_name,
        subscription_type_label="شامل",
        duration_label=pricing.duration_label(subscription.duration_months),
        requesting_person=subscription.requesting_person or "",
        distributor_name=subscription.distributor_name,
        documentation_type_label=subscription.documentation_type_enum.label_ar,
        price=Decimal(str(subscription.price)),
        notes=subscription.notes or "",
        company=company,
        logo_path=logo_path,
        footer_text=settings_data.get("footer_text", ""),
        signature_label=settings_data.get("finance_signature_label", "توقيع قسم المالية"),
        document_title=settings_data.get("document_title_ar", "إشعار تسجيل اشتراك"),
    )


__all__ = [
    "PdfService",
    "DocumentData",
    "build_document_data",
    "register_fonts",
    "PAGE_W",
    "PAGE_H",
    "SHEKEL",
]
