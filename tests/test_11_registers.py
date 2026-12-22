"""The Down and Up registers, and the list of what is still to enter into the Army software."""
import sqlite3
import tkinter
import unittest
import zipfile
from contextlib import closing

from tests import config, drop_connections, fresh_app, soldier
from tests.ui import UITest
from app.config import COLORS, DISPATCH_MODES
from app.database import backup
from app.database.db_manager import DatabaseManager
from app.services.export_service import ExportService
from app.ui.components.forms import EditVisit, FlagDialog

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


class Screens(UITest):
    def test_register_saves_down_or_up_and_the_new_boxes(self):
        self.login()
        r = self.frame('register')
        for box, text in (('army_no', '1234567A'), ('name', 'Man A'), ('unit', '5 GR'), ('fmn', '7 Div')):
            r.details.boxes[box].insert(0, text)
        r.visit.direction.set('Up')
        r.visit.came_by.set('CF')
        r.visit.move_type.set('Leave')
        self.assertIn('Down', self.texts(r))        # the switch is on the screen
        r.save()
        self.pump()
        s = self.svc.find('1234567A')
        v = self.svc.get_visits(s['id'])[0]
        self.assertEqual((s['unit'], s['fmn'], v['direction'], v['came_by'], v['move_type']),
                         ('5 GR', '7 Div', 'Up', 'CF', 'Leave'))

    def test_the_choices_follow_down_or_up_as_on_the_paper_registers(self):
        self.login()
        r = self.frame('register')
        remark, came_by = r.visit.boxes['remark'], r.visit.came_by_menu.menu
        r.visit.came_by.set('Cvy')
        r.visit.direction.set('Up')
        self.assertEqual(remark.cget('values'), ['Leave in', 'TD in', 'Posting in'])
        self.assertEqual(came_by.cget('values'), ['', 'Charter', 'CF'])
        self.assertEqual(r.visit.came_by.get(), 'Cvy')      # what is there stays
        r.visit.direction.set('Down')
        self.assertEqual(remark.cget('values'), ['Leave', 'TD', 'Course', 'Posting'])
        self.assertEqual(came_by.cget('values'), ['', *DISPATCH_MODES])
        remark.set('Waiting for the late convoy')       # anything can still be typed
        for box, text in (('army_no', '1234567A'), ('name', 'Man A')):
            r.details.boxes[box].insert(0, text)
        r.save()
        self.pump()
        self.assertEqual(self.svc.get_visits(1)[0]['remark'], 'Waiting for the late convoy')
        self.assertEqual(remark.get(), '')          # the form is cleared for the next person

    def test_a_returning_person_starts_on_the_other_register(self):
        self.svc.register_soldier(soldier(direction='Down', move_type='Leave'))
        self.svc.mark_left(self.svc.open_visit(1)['id'])
        self.login()
        self.app.open_code('1234567A')
        self.pump()
        f = self.app.frames['register'].visit
        self.assertEqual((f.direction.get(), f.move_type.get()), ('Up', 'Leave'))

    def test_edit_visit_shows_and_saves_the_new_boxes(self):
        self.svc.register_soldier(soldier(direction='Down', came_by='Cvy', move_type='Duty'))
        self.login()
        dialog = EditVisit(self.app, self.svc.open_visit(1), 'Sep Test Soldier', lambda: None)
        self.pump()
        f = dialog.fields
        self.assertEqual((f.direction.get(), f.came_by.get(), f.move_type.get()), ('Down', 'Cvy', 'Duty'))
        self.assertEqual(f.mode_menu.menu.cget('values'), ['', 'Civ Flight', 'CF', 'Charter'])
        f.direction.set('Up')
        self.assertEqual(f.mode_menu.menu.cget('values'), ['', 'Cvy'])
        f.direction.set('Down')
        f.move_type.set('Leave')
        dialog._save()
        self.pump()
        self.assertEqual(self.svc.open_visit(1)['move_type'], 'Leave')

    def test_unit_is_shown_searched_and_exported(self):
        self.svc.register_soldier(soldier(unit='5 GR', fmn='7 Div', direction='Down', came_by='Cvy', move_type='Leave'))
        self.assertEqual([s['army_no'] for s in self.svc.db.search_soldiers('5 gr')], ['1234567A'])
        self.login()
        self.assertEqual(self.frame('home').table.rows[0]['cells'][3], '5 GR')
        self.app.show_soldier_detail(self.svc.find('1234567A')['system_id'])
        self.pump()
        self.assertIn('5 GR, 7 Div.  Army No 1234567A', self.texts(self.app.frames['detail']))
        with zipfile.ZipFile(ExportService().export_zip()) as z:
            soldiers, visits = (z.read(f'{n}.csv').decode('utf-8-sig').splitlines()[0].split(',') for n in ('soldiers', 'visits'))
        self.assertLess({'Unit', 'Fmn'}, set(soldiers))
        self.assertLess({'Down or Up', 'Type of move', 'Came by'}, set(visits))


class ToEnter(UITest):
    def menu(self):
        return self.app._nav_buttons['to_enter'].cget('text')

    def test_to_enter_copies_marks_and_undoes(self):
        for army_no, direction in (('1111111A', 'Down'), ('2222222B', 'Down'), ('3333333C', 'Up')):
            self.svc.register_soldier(soldier(army_no=army_no, direction=direction))
        self.login()
        self.assertEqual(self.menu(), 'To enter (3)')
        t = self.frame('to_enter')
        t.direction.set('Down')
        self.pump()
        self.assertEqual(len(t.table.rows), 2)
        self.click(t.table, 'Copy')
        self.assertEqual(self.app.clipboard_get(), '1111111A')
        self.pump(0.6)                      # pasting into the Army software takes longer than a double-click
        self.click(t.table, 'Entered')
        self.assertEqual((len(t.table.rows), self.menu()), (1, 'To enter (2)'))
        self.click(self.app._notice, 'Undo')
        self.assertEqual((len(t.table.rows), self.menu()), (2, 'To enter (3)'))

    def test_a_double_click_on_entered_marks_one_row(self):
        for army_no in ('1111111A', '2222222B'):
            self.svc.register_soldier(soldier(army_no=army_no, direction='Down'))
        self.login()
        t = self.frame('to_enter')
        self.button(t.table, 'Entered').invoke()
        self.button(t.table, 'Entered').invoke()     # the second click lands on the row drawn in its place
        self.pump()
        self.assertEqual([r['cells'][0] for r in t.table.rows], ['2222222B'])

    def test_flag_shows_on_the_lists_and_the_page_until_cleared(self):
        self.svc.register_soldier(soldier(direction='Down'))
        self.login()
        t = self.frame('to_enter')
        self.click(t.table, 'Flag')
        dialog, = self.popups(FlagDialog)
        dialog.fields.insert(0, 'Unit differs')
        self.click(dialog, 'Save')
        self.assertIn('Check: Unit differs', self.texts(t.table))
        home = self.frame('home')
        name, = [w for w in self.walk(home.table) if isinstance(w, tkinter.Label) and w.cget('text') == 'Test Soldier']
        self.assertEqual(name.cget('fg'), home._apply_appearance_mode(COLORS['red']))
        self.app.show_soldier_detail(self.svc.find('1234567A')['system_id'])
        self.pump()
        page = self.app.frames['detail']
        self.assertIn('Check: Unit differs', self.texts(page))
        self.click(page, 'Clear')
        self.assertNotIn('Check: Unit differs', self.texts(page))
        self.assertEqual(self.svc.find('1234567A')['check_note'], '')

    def test_in_camp_can_show_only_down_or_up(self):
        self.svc.register_soldier(soldier(army_no='1111111A', name='Down Man', direction='Down'))
        self.svc.register_soldier(soldier(army_no='2222222B', name='Up Man', direction='Up'))
        self.login()
        home = self.frame('home')
        for choices, names in ((['Down'], ['Down Man']), (['Up'], ['Up Man']), (['Down', 'Up'], ['Down Man', 'Up Man'])):
            home.show_menu.set_ticked({'Register': set(choices)})
            home._filter()
            self.pump()
            self.assertEqual(sorted(r['visit']['name'] for r in home.table.rows), names)

    def test_the_row_buttons_fit_in_a_small_window(self):
        self.svc.register_soldier(soldier(army_no='15123456K', direction='Down', came_by='Civ Flight',
                                          move_type='SD Relief', remark='Counter 4'))
        self.login()
        self.app.geometry('1024x700+-4000+0')
        t = self.frame('to_enter')
        self.pump(0.4)
        for text in ('Copy', 'Entered', 'Edit', 'Flag'):
            with self.subTest(text):
                self.assertTrue(self.visible(self.button(t.table, text), self.app._content))
        self.assertIn('15123456K', self.texts(t.table))        # never cut short: it is what they type
        self.assertIn('20 Dec 08:00', self.texts(t.table))     # last year's date keeps its time
        for name, item in self.app._nav_buttons.items():        # the new menu item pushes none off
            self.assertTrue(self.visible(item, item.master), name)


if __name__ == '__main__':
    unittest.main()
