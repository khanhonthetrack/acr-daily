"""os.startfile off the window's own thread.

PLAY ended the app (report #850, 1 Jan 2027: 0xC0000005, then 0xC000041D, "an exception in a window's callback", the last line
launch_game's os.startfile). Windows handles a window's waiting messages while it opens something, and startfile was called from a
button's click: Tk came back in the middle of its own callback. From a thread of its own there is no window for it to come back to.
webbrowser.open goes through os.startfile too on Windows, so every link in the app is covered by the one change.
"""
import os
import threading

WAIT_S = 1.0          # an error (nothing opens this kind of file) is there at once: waited for this long, then the click is over


def _com(on):
    """(the shell wants COM on the thread that opens something: single-threaded, as a window's thread has it)"""
    try:
        import ctypes
        if on:
            return ctypes.windll.ole32.CoInitializeEx(None, 0x2 | 0x4) >= 0
        ctypes.windll.ole32.CoUninitialize()
    except Exception:
        pass
    return False


def off_window(real, wait_s=WAIT_S):
    """real (os.startfile), done on a thread of its own when the window's thread asks. Its error is raised here as before."""
    def startfile(*a, **kw):
        if threading.current_thread() is not threading.main_thread():
            return real(*a, **kw)
        err = []

        def go():
            com = _com(True)
            try:
                real(*a, **kw)
            except Exception as e:
                err.append(e)
            finally:
                if com:
                    _com(False)
        t = threading.Thread(target=go, daemon=True)
        t.start()
        t.join(wait_s)
        if err:
            raise err[0]
    startfile.off_window = True
    return startfile


def install():
    """Once, as the app starts (app.main). Nothing to do where there is no startfile (Linux)."""
    real = getattr(os, 'startfile', None)
    if real is not None and not getattr(real, 'off_window', False):
        os.startfile = off_window(real)
