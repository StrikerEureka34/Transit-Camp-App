"""
A soldier who has never been here before.
"""
import customtkinter as ctk

from app.config import COLORS
from app.services.qr_service import QRService
from app.services.soldier_service import SoldierService
from app.ui.components.forms import DetailFields, VisitFields, bed_taken
from app.ui.components.qr_print_dialog import QRPrintDialog
from app.ui.components.styled_widgets import (
    ConfirmDialog, MessageBox, ScrollPage, make_button, make_label, make_title)
from app.utils.helpers import print_file


class RegisterFrame(ctk.CTkFrame):
    def __init__(self, parent, app_controller):
        super().__init__(parent, fg_color='transparent')
        self.ctrl = app_controller
        make_title(self, "Register a soldier").pack(anchor='w')
        self.note = make_label(self, "", color=COLORS['quiet'])
        self.note.pack(anchor='w', pady=(0, 10))
        # The buttons before the form, so a short window shortens the form and not them
        row = ctk.CTkFrame(self, fg_color='transparent')
        row.pack(side='bottom', anchor='w', pady=(4, 0))
        self.problem = make_label(self, "", color=COLORS['red'])
        self.problem.pack(side='bottom', anchor='w')
        page = ScrollPage(self)
        page.pack(fill='both', expand=True)
        self.details = DetailFields(page, on_enter=self.save, on_rank=lambda rank: self.visit.set_rank(rank))
        self.details.pack(anchor='w')
        self.visit = VisitFields(page, on_enter=self.save)
        self.visit.pack(anchor='w', pady=(8, 0))
        make_button(row, "Register", self.save, main=True, width=170, height=46).pack(side='left', padx=(0, 10))
        make_button(row, "Clear", self.clear, height=46).pack(side='left')
        self.clear()

    def clear(self, army_no=''):
        self.details.set({'army_no': army_no})
        self.visit.rank = self.details.rank.get()
        self.visit.reset()
        self.visit.start(SoldierService().starting_values(None))
        self.problem.configure(text="")
        self.note.configure(text=f"No record for {army_no} yet. Fill in the rest to register them." if army_no
                            else "Only Army No, rank and name are needed.")
        self.details.boxes['name' if army_no else 'army_no'].focus_set()

    def save(self, checked=False):
        if not checked and bed_taken(self.ctrl, self.visit, lambda: self.save(True)):
            return
        svc, data = SoldierService(), {**self.details.values(), **self.visit.values()}
        try:
            ok, msg, system_id = svc.register_soldier(data, self.ctrl.auth.user_id, self.ctrl.auth.username)
        except Exception as e:
            ok, msg, system_id = False, f"Not saved. {e}", None
        if not ok and system_id:
            self._already_registered(svc.get_soldier_by_system_id(system_id))
            return
        if not ok:
            self.problem.configure(text=msg)
            return
        self.clear()
        self.ctrl.show_frame('home')
        soldier = svc.get_soldier_by_system_id(system_id)
        self.ctrl.notify_arrival(soldier, data['bed_no'])
        if not soldier['qr_code_path']:
            MessageBox(self.ctrl, "Registered, but no label", msg)
            return
        # Open the Windows print window for the code; the label itself stays on screen
        print_file(QRService.print_path(soldier['qr_code_path']))
        QRPrintDialog(self.ctrl, soldier['qr_code_path'], system_id)

    def _already_registered(self, soldier):
        def same_person():
            self.clear()
            self.ctrl.open_soldier(soldier)
        ConfirmDialog(self.ctrl, "Already registered",
                      f"Army No {soldier['army_no']} belongs to {soldier['rank']} {soldier['name']}.\n"
                      "Is this the same person?", same_person, yes="Yes, open", no="No, go back")

    def refresh(self):
        """A half-filled form is left as it was; an empty one gets the time now."""
        typed = {**self.details.values(), **self.visit.values()}
        if any(typed[k] for k in ('army_no', 'name', 'unit', 'fmn', 'mobile_no', 'identity_card_no',
                                  'expected_date', 'remark')):
            self.visit.update_beds()
        else:
            self.clear()
