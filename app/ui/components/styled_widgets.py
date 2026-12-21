"""
Re-usable styled widget helpers for the military-themed UI.
"""
import calendar as _cal
import tkinter
from datetime import datetime

import customtkinter as ctk
from app.config import COLORS, FONT_FAMILY, FONT_SIZE_MD, FONT_SIZE_SM


# ── Convenience Constructors ──────────────────────────────────────────────────

def make_label(parent, text, size=FONT_SIZE_MD, bold=False, color=None, **kw):
    weight = 'bold' if bold else 'normal'
    return ctk.CTkLabel(
        parent, text=text,
        font=ctk.CTkFont(family=FONT_FAMILY, size=size, weight=weight),
        text_color=color or COLORS['text_primary'],
        **kw,
    )


def make_entry(parent, placeholder='', width=280, show=None, **kw):
    return ctk.CTkEntry(
        parent, placeholder_text=placeholder, width=width,
        height=40,
        font=ctk.CTkFont(family=FONT_FAMILY, size=FONT_SIZE_MD),
        corner_radius=6,
        border_color=COLORS['border'],
        fg_color=COLORS['bg_input'],
        text_color=COLORS['text_primary'],
        placeholder_text_color=COLORS['text_secondary'],
        show=show,
        **kw,
    )


def make_time_entry(parent, width=200, default='', on_change=None):
    """24-hour time box: type 08:00 or 0800."""
    entry = make_entry(parent, placeholder='HH:MM', width=width)
    if default:
        entry.insert(0, default)
    if on_change:
        entry.bind('<KeyRelease>', lambda e: on_change())
    return entry


def make_button(parent, text, command=None, width=180, color=None, hover=None,
                height=42, font_size=FONT_SIZE_MD, **kw):
    return ctk.CTkButton(
        parent, text=text, command=command,
        width=width, height=height,
        font=ctk.CTkFont(family=FONT_FAMILY, size=font_size, weight='bold'),
        corner_radius=8,
        fg_color=color or COLORS['btn_primary'],
        hover_color=hover or COLORS['btn_hover'],
        text_color='white',
        **kw,
    )


def make_option_menu(parent, values, variable=None, width=280, command=None, **kw):
    return ctk.CTkOptionMenu(
        parent, values=values, variable=variable, command=command,
        width=width, height=40,
        font=ctk.CTkFont(family=FONT_FAMILY, size=FONT_SIZE_MD),
        fg_color=COLORS['bg_input'],
        button_color=COLORS['btn_primary'],
        button_hover_color=COLORS['btn_hover'],
        dropdown_fg_color=COLORS['bg_secondary'],
        dropdown_hover_color=COLORS['btn_primary'],
        text_color=COLORS['text_primary'],
        corner_radius=6,
        **kw,
    )


def make_combobox(parent, values, variable=None, width=280, **kw):
    return ctk.CTkComboBox(
        parent, values=values, variable=variable,
        width=width, height=40,
        font=ctk.CTkFont(family=FONT_FAMILY, size=FONT_SIZE_MD),
        fg_color=COLORS['bg_input'],
        border_color=COLORS['border'],
        button_color=COLORS['btn_primary'],
        button_hover_color=COLORS['btn_hover'],
        dropdown_fg_color=COLORS['bg_secondary'],
        dropdown_hover_color=COLORS['btn_primary'],
        text_color=COLORS['text_primary'],
        corner_radius=6,
        **kw,
    )


# ── Styled Card Frame ────────────────────────────────────────────────────────

class CardFrame(ctk.CTkFrame):
    """A rounded 'card' container with subtle styling."""
    def __init__(self, parent, **kw):
        kw.setdefault('fg_color', COLORS['bg_card'])
        kw.setdefault('corner_radius', 12)
        kw.setdefault('border_width', 1)
        kw.setdefault('border_color', COLORS['border'])
        super().__init__(parent, **kw)


# ── Status Badge ──────────────────────────────────────────────────────────────

def make_badge(parent, text, bg_color=COLORS['success']):
    return ctk.CTkLabel(
        parent, text=f"  {text}  ",
        font=ctk.CTkFont(family=FONT_FAMILY, size=FONT_SIZE_SM, weight='bold'),
        fg_color=bg_color,
        corner_radius=6,
        text_color='white',
        height=28,
    )


# ── Pop-up base ──────────────────────────────────────────────────────────────

class ModalDialog(ctk.CTkToplevel):
    """Pop-up that locks the rest of the app until it closes. If it was opened on top
    of another pop-up, that one is locked in again afterwards."""

    def __init__(self, parent, title: str):
        super().__init__(parent)
        self._under = self.grab_current()
        self._focus_after = parent.winfo_toplevel().focus_lastfor()
        self.title(title)
        self.configure(fg_color=COLORS['bg_primary'])
        self.transient(parent.winfo_toplevel())
        self.grab_set()
        self.after(50, self._center)

    def _center(self):
        self.update_idletasks()
        w, h = self.winfo_width(), self.winfo_height()
        pw, ph = self.master.winfo_width(), self.master.winfo_height()
        px, py = self.master.winfo_rootx(), self.master.winfo_rooty()
        x = px + (pw - w) // 2
        y = py + (ph - h) // 2
        self.geometry(f"+{x}+{y}")

    def destroy(self):
        super().destroy()
        if isinstance(self._under, ModalDialog) and self._under.winfo_exists():
            self._under.grab_set()
        if self._focus_after is not None and self._focus_after.winfo_exists():
            self._focus_after.focus_set()   # e.g. the scan box, ready for the next scan

    def _fit(self):
        """Size to the content, so buttons are never cut off; Escape closes."""
        self.resizable(False, False)
        self.update_idletasks()
        tkinter.Toplevel.geometry(self, '')
        self.focus_set()


# ── Confirmation Dialog ──────────────────────────────────────────────────────

class ConfirmDialog(ModalDialog):
    """Simple Yes / No confirmation dialog."""
    def __init__(self, parent, title="Confirm", message="Are you sure?",
                 on_confirm=None, on_cancel=None):
        super().__init__(parent, title)

        self._on_confirm = on_confirm
        self._on_cancel = on_cancel

        make_label(self, message, size=FONT_SIZE_MD, wraplength=400).pack(pady=(30, 20), padx=40)

        btn_frame = ctk.CTkFrame(self, fg_color='transparent')
        btn_frame.pack(pady=(10, 20))

        make_button(btn_frame, "Yes", command=self._yes,
                    width=120, color=COLORS['success']).pack(side='left', padx=10)
        make_button(btn_frame, "No", command=self._no,
                    width=120, color=COLORS['error']).pack(side='left', padx=10)
        self.bind('<Escape>', lambda e: self._no())
        self._fit()


    def _yes(self):
        self.destroy()   # first, so a pop-up opened by the action keeps its lock
        if self._on_confirm:
            self._on_confirm()

    def _no(self):
        self.destroy()
        if self._on_cancel:
            self._on_cancel()


# ── Message Box ───────────────────────────────────────────────────────────────

class MessageBox(ModalDialog):
    """Simple message display dialog."""
    def __init__(self, parent, title="Info", message="", msg_type="info"):
        super().__init__(parent, title)

        color_map = {
            'info': COLORS['info'],
            'success': COLORS['success'],
            'warning': COLORS['warning'],
            'error': COLORS['error'],
        }
        accent = color_map.get(msg_type, COLORS['info'])

        # Top colour bar
        bar = ctk.CTkFrame(self, height=6, fg_color=accent, corner_radius=0)
        bar.pack(fill='x')

        make_label(self, title, size=18, bold=True, color=accent).pack(pady=(15, 5))
        make_label(self, message, size=FONT_SIZE_MD, wraplength=400).pack(pady=5, padx=40)
        make_button(self, "OK", command=self.destroy, width=100,
                    color=accent).pack(pady=(15, 20))
        for key in ('<Return>', '<Escape>'):
            self.bind(key, lambda e: self.destroy())
        self._fit()



# ══════════════════════════════════════════════════════════════════════════════
#  DATE PICKER  –  CTkEntry + calendar popup
# ══════════════════════════════════════════════════════════════════════════════

class DatePickerEntry(ctk.CTkFrame):
    """Date entry with a popup calendar selector.  Value format: DD-MM-YYYY."""

    def __init__(self, parent, width=200, default='', on_change=None, **kw):
        super().__init__(parent, fg_color='transparent', **kw)
        self._on_change = on_change
        self._popup = None

        self._entry = ctk.CTkEntry(
            self, width=width - 42, height=40,
            font=ctk.CTkFont(family=FONT_FAMILY, size=FONT_SIZE_MD),
            corner_radius=6, border_color=COLORS['border'],
            fg_color=COLORS['bg_input'], text_color=COLORS['text_primary'],
            placeholder_text='DD-MM-YYYY',
            placeholder_text_color=COLORS['text_secondary'],
        )
        self._entry.pack(side='left')

        self._btn = ctk.CTkButton(
            self, text='📅', width=38, height=40, corner_radius=6,
            font=ctk.CTkFont(size=16),
            fg_color=COLORS['btn_primary'], hover_color=COLORS['btn_hover'],
            command=self._open_calendar,
        )
        self._btn.pack(side='left', padx=(4, 0))

        if default:
            self._entry.insert(0, default)

        # Fire callback on typing too
        self._entry.bind('<KeyRelease>', lambda e: self._fire_change())

    # public interface (same as CTkEntry) ---
    def get(self):
        return self._entry.get().strip()

    def delete(self, start, end):
        self._entry.delete(start, end)

    def insert(self, index, text):
        self._entry.insert(index, text)

    def configure(self, **kw):
        if 'state' in kw:
            self._entry.configure(state=kw.pop('state'))
            self._btn.configure(state=kw.get('state', 'normal'))
        super().configure(**kw)

    # --- calendar popup ---
    def _open_calendar(self):
        if self._popup and self._popup.winfo_exists():
            self._popup.focus()
            return
        self._popup = ModalDialog(self, 'Select Date')
        self._popup.geometry('310x340')
        self._popup.resizable(False, False)

        # determine initial date
        try:
            d = datetime.strptime(self.get(), '%d-%m-%Y')
        except Exception:
            d = datetime.now()

        self._cal_year = d.year
        self._cal_month = d.month

        self._nav_frame = ctk.CTkFrame(self._popup, fg_color='transparent')
        self._nav_frame.pack(fill='x', padx=10, pady=(10, 5))

        self._prev_btn = ctk.CTkButton(self._nav_frame, text='◀', width=40, height=30,
                                        fg_color=COLORS['btn_primary'],
                                        hover_color=COLORS['btn_hover'],
                                        command=self._prev_month)
        self._prev_btn.pack(side='left')

        self._month_label = ctk.CTkLabel(self._nav_frame, text='',
                                          font=ctk.CTkFont(family=FONT_FAMILY, size=15, weight='bold'),
                                          text_color=COLORS['accent'])
        self._month_label.pack(side='left', expand=True)

        self._next_btn = ctk.CTkButton(self._nav_frame, text='▶', width=40, height=30,
                                        fg_color=COLORS['btn_primary'],
                                        hover_color=COLORS['btn_hover'],
                                        command=self._next_month)
        self._next_btn.pack(side='right')

        self._grid_frame = ctk.CTkFrame(self._popup, fg_color='transparent')
        self._grid_frame.pack(fill='both', expand=True, padx=10, pady=5)

        self._draw_calendar()

        # Today button
        ctk.CTkButton(self._popup, text='Today', width=80, height=30,
                       fg_color=COLORS['info'], hover_color=COLORS['btn_hover'],
                       font=ctk.CTkFont(size=12, weight='bold'),
                       command=self._select_today).pack(pady=(0, 10))

    def _draw_calendar(self):
        for w in self._grid_frame.winfo_children():
            w.destroy()

        self._month_label.configure(
            text=f'{_cal.month_name[self._cal_month]}  {self._cal_year}')

        days = ['Mo', 'Tu', 'We', 'Th', 'Fr', 'Sa', 'Su']
        for c, d in enumerate(days):
            ctk.CTkLabel(self._grid_frame, text=d, width=38, height=26,
                         font=ctk.CTkFont(family=FONT_FAMILY, size=11, weight='bold'),
                         text_color=COLORS['accent']).grid(row=0, column=c, padx=1, pady=1)

        cal_obj = _cal.Calendar(firstweekday=0)
        weeks = cal_obj.monthdayscalendar(self._cal_year, self._cal_month)
        today = datetime.now()
        for r, week in enumerate(weeks, start=1):
            for c, day in enumerate(week):
                if day == 0:
                    ctk.CTkLabel(self._grid_frame, text='', width=38, height=30).grid(
                        row=r, column=c, padx=1, pady=1)
                else:
                    is_today = (day == today.day and self._cal_month == today.month
                                and self._cal_year == today.year)
                    bg = COLORS['accent'] if is_today else COLORS['bg_card']
                    fg = 'black' if is_today else COLORS['text_primary']
                    btn = ctk.CTkButton(
                        self._grid_frame, text=str(day), width=38, height=30,
                        corner_radius=6, fg_color=bg,
                        hover_color=COLORS['sidebar_active'],
                        text_color=fg,
                        font=ctk.CTkFont(size=12),
                        command=lambda dd=day: self._pick(dd),
                    )
                    btn.grid(row=r, column=c, padx=1, pady=1)

    def _prev_month(self):
        if self._cal_month == 1:
            self._cal_month = 12
            self._cal_year -= 1
        else:
            self._cal_month -= 1
        self._draw_calendar()

    def _next_month(self):
        if self._cal_month == 12:
            self._cal_month = 1
            self._cal_year += 1
        else:
            self._cal_month += 1
        self._draw_calendar()

    def _pick(self, day):
        val = f'{day:02d}-{self._cal_month:02d}-{self._cal_year}'
        self._entry.delete(0, 'end')
        self._entry.insert(0, val)
        if self._popup and self._popup.winfo_exists():
            self._popup.destroy()
        self._popup = None
        self._fire_change()

    def _select_today(self):
        t = datetime.now()
        self._pick_full(t.day, t.month, t.year)

    def _pick_full(self, day, month, year):
        val = f'{day:02d}-{month:02d}-{year}'
        self._entry.delete(0, 'end')
        self._entry.insert(0, val)
        if self._popup and self._popup.winfo_exists():
            self._popup.destroy()
        self._popup = None
        self._fire_change()

    def _fire_change(self):
        if self._on_change:
            self._on_change()
