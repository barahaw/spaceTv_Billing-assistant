from datetime import date
from decimal import Decimal
from pathlib import Path

from pypdf import PdfReader

from app.services import distributor_service, registration_service, reporting_service
from app.services.registration_service import RegistrationInput, SubscriptionFilter


def _seed():
    d1 = distributor_service.add_distributor("عميد")
    d2 = distributor_service.add_distributor("سامر")
    registration_service.create_subscription(RegistrationInput(
        subscriber_name="أحمد علي", duration_months=6, distributor_id=d1.id,
        registration_date=date(2026, 3, 5)))
    registration_service.create_subscription(RegistrationInput(
        subscriber_name="محمد سالم", duration_months=12, distributor_id=d1.id,
        registration_date=date(2026, 3, 20)))
    registration_service.create_subscription(RegistrationInput(
        subscriber_name="سارة يوسف", duration_months=6, distributor_id=d2.id,
        registration_date=date(2026, 4, 2)))
    return d1, d2


def test_period_summary_totals():
    _seed()
    summary = reporting_service.period_summary(date(2026, 3, 1), date(2026, 3, 31))
    assert summary.count == 2
    assert summary.total_value == Decimal("140")
    assert summary.six_month_count == 1
    assert summary.year_count == 1
    assert len(summary.distributor_totals) == 1
    name, count, value = summary.distributor_totals[0]
    assert name == "عميد" and count == 2 and value == Decimal("140")


def test_overview_totals():
    _seed()
    ov = reporting_service.overview()
    assert ov.total_count == 3
    assert ov.total_value == Decimal("190")
    assert ov.six_month_count == 2
    assert ov.year_count == 1


def test_csv_export(tmp_path):
    _seed()
    rows = registration_service.list_subscriptions(
        SubscriptionFilter(date_from=date(2026, 3, 1), date_to=date(2026, 3, 31))
    )
    out = tmp_path / "report.csv"
    reporting_service.export_csv(out, rows)
    assert out.exists()
    content = out.read_text(encoding="utf-8-sig")
    assert "رقم المستند" in content
    assert "أحمد علي" in content
    assert content.count("STV-2026") == 2


def test_excel_export(tmp_path):
    from openpyxl import load_workbook

    _seed()
    summary = reporting_service.period_summary(date(2026, 3, 1), date(2026, 3, 31))
    rows = registration_service.list_subscriptions(SubscriptionFilter())
    out = tmp_path / "report.xlsx"
    reporting_service.export_excel(out, rows, summary)
    assert out.exists()
    wb = load_workbook(out)
    assert "الاشتراكات" in wb.sheetnames
    assert "الملخص" in wb.sheetnames
    ws = wb["الاشتراكات"]
    assert ws.max_row == len(rows) + 1


def test_report_pdf_export(tmp_path):
    _seed()
    summary = reporting_service.period_summary(date(2026, 3, 1), date(2026, 4, 30))
    rows = registration_service.list_subscriptions(SubscriptionFilter())
    out = tmp_path / "report.pdf"
    from app.services.report_pdf import export_report_pdf

    export_report_pdf(out, summary, rows)
    assert out.exists()
    reader = PdfReader(str(out))
    assert len(reader.pages) >= 1
    box = reader.pages[0].mediabox
    assert abs(float(box.width) - 595.276) < 1.5
