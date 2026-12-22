"""One person per bed, deleting a mistaken visit, a second admin and longer passwords."""
import os
import shutil
import tempfile
import unittest

from tests import drop_connections, fresh_app, soldier
from app.database import backup
from app.services.auth_service import AuthService
from app.services.soldier_service import SoldierService
from tests.ui import UITest
from app.ui.components.forms import EditVisit
from app.ui.components.styled_widgets import ConfirmDialog


class OnePersonPerBed(unittest.TestCase):
    def setUp(self):
        self.auth, self.svc = fresh_app()

    def register(self, army_no, bed):
        return self.svc.register_soldier(soldier(army_no=army_no, name='Man ' + 'ABCDEF'[int(army_no[0])], bed_no=bed))

    def test_a_bed_in_a_building_goes_to_one_person(self):
        self.assertTrue(self.register('1A', 'Barrack A-5')[0])
        ok, msg, _ = self.register('2B', 'Barrack A-05')
        self.assertFalse(ok)
        self.assertEqual(msg, 'Barrack A-5 is taken by Sep Man B.')
        self.assertTrue(self.register('2B', 'Barrack A-6')[0])
        two = self.svc.open_visit(2)
        self.assertFalse(self.svc.update_visit(two['id'], {**two, 'bed_no': 'Barrack A-5'})[0])
        self.assertTrue(self.svc.update_visit(two['id'], {**two, 'remark': 'Late train'})[0])

    def test_a_tent_or_other_place_is_shared(self):
        self.assertTrue(self.register('1A', 'Tent 4')[0])
        self.assertTrue(self.register('2B', 'Tent 4')[0])
        self.assertEqual([v['shared'] for v in self.svc.in_camp()], [False, False])

    def test_a_bed_is_free_again_once_they_leave(self):
        self.register('1A', 'Barrack A-5')
        self.svc.mark_left(self.svc.open_visit(1)['id'])
        self.assertTrue(self.register('2B', 'Barrack A-5')[0])

    def test_undo_brings_them_back_without_a_bed_given_away_meanwhile(self):
        self.register('1A', 'Barrack A-5')
        first = self.svc.open_visit(1)['id']
        self.svc.mark_left(first)
        self.register('2B', 'Barrack A-5')
        ok, msg = self.svc.undo_left(first)
        self.assertTrue(ok)
        self.assertIn('without a bed', msg)
        self.assertEqual([v['bed_no'] for v in self.svc.in_camp()], ['Barrack A-5', ''])


class DeleteVisit(unittest.TestCase):
    def setUp(self):
        self.auth, self.svc = fresh_app()

    def test_the_only_visit_takes_the_person_and_label_with_it(self):
        sid = self.svc.register_soldier(soldier())[2]
        label = self.svc.get_soldier_by_system_id(sid)['qr_code_path']
        self.assertTrue(os.path.exists(label))
        self.assertTrue(self.svc.delete_visit(self.svc.open_visit(1)['id'], 1, 'admin'))
        self.assertEqual((self.svc.get_all(), self.svc.in_camp()), ([], []))
        self.assertFalse(os.path.exists(label))
        log = self.svc.db.get_audit_logs(1)[0]
        self.assertEqual(log['action'], 'DELETE_VISIT')
        self.assertIn(sid, log['details'])
        self.assertNotIn('Test Soldier', log['details'])      # the log is not encrypted

    def test_an_extra_visit_goes_and_the_person_stays(self):
        self.svc.register_soldier(soldier())
        first = self.svc.open_visit(1)
        self.svc.mark_left(first['id'])
        # A visit too many, such as someone registered twice by an older version
        self.svc.db.create_visit({'soldier_id': 1, 'reporting_date': first['reporting_date'], 'reporting_time': '09:00'})
        self.assertFalse(self.svc.delete_visit(self.svc.open_visit(1)['id']))
        self.assertEqual([v['id'] for v in self.svc.get_visits(1)], [first['id']])
        self.assertEqual(self.svc.in_camp(), [])


class LostLaptop(unittest.TestCase):
    def test_a_new_laptop_takes_the_backup_on_cd_and_the_old_password(self):
        auth, svc = fresh_app()
        auth.change_password(auth.user_id, 'old-camp-pass')
        svc.register_soldier(soldier(name='Man A', bed_no='Barrack A-1'))
        cd = tempfile.mkdtemp()
        copy = backup.copy_backup_to(cd, cd=True)
        auth, svc = fresh_app()                     # the new laptop: empty, its own key
        auth.change_password(auth.user_id, 'any-new-pass')
        drop_connections()                          # the Backup screen closes the records first
        backup.restore_backup(copy)
        drop_connections()
        again = AuthService()
        self.assertFalse(again.login('admin', 'any-new-pass')[0])
        self.assertTrue(again.login('admin', 'old-camp-pass')[0])
        self.assertEqual([v['name'] for v in SoldierService().in_camp()], ['Man A'])
        shutil.rmtree(cd)


class Passwords(unittest.TestCase):
    def test_at_least_eight_characters(self):
        auth, _ = fresh_app()
        self.assertFalse(auth.create_user('clerk', 'seven77')[0])
        self.assertTrue(auth.create_user('clerk', 'eight888')[0])


class Screens(UITest):
    def setUp(self):
        super().setUp()
        self.svc.save_building('Hut', '2', 'Anyone')
        self.svc.register_soldier(soldier(name='Man A', bed_no='Hut-1'))
        self.login()

    def register(self, army_no, building, bed):
        form = self.frame('register')
        form.details.boxes['army_no'].insert(0, army_no)
        form.details.boxes['name'].insert(0, 'Man ' + 'ABCDEF'[int(army_no[0])])
        form.visit._put_bed(building, bed)
        form.save()
        self.pump()
        return [w for w in self.popups() if 'is taken by' in ' '.join(self.texts(w))]

    def test_a_taken_bed_offers_a_free_one(self):
        asked = self.register('2B', 'Hut', '1')
        self.assertEqual(len(asked), 1)
        self.assertIn('Hut-1 is taken by Sep Man A.', self.texts(asked[0]))
        self.click(asked[0], 'Use Hut-2')
        self.assertEqual([v['bed_no'] for v in self.svc.in_camp()], ['Hut-1', 'Hut-2'])

    def test_or_to_mark_the_other_person_left(self):
        asked = self.register('2B', 'Hut', '1')
        self.click(asked[0], 'Mark Sep Man A as left')
        self.assertEqual([(v['name'], v['bed_no']) for v in self.svc.in_camp()], [('Man C', 'Hut-1')])

    def test_cancel_saves_nothing(self):
        asked = self.register('2B', 'Hut', '1')
        self.click(asked[0], 'Cancel')
        self.assertEqual(len(self.svc.get_all()), 1)

    def test_only_an_admin_can_delete_a_visit(self):
        visit = self.svc.open_visit(1)
        EditVisit(self.app, visit, 'Sep Man A', lambda: None)
        self.pump()
        dialog = self.popups(EditVisit)[0]
        self.click(dialog, 'Delete visit')
        self.assertIn('removed too', ' '.join(self.texts(self.popups(ConfirmDialog)[0])))
        self.app.show_soldier_detail(self.svc.get_soldier_by_id(1)['system_id'])
        self.click(self.popups(ConfirmDialog)[0], 'Delete')
        self.assertEqual(self.svc.get_all(), [])
        self.assertEqual(self.app._current_frame, 'home')

        self.app.auth.create_user('clerk', 'clerk-pass-1')
        self.svc.register_soldier(soldier(army_no='3C', name='Man C'))
        self.click(self.app, 'Log out')
        self.login('clerk', 'clerk-pass-1')
        EditVisit(self.app, self.svc.open_visit(2), 'Sep Man C', lambda: None)
        self.pump()
        self.assertNotIn('Delete visit', [w.cget('text') for w in self.walk(self.popups(EditVisit)[0]) if hasattr(w, 'cget') and 'text' in w.keys()])


class SecondAdmin(UITest):
    def test_the_only_admin_is_asked_to_add_another(self):
        self.app.auth.db.set_setting('buildings', '[]')
        self.login()
        self.assertIn('You are the only admin.', ' '.join(self.texts(self.app._notice)))
        self.click(self.app._notice, 'Add an admin')
        self.assertEqual((self.app._current_frame, self.app.frames['admin'].tabs.get()), ('admin', '  Users  '))

    def test_not_once_there_are_two(self):
        self.app.auth.db.set_setting('buildings', '[]')
        self.app.auth.login('admin', self.PASSWORD)
        self.app.auth.create_user('havildar', 'camp-pass-2', 'admin')
        self.app.auth.logout()
        self.login()
        self.assertFalse(self.app._notice)


if __name__ == '__main__':
    unittest.main()
