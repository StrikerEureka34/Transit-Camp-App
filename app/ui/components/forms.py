"""
Boxes and pop-ups for visits and soldier details, shared by several screens.
"""
import customtkinter as ctk

from app.config import COLORS, DISPATCH_MODES, RANKS
from app.services.soldier_service import SoldierService, bed_key
from app.ui.components.styled_widgets import (
    DateBox, ModalDialog, add_field, make_button, make_entry, make_label, make_option_menu)
from app.utils.helpers import get_date_str, get_time_str


def bed_note(beds: dict, typed: str) -> tuple[str, str]:
    """(text, color) to show under the bed box. It informs; it never stops a save."""
    bed, total = bed_key(typed), beds['total']
    free = f"{beds['free']} of {total} free." if total else ''
    if total and not beds['free'] and not bed:
        return f"All {total} beds are taken.", COLORS['amber']
    if not bed:
        return f"No bed yet. {free}".strip(), COLORS['quiet']
    if bed in beds['taken']:
        other = f" Bed {beds['next']} is free." if beds['next'] else ''
        return f"Taken by {beds['taken'][bed]}.{other}", COLORS['amber']
    if total and not (bed.isdecimal() and 1 <= int(bed) <= total):
        return "Not on the bed list, but you can use it.", COLORS['amber']
    return free or "This bed is free.", COLORS['quiet']


class VisitFields(ctk.CTkFrame):
    """Arrival, bed and plans, with the usual answers filled in. For an existing visit,
    also when and how they left."""

    def __init__(self, parent, visit: dict | None = None, on_enter=None):
        super().__init__(parent, fg_color='transparent')
        self.visit = visit
        self.boxes: dict = {}
        rows = [ctk.CTkFrame(self, fg_color='transparent') for _ in range(3 if visit else 2)]
        for row in rows:
            row.pack(anchor='w', pady=(0, 12))
        b = self.boxes
        b['reporting_date'] = add_field(rows[0], "Arrived on", DateBox)
        b['reporting_time'] = add_field(rows[0], "Time", lambda p: make_entry(p, 120), "0800 or 08:00")
        b['bed_no'] = add_field(rows[0], "Bed", lambda p: make_entry(p, 120), "")
        b['expected_date'] = add_field(rows[1], "Expected to leave", DateBox)
        b['remark'] = add_field(rows[1], "Remark", lambda p: make_entry(p, 420))
        if visit:
            b['despatch_date'] = add_field(rows[2], "Left on", DateBox, "Blank if still in camp")
            b['despatch_time'] = add_field(rows[2], "Time", lambda p: make_entry(p, 120))
            self.mode = ctk.StringVar(value=visit.get('mode_of_dispatch') or '')
            add_field(rows[2], "Travelled by", lambda p: make_option_menu(p, ['', *DISPATCH_MODES], self.mode, 180))
        b['bed_no'].bind('<KeyRelease>', lambda e: self._show_bed_note())
        for box in b.values():
            if on_enter:
                getattr(box, 'entry', box).bind('<Return>', lambda e: on_enter())
        self.reset()

    def _set(self, key, text):
        box = self.boxes[key]
        if isinstance(box, DateBox):
            box.set(text)
        else:
            box.delete(0, 'end')
            box.insert(0, text)

    def reset(self):
        """Back to the saved visit, or to a new arrival right now in the first free bed."""
        old = self.visit or {'reporting_date': get_date_str(), 'reporting_time': get_time_str()}
        for key in self.boxes:
            self._set(key, old.get(key) or '')
        if self.visit and not old.get('despatch_date'):
            self._set('despatch_time', '')
        self._suggested = ''
        self.update_beds()

    def update_beds(self):
        """Look at the beds again. A suggestion nobody changed follows the free beds."""
        self.beds = SoldierService().beds(self.visit['id'] if self.visit else None)
        if not self.visit and self.boxes['bed_no'].get().strip() == self._suggested:
            self._suggested = self.beds['next']
            self._set('bed_no', self._suggested)
        self._show_bed_note()

    def _show_bed_note(self):
        text, color = bed_note(self.beds, self.boxes['bed_no'].get())
        self.boxes['bed_no'].hint.configure(text=text, text_color=color)

    def values(self) -> dict:
        data = {key: box.get().strip() for key, box in self.boxes.items()}
        if self.visit:
            data['mode_of_dispatch'] = self.mode.get()
        return data


class DetailFields(ctk.CTkFrame):
    """Army No, rank, name and contact details."""

    def __init__(self, parent, on_enter=None):
        super().__init__(parent, fg_color='transparent')
        rows = [ctk.CTkFrame(self, fg_color='transparent') for _ in range(2)]
        for row in rows:
            row.pack(anchor='w', pady=(0, 12))
        self.rank = ctk.StringVar(value=RANKS[0])
        self.boxes = {'army_no': add_field(rows[0], "Army No", make_entry)}
        add_field(rows[0], "Rank", lambda p: make_option_menu(p, RANKS, self.rank, 140))
        self.boxes['name'] = add_field(rows[0], "Name", lambda p: make_entry(p, 320))
        self.boxes['fmn'] = add_field(rows[1], "Unit or formation", make_entry)
        self.boxes['mobile_no'] = add_field(rows[1], "Mobile", make_entry)
        self.boxes['identity_card_no'] = add_field(rows[1], "Identity card", make_entry)
        for box in self.boxes.values():
            if on_enter:
                box.bind('<Return>', lambda e: on_enter())

    def set(self, soldier: dict):
        self.rank.set(soldier.get('rank') or RANKS[0])
        for key, box in self.boxes.items():
            box.delete(0, 'end')
            box.insert(0, soldier.get(key) or '')

    def values(self) -> dict:
        return {'rank': self.rank.get(), **{key: box.get().strip() for key, box in self.boxes.items()}}


class _EditDialog(ModalDialog):
    """Fields, one line for problems, Save and Cancel."""

    def __init__(self, ctrl, title, subtitle, on_saved):
        super().__init__(ctrl, title)
        self.ctrl, self.on_saved = ctrl, on_saved
        make_label(self, title, size=22, heading=True).pack(anchor='w', padx=28, pady=(22, 0))
        make_label(self, subtitle, color=COLORS['quiet']).pack(anchor='w', padx=28, pady=(0, 14))
        self.fields = self.make_fields()
        self.fields.pack(anchor='w', padx=28)
        self.problem = make_label(self, "", color=COLORS['red'], wraplength=640)
        self.problem.pack(anchor='w', padx=28)
        row = ctk.CTkFrame(self, fg_color='transparent')
        row.pack(anchor='w', padx=28, pady=(6, 24))
        make_button(row, "Save", self._save, main=True).pack(side='left', padx=(0, 10))
        make_button(row, "Cancel", self.destroy).pack(side='left')
        self._fit()

    def _save(self):
        try:
            ok, msg = self.save(self.fields.values(), self.ctrl.auth.user_id, self.ctrl.auth.username)
        except Exception as e:
            ok, msg = False, f"Not saved. {e}"
        if not ok:
            self.problem.configure(text=msg)
            return
        self.destroy()
        self.on_saved()


class EditVisit(_EditDialog):
    def __init__(self, ctrl, visit, who, on_saved):
        self.visit = visit
        super().__init__(ctrl, "Edit visit", who, on_saved)

    def make_fields(self):
        return VisitFields(self, self.visit, on_enter=self._save)

    def save(self, values, *user):
        return SoldierService().update_visit(self.visit['id'], values, *user)


class EditDetails(_EditDialog):
    def __init__(self, ctrl, soldier, on_saved):
        self.soldier = soldier
        super().__init__(ctrl, "Edit details", soldier['system_id'], on_saved)

    def make_fields(self):
        fields = DetailFields(self, on_enter=self._save)
        fields.set(self.soldier)
        return fields

    def save(self, values, *user):
        return SoldierService().update_soldier(self.soldier['id'], values, *user)
