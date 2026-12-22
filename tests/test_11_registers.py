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


if __name__ == '__main__':
    unittest.main()
