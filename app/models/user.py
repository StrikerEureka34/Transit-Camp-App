"""
User data model.
"""
from dataclasses import dataclass
from typing import Optional


@dataclass
class User:
    id: Optional[int] = None
    username: str = ''
    password_hash: str = ''
    role: str = 'operator'
    is_active: int = 1
    created_at: str = ''
    last_login: Optional[str] = None

    @classmethod
    def from_dict(cls, d: dict) -> 'User':
        return cls(**{k: v for k, v in d.items() if k in cls.__dataclass_fields__})
