# utils/db_backup.py
import shutil
from datetime import datetime

from data.database import DB_PATH
from utils.app_paths import get_backups_dir


BACKUP_DIR = get_backups_dir()
MAX_BACKUPS = 30


def ensure_backup_dir():
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    return BACKUP_DIR


def create_db_backup() -> str:
    ensure_backup_dir()

    if not DB_PATH.exists():
        raise FileNotFoundError(f"Database file not found: {DB_PATH}")

    stamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    backup_path = BACKUP_DIR / f"cleaning_backup_{stamp}.db"

    shutil.copy2(DB_PATH, backup_path)
    prune_old_backups()

    return str(backup_path)


def list_backups():
    ensure_backup_dir()
    return sorted(BACKUP_DIR.glob("cleaning_backup_*.db"), reverse=True)


def prune_old_backups(max_backups: int = MAX_BACKUPS) -> None:
    backups = list_backups()
    for old_file in backups[max_backups:]:
        try:
            old_file.unlink()
        except Exception:
            pass


def restore_db_backup(backup_path: str) -> str:
    from pathlib import Path

    src = Path(backup_path)

    if not src.exists():
        raise FileNotFoundError(f"Backup file not found: {src}")

    ensure_backup_dir()
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)

    if DB_PATH.exists():
        safety_backup = create_db_backup()
    else:
        safety_backup = ""

    shutil.copy2(src, DB_PATH)
    return safety_backup