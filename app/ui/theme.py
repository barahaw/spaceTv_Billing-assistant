"""Light / dark theme tokens and Qt stylesheet builder."""
from __future__ import annotations

from dataclasses import dataclass

from PySide6.QtGui import QFont
from PySide6.QtWidgets import QApplication


@dataclass(frozen=True)
class Theme:
    name: str
    window: str
    sidebar: str
    sidebar_hover: str
    sidebar_active: str
    sidebar_text: str
    sidebar_muted: str
    surface: str
    surface_alt: str
    text: str
    muted: str
    border: str
    accent: str
    accent_hover: str
    accent_text: str
    danger: str
    danger_hover: str
    success: str
    input_bg: str
    table_alt: str


LIGHT = Theme(
    name="light",
    window="#EDF1F7",
    sidebar="#111E2E",
    sidebar_hover="#1B2C40",
    sidebar_active="#1E6FD9",
    sidebar_text="#DCE6F2",
    sidebar_muted="#8FA1B6",
    surface="#FFFFFF",
    surface_alt="#F6F9FC",
    text="#1B2733",
    muted="#5B6B80",
    border="#E2E7EF",
    accent="#1E6FD9",
    accent_hover="#1A61C2",
    accent_text="#FFFFFF",
    danger="#D64545",
    danger_hover="#B93A3A",
    success="#1F9D63",
    input_bg="#FFFFFF",
    table_alt="#F7FAFD",
)

DARK = Theme(
    name="dark",
    window="#0E151E",
    sidebar="#0A111A",
    sidebar_hover="#16202E",
    sidebar_active="#2E7BE0",
    sidebar_text="#D6E1EE",
    sidebar_muted="#7F91A6",
    surface="#17212E",
    surface_alt="#1D2937",
    text="#E6EDF6",
    muted="#93A2B4",
    border="#283444",
    accent="#3D8BFD",
    accent_hover="#5A9DFF",
    accent_text="#08111C",
    danger="#E06A6A",
    danger_hover="#F08282",
    success="#39B77B",
    input_bg="#121B25",
    table_alt="#1B2735",
)

THEMES = {"light": LIGHT, "dark": DARK}


def get_theme(name: str) -> Theme:
    return THEMES.get((name or "light").lower(), LIGHT)


def build_stylesheet(t: Theme) -> str:
    return f"""
    * {{
        font-family: "Segoe UI", "Tahoma", "Arial";
        font-size: 13px;
    }}
    QWidget {{
        background-color: {t.window};
        color: {t.text};
    }}
    QLabel {{ background: transparent; }}

    /* Sidebar */
    #Sidebar {{
        background-color: {t.sidebar};
        border: none;
    }}
    #BrandTitle {{ color: #FFFFFF; font-size: 17px; font-weight: 700; }}
    #BrandSub {{ color: {t.sidebar_muted}; font-size: 11px; }}
    #SidebarSection {{ color: {t.sidebar_muted}; font-size: 10.5px; font-weight: 600; }}

    QPushButton[nav="true"] {{
        background: transparent;
        color: {t.sidebar_text};
        text-align: right;
        padding: 11px 16px;
        border: none;
        border-radius: 9px;
        font-size: 13.5px;
        font-weight: 600;
    }}
    QPushButton[nav="true"]:hover {{
        background-color: {t.sidebar_hover};
    }}
    QPushButton[nav="true"]:checked {{
        background-color: {t.sidebar_active};
        color: #FFFFFF;
    }}

    /* Page header */
    #PageTitle {{ font-size: 22px; font-weight: 700; color: {t.text}; }}
    #PageSubtitle {{ font-size: 12.5px; color: {t.muted}; }}

    /* Cards */
    #Card {{
        background-color: {t.surface};
        border: 1px solid {t.border};
        border-radius: 14px;
    }}
    #CardTitle {{ font-size: 14.5px; font-weight: 700; color: {t.text}; }}
    #CardMuted {{ font-size: 12px; color: {t.muted}; }}
    #StatValue {{ font-size: 26px; font-weight: 800; color: {t.text}; }}
    #StatLabel {{ font-size: 12.5px; color: {t.muted}; font-weight: 600; }}
    #StatHint {{ font-size: 11px; color: {t.muted}; }}
    #AccentStrip {{ border-radius: 3px; background: {t.accent}; }}

    /* Inputs */
    QLineEdit, QComboBox, QDateEdit, QSpinBox, QDoubleSpinBox, QTextEdit, QPlainTextEdit {{
        background-color: {t.input_bg};
        border: 1px solid {t.border};
        border-radius: 9px;
        padding: 8px 10px;
        color: {t.text};
        selection-background-color: {t.accent};
        selection-color: {t.accent_text};
    }}
    QLineEdit:focus, QComboBox:focus, QDateEdit:focus, QSpinBox:focus,
    QTextEdit:focus, QPlainTextEdit:focus {{
        border: 1px solid {t.accent};
    }}
    QComboBox::drop-down {{ border: none; width: 24px; }}
    QComboBox QAbstractItemView {{
        background-color: {t.surface};
        color: {t.text};
        border: 1px solid {t.border};
        selection-background-color: {t.accent};
        selection-color: {t.accent_text};
        outline: none;
    }}
    QDateEdit::drop-down, QSpinBox::up-button, QSpinBox::down-button {{ width: 18px; }}

    /* Buttons */
    QPushButton {{
        background-color: {t.surface_alt};
        color: {t.text};
        border: 1px solid {t.border};
        border-radius: 9px;
        padding: 9px 16px;
        font-weight: 600;
    }}
    QPushButton:hover {{ background-color: {t.window}; }}
    QPushButton[kind="primary"] {{
        background-color: {t.accent};
        color: {t.accent_text};
        border: 1px solid {t.accent};
    }}
    QPushButton[kind="primary"]:hover {{ background-color: {t.accent_hover}; border-color: {t.accent_hover}; }}
    QPushButton[kind="danger"] {{
        background-color: transparent;
        color: {t.danger};
        border: 1px solid {t.danger};
    }}
    QPushButton[kind="danger"]:hover {{ background-color: {t.danger}; color: #FFFFFF; }}
    QPushButton[kind="ghost"] {{
        background: transparent; border: none; color: {t.accent}; padding: 6px 8px;
    }}
    QPushButton[kind="ghost"]:hover {{ text-decoration: underline; }}
    QPushButton:disabled {{ opacity: 0.5; color: {t.muted}; }}

    /* Tables */
    QTableWidget, QTableView {{
        background-color: {t.surface};
        alternate-background-color: {t.table_alt};
        border: 1px solid {t.border};
        border-radius: 12px;
        gridline-color: {t.border};
        selection-background-color: {t.accent};
        selection-color: {t.accent_text};
        color: {t.text};
    }}
    QHeaderView::section {{
        background-color: {t.surface_alt};
        color: {t.muted};
        border: none;
        border-bottom: 1px solid {t.border};
        padding: 9px 8px;
        font-weight: 700;
    }}
    QTableCornerButton::section {{ background-color: {t.surface_alt}; border: none; }}

    /* Scrollbars */
    QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px; }}
    QScrollBar::handle:vertical {{ background: {t.border}; border-radius: 5px; min-height: 28px; }}
    QScrollBar::handle:vertical:hover {{ background: {t.muted}; }}
    QScrollBar:horizontal {{ background: transparent; height: 10px; margin: 2px; }}
    QScrollBar::handle:horizontal {{ background: {t.border}; border-radius: 5px; min-width: 28px; }}
    QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; width: 0; }}
    QScrollBar::add-page, QScrollBar::sub-page {{ background: transparent; }}

    QGroupBox {{
        border: 1px solid {t.border}; border-radius: 12px; margin-top: 14px; padding-top: 8px;
        font-weight: 700; color: {t.text};
    }}
    QGroupBox::title {{ subcontrol-origin: margin; right: 14px; padding: 0 4px; }}

    QToolTip {{
        background-color: {t.sidebar}; color: #FFFFFF; border: none; padding: 6px 8px; border-radius: 6px;
    }}
    QMessageBox {{ background-color: {t.surface}; }}
    QDialog {{ background-color: {t.window}; }}
    QSplitter::handle {{ background: {t.border}; }}
    """


def apply_theme(app: QApplication, name: str) -> Theme:
    t = get_theme(name)
    app.setStyleSheet(build_stylesheet(t))
    font = QFont("Segoe UI", 10)
    app.setFont(font)
    return t


def set_theme_on_widget(widget, name: str) -> Theme:
    t = get_theme(name)
    widget.setStyleSheet(build_stylesheet(t))
    return t
