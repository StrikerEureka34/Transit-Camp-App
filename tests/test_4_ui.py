"""Everyday use: scanning, search, moving around, pop-ups, small windows and the two views."""
import time

from tests import soldier
from tests.ui import UITest
from app.config import COLORS
from app.ui.components.styled_widgets import ConfirmDialog, MessageBox


class EverydayUse(UITest):
    def setUp(self):
        super().setUp()
        self.sid = self.svc.register_soldier(soldier(name='Ram Kumar'))[2]
        self.login()
        self.home = self.app.frames['home']

    def scan(self, text):
        """Type like a USB reader: letter by letter, without Enter."""
        self.frame('home')
        for letter in text:
            self.home.code.insert('end', letter)
            self.key(self.home.code._entry, '<KeyRelease>', keysym='a')

    # ── The one box ───────────────────────────────────────────────────────

    def test_scan_opens_the_page_of_someone_in_camp(self):
        self.scan(self.sid)
        self.assertEqual(self.app._current_frame, 'detail')
        self.assertIn('Sep Ram Kumar', self.texts(self.app))

    def test_scan_fills_in_register_for_someone_who_left(self):
        self.svc.mark_left(1)
        self.scan(self.sid)
        self.assertEqual(self.app._current_frame, 'register')
        form = self.app.frames['register']
        self.assertEqual(form.visit.values()['bed_no'], 'Barrack A-1')
        self.assertIs(self.app.focus_get(), form.visit.bed._entry)
        self.key(form.visit.bed._entry, '<Return>')     # Enter is enough
        self.assertEqual(self.app._current_frame, 'home')
        self.assertEqual([v['bed_no'] for v in self.svc.in_camp()], ['Barrack A-1'])
        self.assertIn('Sep Ram Kumar is in camp. Bed: Barrack A-1.', self.texts(self.app))

    def test_other_text_goes_to_the_likely_place(self):
        self.assertIn('No record', self.app.open_code('TC-209901-00001'))
        self.assertEqual(self.app._current_frame, 'home')
        self.app.open_code('7654321B')
        self.assertEqual(self.app._current_frame, 'register')
        self.assertEqual(self.app.frames['register'].details.boxes['army_no'].get(), '7654321B')
        self.app.open_code('ram')
        self.pump()
        self.assertEqual(self.app._current_frame, 'search')
        self.assertIn('Ram Kumar', self.texts(self.app.frames['search']))

    # ── Moving around ─────────────────────────────────────────────────────

    def test_back_retraces_the_steps(self):
        self.frame('search')
        self.click(self.app.frames['search'], 'Open')
        seen = [self.app._current_frame]
        self.click(self.app.frames['detail'], 'Back')
        self.assertEqual(seen + [self.app._current_frame], ['detail', 'search'])

    def test_search_works_while_typing_and_shows_changes_when_you_come_back(self):
        search = self.frame('search')
        search.box.insert(0, 'zzz')
        self.key(search.box._entry, '<KeyRelease>', keysym='z')
        self.pump(0.5)
        self.assertIn('Nobody found.', self.texts(search))
        search.search('1234567-a')
        search.refresh()
        self.pump()
        self.click(search, 'Open')
        self.svc.update_soldier(1, {'name': 'Ram Singh'})
        self.app.go_back()
        self.pump()
        self.assertIn('Ram Singh', self.texts(search))
        self.assertNotIn('Ram Kumar', self.texts(search))

    def test_half_filled_form_keeps_its_dates(self):
        form = self.frame('register')
        form.details.boxes['name'].insert(0, 'Half Done')
        form.visit.boxes['reporting_date'].set('01-12-2025')
        self.frame('search')
        self.frame('register')
        self.assertEqual((form.details.boxes['name'].get(), form.visit.boxes['reporting_date'].get()),
                         ('Half Done', '01-12-2025'))

    def test_empty_form_gets_the_current_date(self):
        form = self.frame('register')
        form.visit.boxes['reporting_date'].set('01-12-2020')     # left open since then
        self.frame('search')
        self.frame('register')
        self.assertNotEqual(form.visit.boxes['reporting_date'].get(), '01-12-2020')

    def test_every_screen_is_laid_out_at_login_so_none_comes_in_pieces(self):
        frames = self.app.frames
        self.assertEqual([n for n, f in frames.items() if f.winfo_ismapped()], ['home'])
        self.assertEqual([n for n, f in frames.items() if f.winfo_width() < 50], [])

    def test_every_screen_opens(self):
        for name in ('register', 'search', 'admin', 'backup', 'home'):
            self.assertTrue(self.frame(name).winfo_ismapped(), name)
        for tab in ('Beds', 'Activity', 'Export', 'Users'):
            self.frame('admin').tabs.set(f'  {tab}  ')
            self.pump()

    # ── Pop-ups and small windows ─────────────────────────────────────────

    def test_buttons_stay_visible_in_a_small_window(self):
        self.svc.update_soldier(1, {'name': 'A Very Long Name Indeed That Goes On And On',
                                    'fmn': 'Some Very Long Formation Name'})
        self.app.geometry('1024x700+-4000+0')
        for name, texts in (('home', ('Open', 'Mark left')), ('search', ('Export', 'Open')),
                            ('register', ('Register', 'Clear')), ('backup', ('Restore from',)), ('admin', ('Add user',))):
            screen = self.frame(name)
            self.app.notify('A message is showing')
            self.pump(0.4)
            for text in texts:
                with self.subTest(f'{name}: {text}'):
                    self.assertTrue(self.visible(self.button(screen, text), self.app._content))

    def test_a_long_remark_does_not_hide_the_edit_button(self):
        v, = self.svc.get_visits(1)
        self.svc.update_visit(1, {**v, 'remark': 'Waiting for a convoy that is late ' * 5})
        self.app.geometry('1024x700+-4000+0')
        self.app.show_soldier_detail(self.sid)
        self.pump(0.4)
        for text in ('Edit visit', 'Mark left', 'Show label'):
            self.assertTrue(self.visible(self.button(self.app.frames['detail'], text), self.app._content), text)

    def test_long_messages_keep_their_buttons(self):
        MessageBox(self.app, 'Problem', 'A file name that goes on and on.zip ' * 12)
        self.pump(0.3)
        box, = self.popups(MessageBox)
        self.assertTrue(self.visible(self.button(box, 'OK'), box))
        self.message()
        ConfirmDialog(self.app, 'Sure?', 'Restore from a file with quite a long name.zip?\n' * 6, lambda: None)
        self.pump(0.3)
        box, = self.popups(ConfirmDialog)
        self.assertTrue(self.visible(self.button(box, 'No'), box))

    def test_escape_closes_popups_and_the_scan_box_is_ready_again(self):
        self.frame('home')
        done = []
        box = ConfirmDialog(self.app, 'Sure?', 'Really?', lambda: done.append(1))
        self.pump()
        self.key(box, '<Escape>')                                  # Escape must never mean Yes
        self.assertEqual((done, self.popups()), ([], []))
        self.assertIs(self.app.focus_lastfor(), self.home.code._entry)

    # ── Indoor and outdoor view ───────────────────────────────────────────

    def test_changing_the_view_keeps_what_was_typed_and_is_remembered(self):
        form = self.frame('register')
        form.details.boxes['name'].insert(0, 'Half Done')
        self.click(self.app, 'Outdoor view')
        self.assertEqual(form.details.boxes['name'].get(), 'Half Done')
        self.frame('home')
        self.assertEqual(self.home.table._head.cget('bg'), COLORS['paper'][1])
        self.app._logout()
        self.login()
        self.button(self.app, 'Indoor view')
        self.click(self.app, 'Indoor view')
        self.assertEqual(self.app.frames['home'].table._head.cget('bg'), COLORS['paper'][0])

    def test_text_is_readable_in_both_views(self):
        def light(color):
            parts = [int(color[i:i + 2], 16) / 255 for i in (1, 3, 5)]
            r, g, b = (p / 12.92 if p <= 0.03928 else ((p + 0.055) / 1.055) ** 2.4 for p in parts)
            return 0.2126 * r + 0.7152 * g + 0.0722 * b

        pairs = [(text, back) for text in ('ink', 'quiet', 'green', 'amber', 'red') for back in ('page', 'paper')]
        pairs += [('bar_text', 'bar'), ('bar_text', 'bar_hover'), ('on_green', 'green'), ('ink', 'hover')]
        for view, least in ((0, 4.5), (1, 7)):       # the usual accessibility limits, stricter outdoors
            for text, back in pairs:
                a, b = sorted((light(COLORS[text][view]), light(COLORS[back][view])))
                self.assertGreaterEqual((b + 0.05) / (a + 0.05), least, (view, text, back))

    def test_a_full_camp_still_opens_quickly(self):
        for i in range(100):
            self.svc.db.create_soldier({'army_no': f'{i}X', 'rank': 'Sep', 'name': 'Many Men'},
                                       {'reporting_date': '20-12-2025', 'reporting_time': '08:00'})
        start = time.process_time()     # its own work only, however busy the computer is
        self.app._switch_to('home')
        self.app.update()
        self.assertLess(time.process_time() - start, 3)
        self.assertEqual(self.texts(self.home).count('Many Men'), 49)       # the first page also has bed 1
