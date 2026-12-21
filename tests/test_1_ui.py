"""Restore screen."""
import os

from tests import config, soldier
from tests.ui import UITest
from app.database import backup


class RestoreScreen(UITest):
    def setUp(self):
        super().setUp()
        self.svc.register_soldier(soldier(name='First Man'))
        self.path = backup.create_backup()

    def test_restore_returns_to_login_even_for_a_user_not_in_the_backup(self):
        self.app.auth.create_user('later', 'secret1', 'admin')
        self.login('later', 'secret1')
        self.svc.register_soldier(soldier(army_no='7654321B', name='Second Man'))
        self.frame('backup')._do_restore(self.path)
        self.pump()
        self.assertIn('Restore Complete', self.message())
        self.assertIsNone(self.app.auth.current_user)
        self.assertEqual(list(self.app.frames), ['login'])
        self.assertEqual([s['name'] for s in self.app.auth.db.get_all_soldiers()], ['First Man'])

    def test_failed_restore_says_so_and_keeps_working(self):
        bad = os.path.join(config.DATA_DIR, 'notes.zip')
        with open(bad, 'w') as f:
            f.write('x')
        self.login()
        self.frame('backup')._do_restore(bad)
        self.pump()
        self.assertIn('Restore Failed', self.message())
        self.assertEqual(len(self.svc.get_all()), 1)
