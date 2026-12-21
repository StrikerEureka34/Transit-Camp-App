"""
Soldier business-logic service.
"""
from datetime import datetime

from app.database.db_manager import DatabaseManager
from app.services.qr_service import QRService
from app.utils.helpers import calculate_stay_duration
from app.utils.validators import (
    normalise_army_no, normalise_time,
    validate_army_no, validate_name, validate_mobile,
    validate_required, validate_date, validate_time,
)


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
        has_left = any((data.get(k) or '').strip() for k in ('despatch_date', 'despatch_time'))
        for part in ('reporting', 'despatch') if has_left else ('reporting',):
            date = (data.get(f'{part}_date') or '').strip()
            time = normalise_time(data.get(f'{part}_time'))
            for ok, msg in (validate_date(date), validate_time(time)):
                if not ok:
                    return f"{part.capitalize()}: {msg}", visit
            visit[f'{part}_date'] = datetime.strptime(date, '%d-%m-%Y').strftime('%d-%m-%Y')
            visit[f'{part}_time'] = datetime.strptime(time, '%H:%M').strftime('%H:%M')
        if has_left:
            visit['stay_duration'] = calculate_stay_duration(
                visit['reporting_date'], visit['reporting_time'],
                visit['despatch_date'], visit['despatch_time'])
            if visit['stay_duration'] == 'Invalid dates':
                return "Despatch date/time must be after reporting date/time.", visit
        return '', visit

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
        if problem:
            return False, problem
        self.db.create_visit({**visit, 'created_by': user_id})
        self.db.add_audit_log(user_id, username, 'ADD_VISIT',
                              f"Added visit for soldier_id={data.get('soldier_id')}")
        return True, "Visit recorded successfully."

    def update_visit(self, visit_id: int, data: dict,
                     user_id: int | None = None, username: str = '') -> tuple[bool, str]:
        problem, visit = self._clean_visit(data)
        if problem:
            return False, problem
        self.db.update_visit(visit_id, visit)
        self.db.add_audit_log(user_id, username, 'UPDATE_VISIT',
                              f"Updated visit_id={visit_id}")
        return True, "Visit updated."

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
