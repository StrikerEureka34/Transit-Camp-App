"""The Scan button, Register in place of the Arrival screen, and screens that appear in one piece."""
from datetime import date, timedelta
from types import SimpleNamespace
from unittest.mock import patch

import customtkinter as ctk
from customtkinter.windows.widgets.core_widget_classes import CTkBaseClass

from tests import soldier
from tests.ui import UITest
from app.ui.components.forms import BookVisit


def day(n: int) -> str:
    return f"{date.today() + timedelta(days=n):%d-%m-%Y}"


class Scan(UITest):
    def setUp(self):
        super().setUp()
        self.sid = self.svc.register_soldier(soldier(name='Man A', reporting_date=day(-3), bed_no='Barrack A-1'))[2]
        self.login()

    def scan_box(self):
        self.click(self.app.winfo_children()[0], 'Scan')                     # in the top menu
        box, = [p for p in self.popups() if hasattr(p, 'code')]
        return box

    def test_scanning_someone_in_camp_opens_their_page_with_a_short_note(self):
        box = self.scan_box()
        self.assertIs(self.app.focus_get(), box.code._entry)                 # ready for the reader
        box.code.insert(0, self.sid)
        self.key(box.code._entry, '<KeyRelease>', keysym='5')                # a full label opens by itself
        self.assertEqual((self.popups(), self.app._current_frame), ([], 'detail'))
        self.assertIn('in camp', ' '.join(self.texts(self.app._notice)))
        self.pump(5.3)
        self.assertIsNone(self.app._notice)

    def test_scanning_someone_on_record_fills_in_register(self):
        self.svc.mark_left(1)
        self.svc.book({'soldier_id': 1, 'reporting_date': day(1), 'direction': 'Up', 'remark': 'Leave in'})
        self.app.open_code(self.sid)
        self.pump()
        form = self.app.frames['register']
        self.assertEqual(self.app._current_frame, 'register')
        self.assertEqual((form.details.boxes['name'].get(), form.visit.boxes['remark'].get()), ('Man A', 'Leave in'))
        for text in ('Add past visit', 'Book a visit'):
            self.assertTrue(self.button(form, text).winfo_ismapped(), text)
        self.assertIn('Booked for', ' '.join(self.texts(form)))
        form.save()
        self.pump(0.4)
        self.assertEqual((len(self.svc.get_all()), len(self.svc.get_visits(1)), self.svc.bookings()), (1, 2, []))

    def test_an_unknown_label_is_reported_in_the_box(self):
        box = self.scan_box()
        box.code.insert(0, 'TC-202601-00099')
        self.key(box.code._entry, '<KeyRelease>', keysym='9')
        self.assertIn('No record', box.problem.cget('text'))
        self.assertEqual(self.app._current_frame, 'home')

    def test_a_readers_enter_after_the_label_stays_in_the_scan_box(self):
        """Some readers send Enter after the label. It must not reach the form the scan opens, where Enter saves."""
        self.svc.mark_left(1)
        home = self.app.frames['home']
        home.code.insert(0, self.sid)
        home._on_key(SimpleNamespace(keysym='5'))           # the last character of the label
        self.assertEqual(self.app._current_frame, 'home')   # waits a moment, in case Enter follows
        home._on_key(SimpleNamespace(keysym='Return'))
        self.pump(0.3)
        self.assertEqual((self.app._current_frame, len(self.svc.get_visits(1))), ('register', 1))
        box = self.scan_box()
        box.code.insert(0, self.sid)
        box._on_key(SimpleNamespace(keysym='5'))
        self.assertTrue(box.winfo_exists())

    def test_a_scan_puts_a_half_filled_form_aside_and_it_can_come_back(self):
        self.svc.mark_left(1)
        form = self.frame('register')
        for key, text in (('army_no', '7654321B'), ('name', 'New Man')):
            form.details.boxes[key].insert(0, text)
        form.visit.boxes['remark'].set('Course')
        self.app.open_code(self.sid)                        # someone on record, scanned meanwhile
        self.pump()
        self.assertEqual(form.details.boxes['name'].get(), 'Man A')
        self.assertIn('The form you were filling in was cleared.', self.texts(self.app._notice))
        self.click(self.app._notice, 'Bring it back')
        self.assertEqual((self.app._current_frame, form.details.boxes['army_no'].get(), form.details.boxes['name'].get(),
                          form.visit.boxes['remark'].get()), ('register', '7654321B', 'New Man', 'Course'))
        self.assertIsNone(form.existing)

    def test_scanning_the_person_already_on_the_form_keeps_it(self):
        self.svc.mark_left(1)
        self.app.open_code(self.sid)
        self.pump()
        form = self.app.frames['register']
        form.visit.boxes['remark'].set('Changed my mind')
        self.app.show_frame('home')
        self.app._hide_notice()                     # the ones shown at login
        self.pump()
        self.app.open_code(self.sid)
        self.pump()
        self.assertEqual(form.visit.boxes['remark'].get(), 'Changed my mind')
        self.assertIsNone(self.app._notice)

    def test_there_is_no_arrival_screen_any_more(self):
        self.assertNotIn('arrival', self.app.frames)
        self.svc.mark_left(1)
        self.app.show_soldier_detail(self.sid)
        self.pump()
        self.click(self.app.frames['detail'], 'New arrival')
        self.assertEqual(self.app.frames['register'].details.boxes['name'].get(), 'Man A')


class Smooth(UITest):
    def setUp(self):
        super().setUp()
        self.a = self.svc.register_soldier(soldier(name='Man A', reporting_date=day(-3)))[2]
        self.b = self.svc.register_soldier(soldier(army_no='7654321B', name='Man B', reporting_date=day(-2)))[2]
        self.login()
        self.pump(0.5)

    def paints_after(self, action) -> int:
        """CustomTkinter paints left over once the action has shown its screen."""
        paints, real = [], {}
        for cls in {c for c in self.walk_classes(CTkBaseClass) if '_draw' in c.__dict__}:
            real[cls] = cls.__dict__['_draw']
            cls._draw = lambda self_, *a, _real=real[cls], **k: (paints.append(1), _real(self_, *a, **k))[1]
        try:
            action()
            paints.clear()
            self.pump(0.4)
            return len(paints)
        finally:
            for cls, f in real.items():
                cls._draw = f

    def walk_classes(self, c):
        for s in c.__subclasses__():
            yield s
            yield from self.walk_classes(s)

    def test_a_persons_page_appears_in_one_piece(self):
        self.app.show_soldier_detail(self.a)
        self.pump()
        self.app.show_frame('home')
        self.pump()
        self.assertLessEqual(self.paints_after(lambda: self.app.show_soldier_detail(self.b)), 2)
        self.assertIn('Man B', ' '.join(self.texts(self.app.frames['detail'])))
        self.assertNotIn('Man A', ' '.join(self.texts(self.app.frames['detail'])))

    def test_the_message_strip_moves_nothing(self):
        self.app._hide_notice()                 # the ones shown at login
        self.pump()
        height = self.app._content.winfo_height()
        self.app.notify('Something happened')
        self.pump()
        self.assertEqual(self.app._content.winfo_height(), height)

    def test_a_popup_appears_once_where_it_belongs(self):
        s = self.svc.get_soldier_by_system_id(self.a)
        dialog = BookVisit(self.app, s, lambda: None)
        x, y = dialog.winfo_x(), dialog.winfo_y()                            # before anything else runs
        self.pump(0.3)
        self.assertEqual((dialog.winfo_x(), dialog.winfo_y()), (x, y))
        self.assertEqual(dialog.grab_current(), dialog)

    def test_the_top_bar_fits_the_smallest_window(self):
        self.app.geometry("1024x700")
        self.pump(0.3)
        bar = self.app.winfo_children()[0]
        squeezed = [w.cget('text') for w in bar.winfo_children() if w.winfo_width() < w.winfo_reqwidth()]
        self.assertEqual(squeezed, [])

    def test_a_show_list_left_open_closes_when_the_screen_changes(self):
        menu = self.app.frames['home'].show_menu
        menu.button.invoke()
        self.pump()
        self.assertTrue(self.visible(menu.panel, self.app))
        self.app.open_code(self.a)                  # a scan, with no click anywhere
        self.pump()
        self.assertEqual(self.app._current_frame, 'detail')
        self.assertFalse(self.visible(menu.panel, self.app))

    def test_the_show_list_opens_in_one_piece(self):
        menu = self.app.frames['home'].show_menu
        self.assertLessEqual(self.paints_after(menu.button.invoke), 2)

    def test_every_screen_and_a_persons_page_come_to_the_front(self):
        def first_text(frame):
            return next(w for w in self.walk(frame) if isinstance(w, ctk.CTkLabel) and w.winfo_ismapped() and w.cget('text'))
        for name in self.app._nav_buttons:
            self.app.show_frame(name)
            self.pump()
            self.assertFalse(self.covered(first_text(self.app.frames[name])), name)
        page = self.app.frames['detail']
        for open_it in (lambda: self.app.show_soldier_detail(self.a), self.app.refresh,
                        lambda: self.app.show_soldier_detail(self.b)):
            open_it()
            self.pump()
            name = next(w for w in self.walk(page) if isinstance(w, ctk.CTkLabel) and 'Man' in w.cget('text'))
            self.assertFalse(self.covered(name), name.cget('text'))

    def test_a_screen_that_fails_to_fill_in_still_takes_the_place_of_the_last(self):
        search = self.app.frames['search']
        with patch.object(type(search), 'refresh', side_effect=RuntimeError('broken')):
            with self.assertRaises(RuntimeError):
                self.app.show_frame('search')
        self.pump()
        self.assertEqual(self.app._current_frame, 'search')
        self.assertFalse(self.app.frames['home'].winfo_ismapped())
        self.app.show_frame('home')
        self.pump()
        self.assertTrue(self.app.frames['home'].winfo_ismapped())

    def test_back_during_a_screen_change_waits_its_turn(self):
        self.app.show_soldier_detail(self.a)
        self.pump()
        self.app._switching = True                  # as while a screen is drawn behind the last one
        self.app.go_back()
        self.app._switching = False
        self.assertEqual(self.app._current_frame, 'detail')

    def test_the_coming_list_shows_every_word_in_the_smallest_window(self):
        self.svc.mark_left(1)
        self.svc.db.create_booking({'soldier_id': 1, 'reporting_date': day(-2), 'direction': 'Up', 'came_by': 'Charter',
                                    'move_type': 'Leave', 'remark': 'Leave in'})        # missed: the longest cell
        self.app.geometry('1024x700')
        self.app.show_frame('coming')
        self.pump(0.4)
        texts = self.texts(self.app.frames['coming'].table)
        self.assertTrue(any(t.startswith('Not arrived') for t in texts), texts)
        self.assertEqual([t for t in texts if t.endswith('...')], [])

    def test_the_tick_boxes_line_up_from_line_to_line(self):
        menu = self.app.frames['home'].show_menu
        menu.button.invoke()
        self.pump()
        columns = {}
        for box in self.walk(menu.panel):
            if isinstance(box, ctk.CTkCheckBox):
                columns.setdefault(box.grid_info()['column'], set()).add(box.winfo_rootx())
        self.assertTrue(all(len(xs) == 1 for xs in columns.values()), columns)
