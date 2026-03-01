"""
Soldier business-logic service.
"""
from app.database.db_manager import DatabaseManager
from app.services.qr_service import QRService
from app.utils.validators import (
    validate_army_no, validate_name, validate_mobile,
    validate_required, validate_date, validate_time,
)


class SoldierService:
    """Orchestrates soldier CRUD, visit recording, and QR generation."""

    def __init__(self):
        self.db = DatabaseManager.get_instance()
        self.qr = QRService()

    # ── Registration ──────────────────────────────────────────────────────

    def register_soldier(self, data: dict, user_id: int | None = None,
                         username: str = '') -> tuple[bool, str, str | None]:
        """Validate, persist and generate QR.  Returns (ok, message, system_id)."""
        # Validate required master fields
        for fn, validator in [
            ('army_no', validate_army_no),
            ('name', validate_name),
            ('mobile_no', validate_mobile),
        ]:
            ok, msg = validator(data.get(fn, ''))
            if not ok:
                return False, msg, None

        ok, msg = validate_required(data.get('rank', ''), 'Rank')
        if not ok:
            return False, msg, None

        # Validate first-visit fields
        ok, msg = validate_date(data.get('reporting_date', ''))
        if not ok:
            return False, msg, None
        ok, msg = validate_time(data.get('reporting_time', ''))
        if not ok:
            return False, msg, None

        # Create soldier master record
        data['created_by'] = user_id
        system_id = self.db.create_soldier(data)

        # Generate QR code
        soldier = self.db.get_soldier_by_system_id(system_id)
        qr_path = self.qr.generate_qr(system_id, soldier)
        self.db.update_soldier_qr_path(system_id, qr_path)

        # Create first visit record
        visit_data = {
            'soldier_id': soldier['id'],
            'reporting_date': data.get('reporting_date', ''),
            'reporting_time': data.get('reporting_time', ''),
            'despatch_date': data.get('despatch_date', ''),
            'despatch_time': data.get('despatch_time', ''),
            'stay_duration': data.get('stay_duration', ''),
            'mode_of_dispatch': data.get('mode_of_dispatch', ''),
            'bed_no': data.get('bed_no', ''),
            'remark': data.get('remark', ''),
            'created_by': user_id,
        }
        self.db.create_visit(visit_data)

        # Audit
        self.db.add_audit_log(user_id, username, 'REGISTER_SOLDIER',
                              f"Registered {system_id}")
        return True, f"Soldier registered successfully.\nSystem ID: {system_id}", system_id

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
                       user_id: int | None = None, username: str = ''):
        self.db.update_soldier(soldier_id, data)
        self.db.add_audit_log(user_id, username, 'UPDATE_SOLDIER',
                              f"Updated soldier_id={soldier_id}")

    def add_visit(self, data: dict, user_id: int | None = None,
                  username: str = '') -> tuple[bool, str]:
        ok, msg = validate_date(data.get('reporting_date', ''))
        if not ok:
            return False, msg
        ok, msg = validate_time(data.get('reporting_time', ''))
        if not ok:
            return False, msg
        data['created_by'] = user_id
        self.db.create_visit(data)
        self.db.add_audit_log(user_id, username, 'ADD_VISIT',
                              f"Added visit for soldier_id={data.get('soldier_id')}")
        return True, "Visit recorded successfully."

    def update_visit(self, visit_id: int, data: dict,
                     user_id: int | None = None, username: str = ''):
        self.db.update_visit(visit_id, data)
        self.db.add_audit_log(user_id, username, 'UPDATE_VISIT',
                              f"Updated visit_id={visit_id}")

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
