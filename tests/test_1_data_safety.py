"""Backups, restore and the encryption key."""
import os
import sqlite3
import unittest
import zipfile

from tests import config, drop_connections, fresh_app, soldier
from app.database import backup


class DataSafety(unittest.TestCase):
    def setUp(self):
        self.auth, self.svc = fresh_app()
        self.svc.register_soldier(soldier(name='First Man'))

    def names(self):
        return sorted(s['name'] for s in self.svc.db.get_all_soldiers())

    def reopen(self):
        drop_connections()
        from app.services.soldier_service import SoldierService
        self.svc = SoldierService()

    def restore(self, path):
        self.svc.db.close()
        backup.restore_backup(path)
        self.reopen()

    def test_backup_contains_the_newest_records(self):
        path = backup.create_backup()
        with zipfile.ZipFile(path) as zf:
            zf.extract('transit_camp.db', config.DATA_DIR + '/check')
        conn = sqlite3.connect(config.DATA_DIR + '/check/transit_camp.db')
        count = conn.execute('SELECT COUNT(*) FROM soldiers').fetchone()[0]
        conn.close()
        self.assertEqual(count, 1)

    def test_restore_brings_back_the_old_records(self):
        path = backup.create_backup()
        self.svc.register_soldier(soldier(army_no='7654321B', name='Second Man'))
        self.restore(path)
        self.assertEqual(self.names(), ['First Man'])

    def test_restore_works_twice(self):
        path = backup.create_backup()
        self.restore(path)
        self.restore(path)
        self.assertEqual(self.names(), ['First Man'])

    def test_restore_from_another_computer_brings_its_key(self):
        with open(backup.create_backup(), 'rb') as f:
            saved = f.read()
        _, self.svc = fresh_app()        # new computer: different key, empty database
        path = os.path.join(config.DATA_DIR, 'from_usb.zip')
        with open(path, 'wb') as f:
            f.write(saved)
        self.restore(path)
        self.assertEqual(self.names(), ['First Man'])

    def bad_zip(self, **files):
        path = os.path.join(config.DATA_DIR, 'bad.zip')
        with zipfile.ZipFile(path, 'w') as zf:
            for name, content in files.items():
                zf.writestr({'db': 'transit_camp.db', 'key': '.keyfile'}.get(name, name), content)
        return path

    def test_bad_backups_are_refused_and_data_is_untouched(self):
        with open(config.KEY_FILE, 'rb') as f:
            key = f.read()
        text = os.path.join(config.DATA_DIR, 'notes.zip')
        with open(text, 'w') as f:
            f.write('not a zip')
        empty_db = os.path.join(config.DATA_DIR, 'empty.db')
        sqlite3.connect(empty_db).close()
        for label, path in {
            'not a zip': text,
            'export zip': self.bad_zip(**{'soldiers.csv': 'a,b'}),
            'no key': self.bad_zip(db=b'x'),
        }.items():
            with self.subTest(label):
                self.svc.db.close()
                with self.assertRaises(ValueError):
                    backup.restore_backup(path)
                self.assertEqual(self.names(), ['First Man'])
        for label, db in {'broken database': b'x' * 5000, 'empty database': b''}.items():
            with self.subTest(label):
                self.svc.db.close()
                with self.assertRaises(ValueError):
                    backup.restore_backup(self.bad_zip(db=db, key=key))
                self.assertEqual(self.names(), ['First Man'])

    def test_backup_with_the_wrong_key_is_refused(self):
        from cryptography.fernet import Fernet
        good = backup.create_backup()
        with zipfile.ZipFile(good) as zf:
            db = zf.read('transit_camp.db')
        self.svc.db.close()
        with self.assertRaises(ValueError):
            backup.restore_backup(self.bad_zip(db=db, key=Fernet.generate_key()))
        self.assertEqual(self.names(), ['First Man'])

    def test_restore_while_another_copy_is_open_changes_nothing(self):
        path = backup.create_backup()
        self.svc.register_soldier(soldier(army_no='7654321B', name='Second Man'))
        with self.assertRaisesRegex(OSError, 'other copy'):
            backup.restore_backup(path)          # database still open
        self.reopen()
        self.assertEqual(self.names(), ['First Man', 'Second Man'])

    def test_missing_key_stops_the_app_and_creates_no_new_key(self):
        from app.utils.encryption import KeyFileError
        drop_connections()
        os.remove(config.KEY_FILE)
        with self.assertRaises(KeyFileError):
            self.reopen()
        self.assertFalse(os.path.exists(config.KEY_FILE))

    def test_wrong_key_stops_the_app(self):
        from cryptography.fernet import Fernet
        from app.utils.encryption import KeyFileError
        drop_connections()
        os.remove(config.KEY_FILE)
        with open(config.KEY_FILE, 'wb') as f:
            f.write(Fernet.generate_key())
        with self.assertRaises(KeyFileError):
            self.reopen()


if __name__ == '__main__':
    unittest.main()
