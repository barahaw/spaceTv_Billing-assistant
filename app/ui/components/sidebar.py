"""Application sidebar navigation."""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QButtonGroup,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from app import __version__

NAV_ITEMS = [
    ("dashboard", "لوحة التحكم"),
    ("new", "تسجيل اشتراك جديد"),
    ("history", "سجل الاشتراكات"),
    ("distributors", "الموزعون"),
    ("documents", "الفواتير والمستندات"),
    ("reports", "التقارير المالية"),
    ("settings", "الإعدادات"),
]


class Sidebar(QFrame):
    navigate = Signal(str)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("Sidebar")
        self.setFixedWidth(242)
        self._buttons: dict[str, QPushButton] = {}

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 20, 16, 16)
        layout.setSpacing(6)

        # Brand block.
        brand = QHBoxLayout()
        brand.setSpacing(10)
        badge = QLabel("STV")
        badge.setFixedSize(42, 42)
        badge.setAlignment(Qt.AlignCenter)
        badge.setStyleSheet(
            "background: #1E6FD9; color: white; border-radius: 11px;"
            "font-weight: 800; font-size: 14px;"
        )
        brand.addWidget(badge)
        brand_text = QVBoxLayout()
        brand_text.setSpacing(0)
        title = QLabel("سبيس تڤ")
        title.setObjectName("BrandTitle")
        sub = QLabel("مساعد الفوترة")
        sub.setObjectName("BrandSub")
        brand_text.addWidget(title)
        brand_text.addWidget(sub)
        brand.addLayout(brand_text)
        brand.addStretch(1)
        layout.addLayout(brand)

        layout.addSpacing(18)
        section = QLabel("القائمة الرئيسية")
        section.setObjectName("SidebarSection")
        layout.addWidget(section)
        layout.addSpacing(4)

        self._group = QButtonGroup(self)
        self._group.setExclusive(True)
        for key, label in NAV_ITEMS:
            btn = QPushButton(label)
            btn.setProperty("nav", "true")
            btn.setCheckable(True)
            btn.setCursor(Qt.PointingHandCursor)
            btn.clicked.connect(lambda _=False, k=key: self.navigate.emit(k))
            self._group.addButton(btn)
            self._buttons[key] = btn
            layout.addWidget(btn)

        layout.addStretch(1)

        footer = QLabel(f"الإصدار {__version__} · يعمل دون اتصال")
        footer.setObjectName("BrandSub")
        footer.setWordWrap(True)
        layout.addWidget(footer)

    def set_active(self, key: str) -> None:
        btn = self._buttons.get(key)
        if btn is not None:
            btn.setChecked(True)

    def set_offline_note(self, text: str) -> None:
        pass
