"""Automatic daily backup and the USB copy."""
import os
import unittest
from datetime import date, timedelta
from unittest.mock import patch

from tests import config, fresh_app, soldier
from tests.ui import UITest
from app.database import backup


class DailyBackup(unittest.TestCase):
    def setUp(self):
        _, self.svc = fresh_app()

    def names(self):
        return [b['name'] for b in backup.list_backups()]

    def test_one_a_day_and_none_without_records(self):
        backup.daily_backup()
        self.assertEqual(self.names(), [])
        self.svc.register_soldier(soldier())
        backup.daily_backup()
        backup.daily_backup()
        name, = self.names()
        self.assertTrue(name.endswith('_auto.zip'))
        self.assertNotIn('backup', backup.list_backups()[0]['date'])

    def test_keeps_30_and_never_removes_backups_made_by_hand(self):
        self.svc.register_soldier(soldier())
        for i in range(1, 41):
            day = f"{date.today() - timedelta(days=i):%Y%m%d}"
            for ending in ('', '_auto'):
                open(os.path.join(config.BACKUP_DIR, f"backup_{day}_080000{ending}.zip"), 'w').close()
        backup.daily_backup()
        names = self.names()
        automatic = [n for n in names if n.endswith('_auto.zip')]
        self.assertEqual((len(automatic), len(names) - len(automatic)), (30, 40))
        self.assertTrue(automatic[0].startswith(f"backup_{date.today():%Y%m%d}"))

    def test_automatic_backup_can_be_restored(self):
        self.svc.register_soldier(soldier())
        backup.daily_backup()
        self.svc.db.close()
        backup.restore_backup(backup.list_backups()[0]['path'])


class BackupScreen(UITest):
    def notice(self):
        return ' '.join(self.texts(self.app._notice)) if self.app._notice else ''

    def test_login_makes_the_backup_and_a_failure_does_not_block_work(self):
        self.svc.register_soldier(soldier())
        with patch.object(backup, 'create_backup', side_effect=OSError('disk full')):
            self.login()
        self.assertEqual(self.app._current_frame, 'home')
        self.assertIn('disk full', self.notice())
        self.app._logout()
        self.login()
        self.assertEqual(len(backup.list_backups()), 1)
        self.assertNotIn('backup', self.notice())

    def test_admin_is_reminded_after_a_week_until_a_copy_is_made(self):
        db = self.app.auth.db
        self.svc.register_soldier(soldier())
        self.auth.create_user('clerk', 'secret-11', 'operator')
        db.set_setting('usb_copy', (date.today() - timedelta(days=8)).isoformat())
        self.login('clerk', 'secret-11')
        self.assertEqual(self.notice(), '')
        self.app._logout()
        self.login()
        self.assertIn('for 8 days', self.notice())
        usb = os.path.join(config.DATA_DIR, 'usb')
        os.makedirs(usb)
        with patch('app.ui.backup_frame.filedialog.askdirectory', return_value=usb):
            self.click(self.app, 'Copy now')
            self.assertEqual(len(os.listdir(usb)), 1)
            self.assertIn('same disk', self.notice())           # does not count as a USB copy
            self.assertEqual(self.app._days_since_usb_copy(), 8)
            with patch.object(backup, 'DATA_DIR', 'Z:/camp'), patch.object(backup, 'copy_backup_to'):
                self.app.frames['backup'].copy_to_usb()
        self.assertIn('Backup copied', self.notice())
        self.assertEqual(self.app._days_since_usb_copy(), 0)

    def test_a_new_day_updates_the_list_and_makes_a_backup(self):
        self.svc.register_soldier(soldier())
        self.login()
        for b in backup.list_backups():
            backup.delete_backup(b['path'])
        self.app._daily_checks()
        self.assertEqual(backup.list_backups(), [])             # same day: nothing to do
        self.app._checked_on = date.today() - timedelta(days=1)
        self.app._daily_checks()
        self.assertEqual(len(backup.list_backups()), 1)


if __name__ == '__main__':
    unittest.main()
