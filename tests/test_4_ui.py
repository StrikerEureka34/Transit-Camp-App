"""Everyday use: navigation, search, pop-ups and small windows."""
import customtkinter as ctk

from tests import soldier
from tests.ui import UITest
from app.ui.components.styled_widgets import ConfirmDialog, MessageBox


class EverydayUse(UITest):
    def setUp(self):
        super().setUp()
        self.sid = self.svc.register_soldier(soldier(name='Ram Kumar'))[2]
        self.login()

    def scan(self, text):
        scan = self.frame('scan')
        scan.manual_entry.insert(0, text)
        scan._manual_lookup()
        self.pump()
        return scan

    def test_back_from_details_retraces_the_steps(self):
        self.click(self.scan(self.sid), 'View Details')
        seen = [self.app._current_frame]
        for _ in range(3):
            frame = self.app.frames[self.app._current_frame]
            if self.app._current_frame != 'dashboard':
                self.click(frame, 'Back')
            seen.append(self.app._current_frame)
        self.assertEqual(seen, ['detail', 'scan', 'dashboard', 'dashboard'])

    def search(self, text):
        search = self.frame('search')
        search.search_entry.delete(0, 'end')
        search.search_entry.insert(0, text)
        search._do_search()
        self.pump()
        return search

    def test_search_shows_changes_when_you_come_back(self):
        search = self.search('ram')
        self.click(search, 'View')
        self.svc.update_soldier(1, {'name': 'Ram Singh'})
        self.app.go_back()
        self.pump()
        self.assertIn('Ram Singh', self.texts(search))
        self.assertNotIn('Ram Kumar', self.texts(search))

    def test_search_buttons_stay_visible_in_a_small_window(self):
        self.svc.update_soldier(1, {'name': 'A Very Long Name Indeed That Goes On And On',
                                    'fmn': 'Some Very Long Formation Name'})
        self.app.geometry('1024x700+-4000+0')
        search = self.search('very')
        self.pump(0.4)
        for text in ('Search', 'Show All', 'Export ZIP', 'View'):
            with self.subTest(text):
                self.assertTrue(self.visible(self.button(search, text), self.app))

    def test_half_filled_form_keeps_its_dates(self):
        form = self.frame('register')
        form.entries['name'].insert(0, 'Half Done')
        for key, value in (('reporting_date', '01-12-2026'), ('reporting_time', '0800')):
            form.entries[key].delete(0, 'end')
            form.entries[key].insert(0, value)
        self.frame('search')
        self.frame('register')
        self.assertEqual((form.entries['name'].get(), form.entries['reporting_date'].get(),
                          form.entries['reporting_time'].get()), ('Half Done', '01-12-2026', '0800'))

    def test_empty_form_gets_the_current_date(self):
        form = self.frame('register')
        form.entries['reporting_date'].delete(0, 'end')
        form.entries['reporting_date'].insert(0, '01-12-2020')     # left open since then
        self.frame('search')
        self.frame('register')
        self.assertNotEqual(form.entries['reporting_date'].get(), '01-12-2020')

    def test_long_messages_keep_their_ok_button(self):
        self.search('ram')._export_zip()
        self.pump(0.3)
        box, = self.popups(MessageBox)
        self.assertTrue(self.visible(self.button(box, 'OK'), box))
        self.message()
        ConfirmDialog(self.app, message='Restore from a file with quite a long name.zip?\n' * 6)
        self.pump(0.3)
        box, = self.popups(ConfirmDialog)
        self.assertTrue(self.visible(self.button(box, 'No'), box))

    def test_keyboard_closes_popups_and_focus_returns_to_the_scan_box(self):
        scan = self.scan('TC-209901-00001')
        box, = self.popups(MessageBox)
        box.event_generate('<Escape>')
        self.pump()
        self.assertFalse(self.popups())
        self.assertIs(self.app.focus_lastfor(), scan.manual_entry._entry)
        done = []
        box = ConfirmDialog(self.app, on_confirm=lambda: done.append(1))
        self.pump()
        box.event_generate('<Escape>')                             # Escape must never mean Yes
        self.pump()
        self.assertEqual((done, self.popups()), ([], []))

    def test_every_screen_opens(self):
        for name in ('register', 'scan', 'search', 'admin', 'backup', 'dashboard'):
            self.assertTrue(self.frame(name).winfo_ismapped(), name)
