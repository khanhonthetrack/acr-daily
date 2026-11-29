"""The app's windows and the game's: the drivers' colours, which screen a window is on, whether the game fills its
screen (no window of ours over it), keeping a card's window on top.

(The optional display windows, the stage strip and the delta trend, are gone: never on the screen since 0.1.6, the game
draws ACR Daily's displays, and the strip was taken out of the game on 19 Nov 2026; removed 29 Nov 2026.)
"""
import contextlib
import ctypes
import os
import time
import tkinter as tk
from ctypes import wintypes

from . import i18n

BG, LINE, LINE2 = '#0A0A0B', '#1F1F23', '#3A3A42'
WHITE, SOFT, FG2, MUTED = '#F4F4F5', '#D4D4D8', '#A1A1AA', '#85858E'
ACC, GOOD, BAD, SLOW = '#E30613', '#30D158', '#FF453A', '#FF9F0A'
FONT_C = i18n.font('Bahnschrift SemiBold Condensed')
# Windows over the game: none since 0.1.6 (the user, 20 Nov 2026: the displays are drawn in the game, ingamehud.py, so
# the windows on top of it had no point). The timer's window is still made, as the source of what the game draws, but
# never shown.
WINDOWS = False


# other drivers on the stage: their own colour each (same picks as the website's live map; red is you)
PALETTE = ['#5BA8FF', '#FF7AB6', '#4CD6C0', '#FF9F43', '#B48CFF', '#7BE07B', '#FFD60A', '#3DD5F3', '#F2A0FF', '#C8E06B']


def colours(ids, chosen=None):
    """{steamId: colour}: a different colour for everyone (by Steam id, the next free one on a clash); a colour bought in
    the shop (chosen: {steamId: colour}) comes first, as on the website."""
    out, used = {}, set()
    for sid, col in (chosen or {}).items():
        if str(sid) in {str(i) for i in ids}:
            out[str(sid)] = col
            if col in PALETTE:
                used.add(PALETTE.index(col))
    for sid in sorted(str(i) for i in ids):
        if sid in out:
            continue
        try:
            k = int(sid[-6:]) % len(PALETTE)
        except ValueError:
            k = 0
        for _i in range(len(PALETTE)):
            if k not in used:
                break
            k = (k + 1) % len(PALETTE)
        used.add(k)
        out[sid] = PALETTE[k]
    return out


def clamp(x, y, w, h, area):
    """(x, y) of a w x h window moved inside area = (left, top, right, bottom), as far as it fits."""
    left, top, right, bottom = area
    return max(left, min(int(x), right - w)), max(top, min(int(y), bottom - h))


def fit_on_screen(x, y, w, h):
    """(x, y) moved so a w x h window lies on the monitor nearest to it, inside its work area: a default or
    remembered position off every screen (one smaller than where it was set, or unplugged since) comes into view."""
    try:
        from ctypes import wintypes

        class MonitorInfo(ctypes.Structure):
            _fields_ = [('cbSize', wintypes.DWORD), ('rcMonitor', wintypes.RECT), ('rcWork', wintypes.RECT),
                        ('dwFlags', wintypes.DWORD)]
        u = ctypes.windll.user32
        u.MonitorFromRect.restype = wintypes.HMONITOR
        r = wintypes.RECT(int(x), int(y), int(x) + w, int(y) + h)
        mi = MonitorInfo()
        mi.cbSize = ctypes.sizeof(MonitorInfo)
        if not u.GetMonitorInfoW(u.MonitorFromRect(ctypes.byref(r), 2), ctypes.byref(mi)):   # 2: the nearest one
            return int(x), int(y)
        a = mi.rcWork
        return clamp(x, y, w, h, (a.left, a.top, a.right, a.bottom))
    except (AttributeError, OSError, ValueError):
        return int(x), int(y)


ON_TOP_S = 0.5


def overlap(a, b):
    """Do two rectangles (left, top, right, bottom) overlap?"""
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


class _Monitor(ctypes.Structure):
    """MONITORINFO."""
    _fields_ = [('cbSize', wintypes.DWORD), ('rcMonitor', wintypes.RECT), ('rcWork', wintypes.RECT),
                ('dwFlags', wintypes.DWORD)]


class _Windows:
    """The few Windows calls keep_on_top and GameScreen make (user32 and dwmapi, their own copies: other modules' calls
    keep their types)."""

    def __init__(self):
        from ctypes import wintypes
        self.wt = wintypes
        u = ctypes.WinDLL('user32')
        u.GetWindow.restype = u.GetParent.restype = wintypes.HWND
        u.GetWindow.argtypes = (wintypes.HWND, wintypes.UINT)
        u.GetParent.argtypes = u.IsWindowVisible.argtypes = u.IsIconic.argtypes = u.IsWindow.argtypes = (wintypes.HWND,)
        u.GetForegroundWindow.restype = wintypes.HWND
        u.GetForegroundWindow.argtypes = ()
        u.GetWindowRect.argtypes = (wintypes.HWND, ctypes.POINTER(wintypes.RECT))
        u.GetWindowThreadProcessId.argtypes = (wintypes.HWND, ctypes.POINTER(wintypes.DWORD))
        u.MonitorFromWindow.restype = wintypes.HANDLE
        u.MonitorFromWindow.argtypes = (wintypes.HWND, wintypes.DWORD)
        u.GetMonitorInfoW.argtypes = (wintypes.HANDLE, ctypes.c_void_p)
        try:                                                   # (Windows 10 1607 on)
            u.SetThreadDpiAwarenessContext.restype = ctypes.c_void_p
            u.SetThreadDpiAwarenessContext.argtypes = (ctypes.c_void_p,)
            self._dpi = u.SetThreadDpiAwarenessContext
        except AttributeError:
            self._dpi = None
        self.u = u
        try:
            self.d = ctypes.WinDLL('dwmapi')
            self.d.DwmGetWindowAttribute.argtypes = (wintypes.HWND, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD)
        except OSError:
            self.d = None

    @contextlib.contextmanager
    def physical(self):
        """Within it, windows' and screens' rectangles in the screen's own pixels (per-monitor DPI aware, on this thread
        only), whatever the app's DPI setting, so the game's window, its screen and the app's windows compare on a PC
        whose screens are scaled differently."""
        old = None
        if self._dpi is not None:
            try:
                old = self._dpi(ctypes.c_void_p(-4))           # DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2
            except OSError:
                old = None
        try:
            yield
        finally:
            if old:
                self._dpi(ctypes.c_void_p(old))

    def alive(self, h):
        return bool(h) and bool(self.u.IsWindow(h))

    def monitor(self, h):
        """(left, top, right, bottom) of the screen a window is on (most of it), or None."""
        m = self.u.MonitorFromWindow(h, 0)                   # MONITOR_DEFAULTTONULL
        if not m:
            return None
        mi = _Monitor()
        mi.cbSize = ctypes.sizeof(_Monitor)
        if not self.u.GetMonitorInfoW(m, ctypes.byref(mi)):
            return None
        r = mi.rcMonitor
        return r.left, r.top, r.right, r.bottom

    def wrapper(self, win):
        """The Windows window of a Tk toplevel (its frame, as set_locked uses it)."""
        return self.u.GetParent(win.winfo_id())

    def above(self, h):
        return self.u.GetWindow(h, 3)                                 # GW_HWNDPREV: the next one up

    def rect(self, h):
        r = self.wt.RECT()
        return (r.left, r.top, r.right, r.bottom) if self.u.GetWindowRect(h, ctypes.byref(r)) else None

    def shown(self, h):
        """On the screen: not hidden, minimised or cloaked (kept by Windows but not shown: a closed app's window)."""
        if not self.u.IsWindowVisible(h) or self.u.IsIconic(h):
            return False
        c = self.wt.DWORD()
        return not (self.d and self.d.DwmGetWindowAttribute(h, 14, ctypes.byref(c), 4) == 0 and c.value)   # DWMWA_CLOAKED

    def pid(self, h):
        p = self.wt.DWORD()
        self.u.GetWindowThreadProcessId(h, ctypes.byref(p))
        return p.value


_windows = None


def windows():
    """The Windows calls, or None (another system)."""
    global _windows
    if _windows is None:
        try:
            _windows = _Windows() if os.name == 'nt' else False
        except (AttributeError, OSError):
            _windows = False
    return _windows or None


def covered(hwnd, w):
    """Is a window of another program, on the screen, above this one and over any of it? (Our own windows don't count:
    the displays, the ghost cars, a dialog of the app.)"""
    me = w.rect(hwnd) if hwnd else None
    if not me:
        return False
    h = w.above(hwnd)
    for _i in range(500):                 # (Windows' list ends; never round and round all the same)
        if not h:
            return False
        r = w.rect(h)
        if r and overlap(me, r) and w.shown(h) and w.pid(h) != os.getpid():
            return True
        h = w.above(h)
    return False


def keep_on_top(win, w=None):
    """A shown overlay (a Tk toplevel) back on top if another program's window has come over it. -> True if it was.
    Never over the game in front filling its screen (game_in_front): put away then, and back once it isn't."""
    w = w or windows()
    if w is None:
        return False
    try:
        if game_in_front():
            if win.winfo_ismapped():
                win.withdraw()
                win._acr_held = True
            return False
        if getattr(win, '_acr_held', False) is True:
            win._acr_held = False
            win.deiconify()
            win.attributes('-topmost', True)
            return True
        if win.winfo_ismapped() and covered(w.wrapper(win), w):
            win.attributes('-topmost', True)
            return True
    except Exception:                     # (closed meanwhile...): never a reason to stop the app's tick
        pass
    return False


# ---- the game full screen: where a window over it costs it frames
# Windows shows a game that fills its screen (full screen, or a borderless window the size of the screen) straight on
# the screen; with a window of the app over it, Windows' compositor draws the game's picture with that window instead,
# FreeSync / G-SYNC stop, and with V-Sync on the game's FPS can halve (README, "The timer and the game's FPS"). A game
# in a smaller window is composed anyway (a window over it costs nothing more), and a window on another screen costs the
# game nothing: 'Hide while driving' (app.py) takes the app's windows off the screen the game fills, and only that one.
GAME_LOOK_S = 1.0          # the game's window looked at this often (does it fill its screen?)
GAME_FIND_S = 2.0          # ... and looked for this often while it isn't found
EDGE_PX = 2                # a window this close to its screen's edges fills it


def screen_filled(hwnd, w):
    """(left, top, right, bottom) of the screen a window fills, in the screen's pixels; False if it fills none (smaller
    than its screen, minimised, hidden or gone)."""
    if not w.alive(hwnd) or not w.u.IsWindowVisible(hwnd) or w.u.IsIconic(hwnd):
        return False
    with w.physical():
        r, m = w.rect(hwnd), w.monitor(hwnd)
    if not r or not m:
        return False
    e = EDGE_PX
    return m if r[0] <= m[0] + e and r[1] <= m[1] + e and r[2] >= m[2] - e and r[3] >= m[3] - e else False


def over(win, screen, w=None):
    """Is a Tk toplevel (shown or not: where it is, or was last) on that screen, any part of it? True when it can't be
    told (it goes, rather than cost the game)."""
    w = w or windows()
    if w is None:
        return True
    try:
        with w.physical():
            r = w.rect(w.wrapper(win))
    except Exception:
        return True
    return True if not r else overlap(r, screen)


def _find_game():
    from .ghostui import find_game_window          # (the game's window: class UnrealWindow, process acr.exe)
    return find_game_window()


class GameScreen:
    """The screen the game fills, for 'Hide while driving' (app.py). rect() -> (left, top, right, bottom) of it; False:
    the game fills no screen (in a window, minimised); None: can't be told (no Windows calls, or no game window found).
    Looked at every GAME_LOOK_S at most, its window looked for every GAME_FIND_S while not found, so asking on every
    tick (or every frame of the ghost cars) costs nothing."""

    def __init__(self, w=False, find=None, clock=time.monotonic):
        self.w = windows() if w is False else w
        self.find = find or _find_game
        self.clock = clock
        self.hwnd = None
        self._at = self._find_at = -1e9
        self._rect = None

    def rect(self):
        if self.w is None:
            return None
        now = self.clock()
        if now - self._at < GAME_LOOK_S:
            return self._rect
        self._at = now
        try:
            if self.hwnd and not self.w.alive(self.hwnd):
                self.hwnd = None
            if self.hwnd is None and now - self._find_at >= GAME_FIND_S:
                self._find_at = now
                self.hwnd = self.find() or None
            self._rect = screen_filled(self.hwnd, self.w) if self.hwnd else None
        except Exception:                 # (never a reason to stop the app's tick)
            self._rect = None
        return self._rect


# ---- never a window of the app over the game in front, filling its screen
# A window coming over a game that fills its screen makes Windows switch the game's picture from going straight to the
# screen to being composed with that window. With NVIDIA's frame generation (DLSS FG) on, the game's next present can
# fail on that switch ("Streamline/DLSSG present failed ... DXGI_ERROR_INVALID_CALL") and the game stops with a fatal
# error: Giulio Turatti, 22 Nov 2026, at the finish of three stages in a row, each time as the comment card's window came
# up over the results (the game hitched there, its mod's file stood still for 2 s, the app took it that the game no
# longer drew the card and showed its window). So the cards' windows (comment, next daily / time trial, ranked) are made
# hidden while the game is in front filling a screen (born), shown only through show_window, and put away again by
# keep_on_top (every card's tick) if the game comes to the front; the game draws them meanwhile (ingamehud.py).
_game_screen = None


def game_in_front():
    """Is the game's window the one in front, filling its screen? (False when it can't be told.)"""
    global _game_screen
    w = windows()
    if w is None:
        return False
    try:
        if _game_screen is None:
            _game_screen = GameScreen(w)
        if not _game_screen.rect() or not _game_screen.hwnd:
            return False
        return (w.u.GetForegroundWindow() or 0) == (_game_screen.hwnd or 0)
    except Exception:
        return False


def born(win):
    """A card's window just made (before Tk shows it): kept back while the game is in front filling its screen; its
    keep_on_top shows it once the game isn't."""
    try:
        if game_in_front():
            win.withdraw()
            win._acr_held = True
            return True
    except Exception:
        pass
    return False


def show_window(win):
    """A card's window shown, unless the game is in front filling its screen (kept back: keep_on_top shows it later).
    -> True if shown."""
    try:
        if game_in_front():
            win._acr_held = True
            if win.state() != 'withdrawn':
                win.withdraw()
            return False
        win._acr_held = False
        if win.state() == 'withdrawn':
            win.deiconify()
        return True
    except Exception:
        return False


def hide_window(win):
    """A card's window put away on purpose (the game draws it): not brought back by keep_on_top."""
    try:
        win._acr_held = False
        if win.state() != 'withdrawn':
            win.withdraw()
    except Exception:
        pass

