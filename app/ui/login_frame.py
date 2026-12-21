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
        make_label(inner, "First time here? The first login is in INSTALL.txt", size=11,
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


class NewPasswordFrame(ctk.CTkFrame):
    """Shown after logging in with the default password; there is no way past it."""

    def __init__(self, parent, auth_service, on_done):
        super().__init__(parent, fg_color=COLORS['bg_primary'])
        self.auth = auth_service
        self.on_done = on_done

        card = ctk.CTkFrame(self, fg_color=COLORS['bg_secondary'], corner_radius=16,
                            border_width=1, border_color=COLORS['border'])
        card.place(relx=0.5, rely=0.5, anchor='center')
        inner = ctk.CTkFrame(card, fg_color='transparent')
        inner.pack(padx=50, pady=40)

        make_label(inner, "Choose a new password", size=20, bold=True,
                   color=COLORS['accent']).pack(pady=(0, 5))
        make_label(inner, "The default password is known to everyone.\n"
                          "Write the new one down: it cannot be recovered.",
                   size=13, color=COLORS['text_secondary']).pack(pady=(0, 20))

        make_label(inner, "New password (at least 6 characters)", size=13, bold=True).pack(anchor='w')
        self.first = make_entry(inner, width=320, show="●")
        self.first.pack(pady=(3, 12))
        make_label(inner, "Type it again", size=13, bold=True).pack(anchor='w')
        self.second = make_entry(inner, width=320, show="●")
        self.second.pack(pady=(3, 8))

        self.error_label = make_label(inner, "", size=12, color=COLORS['error'])
        self.error_label.pack(pady=(0, 8))
        make_button(inner, "Save and Continue", command=self._save, width=320, height=46,
                    color=COLORS['success']).pack()

        self.first.bind('<Return>', lambda e: self.second.focus())
        self.second.bind('<Return>', lambda e: self._save())
        self.after(100, self.first.focus)

    def _save(self):
        if self.first.get() != self.second.get():
            self.error_label.configure(text="The two passwords are not the same.")
            return
        ok, msg = self.auth.change_password(self.auth.user_id, self.first.get())
        if ok:
            self.on_done()
        else:
            self.error_label.configure(text=msg)
