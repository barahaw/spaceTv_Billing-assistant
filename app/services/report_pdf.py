"""Arabic financial report PDF export (multi-page table)."""
from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import List, Optional, Sequence, Tuple

from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfgen import canvas

from app.core import pricing
from app.services.pdf_service import (
    ACCENT,
    ACCENT_DARK,
    FONT_BOLD,
    FONT_REGULAR,
    INK,
    LIGHT,
    LINE,
    MUTED,
    NAVY,
    PAGE_H,
    PAGE_W,
    TINT,
    WHITE,
    PdfService,
    _font_for,
)
from app.services.pricing_service import format_amount
from app.services.reporting_service import PeriodSummary
from app.utils.arabic import shape

SHEKEL = "\u20aa"


class ReportPdf:
    MARGIN = 40
    BOTTOM = 54

    def __init__(self) -> None:
        self.pdf = PdfService()
        self.left = self.MARGIN
        self.right = PAGE_W - self.MARGIN
        self.content_w = self.right - self.left
        self.top = 0.0
        self.page_no = 0

    # text wrappers -------------------------------------------------------
    def _text(self, c, text, x, top, size, font=FONT_REGULAR, color=INK, align="right"):
        self.pdf._text(c, text, x, top, size, font, color, align)

    def _wrap(self, text, font, size, max_w):
        return self.pdf._wrap(text, font, size, max_w)

    def _paragraph(self, c, text, x_right, top, max_w, size=9, font=FONT_REGULAR,
                   color=INK, leading=12, align="right"):
        return self.pdf._paragraph(c, text, x_right, top, max_w, size, font, color, leading, align)

    # header / footer -----------------------------------------------------
    def _header(self, c, summary: PeriodSummary, full: bool = True) -> None:
        c.setFillColor(HexColor(NAVY))
        c.rect(0, PAGE_H - 74, PAGE_W, 74, fill=1, stroke=0)
        c.setFillColor(HexColor(ACCENT))
        c.rect(0, PAGE_H - 78, PAGE_W, 4, fill=1, stroke=0)
        self._text(c, "SPACE TV", self.left, 20, 16, FONT_REGULAR, WHITE, "left")
        self._text(c, "تقرير مالي", self.right, 14, 17, FONT_BOLD, WHITE, "right")
        self._text(
            c, "قيمة التسجيلات الموثّقة (غير محصّلة)",
            self.right, 38, 10, FONT_REGULAR, "#C9D8EC", "right",
        )
        if full:
            period = self._period_text(summary)
            self._text(c, period, self.left, 44, 10, FONT_REGULAR, "#C9D8EC", "left")
            self.top = 96
        else:
            self._text(
                c, f"صفحة {self.page_no}", self.left, 44, 9, FONT_REGULAR, "#C9D8EC", "left"
            )
            self.top = 92

    @staticmethod
    def _period_text(summary: PeriodSummary) -> str:
        if summary.start is None and summary.end is None:
            return "الفترة: كل الفترات"
        start = summary.start.strftime("%Y-%m-%d") if summary.start else "البداية"
        end = summary.end.strftime("%Y-%m-%d") if summary.end else "اليوم"
        return f"الفترة: {start} — {end}"

    def _footer(self, c) -> None:
        line_y = self.BOTTOM + 14
        c.setStrokeColor(HexColor(LINE))
        c.setLineWidth(1)
        c.line(self.left, line_y, self.right, line_y)
        self._text(
            c, "قيمة التسجيل الموثّقة — لا تعني تحصيل الدفع.",
            self.left, PAGE_H - line_y + 6, 8.5, FONT_REGULAR, MUTED, "left",
        )
        self._text(
            c, f"أُنشئ في {datetime.now().strftime('%Y-%m-%d %H:%M')} · صفحة {self.page_no}",
            self.right, PAGE_H - line_y + 6, 8.5, FONT_REGULAR, MUTED, "right",
        )

    def _new_page(self, c, summary, full=False) -> None:
        if self.page_no > 0:
            self._footer(c)
            c.showPage()
        self.page_no += 1
        self._header(c, summary, full=full)

    def _ensure(self, c, summary, needed: float) -> None:
        if self.top + needed > PAGE_H - self.BOTTOM:
            self._new_page(c, summary, full=False)

    # summary boxes -------------------------------------------------------
    def _summary_boxes(self, c, summary: PeriodSummary) -> None:
        items = [
            ("عدد التسجيلات", str(summary.count), NAVY),
            ("القيمة الموثّقة", f"{format_amount(summary.total_value)} {SHEKEL}", ACCENT_DARK),
            ("6 شهور", str(summary.six_month_count), NAVY),
            ("سنة", str(summary.year_count), NAVY),
        ]
        gap = 10
        box_w = (self.content_w - gap * 3) / 4
        box_h = 52
        x = self.right
        for label, value, color in items:
            c.setFillColor(HexColor(LIGHT))
            c.setStrokeColor(HexColor(LINE))
            c.setLineWidth(1)
            c.roundRect(x - box_w, PAGE_H - self.top - box_h, box_w, box_h, 8, fill=1, stroke=1)
            self._text(c, label, x - 10, self.top + 9, 9.5, FONT_REGULAR, MUTED, "right")
            self._text(c, value, x - 10, self.top + 26, 16, FONT_BOLD, color, "right")
            x -= box_w + gap
        self.top += box_h + 16

    # generic table -------------------------------------------------------
    def _table_header(self, c, columns, top):
        header_h = 24
        c.setFillColor(HexColor(NAVY))
        c.roundRect(self.left, PAGE_H - top - header_h, self.content_w, header_h, 6, fill=1, stroke=0)
        x_edge = self.right
        for title, width, align in columns:
            if align == "right":
                self._text(c, title, x_edge - 8, top + 7, 9.5, FONT_BOLD, WHITE, "right")
            else:
                self._text(c, title, x_edge - width / 2, top + 7, 9.5, FONT_BOLD, WHITE, "center")
            x_edge -= width
        return top + header_h

    def _columns(self, specs):
        total = sum(w for _, w, _ in specs)
        scale = self.content_w / total
        return [(t, w * scale, a) for t, w, a in specs]

    def _draw_row(self, c, columns, values, top) -> float:
        # Determine wrapped lines for the subscriber (index 1) and others.
        row_pad = 6
        cell_lines = []
        for (title, width, align), value in zip(columns, values):
            max_w = width - 12
            lines = self._wrap(str(value), FONT_REGULAR, 8.8, max_w)
            cell_lines.append(lines)
        max_lines = max(len(l) for l in cell_lines)
        row_h = max(24, max_lines * 11 + row_pad * 2)
        # zebra? draw separators only.
        x_edge = self.right
        for (title, width, align), lines in zip(columns, cell_lines):
            y = top + row_pad + 2
            for line in lines:
                if align == "right":
                    self._text(c, line, x_edge - 6, y, 8.8, FONT_REGULAR, INK, "right")
                else:
                    self._text(c, line, x_edge - width / 2, y, 8.8, FONT_REGULAR, INK, "center")
                y += 11
            x_edge -= width
        # bottom line
        c.setStrokeColor(HexColor(LINE))
        c.setLineWidth(0.5)
        c.line(self.left, PAGE_H - top - row_h, self.right, PAGE_H - top - row_h)
        return row_h

    # public --------------------------------------------------------------
    def render(self, path, summary: PeriodSummary, rows: Sequence) -> Path:
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        c = canvas.Canvas(str(path), pagesize=A4)
        c.setTitle("تقرير مالي - سبيس تڤ")

        self._new_page(c, summary, full=True)
        self._summary_boxes(c, summary)

        # Distributor totals.
        if summary.distributor_totals:
            self._ensure(c, summary, 40)
            self._text(c, "القيمة حسب الموزّع", self.right, self.top, 11, FONT_BOLD, NAVY, "right")
            self.top += 18
            cols = self._columns([
                ("الموزّع", 2.2, "right"),
                ("عدد الاشتراكات", 1.0, "center"),
                ("القيمة الموثّقة", 1.3, "center"),
            ])
            self.top = self._table_header(c, cols, self.top)
            for name, count, value in summary.distributor_totals:
                self._ensure(c, summary, 26)
                self.top += self._draw_row(
                    c, cols, [name, count, f"{format_amount(value)} {SHEKEL}"], self.top
                )
            self.top += 16

        # Details.
        self._ensure(c, summary, 40)
        self._text(c, "تفاصيل التسجيلات", self.right, self.top, 11, FONT_BOLD, NAVY, "right")
        self.top += 18
        cols = self._columns([
            ("رقم المستند", 1.15, "right"),
            ("اسم المشترك", 2.3, "right"),
            ("المدة", 0.8, "center"),
            ("القيمة", 0.85, "center"),
            ("الموزّع", 1.15, "center"),
            ("التاريخ", 1.0, "center"),
        ])
        header_needed = 30
        self._ensure(c, summary, header_needed)
        self.top = self._table_header(c, cols, self.top)
        if not rows:
            self.top = self._paragraph(
                c, "لا توجد تسجيلات في هذه الفترة.", self.right, self.top + 10,
                self.content_w, 9.5, FONT_REGULAR, MUTED, 13, "right",
            )
        for r in rows:
            # measure needed height with subscriber wrap
            wrapped = self._wrap(r.subscriber_name, FONT_REGULAR, 8.8, cols[1][1] - 12)
            needed = max(24, len(wrapped) * 11 + 12)
            if self.top + needed > PAGE_H - self.BOTTOM:
                self.top = self._table_header_after_break(c, summary, cols)
            self.top += self._draw_row(
                c,
                cols,
                [
                    r.document_number,
                    r.subscriber_name,
                    pricing.duration_label(r.duration_months),
                    f"{format_amount(r.price)} {SHEKEL}",
                    r.distributor_name,
                    r.registration_date.strftime("%Y-%m-%d"),
                ],
                self.top,
            )

        self._footer(c)
        c.showPage()
        c.save()
        return path

    def _table_header_after_break(self, c, summary, cols):
        self._new_page(c, summary, full=False)
        self._text(c, "تفاصيل التسجيلات (تكملة)", self.right, self.top, 11, FONT_BOLD, NAVY, "right")
        self.top += 18
        self.top = self._table_header(c, cols, self.top)
        return self.top


def export_report_pdf(path, summary: PeriodSummary, rows: Sequence) -> Path:
    return ReportPdf().render(path, summary, rows)


__all__ = ["ReportPdf", "export_report_pdf"]
