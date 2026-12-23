"""Hundreds of people: long lists and long reports are split into pages and lose nobody."""
import json
import os
import re
import unittest
from datetime import date, timedelta
from unittest.mock import patch

import customtkinter as ctk

from tests import config, fresh_app, soldier
from tests.ui import UITest
from app.config import BUILDINGS
from app.services import report_service as rs
from app.ui.in_camp_frame import apply_filters, camp_filters
from app.ui.app_window import AppWindow
from app.ui.components.styled_widgets import Pager

TODAY = date.today()


def on(offset):
    return (TODAY + timedelta(days=offset)).strftime('%d-%m-%Y')


def fill(svc, count, start=0, **visit):
    for i in range(start, start + count):
        svc.db.create_soldier({'army_no': f'{1000 + i}A', 'rank': 'Sep', 'name': f'Person {i:03}'},
                              {'reporting_date': on(-1), 'reporting_time': '08:00', **visit})


class PrintedPages(unittest.TestCase):
    def setUp(self):
        _, self.svc = fresh_app()

    def test_every_row_is_printed_once_and_above_the_footer(self):
        for size in (22, 26, 30):
            for count in range(0, 90):
                printed = []        # (page, y, text)

                def text(page, x, text, *a, **k):
                    printed.append((len(page.images), page.y, str(text)))
                with patch.object(rs._Pages, 'text', text):
                    p = rs._Pages("Title", "")
                    p.table("First", [("", 1)], [(f'a{n}',) for n in range(count)], "Nobody", size=size)
                    p.table("Second", [("", 1)], [('b',)], "Nobody", size=size)
                rows = [t for _, _, t in printed if re.fullmatch(r'a\d+|b', t)]
                self.assertEqual(rows, [f'a{n}' for n in range(count)] + ['b'], (size, count))
                self.assertLess(max(y for _, y, _ in printed) + size * 1.4, rs.HEIGHT - 60, (size, count))
                self.assertEqual({n for n, _, t in printed if t in rows or t == 'Nobody'},
                                 set(range(1, len(p.images) + 1)), 'a page with a heading and nothing under it')

    def test_overview_is_one_page_with_a_full_camp_and_many_buildings(self):
        for n in range(6):
            self.assertTrue(self.svc.save_building(f'Block {n}', '999', 'Anyone')[0])
        fill(self.svc, 150, expected_date=on(-1))
        self.assertEqual(len(rs.report_pages(TODAY)), 1)

    def test_detailed_report_and_camp_list_name_everyone(self):
        fill(self.svc, 130, bed_no='Barrack A-1')
        for make in (lambda: rs.report_pages(TODAY, detailed=True), rs.in_camp_pages):
            written = []
            with patch.object(rs._Pages, 'text', lambda self, x, text, *a, **k: written.append(str(text))):
                self.assertGreater(len(make()), 3)
            self.assertEqual(sorted(t for t in written if t.startswith('Person')), [f'Person {i:03}' for i in range(130)])


class DemoPeople(unittest.TestCase):
    def test_they_come_and_go_and_leave_real_records_alone(self):
        import demo_data
        _, svc = fresh_app()
        fill(svc, 2, bed_no='Barrack A-1')
        before = svc.get_all(), svc.in_camp()
        self.assertEqual([demo_data.add(), demo_data.add()], [10, 0])
        self.assertEqual(len(svc.in_camp()), 9)
        self.assertEqual(sum(v['shared'] for v in svc.in_camp()), 2)
        demo = [s for s in svc.get_all() if s['army_no'].startswith('DEMO')]
        self.assertEqual({v['direction'] for v in svc.db.visits_with_soldiers(lambda v: True)} - {''}, {'Down', 'Up'})
        for direction in ('Down', 'Up'):
            self.assertTrue(svc.to_enter(direction), direction)
        self.assertIn('Departure', [v['part'] for v in svc.to_enter()])
        self.assertTrue(any(s['check_note'] for s in demo))
        self.assertTrue(all(s['unit'] and s['fmn'] for s in demo))
        today = f'{TODAY:%d-%m-%Y}'
        self.assertTrue(any(v['despatch_date'] == today and v['mode_of_dispatch'] for v in svc.whereabouts().values()))
        self.assertEqual(demo_data.remove(), 10)
        self.assertEqual((svc.get_all(), svc.in_camp()), before)

    def test_a_new_laptop_starts_with_the_camp_beds_and_four_example_people(self):
        from app import demo
        from build_zip import START_PEOPLE
        _, svc = fresh_app()
        beds = [{'name': 'North block', 'beds': 40, 'used_by': 'Other ranks'},
                {'name': 'Officers', 'beds': 5, 'used_by': 'Officers'}]
        path = os.path.join(config.DATA_DIR, 'start.json')
        with open(path, 'w', encoding='utf-8') as f:
            json.dump({'buildings': beds, 'people': START_PEOPLE}, f)
        self.assertEqual(demo.first_start(path), 4)
        self.assertEqual(svc.buildings(), beds)
        self.assertEqual(sorted(s['army_no'] for s in svc.get_all()), ['DEMO-1', 'DEMO-2', 'DEMO-3', 'DEMO-4'])
        self.assertTrue(svc.to_enter('Down') and svc.to_enter('Up'))
        self.assertEqual(sorted(v['bed_no'] for v in svc.in_camp()), ['North block-1', 'Officers-1'])
        for s in svc.get_all():         # two in camp, two gone, and each has been here 2 or 3 times before
            earlier = svc.get_visits(s['id'])[1:]                       # newest first
            self.assertIn(len(earlier), (2, 3), s['name'])
            self.assertTrue(all(v['entered_arrival'] and v['entered_departure'] for v in earlier), s['name'])
        self.assertEqual(demo.first_start(path), 0)         # once only
        _, svc = fresh_app()
        svc.register_soldier(soldier())                     # a laptop already in use is left alone
        self.assertEqual(demo.first_start(path), 0)
        self.assertEqual(svc.buildings(), [dict(b) for b in BUILDINGS])


class LongLists(UITest):
    def names(self, table):
        return [t for t in self.texts(table) if t.startswith('Person')]

    def test_a_long_list_is_drawn_once_when_its_screen_opens(self):
        fill(self.svc, 60, direction='Down')       # more than a page, so the scroll bar comes
        self.login()
        for name, draws in (('to_enter', 1), ('home', 0), ('to_enter', 0)):     # then nothing changed
            # Only a full drawing counts the pages
            with patch.object(Pager, 'set_pages', autospec=True, side_effect=Pager.set_pages) as drawn:
                self.app.show_frame(name)
                self.pump(0.5)
            self.assertEqual(drawn.call_count, draws, name)

    def test_a_list_that_looks_the_same_is_not_drawn_again(self):
        fill(self.svc, 60)
        self.login()
        table, ran = self.app.frames['home'].table, []
        cells = table.rows[0]['cells']
        with patch.object(Pager, 'set_pages', autospec=True, side_effect=Pager.set_pages) as drawn:
            self.frame('register')
            self.frame('home')
            self.assertEqual(drawn.call_count, 0)
            table.show([{'cells': cells, 'buttons': [('Go', lambda: ran.append(1))]}])
            table.show([{'cells': cells, 'buttons': [('Go', lambda: ran.append(2))]}])
            self.assertEqual(drawn.call_count, 1)
            self.click(table, 'Go')
        self.assertEqual(ran, [2])          # the newest rows decide what a button does

    def test_no_page_buttons_until_they_are_needed(self):
        fill(self.svc, 50)
        self.login()
        table = self.app.frames['home'].table
        self.assertEqual(len(self.names(table)), 50)
        self.assertFalse(table.pager.winfo_ismapped())
        fill(self.svc, 1, start=50)
        self.app.refresh()
        self.pump()
        self.assertTrue(table.pager.winfo_ismapped())
        self.click(table, 'Next page')
        self.assertEqual(self.names(table), ['Person 050'])
        self.click(table, 'Next page')                      # already the last one
        self.assertEqual(self.names(table), ['Person 050'])
        notify = AppWindow.notify       # a busy laptop can take longer than the 15 seconds Undo stays
        with patch.object(AppWindow, 'notify', lambda s, text, *a, seconds=15: notify(s, text, *a, seconds=600)):
            self.click(table, 'Mark left')                  # nobody left on page 2
        self.assertEqual(len(self.names(table)), 50)
        self.assertFalse(table.pager.winfo_ismapped())
        self.click(self.app, 'Undo')
        self.assertTrue(table.pager.winfo_ismapped())

    def test_everyone_can_be_reached_and_marking_left_keeps_the_page(self):
        fill(self.svc, 120)
        self.login()
        table = self.app.frames['home'].table
        seen = self.names(table)
        self.click(table, 'Next page')
        self.click(table, 'Mark left')
        self.assertIn('Page 2 of 3', self.texts(table))
        self.click(self.app, 'Undo')
        self.assertIn('Page 2 of 3', self.texts(table))
        seen += self.names(table)
        self.click(table, 'Next page')
        seen += self.names(table)
        self.assertEqual(sorted(seen), [f'Person {i:03}' for i in range(120)])

    def test_new_search_starts_on_page_one(self):
        fill(self.svc, 120)
        self.login()
        search = self.frame('search')
        self.click(search.table, 'Next page')
        self.frame('home')
        self.frame('search')
        self.assertIn('Page 2 of 3', self.texts(search.table))      # same search, same place
        search.search('Person 0')
        search.refresh()
        self.pump()
        self.assertIn('Page 1 of 2', self.texts(search.table))
        self.assertIn('100 found.', self.texts(search))
        search.search('nobody at all')
        search.refresh()
        self.pump()
        self.assertIn('Nobody found.', self.texts(search.table))
        self.assertFalse(search.table.pager.winfo_ismapped())

    def test_report_preview_turns_pages_and_saves_them_all(self):
        fill(self.svc, 120)
        self.login()
        report = self.frame('report')
        self.assertFalse(report.pager.winfo_ismapped())
        report.kind.set('  Detailed  ')
        report._show()
        self.pump()
        total = len(report.pages)
        self.assertGreater(total, 2)
        for n in range(2, total + 1):
            self.click(report.pager, 'Next page')
            self.assertIn(f'Page {n} of {total}', self.texts(report.pager))
        self.click(report, 'Open to print')
        self.assertIn(f'Page {total} of {total}', self.texts(report.pager))
        with open(rs.save_pdf(report.pages, 'Check'), 'rb') as f:
            self.assertIn(b'/Count %d' % total, f.read())
        self.click(report, '<')                             # another day starts at its first page
        self.assertEqual(report.pager.page, 0)

    def test_page_buttons_fit_in_a_small_window(self):
        for n in range(12):
            self.svc.save_building(f'Block {n}', '999', 'Anyone')
        fill(self.svc, 120)
        self.app.geometry('1024x700')
        self.login()
        self.app.notify("Something happened.")
        for name in ('home', 'search'):
            table = self.frame(name).table
            self.assertTrue(self.visible(table.pager, self.app), name)
            self.assertGreater(table._body._parent_canvas.winfo_height(), 100, name)
        report = self.frame('report')
        report.kind.set('  Detailed  ')
        report._show()
        self.pump()
        self.assertTrue(self.visible(report.pager, self.app))


class SortAndFilter(UITest):
    PEOPLE = [      # name, rank, bed, arrived, expected
        ('Asha', 'Sep', 'Barrack A-10', -9, -2), ('Bala', 'Maj', 'Officers-1', -30, 0), ('Chand', 'Sub', 'Barrack A-2', 0, 5),
        ('Dev', 'Nk', '', -1, None), ('Ekta', 'Sep', 'Tent', -2, -40), ('Farid', 'Hav', 'Barrack A-2', -2, 40)]

    def setUp(self):
        super().setUp()
        for i, (name, rank, bed, came, expected) in enumerate(self.PEOPLE):
            self.svc.db.create_soldier(
                {'army_no': f'{i + 1}A', 'rank': rank, 'name': name, 'fmn': 'X'},
                {'reporting_date': on(came), 'reporting_time': '08:00', 'bed_no': bed,
                 'expected_date': '' if expected is None else on(expected)})
        self.login()
        self.home = self.app.frames['home']

    def shown(self, frame):
        names = [p[0] for p in self.PEOPLE] + ['Gone', 'Long Gone']
        return ' '.join(t for t in self.texts(frame.table) if t in names)

    def head(self, frame, title):
        """Click a column heading."""
        label = next(w for w in self.walk(frame.table._head) if hasattr(w, 'cget') and 'text' in w.keys()
                     and w.cget('text').startswith(title))
        label.event_generate('<Button-1>')
        self.pump()

    def choose(self, frame, *choices):
        """Tick these choices in the Show box and untick the rest. None means everyone."""
        menu = frame.show_menu
        menu.set_ticked({kind: {c for c in names if c in choices} for kind, names in menu.kinds.items()})
        frame._filter()
        self.pump()

    def test_the_rule_within_a_kind_any_across_kinds_all(self):
        def visit(**kw):
            return {'direction': 'Down', 'late': None, 'rank': 'Sep', 'bed_no': '', 'shared': False, **kw}
        people = {'down late': visit(late=2), 'down': visit(), 'up late': visit(direction='Up', late=1),
                  'up': visit(direction='Up')}
        filters = camp_filters([])

        def names(*ticked):
            picks = {kind: {c for c in choices if c in ticked} for kind, choices in filters.items()}
            return sorted(name for name, v in people.items()
                          if v in apply_filters(people.values(), filters, {k: c for k, c in picks.items() if c}))
        self.assertEqual(names(), sorted(people))
        self.assertEqual(names('Down'), ['down', 'down late'])
        self.assertEqual(names('Down', 'Up'), sorted(people))
        self.assertEqual(names('Down', 'Overdue'), ['down late'])
        self.assertEqual(names('Up', 'Overdue', 'Due today'), ['up late'])

    def test_every_column_sorts_both_ways_and_back(self):
        usual = self.shown(self.home)
        for title, up, down in (
                ('Bed', 'Farid Chand Asha Bala Ekta Dev', 'Ekta Bala Asha Farid Chand Dev'),        # no bed: always last; a shared bed: who came first
                ('Rank', 'Bala Chand Farid Dev Asha Ekta', 'Asha Ekta Dev Farid Chand Bala'),       # senior first
                ('Name', 'Asha Bala Chand Dev Ekta Farid', 'Farid Ekta Dev Chand Bala Asha'),
                ('Arrived', 'Bala Asha Farid Ekta Dev Chand', 'Chand Dev Farid Ekta Asha Bala'),    # by date, not by text
                ('Days', 'Chand Dev Farid Ekta Asha Bala', 'Bala Asha Farid Ekta Dev Chand'),
                ('Expected', 'Ekta Asha Bala Chand Farid Dev', 'Farid Chand Bala Asha Ekta Dev')):
            got = []
            for _ in range(3):
                self.head(self.home, title)
                got.append(self.shown(self.home))
            self.assertEqual(got, [up, down, usual], title)

    def test_filters_and_count(self):
        for choices, names in ((('Overdue',), 'Asha Ekta'), (('Due today',), 'Bala'), (('No bed',), 'Dev'),
                              (('Sharing a bed',), 'Chand Farid'), (('Officers',), 'Bala'), (('JCOs',), 'Chand'),
                              (('Other ranks',), 'Asha Dev Ekta Farid'), (('In Barrack A',), 'Asha Chand Farid'),
                              (('In JCO barrack',), ''), (('Down',), ''),
                              (('Officers', 'JCOs'), 'Bala Chand'), (('Overdue', 'Due today'), 'Asha Bala Ekta'),
                              (('Overdue', 'Other ranks'), 'Asha Ekta'), (('Overdue', 'Officers'), ''),
                              (('Other ranks', 'In Barrack A', 'No bed'), 'Asha Dev Farid')):
            self.choose(self.home, *choices)
            self.assertEqual(sorted(self.shown(self.home).split()), names.split(), choices)
            self.assertIn(f"Show ({len(names.split())} of 6)", self.texts(self.home))
            self.assertIn('6 people, 2 overdue, 1 due today, 2 sharing a bed.', self.texts(self.home))
            text, full = self.home.show_menu.button.cget('text'), self.home.show_menu.names()
            self.assertTrue(text == full or text.endswith('...') and full.startswith(text[:-3]), (text, full))
        self.choose(self.home)
        self.assertIn('Show', self.texts(self.home))
        self.assertEqual(self.home.show_menu.button.cget('text'), 'Everyone')

    def test_a_removed_building_loses_its_tick(self):
        self.choose(self.home, 'In JCO barrack', 'Overdue')
        self.svc.remove_building('JCO barrack')
        self.app.refresh()
        self.assertEqual(self.home.show_menu.ticked(), {'Leaving': {'Overdue'}})
        self.assertEqual(self.shown(self.home), 'Asha Ekta')

    def test_the_list_stays_open_while_ticking_and_closes_on_escape_or_a_click_outside(self):
        menu = self.home.show_menu
        menu.button.invoke()
        self.pump()
        self.assertTrue(self.visible(menu.panel, self.app))
        self.assertTrue(self.visible(menu.panel, self.app))
        for name in ('Overdue', 'Officers'):
            next(w for w in self.walk(menu.panel) if isinstance(w, ctk.CTkCheckBox) and w.cget('text') == name).toggle()
            self.pump()
            self.assertTrue(self.visible(menu.panel, self.app), name)
        self.assertEqual(menu.ticked(), {'Leaving': {'Overdue'}, 'Rank': {'Officers'}})
        self.assertEqual(menu.button.cget('text'), 'Overdue, Officers')
        self.assertEqual(self.shown(self.home), '')
        self.key(self.app, '<Escape>')
        self.assertFalse(self.visible(menu.panel, self.app))
        menu.button.invoke()
        self.pump()
        self.assertTrue(self.visible(menu.panel, self.app))
        self.click(menu.panel, 'Clear')
        self.assertTrue(self.visible(menu.panel, self.app))
        self.assertEqual(menu.ticked(), {})
        self.assertEqual(len(self.shown(self.home).split()), 6)
        self.home.summary.event_generate('<Button-1>')
        self.pump()
        self.assertFalse(self.visible(menu.panel, self.app))
        menu.button.invoke()
        menu.button.invoke()
        self.pump()
        self.assertFalse(self.visible(menu.panel, self.app))

    def test_the_print_matches_the_screen(self):
        self.choose(self.home, 'Overdue', 'Other ranks')
        self.head(self.home, 'Name')
        self.head(self.home, 'Name')
        written = []
        with patch.object(rs._Pages, 'text', lambda self, x, text, *a, **k: written.append(str(text))):
            self.click(self.home, 'Print this list')
        self.assertIn('Overdue, Other ranks: 2', written)
        self.assertLess(written.index('Ekta'), written.index('Asha'))
        self.assertNotIn('Bala', written)

    def test_sort_and_filter_stay_after_marking_someone_left(self):
        self.choose(self.home, 'Overdue')
        self.head(self.home, 'Name')
        self.click(self.home.table, 'Mark left')
        self.assertEqual(self.shown(self.home), 'Ekta')
        self.click(self.app, 'Undo')
        self.assertEqual(self.shown(self.home), 'Asha Ekta')

    def test_sorting_covers_all_pages_not_just_this_one(self):
        fill(self.svc, 120)
        self.app.refresh()
        self.pump()
        self.click(self.home.table, 'Next page')
        self.head(self.home, 'Name')
        self.head(self.home, 'Name')
        self.assertIn('Page 1 of 3', self.texts(self.home.table))
        self.assertIn('Person 119', self.texts(self.home.table))

    def test_search_sorts_filters_and_exports_what_is_shown(self):
        for name, left in (('Long Gone', -300), ('Gone', -3)):
            self.svc.db.create_soldier({'army_no': f'{name[:2]}9', 'rank': 'Sep', 'name': name},
                                       {'reporting_date': on(-301), 'reporting_time': '08:00', 'despatch_date': on(left)})
        search = self.frame('search')
        self.head(search, 'Now')
        self.assertEqual(self.shown(search), 'Farid Chand Asha Bala Ekta Dev Gone Long Gone')
        for choices, count in ((('In camp now',), 6), (('Left',), 2), (('Officers',), 1), (('JCOs',), 1),
                               (('Other ranks',), 6), (('In camp now', 'Left'), 8), (('Left', 'Other ranks'), 2),
                               (('In camp now', 'Officers', 'JCOs'), 2), ((), 8)):
            self.choose(search, *choices)
            self.assertIn(f'{count} found.', self.texts(search), choices)
        self.choose(search, 'Left')
        with patch('app.services.export_service.ExportService.export_zip', return_value='x.zip') as export:
            self.click(search, 'Export these')
        self.assertEqual(sorted(export.call_args.args[0]), [7, 8])


if __name__ == '__main__':
    unittest.main()
