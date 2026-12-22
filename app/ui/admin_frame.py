"""
Admin: users, buildings and beds, activity and export.
"""
import os

import customtkinter as ctk

from app.config import COLORS, FONT_FAMILY
from app.database.db_manager import DatabaseManager
from app.services.export_service import ExportService
from app.services.soldier_service import SoldierService
from app.ui.components.forms import EditBuilding
from app.ui.components.styled_widgets import (
    ConfirmDialog, MessageBox, ModalDialog, Table, add_field, make_button, make_entry, make_label, make_option_menu, make_title)
from app.utils.helpers import open_file_external


class AdminFrame(ctk.CTkFrame):
    def __init__(self, parent, app_controller):
        super().__init__(parent, fg_color='transparent')
        self.ctrl = app_controller
        make_title(self, "Admin").pack(anchor='w')
        self.tabs = ctk.CTkTabview(
            self, fg_color='transparent', anchor='w', corner_radius=4,
            segmented_button_fg_color=COLORS['line'], segmented_button_unselected_color=COLORS['line'],
            segmented_button_unselected_hover_color=COLORS['hover'],
            segmented_button_selected_color=COLORS['paper'], segmented_button_selected_hover_color=COLORS['paper'],
            text_color=COLORS['ink'])
        self.tabs._segmented_button.configure(font=ctk.CTkFont(FONT_FAMILY, 15), height=36)
        self.tabs.pack(fill='both', expand=True)
        for name, build in (("Users", self._users), ("Beds", self._beds),
                            ("Activity", self._activity), ("Export", self._export_tab)):
            build(self.tabs.add(f"  {name}  "))

    # ── Users ─────────────────────────────────────────────────────────────

    def _users(self, tab):
        row = ctk.CTkFrame(tab, fg_color='transparent')
        row.pack(anchor='w', pady=(10, 14))
        self.new_username = add_field(row, "New username", make_entry)
        self.new_password = add_field(row, "Password", lambda p: make_entry(p, show='●'), "At least 8 characters")
        self.new_role = ctk.StringVar(value='operator')
        add_field(row, "Role", lambda p: make_option_menu(p, ['operator', 'admin'], self.new_role, 140))
        make_button(row, "Add user", self._create_user, main=True, height=42).pack(side='left', anchor='n', pady=(30, 0))
        self.users = Table(tab, [("Username", 20), ("Role", 12), ("Active", 8), ("Last login", 20)],
                           bold=0, buttons_width=250)
        self.users.pack(fill='both', expand=True)

    def _create_user(self):
        ok, msg = self.ctrl.auth.create_user(self.new_username.get().strip(), self.new_password.get(),
                                             self.new_role.get())
        if not ok:
            MessageBox(self.ctrl, "Not added", msg)
            return
        self.new_username.delete(0, 'end')
        self.new_password.delete(0, 'end')
        self.ctrl.notify(msg)
        self.refresh()

    def _toggle_user(self, user_id, active):
        ok, msg = self.ctrl.auth.toggle_user(user_id, active)
        if not ok:
            MessageBox(self.ctrl, "Not changed", msg)
        self.refresh()

    def _new_password(self, user):
        dialog = ModalDialog(self.ctrl, "New password")
        make_label(dialog, f"New password for {user['username']}", bold=True).pack(anchor='w', padx=28, pady=(24, 4))
        entry = make_entry(dialog, 300, show='●')
        entry.pack(padx=28)
        problem = make_label(dialog, "At least 8 characters", size=13, color=COLORS['quiet'])
        problem.pack(anchor='w', padx=28)

        def save():
            ok, msg = self.ctrl.auth.change_password(user['id'], entry.get())
            if ok:
                dialog.destroy()
                self.ctrl.notify(msg)
            else:
                problem.configure(text=msg, text_color=COLORS['red'])

        entry.bind('<Return>', lambda e: save())
        make_button(dialog, "Save", save, main=True).pack(anchor='w', padx=28, pady=(10, 24))
        dialog._fit()
        entry.focus_set()

    # ── Beds ──────────────────────────────────────────────────────────────

    def _beds(self, tab):
        make_label(tab, "New arrivals get the first free bed that suits their rank. The top building fills up first.",
                   color=COLORS['quiet']).pack(anchor='w', pady=(10, 8))
        make_button(tab, "Add a building", lambda: self._edit_building(None), main=True, width=150).pack(anchor='w', pady=(0, 14))
        self.buildings = Table(tab, [("Building", 20), ("For", 16), ("Beds", 8), ("Free now", 10)],
                               bold=0, buttons_width=300, empty="No buildings yet.")
        self.buildings.pack(fill='both', expand=True)

    def _edit_building(self, building):
        EditBuilding(self.ctrl, building, self.refresh)

    def _move_up(self, name):
        SoldierService().move_building_up(name)
        self.refresh()

    def _remove_building(self, b):
        def remove():
            SoldierService().remove_building(b['name'])
            self.refresh()
        inside = b['beds'] - len(b['free'])
        ConfirmDialog(self.ctrl, "Remove building", f"Remove {b['name']}?" + (
            f"\n{inside} of its beds are in use. Those people stay on the list." if inside else ""),
            remove, yes="Remove", no="Cancel")

    # ── Activity ──────────────────────────────────────────────────────────

    def _activity(self, tab):
        self.activity = Table(tab, [("When", 18), ("User", 12), ("Action", 18), ("Details", 40)])
        self.activity.pack(fill='both', expand=True, pady=(10, 0))

    # ── Export ────────────────────────────────────────────────────────────

    def _export_tab(self, tab):
        make_label(tab, "Every soldier and visit. The files are not locked, so keep them safe.",
                   color=COLORS['quiet']).pack(anchor='w', pady=(10, 12))
        row = ctk.CTkFrame(tab, fg_color='transparent')
        row.pack(anchor='w')
        make_button(row, "Excel file", lambda: self._export(ExportService().export_excel),
                    main=True, width=150).pack(side='left', padx=(0, 10))
        make_button(row, "CSV files (ZIP)", lambda: self._export(ExportService().export_zip),
                    width=150).pack(side='left')

    def _export(self, make):
        try:
            path = make()
        except OSError as e:
            MessageBox(self.ctrl, "Could not export", str(e))
            return
        name = os.path.basename(path)
        DatabaseManager.get_instance().add_audit_log(
            self.ctrl.auth.user_id, self.ctrl.auth.username, 'EXPORT', f"Exported: {name}")
        self.ctrl.notify(f"Saved {name}.")
        open_file_external(os.path.dirname(path))

    # ── Refresh ───────────────────────────────────────────────────────────

    def refresh(self):
        self.users.show([{
            'cells': [u['username'], u['role'], "Yes" if u['is_active'] else "No", (u['last_login'] or "Never")[:16]],
            'buttons': [("Disable" if u['is_active'] else "Enable",
                         lambda u=u: self._toggle_user(u['id'], not u['is_active'])),
                        ("New password", lambda u=u: self._new_password(u))],
        } for u in self.ctrl.auth.get_all_users()])
        self.activity.show([{'cells': [log['timestamp'], log['username'] or '',
                                       log['action'].replace('_', ' ').capitalize(), log['details'] or '']}
                            for log in DatabaseManager.get_instance().get_audit_logs(1000)])
        self.buildings.show([{
            'cells': [b['name'], b['used_by'], b['beds'], len(b['free'])],
            'buttons': [("Remove", lambda b=b: self._remove_building(b)), ("Edit", lambda b=b: self._edit_building(b)),
                        ("Move up", lambda b=b: self._move_up(b['name']))],
        } for b in SoldierService().beds()['buildings']])
