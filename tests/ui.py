"""Drives the real app window, placed off-screen so it does not get in the way."""
import os
import time
import tkinter
import unittest

import customtkinter as ctk

from tests import config, fresh_app
from app.ui.components.styled_widgets import MessageBox


class UITest(unittest.TestCase):
    PASSWORD = 'camp-pass-1'

    def setUp(self):
        self.printed, self.opened = [], []
        self._startfile = os.startfile
        os.startfile = lambda path, verb='open': (
            self.printed if verb == 'print' else self.opened).append(os.path.basename(path))
        self.auth, _ = fresh_app()
        self.auth.change_password(self.auth.user_id, self.PASSWORD)
        from app.services.soldier_service import SoldierService
        from app.ui.app_window import AppWindow
        self.svc = SoldierService()
        self.app = AppWindow()
        self.app.geometry('1366x768+-4000+0')
        self.app.report_callback_exception = self._callback_error
        self.errors = []
        self.pump()

    def tearDown(self):
        os.startfile = self._startfile
        for job in self.app.tk.splitlist(self.app.tk.call('after', 'info')):
            self.app.tk.call('after', 'cancel', job)
        self.app.destroy()
        self.assertEqual(self.errors, [])

    def _callback_error(self, exc, val, tb):
        import traceback
        self.errors.append(''.join(traceback.format_exception(exc, val, tb)))

    def pump(self, seconds=0.15):
        end = time.time() + seconds
        while time.time() < end:
            self.app.update()
            time.sleep(0.005)

    def login(self, user=config.DEFAULT_ADMIN_USER, password=PASSWORD):
        frame = self.app.frames['login']
        for entry, text in ((frame.username_entry, user), (frame.password_entry, password)):
            entry.delete(0, 'end')
            entry.insert(0, text)
        frame._do_login()
        self.pump()

    def key(self, widget, event, **kw):
        """Press a key. Windows only delivers keys to the window in front, and other tests
        may be running, so try again until it arrives."""
        got = []
        widget.bind(event, got.append, add='+')
        for _ in range(40):
            widget.focus_force()
            widget.event_generate(event, **kw)
            self.pump(0.05)
            if got or not widget.winfo_exists():
                break
        self.assertTrue(got or not widget.winfo_exists(), f'{event} was not delivered')
        self.pump()

    def frame(self, name):
        self.app.show_frame(name)
        self.pump()
        return self.app.frames[name]

    @staticmethod
    def walk(widget):
        yield widget
        for child in widget.winfo_children():
            yield from UITest.walk(child)

    def seen(self, widget):
        """A person could see it: on screen, with nothing stacked over it."""
        return bool(widget.winfo_viewable()) and not self.covered(widget)

    def texts(self, widget):
        """The text a person can see. Hidden or covered text does not count, so a screen
        that is built but not shown fails the test, as it would fail the clerk."""
        self.app.update_idletasks()         # what was just shown is laid out, as before anyone could look
        return [w.cget('text') for w in self.walk(widget) if isinstance(w, tkinter.Label) and self.seen(w)]

    def button(self, widget, text):
        found = [w for w in self.walk(widget)
                 if isinstance(w, (ctk.CTkButton, tkinter.Button)) and text in w.cget('text')]
        self.assertTrue(found, f'no button {text!r}')
        return found[0]

    def click(self, widget, text):
        """Only a button a person could see and click."""
        self.app.update_idletasks()
        found = [w for w in self.walk(widget)
                 if isinstance(w, (ctk.CTkButton, tkinter.Button)) and text in w.cget('text')]
        self.assertTrue(found, f'no button {text!r}')
        shown = [w for w in found if self.seen(w)]
        self.assertTrue(shown, f'button {text!r} cannot be seen, {self.why_unseen(found[0])}')
        shown[0].invoke()
        self.pump()

    def popups(self, kind=ctk.CTkToplevel):
        return [w for w in self.walk(self.app) if isinstance(w, kind)]

    def message(self):
        """Text of the one open message box, which is then closed."""
        boxes = self.popups(MessageBox)
        self.assertEqual(len(boxes), 1, [self.texts(b) for b in boxes])
        text = ' '.join(self.texts(boxes[0]))
        boxes[0].destroy()
        self.pump()
        return text

    def covered(self, widget):
        """What is stacked over it, or None: a sibling of it, or of a parent, that overlaps it."""
        def box(w):
            return w.winfo_rootx(), w.winfo_rooty(), w.winfo_rootx() + w.winfo_width(), w.winfo_rooty() + w.winfo_height()
        x1, y1, x2, y2 = box(widget)
        w = widget
        while w is not w.winfo_toplevel():
            p1, q1, p2, q2 = box(w.master)              # a parent shows only what is inside it
            x1, y1, x2, y2 = max(x1, p1), max(y1, q1), min(x2, p2), min(y2, q2)
            if x1 >= x2 or y1 >= y2:
                return None                             # scrolled out of view: reached by scrolling
            order = list(self.app.tk.splitlist(self.app.tk.call('winfo', 'children', str(w.master))))  # lowest first
            for name in order[order.index(str(w)) + 1:]:
                above = w.nametowidget(name)
                if above.winfo_toplevel() is above or not above.winfo_ismapped():
                    continue
                a1, b1, a2, b2 = box(above)
                if a1 < x2 and x1 < a2 and b1 < y2 and y1 < b2:
                    return above
            w = w.master
        return None

    def why_unseen(self, widget) -> str:
        if not widget.winfo_viewable():
            hidden = next(w for w in self._up(widget) if not w.winfo_ismapped())
            return f'not on screen: {hidden} is hidden'
        return f'covered by {self.covered(widget)}'

    @staticmethod
    def _up(widget):
        while widget is not None:
            yield widget
            widget = widget.master

    def visible(self, widget, inside):
        x = widget.winfo_rootx() - inside.winfo_rootx()
        y = widget.winfo_rooty() - inside.winfo_rooty()
        return bool(widget.winfo_ismapped() and x >= 0 and y >= 0
                    and x + widget.winfo_width() <= inside.winfo_width() + 1
                    and y + widget.winfo_height() <= inside.winfo_height() + 1)
