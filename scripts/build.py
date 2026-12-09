"""Build a standalone Windows executable with PyInstaller.

Usage:
    python scripts/build.py

Output:
    dist/SpaceTVBillingAssistant/SpaceTVBillingAssistant.exe
"""
from __future__ import annotations

import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ENTRY = ROOT / "scripts" / "entry.py"
RESOURCES = ROOT / "app" / "resources"
ICON = RESOURCES / "icons" / "app.ico"
APP_NAME = "SpaceTVBillingAssistant"


def build() -> None:
    try:
        import PyInstaller.__main__
    except ImportError:
        print("PyInstaller is not installed. Run: pip install -r requirements-dev.txt")
        raise SystemExit(1)

    for stale in (ROOT / "build", ROOT / "dist"):
        if stale.exists():
            shutil.rmtree(stale, ignore_errors=True)

    args = [
        str(ENTRY),
        "--name", APP_NAME,
        "--windowed",
        "--noconfirm",
        "--clean",
        "--paths", str(ROOT),
        "--add-data", f"{RESOURCES}{';'}app/resources",
        "--collect-data", "reportlab",
        "--hidden-import", "PySide6.QtPdf",
        "--hidden-import", "PySide6.QtPdfWidgets",
        "--hidden-import", "reportlab.pdfbase._fontdata",
        "--hidden-import", "reportlab.pdfbase._fontdata_enc_winansi",
        "--hidden-import", "reportlab.pdfbase._fontdata_enc_macroman",
        "--hidden-import", "reportlab.pdfbase._fontdata_enc_standard",
        "--hidden-import", "reportlab.pdfbase._fontdata_enc_symbol",
        "--hidden-import", "reportlab.pdfbase._fontdata_enc_zapfdingbats",
        "--hidden-import", "reportlab.pdfbase._fontdata_enc_pdfdoc",
        "--hidden-import", "reportlab.pdfbase._fontdata_enc_macexpert",
        "--hidden-import", "reportlab.pdfbase._fontdata_widths_helvetica",
        "--hidden-import", "reportlab.pdfbase._fontdata_widths_helveticaoblique",
        "--hidden-import", "reportlab.pdfbase._fontdata_widths_helveticabold",
        "--hidden-import", "reportlab.pdfbase._fontdata_widths_courier",
        "--hidden-import", "reportlab.pdfbase._fontdata_widths_timesroman",
    ]
    if ICON.exists():
        args += ["--icon", str(ICON)]

    print("Running PyInstaller...")
    PyInstaller.__main__.run(args)
    exe = ROOT / "dist" / APP_NAME / f"{APP_NAME}.exe"
    print(f"\nBuild complete: {exe}")


if __name__ == "__main__":
    build()
