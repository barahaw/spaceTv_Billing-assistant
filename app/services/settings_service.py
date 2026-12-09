"""Persistent key/value settings with sane defaults."""
from __future__ import annotations

from typing import Dict, Iterable, Mapping

from sqlalchemy import select

from app.core.config import PATHS
from app.core.database import get_session
from app.models.settings import AppSetting


def default_settings() -> Dict[str, str]:
    return {
        "app_name": "Space TV Billing Assistant",
        "logo_path": "",
        "currency": "ILS",
        "arabic_font": "Amiri",
        "pdf_output_dir": str(PATHS.documents_dir),
        "document_number_format": "STV-{year}-{seq:04d}",
        "theme": "light",
        "backup_dir": str(PATHS.backups_dir),
        # Company info placeholders - intentionally blank. Never fabricate.
        "company_name": "",
        "company_subtitle": "",
        "company_phone": "",
        "company_email": "",
        "company_address": "",
        "company_tax_id": "",
        "footer_text": "هذا المستند صادر لأغراض التوثيق الداخلي ولا يُعدّ إيصال دفع.",
        "finance_signature_label": "توقيع قسم المالية",
        "document_title_ar": "إشعار تسجيل اشتراك",
    }


class SettingsService:
    """Reads and writes settings rows, layering defaults underneath.

    Loading is lazy so the singleton can be imported before the database is
    initialized (tables created).
    """

    def __init__(self) -> None:
        self._cache: Dict[str, str] = dict(default_settings())
        self._loaded = False

    def _ensure_loaded(self) -> None:
        if self._loaded:
            return
        values = default_settings()
        with get_session() as session:
            for row in session.scalars(select(AppSetting)).all():
                values[row.key] = row.value
        self._cache = values
        self._loaded = True

    def reload(self) -> None:
        self._loaded = False
        self._ensure_loaded()

    def get(self, key: str, fallback: str = "") -> str:
        self._ensure_loaded()
        return self._cache.get(key, fallback)

    def get_int(self, key: str, fallback: int = 0) -> int:
        try:
            return int(self.get(key, str(fallback)))
        except (TypeError, ValueError):
            return fallback

    def all(self) -> Dict[str, str]:
        self._ensure_loaded()
        return dict(self._cache)

    def set(self, key: str, value: str) -> None:
        self.set_many({key: value})

    def set_many(self, values: Mapping[str, str]) -> None:
        with get_session() as session:
            for key, value in values.items():
                row = session.get(AppSetting, key)
                if row is None:
                    row = AppSetting(key=key, value=str(value))
                    session.add(row)
                else:
                    row.value = str(value)
        self._cache.update({k: str(v) for k, v in values.items()})

    def save_all(self, values: Mapping[str, str]) -> None:
        self.set_many(values)

    def keys(self) -> Iterable[str]:
        self._ensure_loaded()
        return self._cache.keys()


# Shared instance (lazy DB access happens inside methods).
settings_service = SettingsService()
