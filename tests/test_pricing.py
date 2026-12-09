from decimal import Decimal

import pytest

from app.core import pricing
from app.services.pricing_service import format_amount, get_quote
from app.utils.arabic import amount_to_arabic_words


def test_six_months_is_50():
    assert pricing.price_for(6) == Decimal("50")


def test_one_year_is_90():
    assert pricing.price_for(12) == Decimal("90")


@pytest.mark.parametrize("bad", [0, 1, 3, 9, 11, 13, 24, -6])
def test_invalid_duration_raises(bad):
    with pytest.raises(pricing.InvalidDurationError):
        pricing.price_for(bad)


def test_price_consistency_and_immutability_of_values():
    # The canonical mapping must exactly match the business rules.
    assert pricing.PRICES == {6: Decimal("50"), 12: Decimal("90")}


def test_quote_labels_and_display():
    q6 = get_quote(6)
    q12 = get_quote(12)
    assert q6.amount == Decimal("50")
    assert q12.amount == Decimal("90")
    assert q6.duration_label == "6 شهور"
    assert q12.duration_label == "سنة"
    assert format_amount(q6.amount) == "50"


def test_amount_words():
    assert "خمسون" in amount_to_arabic_words(50)
    assert "تسعون" in amount_to_arabic_words(90)
