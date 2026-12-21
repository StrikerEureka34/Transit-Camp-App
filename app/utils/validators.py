"""
Input validation helpers.
"""
import re
from datetime import datetime


def normalise_army_no(value: str) -> str:
    """Form used to compare army numbers: '12345-67a' and '1234567 A' are the same."""
    return re.sub(r'[\s\-/]', '', value or '').upper()


def normalise_time(value: str) -> str:
    """Accept 24-hour time typed without the colon: 0800 -> 08:00."""
    value = (value or '').strip()
    return f"{value[:2]}:{value[2:]}" if re.fullmatch(r'\d{4}', value) else value


def normalise_date(value: str) -> str:
    """Accept dates typed without dashes: 21/12/26, 21.12.2026 or 211226 -> 21-12-2026."""
    value = (value or '').strip()
    m = (re.fullmatch(r'(\d{1,2})[-/. ](\d{1,2})[-/. ](\d{4}|\d{2})', value)
         or re.fullmatch(r'(\d{2})(\d{2})(\d{4}|\d{2})', value))
    if not m:
        return value
    day, month, year = m.groups()
    return f"{day:0>2}-{month:0>2}-{year if len(year) == 4 else '20' + year}"


def validate_army_no(value: str):
    if not value or not value.strip():
        return False, "Army No is required"
    if len(value.strip()) < 2:
        return False, "Army No is too short"
    return True, ""


def validate_name(value: str):
    if not value or not value.strip():
        return False, "Name is required"
    if len(value.strip()) < 2:
        return False, "Name is too short"
    if not re.match(r'^[a-zA-Z\s.\-\']+$', value.strip()):
        return False, "Name contains invalid characters"
    return True, ""


def validate_mobile(value: str):
    if not value or not value.strip():
        return True, ""      # optional: can be added later
    cleaned = re.sub(r'[\s\-+]', '', value.strip())
    if not cleaned.isdigit():
        return False, "Mobile No must contain only digits"
    if len(cleaned) < 10 or len(cleaned) > 13:
        return False, "Mobile No must be 10-13 digits"
    return True, ""


def validate_date(value: str):
    if not value or not value.strip():
        return False, "Date is required"
    try:
        datetime.strptime(value.strip(), '%d-%m-%Y')
        return True, ""
    except ValueError:
        return False, "Date must be in DD-MM-YYYY format"


def validate_time(value: str):
    if not value or not value.strip():
        return False, "Time is required"
    try:
        datetime.strptime(value.strip(), '%H:%M')
        return True, ""
    except ValueError:
        return False, "Time must be in HH:MM format (24-hr)"


def validate_required(value: str, field_name: str):
    if not value or not value.strip():
        return False, f"{field_name} is required"
    return True, ""
