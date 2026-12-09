"""Main application window: sidebar + stacked pages + shared context."""
from __future__ import annotations

from typing import Dict, Optional

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QApplication,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMessageBox,
    QStackedWidget,
    QWidget,
)

from app.services import document_service, registration_service
from app.services.settings_service import settings_service
from app.ui.dashboard import DashboardPage
from app.ui.distributors_view import DistributorsPage
from app.ui.documents_view import DocumentsPage
from app.ui.history_view import HistoryPage
from app.ui.message_dialog import MessageDialog
from app.ui.registration_form import RegistrationPage
from app.ui.reports_view import ReportsPage
from app.ui.settings_view import SettingsPage
from app.ui.components.sidebar import Sidebar
from app.ui.theme import apply_theme
from app.utils.logging_config import get_logger

logger = get_logger("space_tv.ui")


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setLayoutDirection(Qt.RightToLeft)
        self.setWindowTitle("Space TV Billing Assistant — مساعد الفوترة")
        self.resize(1280, 820)
        self.setMinimumSize(1080, 700)

        central = QWidget()
        self.setCentralWidget(central)
        layout = QHBoxLayout(central)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        self.sidebar = Sidebar()
        self.sidebar.navigate.connect(self.navigate)
        layout.addWidget(self.sidebar)

        self.stack = QStackedWidget()
        layout.addWidget(self.stack, 1)

        self.pages: Dict[str, QWidget] = {}
        self._create_pages()

        self.status = self.statusBar()
        self.status.showMessage("جاهز — يعمل دون اتصال بالإنترنت")

        self.navigate("dashboard")
        self.apply_theme(settings_service.get("theme", "light"))

    def _create_pages(self) -> None:
        self.pages = {
            "dashboard": DashboardPage(self),
            "new": RegistrationPage(self),
            "history": HistoryPage(self),
            "distributors": DistributorsPage(self),
            "documents": DocumentsPage(self),
            "reports": ReportsPage(self),
            "settings": SettingsPage(self),
        }
        self._order = ["dashboard", "new", "history", "distributors", "documents", "reports", "settings"]
        for key in self._order:
            self.stack.addWidget(self.pages[key])

    # -- context API used by pages -----------------------------------------
    def navigate(self, key: str) -> None:
        page = self.pages.get(key)
        if page is None:
            return
        self.stack.setCurrentWidget(page)
        self.sidebar.set_active(key)
        on_show = getattr(page, "on_show", None)
        if callable(on_show):
            try:
                on_show()
            except Exception as exc:  # pragma: no cover
                logger.exception("on_show failed for %s", key)
                QMessageBox.warning(self, "خطأ", f"تعذّر تحديث الصفحة:\n{exc}")

    def notify(self, message: str) -> None:
        self.status.showMessage(message, 6000)

    def refresh_all(self) -> None:
        for key, page in self.pages.items():
            refresh = getattr(page, "refresh", None)
            if callable(refresh):
                try:
                    refresh()
                except Exception:
                    logger.exception("refresh failed for %s", key)
        reg = self.pages.get("new")
        if reg is not None and hasattr(reg, "refresh_distributors"):
            reg.refresh_distributors()

    def apply_theme(self, name: Optional[str] = None) -> None:
        theme_name = name or settings_service.get("theme", "light")
        app = QApplication.instance()
        if app is not None:
            apply_theme(app, theme_name)

    def edit_subscription(self, subscription_id: int) -> None:
        self.navigate("new")
        page = self.pages["new"]
        page.load_subscription(subscription_id)

    def open_document_by_id(self, subscription_id: int) -> None:
        try:
            path = document_service.generate_for_id(subscription_id)
            sub = registration_service.get_subscription(subscription_id)
            from app.ui.document_preview import show_document

            show_document(self, path, sub.document_number if sub else "")
        except Exception as exc:
            QMessageBox.critical(self, "خطأ", f"تعذّر فتح المستند:\n{exc}")

    def show_message_dialog(self, subscription) -> None:
        dlg = MessageDialog(subscription, self)
        dlg.exec()
