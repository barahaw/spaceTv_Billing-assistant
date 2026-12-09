"""Generated documents browser (الفواتير والمستندات)."""
from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import List, Optional

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QAbstractItemView,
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

from app.models.subscription import Subscription
from app.services import document_service, registration_service
from app.services.registration_service import SubscriptionFilter
from app.services.settings_service import settings_service
from app.ui.components.common import Card, PageHeader, make_button
from app.ui.document_preview import show_document


class DocumentsPage(QWidget):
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

        header = PageHeader(
            "الفواتير والمستندات",
            "فتح وإعادة توليد المستندات A4 المحفوظة محليًا.",
        )
        folder_btn = make_button("فتح مجلد المستندات", "secondary")
        folder_btn.clicked.connect(self.open_folder)
        header.add_action(folder_btn)
        root.addWidget(header)

        search_card = Card(padding=14)
        row = QHBoxLayout()
        row.addWidget(QLabel("بحث:"))
        self.inp_search = QLineEdit()
        self.inp_search.setPlaceholderText("اسم المشترك أو رقم المستند...")
        self.inp_search.textChanged.connect(self.refresh)
        row.addWidget(self.inp_search, 1)
        search_card.add_layout(row)
        root.addWidget(search_card)

        self.table = QTableWidget(0, 5)
        self.table.setHorizontalHeaderLabels(
            ["رقم المستند", "اسم المشترك", "الموزّع", "تاريخ التسجيل", "حالة الملف"]
        )
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().setVisible(False)
        hv = self.table.horizontalHeader()
        hv.setSectionResizeMode(1, QHeaderView.Stretch)
        for i in (0, 2, 3, 4):
            hv.setSectionResizeMode(i, QHeaderView.ResizeToContents)
        self.table.itemSelectionChanged.connect(self._update_actions)
        self.table.doubleClicked.connect(lambda *_: self.open_selected())
        root.addWidget(self.table, 1)

        actions = QHBoxLayout()
        self.btn_open = make_button("فتح المستند", "primary")
        self.btn_open.clicked.connect(self.open_selected)
        self.btn_regen = make_button("إعادة توليد PDF", "secondary")
        self.btn_regen.clicked.connect(self.regenerate_selected)
        self.btn_folder = make_button("عرض في المجلد", "ghost")
        self.btn_folder.clicked.connect(self.reveal_selected)
        actions.addWidget(self.btn_open)
        actions.addWidget(self.btn_regen)
        actions.addWidget(self.btn_folder)
        actions.addStretch(1)
        self.count_label = QLabel("")
        self.count_label.setObjectName("CardMuted")
        actions.addWidget(self.count_label)
        root.addLayout(actions)
        self._update_actions()

    def refresh(self) -> None:
        text = self.inp_search.text().strip()
        flt = SubscriptionFilter()
        if text:
            # Search matches either subscriber name or document number.
            rows = registration_service.list_subscriptions(
                SubscriptionFilter(subscriber=text)
            )
            rows += [
                r
                for r in registration_service.list_subscriptions(
                    SubscriptionFilter(document_number=text)
                )
                if r.id not in {x.id for x in rows}
            ]
            # Preserve ordering by date desc.
            rows.sort(key=lambda r: (r.registration_date, r.id), reverse=True)
            self._rows = rows
        else:
            self._rows = registration_service.list_subscriptions(flt)
        self._populate()

    def _populate(self) -> None:
        self.table.setRowCount(0)
        for r in self._rows:
            row = self.table.rowCount()
            self.table.insertRow(row)
            exists = bool(r.generated_document_path) and Path(r.generated_document_path).exists()
            status = "متوفر" if exists else ("غير موجود" if r.generated_document_path else "لم يُولَّد")
            values = [
                r.document_number,
                r.subscriber_name,
                r.distributor_name,
                r.registration_date.strftime("%Y-%m-%d"),
                status,
            ]
            for col, val in enumerate(values):
                item = QTableWidgetItem(str(val))
                if col != 1:
                    item.setTextAlignment(Qt.AlignCenter)
                if col == 0:
                    item.setData(Qt.UserRole, r.id)
                self.table.setItem(row, col, item)
            self.table.setRowHeight(row, 36)
        self.count_label.setText(f"{len(self._rows)} مستند")
        self._update_actions()

    def _selected(self) -> Optional[Subscription]:
        row = self.table.currentRow()
        if row < 0 or row >= len(self._rows):
            return None
        return self._rows[row]

    def _update_actions(self) -> None:
        has = self._selected() is not None
        for b in (self.btn_open, self.btn_regen, self.btn_folder):
            b.setEnabled(has)

    def open_selected(self) -> None:
        sub = self._selected()
        if sub is None:
            return
        try:
            path = document_service.generate_for_id(sub.id)
            show_document(self, path, sub.document_number)
            self.refresh()
        except Exception as exc:
            QMessageBox.critical(self, "خطأ", f"تعذّر فتح المستند:\n{exc}")

    def regenerate_selected(self) -> None:
        sub = self._selected()
        if sub is None:
            return
        try:
            path = document_service.generate_for_id(sub.id)
        except Exception as exc:
            QMessageBox.critical(self, "خطأ", f"تعذّرت إعادة التوليد:\n{exc}")
            return
        self.ctx.notify(f"تمت إعادة توليد {sub.document_number}")
        self.refresh()

    def reveal_selected(self) -> None:
        sub = self._selected()
        if sub is None:
            return
        if not sub.generated_document_path:
            try:
                document_service.generate_for_id(sub.id)
                sub = registration_service.get_subscription(sub.id)
            except Exception as exc:
                QMessageBox.critical(self, "خطأ", str(exc))
                return
        path = Path(sub.generated_document_path)
        if not path.exists():
            QMessageBox.warning(self, "غير موجود", "لم يتم العثور على ملف المستند.")
            return
        if sys.platform.startswith("win"):
            os.startfile(str(path.parent))  # type: ignore[attr-defined]
        else:
            os.startfile(str(path))  # type: ignore[attr-defined]

    def open_folder(self) -> None:
        from app.core.config import PATHS

        raw = settings_service.get("pdf_output_dir", "") or str(PATHS.documents_dir)
        base = Path(raw)
        if not base.exists():
            base = PATHS.documents_dir
        if sys.platform.startswith("win"):
            os.startfile(str(base))  # type: ignore[attr-defined]
        else:
            QMessageBox.information(self, "المجلد", f"مسار المستندات:\n{base}")

    def on_show(self) -> None:
        self.refresh()
