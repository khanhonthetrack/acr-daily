"""Ghost cars (a test): the window over the game that draws them, and its set-up window (ghostcars.py does the maths).

The overlay is one borderless, see-through, click-through window over the game's picture, redrawn about 60 times a
second from the game's shared memory (its own reader, so the app's 20 a second loop is not slowed down).

The camera: the game's own (cameras.json, per car), the one you are in followed by counting presses of the game's
camera key (C, or the wheel / pad button bound to it); clicking a camera in the set-up puts it right.

For development: ACR_DAILY_GHOST_TEST=1 draws in a plain 1280 x 720 window at (40, 40) instead of over the game (no
game window needed; with ACR_DAILY_REPLAY a recorded run plays as you).
"""
import ctypes
import math
import os
import struct
import threading
import time
import tkinter as tk
from ctypes import wintypes

from . import ghostcars as gc, livelink, liveries_ui, widgets
from .ingamehud import camera_groups
from .ingamenav import WINMM_LOCK
from .telemetry import ReplaySource, SharedMemory, _Block
from .i18n import _
from . import i18n

KEY = '#010203'                 # the see-through colour
BG, PANEL, LINE2 = '#0A0A0B', '#121214', '#2B2B31'
WHITE, SOFT, FG2, MUTED = '#F4F4F5', '#D4D4D8', '#A1A1AA', '#85858E'
ACC = '#E30613'
LIVE_COL = '#FFB547'            # another driver, live
FONT_C = i18n.font('Bahnschrift SemiBold Condensed')
FONT = i18n.font('Bahnschrift')
FRAME_MS = 16
PATH_DT_MS, PATH_N = 100, 30           # WATCH: the followed car's path ahead, a pose every 100 ms, 3 s of it (on_path)
SIGHT_EVERY = 6                 # frames between two line-of-sight checks
MOD_GONE_S = 5.0                # the mod's camera not moving on for this long: the mod is not running (boxes instead)
MAX_REAL = 10                   # real cars in the game at most: the nearest (a crowded start line costs the game)
MOST = (3, 5, MAX_REAL)         # ... the driver's own choice of it (SETTINGS, "Most cars at once"; issue #207)
STICK_M = 50.0                  # a real car already there keeps its place unless another is this much nearer
GAP_S = 0.2                     # each driver's gap to you worked out this often (not every frame: _gap)
DRAW_OUT_M = gc.MAX_DRAW_M + 50.0   # a real car already there goes only this far away (none flickers in and out)
SHARE_MS = 10                   # ghost cars off: your car read this often while driving, to be sent (_share: a 20 ms sample)
SHARE_IDLE_S = 60.0             # ghost cars off: the relay left this long after the game was last on a stage


def open_kept(path, write=False, binary=False):
    """A file kept open for good (read, or overwritten in place), the others free to read, write, replace or delete it
    meanwhile. The mod's files are never opened again each time: opening a file just changed costs a few ms (Windows'
    virus check), in the game too (mod/README.md). binary: bytes (the in-game timer's UTF-8, ingamehud.py)."""
    import msvcrt
    k = ctypes.WinDLL('kernel32', use_last_error=True)
    k.CreateFileW.restype = wintypes.HANDLE
    k.CreateFileW.argtypes = (wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD,
                              wintypes.DWORD, wintypes.HANDLE)
    h = k.CreateFileW(path, 0x80000000 | (0x40000000 if write else 0), 0x1 | 0x2 | 0x4, None,   # read (write); share all
                      4 if write else 3, 0x80, None)                                           # OPEN_ALWAYS / EXISTING
    if not h or h == ctypes.c_void_p(-1).value:
        raise OSError(ctypes.get_last_error(), 'cannot open', path)
    fd = msvcrt.open_osfhandle(h, os.O_RDWR if write else os.O_RDONLY)
    if binary:
        return os.fdopen(fd, 'r+b' if write else 'rb')
    return os.fdopen(fd, 'r+' if write else 'r', encoding='ascii', newline='')

user32 = ctypes.windll.user32 if os.name == 'nt' else None
kernel32 = ctypes.windll.kernel32 if os.name == 'nt' else None


def find_game_window():
    """The game's main window (class UnrealWindow, process acr.exe), or None."""
    if user32 is None:
        return None
    found = []
    proc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

    def each(h, _lp):
        if not user32.IsWindowVisible(h):
            return True
        cls = ctypes.create_unicode_buffer(64)
        user32.GetClassNameW(h, cls, 64)
        if cls.value != 'UnrealWindow':
            return True
        pid = wintypes.DWORD()
        user32.GetWindowThreadProcessId(h, ctypes.byref(pid))
        hp = kernel32.OpenProcess(0x1000, False, pid.value)          # PROCESS_QUERY_LIMITED_INFORMATION
        if hp:
            buf, n = ctypes.create_unicode_buffer(520), wintypes.DWORD(520)
            ok = kernel32.QueryFullProcessImageNameW(hp, 0, buf, ctypes.byref(n))
            kernel32.CloseHandle(hp)
            r = wintypes.RECT()
            user32.GetClientRect(h, ctypes.byref(r))
            if ok and os.path.basename(buf.value).lower() == 'acr.exe' and r.right > 400 and r.bottom > 300:
                found.append(h)
                return False
        return True
    user32.EnumWindows(proc(each), 0)
    return found[0] if found else None


def client_rect(hwnd):
    """(x, y, width, height) of a window's picture on the screen, or None."""
    if not hwnd or not user32.IsWindow(hwnd) or user32.IsIconic(hwnd):
        return None
    r = wintypes.RECT()
    user32.GetClientRect(hwnd, ctypes.byref(r))
    p = wintypes.POINT(0, 0)
    user32.ClientToScreen(hwnd, ctypes.byref(p))
    return p.x, p.y, r.right - r.left, r.bottom - r.top


def ours_in_front(game):
    """Is the game (or one of this app's own windows: the set-up while you line the view up) in front?"""
    fg = user32.GetForegroundWindow()
    if fg and fg == game:
        return True
    pid = wintypes.DWORD()
    user32.GetWindowThreadProcessId(fg, ctypes.byref(pid))
    return pid.value == os.getpid()


def most(cfg):
    """How many real cars at once, at most: the driver's choice (SETTINGS)."""
    n = cfg.get('most')
    return n if n in MOST else MAX_REAL


def config(s):
    cfg = s.setdefault('ghostCars', {})
    for k in gc.LEGACY:
        cfg.pop(k, None)
    cfg['view'] = {'cockpit': 'helmet', 'chase': 'near'}.get(cfg.get('view'), cfg.get('view'))
    if cfg.get('view') not in gc.GAME_VIEWS:
        cfg['view'] = 'bonnet'
    if not isinstance(cfg.get('adjust'), dict):
        cfg['adjust'] = {}
    if not cfg.get('nowOn'):        # (0.2.29: on for everyone, once; switched off after that, they stay off. An "off" from
        cfg['on'], cfg['nowOn'] = True, True       # before was the old default as a rule, not told apart from a choice)
    for k, v in gc.DEFAULTS.items():
        cfg.setdefault(k, v if not isinstance(v, dict) else dict(v))
    cfg['ingame'] = True           # (real cars in the game, always: the game mod is always in, app.IN_GAME; the boxes
    return cfg                     # over the game only until it runs)


# ---------------------------------------------------------------------- the game's camera key

BINDINGS = os.path.join(os.environ.get('LOCALAPPDATA') or '', 'acr', 'Saved', 'SaveGames', 'EnhancedInputUserSettings.sav')
XINPUT_RB = 0x0200                                   # the pad's right shoulder: the game's own pad binding
# Microsoft: "For performance reasons, don't call XInputGetState for an 'empty' user slot every frame": each such call
# looks for the pad again. Its four slots were all asked on every frame of the ghost cars (60 a second); a slot found
# empty is now asked again only this often (a pad plugged in is seen within that).
PAD_LOOK_S = 3.0


def camera_bindings(path=BINDINGS):
    """-> (keyboard virtual keys, [(vendor id, product id, button)]): what steps the game's camera on this PC.
    C, unless the player bound another key; plus the wheel button they bound (saved as "CycleCamera",
    "GenericUSBController_Button11_3670_0500", device, slot)."""
    from . import autodrive
    keys, joy = [], []
    try:
        with open(path, 'rb') as f:
            strs = [s for _o, s in autodrive._fstrings(f.read())]
    except OSError:
        strs = []
    for i, s in enumerate(strs[:-1]):
        if s != 'CycleCamera':
            continue
        k = strs[i + 1]
        m = __import__('re').match(r'GenericUSBController_Button(\d+)_([0-9A-Fa-f]{4})_([0-9A-Fa-f]{4})$', k)
        if m:
            joy.append((int(m.group(2), 16), int(m.group(3), 16), int(m.group(1))))
        elif k in autodrive.VK:
            keys.append(autodrive.VK[k])
    return (keys or [autodrive.VK['C']]), joy


class _JOYINFOEX(ctypes.Structure):
    _fields_ = [('dwSize', wintypes.DWORD), ('dwFlags', wintypes.DWORD), ('dwXpos', wintypes.DWORD),
                ('dwYpos', wintypes.DWORD), ('dwZpos', wintypes.DWORD), ('dwRpos', wintypes.DWORD),
                ('dwUpos', wintypes.DWORD), ('dwVpos', wintypes.DWORD), ('dwButtons', wintypes.DWORD),
                ('dwButtonNumber', wintypes.DWORD), ('dwPOV', wintypes.DWORD), ('dwReserved1', wintypes.DWORD),
                ('dwReserved2', wintypes.DWORD)]


class _XINPUT_STATE(ctypes.Structure):
    _fields_ = [('dwPacketNumber', wintypes.DWORD), ('wButtons', wintypes.WORD), ('rest', ctypes.c_byte * 10)]


class CameraKeys:
    """Counts presses of the game's camera key / buttons (only while the game is in front)."""

    def __init__(self):
        self.keys, self.joy = camera_bindings()
        self._was = {}
        self._joy_ids, self._joy_at = {}, -1e9
        try:
            self.winmm = ctypes.windll.winmm
        except Exception:
            self.winmm = None
        self.xinput = None
        self._pad_next = {}                              # an empty pad slot: when it is asked again (PAD_LOOK_S)
        for dll in ('xinput1_4', 'xinput1_3', 'xinput9_1_0'):
            try:
                self.xinput = getattr(ctypes.windll, dll)
                break
            except OSError:
                continue

    def _find_joys(self):
        """Which joystick ids are the bound wheels (by vendor / product id): looked for on a thread of its own, once
        a minute. A wheel's driver can fail inside Windows' joystick calls (an access violation in joyGetDevCapsW,
        seen 2026-11-10, after which the next call hung): then the wheel's button is given up for this session, and
        the window never waits on it."""
        now = time.monotonic()
        if now - self._joy_at < 60.0 or not self.joy or not self.winmm or getattr(self, '_joy_busy', False):
            return
        self._joy_at, self._joy_busy = now, True

        def look():
            found = {}
            try:
                caps = ctypes.create_string_buffer(728)
                for jid in range(16):
                    with WINMM_LOCK:                     # (ingamenav.WINMM_LOCK: one joystick call at a time)
                        got = self.winmm.joyGetDevCapsW(jid, caps, 728)
                    if got == 0:
                        mid, pid = struct.unpack_from('<HH', caps.raw, 0)
                        for vid, ppid, button in self.joy:
                            if (mid, pid) == (vid, ppid):
                                found.setdefault(jid, []).append(button)
                self._joy_ids = found
            except OSError:
                self.joy, self._joy_ids = [], {}
            finally:
                self._joy_busy = False
        threading.Thread(target=look, daemon=True).start()

    def _edge(self, key, down):
        was = self._was.get(key, False)
        self._was[key] = down
        return down and not was

    def poll(self, game_in_front):
        """-> how many presses since the last poll."""
        if not game_in_front:
            self._was = {}
            return 0
        n = 0
        for vk in self.keys:
            n += self._edge(('k', vk), bool(user32.GetAsyncKeyState(vk) & 0x8000))
        self._find_joys()
        info = _JOYINFOEX(dwSize=ctypes.sizeof(_JOYINFOEX), dwFlags=0x80)         # JOY_RETURNBUTTONS
        try:
            for jid, buttons in list(self._joy_ids.items()):
                if not WINMM_LOCK.acquire(blocking=False):
                    break                                # (a scan is in the driver: next poll)
                try:
                    got = self.winmm.joyGetPosEx(jid, ctypes.byref(info))
                finally:
                    WINMM_LOCK.release()
                if got == 0:
                    for b in buttons:
                        n += self._edge(('j', jid, b), bool(info.dwButtons >> (b - 1) & 1))
        except OSError:                                  # (the wheel's driver failing: its button given up, _find_joys)
            self.joy, self._joy_ids = [], {}
        if self.xinput:
            st, now = _XINPUT_STATE(), time.monotonic()
            for pad in range(4):
                if now < self._pad_next.get(pad, 0.0):
                    continue                             # (empty when last asked)
                if self.xinput.XInputGetState(pad, ctypes.byref(st)) == 0:
                    n += self._edge(('x', pad), bool(st.wButtons & XINPUT_RB))
                else:
                    self._pad_next[pad] = now + PAD_LOOK_S
        return n


def read_contacts(block):
    """The four tyre contact points (FL, FR, RL, RR, world) from the game's physics page, or None."""
    try:
        b = block.read()
    except Exception:
        return None
    if not b or len(b) < 468:
        return None
    pts = [struct.unpack_from('<3f', b, 420 + 12 * i) for i in range(4)]
    return pts if any(any(v) for v in pts) else None


class GhostOverlay:
    def __init__(self, app):
        self.app = app
        self.cfg = config(app.s)
        self.src = app.shm if isinstance(app.shm, ReplaySource) else SharedMemory()
        self.game, self.rect, self._rect_at, self._find_at = None, None, 0.0, 0.0
        self.status = _('Off')
        self._shown, self._n, self._sight = False, 0, True
        self._timer = False
        self.keys = CameraKeys() if user32 is not None else None
        self._phys, self.root, self._root_at = None, None, 0.0
        self._save_at = None
        self.live, self._live_want = None, None
        self.test = os.environ.get('ACR_DAILY_GHOST_TEST') == '1'
        self.win = tk.Toplevel(app.root)
        self.win.withdraw()
        self.win.overrideredirect(True)
        self.win.attributes('-topmost', True)
        if not self.test:
            self.win.attributes('-transparentcolor', KEY)
        self.win.configure(bg=KEY)
        self.c = tk.Canvas(self.win, bg='#202024' if self.test else KEY, highlightthickness=0, bd=0)
        self.c.pack(fill='both', expand=True)
        self.win.update_idletasks()
        self._click_through()
        self.win.after(500, self._loop)

    def _click_through(self):
        if self.test:
            return
        try:
            hwnd = user32.GetParent(self.win.winfo_id())
            LAYERED, TRANSPARENT, TOOLWINDOW, NOACTIVATE = 0x80000, 0x20, 0x80, 0x08000000
            style = user32.GetWindowLongW(hwnd, -20) | LAYERED | TRANSPARENT | TOOLWINDOW | NOACTIVATE
            user32.SetWindowLongW(hwnd, -20, style)
        except Exception:
            pass

    def _fine_timer(self, on):
        """Windows' timer to 1 ms while drawing (Tk's 16 ms waits are otherwise rounded up to 31)."""
        if on != self._timer:
            try:
                (ctypes.windll.winmm.timeBeginPeriod if on else ctypes.windll.winmm.timeEndPeriod)(1)
                self._timer = on
            except Exception:
                pass

    def _show(self, on):
        if on and not self._shown:
            self.win.deiconify()
            self.win.attributes('-topmost', True)
            self._click_through()
        elif not on and self._shown:
            self.c.delete('all')
            self.win.withdraw()
        self._shown = on

    def _loop(self):
        try:
            delay = self._frame()
        except Exception:
            import traceback
            traceback.print_exc()
            delay = 250
        self.win.after(delay, self._loop)

    # -------------------------------------------------------------- one frame

    def _watching(self):
        w = getattr(getattr(self, 'app', None), 'watch', None)
        return bool(w is not None and w.on)

    def _roaming(self):
        """Driving freely in SAPPORO TEINE RALLY SCHOOL with its "others' cars" on (school.py): everyone there shown,
        whatever the ghost cars' own switch (the user, 17 Dec 2026: "in free roam mode you could drive and hangout with
        everyone, see the ghosts")."""
        try:
            from . import school
            return school.roaming(self.app)
        except Exception:
            return False

    def _ingame_cfg(self):
        """Real cars in the game: the setting, or WATCH (the camera follows one of them), or the school's free drive."""
        return bool(self.cfg.get('ingame')) or self._watching() or self._roaming()

    def _frame(self):
        # (WATCH and the school's free drive: the others' cars, whatever the setting)
        if not self.cfg.get('on') and not self._watching() and not self._roaming():
            self.status = _('Off')
            self._show(False)
            return self._share()
        try:
            f = self.src.read()
        except Exception:
            f = None
        # (the relay only while you are on a stage, as with them off: on for everyone since 0.2.29, each app left open in
        # the menus would hold one of its connections)
        live = self._live_link(watch=True, on=self._watching() or self._roaming() or self._relay_due(f))
        if live is not None:
            live.spectating = self._watching()          # (WATCH: your car waits at the start: never shown standing)
            live.results_at = self._results_at()
            live.feed(f)
        if f is None or not f.track:
            self.status = _('Waiting for the game')
            self._show(False)
            self._fine_timer(False)
            if self._phys is not None:
                self._phys.close()
                self._phys = None
            return 250
        self._fine_timer(True)
        if not self._locate():
            self.status = _('Can\'t find the game\'s window')
            self._show(False)
            return 250
        self._follow_camera()
        self._car_root(f)
        if live is not None:
            live.root = self.root                       # (sent along: where your car's model sits, for the others)
            if hasattr(live, 'set_livery'):              # (and its livery: those watching you see it)
                live.set_livery(*liveries_ui.mine(self.app))
        # (a REPLAY watched: its one car, played from the file, nobody from the relay: replayplay.py)
        rp = getattr(getattr(self.app, 'watch', None), 'replay', None) if self._watching() else None
        if rp is not None and hasattr(rp, 'arm'):
            rp.arm(f)                                   # (it plays once you are at its start line)
        # (TV's comparison of two runs: the other car beside it, tvshow.Director.compare)
        others = ([rp] + list(getattr(rp, 'pair', None) or ())) if rp is not None else \
            live.others() if live is not None else []
        if rp is None and not self._watching():
            # (parked after their finish: ten of them hid the stop control from the next to finish. WATCH keeps them)
            now = time.monotonic()
            others = [d for d in others if not d.parked(now)]
            if self.cfg.get('hidden') and not self._roaming():   # (the driver's own button: app.flip_ghosts)
                self.status = _('Hidden with your button')
                if self._ingame_cfg():
                    self._write_ingame([])
                self._show(False)
                return FRAME_MS
        if not others:
            self.status = _('Nobody else on %s right now%s') % (f.track, self._live_note())
            if self._ingame_cfg():
                self._write_ingame([])                # (the mod takes the cars away)
            self._show(False)
            return FRAME_MS
        if not (self.test or self._watching() or ours_in_front(self.game)) or (f.clock_ms < 0 and not self._watching()):
            # (WATCH: the mod told where the cars go whatever window is in front: a click on another screen froze the
            # car followed)
            self._show(False)
            return FRAME_MS
        hide = self._app_hides()                        # 'Hide while driving': the window off the game, the mod's
        self._show(not hide)                            # real cars still told where to go
        self._draw(f, others, labels=not hide)
        return FRAME_MS

    def _app_hides(self):
        """No window over the game (0.1.6: the game draws ACR Daily's displays, widgets.WINDOWS): the cars and their
        names are the game mod's alone. (ACR_DAILY_GHOST_TEST: the test window still draws.)"""
        return not (widgets.WINDOWS or self.test)

    def _live_link(self, watch=True, on=True):
        """The connection to the live relay (made again when the server, your name or watch changes; on=False: none).
        watch: ghost cars on, the others' cars come too; off, yours is only sent (_share)."""
        want = None
        server = os.environ.get('ACR_DAILY_LIVE_SERVER') or self.cfg.get('liveServer') or ''   # (a test relay)
        if on and server.startswith(('ws://', 'wss://')):
            want = (server, self.app.s.get('name') or _('Driver'), bool(watch))
        if want != getattr(self, '_live_want', None):
            if getattr(self, 'live', None) is not None:
                self.live.close()
            self.live = livelink.LiveLink(want[0], want[1], ticket=self._ticket, watch=want[2]) if want else None
            self._live_want = want
            room_now = getattr(self.app, 'room_now', None)       # (in its room from the first word, not 0.5 s later)
            if self.live is not None and callable(room_now):
                try:
                    r = room_now()
                    self.live.room = r if isinstance(r, str) else None
                except Exception:
                    pass
        return self.live

    def _relay_due(self, f):
        """The relay is wanted now: you are on a stage, or were up to SHARE_IDLE_S ago, or in a crew's lobby."""
        now = time.monotonic()
        if f is not None and f.track:
            self._share_seen = now
        owner = getattr(self.app, 'crew_owner', lambda: None)()
        crew = bool(owner is not None and getattr(owner, 'room', lambda: None)())   # (a crew's lobby: its voice by the relay)
        return crew or now - getattr(self, '_share_seen', -1e9) < SHARE_IDLE_S

    def _results_at(self):
        """When the game's results screen last came up, as the mod tells it (app._results_screen_at), or None."""
        fn = getattr(self.app, '_results_screen_at', None)
        try:
            return (fn() or None) if callable(fn) else None
        except Exception:
            return None

    def _share(self):
        """Ghost cars off: your car still sent to the relay while you are on a stage (everyone with ghost cars on sees
        every driver), nothing drawn, nobody else's received. Signed in only (the relay wants the server's ticket);
        the connection made once you are on a stage, closed SHARE_IDLE_S after you left the game. -> the next frame's
        wait (ms)."""
        try:
            f = self.src.read()
        except Exception:
            f = None
        live = self._live_link(watch=False, on=bool(self.app.s.get('token')) and self._relay_due(f))
        if live is None:
            self._fine_timer(False)
            if self._phys is not None:
                self._phys.close()
                self._phys = None
            return 500
        live.results_at = self._results_at()
        live.feed(f)
        if f is None or not f.track:
            self._fine_timer(False)
            return 250
        self._car_root(f)
        live.root = self.root                           # (where your car's model sits, for the others' real cars)
        if hasattr(live, 'set_livery'):                  # (and its livery: those watching you see it)
            live.set_livery(*liveries_ui.mine(self.app))
        driving = f.clock_ms > 0
        self._fine_timer(driving)                       # (a sample each 50 ms of clock: polled every 25 ms)
        return SHARE_MS if driving else 100

    def _ticket(self):
        """The ACR Daily server's ticket for the relay (on the link's own thread), or None when not signed in."""
        api = getattr(self.app, 'api', None)
        if api is None or not self.app.s.get('token'):
            return None
        return api.live_ticket()

    def _live_note(self):
        live = getattr(self, 'live', None)
        if live is None:
            return ''
        return {'live': (' ' + _('· live: on')), 'connecting': (' ' + _('· live: connecting')), 'signin': (' ' + _('· live: sign in to the app first')),
                'offline': (' ' + _("· live: can't reach the server"))}.get(live.state, '')

    def _follow_camera(self):
        """The game's camera key / button pressed: the next camera, like the game. (Not while the mod runs: the
        game's own camera comes from it then, nothing to count.)"""
        if self.keys is None or self.test or self._ingame_on():
            return
        n = self.keys.poll(user32.GetForegroundWindow() == self.game)
        if n and self.cfg.get('follow', True):
            views = gc.GAME_VIEWS
            self.cfg['view'] = views[(views.index(self.cfg.get('view', 'bonnet')) + n) % len(views)]
            if self._save_at:
                self.win.after_cancel(self._save_at)
            self._save_at = self.win.after(1500, self.app.save_settings)

    def _car_root(self, f):
        """Where the game's camera positions are measured from (the car's root): the car's own from the table, else
        from the tyres, once a second."""
        known = gc.car_root_of(f.car)
        if known:
            self.root = known
            return
        now = time.monotonic()
        if now - self._root_at < 1.0 or isinstance(self.src, ReplaySource):
            return
        self._root_at = now
        if self._phys is None:
            try:
                self._phys = _Block('acpmf_physics', 480)
            except OSError:
                return
        pts = read_contacts(self._phys)
        if pts:
            fw, up = gc.car_root(pts, (f.x, f.y, f.z, f.heading, f.pitch, f.roll))
            if abs(fw) < 1.5 and -1.2 < up < -0.1:          # (a car in the air or a reset tells nothing)
                self.root = (fw, up) if self.root is None else (self.root[0] * 0.8 + fw * 0.2, self.root[1] * 0.8 + up * 0.2)

    def _locate(self):
        if self.test:
            if self.rect is None:
                self.rect = (40, 40, 1280, 720)
                self.win.geometry('1280x720+40+40')
            return True
        now = time.monotonic()
        if self.game and not user32.IsWindow(self.game):
            self.game = None
        if self.game is None and now - self._find_at > 2.0:
            self._find_at = now
            self.game = find_game_window()
        if self.game is None:
            return False
        if now - self._rect_at > 1.0 or self.rect is None:
            self._rect_at = now
            r = client_rect(self.game)
            if r is None:
                return False
            if r != self.rect:
                self.rect = r
                self.win.geometry('%dx%d+%d+%d' % (r[2], r[3], r[0], r[1]))
        return True

    def _draw(self, f, others=(), labels=True):
        """The others where they are: the mod told (real cars in the game), then their boxes and names drawn over the
        game (labels: False while the window is off the game, 'Hide while driving')."""
        c, cfg = self.c, self.cfg
        c.delete('all')
        w, h = self.rect[2], self.rect[3]
        view = cfg.get('view', 'bonnet')
        mount = gc.view_cfg(cfg, f.car, self.root)
        cam = self._game_camera(w, h) or gc.camera_for((f.x, f.y, f.z, f.heading, f.pitch, f.roll), mount, w, h)
        self._n += 1
        check = self._n % SIGHT_EVERY == 0
        cars = []                                       # (id, pose, colour, name, in sight, their car)
        countries = {}                                  # id -> two-letter country code (for the flag by their name)
        rates = {}                                      # id -> how the pose moves, per second (for the mod)
        status = []
        now = time.monotonic()
        sights = getattr(self, '_live_sight', {})
        watch = getattr(getattr(self, 'app', None), 'watch', None)
        for d in others:                                # live: where they are right now
            m = d.motion(now)
            if m is None:
                continue
            cid = 'L%d' % d.id
            pose, rates[cid] = m
            ahead = self._gap(d, f, now)
            if check and math.dist((f.x, f.y, f.z), pose[:3]) <= DRAW_OUT_M:   # (a label only near: sight only there)
                path = []
                if ahead is not None:
                    # (the gap is kept GAP_S: their trace may have changed under it since, a new run (or a TV replay's
                    # car, the last one's gap kept for its id), so that passed() finds you nowhere on it. None into
                    # path() threw and the whole frame was lost, the mod's cars not moved: 30 Nov 2026, in TV's half hour)
                    at = d.trace.passed(f.x, f.z)
                    if at is not None:
                        c = d.clock_now(now)
                        path = d.trace.path(at, c if c is not None else at, 4.0)
                sights[d.id] = gc.in_sight(cam.pos, pose[:3], path)
            cars.append((cid, pose, LIVE_COL, d.name, sights.get(d.id, True), (d.car, d.root)))
            country = getattr(d, 'country', None)
            if not country and watch is not None and hasattr(watch, 'country_of'):
                country = watch.country_of(d.name, getattr(d, 'sid', None))
            if country:
                countries[cid] = country
        self._live_sight = sights
        gaps = getattr(self, '_gaps', {})
        if len(gaps) > 2 * len(others) + 50:            # (drivers gone: their gaps not kept)
            ids = {d.id for d in others}
            self._gaps = {k: v for k, v in gaps.items() if k in ids}
        if others:
            status.append(_('%d on this stage') % len(others))
        ingame = self._ingame_on()
        mode = ((' ' + _('· real cars in the game')) if ingame else
                (' ' + _('· boxes until the game mod runs (restart the game)')) if cfg.get('ingame') else '')
        self.status = _('Live: %s · camera: %s%s%s') % (', '.join(status) or _('nobody yet'), gc.VIEW_NAMES.get(view, view),
                                                      mode, self._live_note())
        if self._ingame_cfg():                          # the mod puts real cars there (theirs): it is told where
            warm = {}                                   # (and which may come: made ahead while you wait, mod/README)
            many = self._most()                         # (fewer shown: no more than those and two to spare made, every
            for d in others:                            # model of them more for the graphics card to hold: 0.13 GB)
                cls = gc.car_class(d.car)
                if cls and (many == MAX_REAL or sum(warm.values()) < many + 2):
                    warm[cls] = min(MAX_REAL, warm.get(cls, 0) + 1)
            if self._watching() and getattr(self.app.watch, 'tv', False):
                # (TV: one more of each made ahead, for its replay's car: a car made at the cut was a hitch there; the
                # user, 1 Dec 2026: "The TV replay scene change is a bit lagging")
                warm = {cls: min(MAX_REAL + 2, n + 2) for cls, n in warm.items()}   # (two: a comparison's)
            # ... and their names, for the game to draw over them (whether one is in sight: the stretch of road
            # between, gc.in_sight; "show through trees and hills" shows them all; near and in front: the mod's)
            names = {cid: (label, colour, bool(seen or cfg.get('always')), self._flag_png(countries.get(cid)))
                     for cid, _p, colour, label, seen, _c in cars} if self._names_on() else {}
            cmp = self._compare_colours() if self._watching() else {}
            free = self._watching() and self.app.watch.free()
            if free:                                 # (FREE CAM: everyone's name, wherever they are: that's what it is for)
                names = {cid: (n[0], n[1], True, n[3]) for cid, n in names.items()}
            elif self._watching() and not cmp:         # (WATCH: no name over the car followed, the broadcast says who it
                names.pop(self.app.watch.ghost_id(), None)   # is: the user, 21 Nov 2026)
            for cid, colour in cmp.items():          # (TV's comparison: both named over their cars, red and blue, seen
                if cid in names:                     # through anything: the user, 3 Dec 2026, "highlight the two cars")
                    label, _c, _seen, flag = names[cid]
                    names[cid] = (label, colour, True, flag)
            self._write_ingame(self._real_cars(f, cars, rates), now, warm, names)
        if not labels:
            return
        if ingame and self._cam_names:                  # (the game draws the names itself: the mod says so, N)
            return
        drawn = []
        hidden = getattr(self, '_cam_hidden', set()) if self._cam_fresh else set()   # (the mod hid them: in your car)
        for cid, pose, colour, label, seen, _car in cars:
            if cid in hidden:
                continue
            dist = math.dist((f.x, f.y, f.z), pose[:3])
            if (seen or cfg.get('always')) and dist <= gc.MAX_DRAW_M and cam.depth(pose[:3]) >= 1.0:
                drawn.append((dist, pose, colour, label, cid))
        if not ingame:                                  # (real cars: never a box, even while the game loads one;
                                                        # the mod not running, e.g. just installed: boxes meanwhile)
            for dist, pose, colour, _label, _cid in sorted(drawn, key=lambda x: -x[0]):
                self._car(cam, pose, colour)            # far ones first: the nearest on top
        if not self._names_on():
            return
        labels = []                                     # (the nearest car's label keeps its place; the others move up)
        for dist, pose, colour, label, cid in sorted(drawn, key=lambda x: x[0]):
            top = cam.project(gc.add(pose[:3], (0.0, 1.6, 0.0)))
            if top:
                labels.append((top, colour, label, countries.get(cid)))     # (the name + flag: no distance, no gap)
        placed = []
        fh, fw = self._name_flag_size()
        gap = 5
        for (x, y), colour, text, country in labels:
            flag_img = self._flag_tk(country, fw, fh)
            tw = self._name_width(text)
            half = tw / 2.0 + ((fw + gap) / 2.0 if flag_img is not None else 0.0)
            while any(abs(x - px) < half + ph and abs(y - py) < 20 for px, py, ph in placed):
                y -= 20
            placed.append((x, y, half))
            tx = x + ((fw + gap) / 2.0 if flag_img is not None else 0.0)
            if flag_img is not None:
                self.c.create_image(tx - tw / 2.0 - gap, y, image=flag_img, anchor='se')
            self.c.create_text(tx + 1, y + 1, text=text, fill=BG, font=(FONT_C, 14), anchor='s')
            self.c.create_text(tx, y, text=text, fill=colour, font=(FONT_C, 14), anchor='s')

    def _names_on(self):
        """The drivers' names over the ghost cars: SETTINGS (the user, 25 Dec 2026: "turn on or off usernames"); WATCH and
        TV, a broadcast, always."""
        return bool(self.cfg.get('names', True)) or self._watching()

    def _name_font_obj(self):
        if hasattr(self, '_name_font'):
            return self._name_font
        try:
            import tkinter.font as tkfont
            f = tkfont.Font(root=getattr(self, 'win', None), family=FONT_C, size=14)
        except Exception:
            f = None
        self._name_font = f
        return f

    def _name_flag_size(self):
        """Flag height matching the nickname's height (ascent of FONT_C 14pt) and 3:2 width."""
        f = self._name_font_obj()
        try:
            fh = max(12, int(f.metrics('ascent'))) if f is not None else 18
        except Exception:
            fh = 18
        return fh, int(round(fh * 1.5))

    def _name_width(self, text):
        f = self._name_font_obj()
        if f is not None:
            try:
                return float(f.measure(text))
            except Exception:
                pass
        return 8.4 * len(text)

    @staticmethod
    def _flag_tk(country, w, h):
        try:
            from . import avatars
            return avatars.flag(country, w, h)
        except Exception:
            return None

    @staticmethod
    def _flag_png(country):
        try:
            from .ig_ranked import flag_png
            return flag_png(country)
        except Exception:
            return None

    # ---- the ACR Daily mod in the game (mod/ACRDailyGhosts): real cars, and the game's own camera

    def _ingame_path(self, name):
        from . import settings
        return os.path.join(settings.DIR, name)

    def _gap(self, d, f, now):
        """How far ahead of you they are (s), worked out GAP_S apart for each driver (spread over the frames: with 30
        on the stage, not all at once): enough for which stretch of road may hide them (the sight check)."""
        gaps = self.__dict__.setdefault('_gaps', {})
        at = gaps.get(d.id)
        if at is None or now - at[0] >= GAP_S:
            at = gaps[d.id] = (now + (d.id % 7) * 0.01, d.ahead_s(f.x, f.z, now))
        return at[1]

    def _compare_colours(self):
        """TV's comparison on screen: {the mod's car id: 'RRGGBB'}, the faster car red, the other blue
        (tvshow.CMP_COLOURS); {} otherwise."""
        try:
            from . import tvshow, watchstudio
            c = tvshow.director.clip
            w = self.app.watch
            if c is None or c.kind != 'compare' or getattr(w, 'replay', None) is not c.driver:
                return {}
            out = {'L%d' % c.driver.id: watchstudio.hexc(tvshow.CMP_COLOURS[1])}
            for p in getattr(c.driver, 'pair', None) or ():
                out['L%d' % p.id] = watchstudio.hexc(tvshow.CMP_COLOURS[0])
            return out
        except Exception:
            return {}

    def _most(self):
        """The most real cars now: the driver's choice; all of them where the others are what you came for (WATCH, the
        school's free drive)."""
        return MAX_REAL if self._watching() or self._roaming() else most(self.cfg)

    def _limited(self, n):
        """The mod shows n ghost cars at most, for the frame rate's sake (its camera line's G; None: all of them): said on
        the stage the first time, and each time in official.log, for Send diagnostics."""
        if n == getattr(self, '_limit', None):
            return
        self._limit = n
        from . import waiting
        waiting.note('ghost cars: %s' % ('all shown again' if n is None else
                                         '%d shown at most, the frame rate was low with more' % n))
        if n is not None and not getattr(self, '_limit_said', False):
            self._limit_said = True
            ig = getattr(self.app, 'ingame_app', None)
            if ig is not None:
                ig.flash(_('FEWER GHOST CARS: YOUR FRAME RATE WAS LOW'), 5.0)   # (not asked for: time to read it)

    def _real_cars(self, f, cars, rates):
        """The cars the mod is to show: the nearest (_most) within MAX_DRAW_M (one already shown: within DRAW_OUT_M,
        and STICK_M nearer than it is when ranked: no swapping back and forth). -> [(id, pose, rate, their car)]"""
        shown = getattr(self, '_real', set())
        near = []
        # (WATCH: the cars round the one followed, it first, wherever your own car stands: watch.py)
        centre = (f.x, f.y, f.z)
        target = self.app.watch.ghost_id() if self._watching() else None
        for cid, pose, _c, _l, _s, _car in cars:
            if cid == target:
                centre = pose[:3]
        if target is not None and self.app.watch.free() and self.app.watch.cam_at is not None:
            centre = self.app.watch.cam_at               # (FREE CAM: the cars round the camera)
        for cid, pose, _c, _l, _s, car in cars:
            d = -1e9 if cid == target else math.dist(centre, pose[:3])
            if d <= gc.MAX_DRAW_M or (cid in shown and d <= DRAW_OUT_M):
                near.append((d - (STICK_M if cid in shown else 0.0), cid, pose, car))
        near.sort(key=lambda x: x[0])
        out = [(cid, pose, rates.get(cid), car) for _d, cid, pose, car in near[:self._most()]]
        self._real = {x[0] for x in out}
        return out

    def _camera_text(self, now):
        """The mod's camera file, read through the file kept open (open_kept); opened again when it has not moved on
        for half a second (the mod made it again; an older mod swaps a new one in each time). None: not there."""
        fh = getattr(self, '_cam_fh', None)
        stale = now - max(getattr(self, '_cam_at', 0.0), getattr(self, '_cam_opened', 0.0)) > 0.5
        if fh is None or stale:
            if fh is not None:
                fh.close()
            self._cam_fh, self._cam_opened = None, now
            try:
                fh = self._cam_fh = open_kept(self._ingame_path('ingame-camera.txt'))
            except OSError:
                return None
        try:
            fh.seek(0)
            return fh.read()
        except (OSError, ValueError):
            fh.close()
            self._cam_fh = None
            return None

    _cam_names = False                                  # (the game draws the names: the mod's camera line says N)

    def _game_camera(self, w, h):
        """The game's camera as the mod wrote it lately, or None (the mod not running / Real cars off). A read that
        misses (a half-written line: its two numbers differ) keeps the last one read."""
        self._cam_fresh = False
        if not self._ingame_cfg():
            return None
        now = time.monotonic()
        try:
            parts = (self._camera_text(now) or '').split()
            seq, vals = int(parts[1]), [float(v) for v in parts[2:9]]
            torn = len(parts) > 9 and parts[9] != parts[1]
            # (after it: "H <id>... <seq>", the cars it hides while in yours: no name over them; "M <mode> <seq>";
            # "N 1 <seq>": the game draws the names itself, hud.lua)
            groups = camera_groups(parts)
            hidden = set(groups.get('H', ()))
            torn = torn or (len(parts) > 10 and parts[-1] != parts[1])
            if len(vals) == 7 and not torn and seq != getattr(self, '_cam_seq', None):
                self._cam_seq, self._cam_at, self._cam_vals, self._cam_hidden = seq, now, vals, hidden
                self._cam_names = 'N' in groups
                g = groups.get('G')
                self._limited(int(g[0]) if g else None)
                wt = getattr(getattr(self, 'app', None), 'watch', None)
                if wt is not None and wt.on:              # (WATCH: the camera shot the mod's director is on)
                    wt.seen_shot((groups.get('W') or [None])[0])
                    wt.cam_at = (vals[0] / 100.0, vals[2] / 100.0, vals[1] / 100.0)   # (the game's X, Y, Z in cm)
        except (ValueError, IndexError):
            pass
        vals = getattr(self, '_cam_vals', None)
        if vals is None or now - getattr(self, '_cam_at', 0.0) > 0.5:
            return None                                 # (not moving on: the game or the mod stopped)
        self._cam_fresh = True
        return gc.camera_from_game(vals, w, h, bool(self.cfg.get('mirror')))

    def _ingame_on(self):
        """Real cars on, and the mod seen running in the last MOD_GONE_S: a missed read of its camera, or the game
        busy for a moment, never brings the boxes back over the real cars."""
        return self._ingame_cfg() and time.monotonic() - getattr(self, '_cam_at', -1e9) < MOD_GONE_S

    def _write_ingame(self, cars, now=None, warm=None, names=None):
        """Where the real cars go (the game's units) and which car each one is, for the mod; a new file each time (it
        reads whole files). The car: the game's class of their car ('-': not known, the mod uses yours); placed by
        their car's root: its own from the table, else the one their app sent, else yours (it shows your car).
        With when (now, this PC's clock) and how each moves (per second): the mod carries them on every frame.
        names: {id: (name, colour, shown)}: "name <id> <seq> <1 / 0> <colour> <the name>" after its car, for the game
        to draw over it (hud.lua)."""
        seq = self._ingame_seq = getattr(self, '_ingame_seq', 0) + 1
        lines = ['ACRDG 2 %d %.4f' % (seq, time.monotonic() if now is None else now)]
        # (the school's free drive: a mic beside the name of who talks now, roamtalk.talking_ids)
        talk = getattr(getattr(self, 'app', None), 'roamtalk', None)
        try:
            talking = talk.talking_ids(now) if talk is not None and getattr(getattr(self.app, 'roam', None), 'on', False) is True else set()
        except Exception:
            talking = set()
        mic = None
        if talking:
            from . import roamart
            mic = roamart.path('mic')
        for cid, pose, rate, (car, root) in cars:
            at, move = gc.ue_motion(pose, rate or (0.0,) * 6, gc.car_root_of(car) or root or self.root)
            lines.append('%s %s %.1f %.1f %.1f %.3f %.3f %.3f %.1f %.1f %.1f %.2f %.2f %.2f %d'
                         % ((cid, gc.car_class(car) or '-') + at + move + (seq,)))
            n = (names or {}).get(cid)
            if n and ' '.join(str(n[0] or '').split()):
                lines.append('name %s %d %d %s %s' % (cid, seq, 1 if n[2] else 0, str(n[1] or '#FFFFFF').lstrip('#') or 'FFFFFF',
                                                       ' '.join(str(n[0]).split())))
                flag_path = n[3] if len(n) > 3 else None
                if flag_path:
                    lines.append('flag %s %d %s' % (cid, seq, flag_path))
                if mic and cid in talking:
                    lines.append('mic %s %d %s' % (cid, seq, mic))
        for cls, n in sorted((warm or {}).items()):     # (the drivers' models on the stage: the mod makes them ahead)
            lines.append('warm %s %d %d' % (cls, n, seq))
        # (a ghost near your car in see-through glass, or in its own paint: players lost frames to the glass, 6 Dec
        # 2026; main.lua SEE). Said only when off: no line is glass, as an older app's
        if not self.cfg.get('glass', True):
            lines.append('glass 0 %d' % seq)
        w = getattr(getattr(self, 'app', None), 'watch', None)   # WATCH: the car the game's camera follows (watch.py)
        link = getattr(self, 'live', None)
        if link is not None and hasattr(link, 'set_follow'):
            fol = w.followed() if w is not None and w.on else None
            fid = fol.id if fol is not None else None
            if getattr(fol, 'tv_clip', False):          # (TV's replay: still the live car it goes back to; told to
                from . import tvshow                    # follow the replay's id, the relay sent that driver one message
                clip = tvshow.director.clip             # in ten, and back from the replay the car could not be drawn
                fid = clip.back if clip is not None and clip.driver is fol else None   # for 2 s: 1 Dec 2026)
            link.set_follow(fid)                        # (the relay: all of theirs, however far: livelink)
        if w is not None and w.on:
            target = w.ghost_id()
            if not (target and any(c[0] == target for c in cars)):
                target = '-'                            # (nobody to follow yet: the game's race display away all the same)
            cam = w.cam_word()
            if cam == 'auto':                           # (TV's replay: one camera from outside the car, all through it;
                from . import tvshow                    # AUTO picked the bonnet over a car stuck in a snow bank: the
                clip = tvshow.director.clip             # replay showed a snow bank, 1 Dec 2026)
                if clip is not None and getattr(w, 'replay', None) is clip.driver:
                    cam = clip.cam
            lines.append('watch %s %s %d' % (target, cam, seq))
            # (its path ahead, as it will be drawn: the mod moves it along it on its own clock, whatever this thread
            # does meanwhile: a late update made it stop and jump, 22 Nov 2026)
            if target != '-' and now is not None:
                c0, now_ms, path = self._path_ahead(w.followed(), now,
                                                    next((c[3] for c in cars if c[0] == target), (None, None)))
                if path:
                    # (with their clock at its first pose and now: the mod keeps its own steady clock along it,
                    # main.lua play_clock: each update re-placing the path in time made the car judder)
                    lines.append('path3 %s %d %d %.1f %.1f %s' % (target, seq, PATH_DT_MS, c0, now_ms, path))
            # (the road ahead of the car followed: where the mod's TV cameras stand; twice a second is plenty)
            if target != '-' and now is not None and now - getattr(self, '_route_at', -1e9) >= 0.5:
                self._route_at = now
                self._route_line = ' '.join('%d %d' % p for p in w.route_ahead(w.followed(), now))
            if target != '-' and getattr(self, '_route_line', ''):
                lines.append('route %d %s' % (seq, self._route_line))
            # (nobody to follow: the whole road, for the mod's flyover over the empty stage; main.lua aerial_tick. Not
            # while the driver followed has no car here yet, a change of driver: the mod holds its camera meanwhile)
            if target == '-' and w.followed() is None:
                pts = w.aerial_route()
                if pts:
                    if getattr(self, '_aerial_pts', None) is not pts:
                        self._aerial_pts, self._aerial_line = pts, ' '.join('%d %d' % p for p in pts)
                    lines.append('aerial %d %s' % (seq, self._aerial_line))
            # (its engine heard: revs, throttle and gear for the mod's sound of it, the user 22 Nov 2026 "its pretty
            # quiet"; from their dash, or worked out from how the car moves: livelink.dash_at)
            fol = w.followed() if target != '-' else None
            dash = fol.dash_at(now) if fol is not None and now is not None else None
            if dash:
                rpm = dash.get('rpm') or (900 + (dash.get('rpm_frac') or 0.0) * 6600)
                lines.append('wdash %d %.2f %d %d' % (rpm, dash.get('gas') or 0.0, dash.get('gear') or 1, seq))
            # (in their own livery: the mod paints it on, main.lua livery_tick; one not here fetched first)
            name = liveries_ui.ready(self.app, fol) if fol is not None else None
            name = w.livery_for(fol, name, gc.car_class)     # (only on a car of the model you sit in: watch.livery_for)
            lines.append('wlivery %d %s' % (seq, name or '-'))
            rate = getattr(fol, 'rate_now', None) if fol is not None else None
            if rate is not None:                        # (a REPLAY: played faster, slower or paused; main.lua play_clock)
                lines.append('wrate %.3f %d' % (rate(), seq))
            look_now = getattr(fol, 'look_now', None) if fol is not None else None
            look = look_now(now) if look_now is not None else None
            if look is not None:                        # (a REPLAY: its car's dents and panels at its clock; main.lua LOOK)
                lines.append('wlook %d %s' % (seq, look))
        lines.append('end %d' % seq)                 # (the update's number on each line: a half-read one is told)
        try:
            fh = getattr(self, '_ghosts_fh', None)
            if fh is None:                              # (kept open, overwritten in place: open_kept)
                fh = self._ghosts_fh = open_kept(self._ingame_path('ingame-ghosts.txt'), write=True)
            fh.seek(0)
            fh.write('\n'.join(lines) + '\n')
            fh.truncate()
            fh.flush()
        except (OSError, ValueError):
            fh = getattr(self, '_ghosts_fh', None)
            if fh is not None:
                try:
                    fh.close()
                except OSError:
                    pass
            self._ghosts_fh = None                      # (opened again next time)

    def _path_ahead(self, d, now, car_root):
        """The followed driver d's poses from now on, PATH_DT_MS apart, as far as their samples go (at most PATH_N): in
        the game's units, for the mod (main.lua on_path) -> (their clock at the first, ms; 'X Y Z P Yw R ...'), or
        (None, '')."""
        if d is None or not hasattr(d, 'play_clock'):
            return None, ''
        now_ms = d.play_clock(now)
        if now_ms is None or not d.trace.ms:
            return None, None, ''
        car, root = car_root if isinstance(car_root, tuple) and len(car_root) == 2 else (None, None)
        r = gc.car_root_of(car) or root or self.root
        out = []
        # (on a fixed grid of their clock, two poses before now: every path the mod gets has the same poses at the same
        # moments, so going from one to the next changes nothing. Each one starting at "now" had its own poses: the mod,
        # a little behind, went back and forth between the newest and the one before, the car's speed swinging 16 <->
        # 27 m/s from one frame to the next, on Bughuul's recorded run, 24 Nov 2026)
        c0 = (math.floor(now_ms / PATH_DT_MS) - 2) * PATH_DT_MS
        for k in range(PATH_N + 3):
            ms = c0 + k * PATH_DT_MS
            if ms > d.trace.ms[-1]:
                break
            m = livelink.watch_pose(d.trace.s, ms)
            if m is None:
                break
            out.append('%.1f %.1f %.1f %.3f %.3f %.3f' % gc.ue_pose(m[0], r))
        return (c0, now_ms, ' '.join(out)) if len(out) >= 2 else (None, None, '')

    def _car(self, cam, pose, colour):
        c = self.c
        pts = [cam.project(p) for p in gc.box_corners(pose)]
        if all(pts):
            c.create_polygon(*[v for p in pts[:4] for v in p], fill=colour, stipple='gray25', outline='')
            for i, j in gc.BOX_EDGES:
                c.create_line(pts[i][0], pts[i][1], pts[j][0], pts[j][1], fill=colour, width=2)

    def close(self):
        self._fine_timer(False)
        for name in ('_ghosts_fh', '_cam_fh'):
            fh = getattr(self, name, None)
            if fh is not None:
                try:
                    fh.close()
                except OSError:
                    pass
                setattr(self, name, None)
        if getattr(self, 'live', None) is not None:
            self.live.close()
        if self.src is not self.app.shm:
            self.src.close()




# ---------------------------------------------------------------------- set-up window

TUNE = [  # key, label, from, to, step: your own changes to the camera you are in (like the game's Camera Customization)
    ('up', _('Height (m)'), -1, 1, 0.02),
    ('fwd', _('Distance (m)'), -3, 3, 0.05),
    ('side', _('Lateral (m)'), -1, 1, 0.02),
    ('tilt', _('Pitch (°)'), -10, 10, 0.25),
    ('fov', _('Field of view'), -30, 30, 0.5),
]
CHECKS = [  # key, label (real cars in the game: always, config)
    ('on', _('Ghost cars on')),
    ('names', _("Drivers' names")),
    ('always', _('Show through trees and hills')),
    ('glass', _('See-through up close')),
    ('mirror', _('Swap left and right')),
]


class GhostSetup:
    def __init__(self, app, overlay):
        self.app, self.ov, self.cfg = app, overlay, overlay.cfg
        self._save_after = None
        w = self.win = tk.Toplevel(app.root)
        w.title(_('Ghost cars (test)'))
        w.configure(bg=BG, padx=18, pady=14)
        w.resizable(False, False)
        try:
            w.iconbitmap(os.path.join(os.path.dirname(__file__), 'icon.ico'))
        except tk.TclError:
            pass
        lab = lambda parent, text, fg=SOFT, size=10, font=FONT_C: tk.Label(parent, text=text, bg=BG, fg=fg,
                                                                           font=(font, size), anchor='w', justify='left')
        lab(w, _('GHOST CARS (TEST)'), WHITE, 14).pack(anchor='w')
        lab(w, _('The other drivers on your stage, where they are right now.'),
            FG2, 9, FONT).pack(anchor='w', pady=(2, 10))
        self.vars = {}
        for key, text in CHECKS[:1]:
            self._check(w, key, text)
        self.mod_note = lab(w, '', MUTED, 9, FONT)        # (the game mod's state: _mod_note)
        self.mod_note.pack(anchor='w', padx=(24, 0))
        # the camera (which one, fine-tuned, mirrored): only for drawing over the game; 0.1.6 has no window there
        # (widgets.WINDOWS), the game mod draws the cars and their names with the game's own camera: not shown
        cam_box = tk.Frame(w, bg=BG)
        if widgets.WINDOWS or self.ov.test:
            cam_box.pack(fill='x')
        lab(cam_box, _('CAMERA'), MUTED, 10).pack(anchor='w', pady=(10, 2))
        views = tk.Frame(cam_box, bg=BG)
        views.pack(anchor='w')
        self.view_b = {}
        for v in gc.GAME_VIEWS:
            b = tk.Label(views, text=gc.VIEW_NAMES[v].upper(), bg=BG, fg=FG2, font=(FONT_C, 10), padx=7, pady=3,
                         cursor='hand2', highlightthickness=1, highlightbackground=LINE2)
            b.bind('<Button-1>', lambda _e, v=v: self._view(v))
            b.pack(side='left', padx=(0, 5))
            self.view_b[v] = b
        lab(cam_box, _('Follows the game when you press C (or your camera button). Wrong one? Click the right one.'),
            MUTED, 9, FONT).pack(anchor='w', pady=(3, 6))
        tune = tk.Frame(cam_box, bg=BG)
        tune.pack(fill='x')
        lab(tune, _('Fine-tune this camera'), MUTED, 9, FONT).pack(side='left')
        reset = lab(tune, _('Reset'), FG2, 9, FONT)
        reset.configure(cursor='hand2')
        reset.bind('<Button-1>', lambda _e: self._reset())
        reset.pack(side='right')
        self.scales = {}
        for key, text, lo, hi, step in TUNE:
            self.scales[key] = self._slider(cam_box, key, text, lo, hi, step, self._adj().get(key, 0.0), tune=True)
        for key, text in CHECKS[1:]:
            self._check(cam_box if key == 'mirror' else w, key, text)
        srv = tk.Frame(w, bg=BG)
        srv.pack(fill='x', pady=(4, 0))
        tk.Label(srv, text=_('Live server'), bg=BG, fg=MUTED, font=(FONT, 9)).pack(side='left')
        self.server = tk.StringVar(value=self.cfg.get('liveServer') or '')
        e = tk.Entry(srv, textvariable=self.server, width=34, bg=PANEL, fg=SOFT, insertbackground=SOFT, relief='flat',
                     font=(FONT, 9))
        e.pack(side='right')
        self.server.trace_add('write', lambda *_a: self._set('liveServer', self.server.get().strip()))
        self.status = lab(w, '', FG2, 9, FONT)
        self.status.pack(anchor='w', pady=(10, 0))
        w.protocol('WM_DELETE_WINDOW', self.close)
        self._shown_view = None
        self._tick()

    def _slider(self, parent, key, text, lo, hi, step, start, tune=False):
        row = tk.Frame(parent, bg=BG)
        row.pack(fill='x')
        tk.Label(row, text=text, bg=BG, fg=MUTED, font=(FONT, 9)).pack(side='left', pady=4)
        value = tk.Label(row, text='', bg=BG, fg=SOFT, font=(FONT, 9), width=6, anchor='e')
        set_ = self._tune if tune else self._set
        # (a Scale's background is its knob: light, on a lighter track than the window)
        s = tk.Scale(row, from_=lo, to=hi, resolution=step, orient='horizontal', length=230, width=12,
                     showvalue=False, bg=FG2, troughcolor=LINE2, highlightthickness=0, bd=0, sliderrelief='flat',
                     sliderlength=14, activebackground=ACC,
                     command=lambda val, k=key, v=value: (v.configure(text=val), set_(k, float(val))))
        s.set(start)
        s.pack(side='right')
        value.configure(text=s.get())                 # (set() at the slider's own start value says nothing)
        value.pack(side='right', padx=(8, 8))
        s.value_label = value
        return s

    def _adj(self):
        return self.cfg.setdefault('adjust', {}).setdefault(self.cfg.get('view', 'bonnet'), {})

    def _tune(self, key, val):
        adj = self._adj()
        if abs(val) < 1e-9:
            adj.pop(key, None)
        else:
            adj[key] = val
        self._save_soon()

    def _reset(self):
        self.cfg.setdefault('adjust', {}).pop(self.cfg.get('view', 'bonnet'), None)
        self._load_tune()
        self._save_soon()

    def _load_tune(self):
        adj = self._adj()
        for k, s in self.scales.items():
            s.set(adj.get(k, 0.0))
            s.value_label.configure(text=s.get())

    def _check(self, parent, key, text):
        v = self.vars[key] = tk.BooleanVar(value=bool(self.cfg.get(key)))
        tk.Checkbutton(parent, text=text, variable=v, command=lambda: self._set(key, bool(v.get())), bg=BG, fg=SOFT,
                       selectcolor=PANEL, activebackground=BG, activeforeground=WHITE,
                       font=(FONT_C, 10)).pack(anchor='w')

    def _set(self, key, val):
        self.cfg[key] = val
        if key == 'on':
            self.app.ghost_buttons()
        if key in ('on', 'ingame'):
            self.app.poke_game_mod()                   # (the game mod goes in or out with these)
        self._save_soon()

    def _mod_note(self):
        """The game mod's state, in a few words, under "Ghost cars on"."""
        keeper = getattr(self.app, 'gamemod', None)
        if keeper is None or not self.cfg.get('on'):
            return ''
        if keeper.status == 'ready' and find_game_window() and not self.ov._ingame_on():
            return _('Game mod installed: restart the game to see real cars.')
        return keeper.note()

    def _view(self, name):
        self.cfg['view'] = name
        self._save_soon()
        self._show_view()

    def _show_view(self):
        """The camera buttons and the fine-tune sliders follow the camera you are in (it changes with the C key)."""
        v = self.cfg.get('view', 'bonnet')
        if v == self._shown_view:
            return
        self._shown_view = v
        for name, b in self.view_b.items():
            on = name == v
            b.configure(bg=ACC if on else BG, fg=WHITE if on else FG2, highlightbackground=ACC if on else LINE2)
        self._load_tune()

    def _save_soon(self):
        if self._save_after:
            self.win.after_cancel(self._save_after)
        self._save_after = self.win.after(600, self.app.save_settings)

    def _tick(self):
        try:
            self._show_view()
            if self.status.cget('text') != self.ov.status:
                self.status.configure(text=self.ov.status)
            self._mod_t = getattr(self, '_mod_t', 0) + 1
            if self._mod_t % 8 == 1:                    # (every 2 s)
                note = self._mod_note()
                if self.mod_note.cget('text') != note:
                    self.mod_note.configure(text=note)
            self.win.after(250, self._tick)
        except tk.TclError:
            pass

    def show(self):
        self.win.deiconify()
        self.win.lift()

    def close(self):
        self.app.save_settings()
        self.win.withdraw()
