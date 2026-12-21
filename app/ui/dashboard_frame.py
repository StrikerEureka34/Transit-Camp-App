"""
Dashboard frame – landing page after login.
"""
import customtkinter as ctk

from app.config import COLORS, FONT_FAMILY, FONT_SIZE_LG, FONT_SIZE_MD, FONT_SIZE_XL
from app.ui.components.styled_widgets import make_label, make_button, CardFrame


class DashboardFrame(ctk.CTkFrame):
    """Main dashboard with stats cards and quick-action buttons."""

    def __init__(self, parent, app_controller):
        super().__init__(parent, fg_color=COLORS['bg_primary'])
        self.ctrl = app_controller
        self._build_ui()

    def _build_ui(self):
        # ── Title ─────────────────────────────────────────────────────────
        header = ctk.CTkFrame(self, fg_color=COLORS['header_bg'], corner_radius=0, height=70)
        header.pack(fill='x', pady=(0, 20))
        header.pack_propagate(False)

        make_label(header, "DASHBOARD", size=FONT_SIZE_XL, bold=True,
                   color=COLORS['accent']).pack(side='left', padx=25, pady=15)

        # ── Stats Row ─────────────────────────────────────────────────────
        stats_frame = ctk.CTkFrame(self, fg_color='transparent')
        stats_frame.pack(fill='x', padx=25, pady=(0, 20))

        self.stat_cards = {}
        for i, (key, title, icon) in enumerate([
            ('total_soldiers', 'Total Soldiers', '🎖'),
            ('today_visits', "Today's Visits", '📋'),
            ('total_visits', 'Total Visits', '📊'),
        ]):
            stats_frame.columnconfigure(i, weight=1)
            card = CardFrame(stats_frame)
            card.grid(row=0, column=i, padx=10, sticky='nsew')

            inner = ctk.CTkFrame(card, fg_color='transparent')
            inner.pack(padx=25, pady=20)

            make_label(inner, icon, size=36).pack(anchor='w')
            val_lbl = make_label(inner, "0", size=36, bold=True, color=COLORS['accent'])
            val_lbl.pack(anchor='w', pady=(5, 0))
            make_label(inner, title, size=FONT_SIZE_MD,
                       color=COLORS['text_secondary']).pack(anchor='w')
            self.stat_cards[key] = val_lbl

        # ── Quick Actions ─────────────────────────────────────────────────
        actions_label = make_label(self, "Quick Actions", size=FONT_SIZE_LG, bold=True)
        actions_label.pack(anchor='w', padx=35, pady=(10, 10))

        actions_frame = ctk.CTkFrame(self, fg_color='transparent')
        actions_frame.pack(fill='x', padx=25, pady=(0, 20))

        buttons_config = [
            ("➕  Register Soldier", 'register', COLORS['success']),
            ("🏷  Scan Label", 'scan', COLORS['info']),
            ("🔍  Search Records", 'search', COLORS['btn_primary']),
            ("🖨  Print QR", 'search', COLORS['accent']),
        ]
        if self.ctrl.auth.is_admin:
            buttons_config += [
                ("⚙  Admin Panel", 'admin', '#6A5ACD'),
                ("💾  Backup / Restore", 'backup', COLORS['warning']),
            ]

        for i, (text, nav, color) in enumerate(buttons_config):
            row, col = divmod(i, 3)
            actions_frame.columnconfigure(col, weight=1)
            btn = make_button(
                actions_frame, text,
                command=lambda n=nav: self.ctrl.show_frame(n),
                width=260, height=55, font_size=15,
                color=color,
                hover=self._lighten(color),
            )
            btn.grid(row=row, column=col, padx=10, pady=8, sticky='ew')

    def refresh(self):
        """Refresh stats from the database."""
        try:
            from app.services.soldier_service import SoldierService
            svc = SoldierService()
            stats = svc.get_stats()
            for key, val in stats.items():
                if key in self.stat_cards:
                    self.stat_cards[key].configure(text=str(val))
        except Exception:
            pass

    @staticmethod
    def _lighten(hex_color: str, amount: int = 30) -> str:
        """Lighten a hex color."""
        try:
            hex_color = hex_color.lstrip('#')
            r = min(255, int(hex_color[0:2], 16) + amount)
            g = min(255, int(hex_color[2:4], 16) + amount)
            b = min(255, int(hex_color[4:6], 16) + amount)
            return f"#{r:02x}{g:02x}{b:02x}"
        except Exception:
            return hex_color
