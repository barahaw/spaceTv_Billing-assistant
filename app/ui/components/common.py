"""Reusable UI building blocks."""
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


def make_button(text: str, kind: str | None = None, tooltip: str | None = None) -> QPushButton:
    btn = QPushButton(text)
    btn.setCursor(Qt.PointingHandCursor)
    if kind:
        btn.setProperty("kind", kind)
    if tooltip:
        btn.setToolTip(tooltip)
    return btn


def hline() -> QFrame:
    line = QFrame()
    line.setFixedHeight(1)
    line.setStyleSheet("background: rgba(120,140,170,0.25); border: none;")
    return line


class Card(QFrame):
    """Rounded surface card with a vertical layout."""

    def __init__(self, parent: QWidget | None = None, padding: int = 18) -> None:
        super().__init__(parent)
        self.setObjectName("Card")
        self._layout = QVBoxLayout(self)
        self._layout.setContentsMargins(padding, padding, padding, padding)
        self._layout.setSpacing(10)

    def body(self) -> QVBoxLayout:
        return self._layout

    def add(self, widget: QWidget) -> None:
        self._layout.addWidget(widget)

    def add_layout(self, layout) -> None:
        self._layout.addLayout(layout)


class StatCard(Card):
    def __init__(
        self,
        label: str,
        value: str,
        hint: str = "",
        accent: str = "#1E6FD9",
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent, padding=16)
        self._layout.setSpacing(6)

        top = QHBoxLayout()
        top.setSpacing(8)
        strip = QFrame()
        strip.setFixedSize(4, 18)
        strip.setStyleSheet(f"background: {accent}; border-radius: 2px;")
        top.addWidget(strip)
        self._label = QLabel(label)
        self._label.setObjectName("StatLabel")
        top.addWidget(self._label)
        top.addStretch(1)
        self._layout.addLayout(top)

        self._value = QLabel(value)
        self._value.setObjectName("StatValue")
        self._layout.addWidget(self._value)

        self._hint = QLabel(hint)
        self._hint.setObjectName("StatHint")
        self._hint.setWordWrap(True)
        self._layout.addWidget(self._hint)

    def set_value(self, value: str, hint: str | None = None) -> None:
        self._value.setText(value)
        if hint is not None:
            self._hint.setText(hint)


class PageHeader(QWidget):
    def __init__(self, title: str, subtitle: str = "", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(12)

        text_col = QVBoxLayout()
        text_col.setSpacing(2)
        self.title = QLabel(title)
        self.title.setObjectName("PageTitle")
        text_col.addWidget(self.title)
        if subtitle:
            self.subtitle = QLabel(subtitle)
            self.subtitle.setObjectName("PageSubtitle")
            self.subtitle.setWordWrap(True)
            text_col.addWidget(self.subtitle)
        row.addLayout(text_col)
        row.addStretch(1)

        self.actions = QHBoxLayout()
        self.actions.setSpacing(8)
        row.addLayout(self.actions)

    def add_action(self, widget: QWidget) -> None:
        self.actions.addWidget(widget)


class BarRow(QWidget):
    """A simple horizontal bar for breakdown lists."""

    def __init__(self, name: str, count: int, value: str, fraction: float, accent: str = "#1E6FD9", parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 2, 0, 2)
        layout.setSpacing(5)

        header = QHBoxLayout()
        name_lbl = QLabel(name)
        name_lbl.setStyleSheet("font-weight:700;")
        header.addWidget(name_lbl)
        header.addStretch(1)
        meta = QLabel(f"{count} اشتراك · {value}")
        meta.setObjectName("CardMuted")
        header.addWidget(meta)
        layout.addLayout(header)

        track = QFrame()
        track.setFixedHeight(8)
        track.setStyleSheet("background: rgba(120,140,170,0.18); border-radius: 4px;")
        track.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        inner = QHBoxLayout(track)
        inner.setContentsMargins(0, 0, 0, 0)
        fill = QFrame()
        fill.setStyleSheet(f"background: {accent}; border-radius: 4px;")
        fill.setMaximumWidth(max(4, int(fraction * 1000)))
        fill.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        # Use stretch ratio to express fraction.
        left = QWidget()
        left.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        inner.addWidget(fill, int(max(fraction, 0.02) * 100))
        inner.addWidget(left, int((1 - max(fraction, 0.02)) * 100))
        layout.addWidget(track)


def clear_layout(layout) -> None:
    while layout.count():
        item = layout.takeAt(0)
        w = item.widget()
        if w is not None:
            w.deleteLater()
        elif item.layout() is not None:
            clear_layout(item.layout())
