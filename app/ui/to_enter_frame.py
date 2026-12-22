"""
What is still to type into the Army software, in the order its Down and Up forms ask for it.
"""
import customtkinter as ctk

from app.config import COLORS, DIRECTIONS
from app.services.soldier_service import SoldierService
from app.ui.components.forms import EditDetails, FlagDialog
from app.ui.components.styled_widgets import Table, make_label, make_switch, make_title
from app.utils.helpers import parse_date


def when(day: str, time: str) -> str:
    """No year: what waits here is recent, and the time must never be cut off."""
    d = parse_date(day)
    return f"{d:%d %b} {time}" if d else ''


class ToEnterFrame(ctk.CTkFrame):
    def __init__(self, parent, app_controller):
        super().__init__(parent, fg_color='transparent')
        self.ctrl = app_controller
        top = ctk.CTkFrame(self, fg_color='transparent')
        top.pack(fill='x')
        make_title(top, "To enter").pack(side='left')
        self.direction = ctk.StringVar(value=DIRECTIONS[0])
        make_switch(top, DIRECTIONS, self.direction).pack(side='left', padx=(30, 0))
        self.direction.trace_add('write', lambda *_: self.refresh())
        self.waiting = make_label(top, "", color=COLORS['quiet'])
        self.waiting.pack(side='left', padx=(14, 0))
        # Shares are the room each needs. A narrow window drops Remark, then Bed, then Name: never what is typed
        self.table = Table(self, [("Army No", 97), ("Name", 116, 1034), ("Arrived", 101), ("Came by", 75),
                                  ("Move", 73), ("Left", 101), ("Going by", 75), ("Bed", 100, 1134),
                                  ("Remark", 79, 1213), ("Part", 80)],
                           bold=0, buttons_width=280, button_width=64, empty="Nothing to enter.")
        self.table.pack(fill='both', expand=True, pady=(12, 0))

    def refresh(self):
        everyone = SoldierService().to_enter()
        here = self.direction.get()
        shown = [v for v in everyone if v['direction'] == here]
        other = len(everyone) - len(shown)
        self.waiting.configure(text=f"{len(shown)} waiting" + (
            f", and {other} on {DIRECTIONS[DIRECTIONS.index(here) - 1]}." if other else "."))
        self.table.show([self._row(v) for v in shown])

    def _row(self, v: dict) -> dict:
        return {
            'cells': [v['army_no'], f"{v['rank']} {v['name']}", when(v['reporting_date'], v['reporting_time']),
                      v['came_by'] or '', v['move_type'] or '', when(v['despatch_date'], v['despatch_time']),
                      v['mode_of_dispatch'] or '', v['bed_no'] or '', v['remark'] or '',
                      {'Arrival and departure': 'Both'}.get(v['part'], v['part'])],
            'open': lambda: self.ctrl.show_soldier_detail(v['system_id']),
            # Right to left, so they read Copy, Entered, Edit, Flag
            'buttons': [("Flag", lambda: FlagDialog(self.ctrl, self._soldier(v), self.ctrl.refresh)),
                        ("Edit", lambda: EditDetails(self.ctrl, self._soldier(v), self.ctrl.refresh)),
                        ("Entered", lambda: self._entered(v)),
                        ("Copy", lambda: self._copy(v['army_no']))],
            'note': (f"Check: {v['check_note']}", COLORS['red']) if v['check_note'] else None,
        }

    @staticmethod
    def _soldier(v: dict) -> dict:
        return SoldierService().get_soldier_by_system_id(v['system_id'])

    def _copy(self, army_no: str):
        self.clipboard_clear()
        self.clipboard_append(army_no)
        self.ctrl.notify(f"{army_no} copied.")

    def _entered(self, v: dict):
        svc, user = SoldierService(), (self.ctrl.auth.user_id, self.ctrl.auth.username)
        old = svc.mark_entered(v['id'], *user)

        def undo():
            svc.restore_entered(v['id'], old)
            self.ctrl.refresh()

        self.ctrl.refresh()
        self.ctrl.notify(f"{v['rank']} {v['name']}: {v['part'].lower()} entered.", ("Undo", undo))
