"""
General-purpose utility functions.
"""
import os
import sys
from datetime import datetime

from app.utils.validators import normalise_time


def get_timestamp() -> str:
    return datetime.now().strftime('%Y-%m-%d %H:%M:%S')


def get_date_str() -> str:
    return datetime.now().strftime('%d-%m-%Y')


def get_time_str() -> str:
    return datetime.now().strftime('%H:%M')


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


def resource_path(relative_path: str) -> str:
    """Resolve a resource path for both dev and packaged (PyInstaller) modes."""
    if getattr(sys, 'frozen', False):
        base = getattr(sys, '_MEIPASS', os.path.dirname(sys.executable))
    else:
        base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, relative_path)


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
