"""The app started while the stage lists are being made for ACR Launcher (rebuild.being_made): a small window says it is
coming. Nothing showed before, so it was started again and again, and all the copies opened one after the other, each as
the one before it was closed (issue #230, report #827, 29 Dec 2026). Only one copy waits: any other brings this window to
the front and quits."""
import ctypes
import time

from . import single
from .i18n import _

NAME = single.NAME + '.Waiting'
TITLE = 'ACR Daily · starting'          # (told apart from the app's own window)


class Closed(Exception):
    """The driver closed the window: this start is called off."""


class Window:
    """Made at the first pause() (no wait, no window)."""

    def __init__(self, make=None):
        self._make, self.root, self._closed = make, None, False

    def _open(self):
        import tkinter as tk
        r = tk.Tk()
        r.title(TITLE)
        r.configure(bg='#0d0d0f')
        r.resizable(False, False)
        tk.Label(r, text='ACR DAILY', bg='#0d0d0f', fg='#ffffff', font=('Segoe UI', 16, 'bold')).pack(padx=36, pady=(22, 4))
        tk.Label(r, text=_('Getting the stage lists ready. ACR Daily opens by itself in a moment.'), bg='#0d0d0f', fg='#b9bcc4',
                 font=('Segoe UI', 10), wraplength=340, justify='center').pack(padx=36, pady=(0, 24))
        r.protocol('WM_DELETE_WINDOW', self._close)
        r.update_idletasks()
        w, h = r.winfo_reqwidth(), r.winfo_reqheight()
        r.geometry('+%d+%d' % ((r.winfo_screenwidth() - w) // 2, (r.winfo_screenheight() - h) // 2))
        return r

    def _close(self):
        self._closed = True

    def pause(self, s):
        """single.acquire's sleep: the window alive meanwhile. Raises Closed."""
        end = time.monotonic() + s
        try:
            if self.root is None:
                self.root = (self._make or self._open)()
            while time.monotonic() < end and not self._closed:
                self.root.update()
                time.sleep(0.03)
        except Exception:                                # (no window to be had: waited all the same)
            time.sleep(max(0.0, end - time.monotonic()))
        if self._closed:
            self.close()
            raise Closed()

    def close(self):
        r, self.root = self.root, None
        if r is not None:
            try:
                r.destroy()
            except Exception:
                pass


def show():
    """The window of the copy that waits already, brought to the front. -> whether it is there."""
    try:
        u = ctypes.windll.user32
        u.FindWindowW.restype = ctypes.c_void_p
        h = u.FindWindowW(None, TITLE)
        if not h:
            return False
        u.ShowWindow(ctypes.c_void_p(h), 9)              # (SW_RESTORE)
        u.SetForegroundWindow(ctypes.c_void_p(h))
        return True
    except (AttributeError, OSError):
        return False


def wait(wait_s, window=None, acquire=single.acquire):
    """Wait for the lists, the one copy that does. -> True (this copy opens), False (the lists took too long: the app is
    said to be open), None (another copy waits, or the driver closed the window: quit without a word)."""
    if acquire():
        return True
    alone = single.hold(NAME)
    if alone is None:
        show()
        return None
    w = window or Window()
    try:
        return acquire(wait_s=wait_s, sleep=w.pause)
    except Closed:
        return None
    finally:
        w.close()
        single.let_go(alone)
