"""
QR Scan frame – webcam-based QR reader with live preview.
Uses a background thread for frame capture to prevent UI freezing.
"""
import queue
import threading
import customtkinter as ctk

from app.config import COLORS, FONT_SIZE_MD, FONT_SIZE_XL
from app.ui.components.styled_widgets import make_label, make_button, make_entry, MessageBox


class ScanFrame(ctk.CTkFrame):
    """Webcam QR scanning with live video feed (threaded)."""

    def __init__(self, parent, app_controller):
        super().__init__(parent, fg_color=COLORS['bg_primary'])
        self.ctrl = app_controller
        self._cap = None
        self._running = False
        self._after_id = None
        self._thread: threading.Thread | None = None
        self._frame_queue: queue.Queue = queue.Queue(maxsize=2)
        self._detected_id: str | None = None
        self._detection_lock = threading.Lock()
        self._build_ui()

    def _build_ui(self):
        # Header
        header = ctk.CTkFrame(self, fg_color=COLORS['header_bg'], corner_radius=0, height=65)
        header.pack(fill='x')
        header.pack_propagate(False)

        make_button(header, "← Back", command=self._go_back,
                    width=100, height=36, color='#555555',
                    font_size=13).pack(side='left', padx=15, pady=14)

        make_label(header, "SCAN QR CODE", size=FONT_SIZE_XL, bold=True,
                   color=COLORS['accent']).pack(side='left', padx=10, pady=12)

        body = ctk.CTkFrame(self, fg_color='transparent')
        body.pack(fill='both', expand=True, padx=20, pady=10)

        # Left: video feed
        left = ctk.CTkFrame(body, fg_color=COLORS['bg_card'], corner_radius=12,
                            border_width=1, border_color=COLORS['border'])
        left.pack(side='left', fill='both', expand=True, padx=(0, 10))

        self.video_label = ctk.CTkLabel(left, text="Camera feed will appear here\n\nClick 'Start Camera' to begin",
                                        font=ctk.CTkFont(size=16),
                                        text_color=COLORS['text_secondary'])
        self.video_label.pack(fill='both', expand=True, padx=10, pady=10)

        # Right: controls + result
        right = ctk.CTkFrame(body, fg_color='transparent', width=320)
        right.pack(side='right', fill='y', padx=(10, 0))
        right.pack_propagate(False)

        # Camera controls
        ctrl_card = ctk.CTkFrame(right, fg_color=COLORS['bg_card'], corner_radius=12,
                                 border_width=1, border_color=COLORS['border'])
        ctrl_card.pack(fill='x', pady=(0, 10))

        make_label(ctrl_card, "Camera Controls", size=16, bold=True,
                   color=COLORS['accent']).pack(pady=(15, 10))

        self.start_btn = make_button(ctrl_card, "📷  Start Camera",
                                     command=self._start_camera, width=260,
                                     color=COLORS['success'])
        self.start_btn.pack(pady=5, padx=20)

        self.stop_btn = make_button(ctrl_card, "⏹  Stop Camera",
                                    command=self._stop_camera, width=260,
                                    color=COLORS['error'])
        self.stop_btn.pack(pady=(5, 5), padx=20)

        self.status_label = make_label(ctrl_card, "Status: Idle", size=12,
                                       color=COLORS['text_secondary'])
        self.status_label.pack(pady=(5, 15))

        # Manual entry fallback
        manual_card = ctk.CTkFrame(right, fg_color=COLORS['bg_card'], corner_radius=12,
                                   border_width=1, border_color=COLORS['border'])
        manual_card.pack(fill='x', pady=10)

        make_label(manual_card, "Manual Entry", size=16, bold=True,
                   color=COLORS['accent']).pack(pady=(15, 10))
        make_label(manual_card, "Enter System ID manually:", size=12).pack(padx=20, anchor='w')

        self.manual_entry = make_entry(manual_card, placeholder="TC-YYYYMM-NNNNN", width=260)
        self.manual_entry.pack(padx=20, pady=5)

        make_button(manual_card, "🔍  Look Up",
                    command=self._manual_lookup, width=260,
                    color=COLORS['info']).pack(padx=20, pady=(5, 15))

        self.manual_entry.bind('<Return>', lambda e: self._manual_lookup())

        # Result area
        result_card = ctk.CTkFrame(right, fg_color=COLORS['bg_card'], corner_radius=12,
                                   border_width=1, border_color=COLORS['border'])
        result_card.pack(fill='both', expand=True, pady=(10, 0))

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

    # ── Camera Control ────────────────────────────────────────────────────

    def _start_camera(self):
        if self._running:
            return
        try:
            import cv2
            self._cap = cv2.VideoCapture(0, cv2.CAP_DSHOW)
            if not self._cap.isOpened():
                self._cap = cv2.VideoCapture(0)
            if not self._cap.isOpened():
                MessageBox(self.winfo_toplevel(), "Camera Error",
                           "Could not open webcam. Please check connection.",
                           msg_type='error')
                return
            self._running = True
            self._detected_id = None
            # Clear old frames
            while not self._frame_queue.empty():
                try:
                    self._frame_queue.get_nowait()
                except queue.Empty:
                    break

            self.status_label.configure(text="Status: Scanning...",
                                        text_color=COLORS['success'])

            # Start background capture thread
            self._thread = threading.Thread(target=self._capture_loop, daemon=True)
            self._thread.start()

            # Start UI update loop
            self._update_display()

        except ImportError:
            MessageBox(self.winfo_toplevel(), "Missing Dependency",
                       "OpenCV (cv2) is not installed.\nRun: pip install opencv-python",
                       msg_type='error')
        except Exception as e:
            MessageBox(self.winfo_toplevel(), "Camera Error", str(e), msg_type='error')

    def _stop_camera(self):
        was_running = self._running
        self._running = False
        if self._after_id:
            try:
                self.after_cancel(self._after_id)
            except Exception:
                pass
            self._after_id = None
        # Wait for thread to finish (briefly)
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=1.0)
        self._thread = None
        if self._cap:
            try:
                self._cap.release()
            except Exception:
                pass
            self._cap = None
        # Drain the frame queue
        while not self._frame_queue.empty():
            try:
                self._frame_queue.get_nowait()
            except queue.Empty:
                break
        # Only update UI if camera was actually running (avoids redundant destroy/recreate)
        if was_running:
            self.status_label.configure(text="Status: Stopped",
                                        text_color=COLORS['text_secondary'])
            # Destroy and recreate video label to avoid stale image refs
            try:
                parent = self.video_label.master
                self.video_label.destroy()
                self.video_label = ctk.CTkLabel(
                    parent,
                    text="Camera stopped.\nClick 'Start Camera' to resume.",
                    font=ctk.CTkFont(size=16),
                    text_color=COLORS['text_secondary'],
                )
                self.video_label.pack(fill='both', expand=True, padx=10, pady=10)
            except Exception:
                pass

    def _capture_loop(self):
        """Background thread: reads frames and decodes QR codes."""
        try:
            import cv2
            from app.services.qr_service import QRService
        except ImportError:
            return

        while self._running:
            if self._cap is None or not self._cap.isOpened():
                break
            try:
                ret, frame = self._cap.read()
                if not ret:
                    continue

                # Try QR decode
                decoded = QRService.decode_frame(frame)
                if decoded:
                    with self._detection_lock:
                        self._detected_id = decoded[0]
                    # Don't break – let the UI loop handle it

                # Put frame in queue (drop old if full)
                try:
                    self._frame_queue.put_nowait(frame)
                except queue.Full:
                    try:
                        self._frame_queue.get_nowait()
                        self._frame_queue.put_nowait(frame)
                    except Exception:
                        pass
            except Exception:
                pass

    def _update_display(self):
        """Main thread: updates display from the frame queue."""
        if not self._running:
            return

        # Check for QR detection
        detected = None
        with self._detection_lock:
            if self._detected_id:
                detected = self._detected_id
                self._detected_id = None

        if detected:
            self._on_qr_detected(detected)
            return

        # Get latest frame from queue (skip old ones)
        frame = None
        while not self._frame_queue.empty():
            try:
                frame = self._frame_queue.get_nowait()
            except queue.Empty:
                break

        if frame is not None:
            try:
                import cv2
                from PIL import Image

                frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                pil_img = Image.fromarray(frame_rgb)

                # Scale to fit
                display_w = max(self.video_label.winfo_width() - 20, 320)
                display_h = max(self.video_label.winfo_height() - 20, 240)
                pil_img = pil_img.resize((display_w, display_h), Image.LANCZOS)

                ctk_img = ctk.CTkImage(light_image=pil_img, dark_image=pil_img,
                                       size=pil_img.size)
                self.video_label.configure(image=ctk_img, text="")
                self.video_label._ctk_image = ctk_img  # prevent GC
            except Exception:
                pass

        if self._running:
            self._after_id = self.after(33, self._update_display)  # ~30 fps

    def _on_qr_detected(self, system_id: str):
        """Handle a detected QR code."""
        self._stop_camera()
        self._show_result(system_id)

    def _manual_lookup(self):
        system_id = self.manual_entry.get().strip()
        if not system_id:
            MessageBox(self.winfo_toplevel(), "Input Required",
                       "Please enter a System ID.", msg_type='warning')
            return
        self._show_result(system_id)

    def _go_back(self):
        """Context-aware back: reset scan first, navigate away second."""
        # If results / action buttons are visible, reset to clean scan state
        if self.action_frame.winfo_children():
            self._stop_camera()
            self.refresh()
            return
        # Otherwise navigate to previous page
        self._stop_camera()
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
        qr_path = soldier.get('qr_code_path', '')

        make_button(self.action_frame, "🔍 View Details",
                    command=lambda: self.ctrl.show_soldier_detail(sid, back_to='scan'),
                    width=260, color=COLORS['info']).pack(pady=(4, 2))

        make_button(self.action_frame, "🖨  Print QR Label",
                    command=lambda: self._open_print(sid, qr_path),
                    width=260, color=COLORS['accent']).pack(pady=2)

        make_button(self.action_frame, "🔄  Scan Again",
                    command=self.refresh,
                    width=260, color=COLORS['success']).pack(pady=(2, 4))

    def _open_print(self, system_id: str, qr_path: str):
        """Send QR label directly to Windows print dialog."""
        import os
        if not qr_path or not os.path.exists(qr_path):
            from app.services.soldier_service import SoldierService
            svc = SoldierService()
            qr_path = svc.regenerate_qr(system_id)
            if not qr_path:
                MessageBox(self.winfo_toplevel(), "Error",
                           "Could not generate QR label.", msg_type='error')
                return
        # Trigger Windows native print dialog directly
        try:
            import sys
            if sys.platform == 'win32':
                os.startfile(qr_path, 'print')
            else:
                from app.utils.helpers import open_file_external
                open_file_external(qr_path)
        except OSError:
            # Fall back to QR preview dialog
            from app.ui.components.qr_print_dialog import QRPrintDialog
            QRPrintDialog(self.winfo_toplevel(), qr_path, system_id)

    # ── Lifecycle ─────────────────────────────────────────────────────────

    def refresh(self):
        """Called when navigating to this frame – reset state for reuse."""
        self._detected_id = None
        # Recreate video label to avoid stale image references
        try:
            parent = self.video_label.master
            self.video_label.destroy()
            self.video_label = ctk.CTkLabel(
                parent,
                text="Camera feed will appear here\n\nClick 'Start Camera' to begin",
                font=ctk.CTkFont(size=16),
                text_color=COLORS['text_secondary'],
            )
            self.video_label.pack(fill='both', expand=True, padx=10, pady=10)
        except Exception:
            pass
        # Reset result text
        self.result_text.configure(state='normal')
        self.result_text.delete('1.0', 'end')
        self.result_text.insert('1.0', 'No scan yet.')
        self.result_text.configure(state='disabled')
        # Clear action buttons
        self._clear_action_buttons()
        self.status_label.configure(text="Status: Idle",
                                    text_color=COLORS['text_secondary'])

    def on_hide(self):
        """Called when navigating away – stop camera."""
        self._stop_camera()

    def destroy(self):
        self._stop_camera()
        super().destroy()

