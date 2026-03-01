"""
Login screen frame.
"""
import customtkinter as ctk

from app.config import COLORS, FONT_FAMILY, APP_NAME
from app.ui.components.styled_widgets import make_label, make_entry, make_button


class LoginFrame(ctk.CTkFrame):
    """Full-screen login card."""

    def __init__(self, parent, auth_service, on_login_success):
        super().__init__(parent, fg_color=COLORS['bg_primary'])
        self.auth = auth_service
        self.on_login_success = on_login_success
        self._build_ui()

    def _build_ui(self):
        # Centre container
        container = ctk.CTkFrame(self, fg_color=COLORS['bg_secondary'],
                                 corner_radius=16, border_width=1,
                                 border_color=COLORS['border'])
        container.place(relx=0.5, rely=0.5, anchor='center')

        inner = ctk.CTkFrame(container, fg_color='transparent')
        inner.pack(padx=50, pady=40)

        # Title
        make_label(inner, "⬛", size=48).pack(pady=(0, 5))
        make_label(inner, APP_NAME, size=20, bold=True,
                   color=COLORS['accent']).pack(pady=(0, 5))
        make_label(inner, "Secure Local Access", size=13,
                   color=COLORS['text_secondary']).pack(pady=(0, 25))

        # Username
        make_label(inner, "Username", size=13, bold=True).pack(anchor='w')
        self.username_entry = make_entry(inner, placeholder="Enter username", width=320)
        self.username_entry.pack(pady=(3, 12))

        # Password
        make_label(inner, "Password", size=13, bold=True).pack(anchor='w')
        self.password_entry = make_entry(inner, placeholder="Enter password",
                                         width=320, show="●")
        self.password_entry.pack(pady=(3, 8))

        # Error label (hidden initially)
        self.error_label = make_label(inner, "", size=12, color=COLORS['error'])
        self.error_label.pack(pady=(0, 8))

        # Login button
        self.login_btn = make_button(inner, "LOGIN", command=self._do_login,
                                     width=320, height=46, font_size=16,
                                     color=COLORS['accent'],
                                     hover=COLORS['accent_hover'])
        self.login_btn.pack(pady=(5, 5))

        # Hint
        make_label(inner, "Default: admin / admin@123", size=11,
                   color=COLORS['text_secondary']).pack(pady=(10, 0))

        # Bind Enter key
        self.username_entry.bind('<Return>', lambda e: self.password_entry.focus())
        self.password_entry.bind('<Return>', lambda e: self._do_login())

        # Auto-focus
        self.after(100, self.username_entry.focus)

    def _do_login(self):
        user = self.username_entry.get().strip()
        pw = self.password_entry.get()
        if not user or not pw:
            self.error_label.configure(text="Please enter username and password.")
            return
        ok, msg = self.auth.login(user, pw)
        if ok:
            self.error_label.configure(text="")
            self.on_login_success()
        else:
            self.error_label.configure(text=msg)
            self.password_entry.delete(0, 'end')
