"""
Shows a soldier's label and prints its barcode.
"""
import os

import customtkinter as ctk
from PIL import Image

from app.services.qr_service import QRService
from app.ui.components.styled_widgets import MessageBox, ModalDialog, make_button
from app.utils.helpers import open_file_external, print_file


class QRPrintDialog(ModalDialog):
    def __init__(self, parent, label_path: str, system_id: str):
        super().__init__(parent, f"Label {system_id}")
        self.label_path = label_path
        image = Image.open(label_path)
        size = (350, 350 * image.height // image.width)
        ctk.CTkLabel(self, text="", image=ctk.CTkImage(image, size=size)).pack(padx=28, pady=(24, 16))
        row = ctk.CTkFrame(self, fg_color='transparent')
        row.pack(padx=28, pady=(0, 24))
        make_button(row, "Print", self._print, main=True).pack(side='left')
        make_button(row, "Open folder", self._open_folder).pack(side='left', padx=10)
        make_button(row, "Close", self.destroy, width=90).pack(side='left')
        self._fit()

    def _print(self):
        """Print the code only; the soldier's details stay on screen."""
        if not print_file(QRService.print_path(self.label_path)):
            MessageBox(self, "Could not print", "Windows could not open the print window.")

    def _open_folder(self):
        open_file_external(os.path.dirname(self.label_path))
