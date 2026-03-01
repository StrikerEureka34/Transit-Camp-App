"""
Database backup & restore utilities.
"""
import os
import shutil
import zipfile
from datetime import datetime

from app.config import DB_PATH, KEY_FILE, BACKUP_DIR, DATA_DIR


def create_backup() -> str:
    """Create a timestamped ZIP backup of the database and key file.
    Returns the path to the backup file.
    """
    ts = datetime.now().strftime('%Y%m%d_%H%M%S')
    backup_name = f"backup_{ts}.zip"
    backup_path = os.path.join(BACKUP_DIR, backup_name)

    with zipfile.ZipFile(backup_path, 'w', zipfile.ZIP_DEFLATED) as zf:
        if os.path.exists(DB_PATH):
            zf.write(DB_PATH, 'transit_camp.db')
        if os.path.exists(KEY_FILE):
            zf.write(KEY_FILE, '.keyfile')

    return backup_path


def list_backups() -> list[dict]:
    """Return list of available backups sorted newest-first."""
    backups = []
    if not os.path.isdir(BACKUP_DIR):
        return backups
    for name in sorted(os.listdir(BACKUP_DIR), reverse=True):
        if name.endswith('.zip') and name.startswith('backup_'):
            path = os.path.join(BACKUP_DIR, name)
            size_kb = os.path.getsize(path) / 1024
            backups.append({
                'name': name,
                'path': path,
                'size': f"{size_kb:.1f} KB",
                'date': name.replace('backup_', '').replace('.zip', ''),
            })
    return backups


def restore_backup(backup_path: str):
    """Restore database and key file from a backup ZIP.
    The caller must close the DB connection before calling this,
    and re-initialize after.
    """
    if not os.path.exists(backup_path):
        raise FileNotFoundError(f"Backup not found: {backup_path}")

    with zipfile.ZipFile(backup_path, 'r') as zf:
        names = zf.namelist()
        if 'transit_camp.db' in names:
            zf.extract('transit_camp.db', DATA_DIR)
        if '.keyfile' in names:
            zf.extract('.keyfile', DATA_DIR)


def delete_backup(backup_path: str):
    """Delete a backup file."""
    if os.path.exists(backup_path):
        os.remove(backup_path)
