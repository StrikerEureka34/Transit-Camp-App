"""
QR code generation, printable label creation, and webcam scanning.
"""
import os
from io import BytesIO

import qrcode
from PIL import Image, ImageDraw, ImageFont

from app.config import QR_DIR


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

        return label_path

    def _create_label(self, qr_img: Image.Image, system_id: str,
                      soldier: dict | None, out_path: str):
        """Create a printable label with QR + soldier info."""
        label_w, label_h = 500, 680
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
                f"Fmn: {soldier.get('fmn', '')}",
            ]
            for line in lines:
                draw.text((label_w // 2, y), line, fill='#333333',
                          font=font_body, anchor='mm')
                y += 30

        # Footer
        draw.line([(20, label_h - 50), (label_w - 20, label_h - 50)], fill='#999999')
        draw.text((label_w // 2, label_h - 25),
                  "Scan QR to retrieve record", fill='#666666',
                  font=font_small, anchor='mm')

        # Border
        draw.rectangle([(0, 0), (label_w - 1, label_h - 1)], outline='#333333', width=2)

        label.save(out_path, quality=95)

    # ── Scanning ──────────────────────────────────────────────────────────

    @staticmethod
    def decode_frame(frame):
        """Try to decode QR codes from an OpenCV BGR frame.
        Returns list of decoded strings.
        """
        results = []

        # Method 1 – pyzbar (more robust)
        try:
            from pyzbar import pyzbar as pyzbar_mod
            decoded = pyzbar_mod.decode(frame)
            for obj in decoded:
                text = obj.data.decode('utf-8', errors='ignore').strip()
                if text:
                    results.append(text)
            if results:
                return results
        except ImportError:
            pass
        except Exception:
            pass

        # Method 2 – OpenCV QRCodeDetector
        try:
            import cv2
            detector = cv2.QRCodeDetector()
            data, _, _ = detector.detectAndDecode(frame)
            if data:
                results.append(data.strip())
        except Exception:
            pass

        return results
