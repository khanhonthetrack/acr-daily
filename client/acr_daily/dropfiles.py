"""Files dropped from Windows' Explorer on a Tk widget (22 Dec 2026): the widget's own window takes WM_DROPFILES (Tk has no
drag and drop of its own). Only that small window's messages come through here, and they are only noted: Tk isn't called
from inside one (it is waiting in the very call), the page picks them up at its next draw (take). For a Canvas or a Frame:
a Label or a Button is a Windows button with a procedure of Tk's own, and Tk stops the app when the two cross."""
import ctypes
import os

WM_DROPFILES, GWLP_WNDPROC = 0x0233, -4
_kept = {}                               # window -> its procedures (kept: Windows calls them until the window is gone)


class Drop:
    def __init__(self, widget):
        self.got, self.hwnd = [], None
        if os.name != 'nt' or widget.winfo_class() not in ('Canvas', 'Frame'):
            return
        try:
            self._take_over(widget)
        except (AttributeError, OSError):                # (without it: ADD A MOD, the same with a file dialog)
            self.hwnd = None

    def _take_over(self, widget):
        from ctypes import wintypes as w
        u, sh = ctypes.WinDLL('user32', use_last_error=True), ctypes.WinDLL('shell32')
        proc_t = ctypes.WINFUNCTYPE(ctypes.c_ssize_t, w.HWND, w.UINT, ctypes.c_size_t, ctypes.c_ssize_t)
        u.SetWindowLongPtrW.argtypes, u.SetWindowLongPtrW.restype = [w.HWND, ctypes.c_int, ctypes.c_void_p], ctypes.c_void_p
        u.CallWindowProcW.argtypes = [ctypes.c_void_p, w.HWND, w.UINT, ctypes.c_size_t, ctypes.c_ssize_t]
        u.CallWindowProcW.restype = ctypes.c_ssize_t
        sh.DragAcceptFiles.argtypes, sh.DragAcceptFiles.restype = [w.HWND, w.BOOL], None
        sh.DragQueryFileW.argtypes, sh.DragQueryFileW.restype = [ctypes.c_void_p, w.UINT, w.LPWSTR, w.UINT], w.UINT
        sh.DragFinish.argtypes, sh.DragFinish.restype = [ctypes.c_void_p], None
        widget.update_idletasks()
        hwnd = widget.winfo_id()
        old = [None]

        def proc(h, msg, wp, lp):
            if msg == WM_DROPFILES:
                try:
                    paths = []
                    for i in range(min(sh.DragQueryFileW(wp, 0xFFFFFFFF, None, 0), 200)):
                        b = ctypes.create_unicode_buffer(sh.DragQueryFileW(wp, i, None, 0) + 1)
                        sh.DragQueryFileW(wp, i, b, len(b))
                        paths.append(b.value)
                    self.got.append(paths)
                finally:
                    sh.DragFinish(wp)
                return 0
            return u.CallWindowProcW(old[0], h, msg, wp, lp)
        cb = proc_t(proc)
        old[0] = u.SetWindowLongPtrW(hwnd, GWLP_WNDPROC, ctypes.cast(cb, ctypes.c_void_p))
        if not old[0]:
            raise OSError('no window procedure')
        _kept[hwnd] = (cb, old)
        self.hwnd = hwnd
        sh.DragAcceptFiles(hwnd, True)

        def back(e):                                     # (the widget going: its window as it was before)
            if e.widget is widget and self.hwnd:
                u.SetWindowLongPtrW(hwnd, GWLP_WNDPROC, old[0])
                self.hwnd = None
        widget.bind('<Destroy>', back, add='+')

    def take(self):
        """What was dropped since the last look: [[paths of one drop]]."""
        out = self.got[:]
        del self.got[:len(out)]
        return out
