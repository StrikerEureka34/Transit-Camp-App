"""
Soldier business-logic service.
"""
import json
import os
import re
from collections import Counter
from datetime import date, datetime

from app.config import BUILDINGS, JCOS, OFFICERS
from app.database.db_manager import DatabaseManager
from app.services.qr_service import QRService
from app.utils.helpers import calculate_stay_duration, days_between, get_date_str, get_timestamp, parse_date, short_date
from app.utils.validators import (
    normalise_army_no, normalise_date, normalise_time,
    validate_army_no, validate_name, validate_mobile,
    validate_required, validate_date, validate_time,
)


def bed_key(bed: str) -> str:
    """Form used to compare beds: 'barrack a-07' and 'Barrack A-7' are the same bed."""
    return re.sub(r'0*(\d+)$', r'\1', (bed or '').strip().upper())


def building_of(bed: str) -> str:
    """'Barrack A-7' -> 'BARRACK A', or '' for a bed outside a building."""
    return bed_key(bed).rpartition('-')[0]


def rank_group(rank: str) -> str:
    return 'Officers' if rank in OFFICERS else 'JCOs' if rank in JCOS else 'Other ranks'


def suggest_bed(beds: dict, rank: str) -> tuple[str, str]:
    """(building, bed) for this rank: the first free one meant for them, or ('', '')."""
    for used_by in (rank_group(rank), 'Anyone'):
        for b in beds['buildings']:
            if b['used_by'] == used_by and b['free']:
                return b['name'], b['free'][0]
    return '', ''


# What the clerk copies into the two parts of the Army software's form
ARRIVAL_PART = ('direction', 'reporting_date', 'reporting_time', 'came_by', 'move_type', 'bed_no', 'remark')
DEPARTURE_PART = ('despatch_date', 'despatch_time', 'mode_of_dispatch')


def part_due(visit) -> str:
    """What of a Down or Up stay is not in the Army software yet: 'Arrival', 'Departure',
    'Arrival and departure', or ''. Stays from before Down and Up never wait."""
    if not visit['direction']:
        return ''
    due = [part for part, waiting in (('arrival', not visit['entered_arrival']),
                                      ('departure', visit['despatch_date'] and not visit['entered_departure'])) if waiting]
    return ' and '.join(due).capitalize()


def unit_and_fmn(soldier) -> str:
    """'5 GR, 7 Div', or whichever of the two is known."""
    return ', '.join(filter(None, (soldier['unit'], soldier['fmn'])))


def is_open(visit) -> bool:
    """True while the soldier has not left."""
    return not visit['despatch_date']


def span(visit) -> tuple[datetime, datetime] | None:
    """(arrived, left) of a visit; someone still in camp has not left yet. None if unreadable."""
    try:
        arrived = datetime.strptime(f"{visit['reporting_date']} {visit['reporting_time']}", '%d-%m-%Y %H:%M')
        left = (datetime.strptime(f"{visit['despatch_date']} {visit['despatch_time']}", '%d-%m-%Y %H:%M')
                if visit['despatch_date'] else datetime.max)
    except (ValueError, TypeError):
        return None
    return arrived, left


class SoldierService:
    """Orchestrates soldier CRUD, visit recording, and QR generation."""

    def __init__(self):
        self.db = DatabaseManager.get_instance()
        self.qr = QRService()

    # ── Rules ─────────────────────────────────────────────────────────────

    @staticmethod
    def _master_problem(data: dict) -> str:
        """What is wrong with a soldier's details, or '' if they are fine."""
        for ok, msg in (
            validate_army_no(data.get('army_no', '')),
            validate_required(data.get('rank', ''), 'Rank'),
            validate_name(data.get('name', '')),
            validate_mobile(data.get('mobile_no', '')),
        ):
            if not ok:
                return msg
        return ''

    @staticmethod
    def _clean_visit(data: dict) -> tuple[str, dict]:
        """Returns (problem, visit). The visit has tidy dates and times and its duration."""
        visit = {**data, 'despatch_date': '', 'despatch_time': '', 'stay_duration': ''}
        names = {'reporting': 'Arrived', 'despatch': 'Left'}
        has_left = any((data.get(k) or '').strip() for k in ('despatch_date', 'despatch_time'))
        for part in ('reporting', 'despatch') if has_left else ('reporting',):
            day = normalise_date(data.get(f'{part}_date'))
            time = normalise_time(data.get(f'{part}_time'))
            for ok, msg in (validate_date(day), validate_time(time)):
                if not ok:
                    return f"{names[part]}: {msg}.", visit
            if parse_date(day) > date.today():
                return (f"{names[part]}: this date is in the future."
                        + (" Use Expected to leave for plans." if part == 'despatch' else '')), visit
            visit[f'{part}_date'] = datetime.strptime(day, '%d-%m-%Y').strftime('%d-%m-%Y')
            visit[f'{part}_time'] = datetime.strptime(time, '%H:%M').strftime('%H:%M')
        if has_left:
            visit['stay_duration'] = calculate_stay_duration(
                visit['reporting_date'], visit['reporting_time'],
                visit['despatch_date'], visit['despatch_time'])
            if visit['stay_duration'] == 'Invalid dates':
                return "They cannot leave before they arrived. Please check the dates.", visit
        if 'expected_date' in data:
            expected = normalise_date(data['expected_date'])
            if expected:
                ok, msg = validate_date(expected)
                if not ok:
                    return f"Expected to leave: {msg}.", visit
                if parse_date(expected) < parse_date(visit['reporting_date']):
                    return "Expected to leave is before the arrival date.", visit
            visit['expected_date'] = expected
        return '', visit

    def _other_open_visit(self, soldier_id: int, visit_id: int | None = None) -> str:
        """Why this soldier cannot be in camp on another visit, or ''."""
        for v in self.db.get_visits_for_soldier(soldier_id):
            if is_open(v) and v['id'] != visit_id:
                return f"They are already in camp, since {v['reporting_date']}. Mark that visit as left first."
        return ''

    def _overlap(self, soldier_id: int, visit: dict, visit_id: int | None = None) -> str:
        """Which other visit of theirs this one overlaps, as a problem, or ''."""
        mine = span(visit)
        for v in self.db.get_visits_for_soldier(soldier_id):
            other = span(v) if v['id'] != visit_id else None
            if mine and other and mine[0] < other[1] and other[0] < mine[1]:
                until = f" to {short_date(v['despatch_date'])}" if v['despatch_date'] else ", still in camp"
                return f"This overlaps their visit of {short_date(v['reporting_date'])}{until}. Please check the dates."
        return ''

    def bed_holder(self, bed: str, skip_visit: int | None = None) -> dict | None:
        """Who in camp has this bed. A place outside the listed buildings, such as a tent, is shared."""
        if building_of(bed) not in {b['name'].upper() for b in self.buildings()}:
            return None
        return next((v for v in self.db.visits_with_soldiers(is_open)
                     if v['id'] != skip_visit and bed_key(v['bed_no']) == bed_key(bed)), None)

    def _bed_problem(self, visit: dict, visit_id: int | None = None) -> str:
        holder = self.bed_holder(visit.get('bed_no') or '', visit_id) if is_open(visit) else None
        return f"{holder['bed_no']} is taken by {holder['rank']} {holder['name']}." if holder else ''

    # ── Registration ──────────────────────────────────────────────────────

    def register_soldier(self, data: dict, user_id: int | None = None,
                         username: str = '') -> tuple[bool, str, str | None]:
        """Validate, persist and generate the label.  Returns (ok, message, system_id).
        If the army number is already registered: (False, message, existing system_id)."""
        problem = self._master_problem(data)
        if not problem:
            problem, visit = self._clean_visit(data)
            problem = problem or self._bed_problem(visit)
        if problem:
            return False, problem, None

        existing = self.db.find_by_army_no(data['army_no'])
        if existing:
            return False, (f"Army No {existing['army_no']} is already registered as\n"
                           f"{existing['system_id']} ({existing['rank']} {existing['name']})."
                           ), existing['system_id']

        system_id = self.db.create_soldier({**data, 'created_by': user_id},
                                           {**visit, 'created_by': user_id})
        self._remember(visit)
        self.db.add_audit_log(user_id, username, 'REGISTER_SOLDIER',
                              f"Registered {system_id}")
        msg = f"Soldier registered successfully.\nSystem ID: {system_id}"
        try:
            self.regenerate_qr(system_id)
        except Exception as e:   # the record is safe; the label can be redrawn any time
            msg += (f"\n\nThe label could not be created ({e}).\n"
                    "Use Show label on their page to try again.")
        return True, msg, system_id

    # ── Retrieval ─────────────────────────────────────────────────────────

    def get_soldier_by_system_id(self, system_id: str) -> dict | None:
        return self.db.get_soldier_by_system_id(system_id)

    def get_soldier_by_id(self, soldier_id: int) -> dict | None:
        return self.db.get_soldier_by_id(soldier_id)

    def get_visits(self, soldier_id: int) -> list[dict]:
        return self.db.get_visits_for_soldier(soldier_id)

    def search(self, query: str) -> list[dict]:
        return self.db.search_soldiers(query)

    def whereabouts(self) -> dict[int, dict]:
        """{soldier id: their last visit, with 'now' = 'In camp, Barrack A-7' or 'Left 05 Aug'}"""
        return {v['soldier_id']: {**v, 'now': "In camp" + (f", {v['bed_no']}" if v['bed_no'] else "") if is_open(v)
                                  else f"Left {short_date(v['despatch_date'])}"} for v in self.db.get_last_visits()}

    def get_all(self) -> list[dict]:
        return self.db.get_all_soldiers()

    # ── Updates ───────────────────────────────────────────────────────────

    def update_soldier(self, soldier_id: int, data: dict,
                       user_id: int | None = None, username: str = '') -> tuple[bool, str]:
        current = self.db.get_soldier_by_id(soldier_id)
        new = {**current, **data}
        problem = self._master_problem(new)
        if problem:
            return False, problem
        # Only when the number changes, so duplicates made by older versions stay editable
        if normalise_army_no(new['army_no']) != normalise_army_no(current['army_no']):
            other = self.db.find_by_army_no(new['army_no'])
            if other:
                return False, f"Army No {other['army_no']} already belongs to {other['system_id']}."
        self.db.update_soldier(soldier_id, {**data, 'check_note': ''})      # whatever was flagged is now fixed
        if normalise_army_no(new['army_no']) != normalise_army_no(current['army_no']):
            for v in self.get_visits(soldier_id)[:1]:
                self.db.update_visit(v['id'], {'entered_arrival': ''})
        self.db.add_audit_log(user_id, username, 'UPDATE_SOLDIER',
                              f"Updated soldier_id={soldier_id}")
        return True, "Details updated."

    def add_visit(self, data: dict, user_id: int | None = None,
                  username: str = '', booking_id: int | None = None) -> tuple[bool, str]:
        """A new visit. booking_id: the booking they came on, which this replaces."""
        problem, visit = self._clean_visit(data)
        if not problem and is_open(visit):
            problem = self._other_open_visit(data['soldier_id']) or self._bed_problem(visit)
        problem = problem or self._overlap(data['soldier_id'], visit)
        if problem:
            return False, problem
        self.db.create_visit({**visit, 'created_by': user_id})
        if booking_id:
            self.db.delete_booking(booking_id)
        if is_open(visit):          # an arrival now, not a past visit
            self._remember(visit)
        self.db.add_audit_log(user_id, username, 'ADD_VISIT',
                              f"Added visit for soldier_id={data.get('soldier_id')}")
        return True, "Visit recorded successfully."

    def update_visit(self, visit_id: int, data: dict,
                     user_id: int | None = None, username: str = '') -> tuple[bool, str]:
        problem, visit = self._clean_visit(data)
        old = self.db.get_visit(visit_id)
        if not problem and is_open(visit):
            problem = self._other_open_visit(old['soldier_id'], visit_id) or self._bed_problem(visit, visit_id)
        moved = any((visit.get(k) or '') != (old[k] or '') for k in ('reporting_date', 'reporting_time', 'despatch_date', 'despatch_time'))
        problem = problem or moved and self._overlap(old['soldier_id'], visit, visit_id)
        if problem:
            return False, problem
        visit = {k: v for k, v in visit.items() if not k.startswith('entered_')}
        changed = {k for k in visit if k in old and (visit[k] or '') != (old[k] or '')}
        for part, boxes in (('entered_arrival', ARRIVAL_PART), ('entered_departure', DEPARTURE_PART)):
            if changed & set(boxes):
                visit[part] = ''        # the Army software has the old values: enter it again
        self.db.update_visit(visit_id, visit)
        self.db.add_audit_log(user_id, username, 'UPDATE_VISIT',
                              f"Updated visit_id={visit_id}")
        return True, "Visit updated."

    def arrive_again(self, soldier_id: int, data: dict, user_id: int | None = None, username: str = '',
                     booking_id: int | None = None) -> tuple[bool, str]:
        """Register, for someone already on record: a new visit, and their details as typed now."""
        problem = self._master_problem(data)
        if problem:
            return False, problem
        ok, msg = self.add_visit({**data, 'soldier_id': soldier_id}, user_id, username, booking_id)
        if ok:
            current = self.db.get_soldier_by_id(soldier_id)
            details = {k: data.get(k) or '' for k in ('army_no', 'rank', 'name', 'unit', 'fmn', 'mobile_no', 'identity_card_no')}
            if any(details[k] != (current[k] or '') for k in details):
                self.update_soldier(soldier_id, details, user_id, username)
        return ok, msg

    # ── Bookings: visits that are coming ──────────────────────────────────
    # Not a visit until they arrive, so not in camp, on a bed, to enter or in a report.

    @staticmethod
    def _clean_booking(data: dict, kept_day: str = '') -> tuple[str, dict]:
        """Returns (problem, booking) with tidy dates. kept_day: the day already booked, which may have passed."""
        day, leave = normalise_date(data.get('reporting_date')), normalise_date(data.get('expected_date'))
        for name, value in (("Coming on", day), ("Expected to leave", leave)):
            ok, msg = validate_date(value)
            if not ok and (value or name == "Coming on"):
                return f"{name}: {msg}.", {}
        if day != kept_day and parse_date(day) < date.today():
            return "Coming on is in the past. For a visit that has happened, use Add past visit.", {}
        if leave and parse_date(leave) < parse_date(day):
            return "Expected to leave is before the day they come.", {}
        return '', {**{k: data.get(k) or '' for k in ('direction', 'came_by', 'move_type', 'remark')},
                    'reporting_date': day, 'expected_date': leave}

    def _booking_problem(self, soldier_id: int, data: dict, old: dict | None = None) -> tuple[str, dict]:
        booking_id = old and old['id']
        problem, booking = self._clean_booking(data, old['reporting_date'] if old else '')
        if not problem and any(b['reporting_date'] == booking['reporting_date'] and b['id'] != booking_id
                               for b in self.db.bookings_with_soldiers(soldier_id)):
            problem = f"Already booked for {booking['reporting_date']}."
        return problem, booking

    def book(self, data: dict, user_id: int | None = None, username: str = '') -> tuple[bool, str]:
        problem, booking = self._booking_problem(data['soldier_id'], data)
        if problem:
            return False, problem
        self.db.create_booking({**booking, 'soldier_id': data['soldier_id'], 'created_by': user_id})
        system_id = self.db.get_soldier_by_id(data['soldier_id'])['system_id']
        self.db.add_audit_log(user_id, username, 'BOOK', f"{system_id}, {booking['reporting_date']}")
        return True, f"Booked for {booking['reporting_date']}."

    def update_booking(self, booking_id: int, data: dict, user_id: int | None = None,
                       username: str = '') -> tuple[bool, str]:
        old = self.db.get_booking(booking_id)
        if not old:
            return False, "This booking is gone: they arrived, or it was deleted."
        problem, booking = self._booking_problem(old['soldier_id'], data, old)
        if problem:
            return False, problem
        self.db.update_booking(booking_id, booking)
        self.db.add_audit_log(user_id, username, 'UPDATE_BOOKING', f"booking_id={booking_id}")
        return True, "Booking updated."

    def delete_booking(self, booking_id: int, user_id: int | None = None, username: str = ''):
        self.db.delete_booking(booking_id)
        self.db.add_audit_log(user_id, username, 'DELETE_BOOKING', f"booking_id={booking_id}")

    def bookings(self, soldier_id: int | None = None) -> list[dict]:
        """Soonest first. 'late' is days since the booked day: above 0 means they have not come."""
        return [{**b, 'late': days_between(b['reporting_date'])} for b in self.db.bookings_with_soldiers(soldier_id)]

    def next_booking(self, soldier_id: int) -> dict | None:
        """The booking someone arriving now most likely came on: the one nearest today, within a week.
        A later one is another visit, and stays booked."""
        # ponytail: a week either way; make it a setting if camps need another window
        near = [b for b in self.bookings(soldier_id) if abs(b['late']) <= 7]
        return min(near, key=lambda b: (abs(b['late']), b['late'] < 0), default=None)

    # ── In camp ───────────────────────────────────────────────────────────

    def find(self, text: str) -> dict | None:
        """Soldier for a scanned label or a typed army number."""
        # The end of the text: an earlier incomplete scan may still be in the box
        code = re.search(r'TC-\d{6}-\d{5}$', text.strip().upper())
        return self.db.get_soldier_by_system_id(code[0]) if code else self.db.find_by_army_no(text)

    def open_visit(self, soldier_id: int) -> dict | None:
        return next((v for v in self.get_visits(soldier_id) if is_open(v)), None)

    def in_camp(self) -> list[dict]:
        """Everyone in camp now, in bed order. 'late' is days past the expected date."""
        visits = self.db.visits_with_soldiers(is_open)
        used = Counter(bed_key(v['bed_no']) for v in visits)
        listed = {b['name'].upper() for b in self.buildings()}     # a tent may be shared
        for v in visits:
            bed = bed_key(v['bed_no'])
            v['shared'] = used[bed] > 1 and building_of(bed) in listed
            v['days'] = days_between(v['reporting_date'])
            v['late'] = days_between(v['expected_date'])
        order = {bed_key(f"{b['name']}-{n}"): (i, n)
                 for i, b in enumerate(self.buildings()) for n in range(1, b['beds'] + 1)}
        last = len(order)
        return sorted(visits, key=lambda v: order.get(bed_key(v['bed_no']), (last, not bed_key(v['bed_no']))))

    def mark_left(self, visit_id: int, user_id: int | None = None, username: str = '') -> tuple[bool, str]:
        """The soldier leaves now."""
        v = self.db.get_visit(visit_id)
        if not is_open(v):
            return False, "They are already marked as left."
        # An arrival time typed slightly ahead of the clock must not get in the way
        now = datetime.now()
        try:
            now = max(now, datetime.strptime(f"{v['reporting_date']} {v['reporting_time']}", '%d-%m-%Y %H:%M'))
        except ValueError:
            pass
        day, time = now.strftime('%d-%m-%Y'), now.strftime('%H:%M')
        self.db.update_visit(visit_id, {
            'despatch_date': day, 'despatch_time': time,
            'stay_duration': calculate_stay_duration(v['reporting_date'], v['reporting_time'], day, time)})
        self.db.add_audit_log(user_id, username, 'MARK_LEFT', f"visit_id={visit_id}")
        return True, f"left at {time}"

    def undo_left(self, visit_id: int, user_id: int | None = None, username: str = '') -> tuple[bool, str]:
        v = self.db.get_visit(visit_id)
        problem = (self._other_open_visit(v['soldier_id'], visit_id)
                   or self._overlap(v['soldier_id'], {**v, 'despatch_date': '', 'despatch_time': ''}, visit_id))
        if problem:
            return False, problem
        lost = self._bed_problem({**v, 'despatch_date': ''}, visit_id)      # given to someone meanwhile
        self.db.update_visit(visit_id, {'despatch_date': '', 'despatch_time': '', 'stay_duration': '',
                                        'entered_departure': '', **({'bed_no': ''} if lost else {})})
        self.db.add_audit_log(user_id, username, 'UNDO_LEFT', f"visit_id={visit_id}")
        return True, f"is back in camp, but without a bed: {lost}" if lost else "is back in camp"

    def delete_visit(self, visit_id: int, user_id: int | None = None, username: str = '') -> bool:
        """For a mistake, such as someone registered twice. Gone from lists and reports.
        Returns True when it was their only visit, so the person and their label are gone too."""
        v = self.db.get_visit(visit_id)
        s = self.db.get_soldier_by_id(v['soldier_id'])
        self.db.delete_visit(visit_id)
        gone = not self.db.get_visits_for_soldier(s['id'])
        if gone:
            self.db.delete_soldier(s['id'])
            if s['qr_code_path']:
                for path in (s['qr_code_path'], QRService.print_path(s['qr_code_path'])):
                    if os.path.exists(path):
                        os.remove(path)
        # No name here: the activity log is not encrypted
        self.db.add_audit_log(user_id, username, 'DELETE_VISIT', f"{s['system_id']}, arrived {v['reporting_date']}"
                              + (", record removed" if gone else ""))
        return gone

    # ── Down and Up, and what is still to enter into the Army software ──────

    def _remember(self, visit: dict):
        """The clerk's last choices, to start the next arrival with."""
        if visit.get('direction'):
            self.db.set_setting('last_direction', visit['direction'])
        self.db.set_setting('last_came_by', f"{get_date_str()}|{visit.get('came_by') or ''}")

    def starting_values(self, soldier_id: int | None) -> dict:
        """Down or Up, type of move and how they came, for a new stay. Someone who went down
        last time is probably coming up now; people who arrive together came the same way."""
        visits = self.get_visits(soldier_id) if soldier_id else []
        last = next((v['direction'] for v in visits if v['direction']), None)
        day, _, came_by = self.db.get_setting('last_came_by').partition('|')
        return {'direction': ('Up' if last == 'Down' else 'Down') if last else self.db.get_setting('last_direction') or 'Down',
                'move_type': next((v['move_type'] for v in visits if v['move_type']), ''),
                'came_by': came_by if day == get_date_str() else ''}

    def to_enter(self, direction: str | None = None) -> list[dict]:
        """Stays with a part still to enter into the Army software, oldest first, each with 'part'."""
        return [{**v, 'part': part_due(v)} for v in self.db.visits_with_soldiers(
            lambda r: part_due(r) and direction in (None, r['direction']))]

    def mark_entered(self, visit_id: int, user_id: int | None = None, username: str = '') -> dict:
        """Everything due on this stay is in the Army software now. Returns what it was, for Undo."""
        v = self.db.get_visit(visit_id)
        old = {k: v[k] for k in ('entered_arrival', 'entered_departure')}
        part, now = part_due(v), get_timestamp()
        self.db.update_visit(visit_id, {'entered_arrival': v['entered_arrival'] or now,
                                        **({'entered_departure': v['entered_departure'] or now} if v['despatch_date'] else {})})
        system_id = self.db.get_soldier_by_id(v['soldier_id'])['system_id']
        self.db.add_audit_log(user_id, username, 'ENTERED', f"{system_id}, {part.lower()}")
        return old

    def restore_entered(self, visit_id: int, old: dict):
        self.db.update_visit(visit_id, old)

    def set_flag(self, soldier_id: int, note: str, user_id: int | None = None, username: str = ''):
        """Details that look wrong and cannot be fixed now. The note may hold a name: never in Activity."""
        self.db.update_soldier(soldier_id, {'check_note': note.strip() or 'Details may be wrong'})
        self.db.add_audit_log(user_id, username, 'FLAG', self.db.get_soldier_by_id(soldier_id)['system_id'])

    def clear_flag(self, soldier_id: int, user_id: int | None = None, username: str = ''):
        self.db.update_soldier(soldier_id, {'check_note': ''})
        self.db.add_audit_log(user_id, username, 'CLEAR_FLAG', self.db.get_soldier_by_id(soldier_id)['system_id'])

    # ── Buildings and beds ────────────────────────────────────────────────
    # A bed is stored on the visit as text, 'Barrack A-7', so old visits keep the name they had.

    def buildings(self) -> list[dict]:
        saved = self.db.get_setting('buildings')
        return json.loads(saved) if saved else [dict(b) for b in BUILDINGS]

    def _save_buildings(self, buildings: list[dict]):
        self.db.set_setting('buildings', json.dumps(buildings))

    def save_building(self, name: str, beds: str, used_by: str, old_name: str = '') -> tuple[bool, str]:
        """Add a building, or change the one called old_name. People in it move with its name."""
        name, buildings = ' '.join(name.split()), self.buildings()
        if not name or len(name) > 12:
            return False, "Please give a short name, up to 12 letters."
        if not (beds.strip().isdecimal() and 0 < int(beds) < 1000):
            return False, "Number of beds must be a whole number, for example 30."
        if any(b['name'].lower() == name.lower() and b['name'] != old_name for b in buildings):
            return False, f"There is already a building called {name}."
        new = {'name': name, 'beds': int(beds), 'used_by': used_by}
        if old_name:
            buildings = [new if b['name'] == old_name else b for b in buildings]
            if name != old_name:
                for v in self.db.visits_with_soldiers(is_open):
                    if building_of(v['bed_no']) == old_name.upper():
                        self.db.update_visit(v['id'], {'bed_no': f"{name}-{v['bed_no'].rsplit('-', 1)[1]}"})
        else:
            buildings.append(new)
        self._save_buildings(buildings)
        return True, f"{name} saved."

    def remove_building(self, name: str):
        self._save_buildings([b for b in self.buildings() if b['name'] != name])

    def move_building_up(self, name: str):
        buildings = self.buildings()
        i = [b['name'] for b in buildings].index(name)
        if i:
            buildings[i - 1:i + 1] = buildings[i], buildings[i - 1]
            self._save_buildings(buildings)

    def beds(self, skip_visit: int | None = None, visits: list[dict] | None = None) -> dict:
        """'taken' {bed: who} and 'buildings', each with its 'free' bed numbers."""
        if visits is None:
            visits = self.db.visits_with_soldiers(is_open)
        taken = {bed_key(v['bed_no']): f"{v['rank']} {v['name']}"
                 for v in visits if v['id'] != skip_visit and bed_key(v['bed_no'])}
        return {'taken': taken, 'buildings': [
            {**b, 'free': [str(n) for n in range(1, b['beds'] + 1) if bed_key(f"{b['name']}-{n}") not in taken]}
            for b in self.buildings()]}

    # ── QR ────────────────────────────────────────────────────────────────

    def regenerate_qr(self, system_id: str) -> str | None:
        soldier = self.db.get_soldier_by_system_id(system_id)
        if not soldier:
            return None
        qr_path = self.qr.generate_qr(system_id, soldier)
        self.db.update_soldier_qr_path(system_id, qr_path)
        return qr_path
