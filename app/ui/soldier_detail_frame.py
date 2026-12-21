"""
Soldier Detail frame – view / edit master data, visits, QR operations.
"""
import customtkinter as ctk

from app.config import (COLORS, FONT_FAMILY, FONT_SIZE_MD, FONT_SIZE_LG,
                        FONT_SIZE_XL, RANKS, DISPATCH_MODES)
from app.ui.components.styled_widgets import (
    make_label, make_entry, make_button, make_option_menu,
    CardFrame, MessageBox, ModalDialog,
    DatePickerEntry, make_time_entry,
)
from app.ui.components.qr_print_dialog import QRPrintDialog
from app.services.qr_service import QRService
from app.utils.helpers import get_date_str, get_time_str, calculate_stay_duration, print_file


class SoldierDetailFrame(ctk.CTkFrame):
    """Full detail view for a single soldier – master info, visits, and QR."""

    def __init__(self, parent, app_controller):
        super().__init__(parent, fg_color=COLORS['bg_primary'])
        self.ctrl = app_controller
        self._soldier: dict | None = None
        self._visits: list[dict] = []
        self._edit_mode = False
        self._master_entries: dict = {}
        self._visit_entries: dict = {}
        self._back_to: str | None = None   # dynamic back-navigation target
        self._build_ui()

    # ══════════════════════════════════════════════════════════════════════
    #  UI BUILD
    # ══════════════════════════════════════════════════════════════════════

    def _build_ui(self):
        # Header
        header = ctk.CTkFrame(self, fg_color=COLORS['header_bg'], corner_radius=0, height=65)
        header.pack(fill='x')
        header.pack_propagate(False)

        make_button(header, "← Back", command=self._go_back,
                    width=100, height=36, color='#555555',
                    font_size=13).pack(side='left', padx=15, pady=14)

        self.title_label = make_label(header, "SOLDIER DETAILS", size=FONT_SIZE_XL,
                                      bold=True, color=COLORS['accent'])
        self.title_label.pack(side='left', padx=15, pady=12)

        # Scrollable body
        self.body = ctk.CTkScrollableFrame(self, fg_color=COLORS['bg_primary'])
        self.body.pack(fill='both', expand=True, padx=15, pady=10)

        # Placeholder – populated by load_soldier()
        self.master_card = CardFrame(self.body)
        self.master_card.pack(fill='x', padx=5, pady=(0, 10))

        self.action_bar = ctk.CTkFrame(self.body, fg_color='transparent')
        self.action_bar.pack(fill='x', padx=5, pady=5)

        self.visit_section = ctk.CTkFrame(self.body, fg_color='transparent')
        self.visit_section.pack(fill='both', expand=True, padx=5)

    # ══════════════════════════════════════════════════════════════════════
    #  DATA LOADING
    # ══════════════════════════════════════════════════════════════════════

    def set_back_target(self, target: str | None):
        """Set where the Back button should navigate to."""
        self._back_to = target

    def _go_back(self):
        """Navigate back – use explicit target or fall back to history."""
        if self._back_to:
            self.ctrl.show_frame(self._back_to)
        else:
            self.ctrl.go_back()

    def load_soldier(self, system_id: str):
        """Load soldier by system_id and render all sections."""
        from app.services.soldier_service import SoldierService
        svc = SoldierService()
        self._soldier = svc.get_soldier_by_system_id(system_id)
        if not self._soldier:
            MessageBox(self.winfo_toplevel(), "Not Found",
                       f"Soldier {system_id} not found.", msg_type='error')
            return
        self._visits = svc.get_visits(self._soldier['id'])
        self._edit_mode = False
        self._render()

    def _render(self):
        """Clear and re-draw all sections."""
        # Clear
        for w in self.master_card.winfo_children():
            w.destroy()
        for w in self.action_bar.winfo_children():
            w.destroy()
        for w in self.visit_section.winfo_children():
            w.destroy()
        self._master_entries.clear()

        s = self._soldier
        if not s:
            return

        self.title_label.configure(text=f"SOLDIER – {s['system_id']}")

        # ── Master Details Card ───────────────────────────────────────────
        make_label(self.master_card, "Master Details", size=FONT_SIZE_LG, bold=True,
                   color=COLORS['accent']).pack(anchor='w', padx=20, pady=(15, 10))

        grid = ctk.CTkFrame(self.master_card, fg_color='transparent')
        grid.pack(fill='x', padx=20, pady=(0, 15))

        fields = [
            ('system_id', 'System ID', s.get('system_id', ''), False),
            ('army_no', 'Army No', s.get('army_no', ''), True),
            ('rank', 'Rank', s.get('rank', ''), True),
            ('name', 'Name', s.get('name', ''), True),
            ('fmn', 'Fmn', s.get('fmn', ''), True),
            ('identity_card_no', 'Identity Card No', s.get('identity_card_no', ''), True),
            ('mobile_no', 'Mobile No', s.get('mobile_no', ''), True),
        ]

        for i, (key, label, val, editable) in enumerate(fields):
            row, col = divmod(i, 3)
            container = ctk.CTkFrame(grid, fg_color='transparent')
            container.grid(row=row, column=col, padx=8, pady=4, sticky='nw')

            make_label(container, label, size=11, bold=True,
                       color=COLORS['text_secondary']).pack(anchor='w')

            if self._edit_mode and editable:
                if key == 'rank':
                    var = ctk.StringVar(value=val)
                    make_option_menu(container, RANKS, variable=var, width=200).pack(anchor='w')
                    self._master_entries[key] = var
                else:
                    ent = make_entry(container, width=200)
                    ent.insert(0, val)
                    ent.pack(anchor='w')
                    self._master_entries[key] = ent
            else:
                make_label(container, val or '—', size=FONT_SIZE_MD).pack(anchor='w')

        # ── Action Bar ────────────────────────────────────────────────────
        if self._edit_mode:
            make_button(self.action_bar, "💾 Save Changes",
                        command=self._save_master, width=180,
                        color=COLORS['success']).pack(side='left', padx=5)
            make_button(self.action_bar, "Cancel",
                        command=self._cancel_edit, width=120,
                        color='#555555').pack(side='left', padx=5)
        else:
            make_button(self.action_bar, "✏ Edit Details",
                        command=self._toggle_edit, width=130,
                        color=COLORS['info']).pack(side='left', padx=5)
            make_button(self.action_bar, "👁 Show Code",
                        command=self._show_code, width=130,
                        color=COLORS['btn_primary']).pack(side='left', padx=5)
            make_button(self.action_bar, "🖨 Print Code",
                        command=self._print_code, width=130,
                        color=COLORS['accent']).pack(side='left', padx=5)
            make_button(self.action_bar, "🔄 Regenerate",
                        command=self._regen_qr, width=140,
                        color=COLORS['warning']).pack(side='left', padx=5)
            make_button(self.action_bar, "➕ Add Visit",
                        command=self._show_visit_form, width=130,
                        color=COLORS['success']).pack(side='left', padx=5)

        # ── Visit History ─────────────────────────────────────────────────
        make_label(self.visit_section, f"Visit History ({len(self._visits)} records)",
                   size=FONT_SIZE_LG, bold=True,
                   color=COLORS['accent']).pack(anchor='w', pady=(15, 10))

        if not self._visits:
            make_label(self.visit_section, "No visits recorded.",
                       color=COLORS['text_secondary']).pack(anchor='w', padx=10)
        else:
            for idx, v in enumerate(self._visits):
                self._render_visit_card(idx, v)

    # ── Visit Card ────────────────────────────────────────────────────────

    def _render_visit_card(self, idx, v):
        bg = COLORS['table_row_alt'] if idx % 2 == 0 else COLORS['bg_card']
        card = ctk.CTkFrame(self.visit_section, fg_color=bg, corner_radius=8,
                            border_width=1, border_color=COLORS['border'])
        card.pack(fill='x', pady=4)

        inner = ctk.CTkFrame(card, fg_color='transparent')
        inner.pack(fill='x', padx=15, pady=10)

        top = ctk.CTkFrame(inner, fg_color='transparent')
        top.pack(fill='x')
        make_label(top, f"Visit #{len(self._visits) - idx}", size=13,
                   bold=True, color=COLORS['accent']).pack(side='left')
        has_left = bool(v.get('despatch_date'))
        make_button(top, "✏ Edit", command=lambda: self._show_visit_form(v),
                    width=70, height=30, font_size=12,
                    color=COLORS['info']).pack(side='right', padx=(6, 0))
        if not has_left:
            make_button(top, "🚪 Mark as Left",
                        command=lambda: self._show_visit_form(v, leaving=True),
                        width=130, height=30, font_size=12,
                        color=COLORS['success']).pack(side='right')

        details_frame = ctk.CTkFrame(inner, fg_color='transparent')
        details_frame.pack(fill='x', pady=5)

        visit_fields = [
            ('Reporting', f"{v.get('reporting_date', '')}  {v.get('reporting_time', '')}"),
            ('Despatch', f"{v['despatch_date']}  {v.get('despatch_time', '')}" if has_left else 'Still in camp'),
            ('Duration', v.get('stay_duration', '')),
            ('Mode', v.get('mode_of_dispatch', '')),
            ('Bed', v.get('bed_no', '')),
            ('Remark', v.get('remark', '')),
        ]

        for i, (lbl, val) in enumerate(visit_fields):
            col_frame = ctk.CTkFrame(details_frame, fg_color='transparent')
            col_frame.pack(side='left', padx=10, anchor='n')
            make_label(col_frame, lbl, size=10, bold=True,
                       color=COLORS['text_secondary']).pack(anchor='w')
            make_label(col_frame, val or '—', size=12).pack(anchor='w')

    # ── Actions ───────────────────────────────────────────────────────────

    def _toggle_edit(self):
        self._edit_mode = True
        self._render()

    def _cancel_edit(self):
        self._edit_mode = False
        self._render()

    def _save_master(self):
        if not self._soldier:
            return
        from app.services.soldier_service import SoldierService
        svc = SoldierService()
        data = {}
        for key, widget in self._master_entries.items():
            if isinstance(widget, ctk.StringVar):
                data[key] = widget.get()
            elif isinstance(widget, ctk.CTkEntry):
                data[key] = widget.get().strip()
        ok, msg = svc.update_soldier(self._soldier['id'], data,
                                     self.ctrl.auth.user_id, self.ctrl.auth.username)
        if not ok:
            MessageBox(self.winfo_toplevel(), "Please Check", msg, msg_type='error')
            return
        MessageBox(self.winfo_toplevel(), "Saved", msg, msg_type='success')
        self.load_soldier(self._soldier['system_id'])

    def _fresh_label(self) -> str:
        """Redraw the label so it always matches the current details."""
        from app.services.soldier_service import SoldierService
        path = SoldierService().regenerate_qr(self._soldier['system_id'])
        self._soldier['qr_code_path'] = path
        return path

    def _show_code(self):
        QRPrintDialog(self.winfo_toplevel(), self._fresh_label(), self._soldier['system_id'])

    def _print_code(self):
        if not print_file(QRService.print_path(self._fresh_label())):
            MessageBox(self.winfo_toplevel(), "Print Error",
                       "Could not open the print window.", msg_type='error')

    def _regen_qr(self):
        self._fresh_label()
        MessageBox(self.winfo_toplevel(), "Code Regenerated",
                   "The code has been regenerated.\nClick Show Code to see it.", msg_type='success')

    # ── Visit form (new, edit, mark as left) ──────────────────────────────────────────────────

    def _show_visit_form(self, visit: dict | None = None, leaving: bool = False):
        if not self._soldier:
            return
        # Fixed now, so the visit can only ever be saved to this soldier
        soldier_id, system_id = self._soldier['id'], self._soldier['system_id']
        old = dict(visit or {'reporting_date': get_date_str(), 'reporting_time': get_time_str()})
        if not old.get('despatch_date'):
            old['despatch_time'] = ''
        if leaving:
            old.update(despatch_date=get_date_str(), despatch_time=get_time_str())
        title = "Mark as Left" if leaving else "Edit Visit" if visit else "Record New Visit"

        dialog = ModalDialog(self.winfo_toplevel(), title)
        dialog.geometry("750x540")

        make_label(dialog, title, size=20, bold=True,
                   color=COLORS['accent']).pack(pady=(20, 0))
        make_label(dialog, f"{self._soldier['rank']} {self._soldier['name']}  ({system_id})",
                   color=COLORS['text_secondary']).pack(pady=(0, 15))

        form = ctk.CTkFrame(dialog, fg_color='transparent')
        form.pack(fill='both', expand=True, padx=30)

        entries: dict = {}
        dialog.entries = entries

        # ── helper: auto-calc stay duration on date/time change ───────
        def _auto_calc():
            rd = entries.get('reporting_date')
            rt = entries.get('reporting_time')
            dd = entries.get('despatch_date')
            dt_ = entries.get('despatch_time')
            sd = entries.get('stay_duration')
            if not all([rd, rt, dd, dt_, sd]):
                return
            dur = calculate_stay_duration(
                rd.get(), rt.get(), dd.get(), dt_.get(),
            )
            sd.configure(state='normal')
            sd.delete(0, 'end')
            sd.insert(0, dur)
            sd.configure(state='disabled')

        # ── helper: add a date field ──────────────────────────────────
        def add_date(parent, key, label, default='', row=0, col=0):
            f = ctk.CTkFrame(parent, fg_color='transparent')
            f.grid(row=row, column=col, padx=8, pady=6, sticky='nw')
            make_label(f, label, size=12, bold=True).pack(anchor='w')
            picker = DatePickerEntry(f, width=200, on_change=_auto_calc)
            if default:
                picker.insert(0, default)
            picker.pack(anchor='w')
            entries[key] = picker

        # ── helper: add a time field ──────────────────────────────────
        def add_time(parent, key, label, default='', row=0, col=0):
            f = ctk.CTkFrame(parent, fg_color='transparent')
            f.grid(row=row, column=col, padx=8, pady=6, sticky='nw')
            make_label(f, label, size=12, bold=True).pack(anchor='w')
            picker = make_time_entry(f, width=200, default=default, on_change=_auto_calc)
            picker.pack(anchor='w')
            entries[key] = picker

        # ── helper: add a plain text field ────────────────────────────
        def add_plain(parent, key, label, default='', row=0, col=0, disabled=False):
            f = ctk.CTkFrame(parent, fg_color='transparent')
            f.grid(row=row, column=col, padx=8, pady=6, sticky='nw')
            make_label(f, label, size=12, bold=True).pack(anchor='w')
            ent = make_entry(f, width=200)
            if default:
                ent.insert(0, default)
            if disabled:
                ent.configure(state='disabled')
            ent.pack(anchor='w')
            entries[key] = ent

        add_date(form, 'reporting_date', 'Reporting Date *', old['reporting_date'], 0, 0)
        add_time(form, 'reporting_time', 'Reporting Time *', old['reporting_time'], 0, 1)
        add_date(form, 'despatch_date', 'Despatch Date', old.get('despatch_date', ''), 0, 2)
        add_time(form, 'despatch_time', 'Despatch Time', old.get('despatch_time', ''), 1, 0)
        add_plain(form, 'stay_duration', 'Stay Duration (auto)', '', 1, 1, disabled=True)

        # Mode of dispatch
        mode_frame = ctk.CTkFrame(form, fg_color='transparent')
        mode_frame.grid(row=1, column=2, padx=8, pady=6, sticky='nw')
        make_label(mode_frame, "Mode of Dispatch", size=12, bold=True).pack(anchor='w')
        mode_var = ctk.StringVar(value=old.get('mode_of_dispatch') or '')
        make_option_menu(mode_frame, [''] + DISPATCH_MODES, variable=mode_var,
                         width=200).pack(anchor='w')

        add_plain(form, 'bed_no', 'Bed No', old.get('bed_no') or '', 2, 0)
        add_plain(form, 'remark', 'Remark', old.get('remark') or '', 2, 1)
        _auto_calc()

        btn_frame = ctk.CTkFrame(dialog, fg_color='transparent')
        btn_frame.pack(pady=20)

        def save():
            from app.services.soldier_service import SoldierService
            svc = SoldierService()
            data = {
                'soldier_id': soldier_id,
                'reporting_date': entries['reporting_date'].get().strip(),
                'reporting_time': entries['reporting_time'].get().strip(),
                'despatch_date': entries['despatch_date'].get().strip(),
                'despatch_time': entries['despatch_time'].get().strip(),
                'mode_of_dispatch': mode_var.get(),
                'bed_no': entries['bed_no'].get().strip(),
                'remark': entries['remark'].get().strip(),
            }
            who = (self.ctrl.auth.user_id, self.ctrl.auth.username)
            try:
                if visit:
                    ok, msg = svc.update_visit(visit['id'], data, *who)
                else:
                    ok, msg = svc.add_visit(data, *who)
            except Exception as e:
                ok, msg = False, f"The visit was not saved.\n{e}"
            if ok:
                dialog.destroy()
                MessageBox(self.winfo_toplevel(), "Success", msg, msg_type='success')
                self.load_soldier(system_id)
            else:
                MessageBox(dialog, "Please Check", msg, msg_type='error')

        make_button(btn_frame, "✅ Save", command=save,
                    width=160, color=COLORS['success']).pack(side='left', padx=8)
        make_button(btn_frame, "Cancel", command=dialog.destroy,
                    width=100, color='#555555').pack(side='left', padx=8)

    def refresh(self):
        if self._soldier:
            self.load_soldier(self._soldier['system_id'])
