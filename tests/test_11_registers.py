"""The Down and Up registers, and the list of what is still to enter into the Army software."""
import sqlite3
import unittest
from contextlib import closing

from tests import config, drop_connections, fresh_app, soldier
from app.database import backup
from app.database.db_manager import DatabaseManager

NEW_COLUMNS = {'soldiers': ('unit', 'check_note'),
               'visits': ('direction', 'move_type', 'came_by', 'entered_arrival', 'entered_departure')}


class Records(unittest.TestCase):
    def setUp(self):
        self.auth, self.svc = fresh_app()

    def make_it_1_2(self):
        """The records as version 1.2 left them: none of the new columns."""
        drop_connections()
        with closing(sqlite3.connect(config.DB_PATH)) as conn:
            for table, columns in NEW_COLUMNS.items():
                for column in columns:
                    try:
                        conn.execute(f"ALTER TABLE {table} DROP COLUMN {column}")
                    except sqlite3.OperationalError:
                        pass        # not there yet
            conn.commit()

    def test_records_from_1_2_get_the_new_columns_and_unit_takes_the_old_box(self):
        self.svc.register_soldier(soldier(fmn='12 JAK LI'))
        self.make_it_1_2()
        s = DatabaseManager.get_instance().get_soldier_by_id(1)
        self.assertEqual((s.get('unit'), s['fmn']), ('12 JAK LI', ''))
        self.assertEqual(len(backup.list_backups()), 1)
        DatabaseManager.get_instance().update_soldier(1, {'fmn': '9 Mtn Bde'})
        drop_connections()
        s = DatabaseManager.get_instance().get_soldier_by_id(1)
        self.assertEqual((s['unit'], s['fmn']), ('12 JAK LI', '9 Mtn Bde'))      # moved once only
        self.assertEqual(len(backup.list_backups()), 1)

    def test_the_flag_note_is_stored_locked(self):
        self.svc.register_soldier(soldier())
        db = DatabaseManager.get_instance()
        db.update_soldier(1, {'check_note': 'Name spelt wrong'})
        raw = db._get_conn().execute("SELECT * FROM soldiers").fetchone()
        self.assertNotIn('spelt', str(dict(raw)))
        self.assertEqual(db.get_soldier_by_id(1).get('check_note'), 'Name spelt wrong')

    def test_new_boxes_are_kept(self):
        self.assertEqual((config.DIRECTIONS, config.MOVE_TYPES), (['Down', 'Up'], ['Posting', 'Leave', 'Duty', 'SD Relief']))
        self.assertIn('CF', config.DISPATCH_MODES)
        db = DatabaseManager.get_instance()
        db.create_soldier({**soldier(), 'unit': '5 GR'}, {'reporting_date': '20-12-2026', 'reporting_time': '08:00'})
        self.assertEqual(db.get_soldier_by_id(1).get('unit'), '5 GR')
        visit = db.create_visit({'soldier_id': 1, 'reporting_date': '21-12-2026', 'reporting_time': '09:00',
                                 'direction': 'Up', 'move_type': 'Leave', 'came_by': 'CF'})
        v = db.get_visit(visit)
        self.assertEqual((v.get('direction'), v.get('move_type'), v.get('came_by')), ('Up', 'Leave', 'CF'))


class Rules(unittest.TestCase):
    def setUp(self):
        self.auth, self.svc = fresh_app()

    def arrive(self, army_no='1234567A', name='Man A', **visit):
        ok, msg, _ = self.svc.register_soldier(soldier(army_no=army_no, name=name, **visit))
        self.assertTrue(ok, msg)

    def newest(self, soldier_id=1):
        return self.svc.get_visits(soldier_id)[0]

    def parts(self, direction=None):
        return [r['part'] for r in self.svc.to_enter(direction)]

    def test_a_stay_waits_for_its_arrival_then_for_its_departure(self):
        self.arrive(direction='Down')
        self.assertEqual((self.parts('Down'), self.parts('Up')), (['Arrival'], []))
        visit = self.newest()['id']
        self.svc.mark_entered(visit)
        self.assertEqual(self.parts(), [])
        self.svc.mark_left(visit)
        self.assertEqual(self.parts('Down'), ['Departure'])
        self.svc.mark_entered(visit)
        self.assertEqual(self.parts(), [])
        self.assertIn('ENTERED', [log['action'] for log in self.svc.db.get_audit_logs()])

    def test_someone_gone_before_entry_needs_both_parts_once(self):
        self.arrive(direction='Up')
        visit = self.newest()['id']
        self.svc.mark_left(visit)
        self.assertEqual(self.parts('Up'), ['Arrival and departure'])
        self.svc.mark_entered(visit)
        self.assertEqual(self.parts(), [])

    def test_undo_brings_the_row_back(self):
        self.arrive(direction='Down')
        visit = self.newest()['id']
        self.svc.restore_entered(visit, self.svc.mark_entered(visit))
        self.assertEqual(self.parts('Down'), ['Arrival'])
        self.svc.mark_entered(visit)
        self.svc.mark_left(visit)
        self.svc.mark_entered(visit)
        self.svc.undo_left(visit)
        self.assertFalse(self.newest()['entered_departure'])
        self.assertEqual(self.parts(), [])          # back in camp, and the arrival is still entered

    def test_changing_an_entered_arrival_puts_it_back(self):
        self.arrive(direction='Down')
        visit = self.newest()['id']
        self.svc.mark_entered(visit)
        self.svc.update_soldier(1, {'rank': 'Nk'})              # the Army software fills this in itself
        self.assertTrue(self.svc.update_visit(visit, {**self.newest(), 'remark': ''})[0])   # nothing changed
        self.assertEqual(self.parts(), [])
        self.assertTrue(self.svc.update_visit(visit, {**self.newest(), 'direction': 'Up'})[0])
        self.assertEqual(self.parts('Up'), ['Arrival'])
        self.svc.mark_entered(visit)
        self.svc.update_soldier(1, {'army_no': '7654321B'})
        self.assertEqual(self.parts('Up'), ['Arrival'])

    def test_stays_from_before_never_wait(self):
        self.arrive()
        self.svc.mark_left(self.newest()['id'])
        self.assertEqual(self.parts(), [])

    def test_starting_values(self):
        self.assertEqual(self.svc.starting_values(None), {'direction': 'Down', 'move_type': '', 'came_by': ''})
        self.arrive(direction='Down', move_type='Leave', came_by='Cvy')
        self.assertEqual(self.svc.starting_values(1), {'direction': 'Up', 'move_type': 'Leave', 'came_by': 'Cvy'})
        self.arrive('7654321B', 'Man B', direction='Up')
        self.assertEqual(self.svc.starting_values(None)['direction'], 'Up')

    def test_a_flag_clears_when_details_are_saved_and_stays_out_of_activity(self):
        self.arrive()
        self.svc.set_flag(1, 'Name spelt wrong')
        self.assertEqual(self.svc.get_soldier_by_id(1)['check_note'], 'Name spelt wrong')
        logs = self.svc.db.get_audit_logs()
        self.assertIn('FLAG', [log['action'] for log in logs])
        self.assertFalse([log for log in logs if 'spelt' in (log['details'] or '')])
        self.svc.update_soldier(1, {'name': 'Man Right'})
        self.assertFalse(self.svc.get_soldier_by_id(1)['check_note'])
        self.svc.set_flag(1, '  ')
        self.assertEqual(self.svc.get_soldier_by_id(1)['check_note'], 'Details may be wrong')
        self.svc.clear_flag(1)
        self.assertFalse(self.svc.get_soldier_by_id(1)['check_note'])


if __name__ == '__main__':
    unittest.main()
