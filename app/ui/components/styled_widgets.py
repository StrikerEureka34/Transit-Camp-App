"""
Shared building blocks, so every screen looks and behaves the same.
"""
import calendar
import re
import time
import tkinter
from datetime import date
from tkinter import font as tkfont

import customtkinter as ctk

from app.config import COLORS, FONT_FAMILY, FONT_HEADING
from app.utils.helpers import parse_date
from app.utils.validators import normalise_date


# ── Text, boxes and buttons ───────────────────────────────────────────────────

EVERYONE = "Everyone"

def make_label(parent, text, size=15, bold=False, color=None, heading=False, **kw):
    kw.setdefault('anchor', 'w')
    kw.setdefault('justify', 'left')
    return ctk.CTkLabel(
        parent, text=text, text_color=color or COLORS['ink'],
        font=ctk.CTkFont(FONT_HEADING if heading else FONT_FAMILY, size, 'bold' if bold else 'normal'),
        **kw)


def make_title(parent, text):
    return make_label(parent, text, size=30, heading=True)


def make_entry(parent, width=200, default='', **kw):
    # No placeholder text: with one, CTkEntry can drop what a barcode reader types
    entry = ctk.CTkEntry(
        parent, width=width, height=42, corner_radius=4, border_width=1,
        font=ctk.CTkFont(FONT_FAMILY, 16), fg_color=COLORS['paper'],
        border_color=COLORS['line_dark'], text_color=COLORS['ink'], **kw)
    entry.insert(0, default)
    return entry


def make_button(parent, text, command=None, main=False, width=120, height=40):
    """Green for the one main action on a screen, white for the rest."""
    look = (dict(fg_color=COLORS['green'], hover_color=COLORS['green_dark'], text_color=COLORS['on_green'])
            if main else
            dict(fg_color=COLORS['paper'], hover_color=COLORS['hover'], text_color=COLORS['ink'],
                 border_width=1, border_color=COLORS['line_dark']))
    return ctk.CTkButton(parent, text=text, command=command, width=width, height=height,
                         corner_radius=4, font=ctk.CTkFont(FONT_FAMILY, 15, 'bold' if main else 'normal'), **look)


def make_switch(parent, values, variable, width=110):
    """Answers side by side, the chosen one green. It follows the variable, so code can set it too;
    an empty variable shows none chosen."""
    frame = ctk.CTkFrame(parent, fg_color='transparent')
    buttons = {v: make_button(frame, v, lambda v=v: variable.set(v), width=width, height=42) for v in values}
    for b in buttons.values():
        b.pack(side='left', padx=(0, 6))

    def paint(*_):
        for value, b in buttons.items():
            on = value == variable.get()
            b.configure(fg_color=COLORS['green' if on else 'paper'], hover_color=COLORS['green_dark' if on else 'hover'],
                        text_color=COLORS['on_green' if on else 'ink'], border_width=0 if on else 1,
                        font=ctk.CTkFont(FONT_FAMILY, 15, 'bold' if on else 'normal'))
    variable.trace_add('write', paint)      # ponytail: the variable lives and dies with this frame's form
    paint()
    return frame


def make_link(parent, text, command):
    return ctk.CTkButton(parent, text=text, command=command, width=10, height=28, corner_radius=4,
                         fg_color='transparent', hover_color=COLORS['hover'], text_color=COLORS['green'],
                         font=ctk.CTkFont(FONT_FAMILY, 15, 'bold'))


def make_option_menu(parent, values, variable, width=200, command=None):
    border = ctk.CTkFrame(parent, corner_radius=4, border_width=1, fg_color=COLORS['paper'],
                          border_color=COLORS['line_dark'])
    border.menu = ctk.CTkOptionMenu(
        border, values=values, variable=variable, command=command, width=width, height=38, corner_radius=4,
        font=ctk.CTkFont(FONT_FAMILY, 16), dropdown_font=ctk.CTkFont(FONT_FAMILY, 15),
        fg_color=COLORS['paper'], button_color=COLORS['hover'], button_hover_color=COLORS['line'],
        text_color=COLORS['ink'], dropdown_fg_color=COLORS['paper'],
        dropdown_hover_color=COLORS['hover'], dropdown_text_color=COLORS['ink'])
    border.menu.pack(padx=2, pady=2)
    return border


def scan_key(box, event, on_code):
    """For a scan box's key release. Opens on Enter, or a moment after a full label is in the box:
    a USB reader types like a keyboard, and many send no Enter. The moment lets the Enter of one
    that does land here, and not in the screen the scan opens, where Enter saves."""
    if getattr(box, 'scan_job', None):
        box.after_cancel(box.scan_job)
    box.scan_job = None
    text = box.get().strip()
    if text and event.keysym == 'Return':
        on_code()
    elif re.search(r'TC-\d{6}-\d{5}$', text, re.IGNORECASE):
        box.scan_job = box.after(100, on_code)


class TickMenu(ctk.CTkFrame):
    """A box that opens a list with tick boxes, grouped by kind. Ticking applies at once and the
    list stays open until Escape or a click outside. Nothing ticked reads "Everyone"."""

    def __init__(self, parent, width=170, command=None):
        super().__init__(parent, corner_radius=4, border_width=1, fg_color=COLORS['paper'],
                         border_color=COLORS['line_dark'])
        self.width, self.command, self.kinds, self.open = width, command, {}, False
        self.vars: dict[tuple, tkinter.BooleanVar] = {}
        self._font = ctk.CTkFont(FONT_FAMILY, 16)
        self.button = ctk.CTkButton(
            self, text=EVERYONE, command=self.toggle, width=width, height=38, corner_radius=4, anchor='w',
            font=self._font, fg_color=COLORS['paper'], hover_color=COLORS['hover'], text_color=COLORS['ink'])
        self.button.pack(padx=2, pady=2)
        top = self.winfo_toplevel()
        self.panel = ctk.CTkFrame(top, corner_radius=4, border_width=1, fg_color=COLORS['paper'],
                                  border_color=COLORS['line_dark'])
        self.panel.place(x=-4000, y=0)          # drawn off the window, so it opens in one piece
        top.bind('<Button-1>', self._clicked, add='+')
        top.bind('<Escape>', lambda e: self.close(), add='+')
        self.bind('<Unmap>', lambda e: self.close())

    def set_kinds(self, kinds: dict[str, list[str]]):
        """Keeps the ticks that still exist. Builds the list again only if the choices changed."""
        if kinds == self.kinds:
            return
        keep = {key for key, var in self.vars.items() if var.get() and key[1] in kinds.get(key[0], ())}
        self.kinds = {kind: list(choices) for kind, choices in kinds.items()}
        for w in self.panel.winfo_children():
            w.destroy()
        self.vars = {}
        grid = ctk.CTkFrame(self.panel, fg_color='transparent')     # one grid, so the columns line up
        grid.pack(fill='x', padx=12, pady=(10, 0))
        row = 0
        for kind, choices in self.kinds.items():
            make_label(grid, kind, size=13, bold=True, color=COLORS['quiet'], width=70).grid(row=row, column=0, sticky='nw', pady=4)
            for n, choice in enumerate(choices):
                self.vars[kind, choice] = var = tkinter.BooleanVar(value=(kind, choice) in keep)
                ctk.CTkCheckBox(
                    grid, text=choice, variable=var, command=self._changed, font=self._font,
                    checkbox_width=22, checkbox_height=22, corner_radius=3, fg_color=COLORS['green'],
                    hover_color=COLORS['green_dark'], border_color=COLORS['line_dark'], text_color=COLORS['ink'],
                    checkmark_color=COLORS['on_green']).grid(row=row + n // 4, column=n % 4 + 1, sticky='w', padx=(0, 14), pady=4)
            row += (len(choices) + 3) // 4
        make_link(self.panel, "Clear", self.clear).pack(anchor='w', padx=8, pady=(6, 8))
        self._label()

    def ticked(self) -> dict[str, set[str]]:
        found = {}
        for (kind, choice), var in self.vars.items():
            if var.get():
                found.setdefault(kind, set()).add(choice)
        return found

    def set_ticked(self, ticked: dict[str, set[str]]):
        for (kind, choice), var in self.vars.items():
            var.set(choice in ticked.get(kind, ()))
        self._label()

    def names(self) -> str:
        """The ticked choices, in the order of the list. Empty when nothing is ticked."""
        return ", ".join(choice for (kind, choice), var in self.vars.items() if var.get())

    def clear(self):
        self.set_ticked({})
        if self.command:
            self.command()

    def _changed(self):
        self._label()
        if self.command:
            self.command()

    def _label(self):
        text = self.names() or EVERYONE
        room = self.width - 30
        if self._font.measure(text) > room:
            while text and self._font.measure(text + '...') > room:
                text = text[:-1]
            text += '...'
        self.button.configure(text=text)

    def toggle(self):
        self.close() if self.open else self._open()

    def _open(self):
        top = self.winfo_toplevel()
        top.update_idletasks()
        x = min(self.winfo_rootx() - top.winfo_rootx(), top.winfo_width() - self.panel.winfo_reqwidth() - 8)
        y = self.winfo_rooty() - top.winfo_rooty() + self.winfo_height() + 2
        scale = self._get_widget_scaling()      # place() scales its numbers, winfo gives pixels
        self.panel.place(x=max(x, 0) / scale, y=y / scale)
        self.panel.tkraise()
        self.open = True

    def close(self):
        if self.open:
            self.panel.place(x=-4000, y=0)
            self.open = False

    def _clicked(self, event):
        inside = [str(self), str(self.panel)]
        if self.open and not any(str(event.widget) == p or str(event.widget).startswith(p + '.') for p in inside):
            self.close()


def make_combo(parent, width, on_change):
    """Pick from the list or type anything."""
    combo = ctk.CTkComboBox(
        parent, values=[], width=width, height=42, corner_radius=4, border_width=1,
        font=ctk.CTkFont(FONT_FAMILY, 16), dropdown_font=ctk.CTkFont(FONT_FAMILY, 15),
        fg_color=COLORS['paper'], border_color=COLORS['line_dark'], button_color=COLORS['hover'],
        button_hover_color=COLORS['line'], text_color=COLORS['ink'], dropdown_fg_color=COLORS['paper'],
        dropdown_hover_color=COLORS['hover'], dropdown_text_color=COLORS['ink'], command=lambda _: on_change())
    combo.bind('<KeyRelease>', lambda e: on_change())
    return combo


def add_field(row, label, make, hint=None):
    """Put a labelled box in a row. 'make' gets the parent and returns the box."""
    cell = ctk.CTkFrame(row, fg_color='transparent')
    cell.pack(side='left', padx=(0, 24), anchor='n')
    make_label(cell, label, size=14, bold=True).pack(anchor='w', pady=(0, 2))
    box = make(cell)
    box.pack(anchor='w')
    if hint is not None:
        box.hint = make_label(cell, hint, size=13, color=COLORS['quiet'])
        box.hint.pack(anchor='w')
    return box


class ScrollPage(ctk.CTkScrollableFrame):
    """Scrolls only when the content does not fit, and hides its bar otherwise."""

    def __init__(self, parent, fg_color=COLORS['page'], **kw):
        super().__init__(parent, fg_color=fg_color, corner_radius=0,
                         scrollbar_button_color=COLORS['line'],
                         scrollbar_button_hover_color=COLORS['line_dark'], **kw)
        self.bind('<Configure>', self._fit_bar, add='+')
        self._parent_canvas.bind('<Configure>', self._fit_bar, add='+')
        # Shown again at the same size, a canvas keeps what is on it hidden until Windows asks
        # for a repaint, and hidden boxes get no keys. Any setting makes it draw now.
        self._parent_canvas.bind('<Map>', lambda e: e.widget.configure(scrollregion=e.widget.cget('scrollregion')), add='+')

    def _fit_bar(self, _=None):
        if self.winfo_reqheight() > self._parent_canvas.winfo_height():
            self._scrollbar.grid()
        else:
            self._scrollbar.grid_remove()


# ── Table ─────────────────────────────────────────────────────────────────────

class Pager(ctk.CTkFrame):
    """'Page 2 of 6' with a button each way. Only there when there is more than one page."""

    def __init__(self, parent, on_turn, **place):
        super().__init__(parent, fg_color='transparent')
        self.page, self.on_turn, self.place_at = 0, on_turn, place
        self.back = make_button(self, "Previous page", lambda: self._turn(-1), width=130, height=32)
        self.label = make_label(self, "", color=COLORS['quiet'])
        self.next = make_button(self, "Next page", lambda: self._turn(1), width=130, height=32)
        for w in (self.back, self.label, self.next):
            w.pack(side='left', padx=(0, 14))

    def set_pages(self, pages: int):
        self.page = max(0, min(self.page, pages - 1))
        self.label.configure(text=f"Page {self.page + 1} of {pages}")
        self.back.configure(state='normal' if self.page else 'disabled')
        self.next.configure(state='normal' if self.page < pages - 1 else 'disabled')
        if pages > 1:
            self.pack(**self.place_at)
        else:
            self.pack_forget()

    def _turn(self, step):
        self.page += step
        self.on_turn()


def natural(text: str) -> list:
    """Sort key that puts 'Barrack A-2' before 'Barrack A-10'."""
    return [int(part) if i % 2 else part for i, part in enumerate(re.split(r'(\d+)', text.lower()))]


class Table(ctk.CTkFrame):
    """Ruled list, like a page of a register.

    columns: [(title, share of the width)], or (title, share, narrowest list it shows in), so a
    narrow window drops the least needed first. Each row passed to show() is a dict:
      cells    text, or (text, color) to make it stand out
      open     optional, called when the row is clicked
      buttons  optional [(text, command)], the first on the right
      note     optional (text, color), a line under the row
      sort     optional {column number: what to sort by}, where the text itself would sort wrongly
    With sortable=True a click on a heading sorts, another reverses, a third goes back.
    Long lists are split into pages: Windows cannot draw a list of 700 rows in one piece.
    """
    PAGE = 50

    def __init__(self, parent, columns, bold=None, buttons_width=0, empty="Nothing here yet.",
                 sortable=False, button_width=90):
        super().__init__(parent, fg_color=COLORS['paper'], corner_radius=0,
                         border_width=1, border_color=COLORS['line'])
        self.sortable, self.sorted_by = sortable, None      # (column number, backwards)
        self.columns, self.bold, self.buttons_width, self.empty = columns, bold, buttons_width, empty
        self.button_width, self._quiet_until = button_width, 0.0
        self.rows: list[dict] = []
        self._drawn, self._drawn_look = [], None        # the rows on screen, and how they looked
        self._drawn_width = 0
        self._old_colours = False
        self._job = None
        # Plain tkinter inside: ten times quicker than CustomTkinter for long lists
        self._head = tkinter.Frame(self)
        self._head.pack(fill='x', padx=2, pady=(2, 0))
        self._body = ScrollPage(self, fg_color=COLORS['paper'], height=100)
        self._body.pack(fill='both', expand=True, padx=2, pady=(0, 2))
        self._body._parent_frame.bind('<Configure>', self._resized, add='+')
        self.bind('<Map>', self._shown, add='+')
        # Before the list, so a short window shortens the list and not the buttons
        self.pager = Pager(self, self._turn, side='bottom', anchor='w', padx=18, pady=8, before=self._body._parent_frame)

    def show(self, rows: list[dict]):
        """Stays on the page it was on, or the last one if the list became shorter. Rows that look
        the same as those on screen are not drawn again: a long page takes most of a second."""
        self.rows = rows
        if (self._look(rows) == self._drawn_look and abs(self._width() - self._drawn_width) <= 2
                and not self._old_colours):
            self._drawn = self._page()      # their buttons now run the new rows' commands
        else:
            self._draw_rows()

    @staticmethod
    def _look(rows):
        return [(r['cells'], r.get('note'), [t for t, _ in r.get('buttons', ())], 'open' in r, r.get('sort'))
                for r in rows]

    def _page(self) -> list[dict]:
        first = self.pager.page * self.PAGE
        return self.in_order()[first:first + self.PAGE]

    def in_order(self) -> list[dict]:
        """All rows the way they are sorted now. Blanks go last in both directions."""
        if self.sorted_by is None:
            return self.rows
        column, backwards = self.sorted_by

        def key(row):
            cell = row['cells'][column]
            k = row.get('sort', {}).get(column, cell[0] if isinstance(cell, tuple) else cell)
            return natural(k) if isinstance(k, str) and k else k
        keyed = [(key(row), row) for row in self.rows]
        return [row for _, row in sorted((x for x in keyed if x[0] not in (None, '')), key=lambda x: x[0], reverse=backwards)
                ] + [row for k, row in keyed if k in (None, '')]

    def _sort_by(self, column):
        self.sorted_by = None if self.sorted_by == (column, True) else (column, self.sorted_by == (column, False))
        self.pager.page = 0
        self._turn()

    def _turn(self):
        self._draw_rows()
        self._body._parent_canvas.yview_moveto(0)

    def _set_appearance_mode(self, mode_string):
        super()._set_appearance_mode(mode_string)     # indoor / outdoor view changed
        if self.winfo_viewable():
            self._draw_rows()
        else:
            self._old_colours = True        # drawn again when it comes into view

    def _shown(self, _event):
        if self._old_colours:
            self._draw_rows()

    def _width(self) -> int:
        """Room for the rows, always less the scroll bar, so its coming and going draws nothing again."""
        return self._body._parent_frame.winfo_width() - self._body._scrollbar.winfo_reqwidth()

    def _resized(self, _event):
        if abs(self._width() - self._drawn_width) > 2:
            if self._job:
                self.after_cancel(self._job)
            self._job = self.after(60 if self._drawn_width else 1, self._draw_rows)

    def destroy(self):
        if self._job:
            self.after_cancel(self._job)
        super().destroy()

    def _draw_rows(self):
        self._job = None
        width = self._width()
        if width < 50:
            return                      # not on screen yet; drawn as soon as it is
        self._drawn_width, self._old_colours = width, False
        for w in (*self._head.winfo_children(), *self._body.winfo_children()):
            w.destroy()
        scale, pick = self._get_widget_scaling(), self._apply_appearance_mode
        paper = pick(COLORS['paper'])
        self._head.configure(bg=paper)
        pad = round(18 * scale)
        usable = width - 2 * pad - round(self.buttons_width * scale)
        shown = [i for i, (_, _, *least) in enumerate(self.columns) if not least or width >= least[0] * scale]
        shares = [self.columns[i][1] for i in shown]
        edges = [pad + usable * sum(shares[:i]) // sum(shares) for i in range(len(shares) + 1)]
        fonts = {(size, weight): tkfont.Font(family=FONT_FAMILY, size=-round(size * scale), weight=weight)
                 for size, weight in ((13, 'normal'), (15, 'normal'), (16, 'normal'), (16, 'bold'))}

        def put(row, i, text, font, color):
            room = edges[i + 1] - edges[i] - round(10 * scale)
            text = str(text)
            if font.measure(text) > room:
                while text and font.measure(text + '...') > room:
                    text = text[:-1]
                text += '...'
            cell = tkinter.Label(row, text=text, font=font, fg=pick(color), bg=paper, anchor='w', padx=0)
            cell.place(x=edges[i], width=edges[i + 1] - edges[i], relheight=1)
            return cell

        def button(row, text, command, width, right):
            """Plain tkinter too: a page of rows with CustomTkinter buttons took a second to draw."""
            edge = tkinter.Frame(row, bg=pick(COLORS['line_dark']), height=round(32 * scale),
                                 width=max(round(width * scale), fonts[15, 'normal'].measure(text) + round(16 * scale)))
            edge.pack_propagate(False)
            edge.pack(side='right', padx=(round(6 * scale), round(right * scale)))
            hover = pick(COLORS['hover'])
            b = tkinter.Button(edge, text=text, command=self._once(command), font=fonts[15, 'normal'], relief='flat',
                               bd=0, fg=pick(COLORS['ink']), bg=paper, activebackground=hover, cursor='hand2')
            b.pack(fill='both', expand=True, padx=1, pady=1)
            b.bind('<Enter>', lambda e: b.configure(bg=hover))
            b.bind('<Leave>', lambda e: b.configure(bg=paper))

        def rule(parent, color):
            tkinter.Frame(parent, bg=pick(color), height=1).pack(fill='x', padx=pad)

        titles = tkinter.Frame(self._head, bg=paper, height=round(36 * scale))
        titles.pack(fill='x')
        for n, i in enumerate(shown):
            title, here = self.columns[i][0], self.sorted_by and self.sorted_by[0] == i
            head = put(titles, n, title + (' ▼' if self.sorted_by[1] else ' ▲') if here else title,
                       fonts[13, 'normal'], COLORS['ink' if here else 'quiet'])
            if self.sortable:
                head.configure(cursor='hand2')
                head.bind('<Button-1>', lambda e, i=i: self._sort_by(i))
        rule(self._head, COLORS['line_dark'])

        if not self.rows:
            tkinter.Label(self._body, text=self.empty, font=fonts[16, 'normal'], fg=pick(COLORS['quiet']),
                          bg=paper).pack(anchor='w', padx=pad, pady=pad)
        self.pager.set_pages(-(-len(self.rows) // self.PAGE))
        self._drawn, self._drawn_look = self._page(), self._look(self.rows)
        for k, data in enumerate(self._drawn):
            row = tkinter.Frame(self._body, bg=paper, height=round(44 * scale))
            row.pack(fill='x')
            row.pack_propagate(False)
            cells = []
            for n, i in enumerate(shown):
                cell = data['cells'][i]
                text, color = cell if isinstance(cell, tuple) else (cell, None)
                strong = color in (COLORS['red'], COLORS['amber']) or i == self.bold
                cells.append(put(row, n, text, fonts[16, 'bold' if strong else 'normal'], color or COLORS['ink']))
            for n, (text, _) in enumerate(data.get('buttons', ())):
                button(row, text, lambda k=k, n=n: self._drawn[k]['buttons'][n][1](),
                       130 if len(text) > 9 else self.button_width, 18 if n == 0 else 0)
            if data.get('open'):
                self._make_clickable(row, cells, lambda k=k: self._drawn[k]['open']())
            if data.get('note'):
                text, color = data['note']
                tkinter.Label(self._body, text=text, font=fonts[16, 'bold'], fg=pick(color), bg=paper, anchor='w',
                              justify='left', wraplength=width - 2 * pad).pack(fill='x', padx=pad, pady=(0, 8))
            rule(self._body, COLORS['line'])
        self._fonts = fonts             # tkinter forgets fonts nobody holds on to

    def _once(self, command):
        """A double-click runs a row button once. Its second click would land on the row
        drawn in its place, and mark the next person left or entered."""
        def run():
            if time.monotonic() >= self._quiet_until:
                command()
                # From when the new rows are drawn: a slow laptop queues the second click meanwhile
                self._quiet_until = time.monotonic() + 0.5      # Windows' double-click time
        return run

    def _make_clickable(self, row, cells, command):
        def shade(name):
            for w in (row, *cells):
                w.configure(bg=self._apply_appearance_mode(COLORS[name]))
        for w in (row, *cells):
            w.configure(cursor='hand2')
            w.bind('<Button-1>', lambda e: command())
        row.bind('<Enter>', lambda e: shade('hover'))
        row.bind('<Leave>', lambda e: shade('paper'))


# ── Pop-ups ───────────────────────────────────────────────────────────────────

class ModalDialog(ctk.CTkToplevel):
    """Pop-up that locks the rest of the app until it closes. If it was opened on top
    of another pop-up, that one is locked in again afterwards."""
    _deactivate_windows_window_header_manipulation = True   # see AppWindow

    def __init__(self, parent, title: str):
        super().__init__(parent)
        self.withdraw()             # hidden while it is built: _fit shows it once, sized and centred
        self._under = self.grab_current()
        self._focus_after = parent.winfo_toplevel().focus_lastfor()
        self.title(title)
        self.configure(fg_color=COLORS['page'])
        self.transient(parent.winfo_toplevel())
        self.bind('<Escape>', lambda e: self.destroy())

    def iconbitmap(self, *_):
        """CustomTkinter calls this to put its own icon on every pop-up. Keep ours."""

    def destroy(self):
        super().destroy()
        if isinstance(self._under, ModalDialog) and self._under.winfo_exists():
            self._under.grab_set()
        if self._focus_after is not None and self._focus_after.winfo_exists():
            self._focus_after.focus_set()   # e.g. the scan box, ready for the next scan

    def _fit(self):
        """Size to the content, so buttons are never cut off, centre it over the app, and show it."""
        self.resizable(False, False)
        self.update_idletasks()
        tkinter.Toplevel.geometry(self, '')
        over = self.master.winfo_toplevel()
        x = over.winfo_rootx() + (over.winfo_width() - self.winfo_reqwidth()) // 2
        y = over.winfo_rooty() + (over.winfo_height() - self.winfo_reqheight()) // 2
        tkinter.Toplevel.geometry(self, f"+{x}+{y}")
        self.deiconify()
        self.grab_set()             # only a window on screen can hold the lock
        self.focus_set()


class ConfirmDialog(ModalDialog):
    """Asks a question. Escape or closing the window means no."""

    def __init__(self, parent, title, message, on_confirm, yes="Yes", no="No"):
        super().__init__(parent, title)
        make_label(self, message, size=16, wraplength=440).pack(anchor='w', padx=28, pady=(24, 18))
        row = ctk.CTkFrame(self, fg_color='transparent')
        row.pack(anchor='w', padx=28, pady=(0, 24))

        def confirm():
            self.destroy()      # first, so a pop-up opened by the action keeps its lock
            on_confirm()

        make_button(row, yes, confirm, main=True).pack(side='left', padx=(0, 10))
        make_button(row, no, self.destroy).pack(side='left')
        self._fit()


class MessageBox(ModalDialog):
    """Something the user has to know. Enter or Escape closes it."""

    def __init__(self, parent, title, message):
        super().__init__(parent, title)
        make_label(self, title, size=20, heading=True).pack(anchor='w', padx=28, pady=(22, 4))
        make_label(self, message, wraplength=440).pack(anchor='w', padx=28)
        make_button(self, "OK", self.destroy, main=True, width=100).pack(anchor='w', padx=28, pady=(18, 24))
        self.bind('<Return>', lambda e: self.destroy())
        self._fit()


# ── Date box ──────────────────────────────────────────────────────────────────

class DateBox(ctk.CTkFrame):
    """Type a date, or pick it from a small calendar."""

    def __init__(self, parent, width=200, default='', on_pick=None):
        super().__init__(parent, fg_color='transparent')
        self.on_pick = on_pick
        self.entry = make_entry(self, width=width - 40, default=default)
        self.entry.pack(side='left')
        make_button(self, "▾", self._open_calendar, width=36, height=42).pack(side='left', padx=(4, 0))
        self._popup = None

    def get(self):
        return self.entry.get().strip()

    def set(self, text):
        self.entry.delete(0, 'end')
        self.entry.insert(0, text)

    def _open_calendar(self):
        self._popup = ModalDialog(self, "Pick a date")
        shown = parse_date(normalise_date(self.get())) or date.today()
        self._show_month(shown.year, shown.month)
        self._popup._fit()

    def _show_month(self, year, month):
        for w in self._popup.winfo_children():
            w.destroy()
        top = ctk.CTkFrame(self._popup, fg_color='transparent')
        top.pack(fill='x', padx=16, pady=(16, 6))

        def move(step):
            n = year * 12 + month - 1 + step
            self._show_month(n // 12, n % 12 + 1)

        make_button(top, "<", lambda: move(-1), width=36, height=34).pack(side='left')
        make_button(top, ">", lambda: move(1), width=36, height=34).pack(side='right')
        make_label(top, f"{calendar.month_name[month]} {year}", bold=True, anchor='center').pack(expand=True)

        grid = ctk.CTkFrame(self._popup, fg_color='transparent')
        grid.pack(padx=16)
        for col, name in enumerate(('Mo', 'Tu', 'We', 'Th', 'Fr', 'Sa', 'Su')):
            make_label(grid, name, size=13, color=COLORS['quiet'], width=38, anchor='center').grid(row=0, column=col)
        for r, week in enumerate(calendar.monthcalendar(year, month), 1):
            for col, day in enumerate(week):
                if day:
                    chosen = date(year, month, day)
                    make_button(grid, str(day), lambda d=chosen: self._pick(d), width=38, height=34,
                                main=chosen == date.today()).grid(row=r, column=col, padx=1, pady=1)
        make_button(self._popup, "Today", lambda: self._pick(date.today())).pack(pady=(10, 16))

    def _pick(self, chosen):
        self._popup.destroy()
        self.set(chosen.strftime('%d-%m-%Y'))
        if self.on_pick:
            self.on_pick()
