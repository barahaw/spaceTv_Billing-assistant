"""Application configuration and filesystem paths.

Handles both development execution and PyInstaller-frozen execution.
Data is always stored outside the executable so upgrades never delete it.
"""
from __future__ import annotations

import os
import sys
from dataclasses import dataclass
from pathlib import Path

APP_NAME = "Space TV Billing Assistant"
APP_SLUG = "SpaceTVBillingAssistant"


def is_frozen() -> bool:
    """True when running from a PyInstaller bundle."""
    return getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS")


def resource_dir() -> Path:
    """Directory containing bundled read-only resources (fonts, icons, images)."""
    if is_frozen():
        return Path(sys._MEIPASS) / "app" / "resources"
    return Path(__file__).resolve().parent.parent / "resources"


def project_root() -> Path:
    if is_frozen():
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent.parent


def _default_data_root() -> Path:
    """Writable data root, kept outside the executable for safe upgrades."""
    if is_frozen():
        appdata = os.environ.get("APPDATA")
        if appdata:
            return Path(appdata) / APP_SLUG
        return Path.home() / "." + APP_SLUG
    return project_root() / "data"


@dataclass(frozen=True)
class AppPaths:
    resource_dir: Path
    data_dir: Path
    database_dir: Path
    documents_dir: Path
    backups_dir: Path
    exports_dir: Path
    logs_dir: Path

    @property
    def database_file(self) -> Path:
        return self.database_dir / "space_tv_billing.db"

    @property
    def log_file(self) -> Path:
        return self.logs_dir / "space_tv.log"

    @property
    def fonts_dir(self) -> Path:
        return self.resource_dir / "fonts"

    @property
    def icons_dir(self) -> Path:
        return self.resource_dir / "icons"

    @property
    def images_dir(self) -> Path:
        return self.resource_dir / "images"

    def ensure_dirs(self) -> None:
        for d in (
            self.data_dir,
            self.database_dir,
            self.documents_dir,
            self.backups_dir,
            self.exports_dir,
            self.logs_dir,
        ):
            d.mkdir(parents=True, exist_ok=True)


def get_paths() -> AppPaths:
    data_root = _default_data_root()
    paths = AppPaths(
        resource_dir=resource_dir(),
        data_dir=data_root,
        database_dir=data_root / "database",
        documents_dir=data_root / "documents",
        backups_dir=data_root / "backups",
        exports_dir=data_root / "exports",
        logs_dir=data_root / "logs",
    )
    paths.ensure_dirs()
    return paths


# Module-level singleton, created on first import.
PATHS = get_paths()
