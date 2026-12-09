"""Dashboard overview page."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from app.core import pricing
from app.services import registration_service, reporting_service
from app.services.pricing_service import format_amount
from app.ui.components.common import BarRow, Card, PageHeader, StatCard, clear_layout, hline, make_button


class DashboardPage(QWidget):
    def __init__(self, ctx, parent=None) -> None:
        super().__init__(parent)
        self.ctx = ctx
        self._build()
        self.refresh()

    def _build(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(26, 22, 26, 22)
        root.setSpacing(16)

        header = PageHeader(
            "لوحة التحكم",
            "نظرة عامة على قيم التسجيلات الموثّقة — وليست مبالغ محصّلة.",
        )
        refresh_btn = make_button("تحديث", "primary")
        refresh_btn.clicked.connect(self.refresh)
        header.add_action(refresh_btn)
        root.addWidget(header)

        # Stat cards.
        cards = QHBoxLayout()
        cards.setSpacing(14)
        self.card_total = StatCard("إجمالي التسجيلات", "0", "عدد الاشتراكات المسجلة", "#1E6FD9")
        self.card_value = StatCard("قيمة التسجيل الموثّقة", "0 ₪", "مجموع قيم التسجيلات", "#1F9D63")
        self.card_month = StatCard("تسجيلات هذا الشهر", "0", "خلال الشهر الحالي", "#8B5CF6")
        self.card_pending = StatCard("بانتظار التوثيق", "0", "تسجيلات لم تُصدر مستنداتها", "#E0A300")
        for c in (self.card_total, self.card_value, self.card_month, self.card_pending):
            c.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
            cards.addWidget(c)
        root.addLayout(cards)

        # Recent + breakdown.
        columns = QHBoxLayout()
        columns.setSpacing(14)

        recent_card = Card()
        recent_head = QHBoxLayout()
        rt = QLabel("أحدث المستندات")
        rt.setObjectName("CardTitle")
        recent_head.addWidget(rt)
        recent_head.addStretch(1)
        view_all = make_button("عرض السجل", "ghost")
        view_all.clicked.connect(lambda: self.ctx.navigate("history"))
        recent_head.addWidget(view_all)
        recent_card.add_layout(recent_head)
        recent_card.add(hline())
        self.recent_container = QVBoxLayout()
        self.recent_container.setSpacing(2)
        recent_card.add_layout(self.recent_container)
        recent_card.body().addStretch(1)
        recent_card.setMinimumHeight(320)
        columns.addWidget(recent_card, 3)

        breakdown_card = Card()
        bh = QLabel("التوزيع حسب الموزّع")
        bh.setObjectName("CardTitle")
        breakdown_card.add(bh)
        sub = QLabel("قيمة التسجيلات الموثّقة لكل حساب")
        sub.setObjectName("CardMuted")
        breakdown_card.add(sub)
        breakdown_card.add(hline())
        self.breakdown_container = QVBoxLayout()
        self.breakdown_container.setSpacing(12)
        breakdown_card.add_layout(self.breakdown_container)
        breakdown_card.body().addStretch(1)
        breakdown_card.setMinimumHeight(320)
        columns.addWidget(breakdown_card, 2)

        root.addLayout(columns, 1)

        note = QLabel(
            "ملاحظة: جميع الأرقام تمثل قيمة الاشتراكات المسجّلة والمُوثّقة، "
            "ولا تعني تحصيل الدفع. لا يتتبّع النظام المدفوعات."
        )
        note.setObjectName("CardMuted")
        note.setWordWrap(True)
        root.addWidget(note)

    def refresh(self) -> None:
        ov = reporting_service.overview()
        self.card_total.set_value(str(ov.total_count), "عدد الاشتراكات المسجلة")
        self.card_value.set_value(
            f"{format_amount(ov.total_value)} ₪", "مجموع قيم التسجيلات"
        )
        self.card_month.set_value(
            str(ov.month_count),
            f"بقيمة {format_amount(ov.month_value)} ₪ هذا الشهر",
        )
        self.card_pending.set_value(
            str(ov.pending_count),
            f"مُوثّقة: {ov.issued_count} · 6 شهور: {ov.six_month_count} · سنة: {ov.year_count}",
        )
        self._refresh_recent(ov)
        self._refresh_breakdown(ov)

    def _refresh_recent(self, ov) -> None:
        clear_layout(self.recent_container)
        if not ov.recent:
            empty = QLabel("لا توجد مستندات بعد. ابدأ بتسجيل اشتراك جديد.")
            empty.setObjectName("CardMuted")
            self.recent_container.addWidget(empty)
            return
        for sub in ov.recent:
            row = QFrame()
            row.setStyleSheet("background: transparent;")
            h = QHBoxLayout(row)
            h.setContentsMargins(2, 8, 2, 8)
            h.setSpacing(10)

            left = QVBoxLayout()
            left.setSpacing(1)
            name = QLabel(sub.subscriber_name)
            name.setStyleSheet("font-weight:700;")
            meta = QLabel(
                f"{sub.document_number} · {pricing.duration_label(sub.duration_months)}"
                f" · {sub.registration_date.strftime('%Y-%m-%d')}"
            )
            meta.setObjectName("CardMuted")
            left.addWidget(name)
            left.addWidget(meta)
            h.addLayout(left, 1)

            amount = QLabel(f"{format_amount(sub.price)} ₪")
            amount.setStyleSheet("font-weight:800; color:#1E6FD9;")
            h.addWidget(amount)

            open_btn = make_button("عرض", "ghost")
            open_btn.clicked.connect(lambda _=False, sid=sub.id: self.ctx.open_document_by_id(sid))
            h.addWidget(open_btn)
            self.recent_container.addWidget(row)
            self.recent_container.addWidget(hline())

    def _refresh_breakdown(self, ov) -> None:
        clear_layout(self.breakdown_container)
        stats = [s for s in ov.distributor_breakdown if s.count > 0]
        if not stats:
            empty = QLabel("لا توجد بيانات موزّعين بعد.")
            empty.setObjectName("CardMuted")
            self.breakdown_container.addWidget(empty)
            return
        max_value = max((float(s.total_value) for s in stats), default=1) or 1
        total = sum(float(s.total_value) for s in stats) or 1
        for s in sorted(stats, key=lambda x: x.total_value, reverse=True):
            fraction = float(s.total_value) / total
            self.breakdown_container.addWidget(
                BarRow(
                    s.distributor.name,
                    s.count,
                    f"{format_amount(s.total_value)} ₪",
                    fraction,
                )
            )
