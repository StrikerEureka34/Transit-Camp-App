"""
QR Print Dialog – shows QR label preview and offers Print / Save options.
"""
import os
import customtkinter as ctk
from PIL import Image

from app.config import COLORS, FONT_FAMILY
from app.ui.components.styled_widgets import make_button, make_label, MessageBox
from app.services.qr_service import QRService
from app.utils.helpers import open_file_external, print_file


class QRPrintDialog(ctk.CTkToplevel):
    """Modal dialog showing a QR label preview with Print / Save buttons."""

    def __init__(self, parent, label_path: str, system_id: str = ""):
        super().__init__(parent)
        self.title(f"Label – {system_id}")
        self.geometry("580x660")
        self.resizable(False, False)
        self.grab_set()
        self.configure(fg_color=COLORS['bg_primary'])
        self.label_path = label_path
        self.transient(parent)

        # Buttons first, so they always keep their space
        btn_frame = ctk.CTkFrame(self, fg_color='transparent')
        btn_frame.pack(side='bottom', pady=15)

        make_button(btn_frame, "🖨  Print Code",
                    command=self._print_direct, width=140,
                    color=COLORS['accent']).pack(side='left', padx=6)

        make_button(btn_frame, "📂  Open File",
                    command=self._open_file, width=140,
                    color=COLORS['btn_primary']).pack(side='left', padx=6)

        make_button(btn_frame, "📁  Open Folder",
                    command=self._open_folder, width=140,
                    color=COLORS['info']).pack(side='left', padx=6)

        make_button(btn_frame, "Close",
                    command=self.destroy, width=80,
                    color='#555555').pack(side='left', padx=6)

        # Header
        make_label(self, "Label Preview", size=20, bold=True).pack(pady=(15, 5))
        make_label(self, system_id, size=16, color=COLORS['accent']).pack(pady=(0, 10))

        # Image preview
        if os.path.exists(label_path):
            pil_img = Image.open(label_path)
            # Scale to fit dialog
            max_w = 350
            ratio = max_w / pil_img.width
            new_h = int(pil_img.height * ratio)
            pil_img = pil_img.resize((max_w, new_h), Image.LANCZOS)
            ctk_img = ctk.CTkImage(light_image=pil_img, dark_image=pil_img,
                                   size=(max_w, new_h))
            img_label = ctk.CTkLabel(self, image=ctk_img, text="")
            img_label.pack(pady=5)
        else:
            make_label(self, "Label image not found.", color=COLORS['error']).pack(pady=20)

        self.after(50, self._center)

    def _center(self):
        self.update_idletasks()
        w, h = self.winfo_width(), self.winfo_height()
        pw, ph = self.master.winfo_width(), self.master.winfo_height()
        px, py = self.master.winfo_rootx(), self.master.winfo_rooty()
        x = px + (pw - w) // 2
        y = py + (ph - h) // 2
        self.geometry(f"+{x}+{y}")

    def _print_direct(self):
        """Print the code only; the soldier's details stay on screen."""
        path = QRService.print_path(self.label_path)
        if not os.path.exists(path) or not print_file(path):
            MessageBox(self, "Print Error",
                       "Could not open the print window.", msg_type='error')

    def _open_file(self):
        if os.path.exists(self.label_path):
            open_file_external(self.label_path)

    def _open_folder(self):
        folder = os.path.dirname(self.label_path)
        if os.path.isdir(folder):
            open_file_external(folder)

