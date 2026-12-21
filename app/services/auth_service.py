"""
Authentication & authorisation service.
"""
from app.database.db_manager import DatabaseManager
from app.utils.encryption import EncryptionManager
from app.config import DEFAULT_ADMIN_USER, DEFAULT_ADMIN_PASS

ADMIN_ONLY = "Only an admin can do this."


class AuthService:
    """Handles user login, creation, and role checks."""

    def __init__(self):
        self.db = DatabaseManager.get_instance()
        self.enc = EncryptionManager.get_instance()
        self._current_user: dict | None = None
        self.must_change_password = False
        self._ensure_default_admin()

    # ── Bootstrap ─────────────────────────────────────────────────────────

    def _ensure_default_admin(self):
        """Create default admin if no users exist yet."""
        if not self.db.get_all_users():
            pw_hash = self.enc.hash_password(DEFAULT_ADMIN_PASS)
            self.db.create_user(DEFAULT_ADMIN_USER, pw_hash, role='admin')

    # ── Login / Logout ────────────────────────────────────────────────────

    def login(self, username: str, password: str) -> tuple[bool, str]:
        user = self.db.get_user(username)
        if user is None:
            return False, "Invalid username or password."
        if not self.enc.verify_password(password, user['password_hash']):
            return False, "Invalid username or password."
        self.db.update_user_login(user['id'])
        self._current_user = user
        self.must_change_password = password == DEFAULT_ADMIN_PASS
        self.db.add_audit_log(user['id'], username, 'LOGIN', 'User logged in')
        return True, "Login successful."

    def first_start(self) -> bool:
        """True if nobody has chosen a password yet. Logs the admin in, so that they can."""
        user = self.db.get_user(DEFAULT_ADMIN_USER)
        return bool(user and self.enc.verify_password(DEFAULT_ADMIN_PASS, user['password_hash'])
                    and self.login(DEFAULT_ADMIN_USER, DEFAULT_ADMIN_PASS)[0])

    def logout(self):
        if self._current_user:
            self.db.add_audit_log(
                self._current_user['id'],
                self._current_user['username'],
                'LOGOUT', 'User logged out',
            )
        self._current_user = None

    # ── Current User ──────────────────────────────────────────────────────

    @property
    def current_user(self) -> dict | None:
        return self._current_user

    @property
    def is_admin(self) -> bool:
        return self._current_user is not None and self._current_user.get('role') == 'admin'

    @property
    def user_id(self) -> int | None:
        return self._current_user['id'] if self._current_user else None

    @property
    def username(self) -> str:
        return self._current_user['username'] if self._current_user else ''

    # ── User Management ───────────────────────────────────────────────────

    @staticmethod
    def _password_problem(password: str) -> str:
        if len(password) < 6:
            return "Password must be at least 6 characters."
        if password == DEFAULT_ADMIN_PASS:
            return "Please choose a password other than the default one."
        return ''

    def create_user(self, username: str, password: str, role: str = 'operator') -> tuple[bool, str]:
        if not self.is_admin:
            return False, ADMIN_ONLY
        if not username or not password:
            return False, "Username and password are required."
        problem = self._password_problem(password)
        if problem:
            return False, problem
        existing = self.db.get_user(username)
        if existing:
            return False, f"User '{username}' already exists."
        pw_hash = self.enc.hash_password(password)
        try:
            self.db.create_user(username, pw_hash, role)
            self.db.add_audit_log(self.user_id, self.username,
                                  'CREATE_USER', f"Created user: {username} ({role})")
            return True, f"User '{username}' created successfully."
        except Exception as e:
            return False, str(e)

    def change_password(self, user_id: int, new_password: str) -> tuple[bool, str]:
        own = self._current_user is not None and user_id == self.user_id
        if not (self.is_admin or own):
            return False, ADMIN_ONLY
        problem = self._password_problem(new_password)
        if problem:
            return False, problem
        pw_hash = self.enc.hash_password(new_password)
        self.db.update_user_password(user_id, pw_hash)
        self.db.add_audit_log(self.user_id, self.username,
                              'CHANGE_PASSWORD', f"Changed password for user_id={user_id}")
        if own:
            self.must_change_password = False
        return True, "Password changed successfully."

    def toggle_user(self, user_id: int, active: bool) -> tuple[bool, str]:
        if not self.is_admin:
            return False, ADMIN_ONLY
        # The logged-in admin always stays active, so there is always at least one
        if user_id == self.user_id:
            return False, "You cannot disable your own account."
        self.db.toggle_user_active(user_id, active)
        action = 'ENABLE_USER' if active else 'DISABLE_USER'
        self.db.add_audit_log(self.user_id, self.username, action, f"user_id={user_id}")
        return True, "User updated."

    def get_all_users(self) -> list[dict]:
        return self.db.get_all_users()
