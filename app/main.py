"""
Entry point for the Military Transit Camp Management System.
"""
import ctypes
import os
import sqlite3
import sys
import traceback
from ctypes import wintypes
from datetime import datetime

# Ensure the project root is on sys.path
_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _root not in sys.path:
    sys.path.insert(0, _root)

import customtkinter as ctk

ctk.set_default_color_theme("green")


def already_open() -> bool:
    """Double-clicked twice? Bring the open window to the front instead of starting another."""
    if sys.platform != 'win32':
        return False
    from app.config import APP_NAME
    kernel, user = ctypes.WinDLL('kernel32', use_last_error=True), ctypes.windll.user32
    kernel.CreateMutexW(None, False, 'Local\\TransitCamp')      # Windows removes it when the app closes
    if ctypes.get_last_error() != 183:      # ERROR_ALREADY_EXISTS
        return False
    window = user.FindWindowW(None, APP_NAME)
    if window:
        if user.IsIconic(window):
            user.ShowWindow(window, 9)      # SW_RESTORE
        user.SetForegroundWindow(window)
    return True


def log_error(kind, error, trace):
    """Keep the details in a file: there is no console to read them from."""
    from app.config import APP_VERSION, LOG_FILE
    with open(LOG_FILE, 'a', encoding='utf-8') as f:
        f.write(f"{datetime.now():%Y-%m-%d %H:%M:%S}  version {APP_VERSION}\n"
                + ''.join(traceback.format_exception(kind, error, trace)) + '\n')


def why_not(error: Exception) -> tuple[str, str]:
    """(title, message) for a problem that stops the app from starting."""
    if isinstance(error, PermissionError):
        return "Cannot save here", (
            "The app keeps its records in its own folder, but Windows does not allow that here.\n\n"
            "Move the whole Transit Camp folder to the Desktop or Documents, then open it again.")
    if type(error).__name__ == 'KeyFileError':
        return "Cannot open the records", str(error)
    return "The app could not start", (
        f"{error}\n\nNo records were changed. The details are in data\\error_log.txt. "
        "Please send that file to whoever looks after the app.")


def restore_latest() -> str | None:
    """Bring back the newest backup that is in order. Returns when it was made."""
    from app.database import backup
    from app.database.db_manager import DatabaseManager
    from app.utils.encryption import EncryptionManager
    for b in backup.list_backups():
        try:
            backup.restore_backup(b['path'])
        except (ValueError, OSError, sqlite3.Error):
            continue
        DatabaseManager._instance = EncryptionManager._instance = None
        return b['date']
    return None


def open_window():
    """The main window. If the records are damaged, offers the latest backup first."""
    from app.ui.app_window import AppWindow
    try:
        return AppWindow()
    except sqlite3.OperationalError:
        raise                   # busy or no access: the records themselves may be fine
    except sqlite3.DatabaseError as e:
        log_error(type(e), e, e.__traceback__)
        import tkinter
        from tkinter import messagebox
        if tkinter._default_root:
            tkinter._default_root.destroy()     # the window that could not be filled
        if not messagebox.askyesno("The records are damaged", (
                "The records file cannot be read.\n\nBring back the latest backup? "
                "The damaged file is kept too, in the data folder.")):
            raise
        made = restore_latest()
        if not made:
            raise RuntimeError("There is no backup on this laptop that can be used.") from e
        messagebox.showinfo("Backup restored", f"The records are back as they were on {made}.")
        return AppWindow()


def screen_space() -> tuple[int, int]:
    """The screen without the task bar, in real dots. winfo_screenheight() is no use here:
    it leaves out the Windows zoom (125%, 200%), and get_window_scaling() already counts it."""
    area = wintypes.RECT()
    ctypes.windll.user32.SystemParametersInfoW(0x30, 0, ctypes.byref(area), 0)      # SPI_GETWORKAREA
    return area.right - area.left, area.bottom - area.top


def fit_small_screen(app):
    """Make everything a little smaller when the smallest window would not fit the screen."""
    from app.config import MIN_HEIGHT, MIN_WIDTH
    scale = ctk.ScalingTracker.get_window_scaling(app)
    width, height = screen_space()
    factor = min(width / (MIN_WIDTH * scale), (height - 32 * scale) / (MIN_HEIGHT * scale))     # 32: title bar
    if factor < 1:
        ctk.set_widget_scaling(max(factor, 0.6))
        ctk.set_window_scaling(max(factor, 0.6))


def main():
    try:
        from app.config import LOG_FILE
        open(LOG_FILE, 'a').close()         # fails here, and clearly, if the folder is read-only
        if '--check' in sys.argv:
            from app.self_check import run
            sys.exit(run())
        if already_open():
            return
        # Without this, run.bat shows Python's icon on the task bar
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID('TransitCamp')
        app = open_window()
    except Exception as e:
        if not isinstance(e, PermissionError):
            log_error(type(e), e, e.__traceback__)
        if '--check' not in sys.argv:
            from tkinter import messagebox
            messagebox.showerror(*why_not(e))
        sys.exit(1)

    def problem(*details):
        log_error(*details)
        app.notify("Something went wrong. Please try again. Details are in data\\error_log.txt.")

    app.report_callback_exception = problem
    fit_small_screen(app)
    app.after(100, lambda: app.state('zoomed'))
    app.protocol("WM_DELETE_WINDOW", lambda: _on_close(app))
    app.mainloop()


def _on_close(app):
    """Graceful shutdown."""
    try:
        from app.database.db_manager import DatabaseManager
        DatabaseManager.get_instance().close()
    except Exception:
        pass
    app.destroy()


if __name__ == '__main__':
    main()
