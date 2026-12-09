"""Document lifecycle service: generate, store and track PDFs."""
from __future__ import annotations

import tempfile
from datetime import datetime
from pathlib import Path
from typing import Optional

from app.core.config import PATHS
from app.core.database import get_session
from app.models.document import GeneratedDocument
from app.models.subscription import Subscription
from app.services.pdf_service import PdfService, build_document_data
from app.services.settings_service import settings_service


class DocumentError(Exception):
    pass


def _output_base_dir() -> Path:
    raw = settings_service.get("pdf_output_dir", "") or str(PATHS.documents_dir)
    base = Path(raw)
    try:
        base.mkdir(parents=True, exist_ok=True)
    except OSError:
        base = PATHS.documents_dir
        base.mkdir(parents=True, exist_ok=True)
    return base


def document_path_for(subscription: Subscription, base_dir: Optional[Path] = None) -> Path:
    base = base_dir or _output_base_dir()
    year = subscription.registration_date.year
    safe_number = subscription.document_number.replace("/", "-").replace("\\", "-")
    return base / str(year) / f"{safe_number}.pdf"


def generate_document(
    subscription: Subscription,
    *,
    output_path: Optional[Path] = None,
    record: bool = True,
) -> Path:
    """Render the A4 PDF for a subscription and (optionally) persist tracking."""
    service = PdfService()
    data = build_document_data(subscription, datetime.now())
    path = Path(output_path) if output_path else document_path_for(subscription)
    service.render(data, path)

    if record:
        with get_session() as session:
            sub = session.get(Subscription, subscription.id)
            if sub is None:
                raise DocumentError("الاشتراك غير موجود أثناء حفظ المستند.")
            sub.generated_document_path = str(path)
            session.add(
                GeneratedDocument(
                    subscription_id=sub.id,
                    document_number=sub.document_number,
                    file_path=str(path),
                )
            )
    return path


def generate_for_id(subscription_id: int, *, output_path: Optional[Path] = None) -> Path:
    with get_session() as session:
        sub = session.get(Subscription, subscription_id)
        if sub is None:
            raise DocumentError("الاشتراك غير موجود.")
        session.expunge(sub)
    return generate_document(sub, output_path=output_path)


def preview_pdf(subscription: Subscription) -> Path:
    """Render to a temp file for on-screen preview (no tracking record)."""
    tmp_dir = Path(tempfile.mkdtemp(prefix="stv_preview_"))
    safe_number = subscription.document_number.replace("/", "-")
    return generate_document(
        subscription, output_path=tmp_dir / f"{safe_number}.pdf", record=False
    )


__all__ = [
    "DocumentError",
    "document_path_for",
    "generate_document",
    "generate_for_id",
    "preview_pdf",
]
