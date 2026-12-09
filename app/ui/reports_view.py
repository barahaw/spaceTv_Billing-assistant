"""Financial reports page with Excel / CSV / PDF export."""
from __future__ import annotations

from datetime import date
from pathlib import Path
from typing import List, Optional, Tuple

from PySide6.QtCore import QDate, Qt
from PySide6.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QDateEdit,
    QFileDialog,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMessageBox,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from app.core.config import PATHS
from app.services import registration_service, reporting_service
from app.services.pricing_service import format_amount
from app.services.registration_service import SubscriptionFilter
from app.ui.components.common import Card, PageHeader, StatCard, make_button


class ReportsPage(QWidget):
    def __init__(self, ctx, parent=None) -> None:
        super().__init__(parent)
        self.ctx = ctx
        self._summary = None
        self._rows = []
        self._build()
        self.refresh()

    def _build(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(26, 22, 26, 22)
        root.setSpacing(14)

        header = PageHeader(
            "التقارير المالية",
            "قيم التسجيلات الموثّقة خلال فترة — وليست مبالغ محصّلة.",
        )
        root.addWidget(header)

        # Filter card.
        filter_card = Card(padding=14)
        row = QHBoxLayout()
        row.setSpacing(8)
        self.cmb_preset = QComboBox()
        self.cmb_preset.addItem("الشهر الحالي", "month")
        self.cmb_preset.addItem("السنة الحالية", "year")
        self.cmb_preset.addItem("كل الفترات", "all")
        self.cmb_preset.addItem("نطاق مخصص", "custom")
        self.cmb_preset.currentIndexChanged.connect(self._preset_changed)

        self.date_from = QDateEdit()
        self.date_from.setCalendarPopup(True)
        self.date_from.setDisplayFormat("yyyy-MM-dd")
        self.date_from.setDate(QDate.currentDate().addMonths(-1))
        self.date_to = QDateEdit()
        self.date_to.setCalendarPopup(True)
        self.date_to.setDisplayFormat("yyyy-MM-dd")
        self.date_to.setDate(QDate.currentDate())

        apply_btn = make_button("تطبيق", "secondary")
        apply_btn.clicked.connect(self.refresh)

        row.addWidget(QLabel("الفترة:"))
        row.addWidget(self.cmb_preset)
        row.addWidget(QLabel("من:"))
        row.addWidget(self.date_from)
        row.addWidget(QLabel("إلى:"))
        row.addWidget(self.date_to)
        row.addWidget(apply_btn)
        row.addStretch(1)
        filter_card.add_layout(row)
        root.addWidget(filter_card)

        # Stats.
        cards = QHBoxLayout()
        cards.setSpacing(14)
        self.card_count = StatCard("عدد التسجيلات", "0", "", "#1E6FD9")
        self.card_value = StatCard("قيمة التسجيل الموثّقة", "0 ₪", "", "#1F9D63")
        self.card_six = StatCard("اشتراكات 6 شهور", "0", "", "#8B5CF6")
        self.card_year = StatCard("اشتراكات سنة", "0", "", "#E0A300")
        for c in (self.card_count, self.card_value, self.card_six, self.card_year):
            cards.addWidget(c)
        root.addLayout(cards)

        # Tables.
        tables = QHBoxLayout()
        tables.setSpacing(14)

        dist_card = Card()
        dt = QLabel("القيمة حسب الموزّع")
        dt.setObjectName("CardTitle")
        dist_card.add(dt)
        self.dist_table = QTableWidget(0, 3)
        self.dist_table.setHorizontalHeaderLabels(["الموزّع", "العدد", "القيمة الموثّقة"])
        self._setup_table(self.dist_table)
        self.dist_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        dist_card.add(self.dist_table)
        tables.addWidget(dist_card, 1)

        month_card = Card()
        mt = QLabel("التوزيع الشهري داخل الفترة")
        mt.setObjectName("CardTitle")
        month_card.add(mt)
        self.month_table = QTableWidget(0, 3)
        self.month_table.setHorizontalHeaderLabels(["الشهر", "العدد", "القيمة الموثّقة"])
        self._setup_table(self.month_table)
        self.month_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        month_card.add(self.month_table)
        tables.addWidget(month_card, 1)
        root.addLayout(tables, 1)

        # Exports.
        exports = QHBoxLayout()
        self.btn_excel = make_button("تصدير Excel", "primary")
        self.btn_excel.clicked.connect(self.export_excel)
        self.btn_csv = make_button("تصدير CSV", "secondary")
        self.btn_csv.clicked.connect(self.export_csv)
        self.btn_pdf = make_button("تصدير PDF", "secondary")
        self.btn_pdf.clicked.connect(self.export_pdf)
        exports.addWidget(self.btn_excel)
        exports.addWidget(self.btn_csv)
        exports.addWidget(self.btn_pdf)
        exports.addStretch(1)
        note = QLabel("تُصدَّر قيم التسجيلات الموثّقة فقط، دون أي بيانات مدفوعات.")
        note.setObjectName("CardMuted")
        exports.addWidget(note)
        root.addLayout(exports)

        self._preset_changed()

    @staticmethod
    def _setup_table(table: QTableWidget) -> None:
        table.setSelectionBehavior(QAbstractItemView.SelectRows)
        table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        table.setAlternatingRowColors(True)
        table.verticalHeader().setVisible(False)
        table.setColumnCount(table.columnCount())

    def _preset_changed(self) -> None:
        custom = self.cmb_preset.currentData() == "custom"
        self.date_from.setEnabled(custom)
        self.date_to.setEnabled(custom)

    def _range(self) -> Tuple[Optional[date], Optional[date]]:
        preset = self.cmb_preset.currentData()
        today = date.today()
        if preset == "month":
            return date(today.year, today.month, 1), today
        if preset == "year":
            return date(today.year, 1, 1), today
        if preset == "all":
            return None, None
        qf = self.date_from.date()
        qt = self.date_to.date()
        return (
            date(qf.year(), qf.month(), qf.day()),
            date(qt.year(), qt.month(), qt.day()),
        )

    def refresh(self) -> None:
        start, end = self._range()
        summary = reporting_service.period_summary(start, end)
        self._summary = summary
        self._rows = registration_service.list_subscriptions(
            SubscriptionFilter(date_from=start, date_to=end)
        )
        self.card_count.set_value(str(summary.count))
        self.card_value.set_value(f"{format_amount(summary.total_value)} ₪")
        self.card_six.set_value(str(summary.six_month_count))
        self.card_year.set_value(str(summary.year_count))

        self.dist_table.setRowCount(0)
        for name, count, value in summary.distributor_totals:
            r = self.dist_table.rowCount()
            self.dist_table.insertRow(r)
            for c, val in enumerate([name, str(count), f"{format_amount(value)} ₪"]):
                item = QTableWidgetItem(val)
                if c > 0:
                    item.setTextAlignment(Qt.AlignCenter)
                self.dist_table.setItem(r, c, item)
            self.dist_table.setRowHeight(r, 34)

        buckets: dict[str, List] = {}
        for row in self._rows:
            key = row.registration_date.strftime("%Y-%m")
            b = buckets.setdefault(key, [0, 0.0])
            b[0] += 1
            b[1] += float(row.price)
        self.month_table.setRowCount(0)
        for key in sorted(buckets):
            count, value = buckets[key]
            r = self.month_table.rowCount()
            self.month_table.insertRow(r)
            for c, val in enumerate([key, str(count), f"{format_amount(value)} ₪"]):
                item = QTableWidgetItem(val)
                if c > 0:
                    item.setTextAlignment(Qt.AlignCenter)
                self.month_table.setItem(r, c, item)
            self.month_table.setRowHeight(r, 34)

    def _default_name(self, ext: str) -> str:
        start, end = self._range()
        frm = start.strftime("%Y%m%d") if start else "all"
        to = end.strftime("%Y%m%d") if end else "now"
        return f"report_{frm}_{to}.{ext}"

    def _export_path(self, ext: str) -> Optional[Path]:
        PATHS.exports_dir.mkdir(parents=True, exist_ok=True)
        target, _ = QFileDialog.getSaveFileName(
            self, "حفظ التقرير", str(PATHS.exports_dir / self._default_name(ext)),
            f"*.{ext}",
        )
        return Path(target) if target else None

    def export_excel(self) -> None:
        path = self._export_path("xlsx")
        if path is None:
            return
        try:
            reporting_service.export_excel(path, self._rows, self._summary)
        except Exception as exc:
            QMessageBox.critical(self, "خطأ", f"تعذّر التصدير:\n{exc}")
            return
        self.ctx.notify(f"تم تصدير Excel إلى {path.name}")

    def export_csv(self) -> None:
        path = self._export_path("csv")
        if path is None:
            return
        try:
            reporting_service.export_csv(path, self._rows)
        except Exception as exc:
            QMessageBox.critical(self, "خطأ", f"تعذّر التصدير:\n{exc}")
            return
        self.ctx.notify(f"تم تصدير CSV إلى {path.name}")

    def export_pdf(self) -> None:
        path = self._export_path("pdf")
        if path is None:
            return
        try:
            from app.services.report_pdf import export_report_pdf

            export_report_pdf(path, self._summary, self._rows)
        except Exception as exc:
            QMessageBox.critical(self, "خطأ", f"تعذّر التصدير:\n{exc}")
            return
        self.ctx.notify(f"تم تصدير PDF إلى {path.name}")

    def on_show(self) -> None:
        self.refresh()
