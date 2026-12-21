"""A new laptop with nobody to help: first start, the clock, problems at start and the two views."""
import ctypes
import os
import sqlite3
import tkinter
import unittest
from datetime import datetime, timedelta
from unittest.mock import patch

from tests import config, drop_connections, fresh_app, soldier
from tests.ui import UITest
from app import main
from app.database import backup
from app.ui import app_window
from app.ui.app_window import AppWindow


class FirstStart(UITest):
    def test_new_camp_starts_at_choose_a_password_and_then_at_the_beds(self):
        self.app.auth.db.update_user_password(1, self.app.auth.enc.hash_password(config.DEFAULT_ADMIN_PASS))
        self.app.auth.logout()
        self.app._show_login()
        self.pump()
        self.assertEqual(list(self.app.frames), ['new_password'])
        self.assertIn('Your username is admin.', ' '.join(self.texts(self.app)))
        for box in self.app.frames['new_password'].boxes:
            box.insert(0, 'camp-pass-9')
        self.click(self.app, 'Save and continue')
        self.assertEqual(self.app._current_frame, 'home')
        self.click(self.app, 'Set the beds')
        self.assertEqual(self.app.frames['admin'].tabs.get(), '  Beds  ')
        self.app._logout()
        self.pump()
        self.assertEqual(list(self.app.frames), ['login'])      # from now on: an ordinary login

    def test_no_word_about_example_beds_once_the_camp_is_in_use(self):
        self.svc.register_soldier(soldier())
        self.login()
        self.assertFalse([t for t in self.texts(self.app) if 'only an example' in t])

    def test_a_wrong_clock_is_pointed_out_but_blocks_nothing(self):
        class Battery(datetime):
            @classmethod
            def now(cls, tz=None):
                return cls(2015, 1, 1, 0, 5)
        with patch.object(app_window, 'datetime', Battery):
            self.login()
            self.assertIn("This laptop's clock says 01 Jan 2015, 00:05", ' '.join(self.texts(self.app)))
            self.click(self.app, 'Set the clock')
        self.assertEqual(self.opened, ['ms-settings:dateandtime'])
        self.assertEqual(self.app._current_frame, 'home')
        self.app._logout()
        self.login()
        self.assertFalse([t for t in self.texts(self.app) if 'clock says' in t])


class ArrivalTime(UITest):
    def setUp(self):
        super().setUp()
        self.login()
        self.visit = self.frame('register').visit

    def later(self, minutes=0, days=0):
        """As if the form had been left open that long."""
        t = datetime.now() + timedelta(minutes=minutes, days=days)
        return (patch('app.ui.components.forms.get_time_str', lambda: t.strftime('%H:%M')),
                patch('app.ui.components.forms.get_date_str', lambda: t.strftime('%d-%m-%Y')), t)

    def test_follows_the_clock_until_someone_types(self):
        a, b, t = self.later(minutes=25, days=1)
        with a, b:
            self.visit._follow_clock()
            self.assertEqual((self.visit.boxes['reporting_date'].get(), self.visit.boxes['reporting_time'].get()),
                             (t.strftime('%d-%m-%Y'), t.strftime('%H:%M')))
        self.visit._set('reporting_time', '0610')
        a, b, _ = self.later(minutes=50)
        with a, b:
            self.assertEqual(self.visit.values()['reporting_time'], '0610')

    def test_empty_boxes_mean_now(self):
        for key in ('reporting_date', 'reporting_time'):
            self.visit._set(key, '')
        now = self.visit.values()
        self.assertEqual(now['reporting_date'], datetime.now().strftime('%d-%m-%Y'))
        self.assertTrue(now['reporting_time'])
        self.visit._set('reporting_date', '01-01-2025')         # another day: the app cannot know the time
        self.assertEqual(self.visit.values()['reporting_time'], '')

    def test_leaving_today_needs_no_time_and_a_time_needs_no_date(self):
        from app.ui.components.forms import VisitFields
        self.svc.register_soldier(soldier())
        form = VisitFields(self.app, self.svc.open_visit(1))
        today = datetime.now().strftime('%d-%m-%Y')
        self.assertEqual((form.values()['despatch_date'], form.values()['despatch_time']), ('', ''))    # still in camp
        form._set('despatch_date', today)
        self.assertTrue(form.values()['despatch_time'])
        form._set('despatch_date', '')
        form._set('despatch_time', '0900')
        self.assertEqual(form.values()['despatch_date'], today)
        form.destroy()


class Views(UITest):
    def test_help_opens_the_guide_or_says_where_it_should_be(self):
        self.click(self.app, 'Help')            # before logging in
        self.login()
        self.click(self.app, 'Help')
        self.assertEqual(self.opened, ['User guide.pdf'] * 2)
        self.assertTrue(os.path.isfile(config.GUIDE_FILE))
        with patch.object(app_window, 'open_file_external', side_effect=FileNotFoundError):
            self.click(self.app, 'Help')
        self.assertIn('User guide.pdf', self.message())

    def test_lists_out_of_sight_get_the_new_colours_when_opened(self):
        self.login()
        for name in ('search', 'admin', 'home'):
            self.frame(name)
        self.click(self.app, 'Outdoor view')
        self.pump(0.3)
        self.assertEqual(self.app._current_frame, 'home')
        self.assertFalse([w for w in self.app.winfo_children() if hasattr(w, 'picture')])       # the picture is gone
        admin = self.frame('admin')
        admin.tabs.set('  Beds  ')
        self.pump()
        paper = config.COLORS['paper'][1].lower()
        for table in (self.app.frames['home'].table, admin.buildings, self.frame('search').table):
            self.assertEqual(str(table._head.cget('bg')).lower(), paper)
        self.click(self.app, 'Indoor view')


class StartProblems(unittest.TestCase):
    def setUp(self):
        _, self.svc = fresh_app()
        self.svc.register_soldier(soldier(name='Kept Safe'))
        self.backup = backup.create_backup()
        drop_connections()

    def break_records(self):
        for end in ('-wal', '-shm'):
            if os.path.exists(config.DB_PATH + end):
                os.remove(config.DB_PATH + end)
        with open(config.DB_PATH, 'r+b') as f:
            f.write(b'broken' * 500)

    @staticmethod
    def is_open(window):
        try:
            return bool(window.winfo_exists())
        except tkinter.TclError:
            return False

    def start(self, answer):
        with patch('tkinter.messagebox.askyesno', return_value=answer) as ask, patch('tkinter.messagebox.showinfo') as told:
            made = []
            begin = app_window.AppWindow.__init__
            with patch.object(app_window.AppWindow, '__init__', lambda w: (made.append(w), begin(w))[1]):
                app = main.open_window()
        self.windows = sum(self.is_open(w) for w in made)
        self.addCleanup(app.destroy)
        app.withdraw()
        return app, ask.called, told.call_args

    def test_damaged_records_are_brought_back_from_the_backup(self):
        self.break_records()
        app, asked, told = self.start(True)
        self.assertTrue(asked and told)
        self.assertEqual([s['name'] for s in app.auth.db.get_all_soldiers()], ['Kept Safe'])
        self.assertTrue([n for n in os.listdir(config.DATA_DIR) if 'before_restore' in n])
        self.assertEqual(self.windows, 1, 'the window that failed to open is still there')
        with open(config.LOG_FILE) as f:
            self.assertIn('DatabaseError', f.read())

    def test_nothing_is_replaced_without_a_yes(self):
        self.break_records()
        with self.assertRaises(sqlite3.DatabaseError):
            self.start(False)
        with open(config.DB_PATH, 'rb') as f:
            self.assertTrue(f.read(6) == b'broken')

    def test_a_damaged_backup_is_skipped(self):
        with open(os.path.join(config.BACKUP_DIR, 'backup_29990101_000000.zip'), 'wb') as f:
            f.write(b'not a zip')
        self.break_records()
        self.assertEqual(len(self.start(True)[0].auth.db.get_all_soldiers()), 1)

    def test_good_records_ask_nothing(self):
        self.assertFalse(self.start(True)[1])

    def test_messages_are_plain(self):
        self.assertIn('Move the whole Transit Camp folder', main.why_not(PermissionError())[1])
        self.assertIn('error_log.txt', main.why_not(ValueError('odd'))[1])


class SmallScreens(UITest):
    def test_shrinks_only_when_needed(self):
        import customtkinter as ctk
        scale = ctk.ScalingTracker.get_window_scaling(self.app)
        with patch.object(ctk, 'set_widget_scaling') as widgets, patch.object(ctk, 'set_window_scaling'):
            for width, height, expected in ((1920, 1032, None), (1366, 720, 688 / 700), (1024, 552, 520 / 700)):
                widgets.reset_mock()
                with patch.object(main, 'screen_space', lambda: (width * scale, height * scale)):
                    main.fit_small_screen(self.app)
                if expected is None:
                    widgets.assert_not_called()
                else:
                    self.assertAlmostEqual(widgets.call_args.args[0], expected, 2)

    def test_the_screen_is_measured_in_real_dots(self):
        # With Windows zoom, half the size here would make all text tiny
        screen = ctypes.windll.gdi32.GetDeviceCaps(ctypes.windll.user32.GetDC(0), 118)      # real width
        self.assertGreater(main.screen_space()[0], screen * .9)


if __name__ == '__main__':
    unittest.main()
