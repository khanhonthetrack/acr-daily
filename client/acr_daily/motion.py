"""Motion rigs in WATCH and COPILOT (ZZT_eremo33, 29 Nov 2026: "i have a NLR seat mover v3 ... when using the WATCH
functionnality i'd like my seat to move with the car (maybe only when in cockpit mode ...) and by extension this
telemetry could be used for the COPILOT so he can feel the road when reading the notes").

A motion rig's software (SimHub, NLR's Platform Manager, Sim Racing Studio, FlyPT...) reads the game's own telemetry:
your car's. Watching, your car stands at the start line and the seat stays still. So the app sends the car WATCHED, as
it is drawn on screen, the way DiRT Rally 2.0 sends its own (UDP to 127.0.0.1:20777, "extradata 3": 66 floats; every
one of those programs reads it). The player sets their motion software to DiRT Rally 2.0 while watching.

Where the numbers come from: the followed driver's poses (livelink.watch_pose, 20 a second, played back on the clock
the mod draws them at): tilt from their pitch and roll, the pull of braking and cornering from how their speed changes.
The road's bumps: the g-forces their game felt at each sample (an app from 1 Dec 2026 sends them beside the samples:
livelink 'g'); from an older app's, the car's rises and falls alone (smoother).

Safety first (a seat that throws you is worse than one that stays still): off by default; in WATCH only while the camera
is in the car (or always, the player's pick; a COPILOT co-driver always: they sit in it); every start fades in, every
change of car (a cut, TV, a driver gone, the car put back on the road, a REPLAY paused or played fast) fades out to a
still seat first, turns it gently to the new car's speed and heading, then fades in; every number capped. When there is
nothing to send for a while, nothing is sent: the software parks the seat as when a game is closed.

tick(app) every tick of the in-game app (20 a second, the Tk thread): which car, its clock. The packets go out from a
thread of their own, 60 a second, the car's pose worked out for each one.
"""
import math
import socket
import struct
import threading
import time

from . import livelink

HOST, PORT = '127.0.0.1', 20777      # (DiRT Rally 2.0's own: its hardware_settings_config.xml <udp port="20777">)
HZ = 60
IN_CAR = frozenset(('incar', 'seat', 'cockpit', 'onboard', 'wheel', 'bonnet'))   # (watch.CAMS: the cameras on the car)
DEFAULTS = {'on': False, 'when': 'incar', 'strength': 100, 'host': HOST, 'port': PORT, 'flip': []}
STRENGTHS = (25, 50, 75, 100)
FLIPS = ('pitch', 'roll', 'surge', 'sway', 'heave')

G = 9.81
MAX_G = 3.0                          # g-forces sent at most this (a landing feels 20 g in the game)
MAX_TILT = math.radians(30)          # pitch and roll at most this
HOLD_S = 0.3                         # the app's tick not heard this long (busy, or WATCH left): no car
ACC_DT_MS = 60.0                     # the speed's change looked at this far either side
FADE_IN_S, FADE_OUT_S = 1.5, 0.6
SLEW_MPS2 = 5.0                      # between two cars, the speed sent changes this fast at most (0.5 g)...
SLEW_RAD_S = math.radians(60)        # ...and the heading this fast (a turn about in 3 s)...
SETTLE_MAX_S = 8.0                   # ...for this long at most, then on all the same (fading in: MAX_G a second)
STOP_S = 2.0                         # still and no car this long: nothing sent any more
JUMP_M = 2.0                         # moved this much further than its speed takes it: a jump (put back on the road)
JUMP_NEAR_MS = 250.0                 # a jump in their samples this near: no car (raw_at)
MAX_YAW_RAD_S = 6.0                  # the heading sent turns at most this fast (a spinning car: ~3)
CLOCK_SKIP_MS = 250.0                # the car's clock this far from where it should be: a jump (a seek, a new run)
TAU_PULL_S, TAU_HEAVE_S = 0.05, 0.03 # (eased: the pull of braking and cornering, the bumps)
BUMP_LEAK_S = 0.3                    # (the bumps' rises and falls, let go of over this: the seat never drifts)
SUSP_MM_PER_G, SUSP_REST_MM = 25.0, -58.0   # (the more a wheel is pressed in, the higher; DiRT Rally 2.0's at rest: -52 to -60)
STAGE_M = 10000.0                    # the stage's length sent (at least; longer when the car has come further)
TEST_S, TEST_TILT, TEST_G, TEST_MPS = 4.0, math.radians(6), 0.25, 12.0   # (TEST: how long it tilts, how far, the pull, the speed)
# ... a stage begun before it and ended after it, this long each: NLR's Platform Manager kept the seat parked, "Paused", while the revs and the
# gear were 0 and the car all but stood (issue #220, 1 Jan 2027, the data itself arriving)
TEST_ROLL_S = 3.0
FLOATS = 66                          # (DiRT Rally 2.0's packet, extradata 3: 264 bytes)


def opts(s):
    """The player's motion settings (s['motion']): on, when ('incar' / 'always'), strength (%), host, port, flip."""
    o = dict(DEFAULTS)
    v = (s or {}).get('motion')
    if isinstance(v, dict):
        o.update({k: v[k] for k in DEFAULTS if k in v})
    o['on'] = bool(o['on'])
    o['when'] = 'always' if o.get('when') == 'always' else 'incar'
    try:
        o['strength'] = max(0, min(100, int(o['strength'])))
    except (TypeError, ValueError):
        o['strength'] = 100
    try:
        o['port'] = int(o['port']) if 0 < int(o['port']) < 65536 else PORT
    except (TypeError, ValueError):
        o['port'] = PORT
    o['host'] = str(o.get('host') or HOST)
    o['flip'] = frozenset(f for f in (o.get('flip') or ()) if f in FLIPS)
    return o


class Snap:
    """The car to send, as the app's tick saw it: its driver (livelink.LiveDriver), its clock as drawn then, when."""

    def __init__(self, d, clock, wall, dash=None):
        self.d, self.clock, self.wall, self.dash = d, float(clock), wall, dash or {}


def pick(app, now):
    """The car whose motion is sent now, or None: WATCH on, a car followed, the camera in it (unless 'always'; a
    COPILOT co-driver always), played at its own speed."""
    o = opts(getattr(app, 's', None))
    if not o['on']:
        return None
    w = getattr(app, 'watch', None)
    if w is None or not getattr(w, 'on', False):
        return None
    fol = w.followed()
    if fol is None or not hasattr(fol, 'trace') or not hasattr(fol, 'play_clock'):
        return None
    if not w.copilot() and o['when'] == 'incar':
        shot = getattr(w, 'shot', None) or w.cam_name()      # (the mod's camera on now; its AUTO / TV cut between them)
        if shot not in IN_CAR:
            return None
    rate = getattr(fol, 'rate_now', None)                     # (a REPLAY: paused or played fast is no ride)
    if rate is not None and abs(rate() - 1.0) > 1e-6:
        return None
    c = fol.play_clock(now)
    if c is None:
        return None
    try:
        dash = fol.dash_at(now) if hasattr(fol, 'dash_at') else None
    except Exception:
        dash = None
    return Snap(fol, c, now, dash)


# ---------------------------------------------------------------------- the car's motion
def _axes(h, pitch, roll):
    """The car's forward, right and up (world, y up; telemetry.py: forward (-sin h, 0, cos h), right (-cos h, 0, -sin h),
    pitch + = nose up, roll + = the right side up)."""
    cp, sp, cr, sr = math.cos(pitch), math.sin(pitch), math.cos(roll), math.sin(roll)
    f = (-math.sin(h) * cp, sp, math.cos(h) * cp)
    r = (-math.cos(h) * cr, sr, -math.sin(h) * cr)
    u = (r[1] * f[2] - r[2] * f[1], r[2] * f[0] - r[0] * f[2], r[0] * f[1] - r[1] * f[0])
    n = math.sqrt(sum(v * v for v in u)) or 1.0
    return f, r, tuple(v / n for v in u)


def _dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _clamp(v, lim):
    return max(-lim, min(lim, v)) if math.isfinite(v) else 0.0


def raw_at(d, ms):
    """Driver d at their clock ms: {'ms', 'pos', 'vel' (m/s, world), 'h', 'pitch', 'roll', 'lat' (g, + = pulled to the
    car's right), 'lon' (g, + = speeding up), 'vert' (g, + = up), 'bumps' (True: from their game's g-forces)}, or None."""
    s = d.trace.s
    n = len(s)
    if n < 2:
        return None
    # (a jump near (the car put back on the road): no motion to tell; its speed reads 0 there, a jolt)
    i = livelink._seg(s, ms - JUMP_NEAR_MS)
    while i < n - 1 and s[i][0] <= ms + JUMP_NEAR_MS:
        if livelink._jump(s[i], s[i + 1]):
            return None
        i += 1
    m = livelink.watch_pose(s, ms)
    a = livelink.watch_pose(s, ms - ACC_DT_MS)
    b = livelink.watch_pose(s, ms + ACC_DT_MS)
    if m is None or a is None or b is None:
        return None
    pose, rate = m
    vel = tuple(rate[:3])
    acc = tuple((q - p) / (2 * ACC_DT_MS / 1000.0) for p, q in zip(a[1][:3], b[1][:3]))
    h, pitch, roll = pose[3], pose[4], pose[5]
    f, r, u = _axes(h, pitch, roll)
    out = {'ms': ms, 'pos': tuple(pose[:3]), 'vel': vel, 'h': h,
           'pitch': _clamp(pitch, MAX_TILT), 'roll': _clamp(roll, MAX_TILT),
           'lat': _clamp(_dot(acc, r) / G, MAX_G), 'lon': _clamp(_dot(acc, f) / G, MAX_G),
           'vert': _clamp(_dot(acc, u) / G, MAX_G), 'bumps': False}
    g = d.g_at(ms) if hasattr(d, 'g_at') else None
    if g is not None:
        out['vert'], out['bumps'] = _clamp(g[1], MAX_G), True     # (their game's: [left, up, forward])
    if not all(math.isfinite(v) for v in out['pos'] + out['vel'] + (h,)):
        return None
    return out


def _ease(old, new, dt, tau):
    return new if old is None else old + (new - old) * (1.0 - math.exp(-dt / tau))


def _towards(a, b, most):
    """Vector a moved toward b by at most `most`."""
    d = [q - p for p, q in zip(a, b)]
    n = math.sqrt(sum(v * v for v in d))
    k = min(1.0, most / n) if n > 1e-9 else 1.0
    return tuple(p + v * k for p, v in zip(a, d))


def _turn(a, b, most):
    """Heading a turned toward b by at most `most` (radians)."""
    d = livelink._wrap(b - a)
    return livelink._wrap(a + max(-most, min(most, d)))


def test_raw(t, dist=0.0):
    """TEST's motion t seconds in (issue #220): the car sets off and drives; then leans to one side and the other, nose down and up,
    swelling from level and back to it, so that no program feels a jolt; then slows down."""
    ms, v = t * 1000.0, TEST_MPS * max(0.0, min(1.0, t / TEST_ROLL_S, (TEST_S + 2 * TEST_ROLL_S - t) / TEST_ROLL_S))
    t = max(0.0, min(TEST_S, t - TEST_ROLL_S))
    half = TEST_S / 2
    side, u = t < half, (t % half) / half
    s = math.sin(2 * math.pi * u) * math.sin(math.pi * u)
    return {'ms': ms, 'pos': (0.0, 0.0, dist), 'h': 0.0, 'vel': (0.0, 0.0, v),
            'pitch': 0.0 if side else TEST_TILT * s, 'roll': TEST_TILT * s if side else 0.0,
            'lat': TEST_G * s if side else 0.0, 'lon': 0.0 if side else TEST_G * s, 'vert': 0.0, 'bumps': False}


class Rig:
    """What the seat is sent, frame by frame (frame()); the thread and socket around it (start())."""

    def __init__(self):
        self.snap, self.o = None, opts(None)
        self.mode = 'stop'           # stop (nothing sent) | idle (still) | settle | in | on | out
        self.gain = 0.0
        self.key = None              # the car being sent (its driver object's id)
        self.raw = None              # its motion now (held as it was while fading out)
        self.vel = None              # the speed and heading sent (eased onto the next car's)
        self.head = 0.0
        self.pull = None             # (lat, lon) eased
        self.heave = None
        self.bump_v = 0.0
        self.since = 0.0             # (in this mode since)
        self.t0 = None
        self.dist = 0.0
        self.susp = None
        self.test_at = None          # (TEST pressed: since when)
        self._thread, self._sock = None, None
        self._lock = threading.Lock()

    def set(self, snap, o):
        with self._lock:
            self.snap, self.o = snap, o
        self._start(snap is not None or self.mode != 'stop')

    def test(self, o, now=None):
        """TEST: a short drive, the seat tilted gently for TEST_S of it. -> False while a car's motion is being sent."""
        if self.mode not in ('stop', 'idle', 'test'):
            return False
        self.o, self.test_at = o, time.monotonic() if now is None else now
        self._start(True)
        return True

    def _start(self, wanted):
        if wanted and self._thread is None:
            self._thread = threading.Thread(target=self._run, daemon=True, name='motion')
            self._thread.start()

    def _target(self, now):
        """The car now, or None: (its key, its raw motion)."""
        with self._lock:
            snap = self.snap
        if snap is None or now - snap.wall > HOLD_S:
            return None
        ms = snap.clock + (now - snap.wall) * 1000.0
        try:
            r = raw_at(snap.d, ms)
        except Exception:
            r = None
        return (id(snap.d), r, snap.dash) if r is not None else None

    def _jumped(self, r, dt):
        old = self.raw
        if old is None:
            return False
        if abs(r['ms'] - old['ms'] - dt * 1000.0) > CLOCK_SKIP_MS:
            return True
        speed = math.sqrt(sum(v * v for v in r['vel']))
        return math.dist(r['pos'], old['pos']) > speed * dt + JUMP_M

    def frame(self, now, dt):
        """One frame: -> the packet (bytes) to send, or None (nothing sent)."""
        tgt = self._target(now)
        key, r, dash = tgt if tgt is not None else (None, None, None)
        if self.test_at is not None:
            t = now - self.test_at
            if r is None and t < TEST_S + 2 * TEST_ROLL_S:
                self.mode, self.gain, self.raw = 'test', 1.0, test_raw(max(0.0, t), self.dist)
                self.vel, self.head = self.raw['vel'], 0.0
                self.dash = {'gear': 3, 'rpm': 1500 + 3000 * self.vel[2] / TEST_MPS, 'gas': 0.4}   # (in second)
                return self._packet(now, dt)
            self.test_at, self.mode, self.gain = None, 'stop', 0.0      # (over, or a car to follow: from still)
            self.vel = self.raw = self.key = self.pull = self.heave = None
        m = self.mode
        if m in ('in', 'on') and (r is None or key != self.key or self._jumped(r, dt)):
            m = 'out'                                    # (raw held as it was: the seat eases back to still)
        if m == 'out':
            self.gain -= dt / FADE_OUT_S
            if self.gain <= 0.0:
                self.gain, m = 0.0, 'idle'
        elif m in ('in', 'on'):
            # (the speed and heading sent never change faster than a car's can: whatever the numbers say)
            self.vel = _towards(self.vel, r['vel'], MAX_G * G * dt)
            self.head = _turn(self.head, r['h'], MAX_YAW_RAD_S * dt)
            self.raw, self.dash = dict(r, vel=self.vel, h=self.head), dash
            if m == 'in':
                self.gain += dt / FADE_IN_S
                if self.gain >= 1.0:
                    self.gain, m = 1.0, 'on'
        elif m == 'settle':
            if r is None or key != self.key:
                m = 'idle'
            else:
                # (still, the speed and heading sent turned onto the new car's, slowly: a program working out its own
                # pull from them feels no jolt)
                self.vel = _towards(self.vel, r['vel'], SLEW_MPS2 * dt)
                self.head = _turn(self.head, r['h'], SLEW_RAD_S * dt)
                self.raw = dict(r, vel=self.vel, h=self.head)
                done = math.dist(self.vel, r['vel']) < 0.05 and abs(livelink._wrap(r['h'] - self.head)) < 0.01
                if done or now - self.since >= SETTLE_MAX_S:
                    m = 'in'
                    self.pull = self.heave = None
        if m in ('idle', 'stop') and r is not None:
            self.key, self.dash = key, dash
            if self.vel is None or m == 'stop':
                self.vel, self.head, m = r['vel'], r['h'], 'in'      # (nothing sent before: straight on)
                self.pull = self.heave = None
            else:
                m = 'settle'
            self.raw = r
        if m != self.mode:
            self.mode, self.since = m, now
        if m == 'idle' and now - self.since >= STOP_S:
            self.mode, self.vel, self.raw, self.key = 'stop', None, None, None
        if self.mode == 'stop':
            return None
        return self._packet(now, dt)

    def _packet(self, now, dt):
        o = self.o
        r = self.raw or {}
        k = self.gain * o['strength'] / 100.0 if self.mode in ('in', 'on', 'out', 'test') else 0.0
        flip = o['flip']
        sign = lambda name: -1.0 if name in flip else 1.0
        pitch = r.get('pitch', 0.0) * k * sign('pitch')
        roll = r.get('roll', 0.0) * k * sign('roll')
        self.pull = (_ease(self.pull[0] if self.pull else None, r.get('lat', 0.0), dt, TAU_PULL_S),
                     _ease(self.pull[1] if self.pull else None, r.get('lon', 0.0), dt, TAU_PULL_S))
        self.heave = _ease(self.heave, r.get('vert', 0.0), dt, TAU_HEAVE_S)
        lat, lon = self.pull[0] * k * sign('sway'), self.pull[1] * k * sign('surge')
        vert = self.heave * k * sign('heave')
        # (the bumps in the speed up and down too: a program working out heave from it feels them; let go of slowly)
        self.bump_v = self.bump_v * math.exp(-dt / BUMP_LEAK_S) + (vert * G * dt if r.get('bumps') else 0.0)
        vel = self.vel or (0.0, 0.0, 0.0)
        f, right, _u = _axes(self.head, pitch, roll)
        pos = r.get('pos', (0.0, 0.0, 0.0))
        speed = math.sqrt(sum(v * v for v in vel))
        if self.t0 is None:
            self.t0 = now
        self.dist += speed * dt
        susp = SUSP_REST_MM + vert * SUSP_MM_PER_G
        susp_v = (susp - self.susp) / dt if self.susp is not None and dt > 0 else 0.0
        self.susp = susp
        dash = getattr(self, 'dash', None) or {}
        gear = dash.get('gear')
        rpm = dash.get('rpm') or 900 + (dash.get('rpm_frac') or 0.0) * 6600
        x = [0.0] * FLOATS
        x[0] = now - self.t0
        x[1] = max(0.0, r.get('ms', 0.0) / 1000.0)
        # (how far of the stage, 0 to 1: metres were sent here, and 1 is a stage that is over)
        length = max(STAGE_M, self.dist * 1.25)
        x[2], x[3] = self.dist, self.dist / length
        # Its world and its signs as recorded from the game itself beside a seat that moves (issue #220, 2 Jan 2027; 28 s, 1,697 packets): the same
        # right-handed world as ours, and the sideways g-force + to the left. Both were the other way round here before 0.3.5.
        x[4], x[5], x[6] = pos
        x[7] = speed
        x[8], x[9], x[10] = vel[0], vel[1] + self.bump_v * k, vel[2]
        x[11], x[12], x[13] = right
        x[14], x[15], x[16] = f
        x[17:21] = [susp] * 4                            # (rear left, rear right, front left, front right; mm)
        x[21:25] = [susp_v] * 4
        x[25:29] = [speed] * 4
        x[29] = float(dash.get('gas') or 0.0)
        x[30] = float(dash.get('steer') or 0.0)
        x[31] = float(dash.get('brake') or 0.0)
        x[33] = float(int(gear) - 1) if isinstance(gear, (int, float)) else 0.0   # (dash: 0 R, 1 N, 2 first...)
        x[34], x[35] = -lat, lon
        x[37] = float(rpm) / 10.0                        # (DiRT Rally 2.0 sends revs / 10)
        x[38] = x[39] = 1.0                              # (1 from the start line on, 0 with no stage on)
        x[51:55] = [20.0] * 4                            # (the brakes' temperature: never 0 on a stage)
        x[60], x[61] = 1.0, length                       # (one lap, the stage's length: 0 says no stage is on)
        x[63], x[64], x[65] = 800.0, 90.0, 6.0
        x = [v if math.isfinite(v) else 0.0 for v in x]
        return struct.pack('<%df' % FLOATS, *x)

    # ---- the thread
    def _run(self):
        last = time.monotonic()
        while True:
            now = time.monotonic()
            dt = min(0.1, max(1e-3, now - last))
            last = now
            try:
                pkt = self.frame(now, dt)
            except Exception:
                pkt = None
            if pkt is not None:
                self._send(pkt)
            with self._lock:
                quiet = self.snap is None and self.mode == 'stop' and self.test_at is None
            time.sleep(0.2 if quiet else max(0.001, 1.0 / HZ - (time.monotonic() - now)))

    def _send(self, pkt):
        try:
            if self._sock is None:
                self._sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            self._sock.sendto(pkt, (self.o['host'], self.o['port']))
        except OSError:
            try:
                self._sock.close()
            except Exception:
                pass
            self._sock = None


_rig = None


def rig():
    global _rig
    if _rig is None:
        _rig = Rig()
    return _rig


def test(app):
    """SETTINGS' TEST. -> False while a car's motion is being sent."""
    return rig().test(opts(getattr(app, 's', None)))


def receivers(port):
    """The programs that listen on UDP `port` of this PC (issue #220: SimHub beside the seat's own software, and only one of them gets
    what is sent there). -> their files' names, [] when there is none, or None when Windows doesn't say."""
    try:
        import ctypes
        from .gamewatch import _Win
        get = ctypes.WinDLL('iphlpapi').GetExtendedUdpTable
        w, pids = _Win(), set()
        for family, row, at in ((2, 12, 4), (23, 28, 20)):               # (IPv4; IPv6, whose sockets may take IPv4 too)
            size = ctypes.c_ulong(0)
            get(None, ctypes.byref(size), False, family, 1, 0)           # UDP_TABLE_OWNER_PID
            buf = ctypes.create_string_buffer(size.value + 4096)
            size = ctypes.c_ulong(len(buf))
            if get(buf, ctypes.byref(size), False, family, 1, 0):
                return None
            for i in range(struct.unpack_from('<I', buf.raw)[0]):
                p, pid = struct.unpack_from('!H2x', buf.raw, 4 + i * row + at)[0], struct.unpack_from('<I', buf.raw, 4 + i * row + at + 4)[0]
                if p == port:
                    pids.add(pid)
        names = set()
        for pid in pids:
            h = w.k.OpenProcess(0x1000, False, pid)                      # PROCESS_QUERY_LIMITED_INFORMATION
            try:
                names.add(((w.image(h) if h else None) or 'PID %d' % pid).rsplit('\\', 1)[-1])
            finally:
                if h:
                    w.k.CloseHandle(h)
        return sorted(names)
    except Exception:
        return None


def tick(app, now=None):
    """Every tick of the in-game app: the car to send now (pick), handed to the rig's thread."""
    now = time.monotonic() if now is None else now
    o = opts(getattr(app, 's', None))
    if not o['on'] and _rig is None:
        return
    try:
        snap = pick(app, now)
    except Exception:
        snap = None
    rig().set(snap, o)


def sending():
    """Something going to the seat now (SETTINGS says it)."""
    return _rig is not None and _rig.mode not in ('stop', 'idle')
