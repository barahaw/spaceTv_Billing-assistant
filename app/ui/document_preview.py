"""PDF preview dialog with open / save / print actions."""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Optional

from PySide6.QtCore import Qt
from PySide6.QtPdf import QPdfDocument
from PySide6.QtPdfWidgets import QPdfView
from PySide6.QtWidgets import (
    QDialog,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QVBoxLayout,
)

from app.ui.components.common import make_button


def open_in_default_app(path: str | Path) -> None:
    path = str(path)
    if sys.platform.startswith("win"):
        os.startfile(path)  # type: ignore[attr-defined]
    elif sys.platform == "darwin":
        subprocess.run(["open", path], check=False)
    else:
        subprocess.run(["xdg-open", path], check=False)


def print_pdf(path: str | Path) -> None:
    """Send the PDF directly to the default printer (Windows)."""
    path = str(path)
    if sys.platform.startswith("win"):
        os.startfile(path, "print")  # type: ignore[attr-defined]
    else:
        open_in_default_app(path)


class DocumentPreviewDialog(QDialog):
    def __init__(
        self,
        pdf_path: str | Path,
        document_number: str = "",
        parent=None,
        on_regenerate=None,
    ) -> None:
        super().__init__(parent)
        self.pdf_path = Path(pdf_path)
        self.on_regenerate = on_regenerate
        self.setWindowTitle(f"معاينة المستند {document_number}".strip())
        self.setLayoutDirection(Qt.RightToLeft)
        self.resize(940, 860)
        self.setModal(True)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 14, 14, 14)
        layout.setSpacing(10)

        header = QHBoxLayout()
        title = QLabel(f"معاينة المستند {document_number}".strip())
        title.setStyleSheet("font-size:16px; font-weight:800;")
        header.addWidget(title)
        header.addStretch(1)

        open_btn = make_button("فتح بالعارض", "secondary")
        open_btn.clicked.connect(lambda: self._safe(open_in_default_app, self.pdf_path))
        header.addWidget(open_btn)

        print_btn = make_button("طباعة", "secondary")
        print_btn.clicked.connect(self._print)
        header.addWidget(print_btn)

        save_btn = make_button("حفظ نسخة", "secondary")
        save_btn.clicked.connect(self._save_copy)
        header.addWidget(save_btn)

        if on_regenerate is not None:
            regen_btn = make_button("إعادة التوليد", "secondary")
            regen_btn.clicked.connect(self._regenerate)
            header.addWidget(regen_btn)

        close_btn = make_button("إغلاق", "primary")
        close_btn.clicked.connect(self.accept)
        header.addWidget(close_btn)
        layout.addLayout(header)

        self.view = QPdfView()
        self.view.setPageMode(QPdfView.PageMode.MultiPage)
        self.view.setZoomMode(QPdfView.ZoomMode.FitToWidth)
        self.view.setStyleSheet("background:#3a4150; border-radius:10px;")
        self._doc = QPdfDocument(self)
        self._doc.load(str(self.pdf_path))
        self.view.setDocument(self._doc)
        layout.addWidget(self.view, 1)

        if self._doc.pageCount() == 0:
            warn = QLabel("تعذّر تحميل معاينة المستند. يمكنك فتحه بالعارض الخارجي.")
            warn.setStyleSheet("color:#D64545;")
            layout.addWidget(warn)

    def _safe(self, fn, *args) -> None:
        try:
            fn(*args)
        except Exception as exc:  # pragma: no cover
            QMessageBox.warning(self, "خطأ", f"تعذّر تنفيذ العملية:\n{exc}")

    def _print(self) -> None:
        try:
            print_pdf(self.pdf_path)
        except Exception as exc:  # pragma: no cover
            QMessageBox.warning(self, "خطأ في الطباعة", f"تعذّرت الطباعة:\n{exc}")

    def _save_copy(self) -> None:
        target, _ = QFileDialog.getSaveFileName(
            self, "حفظ نسخة من المستند", f"{self.pdf_path.stem}.pdf", "PDF (*.pdf)"
        )
        if target:
            try:
                shutil.copyfile(self.pdf_path, target)
                QMessageBox.information(self, "تم", "تم حفظ نسخة من المستند.")
            except Exception as exc:  # pragma: no cover
                QMessageBox.warning(self, "خطأ", f"تعذّر الحفظ:\n{exc}")

    def _regenerate(self) -> None:
        if self.on_regenerate is None:
            return
        try:
            new_path = self.on_regenerate()
        except Exception as exc:  # pragma: no cover
            QMessageBox.warning(self, "خطأ", f"تعذّرت إعادة التوليد:\n{exc}")
            return
        if new_path:
            self.pdf_path = Path(new_path)
            self._doc.close()
            self._doc.load(str(self.pdf_path))
            self.view.setDocument(self._doc)


def show_document(
    parent,
    pdf_path: str | Path,
    document_number: str = "",
    on_regenerate=None,
) -> None:
    dlg = DocumentPreviewDialog(pdf_path, document_number, parent, on_regenerate)
    dlg.exec()


__all__ = ["DocumentPreviewDialog", "show_document", "open_in_default_app", "print_pdf"]
