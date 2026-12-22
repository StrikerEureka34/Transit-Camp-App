"""
Database backup & restore utilities.
"""
import os
import shutil
import sqlite3
import tempfile
import zipfile
from contextlib import closing
from datetime import date, datetime

from app.config import DB_PATH, KEY_FILE, BACKUP_DIR, DATA_DIR
from app.utils.encryption import hide_file, key_matches_database


KEEP_AUTOMATIC = 30     # backups made by hand are never removed


def create_backup(automatic: bool = False) -> str:
    """Create a timestamped ZIP backup of the database and key file.
    Returns the path to the backup file.
    """
    ts = datetime.now().strftime('%Y%m%d_%H%M%S')
    backup_path = os.path.join(BACKUP_DIR, f"backup_{ts}{'_auto' * automatic}.zip")

    with tempfile.TemporaryDirectory(dir=DATA_DIR) as tmp:
        # Copy through SQLite: recent changes live in transit_camp.db-wal,
        # so zipping transit_camp.db directly would miss them.
        snapshot = os.path.join(tmp, 'transit_camp.db')
        with closing(sqlite3.connect(DB_PATH)) as src, closing(sqlite3.connect(snapshot)) as dst:
            src.backup(dst)
        _check_backup(snapshot, KEY_FILE)

        part = os.path.join(tmp, 'backup.zip')
        with zipfile.ZipFile(part, 'w', zipfile.ZIP_DEFLATED) as zf:
            zf.write(snapshot, 'transit_camp.db')
            zf.write(KEY_FILE, '.keyfile')
        os.replace(part, backup_path)

    return backup_path


def daily_backup():
    """One backup a day without anyone asking, keeping the newest 30."""
    names = [b['name'] for b in list_backups()]
    if any(n.startswith(f"backup_{date.today():%Y%m%d}") for n in names):
        return
    with closing(sqlite3.connect(DB_PATH)) as conn:
        if not conn.execute('SELECT 1 FROM soldiers LIMIT 1').fetchone():
            return      # if records ever vanish, empty backups must not push out the good ones
    create_backup(automatic=True)
    automatic = [b['path'] for b in list_backups() if b['name'].endswith('_auto.zip')]
    for path in automatic[KEEP_AUTOMATIC:]:
        delete_backup(path)


# ponytail: Windows' usual folder for files waiting to go on a CD; a folder moved by IT is not followed
CD_FOLDER = os.path.join(os.environ.get('LOCALAPPDATA', ''), 'Microsoft', 'Windows', 'Burn', 'Burn')


def copy_backup_to(folder: str, cd: bool = False) -> str:
    """Make a new backup, copy it to the folder and check the copy. Returns its path.
    A blank CD cannot take a file directly: then the copy waits in CD_FOLDER, for Windows to burn."""
    path = create_backup()
    try:
        copy = shutil.copy(path, folder)
    except OSError:
        if not cd:
            raise
        os.makedirs(CD_FOLDER, exist_ok=True)
        copy = shutil.copy(path, CD_FOLDER)
    with zipfile.ZipFile(copy) as zf:
        if zf.testzip():
            raise OSError("The copy is damaged. Please try another CD or folder.")
    return copy


def cd_drives() -> list[str]:
    """Drive letters Windows calls CD or DVD drives, e.g. ['E:/']."""
    try:
        import ctypes
        return [f"{c}:/" for c in 'DEFGHIJKLMNOPQRSTUVWXYZ' if ctypes.windll.kernel32.GetDriveTypeW(f"{c}:\\") == 5]
    except AttributeError:      # not on Windows
        return []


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
                'date': _when_made(name),
            })
    return backups


def _when_made(name: str) -> str:
    """backup_20261221_224905.zip -> 21 Dec 2026, 22:49"""
    try:
        return datetime.strptime(name[7:22], '%Y%m%d_%H%M%S').strftime('%d %b %Y, %H:%M')
    except ValueError:
        return name


def _check_backup(db_path: str, key_path: str):
    """Raise ValueError unless this is a healthy database with the key that opens it."""
    try:
        with closing(sqlite3.connect(db_path)) as conn:
            healthy = conn.execute('PRAGMA integrity_check').fetchone()[0] == 'ok'
            users = conn.execute('SELECT COUNT(*) FROM users').fetchone()[0]
            conn.execute('SELECT 1 FROM soldiers LIMIT 1')
            conn.execute('SELECT 1 FROM visits LIMIT 1')
    except sqlite3.DatabaseError:
        healthy = users = False
    if not healthy or not users:
        raise ValueError("This backup is empty or damaged. Your current data was not changed.")
    if not key_matches_database(key_path, db_path):
        raise ValueError("The key in this backup does not open its records. "
                         "Your current data was not changed.")


def restore_backup(backup_path: str):
    """Restore database and key file from a backup ZIP.
    The caller must close the DB connection before calling this,
    and re-initialize after. Raises ValueError, changing nothing, if the backup is bad.
    The replaced files are kept next to the new ones as *.before_restore.
    """
    if not os.path.exists(backup_path):
        raise FileNotFoundError(f"Backup not found: {backup_path}")
    if not zipfile.is_zipfile(backup_path):
        raise ValueError("This file is not a backup made by this app.")

    with tempfile.TemporaryDirectory(dir=DATA_DIR) as tmp:
        with zipfile.ZipFile(backup_path) as zf:
            if not {'transit_camp.db', '.keyfile'} <= set(zf.namelist()):
                raise ValueError("This file is not a backup made by this app.")
            new_db = zf.extract('transit_camp.db', tmp)
            new_key = zf.extract('.keyfile', tmp)
        _check_backup(new_db, new_key)
        try:
            _swap_in({new_db: DB_PATH, new_key: KEY_FILE})
        except OSError as e:
            raise OSError("The data files are in use. Close any other copy of the app "
                          "and try again. Your current data was not changed.") from e
    hide_file(KEY_FILE)


def _swap_in(files: dict[str, str]):
    """Replace all targets, or put every original back if any step fails."""
    if os.path.exists(DB_PATH):
        # Fold any leftover -wal file into the old database before setting it aside
        with closing(sqlite3.connect(DB_PATH)) as conn:
            try:
                conn.execute('PRAGMA wal_checkpoint(TRUNCATE)')
            except sqlite3.DatabaseError:
                pass  # the current database is damaged; restoring is the cure
    for extra in ('-wal', '-shm'):
        if os.path.exists(DB_PATH + extra):
            os.remove(DB_PATH + extra)

    moved = []
    try:
        for new, target in files.items():
            old = target + '.before_restore'
            if os.path.exists(target):
                os.replace(target, old)
                moved.append((old, target))
            shutil.move(new, target)
    except OSError:
        for old, target in moved:
            os.replace(old, target)
        raise


def delete_backup(backup_path: str):
    """Delete a backup file."""
    if os.path.exists(backup_path):
        os.remove(backup_path)
