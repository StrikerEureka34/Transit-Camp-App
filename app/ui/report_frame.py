"""
Daily report: opens on today, shown exactly as it will print.
"""
from datetime import date, timedelta

import customtkinter as ctk

from app.config import COLORS, FONT_FAMILY
from app.services.report_service import report_pages, save_pdf
from app.ui.components.styled_widgets import DateBox, MessageBox, Pager, ScrollPage, make_button, make_label, make_title
from app.utils.helpers import open_file_external, parse_date
from app.utils.validators import normalise_date


def open_pdf(ctrl, pages, name):
    """Save the pages and open them, ready to print."""
    try:
        open_file_external(save_pdf(pages, name))
    except OSError as e:
        MessageBox(ctrl, "Could not open the PDF", str(e))


class ReportFrame(ctk.CTkFrame):
    def __init__(self, parent, app_controller):
        super().__init__(parent, fg_color='transparent')
        self.ctrl = app_controller
        self.pages, self.showing = [], None
        make_title(self, "Daily report").pack(anchor='w')
        row = ctk.CTkFrame(self, fg_color='transparent')
        row.pack(fill='x', pady=(8, 0))
        make_button(row, "<", lambda: self._move(-1), width=42, height=42).pack(side='left')
        self.date = DateBox(row, on_pick=self._show)
        self.date.pack(side='left', padx=8)
        self.date.entry.bind('<Return>', lambda e: self._show())
        make_button(row, ">", lambda: self._move(1), width=42, height=42).pack(side='left')
        self.kind = ctk.CTkSegmentedButton(
            row, values=["  Overview  ", "  Detailed  "], command=lambda _: self._show(), height=42, corner_radius=4,
            font=ctk.CTkFont(FONT_FAMILY, 15), fg_color=COLORS['line'], unselected_color=COLORS['line'],
            unselected_hover_color=COLORS['hover'], selected_color=COLORS['paper'],
            selected_hover_color=COLORS['paper'], text_color=COLORS['ink'])
        self.kind.set("  Overview  ")
        self.kind.pack(side='left', padx=(24, 0))
        make_button(row, "Open to print or save", self._open, main=True, width=200, height=42).pack(side='right')
        self.problem = make_label(self, "", size=14, color=COLORS['red'])
        self.problem.pack(anchor='w')
        self.paper = ScrollPage(self)
        self.paper.pack(fill='both', expand=True)
        self.pager = Pager(self, self._show_page, side='bottom', anchor='w', pady=(10, 0), before=self.paper._parent_frame)

    def refresh(self):
        self.date.set(date.today().strftime('%d-%m-%Y'))
        self._show()

    def _day(self) -> date | None:
        return parse_date(normalise_date(self.date.get()))

    def _move(self, days):
        self.date.set(((self._day() or date.today()) + timedelta(days=days)).strftime('%d-%m-%Y'))
        self._show()

    def _show(self):
        day = self._day()
        if not day or day > date.today():
            self.problem.configure(text="Pick today or an earlier date.")
            return
        self.problem.configure(text="")
        self.day, self.pages = day, report_pages(day, detailed='Detailed' in self.kind.get())
        if self.showing != (day, self.kind.get()):
            self.showing, self.pager.page = (day, self.kind.get()), 0
        self._show_page()

    def _show_page(self):
        self.pager.set_pages(len(self.pages))
        page = self.pages[self.pager.page]
        for w in self.paper.winfo_children():
            w.destroy()
        size = (880, 880 * page.height // page.width)
        ctk.CTkLabel(self.paper, text="", image=ctk.CTkImage(page, size=size)).pack()
        self.paper._parent_canvas.yview_moveto(0)

    def _open(self):
        self._show()
        if not self.problem.cget('text'):
            open_pdf(self.ctrl, self.pages, f"Daily report {self.day:%Y-%m-%d} {self.kind.get().strip().lower()}")
