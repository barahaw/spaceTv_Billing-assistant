from datetime import date
from pathlib import Path

import pytest
from pypdf import PdfReader
from sqlalchemy import select

from app.core.database import get_session
from app.models.document import GeneratedDocument
from app.services import distributor_service, document_service, registration_service
from app.services.pdf_service import DocumentData, PdfService, build_document_data
from app.services.registration_service import RegistrationInput

A4_W, A4_H = 595.276, 841.89


def _subscription(**kw):
    d = distributor_service.add_distributor(kw.pop("distributor_name", "عميد"))
    data = dict(
        subscriber_name="بهاء اسماعيل ابو حمدان قيسيه",
        duration_months=6,
        distributor_id=d.id,
        requesting_person="عميد مخارزة",
        documentation_type="activation",
        registration_date=date(2026, 12, 9),
    )
    data.update(kw)
    return registration_service.create_subscription(RegistrationInput(**data))


def test_build_document_data_has_correct_fields():
    sub = _subscription()
    data = build_document_data(sub)
    assert data.subscriber_name == sub.subscriber_name
    assert data.document_number == sub.document_number
    assert data.duration_label == "6 شهور"
    assert data.distributor_name == "عميد"
    assert data.requesting_person == "عميد مخارزة"
    assert "50" in data.price_display
    assert "خمسون" in data.price_words


def test_pdf_is_a4_single_page_and_reopenable(tmp_path):
    sub = _subscription()
    out = tmp_path / "doc.pdf"
    PdfService().render(build_document_data(sub), out)
    assert out.exists() and out.stat().st_size > 1000

    reader = PdfReader(str(out))
    assert len(reader.pages) == 1
    box = reader.pages[0].mediabox
    width = float(box.width)
    height = float(box.height)
    assert abs(width - A4_W) < 1.5
    assert abs(height - A4_H) < 1.5


def test_pdf_text_contains_doc_number_and_price(tmp_path):
    pymupdf = pytest.importorskip("pymupdf")
    sub = _subscription()
    out = tmp_path / "doc.pdf"
    PdfService().render(build_document_data(sub), out)
    doc = pymupdf.open(str(out))
    text = doc[0].get_text()
    assert sub.document_number in text
    assert "50" in text
    # Arabic glyphs present (presentation forms)
    assert any("\ufe70" <= ch <= "\ufeff" or "\ufb50" <= ch <= "\ufdff" for ch in text)


def test_long_name_does_not_overflow(tmp_path):
    pymupdf = pytest.importorskip("pymupdf")
    sub = _subscription(
        subscriber_name="عبد الرحمن محمد عبد الله ابو زيد القيسي الهاشمي الطويل جدا للاختبار"
    )
    out = tmp_path / "long.pdf"
    PdfService().render(build_document_data(sub), out)
    doc = pymupdf.open(str(out))
    assert doc.page_count == 1
    page = doc[0]
    for block in page.get_text("blocks"):
        x0, y0, x1, y1 = block[:4]
        assert x1 <= page.rect.width + 1
        assert x0 >= -1


def test_generate_for_id_records_document(tmp_path):
    sub = _subscription()
    path = document_service.generate_for_id(sub.id)
    assert Path(path).exists()
    reloaded = registration_service.get_subscription(sub.id)
    assert reloaded.generated_document_path == str(path)
    with get_session() as session:
        rows = session.scalars(
            select(GeneratedDocument).where(GeneratedDocument.subscription_id == sub.id)
        ).all()
        assert len(rows) >= 1
