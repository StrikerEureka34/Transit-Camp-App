"""
General-purpose utility functions.
"""
import os
import sys
from datetime import date, datetime

from app.utils.validators import normalise_time


def get_timestamp() -> str:
    return datetime.now().strftime('%Y-%m-%d %H:%M:%S')


def get_date_str() -> str:
    return datetime.now().strftime('%d-%m-%Y')


def get_time_str() -> str:
    return datetime.now().strftime('%H:%M')


def parse_date(value: str) -> date | None:
    """DD-MM-YYYY to a date, or None if it is blank or unreadable."""
    try:
        return datetime.strptime((value or '').strip(), '%d-%m-%Y').date()
    except ValueError:
        return None


def short_date(value: str) -> str:
    """21-12-2026 -> '21 Dec', with the year only when it is not this year."""
    d = parse_date(value)
    if not d:
        return value or ''
    return d.strftime('%d %b' if d.year == date.today().year else '%d %b %Y')


def days_between(start: str, end: str = '') -> int | None:
    """Whole calendar days from start to end (or to today)."""
    a, b = parse_date(start), parse_date(end) if end else date.today()
    return (b - a).days if a and b else None


def calculate_stay_duration(reporting_date, reporting_time, despatch_date, despatch_time) -> str:
    """Calculate human-readable stay duration between two date-times."""
    try:
        fmt = '%d-%m-%Y %H:%M'
        start = datetime.strptime(f"{reporting_date} {normalise_time(reporting_time)}", fmt)
        end = datetime.strptime(f"{despatch_date} {normalise_time(despatch_time)}", fmt)
        delta = end - start
        total_seconds = int(delta.total_seconds())
        if total_seconds < 0:
            return "Invalid dates"
        days = total_seconds // 86400
        hours = (total_seconds % 86400) // 3600
        if days == 0:
            return f"{hours} hr(s)"
        return f"{days} day(s), {hours} hr(s)"
    except Exception:
        return ""


def print_file(filepath: str) -> bool:
    """Open the Windows print window for a file. False if Windows cannot print it."""
    try:
        os.startfile(filepath, 'print')
        return True
    except (OSError, AttributeError):  # AttributeError: not on Windows
        return False


def open_file_external(filepath: str):
    """Open a file with the OS default application."""
    if sys.platform == 'win32':
        os.startfile(filepath)
    elif sys.platform == 'darwin':
        import subprocess
        subprocess.Popen(['open', filepath])
    else:
        import subprocess
        subprocess.Popen(['xdg-open', filepath])
