"""
One soldier: the visit happening now, their details, visits booked and earlier visits.
"""
import customtkinter as ctk

from app.config import COLORS
from app.services.qr_service import QRService
from app.services.soldier_service import SoldierService, is_open, unit_and_fmn
from app.ui.coming_frame import booking_line
from app.ui.components.forms import AddPastVisit, BookVisit, EditDetails, EditVisit
from app.ui.components.qr_print_dialog import QRPrintDialog
from app.ui.components.styled_widgets import MessageBox, Table, make_button, make_label, make_link, make_title
from app.ui.in_camp_frame import expected_cell
from app.utils.helpers import days_between, print_file, short_date


class SoldierDetailFrame(ctk.CTkFrame):
    def __init__(self, parent, app_controller):
        super().__init__(parent, fg_color='transparent')
        self.ctrl = app_controller
        self.system_id = ''
        self.soldier: dict = {}

    def refresh(self):
        svc = SoldierService()
        self.soldier = s = svc.get_soldier_by_system_id(self.system_id)
        visits = svc.get_visits(s['id'])
        current = next((v for v in visits if is_open(v)), None)
        old = self.winfo_children()
        # Built behind the page showing, which goes only when this one is drawn: it appears in one piece
        self.page = page = ctk.CTkFrame(self, fg_color='transparent')

        make_link(page, "Back", self.ctrl.go_back).pack(anchor='w')
        top = ctk.CTkFrame(page, fg_color='transparent')
        top.pack(fill='x', pady=(4, 0))
        name = ctk.CTkFrame(top, fg_color='transparent')
        name.pack(side='left')
        make_title(name, self.who).pack(anchor='w')
        make_label(name, ".  ".join(filter(None, (unit_and_fmn(s), f"Army No {s['army_no']}"))),
                   size=16, color=COLORS['quiet']).pack(anchor='w')
        if s['check_note']:
            flag = ctk.CTkFrame(name, fg_color='transparent')
            flag.pack(anchor='w', pady=(4, 0))
            make_label(flag, f"Check: {s['check_note']}", size=16, bold=True, color=COLORS['red']).pack(side='left')
            make_link(flag, "Clear", self._clear_flag).pack(side='left', padx=(12, 0))
        if current:
            make_button(top, "Mark left", lambda: self.ctrl.mark_left(current['id'], self.who),
                        main=True, width=150, height=46).pack(side='right')
            self._now(current)
        else:
            make_button(top, "New arrival", lambda: self.ctrl.show_register(s),
                        main=True, width=150, height=46).pack(side='right')

        lower = ctk.CTkFrame(page, fg_color='transparent')
        lower.pack(fill='both', expand=True, pady=(20, 0))
        self._details(lower)
        self._earlier(lower, [v for v in visits if not is_open(v)])
        page.place(x=0, y=0, relwidth=1, relheight=1)
        if old:
            page.lower(old[0])          # just below the old page: lower() alone also goes under the frame's own background
        if not self.ctrl._switching:      # changing screen draws it anyway, behind the last screen
            self.update()
        for w in old:
            w.destroy()

    @property
    def who(self):
        return f"{self.soldier['rank']} {self.soldier['name']}"

    def _now(self, visit):
        strip = ctk.CTkFrame(self.page, fg_color=COLORS['paper'], corner_radius=0,
                             border_width=1, border_color=COLORS['line'])
        strip.pack(fill='x', pady=(16, 0))
        # The button first, so a long remark cannot push it out
        make_button(strip, "Edit visit", lambda: self._edit_visit(visit)).pack(side='right', padx=20)
        visit = {**visit, 'late': days_between(visit['expected_date'])}
        expected = expected_cell(visit)
        text, color = expected if isinstance(expected, tuple) else (expected, None)
        if visit['late'] is not None and visit['late'] >= 0:
            text = f"{short_date(visit['expected_date'])}.  {text}"
        for label, value, color in (("Bed", visit['bed_no'] or "No bed", None),
                                    ("Arrived", f"{short_date(visit['reporting_date'])}, {visit['reporting_time']}", None),
                                    ("Days in camp", days_between(visit['reporting_date']), None),
                                    ("Expected to leave", text, color),
                                    ("Remark", visit['remark'], None)):
            if value in ('', None):
                continue
            cell = ctk.CTkFrame(strip, fg_color='transparent')
            cell.pack(side='left', padx=(20, 22), pady=12)
            make_label(cell, label, size=13, color=COLORS['quiet']).pack(anchor='w')
            make_label(cell, str(value), size=19, bold=True, color=color).pack(anchor='w')

    def _details(self, parent):
        s = self.soldier
        box = ctk.CTkFrame(parent, fg_color='transparent')
        box.pack(side='left', anchor='n', padx=(0, 40))
        make_label(box, "Details", size=20, heading=True).pack(anchor='w', pady=(0, 6))
        for label, value in (("Mobile", s['mobile_no']), ("Identity card", s['identity_card_no']),
                             ("Record ID", s['system_id'])):
            row = ctk.CTkFrame(box, fg_color='transparent')
            row.pack(anchor='w', pady=2)
            make_label(row, label, color=COLORS['quiet'], width=120).pack(side='left')
            make_label(row, value or "Not recorded", size=16).pack(side='left')
        row = ctk.CTkFrame(box, fg_color='transparent')
        row.pack(anchor='w', pady=(14, 0))
        make_button(row, "Edit details", lambda: EditDetails(self.ctrl, s, self.refresh), width=110).pack(side='left')
        make_button(row, "Print label", self._print_label, width=110).pack(side='left', padx=8)
        make_button(row, "Show label", self._show_label, width=110).pack(side='left')

    def _earlier(self, parent, visits):
        box = ctk.CTkFrame(parent, fg_color='transparent')
        box.pack(side='left', fill='both', expand=True)
        head = ctk.CTkFrame(box, fg_color='transparent')
        head.pack(fill='x', pady=(0, 6))
        make_label(head, "Earlier visits", size=20, heading=True).pack(side='left')
        make_button(head, "Book a visit", lambda: BookVisit(self.ctrl, self.soldier, self.refresh),
                    width=120).pack(side='right')
        make_button(head, "Add past visit", lambda: AddPastVisit(self.ctrl, self.soldier, self.refresh),
                    width=120).pack(side='right', padx=8)
        for b in SoldierService().bookings(self.soldier['id']):
            line = ctk.CTkFrame(box, fg_color='transparent')
            line.pack(anchor='w', pady=(0, 6))
            make_label(line, booking_line(b), size=16, bold=True).pack(side='left')
            make_link(line, "Edit", lambda b=b: BookVisit(self.ctrl, self.soldier, self.refresh, b)).pack(side='left', padx=(10, 0))
        self.table = Table(box, [("Arrived", 13), ("Left", 13), ("Days", 6), ("Bed", 15), ("Travelled by", 13)],
                           buttons_width=100, empty="No earlier visits.")
        self.table.pack(fill='both', expand=True)
        self.table.show([{
            'cells': [short_date(v['reporting_date']), short_date(v['despatch_date']),
                      '' if (n := days_between(v['reporting_date'], v['despatch_date'])) is None else n,
                      v['bed_no'] or '', v['mode_of_dispatch'] or ''],
            'buttons': [("Edit", lambda v=v: self._edit_visit(v))],
        } for v in visits])

    # ── Actions ───────────────────────────────────────────────────────────

    def _clear_flag(self):
        SoldierService().clear_flag(self.soldier['id'], self.ctrl.auth.user_id, self.ctrl.auth.username)
        self.refresh()

    def _edit_visit(self, visit):
        EditVisit(self.ctrl, visit, self.who, self.refresh)

    def _fresh_label(self) -> str:
        """Redrawn every time, so it always matches the current details."""
        return SoldierService().regenerate_qr(self.system_id)

    def _show_label(self):
        QRPrintDialog(self.ctrl, self._fresh_label(), self.system_id)

    def _print_label(self):
        if not print_file(QRService.print_path(self._fresh_label())):
            MessageBox(self.ctrl, "Could not print", "Windows could not open the print window.")
