"""
Entry point for the Military Transit Camp Management System.
"""
import sys
import os

# Ensure the project root is on sys.path
_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _root not in sys.path:
    sys.path.insert(0, _root)

import customtkinter as ctk

# ── Theme ─────────────────────────────────────────────────────────────────────
ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("green")


def main():
    from app.ui.app_window import AppWindow
    from app.utils.encryption import KeyFileError

    try:
        app = AppWindow()
    except KeyFileError as e:
        from tkinter import messagebox
        messagebox.showerror("Cannot open the records", str(e))
        sys.exit(1)

    # Centre window on screen
    app.update_idletasks()
    sw = app.winfo_screenwidth()
    sh = app.winfo_screenheight()
    w = app.winfo_width()
    h = app.winfo_height()
    x = (sw - w) // 2
    y = (sh - h) // 2
    app.geometry(f"+{x}+{y}")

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
