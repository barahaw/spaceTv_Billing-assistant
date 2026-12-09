"""Subscription history: filtering, table, and per-record actions."""
from __future__ import annotations

from datetime import date, datetime
from typing import List, Optional

from PySide6.QtCore import QDate, Qt
from PySide6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QComboBox,
    QDateEdit,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from app.core import pricing
from app.models.subscription import DocumentationType, Subscription
from app.services import distributor_service, document_service, registration_service
from app.services.pricing_service import format_amount
from app.services.registration_service import SubscriptionFilter
from app.ui.components.common import Card, PageHeader, make_button
from app.ui.document_preview import show_document


class HistoryPage(QWidget):
    def __init__(self, ctx, parent=None) -> None:
        super().__init__(parent)
        self.ctx = ctx
        self._rows: List[Subscription] = []
        self._build()
        self.refresh()

    def _build(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(26, 22, 26, 22)
        root.setSpacing(14)

        header = PageHeader("سجل الاشتراكات", "بحث وتصفية وإدارة جميع التسجيلات.")
        new_btn = make_button("تسجيل جديد", "primary")
        new_btn.clicked.connect(lambda: self.ctx.navigate("new"))
        header.add_action(new_btn)
        root.addWidget(header)

        # Filters.
        filter_card = Card(padding=14)
        row1 = QHBoxLayout()
        row1.setSpacing(8)
        self.inp_search = QLineEdit()
        self.inp_search.setPlaceholderText("اسم المشترك...")
        self.inp_search.returnPressed.connect(self.refresh)
        self.inp_docno = QLineEdit()
        self.inp_docno.setPlaceholderText("رقم المستند...")
        self.inp_docno.returnPressed.connect(self.refresh)

        self.cmb_dist = QComboBox()
        self.cmb_dur = QComboBox()
        self.cmb_dur.addItem("كل المدد", None)
        self.cmb_dur.addItem(pricing.DURATION_LABELS_AR[6], 6)
        self.cmb_dur.addItem(pricing.DURATION_LABELS_AR[12], 12)
        self.cmb_type = QComboBox()
        self.cmb_type.addItem("كل الأنواع", None)
        for dt in (DocumentationType.NEW_REGISTRATION, DocumentationType.ACTIVATION):
            self.cmb_type.addItem(dt.label_ar, dt.value)

        row1.addWidget(QLabel("بحث:"))
        row1.addWidget(self.inp_search, 2)
        row1.addWidget(self.inp_docno, 1)
        row1.addWidget(QLabel("الموزّع:"))
        self.cmb_dist.setMinimumWidth(140)
        row1.addWidget(self.cmb_dist)
        row1.addWidget(self.cmb_dur)
        row1.addWidget(self.cmb_type)
        filter_card.add_layout(row1)

        row2 = QHBoxLayout()
        row2.setSpacing(8)
        self.chk_dates = QCheckBox("تصفية حسب التاريخ")
        self.chk_dates.toggled.connect(self._toggle_dates)
        self.date_from = QDateEdit()
        self.date_from.setCalendarPopup(True)
        self.date_from.setDisplayFormat("yyyy-MM-dd")
        self.date_from.setDate(QDate.currentDate().addMonths(-1))
        self.date_from.setEnabled(False)
        self.date_to = QDateEdit()
        self.date_to.setCalendarPopup(True)
        self.date_to.setDisplayFormat("yyyy-MM-dd")
        self.date_to.setDate(QDate.currentDate())
        self.date_to.setEnabled(False)
        search_btn = make_button("تطبيق", "secondary")
        search_btn.clicked.connect(self.refresh)
        clear_btn = make_button("إعادة تعيين", "ghost")
        clear_btn.clicked.connect(self._clear_filters)

        row2.addWidget(self.chk_dates)
        row2.addWidget(QLabel("من:"))
        row2.addWidget(self.date_from)
        row2.addWidget(QLabel("إلى:"))
        row2.addWidget(self.date_to)
        row2.addStretch(1)
        row2.addWidget(search_btn)
        row2.addWidget(clear_btn)
        filter_card.add_layout(row2)
        root.addWidget(filter_card)

        # Table.
        self.table = QTableWidget(0, 8)
        self.table.setHorizontalHeaderLabels([
            "رقم المستند", "اسم المشترك", "المدة", "القيمة", "الموزّع",
            "بناءً على طلب", "نوع التوثيق", "التاريخ",
        ])
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().setVisible(False)
        self.table.setWordWrap(False)
        header_view = self.table.horizontalHeader()
        header_view.setSectionResizeMode(1, QHeaderView.Stretch)
        for i in (0, 2, 3, 4, 5, 6, 7):
            header_view.setSectionResizeMode(i, QHeaderView.ResizeToContents)
        self.table.itemSelectionChanged.connect(self._update_actions)
        self.table.doubleClicked.connect(lambda *_: self.open_selected())
        root.addWidget(self.table, 1)

        # Action bar.
        actions = QHBoxLayout()
        actions.setSpacing(8)
        self.btn_open = make_button("فتح المستند", "primary")
        self.btn_open.clicked.connect(self.open_selected)
        self.btn_edit = make_button("تعديل", "secondary")
        self.btn_edit.clicked.connect(self.edit_selected)
        self.btn_msg = make_button("رسالة واتساب", "secondary")
        self.btn_msg.clicked.connect(self.message_selected)
        self.btn_delete = make_button("حذف", "danger")
        self.btn_delete.clicked.connect(self.delete_selected)
        actions.addWidget(self.btn_open)
        actions.addWidget(self.btn_edit)
        actions.addWidget(self.btn_msg)
        actions.addWidget(self.btn_delete)
        actions.addStretch(1)
        self.count_label = QLabel("")
        self.count_label.setObjectName("CardMuted")
        actions.addWidget(self.count_label)
        root.addLayout(actions)
        self._update_actions()

    def _toggle_dates(self, enabled: bool) -> None:
        self.date_from.setEnabled(enabled)
        self.date_to.setEnabled(enabled)

    def _clear_filters(self) -> None:
        self.inp_search.clear()
        self.inp_docno.clear()
        self.cmb_dist.setCurrentIndex(0)
        self.cmb_dur.setCurrentIndex(0)
        self.cmb_type.setCurrentIndex(0)
        self.chk_dates.setChecked(False)
        self.refresh()

    def refresh_distributors(self) -> None:
        current = self.cmb_dist.currentData()
        self.cmb_dist.blockSignals(True)
        self.cmb_dist.clear()
        self.cmb_dist.addItem("كل الموزعين", None)
        for d in distributor_service.list_distributors():
            self.cmb_dist.addItem(d.name, d.id)
        if current is not None:
            idx = self.cmb_dist.findData(current)
            if idx >= 0:
                self.cmb_dist.setCurrentIndex(idx)
        self.cmb_dist.blockSignals(False)

    def refresh(self) -> None:
        self.refresh_distributors()
        flt = SubscriptionFilter(
            subscriber=self.inp_search.text().strip(),
            document_number=self.inp_docno.text().strip(),
            distributor_id=self.cmb_dist.currentData(),
            duration_months=self.cmb_dur.currentData(),
            documentation_type=self.cmb_type.currentData(),
        )
        if self.chk_dates.isChecked():
            qf = self.date_from.date()
            qt = self.date_to.date()
            flt.date_from = date(qf.year(), qf.month(), qf.day())
            flt.date_to = date(qt.year(), qt.month(), qt.day())
        self._rows = registration_service.list_subscriptions(flt)
        self._populate(self._rows)

    def _populate(self, rows: List[Subscription]) -> None:
        self.table.setRowCount(0)
        self._rows = rows
        for r in rows:
            row = self.table.rowCount()
            self.table.insertRow(row)
            values = [
                r.document_number,
                r.subscriber_name,
                pricing.duration_label(r.duration_months),
                f"{format_amount(r.price)} ₪",
                r.distributor_name,
                r.requesting_person or "—",
                r.documentation_type_enum.label_ar,
                r.registration_date.strftime("%Y-%m-%d"),
            ]
            for col, val in enumerate(values):
                item = QTableWidgetItem(str(val))
                if col in (2, 3, 6, 7):
                    item.setTextAlignment(Qt.AlignCenter)
                if col == 0:
                    item.setData(Qt.UserRole, r.id)
                self.table.setItem(row, col, item)
            self.table.setRowHeight(row, 38)
        total = sum(float(r.price) for r in rows)
        self.count_label.setText(
            f"{len(rows)} تسجيل · قيمة موثّقة {format_amount(total)} ₪"
        )
        self._update_actions()

    def _selected(self) -> Optional[Subscription]:
        row = self.table.currentRow()
        if row < 0 or row >= len(self._rows):
            return None
        return self._rows[row]

    def _update_actions(self) -> None:
        has = self._selected() is not None
        for b in (self.btn_open, self.btn_edit, self.btn_msg, self.btn_delete):
            b.setEnabled(has)

    def open_selected(self) -> None:
        sub = self._selected()
        if sub is None:
            return
        try:
            path = document_service.generate_for_id(sub.id)
            show_document(self, path, sub.document_number)
        except Exception as exc:
            QMessageBox.critical(self, "خطأ", f"تعذّر فتح المستند:\n{exc}")

    def edit_selected(self) -> None:
        sub = self._selected()
        if sub is None:
            return
        self.ctx.edit_subscription(sub.id)

    def message_selected(self) -> None:
        sub = self._selected()
        if sub is None:
            return
        self.ctx.show_message_dialog(sub)

    def delete_selected(self) -> None:
        sub = self._selected()
        if sub is None:
            return
        res = QMessageBox.question(
            self,
            "تأكيد الحذف",
            f"هل تريد حذف التسجيل {sub.document_number} للمشترك «{sub.subscriber_name}»؟\n"
            "لا يمكن التراجع عن هذه العملية.",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if res != QMessageBox.Yes:
            return
        try:
            registration_service.delete_subscription(sub.id)
        except Exception as exc:
            QMessageBox.critical(self, "خطأ", f"تعذّر الحذف:\n{exc}")
            return
        self.ctx.notify(f"تم حذف التسجيل {sub.document_number}")
        self.ctx.refresh_all()

    def on_show(self) -> None:
        self.refresh()
