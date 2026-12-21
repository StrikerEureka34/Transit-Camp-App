"""
Main Application Window – sidebar navigation + content area.
"""
import customtkinter as ctk

from app.config import (
    COLORS, APP_NAME, APP_VERSION,
    WINDOW_WIDTH, WINDOW_HEIGHT, MIN_WIDTH, MIN_HEIGHT,
    FONT_FAMILY,
)
from app.services.auth_service import AuthService

from app.ui.login_frame import LoginFrame, NewPasswordFrame
from app.ui.dashboard_frame import DashboardFrame
from app.ui.register_frame import RegisterFrame
from app.ui.scan_frame import ScanFrame
from app.ui.search_frame import SearchFrame
from app.ui.soldier_detail_frame import SoldierDetailFrame
from app.ui.admin_frame import AdminFrame
from app.ui.backup_frame import BackupFrame
from app.ui.components.styled_widgets import make_label, make_button, ConfirmDialog, MessageBox


class AppWindow(ctk.CTk):
    """Root window that hosts login and post-login layout."""

    def __init__(self):
        super().__init__()
        self.title(APP_NAME)
        self.geometry(f"{WINDOW_WIDTH}x{WINDOW_HEIGHT}")
        self.minsize(MIN_WIDTH, MIN_HEIGHT)
        self.configure(fg_color=COLORS['bg_primary'])

        # ── Services ──────────────────────────────────────────────────────
        self.auth = AuthService()

        # ── State ─────────────────────────────────────────────────────────
        self.frames: dict[str, ctk.CTkFrame] = {}
        self._current_frame: str | None = None
        self._nav_history: list[str] = []          # navigation stack
        self._sidebar: ctk.CTkFrame | None = None
        self._content: ctk.CTkFrame | None = None
        self._status_bar: ctk.CTkFrame | None = None
        self._nav_buttons: dict[str, ctk.CTkButton] = {}

        # ── Start with Login ──────────────────────────────────────────────
        self._show_login()

    # ══════════════════════════════════════════════════════════════════════
    #  LOGIN
    # ══════════════════════════════════════════════════════════════════════

    def _show_login(self):
        self._clear_all()
        login = LoginFrame(self, self.auth, self._on_login_success)
        login.pack(fill='both', expand=True)
        self.frames['login'] = login

    def _on_login_success(self):
        self._clear_all()
        if self.auth.must_change_password:
            frame = NewPasswordFrame(self, self.auth, self._on_login_success)
            frame.pack(fill='both', expand=True)
            self.frames['new_password'] = frame
            return
        self._build_main_layout()
        self.show_frame('dashboard')

    # ══════════════════════════════════════════════════════════════════════
    #  MAIN LAYOUT
    # ══════════════════════════════════════════════════════════════════════

    def _build_main_layout(self):
        # ── Top status bar ────────────────────────────────────────────────
        self._status_bar = ctk.CTkFrame(self, fg_color=COLORS['header_bg'],
                                        height=36, corner_radius=0)
        self._status_bar.pack(fill='x', side='top')
        self._status_bar.pack_propagate(False)

        make_label(self._status_bar, f"v{APP_VERSION}",
                   size=11, color=COLORS['text_secondary']).pack(side='left', padx=15)

        self._user_label = make_label(
            self._status_bar,
            f"👤 {self.auth.username}  |  Role: {self.auth.current_user.get('role', '')}",
            size=11, color=COLORS['text_secondary'],
        )
        self._user_label.pack(side='right', padx=15)

        logout_btn = ctk.CTkButton(
            self._status_bar, text="Logout", width=70, height=26,
            font=ctk.CTkFont(size=11), corner_radius=5,
            fg_color=COLORS['error'], hover_color='#C0392B',
            command=self._logout,
        )
        logout_btn.pack(side='right', padx=5)

        # ── Body: Sidebar + Content ──────────────────────────────────────
        body = ctk.CTkFrame(self, fg_color='transparent')
        body.pack(fill='both', expand=True)

        # Sidebar
        self._sidebar = ctk.CTkFrame(body, width=220, fg_color=COLORS['sidebar_bg'],
                                     corner_radius=0)
        self._sidebar.pack(side='left', fill='y')
        self._sidebar.pack_propagate(False)

        # App title in sidebar
        title_frame = ctk.CTkFrame(self._sidebar, fg_color='transparent')
        title_frame.pack(fill='x', pady=(20, 25))
        make_label(title_frame, "TRANSIT CAMP", size=16, bold=True,
                   color=COLORS['accent']).pack()
        make_label(title_frame, "Management System", size=11,
                   color=COLORS['text_secondary']).pack()

        # Navigation buttons
        nav_items = [
            ('dashboard', '📊  Dashboard'),
            ('register',  '➕  Register'),
            ('scan',      '🏷  Scan Label'),
            ('search',    '🔍  Search'),
        ]
        if self.auth.is_admin:
            nav_items += [('admin', '⚙  Admin'), ('backup', '💾  Backup')]

        self._nav_buttons = {}
        for key, text in nav_items:
            btn = ctk.CTkButton(
                self._sidebar, text=text, anchor='w',
                width=200, height=44,
                font=ctk.CTkFont(family=FONT_FAMILY, size=14, weight='bold'),
                corner_radius=8,
                fg_color='transparent',
                hover_color=COLORS['bg_card'],
                text_color=COLORS['text_primary'],
                text_color_disabled=COLORS['text_secondary'],
                command=lambda k=key: self.show_frame(k),
            )
            btn.pack(pady=3, padx=10)
            self._nav_buttons[key] = btn

        # Content area
        self._content = ctk.CTkFrame(body, fg_color=COLORS['bg_primary'], corner_radius=0)
        self._content.pack(side='left', fill='both', expand=True)

        # ── Create all frames ─────────────────────────────────────────────
        self.frames['dashboard'] = DashboardFrame(self._content, self)
        self.frames['register'] = RegisterFrame(self._content, self)
        self.frames['scan'] = ScanFrame(self._content, self)
        self.frames['search'] = SearchFrame(self._content, self)
        self.frames['detail'] = SoldierDetailFrame(self._content, self)
        if self.auth.is_admin:
            self.frames['admin'] = AdminFrame(self._content, self)
            self.frames['backup'] = BackupFrame(self._content, self)

    # ══════════════════════════════════════════════════════════════════════
    #  NAVIGATION
    # ══════════════════════════════════════════════════════════════════════

    def show_frame(self, name: str):
        """Switch the visible content frame and push history."""
        if self._current_frame == name or name not in self.frames:
            return
        # Push current onto history stack
        if self._current_frame and self._current_frame != name:
            self._nav_history.append(self._current_frame)

        self._switch_to(name)

    def go_back(self):
        """Navigate to the previous frame in history."""
        if self._nav_history:
            prev = self._nav_history.pop()
            self._switch_to(prev)
        else:
            self._switch_to('dashboard')

    def _switch_to(self, name: str):
        """Internal: swap visible frame without affecting history."""
        # Hide current
        if self._current_frame and self._current_frame in self.frames:
            old_frame = self.frames[self._current_frame]
            old_frame.pack_forget()

        # Show new
        frame = self.frames[name]
        frame.pack(fill='both', expand=True)
        self._current_frame = name

        # Refresh if method exists
        if hasattr(frame, 'refresh'):
            frame.refresh()

        # Update sidebar highlight
        for key, btn in self._nav_buttons.items():
            if key == name:
                btn.configure(fg_color=COLORS['sidebar_active'],
                              text_color=COLORS['accent'])
            else:
                btn.configure(fg_color='transparent',
                              text_color=COLORS['text_primary'])

    def show_soldier_detail(self, system_id: str, back_to: str | None = None):
        """Navigate to soldier detail view.
        *back_to* overrides where the Back button goes (e.g. 'scan').
        """
        detail_frame: SoldierDetailFrame = self.frames.get('detail')
        if detail_frame:
            detail_frame.set_back_target(back_to)
            detail_frame.load_soldier(system_id)
            self.show_frame('detail')

    # ══════════════════════════════════════════════════════════════════════
    #  LOGOUT
    # ══════════════════════════════════════════════════════════════════════

    def _logout(self):
        ConfirmDialog(
            self, title="Logout",
            message="Are you sure you want to logout?",
            on_confirm=self._do_logout,
        )

    def _do_logout(self):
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
        MessageBox(self, "Restore Complete",
                   "The backup has been restored.\nPlease log in with a user from that backup.",
                   msg_type='success')

    # ══════════════════════════════════════════════════════════════════════
    #  HELPERS
    # ══════════════════════════════════════════════════════════════════════

    def _clear_all(self):
        """Remove every widget from the root window."""
        for w in self.winfo_children():
            w.destroy()
        self.frames.clear()
        self._current_frame = None
        self._nav_history.clear() if hasattr(self, '_nav_history') else None
        self._sidebar = None
        self._content = None
        self._status_bar = None
        self._nav_buttons = {}
