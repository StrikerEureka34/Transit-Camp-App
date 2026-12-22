"""
Central database manager: singleton, thread-safe, with field-level encryption.
"""
import sqlite3
import threading
from datetime import datetime

from app.config import DB_PATH
from app.database.schema import SCHEMA_SQL
from app.utils.encryption import EncryptionManager
from app.utils.helpers import get_timestamp
from app.utils.validators import normalise_army_no


class DatabaseManager:
    """Thread-safe SQLite manager with transparent field encryption."""

    _instance = None
    _lock = threading.Lock()

    # Fields that are encrypted at rest
    ENCRYPTED_FIELDS = frozenset({'army_no', 'name', 'identity_card_no', 'mobile_no', 'check_note'})
    # Columns added after the first version, by the version that needs them
    NEW_COLUMNS = {'soldiers': ('unit', 'check_note'),
                   'visits': ('expected_date', 'direction', 'move_type', 'came_by',
                              'entered_arrival', 'entered_departure')}
    VISIT_COLUMNS = ('reporting_date', 'reporting_time', 'despatch_date', 'despatch_time', 'stay_duration',
                     'mode_of_dispatch', 'bed_no', 'remark', 'expected_date', 'direction', 'move_type',
                     'came_by', 'entered_arrival', 'entered_departure')
    BOOKING_COLUMNS = ('reporting_date', 'expected_date', 'direction', 'came_by', 'move_type', 'remark')
    # Sorts visits by when they arrived. Dates are stored as DD-MM-YYYY, which does not sort as text
    DAY = "substr(reporting_date, 7, 4) || substr(reporting_date, 4, 2) || substr(reporting_date, 1, 2)"
    ARRIVED = DAY + " || reporting_time"

    @classmethod
    def get_instance(cls):
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = cls()
        return cls._instance

    def __init__(self):
        self.db_path = DB_PATH
        self._conn = None
        self._enc = EncryptionManager.get_instance()
        self._init_db()

    # ── Connection ────────────────────────────────────────────────────────

    def _get_conn(self) -> sqlite3.Connection:
        if self._conn is None:
            self._conn = sqlite3.connect(self.db_path, check_same_thread=False)
            self._conn.row_factory = sqlite3.Row
            self._conn.execute("PRAGMA journal_mode=WAL")
            self._conn.execute("PRAGMA foreign_keys=ON")
        return self._conn

    def _init_db(self):
        conn = self._get_conn()
        conn.executescript(SCHEMA_SQL)
        conn.commit()
        missing = {table: [c for c in columns if c not in {r['name'] for r in conn.execute(f"PRAGMA table_info({table})")}]
                   for table, columns in self.NEW_COLUMNS.items()}
        if not any(missing.values()):
            return
        from app.database.backup import create_backup      # records from an older version
        try:
            create_backup()
        except (OSError, ValueError):
            pass    # adding empty columns changes no records, so carry on
        with conn:      # all or nothing: the unit must move exactly once
            conn.execute("BEGIN")
            for table, columns in missing.items():
                for column in columns:
                    conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} TEXT")
            if 'unit' in missing['soldiers']:       # the one old box was mostly used for the unit
                conn.execute("UPDATE soldiers SET unit = fmn, fmn = ''")

    def close(self):
        if self._conn:
            self._conn.close()
            self._conn = None

    # ── Encryption helpers ────────────────────────────────────────────────

    def _encrypt_dict(self, data: dict) -> dict:
        out = data.copy()
        for f in self.ENCRYPTED_FIELDS:
            if f in out and out[f]:
                out[f] = self._enc.encrypt(str(out[f]))
        return out

    def _decrypt_row(self, row) -> dict | None:
        if row is None:
            return None
        d = dict(row)
        for f in self.ENCRYPTED_FIELDS:
            if f in d and d[f]:
                d[f] = self._enc.decrypt(d[f])
        return d

    # ══════════════════════════════════════════════════════════════════════
    #  USER OPERATIONS
    # ══════════════════════════════════════════════════════════════════════

    def create_user(self, username: str, password_hash: str, role: str = 'operator'):
        with self._lock:
            self._get_conn().execute(
                "INSERT INTO users (username, password_hash, role, created_at) VALUES (?,?,?,?)",
                (username, password_hash, role, get_timestamp()),
            )
            self._get_conn().commit()

    def get_user(self, username: str) -> dict | None:
        row = self._get_conn().execute(
            "SELECT * FROM users WHERE username=? AND is_active=1", (username,)
        ).fetchone()
        return dict(row) if row else None

    def get_all_users(self) -> list[dict]:
        rows = self._get_conn().execute(
            "SELECT id, username, role, is_active, created_at, last_login FROM users"
        ).fetchall()
        return [dict(r) for r in rows]

    def update_user_login(self, user_id: int):
        with self._lock:
            self._get_conn().execute(
                "UPDATE users SET last_login=? WHERE id=?", (get_timestamp(), user_id)
            )
            self._get_conn().commit()

    def update_user_password(self, user_id: int, new_hash: str):
        with self._lock:
            self._get_conn().execute(
                "UPDATE users SET password_hash=? WHERE id=?", (new_hash, user_id)
            )
            self._get_conn().commit()

    def toggle_user_active(self, user_id: int, active: bool):
        with self._lock:
            self._get_conn().execute(
                "UPDATE users SET is_active=? WHERE id=?", (int(active), user_id)
            )
            self._get_conn().commit()

    # ══════════════════════════════════════════════════════════════════════
    #  SOLDIER OPERATIONS
    # ══════════════════════════════════════════════════════════════════════

    def _generate_system_id(self) -> str:
        prefix = f"TC-{datetime.now().strftime('%Y%m')}"
        row = self._get_conn().execute(
            "SELECT system_id FROM soldiers WHERE system_id LIKE ? ORDER BY id DESC LIMIT 1",
            (f"{prefix}%",),
        ).fetchone()
        if row:
            try:
                last_num = int(row['system_id'].rsplit('-', 1)[-1])
            except ValueError:
                last_num = 0
            new_num = last_num + 1
        else:
            new_num = 1
        return f"{prefix}-{new_num:05d}"

    def create_soldier(self, data: dict, first_visit: dict) -> str:
        """Create a soldier and their first visit together, or neither.
        Returns the generated system_id."""
        with self._lock, self._get_conn() as conn:   # commits, or rolls back on error
            system_id = self._generate_system_id()
            enc = self._encrypt_dict(data)
            cur = conn.execute(
                """INSERT INTO soldiers
                   (system_id, army_no, rank, name, fmn, unit, identity_card_no,
                    mobile_no, qr_code_path, created_at, updated_at, created_by)
                   VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
                (
                    system_id,
                    enc.get('army_no', ''),
                    enc.get('rank', ''),
                    enc.get('name', ''),
                    enc.get('fmn', ''),
                    enc.get('unit', ''),
                    enc.get('identity_card_no', ''),
                    enc.get('mobile_no', ''),
                    '',
                    get_timestamp(),
                    get_timestamp(),
                    data.get('created_by'),
                ),
            )
            self._insert_visit(conn, {**first_visit, 'soldier_id': cur.lastrowid})
            return system_id

    def find_by_army_no(self, army_no: str) -> dict | None:
        """Oldest soldier with this army number, ignoring case, spaces and dashes."""
        # ponytail: decrypts every army number; add an indexed hash column past ~10,000 soldiers
        wanted = normalise_army_no(army_no)
        for row in self._get_conn().execute("SELECT id, army_no FROM soldiers ORDER BY id"):
            if normalise_army_no(self._enc.decrypt(row['army_no'])) == wanted:
                return self.get_soldier_by_id(row['id'])
        return None

    def update_soldier_qr_path(self, system_id: str, qr_path: str):
        with self._lock:
            self._get_conn().execute(
                "UPDATE soldiers SET qr_code_path=?, updated_at=? WHERE system_id=?",
                (qr_path, get_timestamp(), system_id),
            )
            self._get_conn().commit()

    def get_soldier_by_system_id(self, system_id: str) -> dict | None:
        row = self._get_conn().execute(
            "SELECT * FROM soldiers WHERE system_id=?", (system_id,)
        ).fetchone()
        return self._decrypt_row(row)

    def get_soldier_by_id(self, soldier_id: int) -> dict | None:
        row = self._get_conn().execute(
            "SELECT * FROM soldiers WHERE id=?", (soldier_id,)
        ).fetchone()
        return self._decrypt_row(row)

    def update_soldier(self, soldier_id: int, data: dict):
        with self._lock:
            enc = self._encrypt_dict(data)
            parts, vals = [], []
            for col in ('army_no', 'rank', 'name', 'fmn', 'unit', 'identity_card_no', 'mobile_no', 'check_note'):
                if col in enc:
                    parts.append(f"{col}=?")
                    vals.append(enc[col])
            parts.append("updated_at=?")
            vals.append(get_timestamp())
            vals.append(soldier_id)
            self._get_conn().execute(
                f"UPDATE soldiers SET {','.join(parts)} WHERE id=?", vals
            )
            self._get_conn().commit()

    def get_all_soldiers(self) -> list[dict]:
        rows = self._get_conn().execute(
            "SELECT * FROM soldiers ORDER BY id DESC"
        ).fetchall()
        return [self._decrypt_row(r) for r in rows]

    def search_soldiers(self, query: str) -> list[dict]:
        """Soldiers matching the text in any main field, newest first. No text means everyone."""
        q = query.lower().strip()
        number = normalise_army_no(query)
        return [s for s in self.get_all_soldiers()
                if any(q in (s[f] or '').lower() for f in ('army_no', 'name', 'system_id', 'rank', 'unit', 'fmn', 'mobile_no'))
                or number and number in normalise_army_no(s['army_no'])]

    # ══════════════════════════════════════════════════════════════════════
    #  VISIT OPERATIONS
    # ══════════════════════════════════════════════════════════════════════

    def create_visit(self, data: dict) -> int:
        with self._lock, self._get_conn() as conn:
            return self._insert_visit(conn, data)

    @classmethod
    def _insert_visit(cls, conn, data: dict) -> int:
        cols = cls.VISIT_COLUMNS
        return conn.execute(
            f"""INSERT INTO visits (soldier_id, {', '.join(cols)}, created_at, created_by)
                VALUES ({', '.join('?' * (len(cols) + 3))})""",
            (data['soldier_id'], *(data.get(c, '') for c in cols),
             get_timestamp(), data.get('created_by')),
        ).lastrowid

    def get_visits_for_soldier(self, soldier_id: int) -> list[dict]:
        rows = self._get_conn().execute(
            f"SELECT * FROM visits WHERE soldier_id=? ORDER BY {self.ARRIVED} DESC, id DESC", (soldier_id,)
        ).fetchall()
        return [dict(r) for r in rows]

    def get_visit(self, visit_id: int) -> dict | None:
        row = self._get_conn().execute("SELECT * FROM visits WHERE id=?", (visit_id,)).fetchone()
        return dict(row) if row else None

    def visits_with_soldiers(self, keep=lambda visit: True) -> list[dict]:
        """Visits joined to their soldier, oldest first. Only the kept ones are decrypted."""
        # ponytail: reads every visit; store ISO dates and filter in SQL past ~100,000 visits
        rows = self._get_conn().execute(
            f"""SELECT v.*, s.system_id, s.army_no, s.rank, s.name, s.fmn, s.unit, s.check_note
               FROM visits v JOIN soldiers s ON s.id = v.soldier_id ORDER BY {self.ARRIVED}, v.id""")
        return [self._decrypt_row(r) for r in rows if keep(r)]

    def update_visit(self, visit_id: int, data: dict):
        with self._lock:
            parts, vals = [], []
            for col in self.VISIT_COLUMNS:
                if col in data:
                    parts.append(f"{col}=?")
                    vals.append(data[col])
            if not parts:
                return
            vals.append(visit_id)
            self._get_conn().execute(
                f"UPDATE visits SET {','.join(parts)} WHERE id=?", vals
            )
            self._get_conn().commit()

    def delete_visit(self, visit_id: int):
        with self._lock, self._get_conn() as conn:
            conn.execute("DELETE FROM visits WHERE id=?", (visit_id,))

    def delete_soldier(self, soldier_id: int):
        with self._lock, self._get_conn() as conn:
            conn.execute("DELETE FROM bookings WHERE soldier_id=?", (soldier_id,))
            conn.execute("DELETE FROM soldiers WHERE id=?", (soldier_id,))

    def get_last_visits(self) -> list[dict]:
        """The latest visit of every soldier, by when they arrived."""
        rows = self._get_conn().execute(
            f"""SELECT * FROM visits v WHERE id = (SELECT id FROM visits WHERE soldier_id = v.soldier_id
                                                  ORDER BY {self.ARRIVED} DESC, id DESC LIMIT 1)""")
        return [dict(r) for r in rows]

    # ══════════════════════════════════════════════════════════════════════
    #  BOOKINGS
    # ══════════════════════════════════════════════════════════════════════

    def create_booking(self, data: dict) -> int:
        cols = self.BOOKING_COLUMNS
        with self._lock, self._get_conn() as conn:
            return conn.execute(
                f"""INSERT INTO bookings (soldier_id, {', '.join(cols)}, created_at, created_by)
                    VALUES ({', '.join('?' * (len(cols) + 3))})""",
                (data['soldier_id'], *(data.get(c) or '' for c in cols), get_timestamp(), data.get('created_by')),
            ).lastrowid

    def get_booking(self, booking_id: int) -> dict | None:
        row = self._get_conn().execute("SELECT * FROM bookings WHERE id=?", (booking_id,)).fetchone()
        return dict(row) if row else None

    def update_booking(self, booking_id: int, data: dict):
        cols = [c for c in self.BOOKING_COLUMNS if c in data]
        with self._lock, self._get_conn() as conn:
            conn.execute(f"UPDATE bookings SET {', '.join(f'{c}=?' for c in cols)} WHERE id=?",
                         (*(data[c] for c in cols), booking_id))

    def delete_booking(self, booking_id: int):
        with self._lock, self._get_conn() as conn:
            conn.execute("DELETE FROM bookings WHERE id=?", (booking_id,))

    def bookings_with_soldiers(self, soldier_id: int | None = None) -> list[dict]:
        """Bookings joined to their soldier, soonest first."""
        rows = self._get_conn().execute(
            f"""SELECT b.*, s.system_id, s.army_no, s.rank, s.name, s.fmn, s.unit, s.check_note
                FROM bookings b JOIN soldiers s ON s.id = b.soldier_id
                WHERE ? IS NULL OR b.soldier_id = ? ORDER BY {self.DAY}, b.id""",
            (soldier_id, soldier_id))
        return [self._decrypt_row(r) for r in rows]

    # ══════════════════════════════════════════════════════════════════════
    #  SETTINGS
    # ══════════════════════════════════════════════════════════════════════

    def get_setting(self, key: str, default: str = '') -> str:
        row = self._get_conn().execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
        return row['value'] if row else default

    def set_setting(self, key: str, value):
        with self._lock, self._get_conn() as conn:
            conn.execute("INSERT OR REPLACE INTO settings (key, value) VALUES (?,?)", (key, str(value)))

    # ══════════════════════════════════════════════════════════════════════
    #  AUDIT LOG
    # ══════════════════════════════════════════════════════════════════════

    def add_audit_log(self, user_id: int | None, username: str, action: str, details: str = ""):
        with self._lock:
            self._get_conn().execute(
                "INSERT INTO audit_log (user_id, username, action, details, timestamp) VALUES (?,?,?,?,?)",
                (user_id, username, action, details, get_timestamp()),
            )
            self._get_conn().commit()

    def get_audit_logs(self, limit: int = 200) -> list[dict]:
        rows = self._get_conn().execute(
            "SELECT * FROM audit_log ORDER BY id DESC LIMIT ?", (limit,)
        ).fetchall()
        return [dict(r) for r in rows]
