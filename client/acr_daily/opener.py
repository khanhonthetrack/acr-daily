"""Something opened by Windows: the game through Steam, a folder, a web page. Never on the window's own thread.

os.startfile (webbrowser.open's too) is ShellExecute: while it works it lets this thread's window messages through. On the window's thread that
is in the middle of a Tk callback, and one that reaches Python then (the window put away as the game comes up) finds no thread state: the app
ended on the spot, 0xC000041D, as the driver pressed PLAY (report #850, 1 Jan 2027, issue #254; the same crash made on purpose outside the
app, and gone with the call on a thread of its own)."""
import os
import threading
import webbrowser

ERROR_S = 1.5           # an error is told to the caller if it comes this soon (no such folder, nothing that opens it: at once)


def start(path):
    """os.startfile, on a thread of its own when asked from the window's. Raises what it raises (OSError; AttributeError: not Windows)."""
    run = os.startfile                                     # (not Windows: AttributeError, here)
    if threading.current_thread() is not threading.main_thread():
        run(path)
        return
    failed = []

    def go():
        com = None
        try:
            import ctypes
            com = ctypes.windll.ole32
            com.CoInitializeEx(None, 2 | 4)                # (ShellExecute hands some things to COM: a thread's own to set up)
        except (AttributeError, OSError):
            com = None
        try:
            run(path)
        except Exception as e:
            failed.append(e)
        finally:
            if com is not None:
                com.CoUninitialize()
    t = threading.Thread(target=go, name='open', daemon=True)
    t.start()
    t.join(ERROR_S)                                        # (waiting so lets no window message through)
    if failed:
        raise failed[0]


class _Pages(webbrowser.BaseBrowser):
    """The driver's own browser, opened as start() does."""

    def open(self, url, new=0, autoraise=True):
        try:
            start(url)
            return True
        except (OSError, AttributeError):
            return False                                   # (webbrowser tries the next one it knows)


def pages():
    """webbrowser.open goes through start() from here on (app.main). Windows only."""
    if os.name == 'nt':
        webbrowser.register('acr-daily', None, _Pages('acr-daily'), preferred=True)
