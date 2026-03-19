# utils/app_paths.py
from pathlib import Path
import os


APP_NAME = "ArticpureCleaningManager"


def get_app_data_dir() -> Path:
    """
    Writable per-user app data directory on Windows.
    Falls back safely if LOCALAPPDATA is missing.
    """
    base = os.getenv("LOCALAPPDATA")
    if base:
        root = Path(base)
    else:
        root = Path.home() / "AppData" / "Local"

    app_dir = root / APP_NAME
    app_dir.mkdir(parents=True, exist_ok=True)
    return app_dir


def get_data_dir() -> Path:
    p = get_app_data_dir() / "data"
    p.mkdir(parents=True, exist_ok=True)
    return p


def get_logs_dir() -> Path:
    p = get_app_data_dir() / "logs"
    p.mkdir(parents=True, exist_ok=True)
    return p


def get_backups_dir() -> Path:
    p = get_app_data_dir() / "backups"
    p.mkdir(parents=True, exist_ok=True)
    return p


def get_receipts_dir() -> Path:
    p = get_app_data_dir() / "receipts"
    p.mkdir(parents=True, exist_ok=True)
    return p


def get_reports_dir() -> Path:
    p = get_app_data_dir() / "reports"
    p.mkdir(parents=True, exist_ok=True)
    return p