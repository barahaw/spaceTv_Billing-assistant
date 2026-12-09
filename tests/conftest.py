"""Pytest fixtures: isolated SQLite database per test."""
from __future__ import annotations

import pytest

from app.core.database import configure_database, get_engine, init_db
from app.services.settings_service import settings_service


@pytest.fixture(autouse=True)
def _isolated_db(tmp_path):
    try:
        get_engine().dispose()
    except Exception:
        pass
    db_file = tmp_path / "test.db"
    configure_database(f"sqlite:///{db_file.as_posix()}")
    init_db()
    settings_service.reload()
    settings_service.set_many(
        {
            "pdf_output_dir": str(tmp_path / "documents"),
            "backup_dir": str(tmp_path / "backups"),
        }
    )
    yield
