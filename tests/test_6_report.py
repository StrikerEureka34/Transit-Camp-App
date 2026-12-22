"""Daily report and printed lists."""
import os
import unittest
from datetime import date, timedelta
from unittest.mock import patch

from tests import config, fresh_app, soldier
from tests.ui import UITest
from app.services import report_service as rs

DAY = date(2025, 12, 20)


def on(offset):
    return (DAY + timedelta(days=offset)).strftime('%d-%m-%Y')


class DailyReport(unittest.TestCase):
    def setUp(self):
        _, self.svc = fresh_app()
        self.n = 0

    def add(self, name, rank, came, went=None, expected=None, bed=''):
        self.n += 1
        ok, msg, _ = self.svc.register_soldier(soldier(
            army_no=f'{self.n}A', name=name, rank=rank, reporting_date=on(came), bed_no=bed,
            expected_date='' if expected is None else on(expected),
            **({} if went is None else {'despatch_date': on(went), 'despatch_time': '09:00'})))
        self.assertTrue(ok, msg)

    def test_strength_adds_up(self):
        self.add('Before And Gone', 'Sep', -5, -1)
        self.add('Stays', 'Maj', -5, bed='Officers-1')
        self.add('Leaves Today', 'Sub', -2, 0, bed='JCO barrack-2')
        self.add('Leaves Later', 'Sub', -2, 3, expected=-1, bed='JCO barrack-3')
        self.add('Comes Today', 'Sep', 0, expected=0, bed='Barrack A-4')
        self.add('Comes And Goes', 'Sep', 0, 0)
        self.add('Comes Later', 'Sep', 2)
        r = rs.daily_report(DAY)
        names = {k: [v['name'] for v in r[k]] for k in ('arrived', 'left', 'overdue')}
        self.assertEqual(names, {'arrived': ['Comes Today', 'Comes And Goes'],
                                 'left': ['Leaves Today', 'Comes And Goes'], 'overdue': ['Leaves Later']})
        rows = rs.strength_rows(r)
        self.assertEqual(rows, [['Officers', 1, 0, 0, 1], ['JCOs', 2, 0, 1, 1], ['Other ranks', 0, 2, 1, 1],
                                ['Total', 3, 2, 2, 3]])
        for _, opening, arrived, left, closing in rows:
            self.assertEqual(opening + arrived - left, closing)
        self.assertEqual([len(b['free']) for b in r['buildings']], [29, 30, 9, 9])
        nxt = rs.daily_report(DAY + timedelta(days=1))
        self.assertEqual(len(nxt['opening']), len(r['closing']))      # one day's closing is the next day's opening

    def test_every_rank_is_counted_once(self):
        self.assertFalse(config.OFFICERS & config.JCOS)
        self.assertLessEqual(config.OFFICERS | config.JCOS, set(config.RANKS))

    def test_a_busy_day_runs_onto_more_pages(self):
        self.assertEqual(len(rs.report_pages(DAY)), 1)
        for i in range(60):
            self.svc.db.create_soldier({'army_no': f'{i}X', 'rank': 'Sep', 'name': 'A Rather Long Name ' * 4},
                                       {'reporting_date': on(0), 'reporting_time': '08:00', 'expected_date': on(-1)})
        self.assertEqual(len(rs.report_pages(DAY)), 1)              # the overview never does
        pages = rs.report_pages(DAY, detailed=True)
        self.assertGreater(len(pages), 1)
        path = rs.save_pdf(pages, 'Busy')
        with open(path, 'rb') as f:
            data = f.read()
        self.assertTrue(data.startswith(b'%PDF'))
        self.assertIn(b'/Count %d' % len(pages), data)

    def test_no_mobile_or_identity_card_on_paper(self):
        self.add('Private Man', 'Sep', 0)
        self.svc.update_soldier(1, {'mobile_no': '9123456789', 'identity_card_no': 'IC777'})
        written = []
        with patch.object(rs._Pages, 'text', lambda self, x, text, *a, **k: written.append(str(text))):
            rs.report_pages(DAY, detailed=True)
            rs.in_camp_pages()
        self.assertIn('Private Man', written)
        self.assertFalse([t for t in written if '9123456789' in t or 'IC777' in t])

    def test_pdf_still_open_in_a_reader_gets_another_name(self):
        pages = rs.report_pages(DAY)
        first = rs.save_pdf(pages, 'Same')
        real = type(pages[0]).save

        def locked(image, path, **kw):
            if path == first:
                raise PermissionError
            real(image, path, **kw)
        with patch.object(type(pages[0]), 'save', locked):
            self.assertNotEqual(rs.save_pdf(pages, 'Same'), first)


class ReportScreen(UITest):
    def test_opens_on_today_for_an_operator_and_makes_a_pdf(self):
        self.auth.create_user('clerk', 'secret-11', 'operator')
        self.login('clerk', 'secret-11')
        report = self.frame('report')
        self.assertEqual(report.day, date.today())
        self.click(report, '<')
        self.assertEqual(report.day, date.today() - timedelta(days=1))
        self.click(report, 'Open to print')
        self.assertEqual(self.opened, [f'Daily report {report.day:%Y-%m-%d} overview.pdf'])
        report.kind.set('  Detailed  ')
        self.click(report, 'Open to print')
        self.assertEqual(self.opened.pop(), f'Daily report {report.day:%Y-%m-%d} detailed.pdf')
        report.date.set('01-01-2999')
        self.click(report, 'Open to print')
        self.assertIn('earlier date', report.problem.cget('text'))
        self.assertEqual(len(self.opened), 1)
        self.click(self.frame('home'), 'Print this list')
        self.assertEqual(self.opened[1:], ['In camp.pdf'])
        self.assertTrue(os.path.isdir(os.path.join(config.DATA_DIR, 'reports')))


if __name__ == '__main__':
    unittest.main()
