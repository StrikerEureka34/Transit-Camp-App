"""
Encryption utilities for data-at-rest protection and password hashing.
"""
import os
import hashlib
import secrets

from cryptography.fernet import Fernet

from app.config import KEY_FILE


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
        if os.path.exists(KEY_FILE):
            with open(KEY_FILE, 'rb') as f:
                key = f.read()
        else:
            key = Fernet.generate_key()
            with open(KEY_FILE, 'wb') as f:
                f.write(key)
            # Hide the key file on Windows
            try:
                import ctypes
                ctypes.windll.kernel32.SetFileAttributesW(KEY_FILE, 0x02)
            except Exception:
                pass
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
