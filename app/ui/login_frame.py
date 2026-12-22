"""
Login, and choosing a new password after the first login.
"""
import customtkinter as ctk

from app.config import COLORS
from app.ui.components.styled_widgets import add_field, make_button, make_entry, make_label, make_title


class _CentredForm(ctk.CTkFrame):
    """A title, one line of help, two boxes, a line for problems and a button."""

    def __init__(self, parent, title, about, boxes, button, command):
        super().__init__(parent, fg_color=COLORS['page'], corner_radius=0)
        make_button(self, "Help", parent.open_guide, width=76, height=34).place(relx=1, x=-28, y=10, anchor='ne')
        form = ctk.CTkFrame(self, fg_color='transparent')
        form.place(relx=0.5, rely=0.45, anchor='center')
        make_title(form, title).pack(anchor='w')
        make_label(form, about, color=COLORS['quiet']).pack(anchor='w', pady=(2, 20))
        self.boxes = []
        for label, show in boxes:
            row = ctk.CTkFrame(form, fg_color='transparent')
            row.pack(anchor='w', pady=(0, 12))
            self.boxes.append(add_field(row, label, lambda p: make_entry(p, 340, show=show)))
        self.error_label = make_label(form, "", color=COLORS['red'])
        self.error_label.pack(anchor='w', pady=(4, 4))
        make_button(form, button, command, main=True, width=340, height=46).pack(anchor='w')
        self.boxes[0].bind('<Return>', lambda e: self.boxes[1].focus())
        self.boxes[1].bind('<Return>', lambda e: command())
        self.after(100, self.boxes[0].focus)


class LoginFrame(_CentredForm):
    def __init__(self, parent, auth_service, on_login_success):
        self.auth, self.on_login_success = auth_service, on_login_success
        super().__init__(parent, "Transit Camp", "Forgot your password? An admin can set a new one.",
                         [("Username", ""), ("Password", "●")], "Log in", self._do_login)
        self.username_entry, self.password_entry = self.boxes

    def _do_login(self):
        user, password = self.username_entry.get().strip(), self.password_entry.get()
        if not user or not password:
            self.error_label.configure(text="Please type your username and password.")
            return
        ok, msg = self.auth.login(user, password)
        if ok:
            self.on_login_success()
        else:
            self.error_label.configure(text=msg)
            self.password_entry.delete(0, 'end')


class NewPasswordFrame(_CentredForm):
    """The first thing a new camp sees; there is no way past it."""

    def __init__(self, parent, auth_service, on_done):
        self.auth, self.on_done = auth_service, on_done
        super().__init__(parent, "Choose a password", f"Your username is {auth_service.username}. "
                         "Use at least 8 characters, and write it down: it cannot be recovered.",
                         [("New password", "●"), ("Type it again", "●")], "Save and continue", self._save)
        self.first, self.second = self.boxes

    def _save(self):
        if self.first.get() != self.second.get():
            self.error_label.configure(text="The two passwords are not the same.")
            return
        ok, msg = self.auth.change_password(self.auth.user_id, self.first.get())
        if ok:
            self.on_done()
        else:
            self.error_label.configure(text=msg)
