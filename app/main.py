"""Application entry point.

Run in development with:  python -m app.main
"""
from __future__ import annotations

import sys

from PySide6.QtCore import Qt
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication

from app import __app_name__, __version__
from app.core.config import PATHS
from app.core.database import init_db
from app.services import backup_service
from app.services.settings_service import settings_service
from app.ui.main_window import MainWindow
from app.ui.theme import apply_theme
from app.utils.logging_config import get_logger, setup_logging

logger = get_logger("space_tv.main")


def _run_selftest(output: str) -> int:
    """Render a sample Arabic A4 PDF without the GUI (packaging verification)."""
    from datetime import date
    from decimal import Decimal
    from pathlib import Path

    from app.models.subscription import Subscription
    from app.services.pdf_service import PdfService, build_document_data

    setup_logging()
    init_db()
    sub = Subscription(
        document_number="STV-SELFTEST-0001",
        subscriber_name="اختبار ذاتي للنظام",
        subscription_type="comprehensive",
        duration_months=6,
        price=Decimal("50"),
        distributor_name="حساب اختبار",
        requesting_person="شخص اختبار",
        documentation_type="activation",
        registration_date=date.today(),
    )
    path = Path(output)
    PdfService().render(build_document_data(sub), path)
    logger.info("Self-test PDF written to %s", path)
    return 0


def main() -> int:
    if "--selftest" in sys.argv:
        idx = sys.argv.index("--selftest")
        out = sys.argv[idx + 1] if idx + 1 < len(sys.argv) else str(PATHS.data_dir / "selftest.pdf")
        return _run_selftest(out)

    setup_logging()
    logger.info("Starting %s v%s", __app_name__, __version__)

    app = QApplication(sys.argv)
    app.setApplicationName(__app_name__)
    app.setApplicationVersion(__version__)
    app.setOrganizationName("SpaceTV")
    app.setLayoutDirection(Qt.RightToLeft)
    app.setStyle("Fusion")

    icon_png = PATHS.icons_dir / "app.png"
    if icon_png.exists():
        app.setWindowIcon(QIcon(str(icon_png)))
        logger.info("Icon loaded")

    try:
        init_db()
        logger.info("Database ready")
    except Exception:
        logger.exception("Database initialization failed")
        raise

    try:
        backup_service.auto_backup_if_due()
    except Exception:
        logger.exception("Automatic backup skipped")

    theme = settings_service.get("theme", "light")
    apply_theme(app, theme)

    try:
        window = MainWindow()
        if icon_png.exists():
            window.setWindowIcon(QIcon(str(icon_png)))
        window.show()
        logger.info("Window shown")
        return app.exec()
    except Exception:
        logger.exception("Fatal error while running the application")
        raise


if __name__ == "__main__":
    sys.exit(main())
