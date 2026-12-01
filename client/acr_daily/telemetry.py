"""Reads Assetto Corsa Rally's shared memory (same layout as Assetto Corsa Competizione).

What the game actually fills in (checked on real runs):
  graphics +0    int    packet id (counts up while the game runs)
  graphics +12   wchar  stage clock "MM:SS.mmm" - 00:00.000 on the start line, runs from the start
                        line, freezes at the finish
  graphics +256  float  car x, y, z (world metres)
  physics  +0    int    physics packet id: ~333 per second of game time, a clock of its own
  physics  +4/+8 float  throttle / brake 0..1;  +16 int gear;  +20 int rpm;  +24 float steering -1..1
  physics  +28   float  speed km/h
  physics  +44   float  g-forces x3, in g (1 Dec 2026, against a recorded run: [0] + = toward the car's LEFT, [1] + = up,
                        gravity left out, landings up to 24, [2] + = speeding up). The game's every physics step: read 20
                        times a second they carry the road's bumps too (motion.py: a motion rig's heave)
  physics  +72  float  wheel loads x4 (N): all near 0 = the car is in the air
  physics  +208  float  heading, pitch, roll (radians). Checked on a recorded run against the tyre contact points:
                        forward = (-sin h, 0, cos h), right = (-cos h, 0, -sin h), y up; pitch > 0 = nose up,
                        roll > 0 = the right side up
  physics  +288  float  air temperature, kelvin (the game draws it anew each time it sets a stage up: the same save,
                        stage, time and weather gave 13.0 then 15.7 °C, so it can't tell the conditions apart)
  physics  +292  float  road temperature, kelvin
  static   +68   wchar  car name ("Peugeot 208 Rally4"), +134 stage name ("Alsace Obersteigen")
Penalties, final times, flags and assists are NOT published by the game.
"""
import ctypes
import dataclasses
import struct
import time
from ctypes import wintypes
from dataclasses import dataclass

FILE_MAP_READ = 4


@dataclass
class Frame:
    t: float            # local monotonic seconds when read
    packet: int         # graphics packet id
    clock_ms: int       # stage clock in ms, 0 on the start line, -1 when blank
    x: float
    z: float
    speed: float        # km/h
    car: str
    track: str
    ppacket: int = 0    # physics packet id
    gas: float = 0.0
    brake: float = 0.0
    steer: float = 0.0
    gear: int = 0
    rpm: int = 0
    air_k: float = 0.0  # air temperature, kelvin (drawn anew by the game each time it sets a stage up)
    airborne: bool = False  # all four wheels carry no load (in the air)
    y: float = 0.0          # height (world metres)
    heading: float = 0.0    # radians (see the top of this file)
    pitch: float = 0.0
    roll: float = 0.0
    acc: tuple = (0.0, 0.0, 0.0)  # g-forces (see the top of this file: left, up, forward), in g


def steam_account():
    """SteamID64 of the account the Steam client is logged in with right now (what the game runs under), or None."""
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r'Software\Valve\Steam\ActiveProcess') as k:
            uid, _t = winreg.QueryValueEx(k, 'ActiveUser')
        return str(76561197960265728 + int(uid)) if int(uid) else None
    except (OSError, ValueError, ImportError):
        return None


def parse_clock(text):
    """'02:33.634' -> 153634, '' -> -1."""
    if not text:
        return -1
    try:
        parts = text.split(':')
        sec = float(parts[-1])
        mins = int(parts[-2]) if len(parts) > 1 else 0
        hours = int(parts[-3]) if len(parts) > 2 else 0
        return int(round(((hours * 60 + mins) * 60 + sec) * 1000))
    except ValueError:
        return -1


def _wstr(b):
    return b.decode('utf-16-le', 'replace').split('\x00')[0].strip()


def frame_from_bytes(t, graphics, physics, static):
    """Build a Frame from the three raw blocks (also used to replay recorded dumps)."""
    packet = struct.unpack_from('<i', graphics, 0)[0]
    clock = parse_clock(_wstr(graphics[12:42]))
    x, y, z = struct.unpack_from('<3f', graphics, 256)
    if physics and len(physics) >= 32:
        # packet, gas, brake, fuel, gear, rpm, steer, speed
        pp, gas, brake, _fuel, gear, rpm, steer, speed = struct.unpack_from('<ifffiiff', physics, 0)
    else:
        pp, gas, brake, gear, rpm, steer, speed = 0, 0.0, 0.0, 0, 0, 0.0, 0.0
    air = struct.unpack_from('<f', physics, 288)[0] if physics and len(physics) >= 292 else 0.0
    loads = struct.unpack_from('<4f', physics, 72) if physics and len(physics) >= 88 else (1000.0,) * 4
    hpr = struct.unpack_from('<3f', physics, 208) if physics and len(physics) >= 220 else (0.0, 0.0, 0.0)
    acc = struct.unpack_from('<3f', physics, 44) if physics and len(physics) >= 56 else (0.0, 0.0, 0.0)
    return Frame(t, packet, clock, x, z, speed, _wstr(static[68:134]), _wstr(static[134:200]),
                 pp, gas, brake, steer, gear, rpm, air, max(loads) < 50.0, y, *hpr, acc=acc)


class _Block:
    _k32 = None

    @classmethod
    def k32(cls):
        if cls._k32 is None:
            k = ctypes.WinDLL('kernel32', use_last_error=True)
            k.OpenFileMappingW.restype = wintypes.HANDLE
            k.OpenFileMappingW.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.LPCWSTR]
            k.MapViewOfFile.restype = ctypes.c_void_p
            k.MapViewOfFile.argtypes = [wintypes.HANDLE, wintypes.DWORD, wintypes.DWORD, wintypes.DWORD, ctypes.c_size_t]
            k.UnmapViewOfFile.argtypes = [ctypes.c_void_p]
            k.CloseHandle.argtypes = [wintypes.HANDLE]
            cls._k32 = k
        return cls._k32

    def __init__(self, name, size):
        k = self.k32()
        self.size = size
        self.handle = k.OpenFileMappingW(FILE_MAP_READ, False, 'Local\\' + name)
        if not self.handle:
            raise OSError('no mapping ' + name)
        self.addr = k.MapViewOfFile(self.handle, FILE_MAP_READ, 0, 0, size)
        if not self.addr:
            k.CloseHandle(self.handle)
            raise OSError('cannot map ' + name)

    def read(self):
        return ctypes.string_at(self.addr, self.size)

    def close(self):
        k = self.k32()
        k.UnmapViewOfFile(self.addr)
        k.CloseHandle(self.handle)


class SharedMemory:
    """Live source. read() returns a Frame, or None while the game is not running.

    Our handle keeps the mapping alive after the game exits, so a packet id that stops moving for
    STALE_S seconds makes us let go and look again."""
    STALE_S = 5.0

    def __init__(self):
        self.blocks = None
        self.last_packet = None
        self.last_change = 0.0
        self.unloaded = False   # the game is there but has no stage loaded (back in its menus: it zeroes the blocks)

    def _open(self):
        try:
            self.blocks = (_Block('acpmf_graphics', 268), _Block('acpmf_physics', 296), _Block('acpmf_static', 200))
        except OSError:
            self.blocks = None

    def close(self):
        if self.blocks:
            for b in self.blocks:
                b.close()
        self.blocks = None

    def read(self):
        now = time.monotonic()
        self.unloaded = False
        if self.blocks is None:
            self._open()
            if self.blocks is None:
                return None
            self.last_packet, self.last_change = None, now
        g, p, s = (b.read() for b in self.blocks)
        f = frame_from_bytes(now, g, p, s)
        if f.packet != self.last_packet:
            self.last_packet, self.last_change = f.packet, now
        elif now - self.last_change > self.STALE_S:
            self.close()
            return None
        if f.packet == 0 and not f.track:
            self.unloaded = True
            return None   # mapping exists but the game has not loaded anything (or quit the stage to its menus)
        return f


class PacketRate:
    """How often the game writes its graphics page (graphics +0, the packet id) while a run's clock runs, kept apart by
    what the game's screen had on it (a window of the app over a full-screen game, or nothing): the game's frames a
    second, if it writes one a frame. To measure what the app's windows cost the game's FPS on the drivers' own PCs
    (README, "The timer and the game's FPS"): app.py says it in official.log after each run, which Send diagnostics
    sends.

    feed(frame, key) every tick: key says what was on the game's screen while the clock runs, None while it is paused
    (not counted); end=True once no run is going: -> then the line to log (or ''), and it starts again."""
    WORDS = {'over': 'with a window of the app over the full-screen game', 'clear': 'with nothing of the app over the '
             'full-screen game', 'window': 'the game in a window', 'unknown': "the game's screen unknown"}

    def __init__(self):
        self.parts = {}            # key -> [packets, seconds]
        self.last = None           # (packet, time) of the frame before

    def feed(self, f, key, end=False):
        if f is None or key is None:
            self.last = None
            return self.take() if end and self.parts else None
        if self.last is not None:
            dp, dt = f.packet - self.last[0], f.t - self.last[1]
            if 0 < dt <= 1.0 and 0 <= dp <= 5000 * dt:        # (a new game session, a stall: not counted)
                p = self.parts.setdefault(key, [0, 0.0])
                p[0] += dp
                p[1] += dt
        self.last = (f.packet, f.t)
        return None

    def take(self):
        """'131/s with nothing of the app over the full-screen game (3:10); 64/s with a window ... (0:40)', the longest
        first, parts under a second left out ('' then); and it starts again."""
        parts, self.parts, self.last = self.parts, {}, None
        out = []
        for key, (n, secs) in sorted(parts.items(), key=lambda kv: -kv[1][1]):
            if secs >= 1.0:
                whole = int(round(secs))
                out.append('%d/s %s (%d:%02d)' % (round(n / secs), self.WORDS.get(key, key), whole // 60, whole % 60))
        return '; '.join(out)


class ReplaySource:
    """Developer/demo mode: plays a dump back in real time as if the game were running.
    Set ACR_DAILY_REPLAY=<dump.jsonl> (and optionally ACR_DAILY_REPLAY_FROM=<seconds to skip>)."""

    def __init__(self, path, skip=0.0):
        self.frames = [f for f in Replay(path).frames if f.t >= skip]
        self.t0 = time.monotonic() - (self.frames[0].t if self.frames else 0)
        self.i = 0

    def read(self):
        now = time.monotonic() - self.t0
        while self.i + 1 < len(self.frames) and self.frames[self.i + 1].t <= now:
            self.i += 1
        if not self.frames or now > self.frames[-1].t + 5:
            return None
        return dataclasses.replace(self.frames[self.i], t=self.frames[self.i].t + self.t0)

    def close(self):
        pass


class Replay:
    """Plays back a JSONL dump of the shared memory blocks (one frame per line), for tests."""

    def __init__(self, path):
        import json
        self.frames = []
        blocks = {}
        last_t = None
        with open(path) as fh:
            for line in fh:
                e = json.loads(line)
                if 'hex' in e:
                    blocks[e['block']] = bytearray(bytes.fromhex(e['hex']))
                    continue
                if 'off' not in e or e['block'] not in blocks:
                    continue
                if last_t is not None and e['t'] != last_t:
                    self._snap(last_t, blocks)
                last_t = e['t']
                blocks[e['block']][e['off']:e['off'] + 4] = (e['new'] & 0xffffffff).to_bytes(4, 'little')
        if last_t is not None:
            self._snap(last_t, blocks)

    def _snap(self, t, blocks):
        g, p, s = blocks.get('acpmf_graphics'), blocks.get('acpmf_physics'), blocks.get('acpmf_static')
        if g is not None and s is not None:
            self.frames.append(frame_from_bytes(t, bytes(g), bytes(p) if p is not None else b'', bytes(s)))
