"""
Search Records frame – table-based search results.
"""
import customtkinter as ctk

from app.config import COLORS, FONT_FAMILY, FONT_SIZE_MD, FONT_SIZE_XL
from app.ui.components.styled_widgets import (
    make_label, make_entry, make_button, make_option_menu, CardFrame,
)


class SearchFrame(ctk.CTkFrame):
    """Search soldiers by various fields and display results in a table."""

    def __init__(self, parent, app_controller):
        super().__init__(parent, fg_color=COLORS['bg_primary'])
        self.ctrl = app_controller
        self._results: list[dict] | None = None   # None until the first search
        self._build_ui()

    def _build_ui(self):
        # Header
        header = ctk.CTkFrame(self, fg_color=COLORS['header_bg'], corner_radius=0, height=65)
        header.pack(fill='x')
        header.pack_propagate(False)
        make_label(header, "SEARCH RECORDS", size=FONT_SIZE_XL, bold=True,
                   color=COLORS['accent']).pack(side='left', padx=25, pady=12)

        # Search bar
        search_bar = CardFrame(self)
        search_bar.pack(fill='x', padx=20, pady=(15, 10))

        bar_inner = ctk.CTkFrame(search_bar, fg_color='transparent')
        bar_inner.pack(fill='x', padx=15, pady=15)

        make_label(bar_inner, "Search:", size=14, bold=True).pack(side='left', padx=(0, 8))

        self.search_entry = make_entry(bar_inner, placeholder="Enter search term...",
                                       width=350)
        self.search_entry.pack(side='left', padx=(0, 10))
        self.search_entry.bind('<Return>', lambda e: self._do_search())

        make_label(bar_inner, "Field:", size=14, bold=True).pack(side='left', padx=(10, 5))
        self.field_var = ctk.StringVar(value='all')
        make_option_menu(bar_inner,
                         ['all', 'army_no', 'name', 'system_id', 'rank', 'fmn'],
                         variable=self.field_var, width=150).pack(side='left', padx=(0, 10))

        make_button(bar_inner, "🔍 Search", command=self._do_search,
                    width=130, color=COLORS['info']).pack(side='left', padx=5)
        make_button(bar_inner, "📋 Show All", command=self._show_all,
                    width=130, color=COLORS['btn_primary']).pack(side='left', padx=5)
        if self.ctrl.auth.is_admin:
            make_button(bar_inner, "📦 Export ZIP", command=self._export_zip,
                        width=130, color=COLORS['accent']).pack(side='left', padx=5)

        # Results info
        self.info_label = make_label(self, "Enter a search term or click 'Show All'.",
                                     size=13, color=COLORS['text_secondary'])
        self.info_label.pack(anchor='w', padx=25, pady=(5, 5))

        # Results table (header + scrollable rows)
        table_frame = ctk.CTkFrame(self, fg_color=COLORS['bg_card'], corner_radius=10,
                                   border_width=1, border_color=COLORS['border'])
        table_frame.pack(fill='both', expand=True, padx=20, pady=(0, 15))

        # Table header
        cols = ['#', 'System ID', 'Army No', 'Rank', 'Name', 'Fmn', 'Mobile', 'Visits', '']
        col_widths = [40, 155, 120, 70, 150, 120, 120, 60, 80]

        th = ctk.CTkFrame(table_frame, fg_color=COLORS['table_header'], height=40, corner_radius=0)
        th.pack(fill='x')
        th.pack_propagate(False)
        for i, (col, w) in enumerate(zip(cols, col_widths)):
            lbl = ctk.CTkLabel(th, text=col, width=w,
                               font=ctk.CTkFont(family=FONT_FAMILY, size=12, weight='bold'),
                               text_color=COLORS['accent'])
            lbl.pack(side='left', padx=2)

        self.col_widths = col_widths

        # Scrollable rows
        self.table_body = ctk.CTkScrollableFrame(table_frame, fg_color=COLORS['bg_card'])
        self.table_body.pack(fill='both', expand=True)

    # ── Search Logic ──────────────────────────────────────────────────────

    def _do_search(self):
        from app.services.soldier_service import SoldierService
        query = self.search_entry.get().strip()
        if not query:
            self.info_label.configure(text="Please enter a search term.")
            return
        svc = SoldierService()
        field = self.field_var.get()
        self._results = svc.search(query, field)
        self._render_results()

    def _show_all(self):
        from app.services.soldier_service import SoldierService
        svc = SoldierService()
        self._results = svc.get_all()
        self._render_results()

    def _render_results(self):
        # Clear existing
        for w in self.table_body.winfo_children():
            w.destroy()

        count = len(self._results)
        self.info_label.configure(text=f"Found {count} record(s).")

        from app.services.soldier_service import SoldierService
        svc = SoldierService()

        for idx, s in enumerate(self._results):
            bg = COLORS['table_row_alt'] if idx % 2 == 0 else COLORS['bg_card']
            row = ctk.CTkFrame(self.table_body, fg_color=bg, height=38, corner_radius=0)
            row.pack(fill='x', pady=1)
            row.pack_propagate(False)

            visits = svc.get_visits(s['id'])

            values = [
                str(idx + 1),
                s.get('system_id', ''),
                s.get('army_no', ''),
                s.get('rank', ''),
                s.get('name', ''),
                s.get('fmn', ''),
                s.get('mobile_no', ''),
                str(len(visits)),
            ]

            for i, (val, w) in enumerate(zip(values, self.col_widths)):
                lbl = ctk.CTkLabel(row, text=val, width=w,
                                   font=ctk.CTkFont(family=FONT_FAMILY, size=12),
                                   text_color=COLORS['text_primary'],
                                   anchor='w')
                lbl.pack(side='left', padx=2)

            # View button
            sid = s.get('system_id', '')
            btn = ctk.CTkButton(
                row, text="View", width=self.col_widths[-1], height=30,
                font=ctk.CTkFont(size=11, weight='bold'),
                fg_color=COLORS['info'], hover_color=COLORS['btn_hover'],
                corner_radius=6,
                command=lambda _sid=sid: self.ctrl.show_soldier_detail(_sid),
            )
            btn.pack(side='left', padx=2)

    def refresh(self):
        """Called when frame is shown."""
        pass

    # ── Export ───────────────────────────────────────────────────────────────

    def _export_zip(self):
        """Export current results (or all soldiers) as a ZIP with CSVs."""
        from app.services.export_service import ExportService
        from app.ui.components.styled_widgets import MessageBox
        if self._results == []:
            MessageBox(self.winfo_toplevel(), "Export",
                       "Nothing to export: the search found nobody.", msg_type='warning')
            return
        try:
            exp = ExportService()
            if self._results:
                ids = [s['id'] for s in self._results]
                path = exp.export_selected_zip(ids)
                label = f"{len(ids)} record(s)"
            else:
                path = exp.export_all_zip()
                label = "all records"

            import os
            MessageBox(self.winfo_toplevel(), "Export Complete",
                       f"Exported {label} to:\n{os.path.basename(path)}\n\n"
                       f"Location: {os.path.dirname(path)}",
                       msg_type='success')

            # Open the export folder
            from app.utils.helpers import open_file_external
            open_file_external(os.path.dirname(path))
        except Exception as e:
            MessageBox(self.winfo_toplevel(), "Export Error", str(e), msg_type='error')
