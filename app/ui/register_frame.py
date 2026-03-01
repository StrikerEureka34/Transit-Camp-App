"""
Soldier Registration frame – comprehensive form with QR generation.
"""
import customtkinter as ctk

from app.config import (COLORS, FONT_FAMILY, FONT_SIZE_MD, FONT_SIZE_LG,
                        RANKS, DISPATCH_MODES, FONT_SIZE_XL)
from app.ui.components.styled_widgets import (
    make_label, make_entry, make_button, make_option_menu, CardFrame, MessageBox,
    DatePickerEntry, TimePickerEntry,
)
from app.ui.components.qr_print_dialog import QRPrintDialog
from app.utils.helpers import get_date_str, get_time_str, calculate_stay_duration


class RegisterFrame(ctk.CTkFrame):
    """Soldier registration form."""

    def __init__(self, parent, app_controller):
        super().__init__(parent, fg_color=COLORS['bg_primary'])
        self.ctrl = app_controller
        self.entries: dict = {}
        self._build_ui()

    # ── UI Construction ───────────────────────────────────────────────────

    def _build_ui(self):
        # Header
        header = ctk.CTkFrame(self, fg_color=COLORS['header_bg'], corner_radius=0, height=65)
        header.pack(fill='x')
        header.pack_propagate(False)
        make_label(header, "REGISTER NEW SOLDIER", size=FONT_SIZE_XL, bold=True,
                   color=COLORS['accent']).pack(side='left', padx=25, pady=12)

        # Scrollable body
        body = ctk.CTkScrollableFrame(self, fg_color=COLORS['bg_primary'])
        body.pack(fill='both', expand=True, padx=15, pady=10)

        # ── Section: Personal Details ─────────────────────────────────────
        self._section(body, "Personal Details")

        row1 = ctk.CTkFrame(body, fg_color='transparent')
        row1.pack(fill='x', padx=10, pady=5)

        self._add_field(row1, 'army_no', 'Army No *', side='left')
        self._add_rank_field(row1, side='left')
        self._add_field(row1, 'name', 'Name *', side='left')

        row2 = ctk.CTkFrame(body, fg_color='transparent')
        row2.pack(fill='x', padx=10, pady=5)

        self._add_field(row2, 'fmn', 'Fmn (Formation)', side='left')
        self._add_field(row2, 'identity_card_no', 'Identity Card No', side='left')
        self._add_field(row2, 'mobile_no', 'Mobile No *', side='left')

        # ── Section: Visit Details ────────────────────────────────────────
        self._section(body, "Visit Details")

        row3 = ctk.CTkFrame(body, fg_color='transparent')
        row3.pack(fill='x', padx=10, pady=5)

        self._add_date_field(row3, 'reporting_date', 'Reporting Date *',
                             side='left', default=get_date_str())
        self._add_time_field(row3, 'reporting_time', 'Reporting Time *',
                             side='left', default=get_time_str())
        self._add_date_field(row3, 'despatch_date', 'Despatch Date', side='left')

        row4 = ctk.CTkFrame(body, fg_color='transparent')
        row4.pack(fill='x', padx=10, pady=5)

        self._add_time_field(row4, 'despatch_time', 'Despatch Time', side='left')
        self._add_stay_field(row4, side='left')
        self._add_dispatch_field(row4, side='left')

        row5 = ctk.CTkFrame(body, fg_color='transparent')
        row5.pack(fill='x', padx=10, pady=5)

        self._add_field(row5, 'bed_no', 'Bed No', side='left')
        self._add_field(row5, 'remark', 'Remark', side='left', width=450)

        # ── Buttons ───────────────────────────────────────────────────────
        btn_frame = ctk.CTkFrame(body, fg_color='transparent')
        btn_frame.pack(fill='x', padx=10, pady=20)

        make_button(btn_frame, "✅  Register & Generate QR",
                    command=self._submit, width=280, height=50,
                    font_size=16, color=COLORS['success']).pack(side='left', padx=10)

        make_button(btn_frame, "🗑  Clear Form",
                    command=self._clear, width=160, height=50,
                    color='#555555').pack(side='left', padx=10)

    # ── Field Helpers ─────────────────────────────────────────────────────

    def _section(self, parent, title):
        frame = ctk.CTkFrame(parent, fg_color='transparent')
        frame.pack(fill='x', padx=10, pady=(15, 5))
        make_label(frame, title, size=FONT_SIZE_LG, bold=True,
                   color=COLORS['accent']).pack(anchor='w')
        sep = ctk.CTkFrame(frame, height=2, fg_color=COLORS['border'])
        sep.pack(fill='x', pady=(3, 0))

    def _add_field(self, parent, key, label, side='left', default='', width=240):
        container = ctk.CTkFrame(parent, fg_color='transparent')
        container.pack(side=side, padx=8, pady=4, anchor='n')

        make_label(container, label, size=12, bold=True).pack(anchor='w')
        entry = make_entry(container, width=width)
        entry.pack(anchor='w', pady=(2, 0))
        if default:
            entry.insert(0, default)
        self.entries[key] = entry

    def _add_date_field(self, parent, key, label, side='left', default=''):
        container = ctk.CTkFrame(parent, fg_color='transparent')
        container.pack(side=side, padx=8, pady=4, anchor='n')

        make_label(container, label, size=12, bold=True).pack(anchor='w')
        picker = DatePickerEntry(container, width=240, default=default,
                                 on_change=self._auto_calc_duration)
        picker.pack(anchor='w', pady=(2, 0))
        self.entries[key] = picker

    def _add_time_field(self, parent, key, label, side='left', default=''):
        container = ctk.CTkFrame(parent, fg_color='transparent')
        container.pack(side=side, padx=8, pady=4, anchor='n')

        make_label(container, label, size=12, bold=True).pack(anchor='w')
        picker = TimePickerEntry(container, width=240, default=default,
                                 on_change=self._auto_calc_duration)
        picker.pack(anchor='w', pady=(2, 0))
        self.entries[key] = picker

    def _add_stay_field(self, parent, side='left'):
        container = ctk.CTkFrame(parent, fg_color='transparent')
        container.pack(side=side, padx=8, pady=4, anchor='n')

        make_label(container, "Stay Duration (auto)", size=12, bold=True).pack(anchor='w')
        entry = make_entry(container, width=240)
        entry.pack(anchor='w', pady=(2, 0))
        entry.configure(state='disabled')
        self.entries['stay_duration'] = entry

    def _add_rank_field(self, parent, side='left'):
        container = ctk.CTkFrame(parent, fg_color='transparent')
        container.pack(side=side, padx=8, pady=4, anchor='n')

        make_label(container, "Rank *", size=12, bold=True).pack(anchor='w')
        var = ctk.StringVar(value=RANKS[0])
        menu = make_option_menu(container, RANKS, variable=var, width=240)
        menu.pack(anchor='w', pady=(2, 0))
        self.entries['rank'] = var

    def _add_dispatch_field(self, parent, side='left'):
        container = ctk.CTkFrame(parent, fg_color='transparent')
        container.pack(side=side, padx=8, pady=4, anchor='n')

        make_label(container, "Mode of Dispatch", size=12, bold=True).pack(anchor='w')
        var = ctk.StringVar(value='')
        modes = [''] + DISPATCH_MODES
        menu = make_option_menu(container, modes, variable=var, width=240)
        menu.pack(anchor='w', pady=(2, 0))
        self.entries['mode_of_dispatch'] = var

    # ── Auto-calculate stay duration ──────────────────────────────────────

    def _auto_calc_duration(self):
        """Called whenever a date or time picker changes value."""
        data = self._get_form_data()
        r_date = data.get('reporting_date', '')
        r_time = data.get('reporting_time', '')
        d_date = data.get('despatch_date', '')
        d_time = data.get('despatch_time', '')

        entry = self.entries.get('stay_duration')
        if not isinstance(entry, ctk.CTkEntry):
            return

        if r_date and r_time and d_date and d_time:
            dur = calculate_stay_duration(r_date, r_time, d_date, d_time)
            entry.configure(state='normal')
            entry.delete(0, 'end')
            if dur:
                entry.insert(0, dur)
            entry.configure(state='disabled')
        else:
            entry.configure(state='normal')
            entry.delete(0, 'end')
            entry.configure(state='disabled')

    # ── Actions ───────────────────────────────────────────────────────────

    def _get_form_data(self) -> dict:
        data = {}
        for key, widget in self.entries.items():
            if isinstance(widget, ctk.StringVar):
                data[key] = widget.get()
            elif hasattr(widget, 'get'):
                val = widget.get()
                data[key] = val.strip() if isinstance(val, str) else val
            else:
                data[key] = ''
        return data

    def _submit(self):
        from app.services.soldier_service import SoldierService
        svc = SoldierService()
        data = self._get_form_data()

        # Validate despatch date is after reporting date if both provided
        if data.get('despatch_date') and data.get('despatch_time'):
            dur = calculate_stay_duration(
                data.get('reporting_date', ''), data.get('reporting_time', ''),
                data.get('despatch_date', ''), data.get('despatch_time', ''),
            )
            if dur == 'Invalid dates':
                MessageBox(self.winfo_toplevel(), "Validation Error",
                           "Despatch date/time must be after reporting date/time.",
                           msg_type='error')
                return

        user_id = self.ctrl.auth.user_id
        username = self.ctrl.auth.username

        ok, msg, system_id = svc.register_soldier(data, user_id, username)
        if not ok:
            MessageBox(self.winfo_toplevel(), "Validation Error", msg, msg_type='error')
            return

        # Show success + auto-trigger Windows print dialog for QR label
        soldier = svc.get_soldier_by_system_id(system_id)
        qr_path = soldier.get('qr_code_path', '') if soldier else ''

        MessageBox(self.winfo_toplevel(), "Success", msg, msg_type='success')

        if qr_path:
            # Auto-send to Windows print dialog
            self._auto_print(qr_path)
            # Also show QR preview
            self.after(400, lambda: QRPrintDialog(
                self.winfo_toplevel(), qr_path, system_id))

        self._clear()

    def _auto_print(self, label_path: str):
        """Send QR label directly to Windows print dialog."""
        import os, sys
        if not os.path.exists(label_path):
            return
        try:
            if sys.platform == 'win32':
                os.startfile(label_path, 'print')
            else:
                from app.utils.helpers import open_file_external
                open_file_external(label_path)
        except OSError:
            pass  # QRPrintDialog will still appear as fallback

    def _clear(self):
        for key, widget in self.entries.items():
            if isinstance(widget, ctk.StringVar):
                if key == 'rank':
                    widget.set(RANKS[0])
                else:
                    widget.set('')
            elif isinstance(widget, ctk.CTkEntry):
                # stay_duration is disabled – temporarily enable to clear
                try:
                    widget.configure(state='normal')
                except Exception:
                    pass
                widget.delete(0, 'end')
                if key == 'reporting_date':
                    widget.insert(0, get_date_str())
                elif key == 'reporting_time':
                    widget.insert(0, get_time_str())
                if key == 'stay_duration':
                    try:
                        widget.configure(state='disabled')
                    except Exception:
                        pass
            elif hasattr(widget, 'delete') and hasattr(widget, 'insert'):
                widget.delete(0, 'end')
                if key == 'reporting_date':
                    widget.insert(0, get_date_str())
                elif key == 'reporting_time':
                    widget.insert(0, get_time_str())

    def refresh(self):
        """Called when navigating to this frame."""
        for key in ('reporting_date', 'reporting_time'):
            widget = self.entries.get(key)
            if widget and hasattr(widget, 'delete') and hasattr(widget, 'insert'):
                widget.delete(0, 'end')
                widget.insert(0, get_date_str() if key == 'reporting_date' else get_time_str())

