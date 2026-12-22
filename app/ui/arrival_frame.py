"""
A soldier who is already on record arrives again.
"""
import customtkinter as ctk

from app.config import COLORS
from app.services.soldier_service import SoldierService, unit_and_fmn
from app.ui.components.forms import AddPastVisit, BookVisit, EditDetails, VisitFields, bed_taken
from app.ui.components.styled_widgets import ScrollPage, make_button, make_label, make_link, make_title
from app.utils.helpers import short_date


class ArrivalFrame(ctk.CTkFrame):
    def __init__(self, parent, app_controller):
        super().__init__(parent, fg_color='transparent')
        self.ctrl = app_controller
        self.soldier: dict = {}
        self.booking: dict | None = None
        make_link(self, "Back", self.ctrl.go_back).pack(anchor='w')
        self.title = make_title(self, "")
        self.title.pack(anchor='w', pady=(4, 0))
        line = ctk.CTkFrame(self, fg_color='transparent')
        line.pack(anchor='w', pady=(0, 18))
        self.about = make_label(line, "", color=COLORS['quiet'])
        self.about.pack(side='left', padx=(0, 10))
        make_link(line, "Edit details", self._edit).pack(side='left')
        make_link(line, "Add past visit", lambda: AddPastVisit(self.ctrl, self.soldier, self._show_soldier)).pack(side='left')
        make_link(line, "Book a visit", lambda: BookVisit(self.ctrl, self.soldier, self._show_soldier)).pack(side='left')

        page = ScrollPage(self)
        page.pack(fill='both', expand=True)
        self.fields = VisitFields(page, on_enter=self.save)
        self.fields.pack(anchor='w')
        self.problem = make_label(page, "", color=COLORS['red'])
        self.problem.pack(anchor='w')
        row = ctk.CTkFrame(page, fg_color='transparent')
        row.pack(anchor='w', pady=(4, 0))
        self.save_button = make_button(row, "Save arrival", self.save, main=True, width=170, height=46)
        self.save_button.pack(side='left', padx=(0, 10))
        make_button(row, "Cancel", self.ctrl.go_back, height=46).pack(side='left')

    def open(self, soldier: dict):
        self.soldier = soldier
        self.fields.rank = soldier['rank']
        self.fields.reset()
        svc = SoldierService()
        self.booking = svc.next_booking(soldier['id'])       # what they came on fills in the choices
        self.fields.start(self.booking or svc.starting_values(soldier['id']))
        self.problem.configure(text="")
        self._show_soldier()

    def _show_soldier(self):
        s = self.soldier
        self.title.configure(text=f"Arrival: {s['rank']} {s['name']}")
        about = [unit_and_fmn(s), f"Army No {s['army_no']}"]
        visits = SoldierService().get_visits(s['id'])
        if visits:
            about.append(f"Last here {short_date(visits[0]['despatch_date'])}")
        if self.booking:
            about.append(f"Booked for {short_date(self.booking['reporting_date'])}")
        self.about.configure(text=".  ".join(filter(None, about)) + ".")

    def _edit(self):
        def saved():
            self.soldier = SoldierService().get_soldier_by_id(self.soldier['id'])
            self.fields.set_rank(self.soldier['rank'])
            self._show_soldier()
        EditDetails(self.ctrl, self.soldier, saved)

    def save(self, checked=False):
        if not checked and bed_taken(self.ctrl, self.fields, lambda: self.save(True)):
            return
        s, values = self.soldier, self.fields.values()
        try:
            ok, msg = SoldierService().add_visit({**values, 'soldier_id': s['id']}, self.ctrl.auth.user_id,
                                                 self.ctrl.auth.username, self.booking and self.booking['id'])
        except Exception as e:
            ok, msg = False, f"Not saved. {e}"
        if not ok:
            self.problem.configure(text=msg)
            return
        self.ctrl.show_frame('home')
        self.ctrl.notify_arrival(s, values['bed_no'])

    def refresh(self):
        self.fields.update_beds()
        # Enter saves straight away when everything filled in is right
        self.fields.bed._entry.focus_set()
