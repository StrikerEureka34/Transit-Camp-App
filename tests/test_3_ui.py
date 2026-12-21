"""Registration, visits, departures, beds and export on screen."""
import zipfile

from tests import soldier
from tests.ui import UITest
from app.ui.components.forms import bed_note
from app.ui.components.qr_print_dialog import QRPrintDialog
from app.ui.components.styled_widgets import ConfirmDialog, DateBox, MessageBox


class RecordScreens(UITest):
    def setUp(self):
        super().setUp()
        self.a = self.svc.register_soldier(soldier(name='Man A', bed_no='1'))[2]
        self.b = self.svc.register_soldier(soldier(army_no='7654321B', name='Man B', bed_no='2'))[2]
        self.login()

    def visits(self, soldier_id):
        return self.svc.get_visits(soldier_id)

    def open_details(self, system_id):
        self.app.show_soldier_detail(system_id)
        self.pump()
        return self.app.frames['detail']

    @staticmethod
    def fill(fields, **values):
        for key, value in values.items():
            box = fields.boxes[key]
            box = box.entry if isinstance(box, DateBox) else box
            box.delete(0, 'end')
            box.insert(0, value)

    # ── Departures ────────────────────────────────────────────────────────

    def test_mark_left_takes_one_click_and_can_be_undone(self):
        home = self.frame('home')
        self.click(home, 'Mark left')
        self.assertEqual(self.popups(), [])
        self.assertNotIn('Man A', self.texts(home))
        self.assertTrue(self.visits(1)[0]['despatch_date'])
        self.click(self.app, 'Undo')
        self.assertIn('Man A', self.texts(home))
        self.assertEqual(self.visits(1)[0]['despatch_date'], '')

    def test_travel_and_time_can_be_added_after_leaving(self):
        self.click(self.frame('home'), 'Mark left')
        self.click(self.app, 'Change time or travel')
        form = self.popups()[0]
        self.fill(form.fields, despatch_date='22/12/25', despatch_time='0800')
        form.fields.mode.set('Cvy')
        self.click(form, 'Save')
        v, = self.visits(1)
        self.assertEqual((v['despatch_date'], v['despatch_time'], v['mode_of_dispatch'], v['stay_duration']),
                         ('22-12-2025', '08:00', 'Cvy', '2 day(s), 0 hr(s)'))

    def test_page_offers_the_right_next_step(self):
        detail = self.open_details(self.a)
        self.click(detail, 'Mark left')
        self.assertFalse([b for b in self.walk(detail) if getattr(b, '_text', '') == 'Mark left'])
        self.click(detail, 'New arrival')
        self.assertEqual(self.app._current_frame, 'arrival')
        self.click(self.app.frames['arrival'], 'Save arrival')
        self.assertEqual((len(self.visits(1)), len(self.visits(2))), (2, 1))

    # ── Editing ───────────────────────────────────────────────────────────

    def test_edit_window_locks_the_app_and_stays_open_on_a_mistake(self):
        self.click(self.open_details(self.a), 'Edit visit')
        form = self.popups()[0]
        self.assertIs(self.app.grab_current(), form)
        MessageBox(form, 'x', 'y')
        self.pump()
        self.message()
        self.assertIs(self.app.grab_current(), form)     # still locked after a pop-up closes
        box = form.fields.boxes['expected_date']
        box._open_calendar()
        self.pump()
        self.click(box._popup, 'Today')
        self.assertTrue(box.get())
        self.assertIs(self.app.grab_current(), form)     # and after the calendar closes
        self.fill(form.fields, reporting_date='')
        self.click(form, 'Save')
        self.assertIn('Date is required', form.problem.cget('text'))
        self.fill(form.fields, reporting_date='19-12-2025')
        self.click(form, 'Save')
        self.assertFalse(form.winfo_exists())
        self.assertIsNone(self.app.grab_current())
        self.assertEqual((self.visits(1)[0]['reporting_date'], self.visits(2)[0]['reporting_date']),
                         ('19-12-2025', '20-12-2025'))

    def test_bad_details_are_not_saved(self):
        self.click(self.open_details(self.a), 'Edit details')
        form = self.popups()[0]
        self.fill(form.fields, name='')
        self.click(form, 'Save')
        self.assertIn('Name is required', form.problem.cget('text'))
        self.assertEqual(self.svc.get_soldier_by_id(1)['name'], 'Man A')
        self.fill(form.fields, name='Man AA')
        self.click(form, 'Save')
        self.assertIn('Sep Man AA', self.texts(self.app))

    # ── Register ──────────────────────────────────────────────────────────

    def test_register_with_only_the_basics(self):
        form = self.frame('register')
        self.fill(form.details, army_no='111C', name='Man C')
        form.save()
        self.pump(0.6)
        self.assertEqual([type(p) for p in self.popups()], [QRPrintDialog])
        self.assertEqual(len(self.printed), 1)
        self.assertEqual(self.visits(3)[0]['bed_no'], '3')            # the first free bed
        self.assertEqual(self.app._current_frame, 'home')
        self.assertEqual(form.details.boxes['name'].get(), '')

    def test_returning_soldier_goes_to_their_own_record(self):
        self.svc.mark_left(1)
        form = self.frame('register')
        self.fill(form.details, army_no='1234567a', name='Man A')
        form.save()
        self.pump()
        dialog, = self.popups(ConfirmDialog)
        self.assertIn('Man A', ' '.join(self.texts(dialog)))
        self.click(dialog, 'Yes')
        self.assertEqual(self.app._current_frame, 'arrival')
        self.assertEqual(self.app.frames['arrival'].soldier['system_id'], self.a)
        self.assertEqual(len(self.svc.get_all()), 2)

    def test_save_error_is_shown_and_the_form_is_kept(self):
        form = self.frame('register')
        self.fill(form.details, army_no='111C', name='Man C')
        self.app.auth.db._insert_visit = lambda *a: (_ for _ in ()).throw(OSError('disk full'))
        form.save()
        self.pump()
        self.assertIn('disk full', form.problem.cget('text'))
        self.assertEqual(form.details.boxes['name'].get(), 'Man C')

    # ── Beds ──────────────────────────────────────────────────────────────

    def test_bed_notes_inform_but_never_block(self):
        form = self.frame('register')
        self.fill(form.visit, bed_no='1')
        form.visit._show_bed_note()
        self.assertIn('Taken by Sep Man A. Bed 3 is free.', self.texts(form))
        self.fill(form.details, army_no='111C', name='Man C')
        form.save()
        self.pump()
        self.assertEqual([v['bed_no'] for v in self.svc.in_camp()], ['1', '1', '2'])
        self.assertIn('1 shared', self.texts(self.app.frames['home']))

    def test_suggested_bed_follows_the_free_beds_unless_it_was_changed(self):
        form = self.frame('register')
        form.details.boxes['name'].insert(0, 'Half Done')
        self.svc.mark_left(1)
        self.frame('home')
        self.frame('register')
        self.assertEqual(form.visit.boxes['bed_no'].get(), '1')
        self.fill(form.visit, bed_no='9')
        self.frame('home')
        self.frame('register')
        self.assertEqual(form.visit.boxes['bed_no'].get(), '9')

    def test_bed_note_wording(self):
        beds = {'taken': {'1': 'Sep Man A'}, 'total': 1, 'next': '', 'free': 0}
        self.assertEqual(bed_note(beds, '')[0], 'All 1 beds are taken.')
        self.assertEqual(bed_note(beds, '1')[0], 'Taken by Sep Man A.')
        self.assertIn('you can use it', bed_note(beds, 'Tent')[0])

    def test_number_of_beds_is_set_in_one_box(self):
        admin = self.frame('admin')
        admin.bed_total.insert(0, '5')
        admin._save_beds()
        self.assertIn('2 people.  3 of 5 beds free.', self.texts(self.frame('home')))

    # ── Export ────────────────────────────────────────────────────────────

    def test_export_has_only_the_people_found(self):
        search = self.frame('search')
        search.search('zzz')
        search.refresh()
        search.export()
        self.pump()
        self.assertIn('Nothing to export', self.message())
        self.assertEqual(self.opened, [])
        search.search('man b')
        search.refresh()
        search.export()
        from app.services.export_service import ExportService
        import os
        folder = ExportService().export_dir
        path = os.path.join(folder, os.listdir(folder)[0])
        with zipfile.ZipFile(path) as zf:
            for name in ('soldiers.csv', 'visits.csv'):
                lines = zf.read(name).decode('utf-8-sig').splitlines()
                self.assertEqual(len(lines), 2, lines)
                self.assertIn('Man B', lines[1])
        self.assertTrue(ExportService().export_excel().endswith('.xlsx'))
