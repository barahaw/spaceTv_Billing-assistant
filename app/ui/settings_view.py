"""Application settings page."""
from __future__ import annotations

import os
import sys

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QFileDialog,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from app.core.config import PATHS
from app.services import backup_service
from app.services.settings_service import default_settings, settings_service
from app.ui.components.common import Card, PageHeader, make_button


class SettingsPage(QWidget):
    def __init__(self, ctx, parent=None) -> None:
        super().__init__(parent)
        self.ctx = ctx
        self.inputs: dict[str, QWidget] = {}
        self._build()
        self.load_settings()

    def _line(self, key: str) -> QLineEdit:
        le = QLineEdit()
        self.inputs[key] = le
        return le

    def _card(self, title: str) -> tuple[Card, QFormLayout]:
        card = Card()
        t = QLabel(title)
        t.setObjectName("CardTitle")
        card.add(t)
        form = QFormLayout()
        form.setHorizontalSpacing(16)
        form.setVerticalSpacing(10)
        form.setLabelAlignment(Qt.AlignRight | Qt.AlignVCenter)
        card.add_layout(form)
        return card, form

    def _build(self) -> None:
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        outer.addWidget(scroll)
        content = QWidget()
        scroll.setWidget(content)
        root = QVBoxLayout(content)
        root.setContentsMargins(26, 22, 26, 24)
        root.setSpacing(14)

        header = PageHeader("الإعدادات", "تخصيص التطبيق والمستندات. تُحفظ جميع الإعدادات محليًا.")
        save_btn = make_button("حفظ الإعدادات", "primary")
        save_btn.clicked.connect(self.save_settings)
        header.add_action(save_btn)
        root.addWidget(header)

        # General
        general, form = self._card("عام")
        form.addRow("اسم التطبيق:", self._line("app_name"))
        self.theme_combo = QComboBox()
        self.theme_combo.addItem("فاتح", "light")
        self.theme_combo.addItem("داكن", "dark")
        self.inputs["theme"] = self.theme_combo
        form.addRow("المظهر:", self.theme_combo)

        self.font_combo = QComboBox()
        self.font_combo.addItem("Amiri (مضمّن)", "Amiri")
        self.inputs["arabic_font"] = self.font_combo
        form.addRow("خط المستند:", self.font_combo)

        currency = QLineEdit("ILS — شيكل (₪)")
        currency.setReadOnly(True)
        form.addRow("العملة:", currency)
        root.addWidget(general)

        # Documents
        docs, form = self._card("المستندات")
        logo_row = QWidget()
        logo_lay = QHBoxLayout(logo_row)
        logo_lay.setContentsMargins(0, 0, 0, 0)
        self.inputs["logo_path"] = QLineEdit()
        logo_lay.addWidget(self.inputs["logo_path"], 1)
        browse_logo = make_button("اختيار...", "secondary")
        browse_logo.clicked.connect(self.browse_logo)
        logo_lay.addWidget(browse_logo)
        form.addRow("شعار التطبيق:", logo_row)

        self.inputs["document_title_ar"] = QLineEdit()
        form.addRow("عنوان المستند:", self.inputs["document_title_ar"])

        self.inputs["document_number_format"] = QLineEdit()
        fmt_hint = QLabel("استخدم {year} للسنة و {seq:04d} للتسلسل.")
        fmt_hint.setObjectName("CardMuted")
        form.addRow("تنسيق رقم المستند:", self.inputs["document_number_format"])
        form.addRow("", fmt_hint)

        out_row = QWidget()
        out_lay = QHBoxLayout(out_row)
        out_lay.setContentsMargins(0, 0, 0, 0)
        self.inputs["pdf_output_dir"] = QLineEdit()
        out_lay.addWidget(self.inputs["pdf_output_dir"], 1)
        browse_out = make_button("اختيار...", "secondary")
        browse_out.clicked.connect(lambda: self.browse_dir("pdf_output_dir"))
        out_lay.addWidget(browse_out)
        form.addRow("مجلد حفظ PDF:", out_row)

        self.inputs["footer_text"] = QPlainTextEdit()
        self.inputs["footer_text"].setFixedHeight(60)
        form.addRow("نص تذييل المستند:", self.inputs["footer_text"])

        self.inputs["finance_signature_label"] = QLineEdit()
        form.addRow("عنوان خانة التوقيع:", self.inputs["finance_signature_label"])
        root.addWidget(docs)

        # Company
        company, form = self._card("معلومات الشركة (اختياري — تظهر في المستند فقط إن أُدخلت)")
        for key, label in [
            ("company_name", "اسم الشركة:"),
            ("company_subtitle", "وصف مختصر:"),
            ("company_phone", "الهاتف:"),
            ("company_email", "البريد الإلكتروني:"),
            ("company_tax_id", "الرقم الضريبي:"),
        ]:
            self.inputs[key] = QLineEdit()
            form.addRow(label, self.inputs[key])
        self.inputs["company_address"] = QLineEdit()
        form.addRow("العنوان:", self.inputs["company_address"])
        root.addWidget(company)

        # Backup
        backup, form = self._card("النسخ الاحتياطي والبيانات")
        bdir_row = QWidget()
        bdir_lay = QHBoxLayout(bdir_row)
        bdir_lay.setContentsMargins(0, 0, 0, 0)
        self.inputs["backup_dir"] = QLineEdit()
        bdir_lay.addWidget(self.inputs["backup_dir"], 1)
        browse_bdir = make_button("اختيار...", "secondary")
        browse_bdir.clicked.connect(lambda: self.browse_dir("backup_dir"))
        bdir_lay.addWidget(browse_bdir)
        form.addRow("مجلد النسخ الاحتياطي:", bdir_row)

        backup_actions = QHBoxLayout()
        backup_btn = make_button("نسخ احتياطي الآن", "primary")
        backup_btn.clicked.connect(self.backup_now)
        restore_btn = make_button("استعادة نسخة", "secondary")
        restore_btn.clicked.connect(self.restore_backup)
        open_data_btn = make_button("فتح مجلد البيانات", "ghost")
        open_data_btn.clicked.connect(self.open_data_folder)
        backup_actions.addWidget(backup_btn)
        backup_actions.addWidget(restore_btn)
        backup_actions.addWidget(open_data_btn)
        backup_actions.addStretch(1)
        form.addRow("", self._wrap_layout(backup_actions))
        root.addWidget(backup)
        root.addStretch(1)

    @staticmethod
    def _wrap_layout(layout) -> QWidget:
        w = QWidget()
        w.setLayout(layout)
        return w

    def browse_logo(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "اختيار الشعار", "", "Images (*.png *.jpg *.jpeg *.bmp)"
        )
        if path:
            self.inputs["logo_path"].setText(path)

    def browse_dir(self, key: str) -> None:
        path = QFileDialog.getExistingDirectory(self, "اختيار مجلد")
        if path:
            self.inputs[key].setText(path)

    def load_settings(self) -> None:
        values = settings_service.all()
        defaults = default_settings()
        for key, widget in self.inputs.items():
            value = values.get(key, defaults.get(key, ""))
            if isinstance(widget, QComboBox):
                idx = widget.findData(value)
                if idx >= 0:
                    widget.setCurrentIndex(idx)
            elif isinstance(widget, QPlainTextEdit):
                widget.setPlainText(value)
            elif isinstance(widget, QLineEdit):
                widget.setText(value)

    def _collect(self) -> dict:
        result = {}
        for key, widget in self.inputs.items():
            if isinstance(widget, QComboBox):
                result[key] = widget.currentData()
            elif isinstance(widget, QPlainTextEdit):
                result[key] = widget.toPlainText()
            elif isinstance(widget, QLineEdit):
                result[key] = widget.text().strip()
        return result

    def save_settings(self) -> None:
        values = self._collect()
        fmt = values.get("document_number_format", "")
        if "{year}" not in fmt or "{seq" not in fmt:
            QMessageBox.warning(
                self,
                "تنسيق غير صالح",
                "تنسيق رقم المستند يجب أن يحتوي على {year} و {seq:04d}.",
            )
            return
        try:
            settings_service.save_all(values)
        except Exception as exc:
            QMessageBox.critical(self, "خطأ", f"تعذّر حفظ الإعدادات:\n{exc}")
            return
        self.ctx.apply_theme(values.get("theme", "light"))
        self.ctx.notify("تم حفظ الإعدادات")
        self.ctx.refresh_all()

    def backup_now(self) -> None:
        try:
            path = backup_service.backup_now()
        except Exception as exc:
            QMessageBox.critical(self, "خطأ", f"تعذّر إنشاء النسخة الاحتياطية:\n{exc}")
            return
        QMessageBox.information(self, "تم", f"تم إنشاء نسخة احتياطية:\n{path}")

    def restore_backup(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "اختيار نسخة احتياطية", str(PATHS.backups_dir), "Backup (*.zip)"
        )
        if not path:
            return
        res = QMessageBox.question(
            self,
            "تأكيد الاستعادة",
            "سيتم استبدال قاعدة البيانات الحالية بمحتوى النسخة الاحتياطية.\n"
            "سيتم إنشاء نسخة احتياطية تلقائية قبل الاستعادة. هل تريد المتابعة؟",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if res != QMessageBox.Yes:
            return
        try:
            backup_service.restore_backup(path)
        except Exception as exc:
            QMessageBox.critical(self, "خطأ", f"تعذّرت الاستعادة:\n{exc}")
            return
        settings_service.reload()
        self.load_settings()
        self.ctx.apply_theme(settings_service.get("theme", "light"))
        self.ctx.refresh_all()
        QMessageBox.information(self, "تم", "تمت استعادة النسخة الاحتياطية بنجاح.")

    def open_data_folder(self) -> None:
        if sys.platform.startswith("win"):
            os.startfile(str(PATHS.data_dir))  # type: ignore[attr-defined]
        else:
            QMessageBox.information(self, "مجلد البيانات", str(PATHS.data_dir))

    def on_show(self) -> None:
        self.load_settings()
