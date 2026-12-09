from datetime import date, timedelta

import pytest

from app.services import distributor_service, registration_service
from app.services.registration_service import (
    DistributorNotFoundError,
    RegistrationError,
    RegistrationInput,
    SubscriptionFilter,
    list_subscriptions,
)


def _make(**kw):
    base = dict(
        subscriber_name="بهاء اسماعيل ابو حمدان قيسيه",
        duration_months=6,
        requesting_person="عميد مخارزة",
        documentation_type="activation",
    )
    base.update(kw)
    return RegistrationInput(**base)


def test_create_stores_fields_and_separates_requester_from_distributor():
    d = distributor_service.add_distributor("عميد")
    sub = registration_service.create_subscription(_make(distributor_id=d.id))

    assert sub.subscriber_name == "بهاء اسماعيل ابو حمدان قيسيه"
    assert sub.requesting_person == "عميد مخارزة"
    assert sub.distributor_name == "عميد"
    assert sub.requesting_person != sub.distributor_name
    assert sub.duration_months == 6
    assert float(sub.price) == 50.0
    assert sub.documentation_type == "activation"


def test_price_is_derived_not_user_supplied():
    d = distributor_service.add_distributor("عميد")
    sub6 = registration_service.create_subscription(_make(distributor_id=d.id, duration_months=6))
    sub12 = registration_service.create_subscription(_make(distributor_id=d.id, duration_months=12))
    assert float(sub6.price) == 50.0
    assert float(sub12.price) == 90.0


def test_unique_sequential_document_numbers():
    d = distributor_service.add_distributor("عميد")
    subs = [
        registration_service.create_subscription(_make(distributor_id=d.id))
        for _ in range(3)
    ]
    numbers = [s.document_number for s in subs]
    assert len(set(numbers)) == 3
    assert numbers[0].endswith("0001")
    assert numbers[1].endswith("0002")
    assert numbers[2].endswith("0003")


def test_persistence_across_reads():
    d = distributor_service.add_distributor("عميد")
    sub = registration_service.create_subscription(_make(distributor_id=d.id))
    reloaded = registration_service.get_subscription(sub.id)
    assert reloaded is not None
    assert reloaded.subscriber_name == sub.subscriber_name
    assert reloaded.document_number == sub.document_number


def test_duplicate_warning_detection():
    d = distributor_service.add_distributor("عميد")
    reg_date = date(2026, 5, 1)
    registration_service.create_subscription(_make(distributor_id=d.id, registration_date=reg_date))
    dups = registration_service.find_potential_duplicates(
        "بهاء اسماعيل ابو حمدان قيسيه", d.id, reg_date
    )
    assert len(dups) == 1


def test_missing_distributor_raises():
    with pytest.raises(DistributorNotFoundError):
        registration_service.create_subscription(_make(distributor_id=None, distributor_name="غير موجود"))


def test_empty_subscriber_rejected():
    d = distributor_service.add_distributor("عميد")
    with pytest.raises(RegistrationError):
        registration_service.create_subscription(_make(distributor_id=d.id, subscriber_name="   "))


def test_filtering_and_search():
    d1 = distributor_service.add_distributor("عميد")
    d2 = distributor_service.add_distributor("سامر")
    registration_service.create_subscription(
        _make(distributor_id=d1.id, subscriber_name="أحمد علي", duration_months=6)
    )
    registration_service.create_subscription(
        _make(distributor_id=d2.id, subscriber_name="محمد سالم", duration_months=12)
    )
    by_dist = list_subscriptions(SubscriptionFilter(distributor_id=d1.id))
    assert len(by_dist) == 1
    assert by_dist[0].subscriber_name == "أحمد علي"
    by_dur = list_subscriptions(SubscriptionFilter(duration_months=12))
    assert len(by_dur) == 1
    by_name = list_subscriptions(SubscriptionFilter(subscriber="سالم"))
    assert len(by_name) == 1
