"""
Main window: menu along the top, one screen below it, and a message strip.
"""
import re

import customtkinter as ctk

from app.config import APP_NAME, COLORS, FONT_FAMILY, MIN_HEIGHT, MIN_WIDTH, WINDOW_HEIGHT, WINDOW_WIDTH
from app.services.auth_service import AuthService
from app.services.soldier_service import SoldierService
from app.ui.admin_frame import AdminFrame
from app.ui.arrival_frame import ArrivalFrame
from app.ui.backup_frame import BackupFrame
from app.ui.components.forms import EditVisit
from app.ui.components.styled_widgets import MessageBox, make_label
from app.ui.in_camp_frame import InCampFrame
from app.ui.login_frame import LoginFrame, NewPasswordFrame
from app.ui.register_frame import RegisterFrame
from app.ui.report_frame import ReportFrame
from app.ui.search_frame import SearchFrame
from app.ui.soldier_detail_frame import SoldierDetailFrame


class AppWindow(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title(APP_NAME)
        self.geometry(f"{WINDOW_WIDTH}x{WINDOW_HEIGHT}")
        self.minsize(MIN_WIDTH, MIN_HEIGHT)
        self.configure(fg_color=COLORS['page'])
        self.auth = AuthService()
        self._set_view(self.auth.db.get_setting('view', 'indoor'))
        self.frames: dict[str, ctk.CTkFrame] = {}
        self._current_frame: str | None = None
        self._nav_history: list[str] = []
        self._nav_buttons: dict[str, ctk.CTkButton] = {}
        self._notice = self._notice_job = None
        self._show_login()

    # ── Login ─────────────────────────────────────────────────────────────

    def _show_login(self):
        self._clear_all()
        self.frames['login'] = LoginFrame(self, self.auth, self._on_login_success)
        self.frames['login'].pack(fill='both', expand=True)

    def _on_login_success(self):
        self._clear_all()
        if self.auth.must_change_password:
            self.frames['new_password'] = NewPasswordFrame(self, self.auth, self._on_login_success)
            self.frames['new_password'].pack(fill='both', expand=True)
            return
        self._build_main_layout()
        self.show_frame('home')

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

    # ── Indoor and outdoor view ───────────────────────────────────────────

    def _set_view(self, view: str):
        self._view = view
        ctk.set_appearance_mode('dark' if view == 'outdoor' else 'light')   # see COLORS

    def _switch_view(self):
        self._set_view('indoor' if self._view == 'outdoor' else 'outdoor')
        self.auth.db.set_setting('view', self._view)
        self._view_button.configure(text=self._other_view())

    def _other_view(self) -> str:
        return "Indoor view" if self._view == 'outdoor' else "Outdoor view"

    # ── Layout ────────────────────────────────────────────────────────────

    def _build_main_layout(self):
        bar = ctk.CTkFrame(self, fg_color=COLORS['bar'], corner_radius=0, height=54)
        bar.pack(fill='x')
        bar.pack_propagate(False)
        make_label(bar, "Transit Camp", size=20, heading=True, color=COLORS['bar_text']).pack(side='left', padx=(28, 26))
        self._bar_button(bar, "Log out", self._logout).pack(side='right', padx=(0, 18))
        make_label(bar, self.auth.username, size=14, color=COLORS['bar_text']).pack(side='right', padx=(0, 6))

        self._view_button = self._bar_button(bar, self._other_view(), self._switch_view)
        self._view_button.pack(side='right', padx=(0, 10))

        self._content = ctk.CTkFrame(self, fg_color='transparent')
        self._content.pack(fill='both', expand=True, padx=28, pady=18)

        screens = [('home', "In camp", InCampFrame), ('register', "Register", RegisterFrame),
                   ('search', "Search", SearchFrame), ('report', "Daily report", ReportFrame)]
        if self.auth.is_admin:
            screens += [('admin', "Admin", AdminFrame), ('backup', "Backup", BackupFrame)]
        for name, title, frame in screens:
            self._nav_buttons[name] = self._bar_button(bar, title, lambda n=name: self.show_frame(n))
            self._nav_buttons[name].pack(side='left')
            self.frames[name] = frame(self._content, self)
        self.frames['arrival'] = ArrivalFrame(self._content, self)
        self.frames['detail'] = SoldierDetailFrame(self._content, self)

    @staticmethod
    def _bar_button(bar, text, command):
        font = ctk.CTkFont(FONT_FAMILY, 15)
        return ctk.CTkButton(bar, text=text, command=command, font=font, corner_radius=0, height=54,
                             width=font.measure(text) + 30, fg_color=COLORS['bar'],
                             hover_color=COLORS['bar_hover'], text_color=COLORS['bar_text'])

    def _clear_all(self):
        self._hide_notice()
        for w in self.winfo_children():
            w.destroy()
        self.frames.clear()
        self._nav_buttons.clear()
        self._nav_history.clear()
        self._current_frame = None

    # ── Moving between screens ────────────────────────────────────────────

    def show_frame(self, name: str):
        if name not in self.frames or name == self._current_frame:
            return
        if self._current_frame:
            self._nav_history.append(self._current_frame)
        self._switch_to(name)

    def go_back(self):
        self._switch_to(self._nav_history.pop() if self._nav_history else 'home')

    def _switch_to(self, name: str):
        if self._current_frame:
            self.frames[self._current_frame].pack_forget()
        self._current_frame = name
        self.frames[name].pack(fill='both', expand=True)
        self.refresh()
        if name in self._nav_buttons:       # a soldier's page keeps the menu item it was opened from
            for key, button in self._nav_buttons.items():
                here = key == name
                button.configure(fg_color=COLORS['page'] if here else COLORS['bar'],
                                 hover_color=COLORS['page'] if here else COLORS['bar_hover'],
                                 text_color=COLORS['ink'] if here else COLORS['bar_text'])

    def refresh(self):
        """Read the visible screen's records again."""
        self.frames[self._current_frame].refresh()

    def show_soldier_detail(self, system_id: str):
        """Open a soldier's page. Back returns to wherever this was opened from."""
        self.frames['detail'].system_id = system_id
        if self._current_frame == 'detail':
            self.refresh()
        self.show_frame('detail')

    def show_arrival(self, soldier: dict):
        self.frames['arrival'].open(soldier)
        self.show_frame('arrival')

    def open_soldier(self, soldier: dict):
        """In camp: their page. Not in camp: they have just arrived."""
        if SoldierService().open_visit(soldier['id']):
            self.show_soldier_detail(soldier['system_id'])
        else:
            self.show_arrival(soldier)

    def open_code(self, text: str) -> str:
        """Do the likely next step for a scan or typed text. Returns a problem, or ''."""
        soldier = SoldierService().find(text)
        if soldier:
            self.open_soldier(soldier)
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
        self._notice = ctk.CTkFrame(self, fg_color=COLORS['bar'], corner_radius=0, height=48)
        self._notice.pack(side='bottom', fill='x', before=self._content)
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
        self.notify(f"{soldier['rank']} {soldier['name']} is in camp." + (f" Bed {bed}." if bed else ""))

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
