"""Live ghost cars: the relay (live/relay.py) and the app's link to it (acr_daily/livelink.py), on this PC."""
import asyncio
import json
import math
import os
import random
import socket
import sys
import threading
import time
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(HERE)), 'live'))
from acr_daily import livelink  # noqa: E402
from acr_daily.telemetry import Frame  # noqa: E402
import relay  # noqa: E402

TRACK = 'Monte Carlo St. Geniez - Mézien'


def free_port():
    s = socket.socket()
    s.bind(('127.0.0.1', 0))
    port = s.getsockname()[1]
    s.close()
    return port


def frame(clock, x, z, track=TRACK, car='Skoda Fabia RS Rally2'):
    return Frame(time.monotonic(), 0, clock, x, z, 80.0, car, track, y=100.0, heading=0.0)


def wait(cond, timeout=5.0):
    t = time.time()
    while time.time() - t < timeout:
        if cond():
            return True
        time.sleep(0.02)
    return False


def circle_run(seconds=12.0, every_ms=50, speed=30.0, radius=60.0):
    """A driver going round a circle (radius m) at speed m/s, its samples [clockMs, x, y, z, heading, pitch, roll]
    every every_ms; and the truth: where it is at a clock ms."""
    w = speed / radius

    def at(ms):
        a = w * ms / 1000.0
        return (radius * math.sin(a), 0.0, radius - radius * math.cos(a), -a)    # (heading: the way it drives)
    samples = []
    for ms in range(0, int(seconds * 1000) + 1, every_ms):
        x, y, z, h = at(ms)
        samples.append([ms, x, y, z, math.atan2(math.sin(h), math.cos(h)), 0.0, 0.0])
    return samples, at


def play(d, samples, send_s, frames_hz=144, seconds=10.0, late=(0.02, 0.09), seed=1):
    """Samples sent every send_s (as livelink does), each batch arriving 20 to 90 ms late at random; the driver drawn
    at frames_hz. -> [(now, pose, rate, their clock drawn)] once the playback has settled (after 2 s)."""
    rnd = random.Random(seed)
    batches, sent = [], 0
    t = send_s
    while sent < len(samples):
        upto = [s for s in samples[sent:] if s[0] <= t * 1000.0]
        if upto:
            batches.append((t + rnd.uniform(*late), upto))
            sent += len(upto)
        t += send_s
    batches.sort(key=lambda b: b[0])
    out, b = [], 0
    for i in range(int(seconds * frames_hz)):
        now = i / float(frames_hz)
        while b < len(batches) and batches[b][0] <= now:
            d.add(batches[b][1], batches[b][0])
            b += 1
        m = d.motion(now)
        if m and now > 2.0:
            out.append((now, m[0], m[1], d.play_ms))
    return out


class Driver(unittest.TestCase):
    def test_where_they_are_now(self):
        d = livelink.LiveDriver(1, 'A', 'Car', 7)
        now = 1000.0
        # they started 30 s ago, along +z at 20 m/s; their samples so far reach 29.8 s
        d.add([[ms, 0.0, 0.0, ms / 50.0, 0.0, 0.0, 0.0] for ms in range(0, 29801, 100)], now - 0.2)
        p = d.pose(now)
        self.assertAlmostEqual(p[2], 600.0 - 20 * d.delay_ms() / 1000.0, delta=1.0)   # played back a little behind
        ahead = d.ahead_s(0.0, 400.0, now)
        self.assertAlmostEqual(ahead, 10.0, delta=0.2)                     # they were here 10 s ago
        self.assertIsNone(d.ahead_s(0.0, 900.0, now))                      # not been there yet
        self.assertIsNone(d.ahead_s(300.0, 400.0, now))                    # nowhere near their road

    def test_never_far_past_the_last_sample(self):
        d = livelink.LiveDriver(1, 'A', 'Car', 7)
        d.add([[0, 0, 0, 0, 0, 0, 0], [100, 0, 0, 2, 0, 0, 0]], 50.0)
        later = d.pose(50.0 + 10)                                          # nothing heard for 10 s
        self.assertLessEqual(later[2], 2 + 2 * livelink.AHEAD_MS / 100.0 + 1e-6)

    def test_smooth_between_late_samples(self):
        """As this app sends (20 a second, 10 batches a second) and as 0.0.29 and before did (10, in 5): drawn at 144
        frames a second, the car is where it really was, and its speed never jumps from one frame to the next."""
        for every_ms, send_s in ((50, 0.1), (100, 0.2)):
            samples, truth = circle_run(every_ms=every_ms)
            d = livelink.LiveDriver(1, 'A', 'Car', 7)
            frames = play(d, samples, send_s)
            self.assertGreater(len(frames), 1000)
            off = []                                   # how far from where it really was at the clock drawn (m)
            for _now, p, _r, played in frames:
                c = truth(played)
                off.append(math.dist((p[0], p[2]), (c[0], c[2])))
            self.assertLess(max(off), 0.15 if every_ms == 50 else 0.6, (every_ms, max(off)))
            speeds = [math.dist((a[1][0], a[1][2]), (b[1][0], b[1][2])) / (b[0] - a[0]) for a, b in zip(frames, frames[1:])]
            self.assertLess(max(abs(v - 30.0) for v in speeds), 30.0 * 0.12, every_ms)     # (8 % warp at most + curve)
            self.assertTrue(all(b[3] >= a[3] for a, b in zip(frames, frames[1:])))
            for _now, p, r, _played in frames:         # the rate given for the mod: the car's speed
                self.assertAlmostEqual(math.hypot(r[0], r[2]), 30.0, delta=3.0)
            # as little behind as their samples allow: a batch's gap + a sample's + how unevenly they come (here up to
            # 70 ms) + the margin (sent every 0.1 s: under 0.3 s; every 0.2 s: more)
            self.assertLess(d.delay_ms(), 300 if every_ms == 50 else 450, every_ms)

    def test_one_late_batch_does_not_hold_them_back(self):
        """A batch held up a second, once: they are not played back a second late from then on."""
        d = livelink.LiveDriver(1, 'A', 'Car', 7)
        samples, _truth = circle_run(seconds=8.0)
        for i in range(70):
            now = 0.1 * i
            sent = [s for s in samples if (i - 1) * 100 < s[0] <= i * 100]
            d.add(sent, now + (1.0 if i == 40 else 0.03))
        self.assertLess(d._want_delay(), 300)

    def test_the_playback_clock_never_runs_backwards(self):
        d = livelink.LiveDriver(1, 'A', 'Car', 7)
        samples, _truth = circle_run(seconds=6.0)
        clocks = []
        for i, now in enumerate(x / 100.0 for x in range(0, 600)):
            sent = [s for s in samples if (i - 1) * 10 < s[0] <= i * 10]
            if sent:
                d.add(sent, now + (0.6 if 200 <= i < 210 else 0.03))   # (a batch held up 0.6 s: they come later)
            if d.motion(now):
                clocks.append(d.play_ms)
        self.assertTrue(all(b >= a for a, b in zip(clocks, clocks[1:])))

    def test_after_a_pause_watch_plays_them_smoothly_again(self):
        """A driver pauses 8 s mid-stage, then drives on (their samples' clock now 8 s behind this PC's): WATCH's 5 s
        delay used to leave the car frozen and leaping at every batch to the end of their run ("lots of lagging and
        stuttering for some drivers", 4 Dec 2026). Now: never backwards, and smooth again soon after."""
        d = livelink.LiveDriver(1, 'A', 'Car', 7)
        d.floor_ms = livelink.WATCH_DELAY_MS
        samples, _truth = circle_run(seconds=90.0)
        shown = []
        for i in range(0, 900):                          # 90 s of this PC's clock, a batch every 0.1 s
            now = 0.1 * i
            clock_ms = i * 100 if now < 20 else (20000 if now < 28 else (i - 80) * 100)   # (8 s paused at 20 s)
            sent = [s for s in samples if clock_ms - 100 < s[0] <= clock_ms]
            if sent and not (20 <= now < 28):
                d.add(sent, now + 0.03)
            for k in range(4):                           # (drawn at 40 frames a second)
                t = now + k * 0.025
                c = d.play_clock(t)
                if c is not None:
                    shown.append((t, c))
        self.assertTrue(all(b[1] >= a[1] - 1e-6 for a, b in zip(shown, shown[1:])))      # never backwards
        late = [(a, b) for a, b in zip(shown, shown[1:]) if a[0] >= 45.0]           # 17 s after they drove on
        steps = [(b[1] - a[1]) / ((b[0] - a[0]) * 1000.0) for a, b in late]
        self.assertGreater(min(steps), 0.9)               # (moving every frame: no freeze...)
        self.assertLess(max(steps), 1.1)                  # (...and no leap)

    def test_a_reset_is_a_jump_not_a_swing(self):
        """Put back on the road 200 m away: no curve through thin air on the way."""
        s = [[ms, 0.0, 0.0, ms / 50.0, 0.0, 0.0, 0.0] for ms in range(0, 1001, 50)]
        s += [[ms, 200.0, 0.0, 20.0 + (ms - 1050) / 50.0, 0.0, 0.0, 0.0] for ms in range(1050, 2001, 50)]
        for ms in range(0, 2001, 5):
            p, _r = livelink.smooth_at(s, ms)
            self.assertLess(min(abs(p[0]), abs(p[0] - 200.0)), 1e-6, (ms, p))

    def test_the_heading_goes_round_smoothly(self):
        """Through the half turn where the heading goes from +180 to -180 degrees: no spin."""
        s = [[ms, 0.0, 0.0, 0.0, math.atan2(math.sin(3.0 + ms / 1000.0), math.cos(3.0 + ms / 1000.0)), 0.0, 0.0]
             for ms in range(0, 501, 50)]
        last = None
        for ms in range(5, 501, 5):                       # (from just after the first sample: no turn rate before it)
            p, r = livelink.smooth_at(s, ms)
            h = p[3]
            if last is not None:
                self.assertLess(abs(math.remainder(h - last, 2 * math.pi)), 0.01)
            self.assertAlmostEqual(r[3], 1.0, delta=0.05)                 # turning at 1 radian a second
            last = h


KEY = bytes(range(32))


def make_ticket(sid, name, exp_ms=None, key=KEY):
    """As the ACR Daily server makes them (server/src/livetickets.js)."""
    import base64
    import hashlib
    import hmac
    import json
    exp_ms = time.time() * 1000 + 3600e3 if exp_ms is None else exp_ms
    payload = base64.urlsafe_b64encode(json.dumps({'k': 'live', 's': sid, 'n': name, 'e': exp_ms}).encode()).decode().rstrip('=')
    sig = base64.urlsafe_b64encode(hmac.new(key, payload.encode(), hashlib.sha256).digest()).decode().rstrip('=')
    return payload + '.' + sig


class Relay(unittest.TestCase):
    KEY = None
    ELSEWHERE = 'ACR_TEST_LIVE'     # a relay already running, to test it with the app's own link: live/cloudflare/README.md

    @classmethod
    def setUpClass(cls):
        import gc
        gc.collect()        # (what earlier tests left of Tk freed on the main thread, not in the relay's: Tcl would abort)
        cls.url = os.environ.get(cls.ELSEWHERE)
        if cls.url:
            cls.port, cls.loop = int(cls.url.split(':')[2].split('/')[0]), None
            return
        cls.port = free_port()
        cls.loop = asyncio.new_event_loop()
        started = threading.Event()

        def run():
            asyncio.set_event_loop(cls.loop)

            async def go():
                cls.server = await asyncio.start_server(relay.Relay(cls.KEY).handle, '127.0.0.1', cls.port)
                started.set()
            cls.loop.run_until_complete(go())
            cls.loop.run_forever()
        threading.Thread(target=run, daemon=True).start()
        started.wait(5)
        cls.url = 'ws://127.0.0.1:%d/live' % cls.port

    @classmethod
    def tearDownClass(cls):
        if cls.loop is None:
            return

        async def stop():
            cls.server.close()
            await cls.server.wait_closed()
            for t in [t for t in asyncio.all_tasks() if t is not asyncio.current_task()]:
                t.cancel()
        asyncio.run_coroutine_threadsafe(stop(), cls.loop).result(5)
        cls.loop.call_soon_threadsafe(cls.loop.stop)

    def test_health(self):
        import urllib.request
        body = urllib.request.urlopen('http://127.0.0.1:%d/' % self.port, timeout=5).read().decode()
        self.assertIn('live relay', body)

    def test_the_others_on_your_stage_and_nobody_else(self):
        a = livelink.LiveLink(self.url, 'Alice')
        b = livelink.LiveLink(self.url, 'Bob')
        c = livelink.LiveLink(self.url, 'Carol')
        try:
            self.assertTrue(wait(lambda: a.state == b.state == c.state == 'live'))
            a.root = (-0.13, -0.57)
            b.feed(frame(0, 0, 0))                                   # Bob: on the start line of the same stage
            c.feed(frame(0, 0, 0, track='Wales Afon Bidno'))         # Carol: another stage
            time.sleep(0.3)
            t0 = time.monotonic()
            while time.monotonic() - t0 < 1.0:                             # Alice drives along +z
                ms = int((time.monotonic() - t0) * 1000) + 1
                a.feed(frame(ms, 0.0, ms / 50.0))
                b.feed(frame(0, 0, 0))
                c.feed(frame(0, 0, 0, track='Wales Afon Bidno'))
                time.sleep(0.02)
            self.assertTrue(wait(lambda: len(b.others()) == 1))
            d = b.others()[0]
            self.assertEqual((d.name, d.car), ('Alice', 'Skoda Fabia RS Rally2'))
            self.assertEqual(d.root, (-0.13, -0.57))                        # where her car's model sits
            self.assertGreater(d.run, 0)                                    # (her run: numbered by her link)
            self.assertGreater(len(d.trace.s), 5)
            self.assertAlmostEqual(d.pose(time.monotonic())[2], (time.monotonic() - t0 - d.delay_ms() / 1000.0) * 20,
                                   delta=4.0)                               # (played back a little behind)
            self.assertEqual(c.others(), [])                                # another stage hears nothing
            # nor does she hear herself; Bob, waiting at the start (his clock at 0), is a car standing there
            self.assertTrue(wait(lambda: [(x.name, x.standing) for x in a.others()] == [('Bob', True)]))
            self.assertFalse(d.standing)
            a.feed(frame(0, 0, 0, track=''))                          # Alice leaves the stage
            self.assertTrue(wait(lambda: b.others() == []))
        finally:
            for x in (a, b, c):
                x.close()

    def test_a_crew_s_room_works_in_the_menus_too_for_four_and_nobody_else(self):
        """A crew's own room (a 'crew' message, 26 Nov 2026): its voice in the game's menus too (no stage at all), all
        four of a CASUAL lobby, its rate high enough for a driver passing on three co-drivers; nobody else hears it."""
        if self.KEY:
            self.skipTest('names checked: needs tickets (the plain relay checks the routing)')
        links = [livelink.LiveLink(self.url, n) for n in ('Driver', 'Co1', 'Co2', 'Co3', 'Stranger')]
        heard = {i: [] for i in range(5)}
        try:
            self.assertTrue(wait(lambda: all(x.state == 'live' for x in links)))
            for i, x in enumerate(links):
                x.on_crew = lambda sid, b, i=i: heard[i].append(b)
                if i < 4:
                    x.set_crew('cp:1000042')
            links[4].set_crew('cp:7')
            time.sleep(0.3)
            for k in range(150):                                 # (150 in one second: over the old cap of 60)
                self.assertTrue(links[0].send_crew('v%d' % k))
            self.assertTrue(wait(lambda: all(len(heard[i]) == 150 for i in (1, 2, 3))), [len(heard[i]) for i in heard])
            self.assertEqual(heard[0], [], 'not back to the sender')
            self.assertEqual(heard[4], [], 'another crew hears nothing')
            links[2].set_crew(None)                              # (out of the lobby)
            time.sleep(0.3)
            links[0].send_crew('after')
            self.assertTrue(wait(lambda: heard[1][-1] == 'after'))
            time.sleep(0.2)
            self.assertNotEqual(heard[2][-1], 'after')
            self.assertFalse(links[2].send_crew('x'), 'no room: nothing sent')
        finally:
            for x in links:
                x.close()

    def test_a_live_rally_has_a_room_of_its_own(self):
        """A live rally's session (liveui.py): its drivers hear each other, and nobody else on the same stage does."""
        a = livelink.LiveLink(self.url, 'Session driver')
        b = livelink.LiveLink(self.url, 'Session, waiting')
        c = livelink.LiveLink(self.url, 'Daily driver')
        try:
            self.assertTrue(wait(lambda: a.state == b.state == c.state == 'live'))
            a.room = b.room = 'live:42'
            b.feed(frame(0, 0, 0))
            c.feed(frame(0, 0, 0))
            time.sleep(0.3)
            t0 = time.monotonic()
            while time.monotonic() - t0 < 1.0:
                ms = int((time.monotonic() - t0) * 1000) + 1
                a.feed(frame(ms, 0.0, ms / 50.0))
                c.feed(frame(ms, 5.0, ms / 50.0))
                b.feed(frame(0, 0, 0))
                time.sleep(0.02)
            self.assertTrue(wait(lambda: len(b.others()) == 1))
            self.assertEqual(b.others()[0].name, 'Session driver')
            self.assertEqual(c.others(), [])                     # the daily's driver sees no one of the session
            # and the session no one of the dailies (Bob, waiting in the session: a car standing at its start)
            self.assertEqual([(d.name, d.standing) for d in a.others()], [('Session, waiting', True)])
            b.room = None                                        # Bob leaves the session's room: the stage's own
            t1 = time.monotonic()

            def daily_heard():
                ms = int((time.monotonic() - t1) * 1000) + 1
                c.feed(frame(ms, 5.0, ms / 50.0))
                b.feed(frame(0, 0, 0))
                return any(d.name == 'Daily driver' for d in b.others())
            self.assertTrue(wait(daily_heard))
        finally:
            for x in (a, b, c):
                x.close()

    def test_a_copilot_crew_s_voice_goes_to_its_partner_only(self):
        """COPILOT (copilotlink.py): a crew's own messages, passed on in its room to the other one, nobody else."""
        a = livelink.LiveLink(self.url, 'Driver')
        b = livelink.LiveLink(self.url, 'Co-driver')
        c = livelink.LiveLink(self.url, 'Someone on the stage')
        heard = {'b': [], 'c': []}
        b.on_crew = lambda sid, words: heard['b'].append(words)
        c.on_crew = lambda sid, words: heard['c'].append(words)
        try:
            self.assertTrue(wait(lambda: a.state == b.state == c.state == 'live'))
            self.assertFalse(a.send_crew('v-before'), 'no room: nothing sent')
            a.room = b.room = 'cp:7'
            for x in (a, b, c):
                x.feed(frame(0, 0, 0))
            time.sleep(0.4)
            self.assertTrue(a.send_crew('v1234'))
            self.assertTrue(wait(lambda: heard['b'] == ['v1234']))
            time.sleep(0.2)
            self.assertEqual(heard['c'], [], 'not in the crew: not heard')
        finally:
            for x in (a, b, c):
                x.close()

    def test_ghost_cars_off_still_sends_and_hears_nobody(self):
        """A driver with ghost cars off (watch=False) is seen by those with them on (everyone sees everyone), but is sent
        nobody's samples: the relay leaves them out."""
        a = livelink.LiveLink(self.url, 'Off driver', watch=False)
        b = livelink.LiveLink(self.url, 'On driver')
        try:
            self.assertTrue(wait(lambda: a.state == b.state == 'live'))
            a.feed(frame(0, 0, 0))
            b.feed(frame(0, 0, 0))
            time.sleep(0.3)
            t0 = time.monotonic()
            while time.monotonic() - t0 < 1.0:                             # both drive
                ms = int((time.monotonic() - t0) * 1000) + 1
                a.feed(frame(ms, 0.0, ms / 50.0))
                b.feed(frame(ms, 5.0, ms / 50.0))
                time.sleep(0.02)
            self.assertTrue(wait(lambda: [d.name for d in b.others()] == ['Off driver']))
            self.assertEqual(a.others(), [])
            with a._lock:
                self.assertEqual(a.drivers, {})                             # (none came: the relay sent them nothing)
        finally:
            for x in (a, b):
                x.close()

    def test_two_stages_of_the_same_name(self):
        """The game calls both Forêt de Munster and Forêt de Saverne "Alsace Forêt": told apart by where they start."""
        foret = 'Alsace Forêt'
        a = livelink.LiveLink(self.url, 'Munster driver')
        b = livelink.LiveLink(self.url, 'Saverne driver')
        c = livelink.LiveLink(self.url, 'Munster, waiting')
        try:
            self.assertTrue(wait(lambda: a.state == b.state == c.state == 'live'))
            a.feed(frame(0, 0.0, 0.0, track=foret))                      # on their start lines (clock at 0)
            b.feed(frame(0, 20000.0, 5000.0, track=foret))
            c.feed(frame(0, 250.0, -120.0, track=foret))                 # (the time control, 280 m before Munster's)
            time.sleep(0.3)
            t0 = time.monotonic()
            while time.monotonic() - t0 < 1.0:
                ms = int((time.monotonic() - t0) * 1000) + 1
                a.feed(frame(ms, 0.0, ms / 50.0, track=foret))
                b.feed(frame(ms, 20000.0, 5000.0 + ms / 50.0, track=foret))
                c.feed(frame(0, 250.0, -120.0, track=foret))
                time.sleep(0.02)
            self.assertTrue(wait(lambda: len(c.others()) == 1))
            self.assertEqual(c.others()[0].name, 'Munster driver')       # the one on its stage, not the other Forêt
            self.assertEqual([d.name for d in b.others()], [])
            # (the one waiting at Munster's start: a car standing there, for Munster's driver only)
            self.assertTrue(wait(lambda: [(d.name, d.standing) for d in a.others()] == [('Munster, waiting', True)]))
        finally:
            for x in (a, b, c):
                x.close()

    def test_after_the_finish_the_car_rolls_on_then_stands(self):
        """The stage clock stops at the finish: the car rolling on is still sent in its run (a clock that keeps
        counting), and once stopped it stands there (a run below 0): the others keep it, its run kept, standing."""
        a = livelink.LiveLink(self.url, 'Finisher')
        b = livelink.LiveLink(self.url, 'Watcher')
        try:
            self.assertTrue(wait(lambda: a.state == b.state == 'live'))
            a.feed(frame(0, 0, 0))
            b.feed(frame(0, 0, 0))
            time.sleep(0.3)
            t0 = time.monotonic()
            while time.monotonic() - t0 < 0.6:                       # driving
                ms = int((time.monotonic() - t0) * 1000) + 1
                a.feed(frame(ms, 0.0, ms / 50.0))
                b.feed(frame(0, 0, 0))
                time.sleep(0.02)
            end = ms
            t1 = time.monotonic()
            while time.monotonic() - t1 < 1.5:                       # the clock stopped, the car rolling on
                z = end / 50.0 + (time.monotonic() - t1) * 10.0
                a.feed(frame(end, 0.0, z))
                b.feed(frame(0, 0, 0))
                time.sleep(0.02)
            self.assertTrue(wait(lambda: b.others() and b.others()[0].trace.ms[-1] > end + 500))
            d = b.others()[0]
            self.assertGreater(d.run, 0)
            self.assertGreater(d.trace.s[-1][3], end / 50.0 + 5.0)  # (its samples went on past the line)
            still = d.trace.s[-1][3] + 0.0
            t2 = time.monotonic()
            while time.monotonic() - t2 < 2.0:                       # stopped there
                a.feed(frame(end, 0.0, z))
                b.feed(frame(0, 0, 0))
                time.sleep(0.02)
            self.assertTrue(wait(lambda: b.others() and b.others()[0].standing))
            self.assertIs(b.others()[0], d)                          # (the same run: played to its end, then held)
            self.assertGreaterEqual(d.trace.s[-1][3], still)
        finally:
            for x in (a, b):
                x.close()

    def test_one_stage_in_two_languages_is_one_room(self):
        """The game reports the stage in its own language: a driver in French ('Grèce Elatia inversé') and one in
        English ('Greece Elatia Reverse') at the same start line share a room; a stage starting elsewhere does not."""
        r = relay.Relay()
        en, fr, other = (relay.Conn(None, None) for _ in range(3))
        a = r.room_for(en, 'Greece Elatia Reverse', [1000, 2000])
        r.rooms[a] = {en}
        self.assertEqual(r.room_for(fr, 'Grèce Elatia inversé', [1020, 1990]), a)
        self.assertNotEqual(r.room_for(other, 'Grèce Elatia', [9000, 2000]), a)
        self.assertNotEqual(r.room_for(other, 'Grèce Elatia inversé', [1020, 1990], 'live:7'), a)   # (another tag)

    def test_every_language_one_room_by_the_servers_stage_names(self):
        """With the server's names for each stage (learned from its replays), a driver in Chinese, one in Japanese and
        one in English on one stage are in one room, wherever they wait (no start line needed: a spectator's too); a name
        all in Chinese is a room, not none."""
        r = relay.Relay()
        try:
            relay.set_stage_names({'希腊 埃拉蒂亚反向': 'Greece Elatia Reverse', 'ギリシャ Elatia Reverse': 'Greece Elatia Reverse'})
            en, zh, ja = (relay.Conn(None, None) for _ in range(3))
            a = r.room_for(en, 'Greece Elatia Reverse', [1000, 2000])
            r.rooms[a] = {en}
            self.assertEqual(r.room_for(zh, '希腊 埃拉蒂亚反向', None), a)
            self.assertEqual(r.room_for(ja, 'ギリシャ Elatia Reverse', [1010, 2000]), a)
            self.assertIsNotNone(r.room_for(relay.Conn(None, None), '希腊 未知', None))
        finally:
            relay.set_stage_names({})

    def test_senders_only_get_nothing(self):
        """A driver with ghost cars off (hello's watch false) gets nobody's samples or byes; the others get theirs."""
        r = relay.Relay()
        room = ('stage', 1)
        off, on = relay.Conn(None, None), relay.Conn(None, None)
        off.watch, off.pos, on.pos = False, [0.0, 0.0], [10.0, 0.0]
        r.rooms[room] = {off, on}
        got = {off.id: [], on.id: []}
        for c in (off, on):
            async def send_text(text, c=c):
                got[c.id].append(text)
            c.send_text = send_text

        async def run():
            r.nearest(room)
            await r.broadcast(room, 'from off', but=off, near=off)
            await r.broadcast(room, 'from on', but=on, near=on)
            await r.broadcast(room, 'bye')
        asyncio.run(run())
        self.assertEqual(got[on.id], ['from off', 'bye'])
        self.assertEqual(got[off.id], [])

    def test_far_drivers_once_a_second(self):
        """Many on a stage: a driver far from you (over relay.NEAR_M) comes one message in FAR_EVERY; one near you,
        every message (the relay's nearest, in full)."""
        r = relay.Relay()
        room = ('stage', 1)
        me, near, far = (relay.Conn(None, None) for _ in range(3))
        me.pos, near.pos, far.pos = [0.0, 0.0], [100.0, 0.0], [5000.0, 0.0]
        r.rooms[room] = {me, near, far}
        got = []

        async def send_text(text):
            got.append(text)
        me.send_text = send_text
        near.send_text = far.send_text = send_text

        async def run():
            r.nearest(room)
            self.assertEqual(me.near, {near.id})
            for c in (near, far):
                for _ in range(20):
                    await r.broadcast(room, 'from %d' % c.id, but=c, near=c)
                    c.sent += 1
        asyncio.run(run())
        self.assertEqual(sum(1 for t in got if t == 'from %d' % near.id), 20 + 2)        # all to me, 2 of 20 to far
        self.assertEqual(sum(1 for t in got if t == 'from %d' % far.id), 2 + 2)          # 2 of 20 to me and to near

    def _wired(self, r, n):
        cs = [relay.Conn(None, None) for _ in range(n)]
        got = {c.id: [] for c in cs}
        for c in cs:
            async def send_text(text, c=c):
                got[c.id].append(json.loads(text))
            c.send_text = send_text
        return cs, got

    def test_names_go_out_in_plain_letters(self):
        """Apps up to 0.3.2 write the others' names into the game's file as ASCII: one accent and all ghosts were gone
        (1 Jan 2027). The real name goes beside it, only when it differs."""
        for name, want in (('Jérôme', 'Jerome'), ('Łukasz', 'Lukasz'), ('Søren Ærø', 'Soren Aero'), ('Þór Straße', 'Thor Strasse'),
                           ('Zoë\u3000 ★  Ｂ', 'Zoe B'), ('ナナミ', 'Driver 1234'), ('ナナ-ミ!', 'Driver 1234'), ('^_^', '^_^')):
            self.assertEqual(relay.plain(name, '00001234'), want)
        self.assertEqual(relay.plain('ナナミ', ''), 'Driver')
        self.assertEqual(len(relay.plain('ß' * 32, '1')), 32)
        r = relay.Relay()
        (a, b, me), got = self._wired(r, 3)

        async def run():
            for c, name in ((a, 'Jérôme'), (b, 'Ana'), (me, 'Me')):
                await r.message(c, {'t': 'hello', 'name': name})
                await r.message(c, {'t': 'track', 'track': TRACK, 'at': [0, 0]})
            for c in (a, b):
                await r.message(c, {'t': 's', 'track': TRACK, 'at': [0, 0], 'run': 5, 's': [[100, 1, 2, 3, 0, 0, 0]]})
        asyncio.run(run())
        self.assertEqual([(m['name'], m.get('fullName')) for m in got[me.id] if m['t'] == 's'], [('Jerome', 'Jérôme'), ('Ana', None)])

    def test_watch_wants_the_event_s_drivers_from_any_room(self):
        """WATCH asks by Steam id ('want', 30 Nov 2026): a daily driver whose app put them in 'free' (or no room tag)
        reaches the TV in the daily's room, every message, and their bye; nobody else in the daily's room gets them."""
        r = relay.Relay()
        (drv, tv, other), got = self._wired(r, 3)

        async def run():
            for c in (drv, tv, other):
                await r.message(c, {'t': 'hello', 'name': 'n%d' % c.id})
            drv.sid = '765'
            await r.message(drv, {'t': 'track', 'track': 'Sweden West', 'at': [0, 0], 'room': 'free'})
            for c in (tv, other):
                await r.message(c, {'t': 'track', 'track': 'Sweden West', 'room': 'daily:2026-11-30-1'})
            self.assertNotEqual(drv.room, tv.room)
            await r.message(tv, {'t': 'want', 'sids': ['765', 7, '']})
            for k in range(25):
                await r.message(drv, {'t': 's', 'track': 'Sweden West', 'at': [0, 0], 'room': 'free', 'run': 5,
                                      's': [[1000 * (k + 1), 1, 2, 3, 0, 0, 0]]})
            await r.message(drv, {'t': 'leave'})
        asyncio.run(run())
        samples = [m for m in got[tv.id] if m['t'] == 's']
        self.assertEqual(len(samples), 25)
        self.assertEqual(samples[0]['sid'], '765')
        self.assertIn({'t': 'bye', 'id': drv.id}, got[tv.id])
        self.assertEqual([m for m in got[other.id] if m['t'] in ('s', 'bye')], [])

    def test_wanted_in_the_same_room_come_once_and_in_full(self):
        """A wanted driver in the watcher's own room: once each (not twice), and all of them however far from the
        watcher's car (not one in FAR_EVERY); want [] = back to the room's rules."""
        r = relay.Relay()
        (drv, tv), got = self._wired(r, 2)

        async def run():
            for c in (drv, tv):
                await r.message(c, {'t': 'hello', 'name': 'n%d' % c.id})
            drv.sid = '765'
            for c in (drv, tv):
                await r.message(c, {'t': 'track', 'track': 'Sweden West', 'at': [0, 0], 'room': 'daily:x'})
            tv.pos = [0.0, 0.0]
            await r.message(tv, {'t': 'want', 'sids': ['765']})
            for k in range(20):                  # (5 km away from the watcher's car: far)
                await r.message(drv, {'t': 's', 'track': 'Sweden West', 'at': [0, 0], 'room': 'daily:x', 'run': 5,
                                      's': [[1000 * (k + 1), 5000, 2, 0, 0, 0, 0]]})
            await r.message(tv, {'t': 'want', 'sids': []})
            for k in range(20):
                await r.message(drv, {'t': 's', 'track': 'Sweden West', 'at': [0, 0], 'room': 'daily:x', 'run': 5,
                                      's': [[30000 + 1000 * k, 5000, 2, 0, 0, 0, 0]]})
        asyncio.run(run())
        clocks = [m['s'][0][0] for m in got[tv.id] if m['t'] == 's']
        self.assertEqual(len([c for c in clocks if c < 30000]), 20)
        self.assertEqual(len([c for c in clocks if c >= 30000]), 2)      # (not wanted: far, one in FAR_EVERY)
        self.assertEqual(r.wanters, {})

    def test_link_asks_for_wanted_drivers_once(self):
        link = livelink.LiveLink.__new__(livelink.LiveLink)
        link.state, link._out = 'live', __import__('queue').Queue()
        link.set_want(['1', '2'])
        link.set_want({'2', '1'})
        link.set_want([])
        sent = []
        while not link._out.empty():
            sent.append(json.loads(link._out.get()))
        self.assertEqual(sent, [{'t': 'want', 'sids': ['1', '2']}, {'t': 'want', 'sids': []}])

    def test_want_asked_while_connecting_is_said_once_live(self):
        """30 Nov 2026: TV's move to the other daily made a new link; its want came while it was connecting, was dropped,
        and never said again (the same since): the relay had nobody watching by id for 5 minutes."""
        link = livelink.LiveLink.__new__(livelink.LiveLink)
        link.state, link._out = 'connecting', __import__('queue').Queue()
        link.set_want(['7'])
        link.set_want(['7'])
        self.assertTrue(link._out.empty())
        link.state = 'live'
        link.set_want(['7'])                     # (WATCH asks every frame: said now, once)
        link.set_want(['7'])
        self.assertEqual(json.loads(link._out.get_nowait()), {'t': 'want', 'sids': ['7']})
        self.assertTrue(link._out.empty())

    def test_sends_go_out_while_only_pings_come_in(self):
        """30 Nov 2026: the reader kept the socket's lock from ping to ping until a text message came; a link no room
        sent anything to (WATCH on a stage, its 'track' not out yet) never let the writer have it: deadlock."""
        loop = asyncio.new_event_loop()
        r = relay.Relay()
        ready, port = threading.Event(), []
        old_ping, relay.PING_S = relay.PING_S, 0.1

        def serve():
            asyncio.set_event_loop(loop)
            srv = loop.run_until_complete(asyncio.start_server(r.handle, '127.0.0.1', 0))
            port.append(srv.sockets[0].getsockname()[1])
            ready.set()
            loop.run_forever()
        threading.Thread(target=serve, daemon=True).start()
        ready.wait(5)
        link = livelink.LiveLink('ws://127.0.0.1:%d/live' % port[0], 'tv')
        try:
            self.assertTrue(wait(lambda: link.state == 'live'))
            time.sleep(1.0)                      # (pings only, ten of them: the reader waiting for text)
            link.set_want(['765'])
            self.assertTrue(wait(lambda: r.wanters.get('765'), 3), 'the want went out between the pings')
        finally:
            relay.PING_S = old_ping
            link.close()
            loop.call_soon_threadsafe(loop.stop)

    def test_want_comes_back_on_a_new_connection(self):
        """The relay restarted or the link was made again: the want is on the new connection without anyone asking."""
        loop = asyncio.new_event_loop()
        r = relay.Relay()
        ready = threading.Event()
        port = []

        def serve():
            asyncio.set_event_loop(loop)
            srv = loop.run_until_complete(asyncio.start_server(r.handle, '127.0.0.1', 0))
            port.append(srv.sockets[0].getsockname()[1])
            ready.set()
            loop.run_forever()
        threading.Thread(target=serve, daemon=True).start()
        ready.wait(5)
        link = livelink.LiveLink('ws://127.0.0.1:%d/live' % port[0], 'tv')
        link.set_want(['765'])                   # (most likely still connecting)
        try:
            self.assertTrue(wait(lambda: r.wanters.get('765')), 'asked once the link was live')
            for c in list(r.conns):
                loop.call_soon_threadsafe(c.w.close)
            self.assertTrue(wait(lambda: not r.wanters.get('765')))
            self.assertTrue(wait(lambda: r.wanters.get('765'), 15), 'asked again on the new connection')
        finally:
            link.close()
            loop.call_soon_threadsafe(loop.stop)

    def test_bad_messages_are_dropped(self):
        ws = livelink.WebSocket(self.url)
        try:
            self.assertIn('welcome', ws.recv())
            ws.send('not json')
            ws.send('{"t": "s", "track": "x", "s": [[1, 2]]}')             # before hello / a bad sample
            ws.send('{"t": "hello", "name": "%s"}' % ('N' * 200))
            ws.send('{"t": "s", "track": "x", "s": [[1, 2, 3]]}')
        finally:
            ws.close()


class CheckedNames(Relay):
    """The relay as it runs for everyone: only drivers with the server's ticket, under the ticket's name."""
    KEY = KEY
    ELSEWHERE = 'ACR_TEST_LIVE_CHECKED'     # (one with this KEY)

    def test_health(self):
        pass

    def test_bad_messages_are_dropped(self):
        pass

    def test_the_others_on_your_stage_and_nobody_else(self):
        pass

    def test_after_the_finish_the_car_rolls_on_then_stands(self):
        pass                                     # (the same with tickets: Relay's)

    def test_two_stages_of_the_same_name(self):
        pass

    def test_a_live_rally_has_a_room_of_its_own(self):
        pass

    def test_a_copilot_crew_s_voice_goes_to_its_partner_only(self):
        pass

    def test_ghost_cars_off_still_sends_and_hears_nobody(self):
        pass

    def test_tickets(self):
        t = time.time() * 1000
        self.assertEqual(relay.read_ticket(KEY, make_ticket('7656', 'Ana'))['n'], 'Ana')
        self.assertIsNone(relay.read_ticket(KEY, make_ticket('7656', 'Ana', exp_ms=t - 1)))         # out of date
        self.assertIsNone(relay.read_ticket(KEY, make_ticket('7656', 'Ana', key=bytes(32))))        # another key
        good = make_ticket('7656', 'Ana')
        forged = make_ticket('1111', 'Mallory', key=bytes(32)).split('.')[0] + '.' + good.split('.')[1]
        self.assertIsNone(relay.read_ticket(KEY, forged))                                           # changed
        for bad in ('', 'x', good + '.x', None):
            self.assertIsNone(relay.read_ticket(KEY, bad))

    def test_no_ticket_no_entry(self):
        ws = livelink.WebSocket(self.url)
        try:
            self.assertIn('welcome', ws.recv())
            ws.send('{"t": "hello", "name": "Somebody Else"}')
            self.assertIn('"ticket"', ws.recv())
            with self.assertRaises(ConnectionError):
                ws.recv()
        finally:
            ws.close()
        link = livelink.LiveLink(self.url, 'Nobody', ticket=lambda: None)              # not signed in to the app
        try:
            self.assertTrue(wait(lambda: link.state == 'signin'))
        finally:
            link.close()

    def test_the_tickets_name_and_one_connection_a_driver(self):
        tk = lambda sid, name: (lambda: {'ticket': make_ticket(sid, name), 'name': name, 'expires': time.time() * 1000 + 3600e3})
        a = livelink.LiveLink(self.url, 'I am Bob really', ticket=tk('76561198000000001', 'Alice'))
        b = livelink.LiveLink(self.url, 'Bob', ticket=tk('76561198000000002', 'Bob'))
        a2 = None
        try:
            self.assertTrue(wait(lambda: a.state == b.state == 'live'))
            b.feed(frame(0, 0, 0))
            time.sleep(0.3)
            for ms in range(1, 600, 20):
                a.feed(frame(ms, 0.0, ms / 50.0))
                time.sleep(0.02)
            self.assertTrue(wait(lambda: len(b.others()) == 1))
            d = b.others()[0]
            self.assertEqual((d.name, d.sid), ('Alice', '76561198000000001'))   # the ticket's name, not the one it said
            a2 = livelink.LiveLink(self.url, 'Alice', ticket=tk('76561198000000001', 'Alice'))   # Alice again
            self.assertTrue(wait(lambda: a2.state == 'live'))
            self.assertTrue(wait(lambda: a.state != 'live'))                      # her first connection is closed
        finally:
            for x in (a, b, a2):
                if x:
                    x.close()

class Lost(unittest.TestCase):
    """The connection to the relay lost for a moment (1 Jan 2027: every ghost car went at once, and came back 2 s later)."""
    RUN = [[ms, 0.0, 0.0, ms / 50.0, 0.0, 0.0, 0.0] for ms in range(0, 1001, 20)]
    POSE = [[0, 5.0, 0.0, 5.0, 0.0, 0.0, 0.0]]

    def link(self, **kw):
        with mock.patch.object(livelink.threading, 'Thread'):
            link = livelink.LiveLink('ws://relay.example/live', 'Me', **kw)
        link.state = 'live'
        return link

    @staticmethod
    def says(link, did, sid, run, s, **kw):
        link._got(dict({'t': 's', 'id': did, 'sid': sid, 'name': 'N' + sid, 'car': 'Skoda', 'run': run, 's': s}, **kw))

    def test_the_others_stay_while_the_link_comes_back(self):
        loop, r = asyncio.new_event_loop(), relay.Relay()
        ready, port = threading.Event(), []

        def serve():
            asyncio.set_event_loop(loop)
            srv = loop.run_until_complete(asyncio.start_server(r.handle, '127.0.0.1', 0))
            port.append(srv.sockets[0].getsockname()[1])
            ready.set()
            loop.run_forever()
        threading.Thread(target=serve, daemon=True).start()
        ready.wait(5)
        a, b = (livelink.LiveLink('ws://127.0.0.1:%d/live' % port[0], n) for n in ('Ana', 'Bob'))
        t0 = time.monotonic()

        def drive():
            a.feed(frame(int((time.monotonic() - t0) * 1000) + 1, 0.0, (time.monotonic() - t0) * 20))
            b.feed(frame(0, 0, 0))
            time.sleep(0.02)
        try:
            self.assertTrue(wait(lambda: a.state == b.state == 'live'))
            while time.monotonic() - t0 < 5 and not b.others():
                drive()
            d = b.others()[0]
            self.assertEqual((d.name, b.state), ('Ana', 'live'))
            for c in [c for c in r.conns if c.name == 'Bob']:
                loop.call_soon_threadsafe(c.w.close)
            self.assertTrue(wait(lambda: b.state != 'live'))
            lost, heard = time.monotonic(), len(d.trace.s)
            while time.monotonic() - lost < 4 and not (b.state == 'live' and len(d.trace.s) > heard):
                drive()
                self.assertEqual([x.id for x in b.others()], [d.id], 'the car never goes, and is never there twice')
            self.assertLess(time.monotonic() - lost, 2.0)                  # (back after about half a second, not two)
            self.assertIs(b.others()[0], d)                                # (the same car, its run going on)
        finally:
            for x in (a, b):
                x.close()
            loop.call_soon_threadsafe(loop.stop)

    def test_a_driving_car_five_seconds_a_standing_one_fifteen(self):
        link = self.link()
        self.says(link, 1, '71', 7, self.RUN)
        self.says(link, 2, '72', -7, self.POSE)                            # (at the start line: a word each 0.5 s, a far
        now = time.monotonic()                                             # one's only one in ten of them)
        there = lambda s: [d.id for d in link.others(now + s)]             # noqa: E731
        self.assertEqual([there(s) for s in (1, 4.9, 5.5, 14.5, 15.5)], [[1, 2], [1, 2], [2], [2], []])

    def test_the_crews_driver_heard_straight_goes_after_five_seconds(self):
        """(the direct link lost at the start line: they drive on under the relay's id, their co-driver not left behind)"""
        link = self.link()
        link.take_direct({'sid': '71', 'name': 'N71', 'car': 'Skoda', 'run': -7, 's': self.POSE})
        self.assertEqual([d.id for d in link.others(time.monotonic() + 4.9)], [-1])
        self.assertEqual(link.others(time.monotonic() + 5.5), [])

    def test_on_another_stage_the_last_ones_cars_are_not_kept(self):
        link = self.link()
        link.feed(frame(0, 0, 0))
        self.says(link, 2, '72', -7, self.POSE)
        link.feed(frame(0, 0, 0))
        self.assertEqual(len(link.others(time.monotonic() + 9)), 1)
        self.says(link, 2, '72', -7, self.POSE)
        time.sleep(0.05)                                                   # (Windows' clock goes on every 15 ms)
        link.feed(frame(0, 0, 0, track='Wales Afon Bidno'))
        self.assertEqual(len(link.others(time.monotonic() + 4)), 1)
        self.assertEqual(link.others(time.monotonic() + 6), [])

    def test_the_relay_started_again_numbers_them_anew_still_one_car_each(self):
        link = self.link()
        self.says(link, 1, '71', 7, self.RUN[:25])
        self.says(link, 2, '72', -7, self.POSE)
        d = link.others()[0]
        self.says(link, 901, '71', 7, self.RUN[25:])
        self.says(link, 902, '72', -7, self.POSE)
        self.assertEqual(sorted(x.id for x in link.others()), [901, 902])
        self.assertIs(link.drivers[901], d)
        self.assertEqual(len(d.trace.s), len(self.RUN))
        self.says(link, 901, '71', 8, self.RUN[:3])                        # (a new run: a new car, as ever)
        self.assertEqual(len(link.drivers[901].trace.s), 3)
        self.says(link, 903, '', 9, self.RUN)                              # (no Steam id, an old relay: never mixed up)
        self.says(link, 904, '', 9, self.RUN)
        self.assertEqual(sorted(link.drivers), [901, 902, 903, 904])

    def test_their_real_name_when_the_relay_sends_it_too(self):
        link = self.link()
        self.says(link, 1, '71', 7, self.RUN, name='Jerome', fullName='Jérôme')
        self.says(link, 2, '72', -7, self.POSE, name='Driver 0072', fullName='ナナミ')
        self.says(link, 3, '73', 7, self.RUN, name='Ana')
        self.assertEqual([d.name for d in link.others()], ['Jérôme', 'ナナミ', 'Ana'])

    # ---- the connection's own loop, with a relay that isn't there
    def loop_waits(self, link, turns):
        """_run_loop with its waits written down, not waited; turns: what each connection does (a function, or an exception)
        -> [seconds]."""
        slept, clock = [], [1000.0]
        self.tried = 0

        def connect(_url, *_a):
            turn = turns[min(self.tried, len(turns) - 1)]
            self.tried += 1
            if isinstance(turn, Exception):
                raise turn
            return turn

        def sleep(s):
            slept.append(round(s, 2))
            clock[0] += s
            if len(slept) >= len(turns):
                link.on = False
        with mock.patch.object(livelink, 'WebSocket', connect), mock.patch.object(livelink.threading, 'Thread'), \
                mock.patch.object(livelink, 'time', mock.Mock(sleep=sleep, monotonic=lambda: clock[0], time=time.time)), \
                mock.patch.object(livelink.random, 'uniform', lambda a, b: 1.0):
            self.clock = clock
            link._run_loop()
        return slept

    def socket(self, holds_s=0.0, says=()):
        says = list(says)

        def recv():
            if says:
                return json.dumps(says.pop(0))
            self.clock[0] += holds_s
            raise ConnectionError('closed')
        return mock.Mock(ready=lambda _t: True, recv=recv)

    def test_tried_again_after_half_a_second_then_less_and_less_often(self):
        no = ConnectionError('refused')
        self.assertEqual(self.loop_waits(self.link(), [no] * 7), [0.5, 2, 5, 10, 30, 30, 30])
        # (one that held: from half a second again; one that fell at once: not)
        self.assertEqual(self.loop_waits(self.link(), [no, no, self.socket(60), no, self.socket(1), no]), [0.5, 2, 0.5, 2, 5, 10])
        lo, hi = livelink.JITTER
        self.assertTrue(lo < 1 < hi)                                        # (not every app in the same moment)

    def test_refused_over_and_over_it_asks_less_and_less(self):
        """1 Jan 2027: over a thousand connections from one place, one every 2.25 s, each refused for its ticket."""
        n = [0]

        def ticket():
            n[0] += 1
            return {'ticket': 'bad%d' % n[0], 'name': 'Me', 'expires': time.time() * 1000 + 6 * 3600e3}
        refuse = lambda: self.socket(says=[{'t': 'error', 'e': 'ticket'}])      # noqa: E731
        self.assertEqual(self.loop_waits(self.link(ticket=ticket), [refuse() for _i in range(5)]), [0.5, 2, 5, 10, 30])
        self.assertEqual(n[0], 5)                                           # (a fresh ticket each time)

    def test_signed_out_the_relay_is_left_alone(self):
        link = self.link(ticket=lambda: None)
        waits = self.loop_waits(link, [self.socket(says=[{'t': 'error', 'e': 'ticket'}])] + [ConnectionError('x')] * 4)
        self.assertEqual((self.tried, waits[1:], link.state), (1, [livelink.SIGNIN_S] * 4, 'signin'))

    def test_a_ticket_still_good_is_kept_when_the_server_gives_no_new_one(self):
        from acr_daily.api import ApiError

        def busy():
            raise ApiError('busy', 503)
        soon = lambda minutes: {'ticket': 'old', 'name': 'Me', 'expires': (time.time() + minutes * 60) * 1000}   # noqa: E731
        link = self.link(ticket=busy)
        link._ticket = soon(29)
        self.assertTrue(link._get_ticket())
        self.assertEqual(link._hello()['ticket'], 'old')
        link._ticket = soon(0.5)                                            # (about to run out: no use any more)
        self.assertFalse(link._get_ticket())
        self.assertIsNone(link._ticket)
        link._needs_ticket = True                                           # (this relay wants one: not asked without)
        self.loop_waits(link, [self.socket()])
        self.assertEqual((self.tried, link.state), (0, 'offline'))


class FinishTime(unittest.TestCase):
    """The time held at the finish (the user, 26 Nov 2026: "the times are still running even if the car already
    finished"): past the line the samples' clock is made up (the car rolling on), the dash's says where it stopped."""

    def test_the_sender_s_dash_keeps_the_stopped_clock_while_the_car_rolls_on(self):
        ll = livelink.LiveLink('ws://127.0.0.1:1/none', 'Me')
        ll.on = False
        out = []
        ll._put = out.append
        ll.state = 'live'
        t0 = time.monotonic()
        while time.monotonic() - t0 < 0.6:                       # (driving: the clock runs)
            ms = int((time.monotonic() - t0) * 1000) + 1
            ll.feed(frame(ms, 0.0, ms / 50.0))
            time.sleep(0.01)
        stop = ll._last_clock
        t1 = time.monotonic()
        while time.monotonic() - t1 < 1.6:                       # (past the line: the clock stopped, the car rolling on)
            ll.feed(frame(stop, 0.0, stop / 50.0 + (time.monotonic() - t1) * 15))
            time.sleep(0.01)
        late = [m for m in out if m.get('t') == 's' and m['s'][-1][0] > stop + 500]
        self.assertTrue(late, 'samples on a made-up clock past the finish (the car seen rolling on)')
        self.assertTrue(all(m['d'][0] == stop for m in late), [m['d'][0] for m in late])

    def test_those_watching_hold_the_time_at_the_finish(self):
        d = livelink.LiveDriver(1, 'A', 'Car', 1)
        now = time.monotonic()
        d.add([[k * 20, 0, 0, k, 0, 0, 0] for k in range(1, 251)], now)       # (to 5.0 s on the samples' clock)
        d.add_dash([4000, 80, 3, 5000, 1, 0, 0])                                # (the stage clock stopped at 4.0 s)
        self.assertEqual(d.fin_ms, 4000)
        self.assertEqual(d.shown_clock(4800), 4000)
        self.assertEqual(d.shown_clock(3500), 3500)
        self.assertGreater(d.clock_now(now + 10), 4000, 'the car\'s own playback goes on past the line')
        e = livelink.LiveDriver(2, 'B', 'Car', 1)
        e.add([[k * 20, 0, 0, k, 0, 0, 0] for k in range(1, 51)], now)
        e.add_dash([1000, 80, 3, 5000, 1, 0, 0])                                # (an ordinary dash: no finish)
        self.assertIsNone(e.fin_ms)

class ParkedAfterTheFinish(unittest.TestCase):
    """Ten cars parked at the stop control: "next drivers cant even see where to park" (the user, 25 Dec 2026)."""

    def setUp(self):
        self.now, self.sent = 1000.0, []
        self.a = livelink.LiveLink.__new__(livelink.LiveLink)
        for k, v in dict(state='live', name='A', car='', room=None, root=None, watch=True, _at_track=None, _at=None, _track=None,
                         _run=None, _last_clock=-1, _joined=None, _was_on_stage=False, _batch=[], _wait_id=None, _last_send=0.0,
                         _last_sample=-1, _clock_wall=0.0, _roll=None, spectating=False,
                         _ticket=None).items():
            setattr(self.a, k, v)
        self.a._put = self.sent.append
        self.b = livelink.LiveLink.__new__(livelink.LiveLink)
        self.b.drivers, self.b.watch, self.b._lock = {}, True, threading.Lock()
        for p in (mock.patch.object(livelink.time, 'monotonic', lambda: self.now),
                  mock.patch.object(livelink.time, 'time', lambda: 5e8 + self.now)):
            p.start()
            self.addCleanup(p.stop)

    def go(self, seconds, clock, z, speed=0.0, running=False, old=False):
        """The car for so long: the clock running or stopped, the car at `speed` m/s. -> (clock, z) at the end; what is
        sent goes to the other one's app as the relay passes it on (old: from an app that never says the run is over)."""
        for _ in range(int(seconds / 0.025)):
            self.now += 0.025
            clock += 25 if running else 0
            z += speed * 0.025
            self.a.feed(frame(clock, 0.0, z))
            for m in self.sent:
                if m.get('t') == 's':
                    m = json.loads(json.dumps(m))
                    if old and m['run'] < 0:
                        m.pop('d', None)
                    self.assertTrue('d' not in m or relay.good_dash(m['d']), 'the relay passes it on')
                    self.b._got(dict(m, id=7, sid='7', name='A'))
            del self.sent[:]
        return clock, z

    def shown(self):
        return [d for d in self.b.others() if not d.parked(self.now)]

    def finish(self, old=False):
        c, z = self.go(3, 0, 0.0, 20.0, True, old)
        return self.go(2, c, z, 10.0, old=old)                        # (over the line, the clock stopped, rolling on)

    def test_gone_a_few_seconds_after_stopping_kept_for_those_who_watch(self):
        for old in (False, True):
            with self.subTest(old=old):
                self.setUp()
                c, z = self.finish(old)
                self.assertEqual(len(self.shown()), 1, 'rolling to the stop control')
                self.go(3, c, z, old=old)
                self.assertEqual(len(self.shown()), 1)
                self.go(4, c, z, old=old)
                self.assertEqual(self.shown(), [])
                self.assertEqual(len(self.b.others()), 1, 'WATCH / TV: still there for its official time')
                self.go(3, c, z, 5.0, old=old)
                self.assertEqual(len(self.shown()), 1, 'driving on: seen again')

    def test_gone_at_once_with_the_results_screen(self):
        c, z = self.finish()
        self.a.results_at = 5e8 + self.now - 500                      # (an earlier stage's)
        self.go(1.5, c, z)
        self.assertEqual(len(self.shown()), 1)
        self.a.results_at = int(5e8 + self.now)
        self.go(1, c, z)
        self.assertEqual(self.shown(), [])

    def test_the_next_driver_never_sees_those_already_parked(self):
        c, z = self.finish()
        self.go(8, c, z)
        self.b.drivers.clear()                                         # (someone who comes onto the stage only now)
        self.go(2, c, z)
        self.assertEqual((len(self.b.others()), self.shown()), (1, []))

    def test_a_paused_game_or_a_car_stopped_on_the_stage_stays(self):
        c, z = self.go(3, 0, 0.0, 20.0, True)
        c, z = self.go(60, c, z)                                       # (paused)
        self.assertEqual(len(self.shown()), 1)
        c, z = self.go(60, c, z, running=True)                         # (broken down: the clock runs)
        self.assertEqual(len(self.shown()), 1)
        self.b.drivers.clear()
        self.a._run = None
        self.go(20, 0, 0.0)                                            # (waiting at the start line)
        self.assertEqual(len(self.shown()), 1)

    def test_not_sent_for_ten_minutes_any_more(self):
        c, z = self.finish()
        self.go(80, c, z)
        self.assertEqual(len(self.b.others()), 1)
        self.go(30, c, z)
        self.assertEqual(self.b.others(), [], 'gone for older apps too')

    def test_at_the_start_line_again_a_new_car(self):
        c, z = self.finish()
        self.go(8, c, z)
        self.go(2, 0, 0.0)                                             # (the stage again, waiting at its start)
        self.assertEqual([(d.standing, d.pose(self.now)[2]) for d in self.shown()], [(True, 0.0)])


class BeforeTheStart(unittest.TestCase):
    """From the Service Park to the start line (the user, 26 Nov 2026: "very very laggy" there, better after the start):
    a car moving before the start is sent as on a run, still marked as not started; one standing, its pose now and then."""

    def link(self):
        ll = livelink.LiveLink('ws://127.0.0.1:1/none', 'Me')
        ll.on = False
        out = []
        ll._put = out.append
        ll.state = 'live'
        return ll, out

    def test_moving_before_the_start_goes_as_a_run_standing_as_a_pose(self):
        ll, out = self.link()
        t0 = time.monotonic()
        while time.monotonic() - t0 < 0.8:                       # (driving to the start line: the clock at 0)
            f = frame(0, 0.0, (time.monotonic() - t0) * 15)
            f.speed = 54.0
            ll.feed(f)
            time.sleep(0.01)
        moving = [m for m in out if m.get('t') == 's']
        self.assertGreaterEqual(len(moving), 5, 'batches ten a second, not a pose every half second')
        self.assertTrue(all(m['run'] < 0 for m in moving), 'not started: the standing run')
        clocks = [s[0] for m in moving for s in m['s']]
        self.assertEqual(clocks, sorted(clocks))
        self.assertGreater(len(clocks), 25, 'a sample every 20 ms')
        self.assertTrue(all(m['d'][0] == m['s'][-1][0] for m in moving))
        out.clear()
        t1 = time.monotonic()
        while time.monotonic() - t1 < 1.2:                       # (stopped on the line)
            f = frame(0, 0.0, 12.0)
            f.speed = 0.0
            ll.feed(f)
            time.sleep(0.01)
        standing = [m for m in out if m.get('t') == 's']
        self.assertLessEqual(len(standing), 3, 'standing: a pose every half second')
        self.assertTrue(all(len(m['s']) == 1 and m['s'][0][0] == 0 for m in standing))

    def test_watchers_play_it_as_a_run_with_the_time_at_zero(self):
        ll, _out = self.link()
        ll.watch = True
        now = time.monotonic()
        ll._got({'t': 's', 'id': 5, 'name': 'A', 'run': -77, 's': [[0, 1, 2, 3, 0, 0, 0]]})          # (standing)
        d = ll.drivers[5]
        self.assertTrue(d.standing and not d.pre)
        ll._got({'t': 's', 'id': 5, 'name': 'A', 'run': -77, 's': [[k * 20, k * 0.3, 2, 3, 0, 0, 0] for k in range(1, 11)],
                 'd': [200, 54, 3, 4000, 1, 0, 0]})
        self.assertTrue(d.pre and d.standing)
        self.assertEqual(len(d.trace.ms), 10, 'a run of samples (the standing pose dropped)')
        self.assertIsNone(d.fin_ms)
        self.assertEqual(d.shown_clock(5000), 0, 'not started: no time')
        ll._got({'t': 's', 'id': 5, 'name': 'A', 'run': -77, 's': [[k * 20, k * 0.3, 2, 3, 0, 0, 0] for k in range(11, 21)],
                 'd': [400, 54, 3, 4000, 1, 0, 0]})
        self.assertEqual(len(d.trace.ms), 20)
        p0 = d.pose(now + 1.0)
        self.assertIsNotNone(p0)
        ll._got({'t': 's', 'id': 5, 'name': 'A', 'run': -77, 's': [[0, 6.0, 2, 3, 0, 0, 0]]})          # (stopped)
        self.assertFalse(d.pre)
        self.assertEqual(d.trace.ms, [0])
        ll._got({'t': 's', 'id': 5, 'name': 'A', 'run': 1795, 's': [[20, 6.1, 2, 3, 0, 0, 0]]})       # (the start)
        self.assertFalse(ll.drivers[5].standing)


if __name__ == '__main__':
    unittest.main()
