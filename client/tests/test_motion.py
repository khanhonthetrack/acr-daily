"""A motion rig's seat with the car watched (acr_daily/motion.py), and the g-forces sent beside the samples (livelink,
relay)."""
import math
import os
import struct
import sys
import time
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(HERE)), 'live'))
from acr_daily import livelink, motion  # noqa: E402
from acr_daily.telemetry import Frame, frame_from_bytes  # noqa: E402
import relay  # noqa: E402

DT = 1.0 / motion.HZ


def turning_right(seconds=20.0, speed=30.0, radius=90.0, pitch=0.0, every_ms=50, x0=0.0, g=None):
    """Samples of a car going round to its right (telemetry.py's axes: forward (-sin h, 0, cos h)), at speed m/s."""
    w = speed / radius
    out = []
    for ms in range(0, int(seconds * 1000) + 1, every_ms):
        h = w * ms / 1000.0
        out.append([ms, x0 + radius * math.cos(h) - radius, 0.0, radius * math.sin(h),
                    livelink._wrap(h), pitch, 0.0])
    return out


def straight(seconds=20.0, speed=25.0, every_ms=50, x0=0.0):
    return [[ms, x0, 0.0, speed * ms / 1000.0, 0.0, 0.0, 0.0] for ms in range(0, int(seconds * 1000) + 1, every_ms)]


def driver(samples, did=1, g=None):
    d = livelink.LiveDriver(did, 'A', 'Skoda', 1)
    d.add(samples, time.monotonic(), g)
    return d


def floats(pkt):
    return struct.unpack('<%df' % motion.FLOATS, pkt)


class FakeRig(motion.Rig):
    """The rig without its thread: the car set straight, frames stepped by hand."""

    def __init__(self, o=None):
        super().__init__()
        self.o = motion.opts({'motion': dict({'on': True}, **(o or {}))})

    def point(self, d, clock, now):
        self.snap = motion.Snap(d, clock, now) if d is not None else None

    def run(self, d, clock, now, seconds, rate=1.0):
        """Frames for `seconds`, the car's clock following (as the app's tick sets it 20 a second)."""
        out = []
        t = 0.0
        while t < seconds - 1e-9:
            if d is not None and (not out or int(t * 20) != int((t - DT) * 20)):
                self.point(d, clock + t * 1000.0 * rate, now + t)
            elif d is None:
                self.snap = None
            out.append((self.mode, self.frame(now + t, DT)))
            t += DT
        return out


class MotionMaths(unittest.TestCase):
    def test_cornering_pulls_to_the_inside_and_braking_shows(self):
        d = driver(turning_right(speed=30.0, radius=90.0))
        r = motion.raw_at(d, 8000.0)
        self.assertAlmostEqual(r['lat'], 30.0 ** 2 / 90.0 / motion.G, delta=0.05)   # (~1 g, to the right)
        self.assertAlmostEqual(r['lon'], 0.0, delta=0.05)
        self.assertFalse(r['bumps'])
        # slowing down: a car on a straight losing 5 m/s each second
        s = [[ms, 0.0, 0.0, 30.0 * ms / 1000.0 - 2.5 * (ms / 1000.0) ** 2, 0.0, 0.0, 0.0] for ms in range(0, 6001, 50)]
        r = motion.raw_at(driver(s), 3000.0)
        self.assertAlmostEqual(r['lon'], -5.0 / motion.G, delta=0.03)
        self.assertAlmostEqual(r['lat'], 0.0, delta=0.03)

    def test_bumps_from_their_game(self):
        s = straight(seconds=4)
        g = [[0.1, 0.8 if i % 2 else -0.6, 0.0] for i in range(len(s))]
        d = driver(s, g=g)
        r = motion.raw_at(d, 1000.0)
        self.assertTrue(r['bumps'])
        self.assertAlmostEqual(r['vert'], -0.6, delta=1e-6)          # (sample 20: even)
        self.assertAlmostEqual(motion.raw_at(d, 1025.0)['vert'], 0.1, delta=1e-6)    # (eased half way)
        # a landing's 20 g: capped
        g2 = [[0.0, 20.0, 0.0]] * len(s)
        self.assertEqual(motion.raw_at(driver(s, g=g2), 1000.0)['vert'], motion.MAX_G)

    def test_packet_is_dirt_rally_2s(self):
        rig = FakeRig()
        d = driver(turning_right(pitch=0.1))
        now = 1000.0
        frames = rig.run(d, 6000.0, now, 3.0)
        pkt = frames[-1][1]
        self.assertEqual(len(pkt), 264)
        x = floats(pkt)
        self.assertEqual(frames[-1][0], 'on')
        self.assertAlmostEqual(x[7], 30.0, delta=0.2)                 # speed, m/s
        self.assertAlmostEqual(x[16 - 1], math.sin(0.1), delta=0.01)  # forward's y: nose up
        self.assertAlmostEqual(x[34], -30.0 ** 2 / 90.0 / motion.G, delta=0.06)   # (+ to the left, as its own)
        self.assertAlmostEqual(math.sqrt(x[11] ** 2 + x[12] ** 2 + x[13] ** 2), 1.0, delta=1e-3)
        # forward and right at right angles, and up x right = forward, as in the recording of the game's own (issue #220)
        f, r = x[14:17], x[11:14]
        self.assertAlmostEqual(sum(a * b for a, b in zip(f, r)), 0.0, delta=1e-3)
        up = (0.0, 1.0, 0.0)
        cross = (r[1] * up[2] - r[2] * up[1], r[2] * up[0] - r[0] * up[2], r[0] * up[1] - r[1] * up[0])
        self.assertLess(sum(a * b for a, b in zip(cross, f)), -0.95)

    def test_a_stage_under_way_as_dirt_rally_2_says_it(self):
        # (each was wrong until 0.3.5, and NLR's Platform Manager said "Paused": issue #220)
        d = driver(straight(speed=25.0, x0=40.0))
        x = floats(FakeRig().run(d, 6000.0, 0.0, 3.0)[-1][1])
        self.assertGreater(x[2], 50.0)
        self.assertAlmostEqual(x[3], x[2] / x[61], delta=1e-4)        # how far of the stage: 0 to 1, never metres
        self.assertEqual((x[38], x[39], x[60]), (1.0, 1.0, 1.0))
        self.assertTrue(all(-60.0 < v < -50.0 for v in x[17:21]), x[17:21])
        self.assertTrue(all(v > 0 for v in x[51:55]))
        self.assertAlmostEqual(x[4], 40.0, delta=0.01)                # the world as it is, not mirrored
        rig = FakeRig()
        rig.dist = 30000.0
        x = floats(rig.run(d, 6000.0, 0.0, 3.0)[-1][1])
        self.assertLess(x[3], 1.0)

    def test_strength_and_flips(self):
        d = driver(turning_right(pitch=0.1))
        full = floats(FakeRig().run(d, 6000.0, 0.0, 3.0)[-1][1])
        half = floats(FakeRig({'strength': 50, 'flip': ['sway', 'pitch']}).run(d, 6000.0, 0.0, 3.0)[-1][1])
        self.assertAlmostEqual(half[34], -full[34] / 2, delta=0.02)
        self.assertAlmostEqual(half[15], -math.sin(0.05), delta=0.01)
        self.assertAlmostEqual(half[7], full[7], delta=0.01)          # (the speed itself never scaled)


class MotionSafety(unittest.TestCase):
    def test_fades_in_from_still(self):
        rig = FakeRig()
        d = driver(turning_right(pitch=0.2))
        frames = rig.run(d, 5000.0, 0.0, 2.0)
        pitches = [math.asin(max(-1, min(1, floats(p)[15]))) for _m, p in frames]
        self.assertLess(pitches[0], 0.01)
        self.assertTrue(all(b >= a - 1e-6 for a, b in zip(pitches, pitches[1:])))     # (only ever up)
        self.assertAlmostEqual(pitches[-1], 0.2, delta=0.01)
        self.assertLess(max(b - a for a, b in zip(pitches, pitches[1:])), 0.2 / (motion.FADE_IN_S * motion.HZ) + 1e-3)

    def test_a_cut_to_another_car_goes_through_still(self):
        rig = FakeRig()
        a = driver(turning_right(pitch=0.2, speed=30.0), did=1)
        b = driver([[ms, 500.0, 0.0, -8.0 * ms / 1000.0, math.pi, -0.15, 0.1] for ms in range(0, 20001, 50)], did=2)
        out = rig.run(a, 5000.0, 0.0, 2.5) + rig.run(b, 5000.0, 2.5, 8.0)
        xs = [floats(p) for _m, p in out]
        modes = [m for m, _p in out]
        i0 = next(i for i, m in enumerate(modes) if m == 'out')
        i_in = next(i for i, m in enumerate(modes) if i > i0 and m == 'in')
        # (still, no tilt at all, somewhere between the two cars)
        still = [i for i in range(i0, i_in) if abs(xs[i][15]) < 1e-6 and abs(xs[i][12]) < 1e-6]
        self.assertTrue(still)
        # the speed and heading sent never jump: at most SLEW_MPS2 (and the cars' own) from one frame to the next
        for p, q in zip(xs, xs[1:]):
            dv = math.sqrt(sum((q[k] - p[k]) ** 2 for k in (8, 9, 10)))
            self.assertLess(dv, max(motion.SLEW_MPS2, 30.0 ** 2 / 90.0 + 1) * DT * 1.5)
            dh = math.acos(max(-1.0, min(1.0, sum(q[k] * p[k] for k in (14, 15, 16)))))
            self.assertLess(dh, max(motion.SLEW_RAD_S, 30.0 / 90.0) * DT * 1.5 + 0.004)
        self.assertEqual(modes[-1], 'on')
        self.assertAlmostEqual(xs[-1][7], 8.0, delta=0.1)

    def test_a_jump_back_onto_the_road_fades_out(self):
        rig = FakeRig()
        s = straight(seconds=20)
        s = [x if x[0] < 8000 else [x[0], 40.0] + x[2:] for x in s]          # (put back on the road 40 m over)
        out = rig.run(driver(s), 6000.0, 0.0, 5.0)
        modes = [m for m, _p in out]
        self.assertIn('out', modes)
        xs = [floats(p) for _m, p in out]
        self.assertTrue(all(abs(x[7] - 25.0) < 0.05 for x in xs))       # (the speed never read 0 at the jump)
        self.assertEqual(modes[-1], 'on')

    def test_nothing_to_send_stops(self):
        rig = FakeRig()
        d = driver(turning_right(pitch=0.2))
        rig.run(d, 5000.0, 0.0, 2.0)
        out = rig.run(None, 0.0, 2.0, motion.FADE_OUT_S + motion.STOP_S + 0.5)
        pk = [p for _m, p in out]
        self.assertIsNotNone(pk[0])
        self.assertIsNone(pk[-1])
        self.assertEqual(rig.mode, 'stop')
        # (faded: tilt down to none before the end)
        last = [p for p in pk if p is not None][-1]
        self.assertAlmostEqual(floats(last)[15], 0.0, delta=1e-6)

    def test_the_app_gone_quiet_counts_as_no_car(self):
        rig = FakeRig()
        d = driver(turning_right())
        rig.run(d, 5000.0, 0.0, 2.0)
        rig.point(d, 7000.0, 2.0)                                          # (then not again)
        for i in range(int((motion.HOLD_S + motion.FADE_OUT_S + 0.2) * motion.HZ)):
            rig.frame(2.0 + i * DT, DT)
        self.assertEqual(rig.mode, 'idle')



class Test(unittest.TestCase):
    """SETTINGS' TEST (issue #220: the software said "connected", the seat didn't move)."""

    def test_swells_from_still_and_back(self):
        rig, now, out = FakeRig(), 100.0, []
        rig._start = lambda wanted: None
        self.assertTrue(rig.test(motion.opts({}), now))
        while (pkt := rig.frame(now, DT)) is not None:
            out.append(floats(pkt))
            now += DT
        self.assertAlmostEqual(len(out) * DT, motion.TEST_S + 2 * motion.TEST_ROLL_S, delta=0.1)
        # as a stage looks: the clock and the distance going on, in gear, the engine turning, at speed for as long as it tilts
        self.assertTrue(all(b[1] > a[1] and b[2] >= a[2] for a, b in zip(out, out[1:])))
        self.assertTrue(all(x[33] == 2.0 and x[37] >= 150.0 and x[29] > 0 for x in out))
        self.assertTrue(all(x[7] > 10.0 for x in out if abs(x[34]) + abs(x[35]) > 0.02))
        self.assertEqual((rig.mode, rig.test_at), ('stop', None))
        self.assertGreater(max(x[34] for x in out), 0.1)             # to both sides, forward and back
        self.assertLess(min(x[34] for x in out), -0.1)
        self.assertGreater(max(x[35] for x in out), 0.1)
        for a, b in zip(out, out[1:]):                               # (never a jolt)
            self.assertLess(abs(b[34] - a[34]) + abs(b[35] - a[35]), 0.05)
            self.assertLess(abs(b[7] - a[7]) / DT, motion.SLEW_MPS2 + 0.1)
        self.assertLess(abs(out[-1][34]) + abs(out[-1][35]), 0.02)
        self.assertLess(max(out[0][7], out[-1][7]), 0.15)

    def test_not_over_a_car_and_gives_way_to_one(self):
        d, now = driver(straight()), time.monotonic()
        rig = FakeRig()
        rig._start = lambda wanted: None
        rig.test(rig.o, now)
        rig.frame(now, DT)
        rig.point(d, 5000.0, now + DT)
        self.assertIsNotNone(rig.frame(now + DT, DT))
        self.assertEqual((rig.mode, rig.test_at), ('in', None))
        self.assertFalse(rig.test(rig.o, now))

    @unittest.skipUnless(sys.platform == 'win32', 'Windows')
    def test_who_has_the_port(self):
        import socket
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.bind(('127.0.0.1', 0))
            port = s.getsockname()[1]
            got = motion.receivers(port)
        self.assertEqual(len(got), 1)
        self.assertIn('python', got[0].lower())
        self.assertEqual(motion.receivers(port), [])


class Picking(unittest.TestCase):
    class W:
        def __init__(self, fol, cam='cockpit', shot=None, copilot=False):
            self.on, self.fol, self.cam, self.shot, self.cp = True, fol, cam, shot, copilot

        def followed(self):
            return self.fol

        def copilot(self):
            return self.cp

        def cam_name(self):
            return self.cam

    class App:
        def __init__(self, w, on=True, when='incar'):
            self.watch, self.s = w, {'motion': {'on': on, 'when': when}}

    def test_when(self):
        d = driver(straight())
        d.play_clock = lambda now: 5000.0
        P = Picking
        self.assertIsNotNone(motion.pick(P.App(P.W(d, 'cockpit')), 0.0))
        self.assertIsNone(motion.pick(P.App(P.W(d, 'cockpit'), on=False), 0.0))
        self.assertIsNone(motion.pick(P.App(P.W(d, 'heli')), 0.0))
        self.assertIsNone(motion.pick(P.App(P.W(d, 'auto', shot='tv')), 0.0))        # (the director on a TV shot)
        self.assertIsNotNone(motion.pick(P.App(P.W(d, 'auto', shot='onboard')), 0.0))
        self.assertIsNotNone(motion.pick(P.App(P.W(d, 'heli'), when='always'), 0.0))
        self.assertIsNotNone(motion.pick(P.App(P.W(d, 'heli', copilot=True)), 0.0))  # (a co-driver sits in it)
        self.assertIsNone(motion.pick(P.App(P.W(None)), 0.0))
        d.rate_now = lambda: 2.0                                                    # (a REPLAY played fast)
        self.assertIsNone(motion.pick(P.App(P.W(d, 'cockpit')), 0.0))

    def test_opts(self):
        o = motion.opts({'motion': {'on': 1, 'port': 'x', 'strength': 300, 'flip': ['roll', 'nope'], 'when': '?'}})
        self.assertEqual((o['on'], o['port'], o['strength'], o['flip'], o['when']),
                         (True, 20777, 100, frozenset(['roll']), 'incar'))
        self.assertFalse(motion.opts({})['on'])


class GForcesSent(unittest.TestCase):
    def test_frame_reads_them(self):
        phys = bytearray(296)
        struct.pack_into('<3f', phys, 44, 0.5, -0.25, 1.0)
        f = frame_from_bytes(0.0, bytes(268), bytes(phys), bytes(200))
        self.assertEqual(f.acc, (0.5, -0.25, 1.0))

    def test_sent_beside_the_samples(self):
        link = livelink.LiveLink.__new__(livelink.LiveLink)       # (no thread: set up by hand)
        link.watch, link.name, link.car, link.state = True, 'A', 'Skoda', 'live'
        link.drivers, link.my_id, link.room, link.root = {}, None, None, None
        link._batch, link._last_sample, link._last_send = [], -1, 0.0
        link._track, link._run, link._was_on_stage = None, None, False
        link._last_clock, link._clock_wall, link._roll, link._wait_id = -1, 0.0, None, None
        link.spectating, link._joined, link._at, link._at_track = False, None, None, None
        sent = []
        link._put = sent.append
        for i in range(1, 8):
            f = Frame(time.monotonic(), 0, i * 50, 1.0, 2.0, 80.0, 'Skoda', 'Stage', y=3.0, acc=(0.1 * i, 1.0, -0.2))
            link.feed(f)
            time.sleep(0.02)
        ms = [m for m in sent if m.get('t') == 's']
        self.assertTrue(ms)
        for m in ms:
            self.assertTrue(all(len(x) == 7 for x in m['s']))
            self.assertEqual(len(m['g']), len(m['s']))
        self.assertEqual(ms[0]['g'][0], [0.1, 1.0, -0.2])

    def test_relay_passes_them_on_only_lined_up(self):
        s = [[50, 1, 2, 3, 0, 0, 0], [100, 1, 2, 3, 0, 0, 0]]
        self.assertTrue(all(relay.good_g(x) for x in [[0.1, 1, -2]]))
        self.assertFalse(relay.good_g([0.1, 1]))
        self.assertFalse(relay.good_g([0.1, float('nan'), 1]))
        self.assertFalse(relay.good_g([True, 1, 1]))
        d = driver(s, g=[[0.0, 1.0, 0.0], [0.0, 3.0, 0.0]])
        self.assertAlmostEqual(d.g_at(75)[1], 2.0)
        self.assertIsNone(driver(s, g=[[0.0, 1.0, 0.0]]).g_at(75))         # (not one per sample: none)
        self.assertIsNone(d.g_at(5000))                                     # (none near)


if __name__ == '__main__':
    unittest.main()
