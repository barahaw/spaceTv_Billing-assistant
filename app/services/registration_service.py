"""Registration (subscription) domain service: create/edit/query."""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date
from typing import List, Optional, Sequence

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import pricing
from app.core.database import get_session
from app.models.distributor import Distributor
from app.models.subscription import (
    DocumentationStatus,
    DocumentationType,
    Subscription,
)
from app.services.settings_service import settings_service


class RegistrationError(Exception):
    """Domain validation error for registrations."""


class DistributorNotFoundError(RegistrationError):
    """Raised when a referenced distributor does not exist."""


@dataclass
class RegistrationInput:
    subscriber_name: str
    duration_months: int
    distributor_id: Optional[int] = None
    distributor_name: str = ""
    requesting_person: str = ""
    documentation_type: str = DocumentationType.NEW_REGISTRATION.value
    notes: str = ""
    registration_date: Optional[date] = None
    source_message: Optional[str] = None


@dataclass
class SubscriptionFilter:
    subscriber: str = ""
    distributor_id: Optional[int] = None
    date_from: Optional[date] = None
    date_to: Optional[date] = None
    duration_months: Optional[int] = None
    documentation_type: Optional[str] = None
    document_number: str = ""
    status: Optional[str] = None


def _normalize(text: str) -> str:
    return re.sub(r"\s+", " ", (text or "").strip())


def _fmt_to_regex(fmt: str) -> re.Pattern:
    pattern = re.escape(fmt)
    pattern = pattern.replace(r"\{year\}", r"(?P<year>\d{4})")
    pattern = pattern.replace(r"\{seq:04d\}", r"(?P<seq>\d+)")
    pattern = pattern.replace(r"\{seq\}", r"(?P<seq>\d+)")
    return re.compile("^" + pattern + "$")


def next_document_number(session: Session, when: Optional[date] = None) -> str:
    """Return the next unique document number for the given date's year."""
    year = (when or date.today()).year
    fmt = settings_service.get("document_number_format", "STV-{year}-{seq:04d}")
    regex = _fmt_to_regex(fmt)

    max_seq = 0
    existing: set[str] = set()
    for num in session.scalars(select(Subscription.document_number)).all():
        existing.add(num)
    # Fall back on scanning all numbers (independent of prepended scheme text).
    for num in list(existing):
        m = regex.match(num)
        if m and int(m.group("year")) == year:
            max_seq = max(max_seq, int(m.group("seq")))

    seq = max_seq + 1
    while True:
        candidate = fmt.format(year=year, seq=seq)
        if candidate not in existing:
            return candidate
        seq += 1


def resolve_distributor(
    session: Session, *, distributor_id: Optional[int], distributor_name: str
) -> Distributor:
    if distributor_id is not None:
        dist = session.get(Distributor, distributor_id)
        if dist is None:
            raise DistributorNotFoundError("الموزّع المحدد غير موجود.")
        return dist
    name = _normalize(distributor_name)
    if not name:
        raise RegistrationError("يجب تحديد اسم الموزّع / الحساب المسجل عليه.")
    dist = session.scalar(select(Distributor).where(Distributor.name == name))
    if dist is None:
        raise DistributorNotFoundError(f"الموزّع «{name}» غير موجود. أضفه أولاً.")
    return dist


def _apply_input(sub: Subscription, data: RegistrationInput, dist: Distributor) -> None:
    subscriber = _normalize(data.subscriber_name)
    if not subscriber:
        raise RegistrationError("اسم المشترك مطلوب.")
    if len(subscriber) < 2:
        raise RegistrationError("اسم المشترك قصير جدًا.")
    duration = pricing.validate_duration(data.duration_months)

    sub.subscriber_name = subscriber
    sub.subscription_type = "comprehensive"
    sub.duration_months = duration
    sub.price = pricing.price_for(duration)
    sub.distributor_id = dist.id
    sub.distributor_name = dist.name
    sub.requesting_person = _normalize(data.requesting_person)
    sub.notes = (data.notes or "").strip()
    sub.documentation_type = DocumentationType(
        data.documentation_type
    ).value
    if sub.status is None:
        sub.status = DocumentationStatus.ISSUED.value


def create_subscription(data: RegistrationInput) -> Subscription:
    """Create and persist a new registration. Price is always derived, never input."""
    with get_session() as session:
        dist = resolve_distributor(
            session,
            distributor_id=data.distributor_id,
            distributor_name=data.distributor_name,
        )
        reg_date = data.registration_date or date.today()
        sub = Subscription(
            document_number=next_document_number(session, reg_date),
            registration_date=reg_date,
            status=DocumentationStatus.ISSUED.value,
            source_message=data.source_message,
        )
        _apply_input(sub, data, dist)
        session.add(sub)
        session.flush()
        session.refresh(sub)
        session.expunge(sub)
        return sub


def update_subscription(subscription_id: int, data: RegistrationInput) -> Subscription:
    with get_session() as session:
        sub = session.get(Subscription, subscription_id)
        if sub is None:
            raise RegistrationError("الاشتراك غير موجود.")
        dist = resolve_distributor(
            session,
            distributor_id=data.distributor_id,
            distributor_name=data.distributor_name,
        )
        if data.registration_date is not None:
            sub.registration_date = data.registration_date
        _apply_input(sub, data, dist)
        session.flush()
        session.refresh(sub)
        session.expunge(sub)
        return sub


def delete_subscription(subscription_id: int) -> None:
    with get_session() as session:
        sub = session.get(Subscription, subscription_id)
        if sub is None:
            raise RegistrationError("الاشتراك غير موجود.")
        session.delete(sub)


def get_subscription(subscription_id: int) -> Optional[Subscription]:
    with get_session() as session:
        sub = session.get(Subscription, subscription_id)
        if sub is not None:
            session.expunge(sub)
        return sub


def peek_next_document_number(when: Optional[date] = None) -> str:
    """Preview the next document number without reserving it."""
    with get_session() as session:
        return next_document_number(session, when)


def list_subscriptions(
    flt: Optional[SubscriptionFilter] = None,
    *,
    limit: Optional[int] = None,
) -> List[Subscription]:
    flt = flt or SubscriptionFilter()
    stmt = select(Subscription)
    if flt.subscriber:
        stmt = stmt.where(Subscription.subscriber_name.contains(flt.subscriber.strip()))
    if flt.distributor_id is not None:
        stmt = stmt.where(Subscription.distributor_id == flt.distributor_id)
    if flt.date_from:
        stmt = stmt.where(Subscription.registration_date >= flt.date_from)
    if flt.date_to:
        stmt = stmt.where(Subscription.registration_date <= flt.date_to)
    if flt.duration_months is not None:
        stmt = stmt.where(Subscription.duration_months == flt.duration_months)
    if flt.documentation_type:
        stmt = stmt.where(Subscription.documentation_type == flt.documentation_type)
    if flt.document_number:
        stmt = stmt.where(
            Subscription.document_number.contains(flt.document_number.strip())
        )
    if flt.status:
        stmt = stmt.where(Subscription.status == flt.status)

    stmt = stmt.order_by(
        Subscription.registration_date.desc(), Subscription.id.desc()
    )
    if limit:
        stmt = stmt.limit(limit)

    with get_session() as session:
        rows = list(session.scalars(stmt).all())
        for r in rows:
            session.expunge(r)
        return rows


def find_potential_duplicates(
    subscriber_name: str,
    distributor_id: Optional[int],
    registration_date: Optional[date],
) -> List[Subscription]:
    """Non-blocking duplicate detection (never prevents saving)."""
    name = _normalize(subscriber_name)
    if not name:
        return []
    stmt = select(Subscription).where(Subscription.subscriber_name == name)
    if distributor_id is not None:
        stmt = stmt.where(Subscription.distributor_id == distributor_id)
    if registration_date is not None:
        stmt = stmt.where(Subscription.registration_date == registration_date)
    with get_session() as session:
        rows = list(session.scalars(stmt).all())
        for r in rows:
            session.expunge(r)
        return rows


def set_generated_document_path(subscription_id: int, path: str) -> None:
    with get_session() as session:
        sub = session.get(Subscription, subscription_id)
        if sub is not None:
            sub.generated_document_path = path


def set_whatsapp_message(subscription_id: int, message: str) -> None:
    with get_session() as session:
        sub = session.get(Subscription, subscription_id)
        if sub is not None:
            sub.whatsapp_message = message


__all__ = [
    "RegistrationError",
    "DistributorNotFoundError",
    "RegistrationInput",
    "SubscriptionFilter",
    "next_document_number",
    "resolve_distributor",
    "create_subscription",
    "update_subscription",
    "delete_subscription",
    "get_subscription",
    "peek_next_document_number",
    "list_subscriptions",
    "find_potential_duplicates",
    "set_generated_document_path",
    "set_whatsapp_message",
]
