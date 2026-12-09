"""Subscription ORM model and related enums."""
from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from enum import Enum
from typing import TYPE_CHECKING, List, Optional

from sqlalchemy import (
    Date,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base

if TYPE_CHECKING:  # pragma: no cover
    from app.models.distributor import Distributor
    from app.models.document import GeneratedDocument


class DocumentationType(str, Enum):
    NEW_REGISTRATION = "new_registration"
    ACTIVATION = "activation"

    @property
    def label_ar(self) -> str:
        return DOCUMENTATION_TYPE_LABELS[self]


DOCUMENTATION_TYPE_LABELS: dict[DocumentationType, str] = {
    DocumentationType.NEW_REGISTRATION: "تسجيل جديد",
    DocumentationType.ACTIVATION: "توثيق تفعيل",
}


class DocumentationStatus(str, Enum):
    PENDING = "pending"
    ISSUED = "issued"


class Subscription(Base):
    __tablename__ = "subscriptions"

    id: Mapped[int] = mapped_column(primary_key=True)

    document_number: Mapped[str] = mapped_column(
        String(40), unique=True, nullable=False, index=True
    )

    # Subscriber
    subscriber_name: Mapped[str] = mapped_column(String(300), nullable=False, index=True)
    subscription_type: Mapped[str] = mapped_column(
        String(50), default="comprehensive", nullable=False
    )
    duration_months: Mapped[int] = mapped_column(Integer, nullable=False)
    price: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)

    # Distributor / account charged
    distributor_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("distributors.id", ondelete="RESTRICT"), nullable=True, index=True
    )
    # Snapshot for immutable historical documents even if distributor is renamed.
    distributor_name: Mapped[str] = mapped_column(String(200), default="", nullable=False)

    # Request information
    requesting_person: Mapped[str] = mapped_column(String(300), default="", nullable=False)
    notes: Mapped[str] = mapped_column(Text, default="", nullable=False)

    # Documentation
    documentation_type: Mapped[str] = mapped_column(
        String(40), default=DocumentationType.NEW_REGISTRATION.value, nullable=False
    )
    status: Mapped[str] = mapped_column(
        String(20), default=DocumentationStatus.ISSUED.value, nullable=False
    )

    registration_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now(), nullable=False
    )

    generated_document_path: Mapped[Optional[str]] = mapped_column(
        String(500), nullable=True
    )
    source_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    whatsapp_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    distributor: Mapped[Optional["Distributor"]] = relationship(
        back_populates="subscriptions"
    )
    documents: Mapped[List["GeneratedDocument"]] = relationship(
        back_populates="subscription",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )

    @property
    def documentation_type_enum(self) -> DocumentationType:
        try:
            return DocumentationType(self.documentation_type)
        except ValueError:
            return DocumentationType.NEW_REGISTRATION

    @property
    def price_float(self) -> float:
        return float(self.price)

    def __repr__(self) -> str:  # pragma: no cover
        return (
            f"<Subscription {self.document_number} "
            f"{self.subscriber_name!r} {self.price}>"
        )
