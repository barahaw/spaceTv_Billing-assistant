"""Arabic WhatsApp message generation from a registration."""
from __future__ import annotations

from app.core import pricing
from app.models.subscription import DocumentationType, Subscription
from app.services.pricing_service import format_amount


def build_message(sub: Subscription) -> str:
    """Return a ready-to-edit Arabic documentation message (never auto-sent)."""
    duration = pricing.duration_label(sub.duration_months)
    price = format_amount(sub.price)
    dist = sub.distributor_name or sub.distributor_id or "—"

    if sub.documentation_type_enum == DocumentationType.ACTIVATION:
        first = (
            f"تم تفعيل اشتراك سبيس تڤ {duration} شامل للمشترك: {sub.subscriber_name}."
        )
    else:
        first = (
            f"تم تسجيل اشتراك سبيس تڤ {duration} شامل للمشترك: {sub.subscriber_name}."
        )

    lines = ["للتوثيق،", "", first]
    if sub.requesting_person:
        lines.append(f"بناءً على طلب: {sub.requesting_person}.")
    lines.append(f"تُسجل قيمة {price} شيكل على حساب الموزّع: {dist}.")
    lines.append("")
    lines.append(f"رقم المستند: {sub.document_number}")
    if sub.notes:
        lines.append(f"ملاحظات: {sub.notes}")
    return "\n".join(lines)


__all__ = ["build_message"]
