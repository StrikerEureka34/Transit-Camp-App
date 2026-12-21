"""Registration, visits and export screens."""
import zipfile

from tests import config, soldier
from tests.ui import UITest
from app.ui.components.qr_print_dialog import QRPrintDialog
from app.ui.components.styled_widgets import ConfirmDialog, MessageBox


class RecordScreens(UITest):
    def setUp(self):
        super().setUp()
        self.a = self.svc.register_soldier(soldier(name='Man A'))[2]
        self.b = self.svc.register_soldier(soldier(army_no='7654321B', name='Man B'))[2]
        self.login()

    def count(self, system_id):
        return len(self.svc.get_visits(self.svc.get_soldier_by_system_id(system_id)['id']))

    def open_details(self, system_id):
        self.app.show_soldier_detail(system_id)
        self.pump()
        return self.app.frames['detail']

    def fill(self, form, **values):
        for key, value in values.items():
            form.entries[key].delete(0, 'end')
            form.entries[key].insert(0, value)

    # ── Add visit / mark as left ──────────────────────────────────────────

    def test_visit_form_keeps_the_app_locked_and_saves_to_its_own_soldier(self):
        self.svc.mark_left(1)
        detail = self.open_details(self.a)
        self.click(detail, 'Add Visit')
        form = self.popups()[0]
        self.assertIs(self.app.grab_current(), form)
        MessageBox(form, 'x', 'y')
        self.pump()
        self.message()
        self.assertIs(self.app.grab_current(), form)     # still locked after a pop-up closes
        form.entries['reporting_date']._open_calendar()
        self.pump()
        form.entries['reporting_date']._select_today()
        self.pump()
        self.assertIs(self.app.grab_current(), form)     # and after the calendar closes
        detail.load_soldier(self.b)                      # even if the page changed anyway
        self.click(form, 'Save')
        self.message()
        self.assertEqual((self.count(self.a), self.count(self.b)), (2, 1))
        self.assertIsNone(self.app.grab_current())

    def test_mark_as_left(self):
        detail = self.open_details(self.a)
        self.assertIn('Still in camp', self.texts(detail))
        self.click(detail, 'Mark as Left')
        form = self.popups()[0]
        self.assertTrue(form.entries['despatch_date'].get())
        form.entries['despatch_date'].delete(0, 'end')
        form.entries['despatch_date'].insert(0, '22-12-2025')
        form.entries['despatch_time'].delete(0, 'end')
        form.entries['despatch_time'].insert(0, '0800')
        self.click(form, 'Save')
        self.message()
        v, = self.svc.get_visits(1)
        self.assertEqual((v['despatch_date'], v['despatch_time'], v['stay_duration']),
                         ('22-12-2025', '08:00', '2 day(s), 0 hr(s)'))
        self.assertNotIn('Still in camp', self.texts(detail))

    def test_bad_visit_keeps_the_form_open(self):
        self.click(self.open_details(self.a), 'Add Visit')
        form = self.popups()[0]
        form.entries['reporting_date'].delete(0, 'end')
        self.click(form, 'Save')
        self.assertIn('Date is required', self.message())
        self.assertTrue(form.winfo_exists())
        self.assertEqual(self.count(self.a), 1)

    # ── Edit details ──────────────────────────────────────────────────────

    def test_bad_edit_stays_in_edit_mode(self):
        detail = self.open_details(self.a)
        self.click(detail, 'Edit Details')
        detail._master_entries['name'].delete(0, 'end')
        self.click(detail, 'Save Changes')
        self.assertIn('Name is required', self.message())
        self.assertTrue(detail._edit_mode)
        self.assertEqual(self.svc.get_soldier_by_system_id(self.a)['name'], 'Man A')

    # ── Register ──────────────────────────────────────────────────────────

    def test_register_without_departure_opens_one_window(self):
        form = self.frame('register')
        self.assertEqual(form.entries['despatch_time'].get(), '')
        self.fill(form, army_no='111C', name='Man C', mobile_no='9876543210')
        form._submit()
        self.pump(0.6)
        self.assertEqual([type(p) for p in self.popups()], [QRPrintDialog])
        self.assertEqual(len(self.printed), 1)
        self.assertEqual(self.svc.get_visits(3)[0]['despatch_time'], '')
        self.assertEqual(form.entries['name'].get(), '')

    def test_returning_soldier_is_offered_their_record(self):
        form = self.frame('register')
        self.fill(form, army_no='1234567a', name='Man A', mobile_no='9876543210')
        form._submit()
        self.pump()
        dialog, = self.popups(ConfirmDialog)
        self.assertIn(self.a, ' '.join(self.texts(dialog)))
        self.click(dialog, 'Yes')
        self.assertEqual(self.app._current_frame, 'detail')
        self.assertEqual(self.app.frames['detail']._soldier['system_id'], self.a)
        self.assertEqual(len(self.svc.get_all()), 2)

    def test_save_error_is_shown_and_the_form_is_kept(self):
        form = self.frame('register')
        self.fill(form, army_no='111C', name='Man C', mobile_no='9876543210')
        self.app.auth.db._insert_visit = lambda *a: (_ for _ in ()).throw(OSError('disk full'))
        form._submit()
        self.pump()
        self.assertIn('disk full', self.message())
        self.assertEqual(form.entries['name'].get(), 'Man C')

    # ── Export ────────────────────────────────────────────────────────────

    def test_empty_search_exports_nobody(self):
        search = self.frame('search')
        search.search_entry.insert(0, 'zzz')
        search._do_search()
        search._export_zip()
        self.pump()
        self.assertIn('Nothing to export', self.message())
        self.assertEqual(self.opened, [])
