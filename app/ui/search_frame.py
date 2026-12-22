"""
Find anyone who has ever been here. Results appear while typing.
"""
import os

import customtkinter as ctk

from app.config import COLORS
from app.services.soldier_service import SoldierService, is_open, rank_group
from app.ui.components.styled_widgets import (
    MessageBox, Table, TickMenu, make_button, make_entry, make_label, make_title, natural)
from app.ui.in_camp_frame import GROUPS, apply_filters, seniority
from app.utils.helpers import open_file_external, parse_date


def now_key(visit: dict | None):
    """Sort key: people in camp by bed, then those who left, latest first."""
    if not visit:
        return None
    left = None if is_open(visit) else parse_date(visit['despatch_date'])
    return (0, natural(visit['bed_no'] or '~')) if is_open(visit) else (1, [-left.toordinal() if left else 0])


# Each test gets (soldier, their latest visit or None)
SEARCH_FILTERS = {
    "Where": {"In camp now": lambda p: bool(p[1]) and is_open(p[1]), "Left": lambda p: bool(p[1]) and not is_open(p[1])},
    "Rank": {g: lambda p, g=g: rank_group(p[0]['rank']) == g for g in GROUPS},
}


class SearchFrame(ctk.CTkFrame):
    def __init__(self, parent, app_controller):
        super().__init__(parent, fg_color='transparent')
        self.ctrl = app_controller
        self.results: list[dict] = []
        self._searched = None
        self._job = None
        make_title(self, "Search").pack(anchor='w')
        make_label(self, "Name, Army No, rank, unit or mobile", size=14, bold=True).pack(anchor='w', pady=(8, 2))
        row = ctk.CTkFrame(self, fg_color='transparent')
        row.pack(fill='x')
        self.box = make_entry(row, width=420)
        self.box.pack(side='left')
        self.box.bind('<KeyRelease>', self._typed)
        self.show_menu = TickMenu(row, 210, command=self._filter)
        self.show_menu.set_kinds({kind: list(choices) for kind, choices in SEARCH_FILTERS.items()})
        self.show_menu.pack(side='left', padx=(12, 0))
        self.found = make_label(row, "", color=COLORS['quiet'])
        self.found.pack(side='left', padx=16)
        if self.ctrl.auth.is_admin:
            make_button(row, "Export these", self.export).pack(side='right')
        self.table = Table(self, [("Army No", 15), ("Rank", 8), ("Name", 28), ("Unit", 18), ("Now", 20)],
                           bold=2, buttons_width=100, empty="Nobody found.", sortable=True)
        self.table.pack(fill='both', expand=True, pady=(14, 0))

    def search(self, text):
        self.box.delete(0, 'end')
        self.box.insert(0, text)

    def _typed(self, _event):
        if self.box.get() != self._searched:
            if self._job:
                self.after_cancel(self._job)
            self._job = self.after(250, self.refresh)

    def _filter(self, _choice=None):
        self.table.pager.page = 0
        self.refresh()

    def refresh(self):
        self._job = None
        if self.box.get() != self._searched:
            self.table.pager.page = 0
        self._searched = self.box.get()
        svc = SoldierService()
        now = svc.whereabouts()
        found = [(s, now.get(s['id'])) for s in svc.search(self._searched)]
        self.results = [s for s, _ in apply_filters(found, SEARCH_FILTERS, self.show_menu.ticked())]
        self.found.configure(text=f"{len(self.results)} found.")
        self.table.show([{
            'cells': [s['army_no'], s['rank'], s['name'], s['unit'] or '', now[s['id']]['now'] if s['id'] in now else ''],
            'open': (show := lambda sid=s['system_id']: self.ctrl.show_soldier_detail(sid)),
            'buttons': [("Open", show)],
            'sort': {1: seniority(s['rank']), 4: now_key(now.get(s['id']))},
        } for s in self.results])
        self.box.focus_set()

    def export(self):
        from app.services.export_service import ExportService
        if not self.results:
            MessageBox(self.ctrl, "Nothing to export", "The search found nobody.")
            return
        try:
            path = ExportService().export_zip([s['id'] for s in self.results])
        except OSError as e:
            MessageBox(self.ctrl, "Could not export", str(e))
            return
        self.ctrl.notify(f"Saved {os.path.basename(path)} with {len(self.results)} found.")
        open_file_external(os.path.dirname(path))
