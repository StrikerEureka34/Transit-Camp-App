"""
Visits that are booked: who is coming, soonest first.
"""
import customtkinter as ctk

from app.config import COLORS
from app.services.soldier_service import SoldierService
from app.ui.components.forms import BookVisit
from app.ui.components.styled_widgets import Table, make_label, make_link, make_title
from app.utils.helpers import short_date


def coming_on(booking: dict):
    """How the booked day reads in a list: today, later, or passed without them."""
    if booking['late'] > 0:
        return f"Not arrived, {short_date(booking['reporting_date'])}", COLORS['red']
    if booking['late'] == 0:
        return "Today", COLORS['amber']
    return short_date(booking['reporting_date'])


def coming_summary(bookings: list[dict]) -> str:
    counts = ((sum(b['late'] > 0 for b in bookings), "not arrived"), (sum(b['late'] == 0 for b in bookings), "today"),
              (sum(b['late'] < 0 for b in bookings), "later"))
    return "Coming: " + (", ".join(f"{n} {word}" for n, word in counts if n) or "none booked") + "."


def booking_line(booking: dict) -> str:
    """One booking on a person's page: 'Coming 28 Dec. Up, Leave, Leave in.'"""
    when = coming_on(booking)
    when = f"Coming {when}" if isinstance(when, str) else f"Coming: {when[0].lower()}"
    plans = ", ".join(filter(None, (booking['direction'], booking['move_type'], booking['remark'])))
    return f"{when}." + (f" {plans}." if plans else "")


class ComingFrame(ctk.CTkFrame):
    def __init__(self, parent, app_controller):
        super().__init__(parent, fg_color='transparent')
        self.ctrl = app_controller
        make_link(self, "Back", self.ctrl.go_back).pack(anchor='w')
        make_title(self, "Coming").pack(anchor='w', pady=(4, 0))
        self.summary = make_label(self, "", color=COLORS['quiet'])
        self.summary.pack(anchor='w')
        self.table = Table(self, [("Coming on", 16), ("Rank", 8), ("Name", 24), ("Unit", 14), ("Register", 9),
                                  ("Came by", 10), ("Type of move", 12), ("Remark", 15)],
                           bold=2, buttons_width=100, empty="No visits booked.")
        self.table.pack(fill='both', expand=True, pady=(8, 0))

    def refresh(self):
        bookings = SoldierService().bookings()
        self.summary.configure(text=coming_summary(bookings) + " A booking holds no bed.")
        self.table.show([{
            'cells': [coming_on(b), b['rank'], (b['name'], COLORS['red']) if b['check_note'] else b['name'],
                      b['unit'] or '', b['direction'] or '', b['came_by'] or '', b['move_type'] or '', b['remark'] or ''],
            'open': lambda b=b: self.ctrl.show_soldier_detail(b['system_id']),
            'buttons': [("Edit", lambda b=b: self._edit(b))],
        } for b in bookings])

    def _edit(self, booking: dict):
        BookVisit(self.ctrl, SoldierService().get_soldier_by_id(booking['soldier_id']), self.ctrl.refresh, booking)
