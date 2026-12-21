"""
Soldier business-logic service.
"""
import re
from collections import Counter
from datetime import date, datetime
from itertools import count

from app.database.db_manager import DatabaseManager
from app.services.qr_service import QRService
from app.utils.helpers import calculate_stay_duration, days_between, parse_date
from app.utils.validators import (
    normalise_army_no, normalise_date, normalise_time,
    validate_army_no, validate_name, validate_mobile,
    validate_required, validate_date, validate_time,
)


def bed_key(bed: str) -> str:
    """Form used to compare beds: ' 07' and '7' are the same bed."""
    bed = (bed or '').strip().upper()
    return str(int(bed)) if bed.isdecimal() else bed


def is_open(visit) -> bool:
    """True while the soldier has not left."""
    return not visit['despatch_date']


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

    # ── Registration ──────────────────────────────────────────────────────

    def register_soldier(self, data: dict, user_id: int | None = None,
                         username: str = '') -> tuple[bool, str, str | None]:
        """Validate, persist and generate the label.  Returns (ok, message, system_id).
        If the army number is already registered: (False, message, existing system_id)."""
        problem = self._master_problem(data)
        if not problem:
            problem, visit = self._clean_visit(data)
        if problem:
            return False, problem, None

        existing = self.db.find_by_army_no(data['army_no'])
        if existing:
            return False, (f"Army No {existing['army_no']} is already registered as\n"
                           f"{existing['system_id']} ({existing['rank']} {existing['name']})."
                           ), existing['system_id']

        system_id = self.db.create_soldier({**data, 'created_by': user_id},
                                           {**visit, 'created_by': user_id})
        self.db.add_audit_log(user_id, username, 'REGISTER_SOLDIER',
                              f"Registered {system_id}")
        msg = f"Soldier registered successfully.\nSystem ID: {system_id}"
        try:
            self.regenerate_qr(system_id)
        except Exception as e:   # the record is safe; the label can be redrawn any time
            msg += (f"\n\nThe label could not be created ({e}).\n"
                    "Use Show Code on their page to try again.")
        return True, msg, system_id

    # ── Retrieval ─────────────────────────────────────────────────────────

    def get_soldier_by_system_id(self, system_id: str) -> dict | None:
        return self.db.get_soldier_by_system_id(system_id)

    def get_soldier_by_id(self, soldier_id: int) -> dict | None:
        return self.db.get_soldier_by_id(soldier_id)

    def get_visits(self, soldier_id: int) -> list[dict]:
        return self.db.get_visits_for_soldier(soldier_id)

    def search(self, query: str, field: str = 'all') -> list[dict]:
        return self.db.search_soldiers(query, field)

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
        self.db.update_soldier(soldier_id, data)
        self.db.add_audit_log(user_id, username, 'UPDATE_SOLDIER',
                              f"Updated soldier_id={soldier_id}")
        return True, "Details updated."

    def add_visit(self, data: dict, user_id: int | None = None,
                  username: str = '') -> tuple[bool, str]:
        problem, visit = self._clean_visit(data)
        if not problem and is_open(visit):
            problem = self._other_open_visit(data['soldier_id'])
        if problem:
            return False, problem
        self.db.create_visit({**visit, 'created_by': user_id})
        self.db.add_audit_log(user_id, username, 'ADD_VISIT',
                              f"Added visit for soldier_id={data.get('soldier_id')}")
        return True, "Visit recorded successfully."

    def update_visit(self, visit_id: int, data: dict,
                     user_id: int | None = None, username: str = '') -> tuple[bool, str]:
        problem, visit = self._clean_visit(data)
        if not problem and is_open(visit):
            problem = self._other_open_visit(self.db.get_visit(visit_id)['soldier_id'], visit_id)
        if problem:
            return False, problem
        self.db.update_visit(visit_id, visit)
        self.db.add_audit_log(user_id, username, 'UPDATE_VISIT',
                              f"Updated visit_id={visit_id}")
        return True, "Visit updated."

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
        for v in visits:
            bed = bed_key(v['bed_no'])
            v['shared'] = bool(bed) and used[bed] > 1
            v['days'] = days_between(v['reporting_date'])
            v['late'] = days_between(v['expected_date'])
        return sorted(visits, key=lambda v: (not bed_key(v['bed_no']), not bed_key(v['bed_no']).isdecimal(),
                                             bed_key(v['bed_no']).zfill(8)))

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
        problem = self._other_open_visit(self.db.get_visit(visit_id)['soldier_id'], visit_id)
        if problem:
            return False, problem
        self.db.update_visit(visit_id, {'despatch_date': '', 'despatch_time': '', 'stay_duration': ''})
        self.db.add_audit_log(user_id, username, 'UNDO_LEFT', f"visit_id={visit_id}")
        return True, "is back in camp"

    # ── Beds ──────────────────────────────────────────────────────────────
    # ponytail: beds are numbers 1 to a total; add a beds table when barracks are needed

    def bed_total(self) -> int:
        return int(self.db.get_setting('bed_total', '0'))

    def set_bed_total(self, text: str) -> tuple[bool, str]:
        if not (text.strip().isdecimal() and int(text) < 10000):
            return False, "Please type a whole number, for example 40."
        self.db.set_setting('bed_total', int(text))
        return True, "Number of beds saved."

    def beds(self, skip_visit: int | None = None) -> dict:
        """'taken' {bed: who}, 'next' lowest free bed or '', 'total' (0 = not set), 'free' count."""
        taken = {bed_key(v['bed_no']): f"{v['rank']} {v['name']}"
                 for v in self.db.visits_with_soldiers(is_open)
                 if v['id'] != skip_visit and bed_key(v['bed_no'])}
        total = self.bed_total()
        numbers = range(1, total + 1) if total else count(1)
        return {'taken': taken, 'total': total,
                'next': next((str(n) for n in numbers if str(n) not in taken), ''),
                'free': sum(str(n) not in taken for n in range(1, total + 1))}

    # ── QR ────────────────────────────────────────────────────────────────

    def regenerate_qr(self, system_id: str) -> str | None:
        soldier = self.db.get_soldier_by_system_id(system_id)
        if not soldier:
            return None
        qr_path = self.qr.generate_qr(system_id, soldier)
        self.db.update_soldier_qr_path(system_id, qr_path)
        return qr_path

    # ── Stats ─────────────────────────────────────────────────────────────

    def get_stats(self) -> dict:
        return {
            'total_soldiers': self.db.get_soldier_count(),
            'today_visits': self.db.get_today_visit_count(),
            'total_visits': self.db.get_total_visit_count(),
        }
