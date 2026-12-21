"""Registration, visits, departures, beds and export on screen."""
import zipfile

from tests import soldier
from tests.ui import UITest
from app.ui.components.forms import bed_note
from app.ui.components.qr_print_dialog import QRPrintDialog
from app.ui.components.styled_widgets import ConfirmDialog, DateBox, MessageBox
from app.config import COLORS


class RecordScreens(UITest):
    def setUp(self):
        super().setUp()
        self.a = self.svc.register_soldier(soldier(name='Man A', bed_no='Barrack A-1'))[2]
        self.b = self.svc.register_soldier(soldier(army_no='7654321B', name='Man B', bed_no='Barrack A-2'))[2]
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
        self.assertEqual(self.visits(3)[0]['bed_no'], 'Barrack A-3')            # the first free bed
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
        form.visit._put_bed('Barrack A', '1')
        self.assertIn('Taken by Sep Man A. Bed 3 is free.', self.texts(form))
        self.fill(form.details, army_no='111C', name='Man C')
        form.save()
        self.pump()
        self.assertEqual([v['bed_no'] for v in self.svc.in_camp()], ['Barrack A-1', 'Barrack A-1', 'Barrack A-2'])
        self.assertIn('3 people, 2 sharing a bed.', self.texts(self.app.frames['home']))

    def test_suggested_bed_follows_free_beds_and_rank_unless_it_was_changed(self):
        form = self.frame('register')
        form.details.boxes['name'].insert(0, 'Half Done')
        self.svc.mark_left(1)
        self.frame('home')
        self.frame('register')
        self.assertEqual(form.visit.values()['bed_no'], 'Barrack A-1')
        form.details.rank.set('Maj')
        form.visit.set_rank('Maj')
        self.assertEqual(form.visit.values()['bed_no'], 'Officers-1')
        form.visit._building_picked('Barrack B')
        self.assertIn('This building is for Other ranks.', self.texts(form))
        form.visit.set_rank('Sub')
        self.assertEqual(form.visit.values()['bed_no'], 'Barrack B-1')      # their choice stays

    def test_any_bed_can_be_typed_and_edited_again(self):
        form = self.frame('register')
        self.fill(form.details, army_no='111C', name='Man C')
        form.visit._put_bed('Other', 'Tent 4')
        form.save()
        self.pump()
        for p in self.popups():
            p.destroy()
        self.assertEqual(self.visits(3)[0]['bed_no'], 'Tent 4')
        for system_id, bed in ((self.svc.get_soldier_by_id(3)['system_id'], 'Tent 4'), (self.a, 'Barrack A-1')):
            self.click(self.open_details(system_id), 'Edit visit')
            window = self.popups()[0]
            self.assertEqual(window.fields.values()['bed_no'], bed)
            self.click(window, 'Save')
            self.assertEqual(self.svc.find(system_id) and self.svc.open_visit(self.svc.find(system_id)['id'])['bed_no'], bed)

    def test_bed_note_wording(self):
        beds = {'taken': {'HUT-1': 'Sep Man A'}, 'buildings': [{'name': 'Hut', 'beds': 1, 'used_by': 'JCOs', 'free': []}]}
        for building, bed, rank, text in (
                ('Hut', '', 'Sub', 'No free bed for JCOs.'), ('Hut', '1', 'Sub', 'Taken by Sep Man A.'),
                ('Hut', '9', 'Sub', 'Hut has beds 1 to 1.'), ('Other', 'Tent', 'Sub', 'Not in a listed building.')):
            self.assertEqual(bed_note(beds, building, bed, rank)[0], text)
        beds['buildings'][0]['free'] = ['2']
        self.assertEqual(bed_note(beds, 'Hut', '', 'Sub'), ('No bed yet.', COLORS['quiet']))

    def test_admin_changes_the_buildings(self):
        admin = self.frame('admin')
        admin.tabs.set('  Beds  ')
        self.click(admin, 'Add a building')
        form = self.popups()[0]
        form.fields.boxes['name'].insert(0, 'Annexe')
        self.click(form, 'Save')
        self.assertIn('Number of beds', form.problem.cget('text'))
        form.fields.boxes['beds'].insert(0, '12')
        self.click(form, 'Save')
        self.assertIn('Annexe', self.texts(admin))
        self.click(admin.buildings, 'Remove')               # Barrack A, with two people in it
        dialog, = self.popups(ConfirmDialog)
        self.assertIn('2 of its beds are in use', ' '.join(self.texts(dialog)))
        self.click(dialog, 'Remove')
        self.assertIn('Free beds: Barrack B 30, JCO barrack 10, Officers 10, Annexe 12', self.texts(self.frame('home')))
        self.assertIn('Man A', self.texts(self.app.frames['home']))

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
