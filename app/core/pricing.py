"""Centralized pricing rules for Space TV subscriptions.

Prices are FIXED for every distributor and must never be edited in the UI.
All pricing logic in the application must go through this module.
"""
from __future__ import annotations

from decimal import Decimal

DURATION_SIX_MONTHS = 6
DURATION_ONE_YEAR = 12

SUPPORTED_DURATIONS = (DURATION_SIX_MONTHS, DURATION_ONE_YEAR)

# Fixed, canonical prices (ILS).
PRICES: dict[int, Decimal] = {
    DURATION_SIX_MONTHS: Decimal("50"),
    DURATION_ONE_YEAR: Decimal("90"),
}

DURATION_LABELS_AR: dict[int, str] = {
    DURATION_SIX_MONTHS: "6 شهور",
    DURATION_ONE_YEAR: "سنة",
}

CURRENCY_CODE = "ILS"
CURRENCY_SYMBOL_AR = "₪"
CURRENCY_NAME_AR = "شيكل"


class InvalidDurationError(ValueError):
    """Raised when a duration is not a supported subscription length."""


def validate_duration(duration_months: int) -> int:
    try:
        duration = int(duration_months)
    except (TypeError, ValueError):
        raise InvalidDurationError(f"مدة غير صالحة: {duration_months!r}")
    if duration not in SUPPORTED_DURATIONS:
        raise InvalidDurationError(
            f"مدة غير مدعومة: {duration}. المددات المدعومة: {SUPPORTED_DURATIONS}"
        )
    return duration


def price_for(duration_months: int) -> Decimal:
    """Return the fixed price for a supported duration."""
    return PRICES[validate_duration(duration_months)]


def duration_label(duration_months: int) -> str:
    return DURATION_LABELS_AR[validate_duration(duration_months)]
