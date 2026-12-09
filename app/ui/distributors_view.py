"""Distributor management with per-distributor history."""
from __future__ import annotations

from decimal import Decimal
from typing import List, Optional

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QAbstractItemView,
    QDialog,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from app.core import pricing
from app.models.distributor import Distributor
from app.services import distributor_service, registration_service
from app.services.pricing_service import format_amount
from app.services.registration_service import SubscriptionFilter
from app.ui.components.common import Card, PageHeader, make_button


class DistributorDialog(QDialog):
    def __init__(self, parent=None, distributor: Optional[Distributor] = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("تعديل موزّع" if distributor else "إضافة موزّع")
        self.setLayoutDirection(Qt.RightToLeft)
        self.setMinimumWidth(420)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 18, 18, 18)
        layout.setSpacing(10)

        layout.addWidget(QLabel("اسم الموزّع *"))
        self.inp_name = QLineEdit(distributor.name if distributor else "")
        self.inp_name.setPlaceholderText("مثال: عميد")
        layout.addWidget(self.inp_name)

        layout.addWidget(QLabel("ملاحظات"))
        self.txt_notes = QPlainTextEdit(distributor.notes if distributor else "")
        self.txt_notes.setFixedHeight(80)
        layout.addWidget(self.txt_notes)

        buttons = QHBoxLayout()
        buttons.addStretch(1)
        cancel = make_button("إلغاء", "ghost")
        cancel.clicked.connect(self.reject)
        save = make_button("حفظ", "primary")
        save.clicked.connect(self.accept)
        buttons.addWidget(cancel)
        buttons.addWidget(save)
        layout.addLayout(buttons)

    def values(self):
        return self.inp_name.text().strip(), self.txt_notes.toPlainText().strip()


class DistributorsPage(QWidget):
    def __init__(self, ctx, parent=None) -> None:
        super().__init__(parent)
        self.ctx = ctx
        self._rows: List[Distributor] = []
        self._build()
        self.refresh()

    def _build(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(26, 22, 26, 22)
        root.setSpacing(14)

        header = PageHeader("الموزعون", "إدارة الحسابات المسجّل عليها الاشتراكات.")
        add_btn = make_button("إضافة موزّع", "primary")
        add_btn.clicked.connect(self.add_distributor)
        header.add_action(add_btn)
        root.addWidget(header)

        search_card = Card(padding=14)
        row = QHBoxLayout()
        row.addWidget(QLabel("بحث:"))
        self.inp_search = QLineEdit()
        self.inp_search.setPlaceholderText("اسم الموزّع...")
        self.inp_search.textChanged.connect(self.refresh)
        row.addWidget(self.inp_search, 1)
        search_card.add_layout(row)
        root.addWidget(search_card)

        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(
            ["اسم الموزّع", "ملاحظات", "عدد الاشتراكات", "إجمالي القيمة الموثّقة"]
        )
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().setVisible(False)
        hv = self.table.horizontalHeader()
        hv.setSectionResizeMode(0, QHeaderView.Stretch)
        hv.setSectionResizeMode(1, QHeaderView.Stretch)
        hv.setSectionResizeMode(2, QHeaderView.ResizeToContents)
        hv.setSectionResizeMode(3, QHeaderView.ResizeToContents)
        self.table.itemSelectionChanged.connect(self._load_history)
        self.table.setMinimumHeight(220)
        root.addWidget(self.table, 1)

        actions = QHBoxLayout()
        self.btn_edit = make_button("تعديل", "secondary")
        self.btn_edit.clicked.connect(self.edit_distributor)
        self.btn_delete = make_button("حذف", "danger")
        self.btn_delete.clicked.connect(self.delete_distributor)
        actions.addWidget(self.btn_edit)
        actions.addWidget(self.btn_delete)
        actions.addStretch(1)
        self.total_label = QLabel("")
        self.total_label.setObjectName("CardMuted")
        actions.addWidget(self.total_label)
        root.addLayout(actions)

        hist_card = Card()
        hist_title = QLabel("سجل تسجيلات الموزّع المحدد")
        hist_title.setObjectName("CardTitle")
        hist_card.add(hist_title)
        self.hist_table = QTableWidget(0, 5)
        self.hist_table.setHorizontalHeaderLabels(
            ["رقم المستند", "اسم المشترك", "المدة", "القيمة", "التاريخ"]
        )
        self.hist_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.hist_table.setAlternatingRowColors(True)
        self.hist_table.verticalHeader().setVisible(False)
        hh = self.hist_table.horizontalHeader()
        hh.setSectionResizeMode(1, QHeaderView.Stretch)
        for i in (0, 2, 3, 4):
            hh.setSectionResizeMode(i, QHeaderView.ResizeToContents)
        self.hist_table.setMinimumHeight(180)
        hist_card.add(self.hist_table)
        self.hist_empty = QLabel("اختر موزّعًا لعرض سجلّه.")
        self.hist_empty.setObjectName("CardMuted")
        hist_card.add(self.hist_empty)
        root.addWidget(hist_card, 1)

    def refresh(self) -> None:
        search = self.inp_search.text().strip()
        stats = distributor_service.distributor_stats()
        if search:
            stats = [s for s in stats if search in s.distributor.name]
        self._rows = [s.distributor for s in stats]
        self.table.setRowCount(0)
        grand_count = 0
        grand_total = Decimal("0")
        for s in stats:
            row = self.table.rowCount()
            self.table.insertRow(row)
            values = [
                s.distributor.name,
                s.distributor.notes or "—",
                str(s.count),
                f"{format_amount(s.total_value)} ₪",
            ]
            for col, val in enumerate(values):
                item = QTableWidgetItem(val)
                if col >= 2:
                    item.setTextAlignment(Qt.AlignCenter)
                if col == 0:
                    item.setData(Qt.UserRole, s.distributor.id)
                self.table.setItem(row, col, item)
            grand_count += s.count
            grand_total += Decimal(str(s.total_value))
        self.total_label.setText(
            f"{len(stats)} موزّع · {grand_count} اشتراك · {format_amount(grand_total)} ₪"
        )
        self._load_history()

    def _selected(self) -> Optional[Distributor]:
        row = self.table.currentRow()
        if row < 0 or row >= len(self._rows):
            return None
        return self._rows[row]

    def _load_history(self) -> None:
        dist = self._selected()
        self.hist_table.setRowCount(0)
        enabled = dist is not None
        self.btn_edit.setEnabled(enabled)
        self.btn_delete.setEnabled(enabled)
        if dist is None:
            self.hist_empty.setText("اختر موزّعًا لعرض سجلّه.")
            self.hist_empty.setVisible(True)
            self.hist_table.setVisible(False)
            return
        subs = registration_service.list_subscriptions(
            SubscriptionFilter(distributor_id=dist.id)
        )
        if not subs:
            self.hist_empty.setText("لا توجد تسجيلات لهذا الموزّع.")
            self.hist_empty.setVisible(True)
            self.hist_table.setVisible(False)
            return
        self.hist_empty.setVisible(False)
        self.hist_table.setVisible(True)
        for r in subs:
            row = self.hist_table.rowCount()
            self.hist_table.insertRow(row)
            values = [
                r.document_number,
                r.subscriber_name,
                pricing.duration_label(r.duration_months),
                f"{format_amount(r.price)} ₪",
                r.registration_date.strftime("%Y-%m-%d"),
            ]
            for col, val in enumerate(values):
                item = QTableWidgetItem(str(val))
                if col != 1:
                    item.setTextAlignment(Qt.AlignCenter)
                self.hist_table.setItem(row, col, item)
            self.hist_table.setRowHeight(row, 34)

    def add_distributor(self) -> None:
        dlg = DistributorDialog(self)
        if dlg.exec() == QDialog.Accepted:
            name, notes = dlg.values()
            try:
                distributor_service.add_distributor(name, notes)
            except distributor_service.DistributorError as exc:
                QMessageBox.warning(self, "تنبيه", str(exc))
                return
            self.ctx.notify(f"تمت إضافة الموزّع «{name}»")
            self.ctx.refresh_all()

    def edit_distributor(self) -> None:
        dist = self._selected()
        if dist is None:
            return
        dlg = DistributorDialog(self, dist)
        if dlg.exec() == QDialog.Accepted:
            name, notes = dlg.values()
            try:
                distributor_service.update_distributor(dist.id, name, notes)
            except distributor_service.DistributorError as exc:
                QMessageBox.warning(self, "تنبيه", str(exc))
                return
            self.ctx.notify("تم تحديث بيانات الموزّع")
            self.ctx.refresh_all()

    def delete_distributor(self) -> None:
        dist = self._selected()
        if dist is None:
            return
        res = QMessageBox.question(
            self,
            "تأكيد الحذف",
            f"هل تريد حذف الموزّع «{dist.name}»؟",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if res != QMessageBox.Yes:
            return
        try:
            distributor_service.delete_distributor(dist.id)
        except distributor_service.DistributorError as exc:
            QMessageBox.warning(self, "لا يمكن الحذف", str(exc))
            return
        self.ctx.notify("تم حذف الموزّع")
        self.ctx.refresh_all()

    def on_show(self) -> None:
        self.refresh()
