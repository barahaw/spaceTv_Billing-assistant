"""Distributor domain service."""
from __future__ import annotations

import re
from dataclasses import dataclass
from decimal import Decimal
from typing import List, Optional

from sqlalchemy import func, select

from app.core.database import get_session
from app.models.distributor import Distributor
from app.models.subscription import Subscription


class DistributorError(Exception):
    pass


def _normalize(name: str) -> str:
    return re.sub(r"\s+", " ", (name or "").strip())


@dataclass
class DistributorStats:
    distributor: Distributor
    count: int
    total_value: Decimal


def list_distributors(search: str = "") -> List[Distributor]:
    stmt = select(Distributor)
    if search.strip():
        stmt = stmt.where(Distributor.name.contains(search.strip()))
    stmt = stmt.order_by(Distributor.name.asc())
    with get_session() as session:
        rows = list(session.scalars(stmt).all())
        for r in rows:
            session.expunge(r)
        return rows


def get_distributor(distributor_id: int) -> Optional[Distributor]:
    with get_session() as session:
        dist = session.get(Distributor, distributor_id)
        if dist is not None:
            session.expunge(dist)
        return dist


def find_by_name(name: str) -> Optional[Distributor]:
    normalized = _normalize(name)
    if not normalized:
        return None
    with get_session() as session:
        dist = session.scalar(select(Distributor).where(Distributor.name == normalized))
        if dist is not None:
            session.expunge(dist)
        return dist


def add_distributor(name: str, notes: str = "") -> Distributor:
    normalized = _normalize(name)
    if not normalized:
        raise DistributorError("اسم الموزّع مطلوب.")
    with get_session() as session:
        existing = session.scalar(
            select(Distributor).where(Distributor.name == normalized)
        )
        if existing is not None:
            raise DistributorError(f"الموزّع «{normalized}» موجود بالفعل.")
        dist = Distributor(name=normalized, notes=(notes or "").strip())
        session.add(dist)
        session.flush()
        session.refresh(dist)
        session.expunge(dist)
        return dist


def update_distributor(
    distributor_id: int, name: str, notes: str = ""
) -> Distributor:
    normalized = _normalize(name)
    if not normalized:
        raise DistributorError("اسم الموزّع مطلوب.")
    with get_session() as session:
        dist = session.get(Distributor, distributor_id)
        if dist is None:
            raise DistributorError("الموزّع غير موجود.")
        clash = session.scalar(
            select(Distributor).where(
                Distributor.name == normalized, Distributor.id != distributor_id
            )
        )
        if clash is not None:
            raise DistributorError(f"يوجد موزّع آخر بالاسم «{normalized}».")
        old_name = dist.name
        dist.name = normalized
        dist.notes = (notes or "").strip()
        if old_name != normalized:
            # Keep historical snapshots in sync for convenience.
            for sub in dist.subscriptions:
                sub.distributor_name = normalized
        session.flush()
        session.refresh(dist)
        session.expunge(dist)
        return dist


def delete_distributor(distributor_id: int) -> None:
    with get_session() as session:
        dist = session.get(Distributor, distributor_id)
        if dist is None:
            raise DistributorError("الموزّع غير موجود.")
        count = session.scalar(
            select(func.count(Subscription.id)).where(
                Subscription.distributor_id == distributor_id
            )
        )
        if count:
            raise DistributorError(
                f"لا يمكن حذف الموزّع لوجود {count} اشتراك مسجل عليه."
            )
        session.delete(dist)


def distributor_stats() -> List[DistributorStats]:
    with get_session() as session:
        stmt = (
            select(
                Distributor,
                func.count(Subscription.id),
                func.coalesce(func.sum(Subscription.price), 0),
            )
            .outerjoin(Subscription, Subscription.distributor_id == Distributor.id)
            .group_by(Distributor.id)
            .order_by(Distributor.name.asc())
        )
        result: List[DistributorStats] = []
        for dist, count, total in session.execute(stmt).all():
            result.append(
                DistributorStats(
                    distributor=dist,
                    count=int(count or 0),
                    total_value=Decimal(str(total or 0)),
                )
            )
        return result
