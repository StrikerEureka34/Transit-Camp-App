"""
Admin Panel frame – user management, audit logs, export.
"""
import os
import customtkinter as ctk

from app.config import COLORS, FONT_FAMILY, FONT_SIZE_MD, FONT_SIZE_LG, FONT_SIZE_XL
from app.ui.components.styled_widgets import (
    make_label, make_entry, make_button, make_option_menu,
    CardFrame, MessageBox, ConfirmDialog,
)
from app.utils.helpers import open_file_external


class AdminFrame(ctk.CTkFrame):
    """Admin panel with tabs for Users, Logs, and Export."""

    def __init__(self, parent, app_controller):
        super().__init__(parent, fg_color=COLORS['bg_primary'])
        self.ctrl = app_controller
        self._build_ui()

    def _build_ui(self):
        # Header
        header = ctk.CTkFrame(self, fg_color=COLORS['header_bg'], corner_radius=0, height=65)
        header.pack(fill='x')
        header.pack_propagate(False)
        make_label(header, "ADMIN PANEL", size=FONT_SIZE_XL, bold=True,
                   color=COLORS['accent']).pack(side='left', padx=25, pady=12)

        # Tabview
        self.tabs = ctk.CTkTabview(self, fg_color=COLORS['bg_secondary'],
                                   segmented_button_fg_color=COLORS['bg_card'],
                                   segmented_button_selected_color=COLORS['btn_primary'],
                                   segmented_button_unselected_color=COLORS['bg_secondary'])
        self.tabs.pack(fill='both', expand=True, padx=15, pady=10)

        self.tabs.add("Users")
        self.tabs.add("Audit Logs")
        self.tabs.add("Export Data")

        self._build_users_tab()
        self._build_logs_tab()
        self._build_export_tab()

    # ══════════════════════════════════════════════════════════════════════
    #  USERS TAB
    # ══════════════════════════════════════════════════════════════════════

    def _build_users_tab(self):
        tab = self.tabs.tab("Users")

        # Create user form
        form_card = CardFrame(tab)
        form_card.pack(fill='x', padx=10, pady=(10, 5))

        make_label(form_card, "Create New User", size=FONT_SIZE_LG, bold=True,
                   color=COLORS['accent']).pack(anchor='w', padx=20, pady=(15, 10))

        form_row = ctk.CTkFrame(form_card, fg_color='transparent')
        form_row.pack(fill='x', padx=20, pady=(0, 15))

        # Username
        f1 = ctk.CTkFrame(form_row, fg_color='transparent')
        f1.pack(side='left', padx=5)
        make_label(f1, "Username", size=12, bold=True).pack(anchor='w')
        self.new_username = make_entry(f1, width=180)
        self.new_username.pack()

        # Password
        f2 = ctk.CTkFrame(form_row, fg_color='transparent')
        f2.pack(side='left', padx=5)
        make_label(f2, "Password", size=12, bold=True).pack(anchor='w')
        self.new_password = make_entry(f2, width=180, show='●')
        self.new_password.pack()

        # Role
        f3 = ctk.CTkFrame(form_row, fg_color='transparent')
        f3.pack(side='left', padx=5)
        make_label(f3, "Role", size=12, bold=True).pack(anchor='w')
        self.new_role = ctk.StringVar(value='operator')
        make_option_menu(f3, ['operator', 'admin'], variable=self.new_role,
                         width=150).pack()

        make_button(form_row, "➕ Create", command=self._create_user,
                    width=120, color=COLORS['success']).pack(side='left', padx=15, pady=15)

        # User list
        make_label(tab, "Existing Users", size=FONT_SIZE_LG, bold=True,
                   color=COLORS['accent']).pack(anchor='w', padx=15, pady=(10, 5))

        self.user_list_frame = ctk.CTkScrollableFrame(tab, fg_color=COLORS['bg_card'],
                                                       corner_radius=10, height=300)
        self.user_list_frame.pack(fill='both', expand=True, padx=10, pady=(0, 10))

    def _create_user(self):
        username = self.new_username.get().strip()
        password = self.new_password.get()
        role = self.new_role.get()

        ok, msg = self.ctrl.auth.create_user(username, password, role)
        msg_type = 'success' if ok else 'error'
        MessageBox(self.winfo_toplevel(), "Create User", msg, msg_type=msg_type)
        if ok:
            self.new_username.delete(0, 'end')
            self.new_password.delete(0, 'end')
            self._refresh_user_list()

    def _refresh_user_list(self):
        for w in self.user_list_frame.winfo_children():
            w.destroy()

        users = self.ctrl.auth.get_all_users()

        # Header
        h = ctk.CTkFrame(self.user_list_frame, fg_color=COLORS['table_header'], height=35)
        h.pack(fill='x')
        h.pack_propagate(False)
        for txt, w in [('ID', 50), ('Username', 150), ('Role', 100),
                       ('Active', 70), ('Last Login', 180), ('Actions', 200)]:
            ctk.CTkLabel(h, text=txt, width=w,
                         font=ctk.CTkFont(family=FONT_FAMILY, size=11, weight='bold'),
                         text_color=COLORS['accent']).pack(side='left', padx=2)

        for u in users:
            bg = COLORS['table_row_alt'] if u['id'] % 2 == 0 else COLORS['bg_card']
            row = ctk.CTkFrame(self.user_list_frame, fg_color=bg, height=36)
            row.pack(fill='x', pady=1)
            row.pack_propagate(False)

            for val, w in [
                (str(u['id']), 50),
                (u['username'], 150),
                (u['role'], 100),
                ('Yes' if u['is_active'] else 'No', 70),
                (u.get('last_login', '—') or '—', 180),
            ]:
                ctk.CTkLabel(row, text=val, width=w,
                             font=ctk.CTkFont(size=11),
                             text_color=COLORS['text_primary']).pack(side='left', padx=2)

            act_frame = ctk.CTkFrame(row, fg_color='transparent', width=200)
            act_frame.pack(side='left', padx=2)

            uid = u['id']
            is_active = bool(u['is_active'])

            toggle_text = "Disable" if is_active else "Enable"
            toggle_color = COLORS['warning'] if is_active else COLORS['success']
            ctk.CTkButton(
                act_frame, text=toggle_text, width=70, height=28,
                font=ctk.CTkFont(size=10), corner_radius=5,
                fg_color=toggle_color,
                command=lambda _uid=uid, _a=is_active: self._toggle_user(_uid, not _a),
            ).pack(side='left', padx=2)

            ctk.CTkButton(
                act_frame, text="Reset Pwd", width=80, height=28,
                font=ctk.CTkFont(size=10), corner_radius=5,
                fg_color=COLORS['info'],
                command=lambda _uid=uid: self._reset_password(_uid),
            ).pack(side='left', padx=2)

    def _toggle_user(self, user_id, active):
        self.ctrl.auth.toggle_user(user_id, active)
        self._refresh_user_list()

    def _reset_password(self, user_id):
        dialog = ctk.CTkToplevel(self.winfo_toplevel())
        dialog.title("Reset Password")
        dialog.geometry("380x220")
        dialog.grab_set()
        dialog.configure(fg_color=COLORS['bg_primary'])
        dialog.transient(self.winfo_toplevel())

        make_label(dialog, "Enter New Password", size=16, bold=True,
                   color=COLORS['accent']).pack(pady=(25, 15))
        pwd_entry = make_entry(dialog, placeholder="New password", width=260, show='●')
        pwd_entry.pack(pady=5)

        def save():
            ok, msg = self.ctrl.auth.change_password(user_id, pwd_entry.get())
            MessageBox(self.winfo_toplevel(), "Reset Password", msg,
                       msg_type='success' if ok else 'error')
            if ok:
                dialog.destroy()

        make_button(dialog, "Save", command=save, width=200,
                    color=COLORS['success']).pack(pady=15)

    # ══════════════════════════════════════════════════════════════════════
    #  AUDIT LOGS TAB
    # ══════════════════════════════════════════════════════════════════════

    def _build_logs_tab(self):
        tab = self.tabs.tab("Audit Logs")

        btn_bar = ctk.CTkFrame(tab, fg_color='transparent')
        btn_bar.pack(fill='x', padx=10, pady=10)

        make_button(btn_bar, "🔄 Refresh", command=self._refresh_logs,
                    width=120, color=COLORS['info']).pack(side='left', padx=5)

        self.log_list = ctk.CTkScrollableFrame(tab, fg_color=COLORS['bg_card'],
                                                corner_radius=10)
        self.log_list.pack(fill='both', expand=True, padx=10, pady=(0, 10))

    def _refresh_logs(self):
        from app.database.db_manager import DatabaseManager
        db = DatabaseManager.get_instance()
        logs = db.get_audit_logs(300)

        for w in self.log_list.winfo_children():
            w.destroy()

        # Header
        h = ctk.CTkFrame(self.log_list, fg_color=COLORS['table_header'], height=35)
        h.pack(fill='x')
        h.pack_propagate(False)
        for txt, w in [('Timestamp', 180), ('User', 120), ('Action', 160), ('Details', 400)]:
            ctk.CTkLabel(h, text=txt, width=w,
                         font=ctk.CTkFont(family=FONT_FAMILY, size=11, weight='bold'),
                         text_color=COLORS['accent']).pack(side='left', padx=2)

        for idx, log in enumerate(logs):
            bg = COLORS['table_row_alt'] if idx % 2 == 0 else COLORS['bg_card']
            row = ctk.CTkFrame(self.log_list, fg_color=bg, height=32)
            row.pack(fill='x', pady=1)
            row.pack_propagate(False)
            for val, w in [
                (log.get('timestamp', ''), 180),
                (log.get('username', ''), 120),
                (log.get('action', ''), 160),
                (log.get('details', ''), 400),
            ]:
                ctk.CTkLabel(row, text=val, width=w,
                             font=ctk.CTkFont(size=11),
                             text_color=COLORS['text_primary'],
                             anchor='w').pack(side='left', padx=2)

    # ══════════════════════════════════════════════════════════════════════
    #  EXPORT TAB
    # ══════════════════════════════════════════════════════════════════════

    def _build_export_tab(self):
        tab = self.tabs.tab("Export Data")

        info = CardFrame(tab)
        info.pack(fill='x', padx=10, pady=15)

        make_label(info, "Export Records", size=FONT_SIZE_LG, bold=True,
                   color=COLORS['accent']).pack(anchor='w', padx=20, pady=(15, 5))
        make_label(info, "Export soldier records and visit history to CSV or Excel.",
                   size=13, color=COLORS['text_secondary']).pack(anchor='w', padx=20, pady=(0, 15))

        btn_frame = ctk.CTkFrame(tab, fg_color='transparent')
        btn_frame.pack(padx=10, pady=10, anchor='w')

        make_button(btn_frame, "📄 Export Soldiers (CSV)",
                    command=lambda: self._export('soldiers_csv'),
                    width=240, color=COLORS['info']).pack(side='left', padx=8)

        make_button(btn_frame, "📄 Export Visits (CSV)",
                    command=lambda: self._export('visits_csv'),
                    width=240, color=COLORS['info']).pack(side='left', padx=8)

        make_button(btn_frame, "📊 Export All (Excel)",
                    command=lambda: self._export('excel'),
                    width=240, color=COLORS['success']).pack(side='left', padx=8)

        # Access control note
        if not self.ctrl.auth.is_admin:
            overlay = ctk.CTkFrame(tab, fg_color=COLORS['bg_primary'])
            overlay.place(relx=0, rely=0, relwidth=1, relheight=1)
            make_label(overlay, "⚠  Admin access required for export.",
                       size=18, bold=True, color=COLORS['warning']).place(
                relx=0.5, rely=0.5, anchor='center')

    def _export(self, mode: str):
        if not self.ctrl.auth.is_admin:
            MessageBox(self.winfo_toplevel(), "Access Denied",
                       "Only admins can export data.", msg_type='error')
            return
        try:
            from app.services.export_service import ExportService
            svc = ExportService()
            if mode == 'soldiers_csv':
                path = svc.export_soldiers_csv()
            elif mode == 'visits_csv':
                path = svc.export_visits_csv()
            else:
                path = svc.export_soldiers_excel()

            from app.database.db_manager import DatabaseManager
            db = DatabaseManager.get_instance()
            db.add_audit_log(self.ctrl.auth.user_id, self.ctrl.auth.username,
                             'EXPORT', f"Exported: {mode}")

            MessageBox(self.winfo_toplevel(), "Export Complete",
                       f"File saved to:\n{path}", msg_type='success')
            # Open containing folder
            open_file_external(os.path.dirname(path))
        except Exception as e:
            MessageBox(self.winfo_toplevel(), "Export Error", str(e), msg_type='error')

    # ── Refresh ───────────────────────────────────────────────────────────

    def refresh(self):
        self._refresh_user_list()
        self._refresh_logs()
