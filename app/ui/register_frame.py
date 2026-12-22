"""
A soldier who has never been here before, or, after Fill in, someone already on record.
"""
import customtkinter as ctk

from app.config import COLORS
from app.services.qr_service import QRService
from app.services.soldier_service import SoldierService, unit_and_fmn
from app.ui.components.forms import AddPastVisit, BookVisit, DetailFields, VisitFields, bed_taken
from app.ui.components.qr_print_dialog import QRPrintDialog
from app.ui.components.styled_widgets import MessageBox, ScrollPage, make_button, make_label, make_link, make_title
from app.utils.helpers import print_file, short_date
from app.utils.validators import normalise_army_no


class RegisterFrame(ctk.CTkFrame):
    def __init__(self, parent, app_controller):
        super().__init__(parent, fg_color='transparent')
        self.ctrl = app_controller
        make_title(self, "Register a soldier").pack(anchor='w')
        self.note = make_label(self, "", color=COLORS['quiet'])
        self.note.pack(anchor='w', pady=(0, 10))
        # Shown when the Army No typed is already on record
        self.found = ctk.CTkFrame(self, fg_color='transparent')
        self.found_text = make_label(self.found, "", bold=True)
        self.found_text.pack(side='left')
        self.found_button = make_button(self.found, "Fill in", None, main=True, width=150)
        self.found_button.pack(side='left', padx=(12, 0))
        # Shown when the form is filled in from someone's record
        self.record = ctk.CTkFrame(self, fg_color='transparent')
        make_link(self.record, "Add past visit", lambda: AddPastVisit(self.ctrl, self.existing, self._show_record)).pack(side='left')
        make_link(self.record, "Book a visit", lambda: BookVisit(self.ctrl, self.existing, self._show_record)).pack(side='left')
        self.existing = self.booking = None
        # The buttons before the form, so a short window shortens the form and not them
        row = ctk.CTkFrame(self, fg_color='transparent')
        row.pack(side='bottom', anchor='w', pady=(4, 0))
        self.problem = make_label(self, "", color=COLORS['red'])
        self.problem.pack(side='bottom', anchor='w')
        page = ScrollPage(self)
        page.pack(fill='both', expand=True)
        self.details = DetailFields(page, on_enter=self.save, on_rank=lambda rank: self.visit.set_rank(rank))
        self.details.pack(anchor='w')
        self.details.boxes['army_no'].bind('<FocusOut>', lambda e: self._look_up(), add='+')
        self.visit = VisitFields(page, on_enter=self.save)
        self.visit.pack(anchor='w', pady=(8, 0))
        make_button(row, "Register", self.save, main=True, width=170, height=46).pack(side='left', padx=(0, 10))
        make_button(row, "Clear", self.clear, height=46).pack(side='left')
        self.clear()

    def clear(self, army_no=''):
        self.existing = self.booking = None
        self.found.pack_forget()
        self.record.pack_forget()
        self.details.set({'army_no': army_no})
        self.visit.rank = self.details.rank.get()
        self.visit.reset()
        self.visit.start(SoldierService().starting_values(None))
        self.problem.configure(text="")
        self.note.configure(text=f"No record for {army_no} yet. Fill in the rest to register them." if army_no
                            else "Only Army No, rank and name are needed.")
        self.details.boxes['name' if army_no else 'army_no'].focus_set()

    # ── Someone already on record ─────────────────────────────────────────

    def _look_up(self):
        """Offer what is on record for the Army No typed: Fill in, or their page if they are in camp."""
        svc, number = SoldierService(), self.details.boxes['army_no'].get().strip()
        s = svc.find(number) if number else None
        if self.existing and (not s or s['id'] != self.existing['id']):
            self.existing = self.booking = None         # a different person: none of their details
            self.record.pack_forget()
            self.details.set({'army_no': number})
            self.visit.set_rank(self.details.rank.get())
            self.note.configure(text="Only Army No, rank and name are needed.")
        if not s or self.existing:
            self.found.pack_forget()
            return
        here = svc.open_visit(s['id'])
        who = f"{s['rank']} {s['name']}" + (f", {unit_and_fmn(s)}" if unit_and_fmn(s) else "")
        if here:
            text = f"On record: {who}. In camp now" + (f", {here['bed_no']}." if here['bed_no'] else ".")
            self.found_button.configure(text="Open their page", command=lambda: (self.clear(), self.ctrl.open_soldier(s)))
        else:
            text = f"On record: {who}."
            self.found_button.configure(text="Fill in", command=lambda: self._fill(s))
        self.found_text.configure(text=text)
        self.found.pack(anchor='w', pady=(0, 10), after=self.note)

    def open_record(self, s: dict):
        """Someone on record arrives again, after a scan or New arrival: the form, filled in from their record.
        A form already started for them stays as it is; one started for someone else is put aside."""
        if self.existing and self.existing['id'] == s['id']:
            return
        if self._typed():
            self.ctrl.notify("The form you were filling in was cleared.", ("Bring it back", self._put_aside()))
        self.clear()
        self._fill(s)

    def _put_aside(self):
        """What is in the form now, and a way to bring it back."""
        values, existing, booking = {**self.details.values(), **self.visit.values()}, self.existing, self.booking

        def bring_back():
            self.clear()
            self.existing, self.booking = existing, booking
            self.details.set(values)
            self.visit.set_rank(values['rank'])
            for key in self.visit.boxes:
                self.visit._set(key, values[key])
            self.visit.start(values)
            self.visit.set_bed(values['bed_no'])
            if existing:
                self._show_record()
            self.ctrl.show_frame('register')
        return bring_back

    def _fill(self, s: dict):
        """Their details, and the choices of their booking or of their last visit."""
        svc = SoldierService()
        self.existing, self.booking = s, svc.next_booking(s['id'])
        self.details.set(s)
        self.visit.set_rank(s['rank'])
        self.visit.start(self.booking or svc.starting_values(s['id']))
        self.found.pack_forget()
        self.problem.configure(text="")
        self._show_record()
        self.visit.bed._entry.focus_set()

    def _show_record(self):
        """What the form was filled in from, and the links for their other visits."""
        visits = SoldierService().get_visits(self.existing['id'])
        parts = ["Filled in from their record"]
        if visits and visits[0]['despatch_date']:
            parts.append(f"Last here {short_date(visits[0]['despatch_date'])}")
        if self.booking:
            parts.append(f"Booked for {short_date(self.booking['reporting_date'])}")
        self.note.configure(text=".  ".join(parts) + ". Register adds a new visit for them.")
        self.record.pack(anchor='w', pady=(0, 8), after=self.note)

    def save(self, checked=False):
        if not checked and bed_taken(self.ctrl, self.visit, lambda: self.save(True)):
            return
        svc, data = SoldierService(), {**self.details.values(), **self.visit.values()}
        user = (self.ctrl.auth.user_id, self.ctrl.auth.username)
        again = self.existing and normalise_army_no(data['army_no']) == normalise_army_no(self.existing['army_no'])
        try:
            if again:
                ok, msg = svc.arrive_again(self.existing['id'], data, *user, self.booking and self.booking['id'])
                system_id = self.existing['system_id']
            else:
                ok, msg, system_id = svc.register_soldier(data, *user)
        except Exception as e:
            ok, msg, system_id = False, f"Not saved. {e}", None
        if not ok and system_id and not again:
            self._look_up()
            msg = "This Army No is already on record."
        if not ok:
            self.problem.configure(text=msg)
            return
        self.clear()
        self.ctrl.show_frame('home')
        soldier = svc.get_soldier_by_system_id(system_id)
        self.ctrl.notify_arrival(soldier, data['bed_no'])
        if again:
            return          # they have a label already
        if not soldier['qr_code_path']:
            MessageBox(self.ctrl, "Registered, but no label", msg)
            return
        # Open the Windows print window for the code; the label itself stays on screen
        print_file(QRService.print_path(soldier['qr_code_path']))
        QRPrintDialog(self.ctrl, soldier['qr_code_path'], system_id)

    def _typed(self) -> bool:
        typed = {**self.details.values(), **self.visit.values()}
        return any(typed[k] for k in ('army_no', 'name', 'unit', 'fmn', 'mobile_no', 'identity_card_no',
                                      'expected_date', 'remark'))

    def refresh(self):
        """A half-filled form is left as it was; an empty one gets the time now."""
        if self._typed():
            self.visit.update_beds()
            if self.existing:               # after a scan: the bed is all that is left to check
                self.visit.bed._entry.focus_set()
        else:
            self.clear()
