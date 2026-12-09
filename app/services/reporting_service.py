"""Financial reporting, aggregation and export service.

All figures represent *documented registration value* - never confirmed
cash collections. The UI and exports must keep this distinction explicit.
"""
from __future__ import annotations

import csv
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

from sqlalchemy import func, select

from app.core import pricing
from app.core.database import get_session
from app.models.distributor import Distributor
from app.models.subscription import DocumentationStatus, Subscription
from app.services.distributor_service import DistributorStats, distributor_stats
from app.services.registration_service import SubscriptionFilter, list_subscriptions

DOCUMENTED_VALUE_LABEL = "قيمة التسجيل الموثّقة (غير محصّلة)"


@dataclass
class Overview:
    total_count: int = 0
    total_value: Decimal = Decimal("0")
    month_count: int = 0
    month_value: Decimal = Decimal("0")
    pending_count: int = 0
    issued_count: int = 0
    six_month_count: int = 0
    year_count: int = 0
    distributor_breakdown: List[DistributorStats] = field(default_factory=list)
    recent: List[Subscription] = field(default_factory=list)


def _sum_and_count(start: Optional[date] = None, end: Optional[date] = None) -> Tuple[int, Decimal]:
    with get_session() as session:
        stmt = select(
            func.count(Subscription.id),
            func.coalesce(func.sum(Subscription.price), 0),
        )
        if start:
            stmt = stmt.where(Subscription.registration_date >= start)
        if end:
            stmt = stmt.where(Subscription.registration_date <= end)
        count, total = session.execute(stmt).one()
        return int(count or 0), Decimal(str(total or 0))


def overview() -> Overview:
    today = date.today()
    month_start = date(today.year, today.month, 1)
    total_count, total_value = _sum_and_count()
    month_count, month_value = _sum_and_count(month_start, today)

    with get_session() as session:
        pending = session.scalar(
            select(func.count(Subscription.id)).where(
                Subscription.status == DocumentationStatus.PENDING.value
            )
        )
        issued = session.scalar(
            select(func.count(Subscription.id)).where(
                Subscription.status == DocumentationStatus.ISSUED.value
            )
        )
        six = session.scalar(
            select(func.count(Subscription.id)).where(
                Subscription.duration_months == pricing.DURATION_SIX_MONTHS
            )
        )
        yearc = session.scalar(
            select(func.count(Subscription.id)).where(
                Subscription.duration_months == pricing.DURATION_ONE_YEAR
            )
        )
        recent_stmt = (
            select(Subscription)
            .order_by(Subscription.created_at.desc(), Subscription.id.desc())
            .limit(6)
        )
        recent = list(session.scalars(recent_stmt).all())
        for r in recent:
            session.expunge(r)

    return Overview(
        total_count=total_count,
        total_value=total_value,
        month_count=month_count,
        month_value=month_value,
        pending_count=int(pending or 0),
        issued_count=int(issued or 0),
        six_month_count=int(six or 0),
        year_count=int(yearc or 0),
        distributor_breakdown=distributor_stats(),
        recent=recent,
    )


@dataclass
class PeriodSummary:
    start: Optional[date]
    end: Optional[date]
    count: int
    total_value: Decimal
    six_month_count: int
    year_count: int
    distributor_totals: List[Tuple[str, int, Decimal]]


def period_summary(start: Optional[date] = None, end: Optional[date] = None) -> PeriodSummary:
    rows = list_subscriptions(SubscriptionFilter(date_from=start, date_to=end))
    total = sum((Decimal(str(r.price)) for r in rows), Decimal("0"))
    six = sum(1 for r in rows if r.duration_months == pricing.DURATION_SIX_MONTHS)
    yearc = sum(1 for r in rows if r.duration_months == pricing.DURATION_ONE_YEAR)
    by_dist: Dict[str, List] = {}
    for r in rows:
        name = r.distributor_name or "—"
        bucket = by_dist.setdefault(name, [0, Decimal("0")])
        bucket[0] += 1
        bucket[1] += Decimal(str(r.price))
    distributor_totals = sorted(
        [(name, c, v) for name, (c, v) in by_dist.items()],
        key=lambda x: x[2],
        reverse=True,
    )
    return PeriodSummary(
        start=start,
        end=end,
        count=len(rows),
        total_value=total,
        six_month_count=six,
        year_count=yearc,
        distributor_totals=distributor_totals,
    )


def series(group_by: str = "month") -> List[Tuple[str, int, Decimal]]:
    """Return (label, count, value) grouped by 'day' or 'month'."""
    with get_session() as session:
        rows = list(session.scalars(select(Subscription)).all())
        for r in rows:
            session.expunge(r)
    buckets: Dict[str, List] = {}
    for r in rows:
        d = r.registration_date
        key = d.strftime("%Y-%m") if group_by == "month" else d.strftime("%Y-%m-%d")
        b = buckets.setdefault(key, [0, Decimal("0")])
        b[0] += 1
        b[1] += Decimal(str(r.price))
    return [(k, v[0], v[1]) for k, v in sorted(buckets.items())]


# --- exports ----------------------------------------------------------------
CSV_HEADERS = [
    "رقم المستند",
    "اسم المشترك",
    "نوع الاشتراك",
    "المدة",
    "السعر (شيكل)",
    "الحساب المسجل عليه",
    "بناءً على طلب",
    "نوع التوثيق",
    "تاريخ التسجيل",
]


def _row_values(r: Subscription) -> List:
    return [
        r.document_number,
        r.subscriber_name,
        "شامل",
        pricing.duration_label(r.duration_months),
        float(r.price),
        r.distributor_name,
        r.requesting_person,
        r.documentation_type_enum.label_ar,
        r.registration_date.strftime("%Y-%m-%d"),
    ]


def export_csv(path: str | Path, subscriptions: Sequence[Subscription]) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    # utf-8-sig so Microsoft Excel reads Arabic correctly.
    with path.open("w", newline="", encoding="utf-8-sig") as fh:
        writer = csv.writer(fh)
        writer.writerow(CSV_HEADERS)
        for r in subscriptions:
            writer.writerow(_row_values(r))
    return path


def export_excel(
    path: str | Path,
    subscriptions: Sequence[Subscription],
    summary: Optional[PeriodSummary] = None,
) -> Path:
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
    from openpyxl.utils import get_column_letter

    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)

    wb = Workbook()
    ws = wb.active
    ws.title = "الاشتراكات"
    ws.sheet_view.rightToLeft = True

    header_fill = PatternFill("solid", fgColor="14263B")
    header_font = Font(color="FFFFFF", bold=True, size=11)
    thin = Side(style="thin", color="DCE3EC")
    border = Border(left=thin, right=thin, top=thin, bottom=thin)
    center = Alignment(horizontal="center", vertical="center", wrap_text=True)

    ws.append(CSV_HEADERS)
    for cell in ws[1]:
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = center
        cell.border = border

    for r in subscriptions:
        ws.append(_row_values(r))
    for row in ws.iter_rows(min_row=2):
        for cell in row:
            cell.alignment = center
            cell.border = border

    widths = [16, 32, 14, 12, 14, 20, 20, 16, 14]
    for i, w in enumerate(widths, start=1):
        ws.column_dimensions[get_column_letter(i)].width = w
    ws.freeze_panes = "A2"

    # Summary sheet.
    if summary is not None:
        ss = wb.create_sheet("الملخص")
        ss.sheet_view.rightToLeft = True
        ss["A1"] = "ملخص التقرير المالي"
        ss["A1"].font = Font(bold=True, size=14, color="14263B")
        rows = [
            ("من تاريخ", summary.start.strftime("%Y-%m-%d") if summary.start else "البداية"),
            ("إلى تاريخ", summary.end.strftime("%Y-%m-%d") if summary.end else "النهاية"),
            ("عدد التسجيلات", summary.count),
            ("قيمة التسجيل الموثّقة (شيكل)", float(summary.total_value)),
            ("اشتراكات 6 شهور", summary.six_month_count),
            ("اشتراكات سنة", summary.year_count),
        ]
        for i, (label, value) in enumerate(rows, start=3):
            ss[f"A{i}"] = label
            ss[f"B{i}"] = value
            ss[f"A{i}"].font = Font(bold=True)
        ss["A10"] = "ملاحظة"
        ss["B10"] = DOCUMENTED_VALUE_LABEL
        ss.column_dimensions["A"].width = 34
        ss.column_dimensions["B"].width = 34

    wb.save(path)
    return path


__all__ = [
    "Overview",
    "PeriodSummary",
    "DOCUMENTED_VALUE_LABEL",
    "overview",
    "period_summary",
    "series",
    "export_csv",
    "export_excel",
    "CSV_HEADERS",
]
