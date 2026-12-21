"""
Scan frame – looks up a soldier from a USB barcode reader or a typed ID.
"""
import re
import customtkinter as ctk

from app.config import COLORS, FONT_SIZE_MD, FONT_SIZE_XL
from app.ui.components.styled_widgets import make_label, make_button, make_entry, MessageBox

from app.services.qr_service import QRService
from app.utils.helpers import print_file


class ScanFrame(ctk.CTkFrame):
    """Barcode reader / manual ID lookup. A USB reader types like a keyboard."""

    def __init__(self, parent, app_controller):
        super().__init__(parent, fg_color=COLORS['bg_primary'])
        self.ctrl = app_controller
        self._build_ui()

    def _build_ui(self):
        # Header
        header = ctk.CTkFrame(self, fg_color=COLORS['header_bg'], corner_radius=0, height=65)
        header.pack(fill='x')
        header.pack_propagate(False)

        make_button(header, "← Back", command=self._go_back,
                    width=100, height=36, color='#555555',
                    font_size=13).pack(side='left', padx=15, pady=14)

        make_label(header, "SCAN LABEL", size=FONT_SIZE_XL, bold=True,
                   color=COLORS['accent']).pack(side='left', padx=10, pady=12)

        body = ctk.CTkFrame(self, fg_color='transparent')
        body.pack(fill='both', expand=True, padx=20, pady=10)

        # Left: scan box
        scan_card = ctk.CTkFrame(body, fg_color=COLORS['bg_card'], corner_radius=12,
                                 border_width=1, border_color=COLORS['border'])
        scan_card.pack(side='left', fill='both', expand=True, padx=(0, 10))

        box = ctk.CTkFrame(scan_card, fg_color='transparent')
        box.place(relx=0.5, rely=0.45, anchor='center')

        make_label(box, "Scan the barcode on the label", size=FONT_SIZE_XL, bold=True,
                   color=COLORS['accent']).pack(pady=(0, 5))
        make_label(box, "or type the System ID, e.g. TC-202603-00001",
                   color=COLORS['text_secondary']).pack(pady=(0, 20))

        # placeholder=None (not ""): in placeholder mode CTkEntry drops scanned text
        self.manual_entry = make_entry(box, placeholder=None, width=360)
        self.manual_entry.pack(pady=5)
        self.manual_entry.bind('<KeyRelease>', self._on_entry_key)

        make_button(box, "🔍  Look Up", command=self._manual_lookup, width=360,
                    color=COLORS['info']).pack(pady=5)

        self.status_label = make_label(box, "Status: Ready to scan", size=FONT_SIZE_MD,
                                       color=COLORS['text_secondary'])
        self.status_label.pack(pady=(15, 0))

        # Result area
        result_card = ctk.CTkFrame(body, width=380, fg_color=COLORS['bg_card'], corner_radius=12,
                                   border_width=1, border_color=COLORS['border'])
        result_card.pack(side='right', fill='y', padx=(10, 0))
        result_card.pack_propagate(False)

        make_label(result_card, "Scan Result", size=16, bold=True,
                   color=COLORS['accent']).pack(pady=(15, 10))

        self.result_text = ctk.CTkTextbox(result_card, height=120,
                                          font=ctk.CTkFont(size=13),
                                          fg_color=COLORS['bg_input'],
                                          text_color=COLORS['text_primary'],
                                          corner_radius=8)
        self.result_text.pack(fill='both', expand=True, padx=15, pady=(0, 5))
        self.result_text.insert('1.0', 'No scan yet.')
        self.result_text.configure(state='disabled')

        # Action buttons (shown after successful scan/lookup)
        self.action_frame = ctk.CTkFrame(result_card, fg_color='transparent')
        self.action_frame.pack(fill='x', padx=15, pady=(0, 12))

    # ── Lookup ────────────────────────────────────────────────────────────

    def _on_entry_key(self, event):
        """Look up on Enter, or as soon as a full ID is in the box.
        USB readers type like a keyboard and many do not send Enter."""
        text = self.manual_entry.get().strip()
        if re.search(r'TC-\d{6}-\d{5}$', text, re.IGNORECASE) or (text and event.keysym == 'Return'):
            self._manual_lookup()

    def _manual_lookup(self):
        # upper(): Caps Lock makes a USB reader type in lower case
        system_id = self.manual_entry.get().strip().upper()
        # Ignore leftovers from an earlier incomplete scan
        match = re.search(r'TC-\d{6}-\d{5}$', system_id)
        if match:
            system_id = match[0]
        if not system_id:
            MessageBox(self.winfo_toplevel(), "Input Required",
                       "Please enter a System ID.", msg_type='warning')
            return
        self.manual_entry.delete(0, 'end')  # ready for the next scan
        self._show_result(system_id)

    def _go_back(self):
        """Context-aware back: reset scan first, navigate away second."""
        # If results / action buttons are visible, reset to clean scan state
        if self.action_frame.winfo_children():
            self.refresh()
            return
        # Otherwise navigate to previous page
        self.ctrl.go_back()

    def _clear_action_buttons(self):
        """Remove all buttons from the action frame."""
        for w in self.action_frame.winfo_children():
            w.destroy()

    def _show_result(self, system_id: str):
        from app.services.soldier_service import SoldierService
        svc = SoldierService()
        soldier = svc.get_soldier_by_system_id(system_id)

        self.result_text.configure(state='normal')
        self.result_text.delete('1.0', 'end')
        self._clear_action_buttons()

        if not soldier:
            self.result_text.insert('1.0', f"No record found for:\n{system_id}")
            self.result_text.configure(state='disabled')
            self.status_label.configure(text="Status: Not found",
                                        text_color=COLORS['error'])
            MessageBox(self.winfo_toplevel(), "Not Found",
                       f"No soldier record found for ID:\n{system_id}", msg_type='warning')
            return

        # Show brief info
        visits = svc.get_visits(soldier['id'])
        info = (
            f"System ID: {soldier['system_id']}\n"
            f"Army No:   {soldier['army_no']}\n"
            f"Rank:      {soldier['rank']}\n"
            f"Name:      {soldier['name']}\n"
            f"Fmn:       {soldier.get('fmn', '')}\n"
            f"Mobile:    {soldier.get('mobile_no', '')}\n"
            f"─────────────────────\n"
            f"Total Visits: {len(visits)}\n"
        )
        self.result_text.insert('1.0', info)
        self.result_text.configure(state='disabled')

        self.status_label.configure(text="Status: Record found!",
                                    text_color=COLORS['success'])

        # Show action buttons
        sid = soldier['system_id']

        make_button(self.action_frame, "🔍 View Details",
                    command=lambda: self.ctrl.show_soldier_detail(sid, back_to='scan'),
                    width=260, color=COLORS['info']).pack(pady=(4, 2))

        make_button(self.action_frame, "🖨  Print Code",
                    command=lambda: self._print_code(sid),
                    width=260, color=COLORS['accent']).pack(pady=2)

        make_button(self.action_frame, "🔄  Scan Again",
                    command=self.refresh,
                    width=260, color=COLORS['success']).pack(pady=(2, 4))

    def _print_code(self, system_id: str):
        """Print the barcode only, freshly drawn."""
        from app.services.soldier_service import SoldierService
        path = SoldierService().regenerate_qr(system_id)
        if not path or not print_file(QRService.print_path(path)):
            MessageBox(self.winfo_toplevel(), "Print Error",
                       "Could not open the print window.", msg_type='error')

    # ── Lifecycle ─────────────────────────────────────────────────────────

    def refresh(self):
        """Called when navigating to this frame – reset state for reuse."""
        # Reset result text
        self.result_text.configure(state='normal')
        self.result_text.delete('1.0', 'end')
        self.result_text.insert('1.0', 'No scan yet.')
        self.result_text.configure(state='disabled')
        # Clear action buttons
        self._clear_action_buttons()
        self.status_label.configure(text="Status: Ready to scan",
                                    text_color=COLORS['text_secondary'])
        # Cursor in the box so a USB reader can scan straight away
        self.manual_entry.delete(0, 'end')
        self.manual_entry.focus_set()
