"""WhatsApp message dialog: generate, edit, copy, save (never auto-send)."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPlainTextEdit,
    QVBoxLayout,
)

from app.models.subscription import Subscription
from app.services import message_generator, registration_service
from app.ui.components.common import make_button


class MessageDialog(QDialog):
    def __init__(self, subscription: Subscription, parent=None) -> None:
        super().__init__(parent)
        self.subscription = subscription
        self.setWindowTitle(f"رسالة واتساب — {subscription.document_number}")
        self.setLayoutDirection(Qt.RightToLeft)
        self.resize(560, 560)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 18, 18, 18)
        layout.setSpacing(10)

        title = QLabel(f"رسالة توثيق للاشتراك {subscription.document_number}")
        title.setStyleSheet("font-size:16px; font-weight:800;")
        layout.addWidget(title)

        hint = QLabel(
            "يمكنك تعديل الرسالة ثم نسخها ومشاركتها يدويًا. لا يرسل التطبيق أي رسائل تلقائيًا."
        )
        hint.setObjectName("CardMuted")
        hint.setWordWrap(True)
        layout.addWidget(hint)

        if subscription.source_message:
            layout.addWidget(QLabel("النص الأصلي (محفوظ):"))
            original = QPlainTextEdit(subscription.source_message)
            original.setReadOnly(True)
            original.setFixedHeight(70)
            layout.addWidget(original)

        layout.addWidget(QLabel("الرسالة الجاهزة:"))
        initial = subscription.whatsapp_message or message_generator.build_message(subscription)
        self.editor = QPlainTextEdit(initial)
        layout.addWidget(self.editor, 1)

        buttons = QHBoxLayout()
        copy_btn = make_button("نسخ إلى الحافظة", "primary")
        copy_btn.clicked.connect(self.copy_text)
        save_btn = make_button("حفظ في السجل", "secondary")
        save_btn.clicked.connect(self.save_message)
        close_btn = make_button("إغلاق", "ghost")
        close_btn.clicked.connect(self.accept)
        buttons.addWidget(copy_btn)
        buttons.addWidget(save_btn)
        buttons.addStretch(1)
        buttons.addWidget(close_btn)
        layout.addLayout(buttons)

    def copy_text(self) -> None:
        QApplication.clipboard().setText(self.editor.toPlainText())
        QMessageBox.information(self, "تم النسخ", "تم نسخ الرسالة إلى الحافظة.")

    def save_message(self) -> None:
        try:
            registration_service.set_whatsapp_message(
                self.subscription.id, self.editor.toPlainText()
            )
            self.subscription.whatsapp_message = self.editor.toPlainText()
        except Exception as exc:  # pragma: no cover
            QMessageBox.warning(self, "خطأ", f"تعذّر الحفظ:\n{exc}")
            return
        QMessageBox.information(self, "تم", "تم حفظ الرسالة في سجل التسجيل.")
