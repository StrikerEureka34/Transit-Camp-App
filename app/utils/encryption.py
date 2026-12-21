"""
Encryption utilities for data-at-rest protection and password hashing.
"""
import os
import hashlib
import secrets
import sqlite3
from contextlib import closing

from cryptography.fernet import Fernet, InvalidToken

from app.config import DB_PATH, KEY_FILE


class KeyFileError(RuntimeError):
    """The key file is missing or does not belong to this database."""


def hide_file(path: str):
    """Set the Windows 'hidden' attribute."""
    try:
        import ctypes
        ctypes.windll.kernel32.SetFileAttributesW(path, 0x02)
    except Exception:
        pass


def key_matches_database(key_path: str, db_path: str) -> bool:
    """True if the key opens the newest soldier record (or there are none to open)."""
    if not os.path.exists(db_path):
        return True
    with closing(sqlite3.connect(db_path)) as conn:
        try:
            row = conn.execute('SELECT army_no FROM soldiers ORDER BY id DESC LIMIT 1').fetchone()
        except sqlite3.OperationalError:   # brand-new database, no tables yet
            return True
    if row is None:
        return True
    try:
        with open(key_path, 'rb') as f:
            Fernet(f.read()).decrypt(row[0].encode('utf-8'))
        return True
    except (OSError, ValueError, InvalidToken):
        return False


class EncryptionManager:
    """Singleton that manages field-level encryption and password hashing."""

    _instance = None
    _fernet = None

    @classmethod
    def get_instance(cls):
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def __init__(self):
        self._load_or_create_key()

    # ── Key Management ────────────────────────────────────────────────────

    def _load_or_create_key(self):
        # Never make a new key for existing records: they would become unreadable
        if not key_matches_database(KEY_FILE, DB_PATH):
            raise KeyFileError(
                "The encryption key (data\\.keyfile) is missing or belongs to another "
                "copy of the app, so the soldier records cannot be opened.\n\n"
                "No data has been changed. Copy .keyfile back into the data folder from "
                "the original computer, or from inside your latest backup ZIP. "
                "It is a hidden file.")
        if os.path.exists(KEY_FILE):
            with open(KEY_FILE, 'rb') as f:
                key = f.read()
        else:
            key = Fernet.generate_key()
            with open(KEY_FILE, 'wb') as f:
                f.write(key)
            hide_file(KEY_FILE)
        self._fernet = Fernet(key)

    # ── Symmetric Encryption ──────────────────────────────────────────────

    def encrypt(self, plaintext: str) -> str:
        """Encrypt a string value. Returns base64 ciphertext."""
        if not plaintext:
            return plaintext
        return self._fernet.encrypt(plaintext.encode('utf-8')).decode('utf-8')

    def decrypt(self, ciphertext: str) -> str:
        """Decrypt a ciphertext string. Returns plaintext."""
        if not ciphertext:
            return ciphertext
        try:
            return self._fernet.decrypt(ciphertext.encode('utf-8')).decode('utf-8')
        except Exception:
            return ciphertext  # return as-is if decryption fails (legacy data)

    # ── Password Hashing ──────────────────────────────────────────────────

    @staticmethod
    def hash_password(password: str) -> str:
        """Hash a password with PBKDF2-SHA256 + random salt."""
        salt = secrets.token_hex(32)
        dk = hashlib.pbkdf2_hmac('sha256', password.encode('utf-8'),
                                 salt.encode('utf-8'), 260_000)
        return f"{salt}:{dk.hex()}"

    @staticmethod
    def verify_password(password: str, stored_hash: str) -> bool:
        """Verify a password against a stored hash."""
        try:
            salt, expected = stored_hash.split(':', 1)
            dk = hashlib.pbkdf2_hmac('sha256', password.encode('utf-8'),
                                     salt.encode('utf-8'), 260_000)
            return secrets.compare_digest(dk.hex(), expected)
        except Exception:
            return False
