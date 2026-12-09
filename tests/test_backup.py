import zipfile

from app.services import backup_service, distributor_service, registration_service
from app.services.registration_service import RegistrationInput, SubscriptionFilter, list_subscriptions


def _add(name):
    d = distributor_service.find_by_name("عميد") or distributor_service.add_distributor("عميد")
    return registration_service.create_subscription(
        RegistrationInput(subscriber_name=name, duration_months=6, distributor_id=d.id)
    )


def test_backup_creates_valid_archive():
    _add("أحمد علي")
    path = backup_service.backup_now()
    assert path.exists()
    assert zipfile.is_zipfile(path)
    with zipfile.ZipFile(path) as zf:
        assert "database/space_tv_billing.db" in zf.namelist()
        assert "manifest.txt" in zf.namelist()


def test_restore_returns_to_backup_state():
    _add("أحمد علي")
    before = len(list_subscriptions(SubscriptionFilter()))
    backup_path = backup_service.backup_now()

    _add("محمد سالم")
    assert len(list_subscriptions(SubscriptionFilter())) == before + 1

    backup_service.restore_backup(backup_path)
    after = len(list_subscriptions(SubscriptionFilter()))
    assert after == before
