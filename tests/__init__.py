"""Automated tests. Run from the project folder:  venv\\Scripts\\python -m unittest

Every test uses a temporary data folder, never the real one in data/.
"""
import atexit
import os
import shutil
import tempfile

import app.config as config

_TMP = tempfile.mkdtemp(prefix='transit_camp_test_')
config.DATA_DIR = _TMP
config.BACKUP_DIR = os.path.join(_TMP, 'backups')
config.QR_DIR = os.path.join(_TMP, 'qr_codes')
config.DB_PATH = os.path.join(_TMP, 'transit_camp.db')
config.KEY_FILE = os.path.join(_TMP, '.keyfile')
config.LOG_FILE = os.path.join(_TMP, 'error_log.txt')


def drop_connections():
    """Close the database and forget cached services, as a restart would."""
    from app.database.db_manager import DatabaseManager
    from app.utils.encryption import EncryptionManager
    if DatabaseManager._instance:
        DatabaseManager._instance.close()
    DatabaseManager._instance = EncryptionManager._instance = None


def fresh_app():
    """Empty data folder, logged in as the default admin. Returns (auth, soldier service)."""
    drop_connections()
    shutil.rmtree(_TMP)
    for folder in (_TMP, config.BACKUP_DIR, config.QR_DIR):
        os.makedirs(folder)
    from app.services.auth_service import AuthService
    from app.services.soldier_service import SoldierService
    auth = AuthService()
    auth.login(config.DEFAULT_ADMIN_USER, config.DEFAULT_ADMIN_PASS)
    return auth, SoldierService()


def soldier(**changes):
    """Valid registration data; pass only what a test cares about."""
    return {'army_no': '1234567A', 'rank': 'Sep', 'name': 'Test Soldier', 'fmn': '7 Div',
            'mobile_no': '9876543210', 'reporting_date': '20-12-2025',
            'reporting_time': '08:00', **changes}


atexit.register(lambda: (drop_connections(), shutil.rmtree(_TMP, ignore_errors=True)))
