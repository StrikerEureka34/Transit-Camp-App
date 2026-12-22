"""Who is in camp, departures, expected dates and beds."""
import sqlite3
import unittest
from contextlib import closing
from datetime import date, timedelta

from tests import config, drop_connections, fresh_app, soldier
from app.services.soldier_service import suggest_bed


def day(offset=0):
    return (date.today() + timedelta(days=offset)).strftime('%d-%m-%Y')


class CampTest(unittest.TestCase):
    def setUp(self):
        self.auth, self.svc = fresh_app()

    def arrive(self, army_no, **changes):
        ok, msg, sid = self.svc.register_soldier(
            soldier(army_no=army_no, reporting_date=day(-2), **changes))
        self.assertTrue(ok, msg)
        return self.svc.open_visit(self.svc.get_soldier_by_system_id(sid)['id'])


class InCamp(CampTest):
    def test_list_is_in_bed_order_with_days_and_lateness(self):
        for army_no, bed, expected in (('1A', 'Barrack A-10', day(-1)), ('2B', '', ''), ('3C', 'Barrack A-2', day()),
                                       ('5E', 'Barrack B-1', day(1)), ('4D', 'Tent', day(1))):
            self.arrive(army_no, bed_no=bed, expected_date=expected)
        self.assertEqual([(v['army_no'], v['days'], v['late']) for v in self.svc.in_camp()],
                         [('3C', 2, 0), ('1A', 2, 1), ('5E', 2, -1), ('4D', 2, -1), ('2B', 2, None)])

    def test_mark_left_and_undo(self):
        v = self.arrive('1A', bed_no='1')
        self.assertTrue(self.svc.mark_left(v['id'])[0])
        self.assertEqual(self.svc.in_camp(), [])
        left = self.svc.db.get_visit(v['id'])
        self.assertEqual(left['despatch_date'], day())
        self.assertTrue(left['stay_duration'])
        self.assertFalse(self.svc.mark_left(v['id'])[0])
        self.assertTrue(self.svc.undo_left(v['id'])[0])
        self.assertEqual(self.svc.db.get_visit(v['id']), v)

    def test_mark_left_works_when_the_arrival_time_is_ahead_of_the_clock(self):
        _, _, sid = self.svc.register_soldier(soldier(reporting_date=day(), reporting_time='23:59'))
        v = self.svc.open_visit(1)
        self.assertTrue(self.svc.mark_left(v['id'])[0])
        self.assertNotEqual(self.svc.db.get_visit(v['id'])['stay_duration'], 'Invalid dates')

    def test_a_soldier_is_in_camp_only_once(self):
        v = self.arrive('1A')
        new = {'soldier_id': v['soldier_id'], 'reporting_date': day(), 'reporting_time': '0800'}
        self.assertFalse(self.svc.add_visit(new)[0])
        self.svc.mark_left(v['id'])
        new['reporting_time'] = self.svc.db.get_visit(v['id'])['despatch_time']     # back as soon as they left
        self.assertTrue(self.svc.add_visit(new)[0])
        self.assertFalse(self.svc.undo_left(v['id'])[0])
        self.assertEqual(len(self.svc.in_camp()), 1)

    def test_plans_are_not_departures(self):
        v = self.arrive('1A', expected_date=day(3))
        self.assertEqual(len(self.svc.in_camp()), 1)
        ok, msg = self.svc.update_visit(v['id'], {**v, 'despatch_date': day(3), 'despatch_time': '08:00'})
        self.assertFalse(ok)
        self.assertIn('Expected to leave', msg)
        self.assertFalse(self.svc.update_visit(v['id'], {**v, 'expected_date': day(-5)})[0])

    def test_scan_or_army_number_finds_the_soldier(self):
        v = self.arrive('12345-67a')
        sid = self.svc.get_all()[0]['system_id']
        for text in (sid, sid.lower(), 'TC-2026' + sid, '1234567A', ' 12345 67a '):
            self.assertEqual(self.svc.find(text)['id'], v['soldier_id'], text)
        for text in ('TC-209901-00001', '999X'):
            self.assertIsNone(self.svc.find(text), text)

    def test_only_army_no_rank_and_name_are_needed(self):
        self.assertTrue(self.svc.register_soldier(soldier(mobile_no='', fmn=''))[0])

    def test_dates_can_be_typed_in_the_usual_ways(self):
        for i, text in enumerate(('5/3/2025', '05.03.25', '050325', '05032025', '05-03-2025')):
            _, msg, sid = self.svc.register_soldier(soldier(army_no=f'{i}XY', reporting_date=text))
            self.assertIsNotNone(sid, msg)
            self.assertEqual(self.svc.get_visits(i + 1)[0]['reporting_date'], '05-03-2025')


class Beds(CampTest):
    def suggest(self, rank='Sep'):
        return suggest_bed(self.svc.beds(), rank)

    def free(self):
        return {b['name']: len(b['free']) for b in self.svc.beds()['buildings']}

    def test_suggestion_suits_the_rank(self):
        self.assertEqual([self.suggest(r) for r in ('Sep', 'Sub', 'Maj')],
                         [('Barrack A', '1'), ('JCO barrack', '1'), ('Officers', '1')])
        self.assertEqual(self.free(), {'Barrack A': 30, 'Barrack B': 30, 'JCO barrack': 10, 'Officers': 10})

    def test_first_free_bed_then_the_next_building_then_none(self):
        for name in ('Barrack B', 'JCO barrack', 'Officers'):
            self.svc.remove_building(name)
        self.svc.save_building('Barrack A', '2', 'Other ranks', 'Barrack A')
        self.svc.save_building('Hall', '1', 'Anyone')
        one = self.arrive('1A', bed_no='barrack a-01')
        self.assertEqual(self.suggest(), ('Barrack A', '2'))
        self.arrive('2B', bed_no='Barrack A-2')
        self.assertEqual(self.suggest(), ('Hall', '1'))
        self.assertEqual(self.suggest('Maj'), ('Hall', '1'))
        self.arrive('3C', bed_no='Hall-1')
        self.assertEqual(self.suggest(), ('', ''))
        self.svc.mark_left(one['id'])
        self.assertEqual(self.suggest(), ('Barrack A', '1'))

    def test_a_bed_shared_in_records_from_before_is_flagged(self):
        self.arrive('1A', bed_no='Barrack A-5')
        self.svc.db.create_soldier({'army_no': '2B', 'rank': 'Sep', 'name': 'Old Record'},     # before version 1.2
                                   {'reporting_date': day(-2), 'reporting_time': '08:00', 'bed_no': 'Barrack A-05'})
        self.arrive('3C', bed_no='Barrack B-5')
        self.arrive('4D')
        self.arrive('5E')
        self.assertEqual([v['shared'] for v in self.svc.in_camp()], [True, True, False, False, False])
        self.assertEqual(self.free()['Barrack A'], 29)

    def test_renaming_a_building_moves_the_people_in_it_but_not_history(self):
        old = self.arrive('1A', bed_no='Barrack A-3')
        self.svc.mark_left(old['id'])
        now = self.arrive('2B', bed_no='Barrack A-4')
        self.assertTrue(self.svc.save_building('Block 1', '30', 'Other ranks', 'Barrack A')[0])
        self.assertEqual([self.svc.db.get_visit(v['id'])['bed_no'] for v in (old, now)], ['Barrack A-3', 'Block 1-4'])
        self.assertEqual(self.free()['Block 1'], 29)

    def test_renaming_touches_only_that_building(self):
        for name in ('Block 01', 'Block', 'Block-2'):
            self.svc.save_building(name, '5', 'Anyone')
        for n, bed in enumerate(('Block 01-3', 'Block-3', 'Block-2-3', 'Tent')):
            self.arrive(f'{n}A', bed_no=bed)
        self.svc.save_building('First', '5', 'Anyone', 'Block 01')
        self.svc.save_building('Plain', '5', 'Anyone', 'Block')
        self.assertEqual({v['army_no']: v['bed_no'] for v in self.svc.in_camp()},
                         {'0A': 'First-3', '1A': 'Plain-3', '2A': 'Block-2-3', '3A': 'Tent'})

    def test_buildings_can_be_changed_removed_and_ordered(self):
        self.arrive('1A', bed_no='Barrack A-4')
        self.svc.move_building_up('Barrack B')
        self.assertEqual(self.suggest(), ('Barrack B', '1'))
        self.svc.move_building_up('Barrack B')            # already first
        self.svc.remove_building('Barrack A')
        self.assertEqual(list(self.free()), ['Barrack B', 'JCO barrack', 'Officers'])
        self.assertEqual(self.svc.in_camp()[0]['bed_no'], 'Barrack A-4')   # nobody is lost

    def test_bad_buildings_are_refused(self):
        for name, beds in (('', '5'), ('Tent', ''), ('Tent', '0'), ('Tent', 'x'), ('barrack a', '5'),
                           ('A much too long name', '5')):
            self.assertFalse(self.svc.save_building(name, beds, 'Anyone')[0], (name, beds))
        self.assertEqual(len(self.svc.buildings()), 4)


class OlderRecords(unittest.TestCase):
    def test_older_database_is_backed_up_then_upgraded(self):
        _, svc = fresh_app()
        svc.register_soldier(soldier())
        svc.register_soldier(soldier(army_no='2B', despatch_date='23-12-2025', despatch_time='08:00'))
        before = svc.get_visits(1)
        drop_connections()
        with closing(sqlite3.connect(config.DB_PATH)) as conn:
            conn.execute('ALTER TABLE visits DROP COLUMN expected_date')
            conn.execute('DROP TABLE settings')
            conn.commit()
        from app.database.backup import list_backups
        from app.services.soldier_service import SoldierService
        svc = SoldierService()
        self.assertEqual(len(list_backups()), 1)
        self.assertEqual([v['army_no'] for v in svc.in_camp()], ['1234567A'])
        self.assertEqual({**svc.get_visits(1)[0], 'expected_date': before[0]['expected_date']}, before[0])
        drop_connections()
        SoldierService()
        self.assertEqual(len(list_backups()), 1)          # only once


if __name__ == '__main__':
    unittest.main()
