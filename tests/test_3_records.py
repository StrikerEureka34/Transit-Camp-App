"""Records are complete, consistent and belong to the right soldier."""
import unittest
from unittest.mock import patch

from tests import fresh_app, soldier


def visit(**changes):
    return {'reporting_date': '20-12-2026', 'reporting_time': '08:00', **changes}


class Records(unittest.TestCase):
    def setUp(self):
        self.auth, self.svc = fresh_app()

    def register(self, **changes):
        ok, msg, system_id = self.svc.register_soldier(soldier(**changes))
        self.assertTrue(ok, msg)
        return self.svc.get_soldier_by_system_id(system_id)

    def visits(self, s):
        return self.svc.get_visits(s['id'])

    # ── Departures ────────────────────────────────────────────────────────

    def test_no_departure_is_stored_as_blank(self):
        v = self.visits(self.register(despatch_date='', despatch_time='', stay_duration='5 day(s)'))[0]
        self.assertEqual((v['despatch_date'], v['despatch_time'], v['stay_duration']), ('', '', ''))

    def test_duration_is_worked_out_on_save(self):
        v = self.visits(self.register(despatch_date='23-12-2026', despatch_time='10:00'))[0]
        self.assertEqual(v['stay_duration'], '3 day(s), 2 hr(s)')

    def test_impossible_departures_are_refused_everywhere(self):
        s = self.register()
        first = self.visits(s)[0]['id']
        for bad in ({'despatch_date': '01-12-2026', 'despatch_time': '10:00'},
                    {'despatch_date': '32/13/xx', 'despatch_time': '10:00'},
                    {'despatch_date': '31-02-2027', 'despatch_time': '10:00'},
                    {'despatch_date': '23-12-2026', 'despatch_time': '25:00'},
                    {'despatch_date': '23-12-2026', 'despatch_time': ''},
                    {'despatch_date': '', 'despatch_time': '10:00'}):
            with self.subTest(bad):
                self.assertFalse(self.svc.register_soldier(soldier(army_no='999X', **bad))[0])
                self.assertFalse(self.svc.add_visit(visit(soldier_id=s['id'], **bad))[0])
                self.assertFalse(self.svc.update_visit(first, visit(**bad))[0])
        self.assertEqual(len(self.svc.get_all()), 1)
        self.assertEqual(len(self.visits(s)), 1)

    def test_departure_can_be_added_later(self):
        s = self.register(bed_no='12')
        v = self.visits(s)[0]
        ok, msg = self.svc.update_visit(v['id'], {**v, 'despatch_date': '21-12-2026', 'despatch_time': '09:00'})
        self.assertTrue(ok, msg)
        after = self.visits(s)
        self.assertEqual(len(after), 1)
        self.assertEqual((after[0]['stay_duration'], after[0]['bed_no']), ('1 day(s), 1 hr(s)', '12'))

    def test_dates_and_times_are_stored_in_one_format(self):
        v = self.visits(self.register(reporting_date='1-2-2026', reporting_time='0805'))[0]
        self.assertEqual((v['reporting_date'], v['reporting_time']), ('01-02-2026', '08:05'))

    # ── Soldiers ──────────────────────────────────────────────────────────

    def test_same_army_number_cannot_be_registered_twice(self):
        s = self.register(army_no='12345-67a')
        ok, msg, existing = self.svc.register_soldier(soldier(army_no=' 1234567A '))
        self.assertFalse(ok)
        self.assertEqual(existing, s['system_id'])
        self.assertEqual(len(self.svc.get_all()), 1)

    def test_editing_is_checked_like_registration(self):
        s, other = self.register(), self.register(army_no='7654321B')
        for bad in ({'army_no': ''}, {'name': ''}, {'mobile_no': '12'}, {'rank': ''},
                    {'army_no': other['army_no']}):
            with self.subTest(bad):
                self.assertFalse(self.svc.update_soldier(s['id'], bad)[0])
        self.assertEqual(self.svc.get_soldier_by_id(s['id'])['name'], 'Test Soldier')
        self.assertTrue(self.svc.update_soldier(s['id'], {'name': 'New Name'})[0])
        self.assertEqual(self.svc.get_soldier_by_id(s['id'])['name'], 'New Name')

    def test_old_duplicates_can_still_be_edited(self):
        a = self.register()
        b = self.register(army_no='7654321B')
        self.svc.db.update_soldier(b['id'], {'army_no': a['army_no']})   # from before the check
        self.assertTrue(self.svc.update_soldier(b['id'], {'army_no': a['army_no'], 'name': 'Fixed'})[0])

    def test_failed_save_leaves_nothing_behind(self):
        with patch.object(self.svc.db, '_insert_visit', side_effect=OSError('disk full')):
            with self.assertRaises(OSError):
                self.svc.register_soldier(soldier())
        self.assertEqual(self.svc.get_all(), [])
        self.assertEqual(len(self.visits(self.register())), 1)

    def test_label_problem_does_not_lose_the_registration(self):
        with patch.object(self.svc.qr, 'generate_qr', side_effect=OSError('disk full')):
            ok, msg, system_id = self.svc.register_soldier(soldier())
        self.assertTrue(ok)
        self.assertIn('label', msg)
        self.assertEqual(len(self.visits(self.svc.get_soldier_by_system_id(system_id))), 1)


if __name__ == '__main__':
    unittest.main()
