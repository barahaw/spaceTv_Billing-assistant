"""Automatic and manual backup / restore of the local database + documents."""
from __future__ import annotations

import shutil
import tempfile
import zipfile
from datetime import datetime
from pathlib import Path
from typing import List, Optional

from app.core.config import PATHS
from app.core.database import configure_database, get_engine, init_db
from app.services.settings_service import settings_service


class BackupError(Exception):
    pass


def _db_file() -> Path:
    """Resolve the SQLite file backing the active engine."""
    try:
        database = get_engine().url.database
        if database and database != ":memory:":
            return Path(database)
    except Exception:
        pass
    return PATHS.database_file


def _documents_dir() -> Path:
    raw = settings_service.get("pdf_output_dir", "") or str(PATHS.documents_dir)
    path = Path(raw)
    if not path.exists():
        path = PATHS.documents_dir
    return path


def _backup_dir() -> Path:
    raw = settings_service.get("backup_dir", "") or str(PATHS.backups_dir)
    path = Path(raw)
    try:
        path.mkdir(parents=True, exist_ok=True)
    except OSError:
        path = PATHS.backups_dir
        path.mkdir(parents=True, exist_ok=True)
    return path


def backup_now(label: str = "backup") -> Path:
    """Create a zip archive of the database and generated documents."""
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    target = _backup_dir() / f"{label}_{stamp}.zip"
    db_file = _db_file()
    documents = _documents_dir()
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as zf:
        if db_file.exists():
            zf.write(db_file, arcname="database/space_tv_billing.db")
        if documents.exists():
            for file in documents.rglob("*"):
                if file.is_file():
                    zf.write(
                        file,
                        arcname=str(Path("documents") / file.relative_to(documents)),
                    )
        zf.writestr(
            "manifest.txt",
            f"Space TV Billing Assistant backup\ncreated={datetime.now().isoformat()}\n",
        )
    return target


def list_backups() -> List[Path]:
    directory = _backup_dir()
    if not directory.exists():
        return []
    return sorted(directory.glob("*.zip"), key=lambda p: p.stat().st_mtime, reverse=True)


def auto_backup_if_due() -> Optional[Path]:
    """Create at most one automatic backup per calendar day."""
    today = datetime.now().strftime("%Y%m%d")
    directory = _backup_dir()
    for _existing in directory.glob(f"auto_{today}*.zip"):
        return None
    if not _db_file().exists():
        return None
    try:
        return backup_now(label="auto")
    except Exception:
        return None


def restore_backup(zip_path: str | Path) -> None:
    """Restore database + documents from a backup archive.

    A safety backup of the current state is created first.
    """
    zip_path = Path(zip_path)
    if not zip_path.exists() or not zipfile.is_zipfile(zip_path):
        raise BackupError("ملف النسخة الاحتياطية غير صالح.")

    try:
        backup_now(label="pre_restore")
    except Exception:
        pass

    target_db = _db_file()
    documents_dir = _documents_dir()

    with zipfile.ZipFile(zip_path) as zf:
        names = set(zf.namelist())
        if "database/space_tv_billing.db" not in names:
            raise BackupError("النسخة الاحتياطية لا تحتوي على قاعدة البيانات.")

        tmp = Path(tempfile.mkdtemp(prefix="stv_restore_"))
        zf.extractall(tmp)
        restored_db = tmp / "database" / "space_tv_billing.db"

        # Capture current engine URL so we can reconnect after replacing the file.
        try:
            current_url = get_engine().url.render_as_string(hide_password=False)
        except Exception:
            current_url = None
        try:
            get_engine().dispose()
        except Exception:
            pass

        target_db.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(restored_db, target_db)

        restored_docs = tmp / "documents"
        if restored_docs.exists():
            documents_dir.mkdir(parents=True, exist_ok=True)
            for file in restored_docs.rglob("*"):
                if file.is_file():
                    rel = file.relative_to(restored_docs)
                    dest = documents_dir / rel
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copyfile(file, dest)

    configure_database(current_url)
    init_db()
    settings_service.reload()


__all__ = [
    "BackupError",
    "backup_now",
    "list_backups",
    "restore_backup",
    "auto_backup_if_due",
]
