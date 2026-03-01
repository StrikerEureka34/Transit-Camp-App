"""
Soldier data model (plain data class).
"""
from dataclasses import dataclass, field
from typing import Optional, List


@dataclass
class Soldier:
    id: Optional[int] = None
    system_id: str = ''
    army_no: str = ''
    rank: str = ''
    name: str = ''
    fmn: str = ''
    identity_card_no: str = ''
    mobile_no: str = ''
    qr_code_path: str = ''
    created_at: str = ''
    updated_at: str = ''
    created_by: Optional[int] = None

    @classmethod
    def from_dict(cls, d: dict) -> 'Soldier':
        return cls(**{k: v for k, v in d.items() if k in cls.__dataclass_fields__})

    def to_dict(self) -> dict:
        from dataclasses import asdict
        return asdict(self)


@dataclass
class Visit:
    id: Optional[int] = None
    soldier_id: Optional[int] = None
    reporting_date: str = ''
    reporting_time: str = ''
    despatch_date: str = ''
    despatch_time: str = ''
    stay_duration: str = ''
    mode_of_dispatch: str = ''
    bed_no: str = ''
    remark: str = ''
    created_at: str = ''
    created_by: Optional[int] = None

    @classmethod
    def from_dict(cls, d: dict) -> 'Visit':
        return cls(**{k: v for k, v in d.items() if k in cls.__dataclass_fields__})

    def to_dict(self) -> dict:
        from dataclasses import asdict
        return asdict(self)
