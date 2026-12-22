"""
Home screen: who is in camp now, and one box for every arrival and departure.
"""
import re

import customtkinter as ctk

from app.config import COLORS, DIRECTIONS, RANKS
from app.services.report_service import in_camp_pages
from app.services.soldier_service import SoldierService, bed_key, building_of, rank_group
from app.ui.coming_frame import coming_summary
from app.ui.components.styled_widgets import (
    Table, make_button, make_entry, make_label, make_link, make_option_menu, make_title)
from app.ui.report_frame import open_pdf
from app.utils.helpers import parse_date, short_date

EVERYONE = "Everyone"
GROUPS = ('Officers', 'JCOs', 'Other ranks')


def expected_cell(visit: dict):
    """How the expected date reads in a list: plain, due today or overdue."""
    late = visit['late']
    if late is None:
        return "Not set", COLORS['quiet']
    if late > 0:
        return f"Overdue {late} day{'s' * (late != 1)}", COLORS['red']
    if late == 0:
        return "Due today", COLORS['amber']
    return short_date(visit['expected_date'])


def camp_filters(buildings: list[dict]) -> dict:
    """{choice in the Show box: test for a visit}"""
    return {
        EVERYONE: lambda v: True,
        **{d: lambda v, d=d: v['direction'] == d for d in DIRECTIONS},
        "Overdue": lambda v: (v['late'] or 0) > 0,
        "Due today": lambda v: v['late'] == 0,
        "No bed": lambda v: not bed_key(v['bed_no']),
        "Sharing a bed": lambda v: v['shared'],
        **{g: lambda v, g=g: rank_group(v['rank']) == g for g in GROUPS},
        **{f"In {b['name']}": lambda v, name=b['name'].upper(): building_of(v['bed_no']) == name for b in buildings},
    }


def seniority(rank: str) -> int | None:
    """Sort key: the most senior first."""
    return -RANKS.index(rank) if rank in RANKS else None


def summary(visits: list[dict]) -> str:
    late = [v['late'] for v in visits if v['late'] is not None]
    counts = ((sum(n > 0 for n in late), "overdue"), (late.count(0), "due today"),
              (sum(v['shared'] for v in visits), "sharing a bed"))
    parts = [f"{len(visits)} {'person' if len(visits) == 1 else 'people'}"]
    return ", ".join(parts + [f"{n} {word}" for n, word in counts if n]) + "."


def free_beds(beds: dict) -> str:
    return "Free beds: " + ", ".join(f"{b['name']} {len(b['free'])}" for b in beds['buildings']) if beds['buildings'] else ""


class InCampFrame(ctk.CTkFrame):
    def __init__(self, parent, app_controller):
        super().__init__(parent, fg_color='transparent')
        self.ctrl = app_controller

        top = ctk.CTkFrame(self, fg_color='transparent')
        top.pack(fill='x')
        left = ctk.CTkFrame(top, fg_color='transparent')
        left.pack(side='left', anchor='n')
        make_title(left, "In camp now").pack(anchor='w')
        self.summary = make_label(left, "", color=COLORS['quiet'])
        self.summary.pack(anchor='w')
        self.free = make_label(left, "", color=COLORS['quiet'], wraplength=440)
        self.free.pack(anchor='w')
        self.coming = make_link(left, "", lambda: self.ctrl.show_frame('coming'))
        self.coming.pack(anchor='w', pady=(2, 0))

        right = ctk.CTkFrame(top, fg_color='transparent')
        right.pack(side='right', anchor='n')
        make_label(right, "Scan a label or type an Army No", size=14, bold=True).pack(anchor='w')
        row = ctk.CTkFrame(right, fg_color='transparent')
        row.pack(anchor='w', pady=(2, 0))
        self.code = make_entry(row, width=240)
        self.code.pack(side='left')
        self.code.bind('<KeyRelease>', self._on_key)
        make_button(row, "Open", self.open_code, main=True, width=80, height=42).pack(side='left', padx=(8, 0))
        self.problem = make_label(right, "", size=14, color=COLORS['red'])
        self.problem.pack(anchor='w')

        show = ctk.CTkFrame(top, fg_color='transparent')
        show.pack(side='right', anchor='n', padx=(0, 20))
        self.show_label = make_label(show, "Show", size=14, bold=True)
        self.show_label.pack(anchor='w')
        self.showing = ctk.StringVar(value=EVERYONE)
        self.show_menu = make_option_menu(show, [], self.showing, 170, command=self._filter)
        self.show_menu.pack(anchor='w', pady=(2, 0))

        self.table = Table(self, [("Bed", 17), ("Rank", 8), ("Name", 25), ("Unit", 15), ("Arrived", 14),
                                  ("Days", 6), ("Expected to leave", 16)],
                           bold=2, buttons_width=100, empty="Nobody to show.", sortable=True)
        make_button(self, "Print this list", self._print, width=140).pack(side='bottom', anchor='w', pady=(12, 0))
        self.table.pack(fill='both', expand=True, pady=(8, 0))

    def _on_key(self, event):
        """Open on Enter, or as soon as a full label is in the box: a USB reader types
        like a keyboard, and many do not send Enter."""
        text = self.code.get().strip()
        if re.search(r'TC-\d{6}-\d{5}$', text, re.IGNORECASE) or (text and event.keysym == 'Return'):
            self.open_code()

    def open_code(self):
        text = self.code.get().strip()
        self.code.delete(0, 'end')          # ready for the next scan
        if text:
            self.problem.configure(text=self.ctrl.open_code(text))

    def _filter(self, _choice=None):
        self.table.pager.page = 0
        self.refresh()

    def _print(self):
        """What is on the screen: the same people in the same order."""
        choice = self.showing.get()
        open_pdf(self.ctrl, in_camp_pages([row['visit'] for row in self.table.in_order()],
                                          '' if choice == EVERYONE else choice), "In camp")

    def refresh(self):
        svc = SoldierService()
        visits = svc.in_camp()
        self.summary.configure(text=summary(visits))
        beds = svc.beds(visits=visits)
        self.free.configure(text=free_beds(beds))
        self.coming.configure(text=coming_summary(svc.bookings()))
        filters = camp_filters(beds['buildings'])
        self.show_menu.menu.configure(values=list(filters))
        if self.showing.get() not in filters:       # that building was removed
            self.showing.set(EVERYONE)
        shown = [v for v in visits if filters[self.showing.get()](v)]
        self.show_label.configure(text="Show" if self.showing.get() == EVERYONE else f"Show ({len(shown)} of {len(visits)})")
        self.problem.configure(text="")
        self.table.show([{
            'cells': [(v['bed_no'], COLORS['amber']) if v['shared']
                      else v['bed_no'] if bed_key(v['bed_no']) else ("No bed", COLORS['quiet']),
                      v['rank'], (v['name'], COLORS['red']) if v['check_note'] else v['name'], v['unit'] or '',
                      f"{short_date(v['reporting_date'])}  {v['reporting_time']}",
                      '' if v['days'] is None else v['days'], expected_cell(v)],
            'open': lambda sid=v['system_id']: self.ctrl.show_soldier_detail(sid),
            'buttons': [("Mark left", lambda v=v: self.ctrl.mark_left(v['id'], f"{v['rank']} {v['name']}"))],
            'sort': {0: v['bed_no'], 1: seniority(v['rank']), 6: parse_date(v['expected_date']),
                     4: (came, v['reporting_time']) if (came := parse_date(v['reporting_date'])) else None},
            'visit': v,
        } for v in shown])
        self.code.focus_set()
