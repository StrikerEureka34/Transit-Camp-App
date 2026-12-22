"""
QR code / barcode generation and printable label creation.
"""
import os

import qrcode
from barcode import Code128
from barcode.writer import ImageWriter
from PIL import Image, ImageDraw, ImageFont

from app.config import QR_DIR


def make_barcode(text: str, px: int, height_mm: float, write_text: bool = False) -> Image.Image:
    """Code 128 barcode, for laser readers that cannot read QR codes.
    px = pixels per thinnest bar. Tying dpi to it keeps every bar a whole number of pixels."""
    unit = 25.4 / 75  # mm, thinnest bar
    return Code128(text, writer=ImageWriter()).render({
        'module_width': unit, 'module_height': height_mm, 'quiet_zone': 10 * unit,
        'dpi': 75 * px, 'write_text': write_text, 'font_size': 10, 'text_distance': 4,
    })


class QRService:
    """Generates QR codes and printable labels."""

    # ── Generation ────────────────────────────────────────────────────────

    def generate_qr(self, system_id: str, soldier: dict | None = None) -> str:
        """Generate a QR code PNG and a printable label. Returns label path."""
        # Raw QR
        qr = qrcode.QRCode(version=1, error_correction=qrcode.constants.ERROR_CORRECT_H,
                            box_size=10, border=4)
        qr.add_data(system_id)
        qr.make(fit=True)
        qr_img = qr.make_image(fill_color='black', back_color='white').convert('RGB')

        # Save raw QR
        raw_path = os.path.join(QR_DIR, f"{system_id}_qr.png")
        qr_img.save(raw_path)

        # Printable label
        label_path = os.path.join(QR_DIR, f"{system_id}_label.png")
        self._create_label(qr_img, system_id, soldier, label_path)
        # Square code for phones above the barcode for the scanner, so the scanner's line crosses only one.
        # The ID only: no name, rank or army number on paper
        code = make_barcode(system_id, px=4, height_mm=15, write_text=True)
        paper = Image.new('RGB', (max(code.width, qr_img.width), qr_img.height + code.height), 'white')
        paper.paste(qr_img, ((paper.width - qr_img.width) // 2, 0))
        paper.paste(code, ((paper.width - code.width) // 2, qr_img.height))
        paper.save(self.print_path(label_path), dpi=(300, 300))

        return label_path

    @staticmethod
    def print_path(label_path: str) -> str:
        """Code-only image that goes to the printer; the full label is for the screen."""
        return label_path.replace('_label.png', '_print.png')

    def _create_label(self, qr_img: Image.Image, system_id: str,
                      soldier: dict | None, out_path: str):
        """Create the on-screen label with QR, barcode and soldier info."""
        label_w, label_h = 500, 710
        label = Image.new('RGB', (label_w, label_h), 'white')
        draw = ImageDraw.Draw(label)

        # Try to load a nice font; fall back to default
        try:
            font_title = ImageFont.truetype("arialbd.ttf", 22)
            font_body = ImageFont.truetype("arial.ttf", 18)
            font_small = ImageFont.truetype("arial.ttf", 14)
        except OSError:
            try:
                font_title = ImageFont.truetype("segoeui.ttf", 22)
                font_body = ImageFont.truetype("segoeui.ttf", 18)
                font_small = ImageFont.truetype("segoeui.ttf", 14)
            except OSError:
                font_title = ImageFont.load_default()
                font_body = font_title
                font_small = font_title

        # Header
        draw.rectangle([(0, 0), (label_w, 50)], fill='#2D5A1E')
        draw.text((label_w // 2, 25), "TRANSIT CAMP", fill='white',
                  font=font_title, anchor='mm')

        # QR image (centred)
        qr_resized = qr_img.resize((300, 300), Image.NEAREST)
        label.paste(qr_resized, ((label_w - 300) // 2, 65))

        # System ID
        draw.text((label_w // 2, 385), system_id, fill='black',
                  font=font_title, anchor='mm')

        # Soldier info
        y = 420
        if soldier:
            lines = [
                f"Rank: {soldier.get('rank', '')}",
                f"Name: {soldier.get('name', '')}",
                f"Army No: {soldier.get('army_no', '')}",
                f"Unit: {soldier.get('unit') or ''}",
                f"Fmn: {soldier.get('fmn') or ''}",
            ]
            for line in lines:
                draw.text((label_w // 2, y), line, fill='#333333',
                          font=font_body, anchor='mm')
                y += 30

        # Barcode of the same ID, for 1D laser readers (e.g. Symbol LS2208)
        barcode = make_barcode(system_id, px=2, height_mm=13)
        label.paste(barcode, ((label_w - barcode.width) // 2, 565))

        # Footer
        draw.line([(20, label_h - 50), (label_w - 20, label_h - 50)], fill='#999999')
        draw.text((label_w // 2, label_h - 25),
                  "Scan barcode to retrieve record", fill='#666666',
                  font=font_small, anchor='mm')

        # Border
        draw.rectangle([(0, 0), (label_w - 1, label_h - 1)], outline='#333333', width=2)

        label.save(out_path, quality=95)
