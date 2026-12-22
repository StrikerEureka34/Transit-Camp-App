"""
Boxes and pop-ups for visits and soldier details, shared by several screens.
"""
import customtkinter as ctk

from app.config import CAME_BY, COLORS, DIRECTIONS, DISPATCH_MODES, LEFT_BY, MOVE_TYPES, RANKS, REMARKS
from app.services.soldier_service import SoldierService, bed_key, rank_group, suggest_bed
from app.ui.components.styled_widgets import (
    ConfirmDialog, DateBox, ModalDialog, add_field, make_button, make_combo, make_entry, make_label, make_option_menu,
    make_switch)
from app.utils.helpers import get_date_str, get_time_str
from app.utils.validators import normalise_date


OTHER = "Other"     # a bed outside the listed buildings, such as a tent


def bed_note(beds: dict, building: str, bed: str, rank: str) -> tuple[str, str]:
    """(text, color) to show under the bed box. Only a bed someone else has stops a save: see bed_taken."""
    b = next((b for b in beds['buildings'] if b['name'] == building), None)
    bed = bed.strip()
    if not bed:
        if suggest_bed(beds, rank) == ('', ''):
            return f"No free bed for {rank_group(rank)}.", COLORS['amber']
        return "No bed yet.", COLORS['quiet']
    who = beds['taken'].get(bed_key(f"{building}-{bed}" if b else bed))
    if who:
        return f"Taken by {who}." + (f" Bed {b['free'][0]} is free." if b and b['free'] else ''), COLORS['amber']
    if not b:
        return "Not in a listed building.", COLORS['quiet']
    if not (bed.isdecimal() and 1 <= int(bed) <= b['beds']):
        return f"{building} has beds 1 to {b['beds']}.", COLORS['amber']
    if b['used_by'] not in ('Anyone', rank_group(rank)):
        return f"This building is for {b['used_by']}.", COLORS['amber']
    return f"{len(b['free'])} of {b['beds']} free here.", COLORS['quiet']


class _Choices(ctk.CTkFrame):
    """Down or Up, how they came and the type of move, with the choices of that paper register."""
    mode_menu = None

    def _choices(self, row):
        """Which register, and what the Army software asks first."""
        self.direction, self.came_by, self.move_type = ctk.StringVar(), ctk.StringVar(), ctk.StringVar()
        add_field(row, "Register", lambda p: make_switch(p, DIRECTIONS, self.direction))
        self.came_by_menu = add_field(row, "Came by", lambda p: make_option_menu(p, [], self.came_by, 170))
        add_field(row, "Type of move", lambda p: make_option_menu(p, ['', *MOVE_TYPES], self.move_type, 170))

    def _follow_register(self):
        self.direction.trace_add('write', self._offer)
        self._offer()

    def _offer(self, *_):
        """The choices of the Down or the Up paper register. What is already in a box stays."""
        d = self.direction.get()
        self.came_by_menu.menu.configure(values=['', *CAME_BY.get(d, DISPATCH_MODES)])
        if self.mode_menu:
            self.mode_menu.menu.configure(values=['', *LEFT_BY.get(d, DISPATCH_MODES)])
        self.boxes['remark'].configure(values=REMARKS.get(d, []))

    def _set(self, key, text):
        box = self.boxes[key]
        if isinstance(box, (DateBox, ctk.CTkComboBox)):
            box.set(text)
        else:
            box.delete(0, 'end')
            box.insert(0, text)

    def start(self, values: dict):
        """Down or Up, how they came and the type of move, and any plans from a booking.
        See SoldierService.starting_values and next_booking."""
        for name in ('direction', 'came_by', 'move_type'):
            getattr(self, name).set(values.get(name) or '')
        for key in ('expected_date', 'remark'):
            if key in values:
                self._set(key, values[key] or '')


class VisitFields(_Choices):
    """Arrival, bed and plans, with the usual answers filled in. For an existing visit,
    also when and how they left."""

    def __init__(self, parent, visit: dict | None = None, on_enter=None):
        super().__init__(parent, fg_color='transparent')
        self.visit, self._clock_job = visit, None
        self.rank = SoldierService().get_soldier_by_id(visit['soldier_id'])['rank'] if visit else RANKS[0]
        top, *rows = [ctk.CTkFrame(self, fg_color='transparent') for _ in range(4 if visit else 3)]
        for row in (top, *rows):
            row.pack(anchor='w', pady=(0, 12))
        self._choices(top)
        b = self.boxes = {}
        b['reporting_date'] = add_field(rows[0], "Arrived on", DateBox)
        b['reporting_time'] = add_field(rows[0], "Time", lambda p: make_entry(p, 110), "0800 or 08:00")
        self.building = ctk.StringVar()
        self.building_menu = add_field(rows[0], "Building", lambda p: make_option_menu(
            p, [], self.building, 170, command=self._building_picked))
        self.bed = add_field(rows[0], "Bed", lambda p: make_combo(p, 110, self._show_bed_note), "")
        b['expected_date'] = add_field(rows[1], "Expected to leave", DateBox)
        b['remark'] = add_field(rows[1], "Remark", lambda p: make_combo(p, 420, lambda: None))
        if visit:
            b['despatch_date'] = add_field(rows[2], "Left on", DateBox, "Blank if still in camp" if visit.get('id') else "")
            b['despatch_time'] = add_field(rows[2], "Time", lambda p: make_entry(p, 110))
            self.mode = ctk.StringVar(value=visit.get('mode_of_dispatch') or '')
            self.mode_menu = add_field(rows[2], "Travelled by", lambda p: make_option_menu(p, [], self.mode, 170))
        if on_enter:
            for box in (*b.values(), self.bed):
                getattr(box, 'entry', box).bind('<Return>', lambda e: on_enter())
        self._follow_register()
        self.reset()

    def _follow_clock(self):
        """A new arrival is now, until someone types another date or time."""
        shown = {key: self.boxes[key].get().strip() for key in self._clock}
        if shown == self._clock:
            self._clock = {'reporting_date': get_date_str(), 'reporting_time': get_time_str()}
            for key, text in self._clock.items():
                if text != shown[key]:
                    self._set(key, text)
        if self._clock_job:
            self.after_cancel(self._clock_job)
        self._clock_job = self.after(10_000, self._follow_clock)

    def destroy(self):
        if self._clock_job:
            self.after_cancel(self._clock_job)
        super().destroy()

    def reset(self):
        """Back to the saved visit, or to a new arrival right now in the first free bed."""
        self._clock = {'reporting_date': get_date_str(), 'reporting_time': get_time_str()}
        old = self.visit or self._clock
        for key in self.boxes:
            self._set(key, old.get(key) or '')
        if self.visit:      # a stay from before Down and Up keeps none
            self.start(self.visit)
        if self.visit and not old.get('despatch_date'):
            self._set('despatch_time', '')
        self._suggested = None
        self.update_beds()
        if self.visit:
            self.set_bed(old['bed_no'] or '')
        else:
            self._follow_clock()

    def set_rank(self, rank: str):
        self.rank = rank
        self.update_beds()

    def update_beds(self):
        """Look at the beds again. A suggestion nobody changed follows the free beds and the rank."""
        self.beds = SoldierService().beds(self.visit['id'] if self.visit else None)
        self.building_menu.menu.configure(values=[*(b['name'] for b in self.beds['buildings']), OTHER])
        if not self.visit and self._suggested in (None, (self.building.get(), self.bed.get())):
            building, bed = suggest_bed(self.beds, self.rank)
            self._put_bed(building or OTHER, bed)
            self._suggested = (self.building.get(), self.bed.get())
        else:
            self._put_bed(self.building.get(), self.bed.get())

    def _put_bed(self, building, bed):
        self.building.set(building)
        free = next((b['free'] for b in self.beds['buildings'] if b['name'] == building), [])
        self.bed.configure(values=free)
        self.bed.set(bed)
        self._show_bed_note()

    def _building_picked(self, building):
        free = next((b['free'] for b in self.beds['buildings'] if b['name'] == building), [])
        self._put_bed(building, free[0] if free else '')

    def set_bed(self, text: str):
        """Split 'Barrack A-7' into its two boxes."""
        building, _, bed = text.rpartition('-')
        known = next((b['name'] for b in self.beds['buildings'] if b['name'].lower() == building.lower()), None)
        if known:
            self._put_bed(known, bed)
        elif text or not self.beds['buildings']:
            self._put_bed(OTHER, text)
        else:
            self._put_bed(suggest_bed(self.beds, self.rank)[0] or OTHER, '')

    def _show_bed_note(self):
        text, color = bed_note(self.beds, self.building.get(), self.bed.get(), self.rank)
        self.bed.hint.configure(text=text, text_color=color)

    def values(self) -> dict:
        """What is in the boxes. A date or time left out is filled in where only one answer makes sense."""
        if not self.visit:
            self._follow_clock()
        bed = self.bed.get().strip()
        if bed and self.building.get() != OTHER:
            bed = f"{self.building.get()}-{int(bed) if bed.isdecimal() else bed}"
        data = {key: box.get().strip() for key, box in self.boxes.items()}
        today, now = get_date_str(), get_time_str()
        if self.visit:
            data['mode_of_dispatch'] = self.mode.get()
            if data['despatch_time'] and not data['despatch_date']:
                data['despatch_date'] = today
            elif normalise_date(data['despatch_date']) == today:
                data['despatch_time'] = data['despatch_time'] or now
        else:
            data['reporting_date'] = data['reporting_date'] or today
            if normalise_date(data['reporting_date']) == today:
                data['reporting_time'] = data['reporting_time'] or now
        return {**data, 'bed_no': bed, 'direction': self.direction.get(),
                'came_by': self.came_by.get(), 'move_type': self.move_type.get()}


class BookingFields(_Choices):
    """A visit that is coming. No bed: one is picked when they arrive."""

    def __init__(self, parent, booking: dict, on_enter=None):
        super().__init__(parent, fg_color='transparent')
        top, row = [ctk.CTkFrame(self, fg_color='transparent') for _ in range(2)]
        for frame in (top, row):
            frame.pack(anchor='w', pady=(0, 12))
        self._choices(top)
        b = self.boxes = {}
        b['reporting_date'] = add_field(row, "Coming on", DateBox)
        b['expected_date'] = add_field(row, "Expected to leave", DateBox)
        b['remark'] = add_field(row, "Remark", lambda p: make_combo(p, 300, lambda: None))
        if on_enter:
            for box in b.values():
                getattr(box, 'entry', box).bind('<Return>', lambda e: on_enter())
        self._follow_register()
        self.start(booking)
        for key in b:
            self._set(key, booking.get(key) or '')

    def values(self) -> dict:
        return {**{key: box.get().strip() for key, box in self.boxes.items()},
                'direction': self.direction.get(), 'came_by': self.came_by.get(), 'move_type': self.move_type.get()}


def bed_taken(ctrl, fields: 'VisitFields', save, visit_id: int | None = None) -> bool:
    """If someone else in camp has the chosen bed, ask what to do and return True.
    save() runs again after a choice."""
    values = fields.values()
    svc = SoldierService()
    holder = None if values.get('despatch_date') else svc.bed_holder(values['bed_no'], visit_id)
    if not holder:
        return False
    who = f"{holder['rank']} {holder['name']}"
    beds, chosen = svc.beds(visit_id), fields.building.get()
    free = next((b['free'] for b in beds['buildings'] if b['name'] == chosen), [])
    building, bed = (chosen, free[0]) if free else suggest_bed(beds, fields.rank)

    def other_bed():
        fields._put_bed(building, bed)
        save()

    def they_left():
        svc.mark_left(holder['id'], ctrl.auth.user_id, ctrl.auth.username)
        save()
    choices = [(f"Use {building}-{bed}", other_bed)] if bed else []
    Choose(ctrl, "Bed taken", f"{holder['bed_no']} is taken by {who}.",
           choices + [(f"Mark {who} as left, and use this bed", they_left)])
    return True


class Choose(ModalDialog):
    """A question with several answers, one button each, and Cancel."""

    def __init__(self, parent, title, message, choices):
        super().__init__(parent, title)
        make_label(self, message, size=16, wraplength=440).pack(anchor='w', padx=28, pady=(24, 14))
        for i, (text, action) in enumerate(choices):
            make_button(self, text, lambda a=action: (self.destroy(), a()), main=i == 0,
                        width=400).pack(anchor='w', padx=28, pady=(0, 8))
        make_button(self, "Cancel", self.destroy, width=400).pack(anchor='w', padx=28, pady=(0, 24))
        self._fit()


class DetailFields(ctk.CTkFrame):
    """Army No, rank, name and contact details."""

    def __init__(self, parent, on_enter=None, on_rank=None):
        super().__init__(parent, fg_color='transparent')
        rows = [ctk.CTkFrame(self, fg_color='transparent') for _ in range(2)]
        for row in rows:
            row.pack(anchor='w', pady=(0, 12))
        self.rank = ctk.StringVar(value=RANKS[0])
        self.boxes = {'army_no': add_field(rows[0], "Army No", make_entry)}
        add_field(rows[0], "Rank", lambda p: make_option_menu(p, RANKS, self.rank, 140, command=on_rank))
        self.boxes['name'] = add_field(rows[0], "Name", lambda p: make_entry(p, 320))
        self.boxes['unit'] = add_field(rows[1], "Unit", lambda p: make_entry(p, 170))
        self.boxes['fmn'] = add_field(rows[1], "Fmn", lambda p: make_entry(p, 170))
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
        self.buttons = row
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

        if ctrl.auth.is_admin:
            make_button(self.buttons, "Delete visit", self._delete).pack(side='left', padx=(40, 0))
            self._fit()

    def make_fields(self):
        return VisitFields(self, self.visit, on_enter=self._save)

    def _save(self, checked=False):
        if checked or not bed_taken(self.ctrl, self.fields, lambda: self._save(True), self.visit['id']):
            super()._save()

    def save(self, values, *user):
        return SoldierService().update_visit(self.visit['id'], values, *user)

    def _delete(self):
        svc = SoldierService()
        only = len(svc.get_visits(self.visit['soldier_id'])) == 1

        def delete():
            gone = svc.delete_visit(self.visit['id'], self.ctrl.auth.user_id, self.ctrl.auth.username)
            self.destroy()
            if gone:
                self.ctrl.forget_soldier()
            else:
                self.on_saved()
        ConfirmDialog(self, "Delete visit", "Only for a mistake, such as someone registered twice. "
                      "The visit goes from the lists and the reports."
                      + (" It is their only visit, so their record is removed too." if only else ""),
                      delete, yes="Delete", no="Keep it")


class AddPastVisit(_EditDialog):
    """A visit that happened but was never entered."""

    def __init__(self, ctrl, soldier, on_saved):
        self.soldier = soldier
        super().__init__(ctrl, "Add past visit", f"{soldier['rank']} {soldier['name']}", on_saved)

    def make_fields(self):
        start = {**SoldierService().starting_values(self.soldier['id']), 'came_by': ''}
        return VisitFields(self, {**start, 'soldier_id': self.soldier['id'], 'id': None, 'bed_no': ''},
                           on_enter=self._save)

    def save(self, values, *user):
        if not values['despatch_date']:
            return False, "Left on: please give the day they left."
        return SoldierService().add_visit({**values, 'soldier_id': self.soldier['id']}, *user)


class BookVisit(_EditDialog):
    """A visit that is coming, or changes to one."""

    def __init__(self, ctrl, soldier, on_saved, booking=None):
        self.soldier, self.booking = soldier, booking
        super().__init__(ctrl, "Edit booking" if booking else "Book a visit",
                         f"{soldier['rank']} {soldier['name']}. The bed is picked when they arrive.", on_saved)
        if booking:
            make_button(self.buttons, "Delete booking", self._delete).pack(side='left', padx=(40, 0))
            self._fit()

    def make_fields(self):
        start = self.booking or {**SoldierService().starting_values(self.soldier['id']), 'came_by': ''}
        return BookingFields(self, start, on_enter=self._save)

    def save(self, values, *user):
        svc = SoldierService()
        if self.booking:
            return svc.update_booking(self.booking['id'], values, *user)
        return svc.book({**values, 'soldier_id': self.soldier['id']}, *user)

    def _delete(self):
        SoldierService().delete_booking(self.booking['id'], self.ctrl.auth.user_id, self.ctrl.auth.username)
        self.destroy()
        self.on_saved()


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


class FlagDialog(_EditDialog):
    """Details that look wrong but cannot be fixed now. Shows in red until cleared or fixed."""

    def __init__(self, ctrl, soldier, on_saved):
        self.soldier = soldier
        super().__init__(ctrl, "Flag", f"{soldier['rank']} {soldier['name']}. What looks wrong?", on_saved)

    def make_fields(self):
        note = make_entry(self, 440, self.soldier['check_note'] or '')
        note.bind('<Return>', lambda e: self._save())
        note.values = note.get
        return note

    def save(self, note, *user):
        SoldierService().set_flag(self.soldier['id'], note, *user)
        return True, ''


class EditBuilding(_EditDialog):
    """A new building, or changes to an existing one."""

    def __init__(self, ctrl, building, on_saved):
        self.building = building or {'name': '', 'beds': '', 'used_by': 'Other ranks'}
        super().__init__(ctrl, "Edit building" if building else "Add a building",
                         "The app suggests its beds to the people it is for.", on_saved)

    def make_fields(self):
        row = ctk.CTkFrame(self, fg_color='transparent')
        name = add_field(row, "Name", lambda p: make_entry(p, 200, self.building['name']))
        beds = add_field(row, "Beds", lambda p: make_entry(p, 90, str(self.building['beds'])))
        used_by = ctk.StringVar(value=self.building['used_by'])
        add_field(row, "For", lambda p: make_option_menu(p, ['Other ranks', 'JCOs', 'Officers', 'Anyone'], used_by, 160))
        for box in (name, beds):
            box.bind('<Return>', lambda e: self._save())
        row.boxes = {'name': name, 'beds': beds}
        row.values = lambda: (name.get(), beds.get(), used_by.get())
        return row

    def save(self, values, *_user):
        return SoldierService().save_building(*values, old_name=self.building['name'])
