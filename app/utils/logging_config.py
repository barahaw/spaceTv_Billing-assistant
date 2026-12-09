"""Central logging configuration."""
from __future__ import annotations

import logging
from logging.handlers import RotatingFileHandler

from app.core.config import PATHS

_configured = False


def setup_logging(level: int = logging.INFO) -> logging.Logger:
    global _configured
    logger = logging.getLogger("space_tv")
    if _configured:
        return logger

    logger.setLevel(level)
    logger.propagate = False

    fmt = logging.Formatter(
        "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    try:
        PATHS.ensure_dirs()
        file_handler = RotatingFileHandler(
            PATHS.log_file, maxBytes=1_000_000, backupCount=3, encoding="utf-8"
        )
        file_handler.setFormatter(fmt)
        logger.addHandler(file_handler)
    except Exception:  # pragma: no cover - best effort logging
        pass

    console = logging.StreamHandler()
    console.setFormatter(fmt)
    logger.addHandler(console)

    _configured = True
    return logger


def get_logger(name: str = "space_tv") -> logging.Logger:
    return logging.getLogger(name)
