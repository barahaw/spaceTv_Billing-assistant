"""Pricing service: the single UI-facing gateway to pricing rules."""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from app.core import pricing
from app.core.pricing import CURRENCY_SYMBOL_AR, InvalidDurationError


@dataclass(frozen=True)
class PriceQuote:
    duration_months: int
    duration_label: str
    amount: Decimal
    currency_symbol: str = CURRENCY_SYMBOL_AR

    @property
    def amount_display(self) -> str:
        return format_amount(self.amount)

    @property
    def amount_with_currency(self) -> str:
        return f"{format_amount(self.amount)} {self.currency_symbol}"


def format_amount(amount: Decimal | float | int) -> str:
    value = Decimal(str(amount))
    if value == value.to_integral_value():
        return str(int(value))
    return f"{value:.2f}"


def get_quote(duration_months: int) -> PriceQuote:
    duration = pricing.validate_duration(duration_months)
    return PriceQuote(
        duration_months=duration,
        duration_label=pricing.duration_label(duration),
        amount=pricing.price_for(duration),
    )


def quote_price(duration_months: int) -> Decimal:
    return pricing.price_for(duration_months)


__all__ = [
    "PriceQuote",
    "format_amount",
    "get_quote",
    "quote_price",
    "InvalidDurationError",
]
