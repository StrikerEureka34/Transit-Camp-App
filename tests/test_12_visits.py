"""Past visits, booked visits, and Register for someone already on record."""
import unittest
from datetime import date, timedelta

from tests import fresh_app, soldier
from tests.ui import UITest
from app.ui.components.forms import AddPastVisit, BookVisit


def day(n: int) -> str:
    """n days from today, as the app stores it."""
    return f"{date.today() + timedelta(days=n):%d-%m-%Y}"


def past(arrived, left, **changes):
    return {'soldier_id': 1, 'reporting_date': day(arrived), 'reporting_time': '08:00',
            'despatch_date': day(left), 'despatch_time': '10:00', 'direction': 'Up', **changes}


class PastVisits(unittest.TestCase):
    def setUp(self):
        self.auth, self.svc = fresh_app()
        self.svc.register_soldier(soldier(reporting_date=day(-3), direction='Down'))     # in camp now

    def test_visits_go_in_the_order_they_happened_not_the_order_typed(self):
        ok, msg = self.svc.add_visit(past(-40, -35))
        self.assertTrue(ok, msg)
        latest, older = self.svc.get_visits(1)
        self.assertEqual((latest['reporting_date'], older['reporting_date']), (day(-3), day(-40)))
        self.assertTrue(self.svc.whereabouts()[1]['now'].startswith('In camp'))
        self.assertEqual(self.svc.starting_values(1)['direction'], 'Up')      # went Down last, not Up
        self.assertEqual([v['reporting_date'] for v in self.svc.to_enter()], [day(-40), day(-3)])

    def test_visits_of_one_person_cannot_overlap(self):
        ok, msg = self.svc.add_visit(past(-4, -2))
        self.assertFalse(ok)
        self.assertIn('overlaps their visit', msg)
        self.assertTrue(self.svc.add_visit(past(-20, -10))[0])
        ok, msg = self.svc.add_visit(past(-15, -12))
        self.assertIn('overlaps their visit', msg)
        self.assertTrue(self.svc.add_visit(past(-10, -9, reporting_time='10:00'))[0])    # arrives as the last one leaves
        visit = self.svc.get_visits(1)[-1]
        ok, msg = self.svc.update_visit(visit['id'], {**visit, 'despatch_date': day(-5)})
        self.assertIn('overlaps their visit', msg)

    def test_undo_left_cannot_make_visits_overlap(self):
        self.svc.add_visit(past(-40, -35))
        self.svc.mark_left(1)
        done, msg = self.svc.undo_left(2)
        self.assertFalse(done)
        self.assertIn('overlaps', msg)

    def test_old_overlapping_visits_can_still_be_edited(self):
        self.svc.db.create_visit(past(-3, -1))                                # made by an older version
        visit = self.svc.get_visits(1)[1]
        self.assertTrue(self.svc.update_visit(visit['id'], {**visit, 'remark': 'TD'})[0])

    def test_a_past_visit_does_not_change_the_next_arrival(self):
        self.svc.db.set_setting('last_came_by', f"{date.today():%d-%m-%Y}|CF")
        self.svc.add_visit(past(-40, -35))
        self.assertEqual(self.svc.starting_values(None)['came_by'], 'CF')


class Bookings(unittest.TestCase):
    def setUp(self):
        self.auth, self.svc = fresh_app()
        self.svc.register_soldier(soldier(reporting_date=day(-3), bed_no='Barrack A-1'))
        self.svc.mark_left(1)

    def book(self, n, **changes):
        return self.svc.book({'soldier_id': 1, 'reporting_date': day(n), 'direction': 'Up',
                              'move_type': 'Leave', 'remark': 'Leave in', **changes})

    def test_a_booking_is_not_a_stay(self):
        self.assertEqual(self.book(5), (True, f"Booked for {day(5)}."))
        self.assertEqual((self.svc.in_camp(), self.svc.to_enter()[1:]), ([], []))
        self.assertEqual(len(self.svc.beds()['buildings'][0]['free']), 30)
        b, = self.svc.bookings()
        self.assertEqual((b['name'], b['remark'], b['late']), ('Test Soldier', 'Leave in', -5))
        self.assertIn('past', self.book(-1)[1])
        self.assertIn('Already booked', self.book(5)[1])
        self.assertIn('before the day', self.book(6, expected_date=day(4))[1])
        self.assertNotIn('Test Soldier', str(self.svc.db.get_audit_logs()))

    def test_arriving_uses_the_booking_and_then_it_is_gone(self):
        self.book(9)
        self.book(1, remark='TD in')
        booking = self.svc.next_booking(1)
        self.assertEqual(booking['remark'], 'TD in')                          # the nearest one
        ok, _ = self.svc.add_visit({'soldier_id': 1, 'reporting_date': day(0), 'reporting_time': '23:59'},
                                   booking_id=booking['id'])
        self.assertTrue(ok)
        self.assertEqual([b['reporting_date'] for b in self.svc.bookings()], [day(9)])

    def test_only_a_booking_near_today_is_taken_on_arrival(self):
        self.book(60)
        self.assertIsNone(self.svc.next_booking(1))
        self.book(3)
        self.assertEqual(self.svc.next_booking(1)['reporting_date'], day(3))

    def test_a_missed_booking_can_still_be_changed(self):
        self.svc.db.create_booking({'soldier_id': 1, 'reporting_date': day(-2)})
        b, = self.svc.bookings()
        self.assertTrue(self.svc.update_booking(b['id'], {**b, 'remark': 'Leave in'})[0])
        self.assertIn('past', self.svc.update_booking(b['id'], {**b, 'reporting_date': day(-1)})[1])
        self.svc.delete_booking(b['id'])
        self.assertIn('gone', self.svc.update_booking(b['id'], b)[1])

    def test_bookings_can_be_changed_and_deleted_and_go_with_the_record(self):
        self.book(5)
        b, = self.svc.bookings()
        self.assertTrue(self.svc.update_booking(b['id'], {**b, 'reporting_date': day(7)})[0])
        self.assertEqual(self.svc.bookings()[0]['reporting_date'], day(7))
        self.svc.delete_booking(b['id'])
        self.assertEqual(self.svc.bookings(), [])
        self.book(5)
        self.svc.delete_visit(1)                                              # their only visit
        self.assertEqual((self.svc.get_all(), self.svc.bookings()), ([], []))


class OnRecord(unittest.TestCase):
    def setUp(self):
        self.auth, self.svc = fresh_app()
        self.svc.register_soldier(soldier(reporting_date=day(-3)))
        self.svc.mark_left(1)

    def test_register_for_someone_on_record_adds_a_visit_and_keeps_new_details(self):
        ok, msg = self.svc.arrive_again(1, soldier(rank='L/Nk', reporting_date=day(0), reporting_time='23:59'))
        self.assertTrue(ok, msg)
        self.assertEqual((len(self.svc.get_all()), len(self.svc.get_visits(1))), (1, 2))
        self.assertEqual(self.svc.get_soldier_by_id(1)['rank'], 'L/Nk')
        ok, msg = self.svc.arrive_again(1, soldier(name='', reporting_date=day(0)))
        self.assertFalse(ok)
        self.assertEqual(len(self.svc.get_visits(1)), 2)


class Screens(UITest):
    def setUp(self):
        super().setUp()
        self.sid = self.svc.register_soldier(soldier(name='Man A', reporting_date=day(-3), bed_no='Barrack A-1'))[2]
        self.login()

    @staticmethod
    def fill(fields, **values):
        for key, value in values.items():
            box = fields.boxes[key]
            if hasattr(box, 'set'):            # a date or a pick-or-type box
                box.set(value)
            else:
                box.delete(0, 'end')
                box.insert(0, value)

    def page(self):
        self.app.show_soldier_detail(self.sid)
        self.pump()
        return self.app.frames['detail']

    def test_a_past_visit_is_added_from_their_page(self):
        self.click(self.page(), 'Add past visit')
        dialog, = self.popups(AddPastVisit)
        self.fill(dialog.fields, reporting_date=day(-30), reporting_time='0800')
        self.click(dialog, 'Save')
        self.assertIn('Left on', dialog.problem.cget('text'))
        self.fill(dialog.fields, despatch_date=day(-28), despatch_time='1000')
        self.click(dialog, 'Save')
        self.assertEqual(self.popups(AddPastVisit), [])
        self.assertEqual([v['reporting_date'] for v in self.svc.get_visits(1)], [day(-3), day(-30)])
        self.assertIn(f"{date.today() + timedelta(days=-30):%d %b}", self.texts(self.app.frames['detail']))

    def test_a_booking_shows_as_coming_and_fills_in_the_arrival(self):
        self.click(self.page(), 'Book a visit')
        dialog, = self.popups(BookVisit)
        self.fill(dialog.fields, reporting_date=day(2), remark='Leave in')
        self.click(dialog, 'Save')
        self.assertIn('Coming', ' '.join(self.texts(self.app.frames['detail'])))
        home = self.frame('home')
        self.assertEqual(self.button(home, 'Coming').cget('text'), 'Coming: 1 later.')
        self.click(home, 'Coming')
        self.assertEqual(self.app._current_frame, 'coming')
        self.assertIn('Man A', self.texts(self.app.frames['coming']))
        self.svc.mark_left(1)
        self.app.open_code(self.sid)                                          # the scan when they arrive
        self.pump()
        arrival = self.app.frames['arrival']
        self.assertEqual(arrival.fields.boxes['remark'].get(), 'Leave in')
        self.assertIn('Booked for', arrival.about.cget('text'))
        arrival.save()
        self.pump()
        self.assertEqual((self.svc.bookings(), self.app._current_frame), ([], 'home'))

    def test_the_arrival_screen_offers_a_past_visit_and_a_booking(self):
        self.svc.mark_left(1)
        self.app.open_code(self.sid)
        self.pump()
        arrival = self.app.frames['arrival']
        self.click(arrival, 'Book a visit')
        self.assertEqual(self.popups(BookVisit)[0].fields.values()['remark'], '')
        self.popups(BookVisit)[0].destroy()
        self.click(arrival, 'Add past visit')
        self.assertEqual(len(self.popups(AddPastVisit)), 1)

    def test_register_offers_to_fill_in_someone_on_record(self):
        self.svc.mark_left(1)
        form = self.frame('register')
        self.fill(form.details, army_no='1234567a')
        form.details.boxes['army_no']._entry.event_generate('<FocusOut>')
        self.pump()
        self.assertIn('On record: Sep Man A, 7 Div.', self.texts(form))
        self.click(form.found, 'Fill in')
        self.assertEqual(form.details.boxes['name'].get(), 'Man A')
        self.fill(form.details, army_no='999Z')                              # a different person after all
        form.details.boxes['army_no']._entry.event_generate('<FocusOut>')
        self.pump()
        self.assertEqual(form.details.boxes['name'].get(), '')
        self.fill(form.details, army_no='1234567a')
        form.details.boxes['army_no']._entry.event_generate('<FocusOut>')
        self.pump()
        self.click(form.found, 'Fill in')
        form.save()
        self.pump(0.4)
        self.assertEqual((len(self.svc.get_all()), len(self.svc.get_visits(1))), (1, 2))
        self.assertEqual((self.app._current_frame, self.printed), ('home', []))       # they have a label

    def test_register_without_fill_in_points_to_the_record(self):
        form = self.frame('register')
        self.fill(form.details, army_no='1234567A', name='Someone Else')
        form.save()
        self.pump()
        self.assertEqual(len(self.svc.get_all()), 1)
        self.assertIn('already on record', form.problem.cget('text'))
        self.assertIn('In camp now', ' '.join(self.texts(form)))              # so: their page, not Fill in
        self.click(form.found, 'Open their page')
        self.assertEqual(self.app._current_frame, 'detail')


if __name__ == '__main__':
    unittest.main()
