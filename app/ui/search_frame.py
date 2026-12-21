"""
Find anyone who has ever been here. Results appear while typing.
"""
import os

import customtkinter as ctk

from app.config import COLORS
from app.services.soldier_service import SoldierService
from app.ui.components.styled_widgets import MessageBox, Table, make_button, make_entry, make_label, make_title
from app.utils.helpers import open_file_external

SHOWN = 100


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
        self.found = make_label(row, "", color=COLORS['quiet'])
        self.found.pack(side='left', padx=16)
        if self.ctrl.auth.is_admin:
            make_button(row, "Export these", self.export).pack(side='right')
        self.table = Table(self, [("Army No", 15), ("Rank", 8), ("Name", 28), ("Unit", 18), ("Now", 20)],
                           bold=2, buttons_width=100, empty="Nobody found.")
        self.table.pack(fill='both', expand=True, pady=(14, 0))

    def search(self, text):
        self.box.delete(0, 'end')
        self.box.insert(0, text)

    def _typed(self, _event):
        if self.box.get() != self._searched:
            if self._job:
                self.after_cancel(self._job)
            self._job = self.after(250, self.refresh)

    def refresh(self):
        self._job = None
        self._searched = self.box.get()
        svc = SoldierService()
        self.results = svc.search(self._searched)
        now = svc.whereabouts()
        n = len(self.results)
        self.found.configure(text=f"{n} found." + (f" Showing the newest {SHOWN}." if n > SHOWN else ""))
        self.table.show([{
            'cells': [s['army_no'], s['rank'], s['name'], s['fmn'] or '', now.get(s['id'], '')],
            'open': (show := lambda sid=s['system_id']: self.ctrl.show_soldier_detail(sid)),
            'buttons': [("Open", show)],
        } for s in self.results[:SHOWN]])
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
