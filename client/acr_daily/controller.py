"""What a run was steered with: a wheel, a game pad or the keyboard, for its result's icon and the results' filter on the
website (the user, 25 Dec 2026: "put in the leaderboard next to assists the controller ... corresponding to their drive").

What is plugged in says nothing (a wheel on the desk while driving with the pad), so the car's own steering decides: ten
times a second while the stage clock runs, the game's steering (telemetry.py, -1..1) is noted beside where every
controller's axes and the steering keys (left / right, A / D, numpad 4 / 6) stand. The one that moves with the car's
steering is the one it is driven with (a correlation, the game a few reads behind allowed for: it turns the wheels
smoothly after a pad or a key). Nothing that moves with it, or too little steering to tell: None, not known.

Nothing is kept or sent but that one word."""
import ctypes
import math
import re
import struct
import threading
import time

EVERY_S = 0.1
LAGS = 4                 # the game's steering up to this many reads behind the controller's
MIN_READS = 80           # (8 s of driving)
MIN_R = 0.55
SAME = 0.08              # an XInput pad this close to the best: the same pad, seen twice
PAD_LOOK_S = 5.0         # an empty XInput slot is slow to ask: not every read
KEY_PAIRS = ((0x25, 0x27), (0x41, 0x44), (0x64, 0x66))     # left / right, A / D, numpad 4 / 6
XWHEEL = 2               # XINPUT_DEVSUBTYPE_WHEEL

# Controllers Windows doesn't know as XInput pads: a pad by its maker, its number or its name, any other a wheel
PAD_VENDORS = {0x054C, 0x057E, 0x2DC8, 0x0F0D, 0x20D6, 0x0E6F, 0x1532, 0x28DE}    # Sony, Nintendo, 8BitDo, Hori, PowerA,
#                                                                                  PDP, Razer, Valve
PADS = {(0x046D, p) for p in (0xC216, 0xC218, 0xC219, 0xC21A, 0xC21D, 0xC21E, 0xC21F, 0xC242)}      # Logitech's
WHEEL_RE = re.compile(r'wheel|racing|ffb|force\s*feedback|direct\s*drive|\bbase\b|pedal|volant', re.I)
PAD_RE = re.compile(r'game\s*pad|joy\s*pad|xbox|x-box|360|dual\s*(shock|sense)|wireless controller|pro controller', re.I)


def kind_of(vid, pid, name=''):
    """A controller's 'wheel' or 'gamepad' by its ids and its name."""
    if name and WHEEL_RE.search(name):
        return 'wheel'
    if vid in PAD_VENDORS or (vid, pid) in PADS or (name and PAD_RE.search(name)):
        return 'gamepad'
    return 'wheel'


def oem_name(vid, pid):
    """The controller's name as Windows keeps it, or ''."""
    try:
        import winreg
    except ImportError:
        return ''
    key = r'System\CurrentControlSet\Control\MediaProperties\PrivateProperties\Joystick\OEM\VID_%04X&PID_%04X' % (vid, pid)
    for root in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
        try:
            with winreg.OpenKey(root, key) as k:
                return str(winreg.QueryValueEx(k, 'OEMName')[0])
        except OSError:
            continue
    return ''


class Devices(object):
    """read() -> {(kind, device, axis): -1..1}: every controller's axes and the steering keys now."""

    def __init__(self):
        from .ingamenav import _JOYINFOEX, WINMM_LOCK
        self._info, self._lock = _JOYINFOEX, WINMM_LOCK
        self._joys = {}                      # jid -> 'wheel' / 'gamepad'
        self._pad_next, self._pad_kind = {}, {}
        dll = getattr(ctypes, 'windll', None)
        try:
            self.winmm = dll.winmm if dll else None
        except (OSError, AttributeError):
            self.winmm = None
        self.user32 = getattr(dll, 'user32', None) if dll else None
        self.xinput = None
        for name in ('xinput1_4', 'xinput1_3', 'xinput9_1_0') if dll else ():
            try:
                self.xinput = getattr(dll, name)
                break
            except (OSError, AttributeError):
                continue
        if self.winmm:
            threading.Thread(target=self._find, daemon=True).start()

    def _find(self):
        """The controllers there are (on a thread: a wheel's driver can take its time, ingamenav.WINMM_LOCK)."""
        try:
            caps, found = ctypes.create_string_buffer(728), {}
            for jid in range(16):
                with self._lock:
                    got = self.winmm.joyGetDevCapsW(jid, caps, 728)
                if got == 0:
                    vid, pid = struct.unpack_from('<HH', caps.raw, 0)
                    found[jid] = kind_of(vid, pid, oem_name(vid, pid))
            self._joys = found
        except OSError:
            pass

    def _pad(self, pad, now, out):
        if now < self._pad_next.get(pad, 0.0):
            return
        st = (ctypes.c_ubyte * 16)()
        if self.xinput.XInputGetState(pad, ctypes.byref(st)) != 0:
            self._pad_next[pad] = now + PAD_LOOK_S
            return
        if pad not in self._pad_kind:
            caps = (ctypes.c_ubyte * 20)()
            ok = self.xinput.XInputGetCapabilities(pad, 0, ctypes.byref(caps)) == 0
            self._pad_kind[pad] = 'wheel' if ok and caps[1] == XWHEEL else 'gamepad'
        for i, v in enumerate(struct.unpack_from('<4h', bytes(st), 8)):
            out[(self._pad_kind[pad], 'x%d' % pad, i)] = v / 32768.0

    def read(self):
        out, now = {}, time.monotonic()
        if self.user32:
            v = 0
            for left, right in KEY_PAIRS:
                v += bool(self.user32.GetAsyncKeyState(right) & 0x8000) - bool(self.user32.GetAsyncKeyState(left) & 0x8000)
            out[('keyboard', 'keys', 0)] = float(max(-1, min(1, v)))
        if self.xinput:
            for pad in range(4):
                self._pad(pad, now, out)
        info = self._info(dwSize=ctypes.sizeof(self._info), dwFlags=0x3F)        # JOY_RETURNX ... JOY_RETURNV
        for jid, kind in list(self._joys.items()):
            if not self._lock.acquire(blocking=False):
                break                                            # (another is in the driver: the next read)
            try:
                got = self.winmm.joyGetPosEx(jid, ctypes.byref(info))
            finally:
                self._lock.release()
            if got == 0:
                for i, v in enumerate((info.dwXpos, info.dwYpos, info.dwZpos, info.dwRpos, info.dwUpos, info.dwVpos)):
                    out[(kind, 'j%d' % jid, i)] = v / 32767.5 - 1.0
        return out


class _Pairs(object):
    """Pearson's r of two rows of numbers, one pair at a time."""
    __slots__ = ('n', 'x', 'y', 'xx', 'yy', 'xy')

    def __init__(self):
        self.n = 0
        self.x = self.y = self.xx = self.yy = self.xy = 0.0

    def add(self, x, y):
        self.n += 1
        self.x += x
        self.y += y
        self.xx += x * x
        self.yy += y * y
        self.xy += x * y

    def r(self):
        if self.n < MIN_READS:
            return 0.0
        vx, vy = self.xx - self.x * self.x / self.n, self.yy - self.y * self.y / self.n
        if vx / self.n < 1e-6 or vy / self.n < 1e-5:             # (one of them hardly moved)
            return 0.0
        return abs((self.xy - self.x * self.y / self.n) / math.sqrt(vx * vy))      # (a wheel can be the other way round)


class Steering(object):
    """One run's: note() as it goes, result() at its end."""

    def __init__(self, devices=None):
        self.devices = Devices() if devices is None else devices
        self._at = None
        self._before = []                    # the last reads, the newest first
        self._sums = {}                      # (key, lag) -> _Pairs

    def note(self, steer, now=None):
        now = time.monotonic() if now is None else now
        if self._at is not None and now - self._at < EVERY_S:
            return
        if self._at is not None and now - self._at > EVERY_S * 5:
            self._before = []                # (a pause: the reads before it are not a moment ago)
        self._at = now
        self._before.insert(0, self.devices.read())
        del self._before[LAGS:]
        for lag, read in enumerate(self._before):
            for key, v in read.items():
                self._sums.setdefault((key, lag), _Pairs()).add(v, steer)

    def result(self):
        """'wheel' / 'gamepad' / 'keyboard' / None."""
        best = {}
        for (key, _lag), p in self._sums.items():
            best[key] = max(best.get(key, 0.0), p.r())
        if not best:
            return None
        key = max(best, key=best.get)
        if best[key] < MIN_R:
            return None
        if key[1].startswith('j'):           # (an XInput pad is one of Windows' joysticks too, of a name of any kind)
            twins = [k for k, r in best.items() if k[1].startswith('x') and r >= best[key] - SAME]
            if twins:
                return twins[0][0]
        return key[0]
