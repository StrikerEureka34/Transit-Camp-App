"""
Main window: menu along the top, one screen below it, and a message strip.
"""
import os
import re
import sqlite3
import sys
import tkinter
from datetime import date, datetime, timedelta

import customtkinter as ctk
from PIL import Image, ImageGrab, ImageTk

from app import config, demo
from app.config import APP_NAME, COLORS, FONT_FAMILY, MIN_HEIGHT, MIN_WIDTH, WINDOW_HEIGHT, WINDOW_WIDTH
from app.database import backup
from app.services.auth_service import AuthService
from app.services.soldier_service import SoldierService
from app.ui.admin_frame import AdminFrame
from app.ui.backup_frame import BackupFrame
from app.ui.coming_frame import ComingFrame
from app.ui.components.forms import EditVisit
from app.ui.components.styled_widgets import ModalDialog, MessageBox, make_button, make_entry, make_label, scan_key
from app.ui.in_camp_frame import InCampFrame
from app.ui.login_frame import LoginFrame, NewPasswordFrame
from app.ui.register_frame import RegisterFrame
from app.ui.report_frame import ReportFrame
from app.ui.search_frame import SearchFrame
from app.ui.soldier_detail_frame import SoldierDetailFrame
from app.ui.to_enter_frame import ToEnterFrame
from app.utils.helpers import open_file_external


class AppWindow(ctk.CTk):
    # CustomTkinter would hide the whole window for a moment to recolour its title bar
    _deactivate_windows_window_header_manipulation = True

    def __init__(self):
        super().__init__()
        self.title(APP_NAME)
        # Every size, for this window and all pop-ups. iconbitmap() is blurry with Windows zoom
        icon = Image.open(config.ICON_FILE)
        self._icons = [ImageTk.PhotoImage(icon.resize((n, n), Image.LANCZOS)) for n in (64, 48, 40, 32, 24, 20, 16)]
        self.iconphoto(True, *self._icons)
        self._iconbitmap_method_called = True       # or CustomTkinter puts its own icon here
        self.geometry(f"{WINDOW_WIDTH}x{WINDOW_HEIGHT}")
        self.minsize(MIN_WIDTH, MIN_HEIGHT)
        self.configure(fg_color=COLORS['page'])
        self.auth = AuthService()
        demo.first_start()      # a new laptop from the package: the camp's beds and four example people
        self._set_view(self.auth.db.get_setting('view', 'indoor'))
        self.frames: dict[str, ctk.CTkFrame] = {}
        self._current_frame: str | None = None
        self._switching = False
        self._nav_history: list[str] = []
        self._nav_buttons: dict[str, ctk.CTkButton] = {}
        self._notice = self._notice_job = self._daily_job = None
        self.bind('<F1>', lambda e: self.open_guide())
        self._show_login()

    # ── Login ─────────────────────────────────────────────────────────────

    def _show_login(self):
        self._clear_all()
        if self.auth.first_start():
            self._on_login_success()
            return
        self.frames['login'] = LoginFrame(self, self.auth, self._on_login_success)
        self.frames['login'].pack(fill='both', expand=True)

    def _on_login_success(self):
        self._clear_all()
        if self.auth.must_change_password:
            self.frames['new_password'] = NewPasswordFrame(self, self.auth, self._on_login_success)
            self.frames['new_password'].pack(fill='both', expand=True)
            return
        self._build_main_layout()
        # Plain Tk paints at once: it stays in front until every screen is laid out behind it
        cover = tkinter.Frame(self, bg=self._apply_appearance_mode(COLORS['page']))
        cover.place(x=0, y=0, relwidth=1, relheight=1)
        tkinter.Label(cover, text="Opening", font=(FONT_FAMILY, 16), bg=cover.cget('bg'),
                      fg=self._apply_appearance_mode(COLORS['quiet'])).place(relx=0.5, rely=0.45, anchor='center')
        self.show_frame('home')
        self._lay_out_the_rest()
        cover.destroy()
        self._checked_on = None
        self._daily_checks()

    def _logout(self):
        self.auth.logout()
        self._show_login()

    def restart_after_restore(self):
        """Forget everything loaded from the old database and ask for a new login.
        No logout is recorded: this user may not exist in the restored database."""
        from app.database.db_manager import DatabaseManager
        from app.utils.encryption import EncryptionManager
        DatabaseManager._instance = EncryptionManager._instance = None
        self.auth = AuthService()
        self._show_login()
        MessageBox(self, "Backup restored", "Please log in with a user from that backup.")

    # ── Once a day ────────────────────────────────────────────────────────

    def _daily_checks(self):
        """At login, and again when the date changes on a laptop that is never switched off."""
        self._daily_job = self.after(10 * 60 * 1000, self._daily_checks)
        if self._checked_on == date.today():
            return
        first, self._checked_on = self._checked_on is None, date.today()
        if not first and self._current_frame == 'home':
            self.refresh()              # days and due dates have moved on
        try:
            backup.daily_backup()
        except (OSError, ValueError, sqlite3.Error) as e:
            self.notify(f"Today's automatic backup was not made. {e}")
            return
        if first and self._clock_looks_wrong():
            self.notify(f"This laptop's clock says {datetime.now():%d %b %Y, %H:%M}. If that is wrong, please set it.",
                        ("Set the clock", lambda: open_file_external('ms-settings:dateandtime')), seconds=120)
            return
        if first and self.auth.is_admin and not self.auth.db.get_setting('buildings') and not self.auth.db.get_last_visits():
            self.notify("The beds are only an example. Please set your own.", ("Set the beds", self._show_beds), seconds=120)
            return
        days = self._days_since_copy()
        if self.auth.is_admin and days >= 7:
            self.notify(f"No backup has been copied off this laptop for {days} days.",
                        ("Copy now", self.frames['backup'].copy_to_cd), seconds=60)
        elif first and self.auth.is_admin and sum(u['role'] == 'admin' and u['is_active']
                                                  for u in self.auth.db.get_all_users()) < 2:
            self.notify("You are the only admin. Add another, in case your password is forgotten.",
                        ("Add an admin", self._show_users), seconds=60)

    def _show_users(self):
        self.show_frame('admin')
        self.frames['admin'].tabs.set("  Users  ")

    def forget_soldier(self):
        """Their record is gone: leave their page, and do not come back to it."""
        self._nav_history.clear()
        self._switch_to('home')

    def _show_beds(self):
        self.show_frame('admin')
        self.frames['admin'].tabs.set("  Beds  ")

    def _clock_looks_wrong(self) -> bool:
        """Every time in the app comes from this clock, and an offline laptop with an empty
        battery can start years back. So: earlier than the app itself, or than the last login."""
        logs = self.auth.db.get_audit_logs(2)[1:]       # the newest is this login
        known = [datetime.fromtimestamp(os.path.getmtime(config.__file__ if os.path.exists(config.__file__) else sys.executable))
                 - timedelta(days=1)]                   # a day, for time zones
        known += [datetime.fromisoformat(log['timestamp']) - timedelta(hours=1) for log in logs]
        return datetime.now() < max(known)

    def _days_since_copy(self) -> int:
        db, today = self.auth.db, date.today()
        last = db.get_setting('last_copy')
        if not last:
            db.set_setting('last_copy', today.isoformat())       # start counting now
            return 0
        return (today - date.fromisoformat(last)).days

    # ── Indoor and outdoor view ───────────────────────────────────────────

    def _set_view(self, view: str):
        self._view = view
        # CustomTkinter paints each of the hundreds of parts as soon as it has its new colour.
        # Without that, they all change together, and twice as fast.
        paint_now, tkinter.Misc.update_idletasks = tkinter.Misc.update_idletasks, lambda widget: None
        try:
            ctk.set_appearance_mode('dark' if view == 'outdoor' else 'light')   # see COLORS
        finally:
            tkinter.Misc.update_idletasks = paint_now

    def _switch_view(self):
        """Hundreds of parts change colour one by one, so a picture of the old view stays
        in front until the new one is complete."""
        cover = self._picture_of_window()
        self._set_view('indoor' if self._view == 'outdoor' else 'outdoor')
        self.auth.db.set_setting('view', self._view)
        self._bar_text(self._view_button, self._other_view())
        self.update()                       # paint everything behind the picture first
        cover.after(60, cover.destroy)

    def _picture_of_window(self) -> tkinter.Toplevel:
        x, y, width, height = self.winfo_rootx(), self.winfo_rooty(), self.winfo_width(), self.winfo_height()
        cover = tkinter.Toplevel(self)
        cover.withdraw()
        cover.overrideredirect(True)
        try:
            cover.picture = ImageTk.PhotoImage(ImageGrab.grab((x, y, x + width, y + height), all_screens=True), master=cover)
        except OSError:                     # no picture, for example while the screen is locked
            return cover
        tkinter.Label(cover, image=cover.picture, borderwidth=0, highlightthickness=0).pack()
        cover.geometry(f"{width}x{height}+{x}+{y}")
        cover.deiconify()
        cover.lift()
        cover.update()
        return cover

    def open_guide(self):
        try:
            open_file_external(config.GUIDE_FILE)
        except OSError:
            MessageBox(self, "Guide not found", "It should be next to the app, with the name User guide.pdf.")

    def _other_view(self) -> str:
        return "Indoor view" if self._view == 'outdoor' else "Outdoor view"

    # ── Layout ────────────────────────────────────────────────────────────

    def _build_main_layout(self):
        bar = ctk.CTkFrame(self, fg_color=COLORS['bar'], corner_radius=0, height=54)
        bar.pack(fill='x')
        bar.pack_propagate(False)
        make_label(bar, "Transit Camp", size=20, heading=True, color=COLORS['bar_text']).pack(side='left', padx=(20, 10))
        make_button(bar, "Scan", self.open_scan, main=True, width=64, height=34).pack(side='left', padx=(0, 10))
        make_button(bar, "Help", self.open_guide, width=66, height=34).pack(side='right', padx=(6, 20))
        self._bar_button(bar, "Log out", self._logout).pack(side='right')
        make_label(bar, self.auth.username, size=14, color=COLORS['bar_text']).pack(side='right', padx=(0, 6))

        self._view_button = self._bar_button(bar, self._other_view(), self._switch_view)
        self._view_button.pack(side='right')

        # The message strip's own room: it moves nothing and covers nothing when it comes and goes
        self._notice_room = ctk.CTkFrame(self, fg_color='transparent', corner_radius=0, height=48)
        self._notice_room.pack(side='bottom', fill='x')
        self._notice_room.pack_propagate(False)
        self._content = ctk.CTkFrame(self, fg_color='transparent')
        self._content.pack(fill='both', expand=True, padx=28, pady=(18, 0))

        screens = [('home', "In camp", InCampFrame), ('register', "Register", RegisterFrame),
                   ('to_enter', "To enter", ToEnterFrame), ('search', "Search", SearchFrame), ('report', "Daily report", ReportFrame)]
        if self.auth.is_admin:
            screens += [('admin', "Admin", AdminFrame), ('backup', "Backup", BackupFrame)]
        for name, title, frame in screens:
            self._nav_buttons[name] = self._bar_button(bar, title, lambda n=name: self.show_frame(n))
            self._nav_buttons[name].pack(side='left')
            self.frames[name] = frame(self._content, self)
        self.frames['detail'] = SoldierDetailFrame(self._content, self)
        self.frames['coming'] = ComingFrame(self._content, self)

    @classmethod
    def _bar_button(cls, bar, text, command):
        button = ctk.CTkButton(bar, command=command, font=ctk.CTkFont(FONT_FAMILY, 15), corner_radius=0, height=54,
                               fg_color=COLORS['bar'], hover_color=COLORS['bar_hover'], text_color=COLORS['bar_text'])
        cls._bar_text(button, text)
        return button

    @staticmethod
    def _bar_text(button, text):
        """Close together, so the whole menu fits a 1024-wide window."""
        button.configure(text=text, width=button.cget('font').measure(text) + 16)

    def _clear_all(self):
        self._hide_notice()
        if self._daily_job:
            self.after_cancel(self._daily_job)
            self._daily_job = None
        for w in self.winfo_children():
            w.destroy()
        self.frames.clear()
        self._nav_buttons.clear()
        self._nav_history.clear()
        self._current_frame = None

    # ── Moving between screens ────────────────────────────────────────────

    def _lay_out_the_rest(self):
        """Lay out every other screen once, out of sight behind this one. CustomTkinter paints
        a screen in pieces the first time it is shown, and never again at the same size."""
        here = self.frames[self._current_frame]
        rest = [f for f in self.frames.values() if f is not here]
        for frame in rest:
            frame.place(x=0, y=0, relwidth=1, relheight=1)
            frame.lower(here)
        self.update()
        for frame in rest:
            frame.place_forget()        # nothing to do for one opened meanwhile: it is packed

    def show_frame(self, name: str):
        if name not in self.frames or name == self._current_frame or self._switching:
            return
        if self._current_frame:
            self._nav_history.append(self._current_frame)
        self._switch_to(name)

    def go_back(self):
        if self._switching:         # Back waits for a screen change to finish, as other clicks do
            return
        self._switch_to(self._nav_history.pop() if self._nav_history else 'home')

    def _switch_to(self, name: str):
        """The new screen is filled in and drawn behind the one showing, then swapped in whole."""
        old, new = self.frames.get(self._current_frame), self.frames[name]
        self._current_frame = name
        if old is None:
            new.pack(fill='both', expand=True)
            self.refresh()
        else:
            new.place(x=0, y=0, relwidth=1, relheight=1)
            new.lower(old)
            self._switching = True
            try:
                self.refresh()
                self.update()
            finally:                    # swapped in even if it failed to fill in, so nothing is stuck
                self._switching = False
                old.pack_forget()
                new.place_forget()
                new.pack(fill='both', expand=True)
        if name in self._nav_buttons:       # a soldier's page keeps the menu item it was opened from
            for key, button in self._nav_buttons.items():
                here = key == name
                button.configure(fg_color=COLORS['page'] if here else COLORS['bar'],
                                 hover_color=COLORS['page'] if here else COLORS['bar_hover'],
                                 text_color=COLORS['ink'] if here else COLORS['bar_text'])

    def refresh(self):
        """Read the visible screen's records again."""
        self.frames[self._current_frame].refresh()
        self.update_to_enter_count()

    def update_to_enter_count(self):
        n = len(SoldierService().to_enter())
        self._bar_text(self._nav_buttons['to_enter'], f"To enter ({n})" if n else "To enter")

    def show_soldier_detail(self, system_id: str):
        """Open a soldier's page. Back returns to wherever this was opened from."""
        self.frames['detail'].system_id = system_id
        if self._current_frame == 'detail':
            self.refresh()
        self.show_frame('detail')

    def show_register(self, soldier: dict):
        """Register, filled in from their record: they have just arrived again."""
        self.frames['register'].open_record(soldier)
        self.show_frame('register')

    def open_soldier(self, soldier: dict) -> bool:
        """In camp: their page, and True. Not in camp: they have just arrived."""
        if SoldierService().open_visit(soldier['id']):
            self.show_soldier_detail(soldier['system_id'])
            return True
        self.show_register(soldier)
        return False

    def open_scan(self):
        ScanBox(self)

    def open_code(self, text: str) -> str:
        """Do the likely next step for a scan or typed text. Returns a problem, or ''."""
        soldier = SoldierService().find(text)
        if soldier:
            if self.open_soldier(soldier):
                self.notify(f"{soldier['rank']} {soldier['name']} is in camp, so this is their page.", seconds=5)
        elif 'TC-' in text.upper():
            return f"No record for {text.upper()}."
        elif re.search(r'\d', text):
            self.show_frame('register')
            self.frames['register'].clear(army_no=text)
        else:
            self.frames['search'].search(text)      # a name, most likely
            self.show_frame('search')
        return ''

    # ── Messages and departures ───────────────────────────────────────────

    def notify(self, text: str, *actions, seconds=15):
        """Strip at the bottom that needs no answer. actions: (text, command)."""
        self._hide_notice()
        self._notice = ctk.CTkFrame(self._notice_room, fg_color=COLORS['bar'], corner_radius=0)
        self._notice.place(x=0, y=0, relwidth=1, relheight=1)
        self._notice.pack_propagate(False)
        make_label(self._notice, text, color=COLORS['bar_text']).pack(side='left', padx=(28, 16))

        def run(command):
            self._hide_notice()
            command()

        for label, command in actions:
            button = self._bar_button(self._notice, label, lambda c=command: run(c))
            button.configure(font=ctk.CTkFont(FONT_FAMILY, 15, 'bold', underline=True), height=48)
            button.pack(side='left')
        self._bar_button(self._notice, "Close", self._hide_notice).pack(side='right', padx=(0, 18))
        self._notice_job = self.after(seconds * 1000, self._hide_notice)

    def _hide_notice(self):
        if self._notice_job:
            self.after_cancel(self._notice_job)
        if self._notice:
            self._notice.destroy()
        self._notice = self._notice_job = None

    def notify_arrival(self, soldier: dict, bed: str):
        self.notify(f"{soldier['rank']} {soldier['name']} is in camp." + (f" Bed: {bed}." if bed else ""))

    def mark_left(self, visit_id: int, who: str):
        """One click: they left now. The strip offers to undo it or add how they travelled."""
        svc, user = SoldierService(), (self.auth.user_id, self.auth.username)

        def undo():
            done, result = svc.undo_left(visit_id, *user)
            self.refresh()
            self.notify(f"{who} {result}." if done else result)

        def details():
            EditVisit(self, svc.db.get_visit(visit_id), who, self.refresh)

        ok, msg = svc.mark_left(visit_id, *user)
        self.refresh()
        if ok:
            self.notify(f"{who} {msg}.", ("Undo", undo), ("Change time or travel", details))
        else:
            self.notify(msg)


class ScanBox(ModalDialog):
    """Scan a label or type an Army No, from any screen. A full label opens by itself."""

    def __init__(self, ctrl):
        super().__init__(ctrl, "Scan")
        self.ctrl = ctrl
        make_label(self, "Scan a label or type an Army No", size=16, bold=True).pack(anchor='w', padx=28, pady=(22, 6))
        self.code = make_entry(self, width=320)
        self.code.pack(anchor='w', padx=28)
        self.code.bind('<KeyRelease>', self._on_key)
        self.problem = make_label(self, "", size=14, color=COLORS['red'])
        self.problem.pack(anchor='w', padx=28, pady=(4, 20))
        self._fit()
        self.code.focus_set()

    def _on_key(self, event):
        scan_key(self.code, event, self._open)

    def _open(self):
        if self.winfo_exists():
            problem = self.ctrl.open_code(self.code.get().strip())
            if problem:             # stays open, ready for the next scan
                self.problem.configure(text=problem)
                self.code.delete(0, 'end')
                return
            self._focus_after = None        # the screen it opened has the keyboard now
            self.destroy()
