"""Who can do what."""
import unittest

import customtkinter as ctk

from tests import config, fresh_app, soldier
from tests.ui import UITest


class AccessRules(unittest.TestCase):
    def setUp(self):
        self.auth, _ = fresh_app()
        self.admin_id = self.auth.user_id
        self.auth.create_user('clerk', 'secret1', 'operator')
        self.clerk_id = next(u['id'] for u in self.auth.get_all_users() if u['username'] == 'clerk')

    def test_operator_cannot_manage_users(self):
        self.auth.login('clerk', 'secret1')
        self.assertFalse(self.auth.create_user('boss', 'secret1', 'admin')[0])
        self.assertFalse(self.auth.change_password(self.admin_id, 'hacked1')[0])
        self.assertFalse(self.auth.toggle_user(self.admin_id, False)[0])
        self.assertTrue(self.auth.login(config.DEFAULT_ADMIN_USER, config.DEFAULT_ADMIN_PASS)[0])

    def test_nobody_logged_in_cannot_manage_users(self):
        self.auth.logout()
        self.assertFalse(self.auth.create_user('boss', 'secret1', 'admin')[0])

    def test_anyone_can_change_their_own_password(self):
        self.auth.login('clerk', 'secret1')
        self.assertTrue(self.auth.change_password(self.clerk_id, 'secret2')[0])
        self.assertTrue(self.auth.login('clerk', 'secret2')[0])

    def test_admin_can_disable_others_but_not_themselves(self):
        self.assertFalse(self.auth.toggle_user(self.admin_id, False)[0])
        self.assertTrue(self.auth.toggle_user(self.clerk_id, False)[0])
        self.assertFalse(self.auth.login('clerk', 'secret1')[0])
        self.assertTrue(self.auth.toggle_user(self.clerk_id, True)[0])

    def test_default_password_must_be_changed_and_cannot_be_reused(self):
        self.auth.login(config.DEFAULT_ADMIN_USER, config.DEFAULT_ADMIN_PASS)
        self.assertTrue(self.auth.must_change_password)
        self.assertFalse(self.auth.change_password(self.admin_id, config.DEFAULT_ADMIN_PASS)[0])
        self.assertTrue(self.auth.must_change_password)
        self.assertTrue(self.auth.change_password(self.admin_id, 'camp-pass-1')[0])
        self.assertFalse(self.auth.must_change_password)
        self.auth.login(config.DEFAULT_ADMIN_USER, 'camp-pass-1')
        self.assertFalse(self.auth.must_change_password)


class AccessScreens(UITest):
    def test_operator_sees_no_admin_backup_or_export(self):
        self.auth.create_user('clerk', 'secret1', 'operator')
        self.login('clerk', 'secret1')
        self.assertEqual(self.app._current_frame, 'dashboard')
        self.assertFalse({'admin', 'backup'} & (set(self.app.frames) | set(self.app._nav_buttons)))
        labels = [w.cget('text') for w in self.walk(self.app) if isinstance(w, ctk.CTkButton)]
        self.assertFalse([t for t in labels if 'Export' in t or 'Admin' in t or 'Backup' in t])
        self.app.show_frame('admin')                       # must not blank the window
        self.assertEqual(self.app._current_frame, 'dashboard')
        self.assertTrue(self.app.frames['dashboard'].winfo_ismapped())

    def test_admin_sees_everything_and_is_told_why_they_cannot_disable_themselves(self):
        self.login()
        self.click(self.app.frames['dashboard'], 'Backup')
        self.assertEqual(self.app._current_frame, 'backup')
        self.click(self.frame('admin'), 'Disable')
        self.assertIn('your own account', self.message())
        self.assertTrue(self.app.auth.get_all_users()[0]['is_active'])

    def test_default_password_is_not_shown_and_must_be_changed(self):
        self.assertFalse([t for t in self.texts(self.app) if config.DEFAULT_ADMIN_PASS in t])
        db = self.app.auth.db
        db.update_user_password(1, self.app.auth.enc.hash_password(config.DEFAULT_ADMIN_PASS))
        self.login(password=config.DEFAULT_ADMIN_PASS)
        self.assertEqual(list(self.app.frames), ['new_password'])
        frame = self.app.frames['new_password']
        for first, second in (('abc', 'abc'), ('camp-pass-2', 'different'),
                              (config.DEFAULT_ADMIN_PASS,) * 2):
            frame.first.delete(0, 'end'); frame.first.insert(0, first)
            frame.second.delete(0, 'end'); frame.second.insert(0, second)
            self.click(frame, 'Save')
            self.assertTrue(frame.error_label.cget('text'))
        for entry in (frame.first, frame.second):
            entry.delete(0, 'end'); entry.insert(0, 'camp-pass-2')
        self.click(frame, 'Save')
        self.assertEqual(self.app._current_frame, 'dashboard')
        self.app._do_logout()
        self.pump()
        self.login(password='camp-pass-2')
        self.assertEqual(self.app._current_frame, 'dashboard')
