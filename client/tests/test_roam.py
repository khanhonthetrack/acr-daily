"""FREE ROAM in the school (roam.py, catmouse.py, roamtalk.py, ig_roam.py; the user, 17 Dec 2026): the day's tasks,
the school's roads read from its mod, a speed trap, a timed lap, a drift zone, airtime, a teleport that stops a run,
CAT AND MOUSE from the circle to the catch, the proximity chat's reach, the voice's fall-off, the overlay and the page."""
import math
import os
import sys
import tempfile
import unittest
from types import SimpleNamespace as NS
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from acr_daily import catmouse, ig_practice, ig_roam, ingamekit, roam, roamtalk, school, settings  # noqa: E402
from acr_daily.telemetry import Frame  # noqa: E402

TRACK = 'Hokkaido Japan Rally School (Fre'


def square(n=100, side=400.0):
    """A square loop, side m, n points a side, counter-clockwise, starting mid-side at (0, side / 2) going +z (a real
    loop's start line is on a straight)."""
    pts = []
    corners = [(0, 0), (0, side), (-side, side), (-side, 0)]
    for k in range(4):
        (x0, z0), (x1, z1) = corners[k], corners[(k + 1) % 4]
        for i in range(n):
            f = i / n
            pts.append((x0 + (x1 - x0) * f, z0 + (z1 - z0) * f, 400.0))
    pts = pts[n // 2:] + pts[:n // 2]
    pts.append(pts[0])
    return roam.Road('tarmac loop', pts, True)


def straight(length=1500.0):
    return roam.Road('connector', [(0.0, -1000.0 + i * 4.0, 350.0) for i in range(int(length / 4) + 1)], False)


def frame(t, x, z, speed, heading=0.0, air=False, track=TRACK):
    return Frame(t, 0, 1000, x, z, speed, 'Peugeot 208 Rally4', track, heading=heading, airborne=air)


def app(sid='1', name='Ann'):
    a = NS(s={'steamId': sid, 'name': name, 'school': {}}, watch=None, last_frame=None, api=None, ghostcars=None)
    a._school_lessons = NS(look=lambda: None)
    return a


def heading_for(dx, dz):
    """The telemetry's heading of a car pointing along (dx, dz): forward = (-sin h, cos h)."""
    return math.atan2(-dx, dz)


class Base(unittest.TestCase):
    def setUp(self):
        p = mock.patch.object(settings, 'DIR', tempfile.mkdtemp())
        p.start()
        self.addCleanup(p.stop)

    def roam(self, a=None, roads=None):
        roads = roads if roads is not None else {'tarmac loop': square(), 'connector': straight()}
        r = roam.Roam(a or app(), roads=roads, spawns={'tarmac_plaza': (5000.0, 5000.0)})
        return r

    def drive(self, r, pts, speed=100.0, t0=0.0, dt=0.05, heading=None, air=None):
        """Feed frames along pts (x, z), each dt apart; heading follows the path unless given."""
        t = t0
        for i, (x, z) in enumerate(pts):
            if heading is not None:
                h = heading
            elif i + 1 < len(pts):
                h = heading_for(pts[i + 1][0] - x, pts[i + 1][1] - z)
            r.app.last_frame = f = frame(t, x, z, speed, h, air(i) if air else False)
            r.feed(f, now=t)
            t += dt
        return t


def line(a, b, step):
    n = max(1, int(math.dist(a, b) / step))
    return [(a[0] + (b[0] - a[0]) * i / n, a[1] + (b[1] - a[1]) * i / n) for i in range(n + 1)]


class Tasks(unittest.TestCase):
    def test_three_of_different_kinds_the_same_for_everyone(self):
        for day in ('2026-12-17', '2026-12-18', '2027-01-01'):
            t = roam.daily_tasks(day)
            self.assertEqual(len(t), 3)
            self.assertEqual(len({x['kind'] for x in t}), 3)
            self.assertEqual(t, roam.daily_tasks(day))
        self.assertNotEqual(roam.daily_tasks('2026-12-17'), roam.daily_tasks('2026-12-18'))


class Map(unittest.TestCase):
    def test_the_schools_lua_read(self):
        lua = ('return {\n    { name = "snow loop", len = 2001.0, step = 4.0, loop = true, pts = { %s } },\n}' %
               ', '.join('%d, %d, 59000' % (-90000 + i * 400, 157000) for i in range(30)))
        roads = roam.parse_lua_roads(lua)
        self.assertEqual(list(roads), ['snow loop'])
        r = roads['snow loop']
        self.assertTrue(r.loop)
        self.assertEqual((r.x[0], r.z[0], r.h[0]), (-900.0, 1570.0, 590.0), 'map cm -> telemetry m (x, map y as z)')
        self.assertAlmostEqual(r.length, 29 * 4.0)
        # the school's 0.9.3 (a field between loop and pts) and 0.9.4 (more fields after pts): the same roads
        pts = ', '.join('%d, %d, 59000' % (-90000 + i * 400, 157000) for i in range(30))
        for lua in ('{ name = "snow loop", len = 2001.0, step = 4.0, loop = true, surf = { 0, "snow" }, pts = { %s } },' % pts,
                    '{ name = "snow loop", len = 2001.0, step = 4.0, loop = true, pts = { %s\n}, w = { 5.0, 5.0\n}, '
                    'surf = { 0, "tarmac", 1141.0, "gravel" } },\n{ name = "c", loop = false, pts = { %s } },' % (pts, pts)):
            roads = roam.parse_lua_roads(lua)
            self.assertTrue(roads['snow loop'].loop, lua[:80])
            self.assertEqual(roads['snow loop'].x[0], -900.0)
        self.assertFalse(roads['c'].loop)
        sp = roam.parse_lua_spawns('{ name = "gravel_plaza", label = "G", surface = "Gravel", x = -36256, y = 86846, z = 48395, yaw = 257.0 },')
        self.assertEqual(sp, {'gravel_plaza': (-362.56, 868.46, 483.95)})

    def test_way_words(self):
        self.assertEqual(roam.way_word(0.0, 0, 0, (0, 100)), 'AHEAD')
        self.assertEqual(roam.way_word(0.0, 0, 0, (0, -100)), 'BEHIND')
        self.assertEqual(roam.way_word(0.0, 0, 0, (100, 0)), 'LEFT', 'telemetry.py: left of a car going +z is +x')
        self.assertEqual(roam.way_word(0.0, 0, 0, (-100, 0)), 'RIGHT')

    def test_slip(self):
        self.assertLess(roam.slip_deg(heading_for(0, 1), 0, 1), 0.01)
        self.assertAlmostEqual(roam.slip_deg(heading_for(1, 1), 0, 1), 45, places=3)


class Activities(Base):
    def test_speed_trap_best_and_result(self):
        r = self.roam()
        self.drive(r, line((0, 0), (0, 60), 4) , speed=50)          # (connector at 1030 m = z 30: crossed at 50)
        self.assertEqual(r.best('trap-connector'), 50)
        self.assertEqual(r.recent(r.prev[0])['words'], 'PINE STRAIGHT')
        self.drive(r, line((0, 60), (0, 0), 4), speed=80, t0=20)   # (the other way counts too)
        self.assertEqual(r.best('trap-connector'), 80)
        self.assertIn('NEW BEST', r.recent(r.prev[0])['sub'])
        self.assertEqual(r.day()['trap'], 80)

    def test_a_flying_lap_timed_and_a_second_one_started(self):
        r = self.roam(roads={'tarmac loop': square()})
        side = 400.0
        loop = line((0, 180), (0, side), 2) + line((0, side), (-side, side), 2) + line((-side, side), (-side, 0), 2) + \
            line((-side, 0), (0, 0), 2) + line((0, 0), (0, 330), 2)
        self.drive(r, loop, dt=0.05)
        self.assertIsNotNone(r.best('lap-tarmac'))
        # 1600 m in points 2 m apart, 0.05 s each: 40 s
        self.assertAlmostEqual(r.best('lap-tarmac') / 1000.0, 40.0, delta=0.3)
        self.assertIsNotNone(r.run, 'the next flying lap already going')
        self.assertEqual(r.day()['lap'], 1)

    def test_a_shortcut_is_not_a_lap(self):
        r = self.roam(roads={'tarmac loop': square()})
        self.drive(r, line((0, 180), (0, 380), 2) + line((0, 380), (0, 180), 2) + line((0, 180), (0, 260), 2))   # (out, back, out)
        self.assertIsNone(r.best('lap-tarmac'))

    def test_a_teleport_stops_a_run(self):
        r = self.roam(roads={'tarmac loop': square()})
        self.drive(r, line((0, 180), (0, 300), 2))
        self.assertIsNotNone(r.run)
        self.drive(r, [(-400, 200), (-400, 202)], t0=100)
        self.assertIsNone(r.run)

    def test_drift_zone_points_only_sideways(self):
        # (6400 m from (0, 800) going +z: the zone, 1051..1351 m along, on the top side, x -251..-551, going -x)
        r = self.roam(roads={'tarmac loop': square(n=400, side=1600.0)})
        pts = line((-200, 1600), (-600, 1600), 2)
        self.drive(r, pts, speed=60, heading=heading_for(-1, 1))          # (45 deg off the road all the way)
        self.assertGreater(r.best('drift-tarmac'), 1000)
        self.assertGreater(r.day()['drift'], 5)
        with mock.patch.object(settings, 'DIR', tempfile.mkdtemp()):         # (a driver of their own)
            r2 = self.roam(roads={'tarmac loop': square(n=400, side=1600.0)})
            self.drive(r2, pts, speed=60)                                    # (straight: no points)
            self.assertEqual(r2.recent(r2.prev[0])['sub'], '0 pts')

    def test_airtime(self):
        r = self.roam()
        self.drive(r, line((5000, 5000), (5000, 5100), 2), air=lambda i: 5 <= i < 30)   # (25 frames: 1.25 s)
        self.assertAlmostEqual(r.best('airtime'), 1250, delta=60)

    def test_daily_task_done(self):
        r = self.roam()
        with mock.patch.object(roam, 'daily_tasks', return_value=[{'id': 'speed-130', 'kind': 'speed', 'need': 130, 'words': 'Reach 130 km/h'},
                                                                  {'id': 'visit-3', 'kind': 'visit', 'need': 3, 'words': 'Visit'},
                                                                  {'id': 'air-1', 'kind': 'air', 'need': 1, 'words': 'Fly'}]):
            self.drive(r, line((5000, 4000), (5000, 4100), 4), speed=140)
            self.assertEqual([t['done'] for t in r.tasks()], [True, False, False])
            # (a note at the right a moment, not the middle's banner: the user, 17 Dec 2026)
            self.assertEqual([x['words'] for x in r.toasts_now(r.prev[0])], ['Reach 130 km/h'])
            self.assertEqual(r.toasts_now(r.prev[0] + roam.EVENT_S + 1), [])

    def test_school_daily_in_free_drive(self):
        """SCHOOL DAILY (the user, 17 Dec 2026: "treat it as time attack but for 24 hours only", "i like when people do
        the daily inside free roam"): today's timed run in today's car goes on the day's board; in another car, said so
        and not sent; another run: its own result as ever."""
        side = 400.0
        loop = line((0, 180), (0, side), 2) + line((0, side), (-side, side), 2) + line((-side, side), (-side, 0), 2) + \
            line((-side, 0), (0, 0), 2) + line((0, 0), (0, 330), 2)
        day = {'day': '2026-12-17', 'board': 'daily-20261217', 'run': 'lap-tarmac', 'name': 'TARMAC LOOP',
               'car': 'Peugeot208Rally4', 'car_name': 'Peugeot 208 Rally4', 'weather': 'fog', 'weather_name': 'FOG',
               'time': 600, 'when': 'FOG · 10:00'}
        for car_key, run, set_, sent in (('Peugeot208Rally4', 'lap-tarmac', ('fog', 600), True),
                                         ('AlpineA110', 'lap-tarmac', ('fog', 600), False),
                                         ('Peugeot208Rally4', 'climb', ('fog', 600), False),
                                         ('Peugeot208Rally4', 'lap-tarmac', ('clear', 600), 'conditions'),
                                         ('Peugeot208Rally4', 'lap-tarmac', ('fog', 720), 'conditions'),
                                         ('Peugeot208Rally4', 'lap-tarmac', (None, None), 'conditions')):
            settings.DIR = tempfile.mkdtemp()            # (each its own roam.json; the patch in setUp puts it back)
            r = self.roam(roads={'tarmac loop': square()})
            r._send_daily = mock.Mock()
            with mock.patch.object(roam, 'daily_stage', return_value=dict(day, car=car_key, run=run)), \
                    mock.patch.object(school, 'conditions', return_value=set_):
                self.drive(r, loop, dt=0.05)
                ev = r.event
                if run != 'lap-tarmac':
                    self.assertEqual(ev['words'], 'TARMAC LOOP', "not today's run: its own result")
                    r._send_daily.assert_not_called()
                    continue
                self.assertEqual((ev['words'], ev['board']), ('SCHOOL DAILY', 'daily'))
                if sent == 'conditions':                 # (the day's weather and time only: the user, 18 Dec 2026)
                    r._send_daily.assert_not_called()
                    self.assertIn("not in today's weather and time: FOG · 10:00", ev['sub'])
                    self.assertIsNone(r.daily()['mine'])
                elif sent:
                    r._send_daily.assert_called_once()
                    self.assertEqual(r._send_daily.call_args[0][0]['board'], 'daily-20261217')
                    self.assertAlmostEqual(r.daily()['mine'] / 1000.0, 40.0, delta=0.3)
                else:
                    r._send_daily.assert_not_called()
                    self.assertIn("not in today's car", ev['sub'])
                    self.assertIsNone(r.daily()['mine'])
            self.assertIsNotNone(r.best('lap-tarmac'), "the run's own best kept all the same")
    def test_school_daily_says_what_became_of_it(self):
        """The user, 17 Dec 2026: "there should be a notification that daily has been submitted/updated and current
        position": the server's answer said with my place."""
        import threading as th
        r = self.roam()
        ds = r.daily()
        said = []
        r._say = lambda words, sub, good, now, board=None, n_stars=None: said.append((words, sub, good))
        r.app.s['token'] = 't'
        for answer, first, want in (({'ok': True, 'best': True, 'rank': 3, 'of': 7, 'mine': 130000}, True,
                                     ('SCHOOL DAILY  ·  SUBMITTED', 'P3 OF 7', True)),
                                    ({'ok': True, 'best': True, 'rank': 2, 'of': 7, 'mine': 129000}, False,
                                     ('SCHOOL DAILY  ·  UPDATED', 'P2 OF 7', True)),
                                    ({'ok': True, 'best': False, 'rank': 2, 'of': 7, 'mine': 129000}, False,
                                     ('SCHOOL DAILY  ·  NOT FASTER', 'still P2 OF 7  ·  BEST 2:09.0', False))):
            r.app.api = NS(roam_score=lambda b, v, car='', a=answer, **kw: a)
            said.clear()
            with mock.patch.object(th, 'Thread', side_effect=lambda target, **k: NS(start=target)):
                r._send_daily(ds, 130000, first)
            self.assertEqual(said, [want])
        r.app.s['token'] = None
        said.clear()
        r._send_daily(ds, 130000, True)
        self.assertIn('sign in', said[0][1])
    def test_school_daily_in_any_weather_from_19_dec(self):
        """The user, 18 Dec 2026: "School daily should count for any time and weather condition, but in the leaderboard
        it should give this info": from 19 Dec the day sets none; the time goes with the weather and time it was in."""
        from acr_daily import roam as roam_mod, roamart, school
        old, new = roam_mod.daily_stage('2026-12-18'), roam_mod.daily_stage('2026-12-19')
        self.assertTrue(old['weather'] and old['when'])
        self.assertEqual((new['weather'], new['time'], new['when']), (None, None, ''))
        self.assertEqual(new['car'], roam_mod.daily_stage('2026-12-19')['car'], 'the run and the car as before')
        import threading as th
        r = self.roam()
        sent = []
        r.app.s['token'] = 't'
        r.app.api = NS(roam_score=lambda b, v, car='', **kw: sent.append((b, v, kw)) or {'ok': True, 'best': True,
                                                                                         'rank': 1, 'of': 1, 'mine': v})
        r.app.last_frame = NS(car=new['car_name'])
        r._say = lambda *a, **k: None
        r._save = lambda: None
        run = next(x for x in roam_mod.RUNS + (roam_mod.OLD_CLIMB,) if x['id'] == new['run'])
        with mock.patch.object(roam_mod, 'today', return_value='2026-12-19'), \
                mock.patch.object(school, 'conditions', return_value=('rain', 1050)), \
                mock.patch.object(th, 'Thread', side_effect=lambda target, **k: NS(start=target)):
            self.assertTrue(r._daily(run, 130000, 0.0))
        self.assertEqual(sent, [(new['board'], 130000, {'weather': 'rain', 'tod': 1050})])
        self.assertTrue(all(roamart.weather_path(w) for w in ('clear', 'overcast', 'drizzle', 'rain', 'fog')))
        self.assertIsNone(roamart.weather_path('snowstorm'))

    def test_credits_for_the_daily_and_the_tasks(self):
        """The user, 18 Dec 2026: "+40 credits" for a time on SCHOOL DAILY's board, "+20 for each of small daily task"."""
        import threading as th
        r = self.roam()
        r.app.s['token'] = 't'
        r.app.api = NS(roam_task=mock.Mock(return_value={'ok': True, 'paid': 20}),
                       roam_score=lambda b, v, car='', **kw: {'ok': True, 'best': True, 'rank': 1, 'of': 2, 'mine': v, 'paid': 40})
        said = []
        r._say = lambda words, sub, good, now, board=None, n_stars=None: said.append(sub)
        toast = {'words': 'Reach 130 km/h', 'at': 0}
        with mock.patch.object(th, 'Thread', side_effect=lambda target, **k: NS(start=target)):
            r._send_task('2026-12-18', 'speed-130', toast)
            r._send_daily(r.daily(), 130000, True)
        r.app.api.roam_task.assert_called_once_with('2026-12-18', 'speed-130')
        self.assertEqual(toast['paid'], 20)
        self.assertIn('+40 CREDITS', said[-1])
        node = ig_roam._toast(toast['words'], toast['paid'])
        self.assertIn('+20', str(node))
        self.assertEqual(roam.DAILY_CREDITS + 3 * roam.TASK_CREDITS, 100)

    def test_daily_stage_and_cars(self):
        a, b = roam.daily_stage('2026-12-17'), roam.daily_stage('2026-12-18')
        self.assertEqual(a, roam.daily_stage('2026-12-17'), 'the same for everyone')
        self.assertIn(a['run'], [r for r, _n in roam.OLD_DAILY_RUNS])
        self.assertIn(a['weather'], [w for w, _n in roam.DAILY_WEATHERS])
        self.assertIn(a['time'], roam.DAILY_TIMES)
        self.assertTrue(all(t % 30 == 0 for t in roam.DAILY_TIMES), "the school's WEATHER & TIME steps: 30 min")
        self.assertEqual(roam.daily_stage('2026-12-18')['when'], 'FOG · 10:00')
        self.assertTrue(a['board'] == 'daily-20261217' and b['board'] == 'daily-20261218')
        days = {roam.daily_stage('2026-12-%02d' % d)['run'] for d in range(1, 22)}
        self.assertEqual(days, {r for r, _n in roam.OLD_DAILY_RUNS}, 'every run comes round (as the apps before pick)')
        later = {roam.daily_stage('2027-01-%02d' % d)['run'] for d in range(1, 29)}
        self.assertEqual(later, {r for r, _n in roam.DAILY_RUNS}, 'the hill climb in two from SPLIT_FROM')
        # (the apps before pick so: the same run for a day as before the split, whatever the day)
        self.assertEqual(roam.daily_stage('2026-12-21')['run'], 'climb')
        self.assertEqual(roam.SPLIT_FROM, '2026-12-22')
        self.assertTrue(roam.car_is('Škoda Fabia RS Rally2', 'SkodaFabiaRSRally2'))
        self.assertTrue(roam.car_is('Volkswagen Polo GTI R5', 'VWPoloGTIR5'))
        self.assertFalse(roam.car_is('VW Polo GTI R5', 'Peugeot208Rally4'))
        self.assertFalse(roam.car_is('', 'Peugeot208Rally4'))
    def test_not_in_the_school_or_watching_nothing(self):
        r = self.roam()
        self.drive(r, line((0, 0), (0, 60), 4), speed=50, t0=0) if False else None
        f = frame(0, 0, 0, 50, track='Wales Hafren South')
        r.feed(f, now=0)
        self.assertFalse(r.on)
        r.app.watch = NS(on=True)
        r.feed(frame(1, 0, 0, 50), now=1)
        self.assertFalse(r.on)


class Talk(Base):
    def test_chat_seen_by_everyone(self):
        """The user, 17 Dec 2026: "Nearby chat is bad. Have a global chat": however far they are."""
        a = app()
        a.last_frame = frame(0, 0, 0, 0)
        t = roamtalk.RoamTalk(a)
        t.got('2', 'j{"k":"chat","b":"hi there","x":100,"z":0,"n":"Ben"}', now=1)
        t.got('3', 'j{"k":"chat","b":"far away","x":900,"z":0,"n":"Cid"}', now=1)
        t.got('4', 'j{"k":"chat","b":"no place","n":"Dee"}', now=1)
        self.assertEqual([(x['name'], x['body']) for x in t.shown(now=2)],
                         [('Ben', 'hi there'), ('Cid', 'far away'), ('Dee', 'no place')])
        self.assertEqual(t.shown(now=100), [], 'gone after a minute')

    def test_run_clock_under_the_games_bar(self):
        """The user, 17 Dec 2026: "the windows should be more on the left hand side, the time could be at the place
        where orginial ACR time stop is": the left column starts under the game's top-left bar, in the middle 16:9."""
        self.assertEqual(ig_roam.left_at(NS(screen=(1920.0, 1080.0, 1.0))), (5, 48))
        self.assertEqual(ig_roam.left_at(NS(screen=(2580.0, 1080.0, 1.0))), (335, 48), '21:9: the 16:9 in the middle')
        x, y = ig_roam.left_at(NS(screen=(2580.0, 1080.0, 0.8)))
        self.assertEqual((x, y), (int(335 / 0.8), int(48 / 0.8)), 'the overlay drawn smaller: its own units')
        a = app()
        r = self.roam(a)
        a.roam = r
        self.drive(r, line((5000, 4000), (5000, 4010), 4), speed=50)
        r.run = {'def': {'id': 'climb', 'name': 'HILL CLIMB'}, 't0': r.prev[0] - 12.5}
        node = ig_roam.overlay(NS(app=a, screen=(2580.0, 1080.0, 1.0)), now=r.prev[0])
        self.assertEqual(ingamekit.check(node), [])
        self.assertIn('HILL CLIMB', str(node))
        self.assertIn('0:12.5', str(node))
        self.assertIn("'w': 335", str(node), 'its column at the bar')

    def test_chat_shows_on_t_or_a_new_line(self):
        """The user, 17 Dec 2026: "remove the chat strip, unless someone really presses T and then chat shows": nothing
        drawn in free drive until T (the mod still reads T), a line just written a moment on its own."""
        from acr_daily import ig_chat
        a = app()
        a.roam = NS(on=True)
        a.roamtalk = t = roamtalk.RoamTalk(a)
        mem = {}
        ig = NS(app=a, mem=lambda k: mem.setdefault(k, {}))
        with mock.patch.object(ig_chat.rankedchat, 'on', return_value=True):
            self.assertTrue(ig_chat.roam_ready(ig), 'T read all the same')
            self.assertIsNone(ig_chat.roam_overlay(ig, now=100.0), 'no strip')
            t.got('2', 'j{"k":"chat","b":"hi there","n":"Ben"}', now=100.0)
            node = ig_chat.roam_overlay(ig, now=101.0)
            self.assertIn('hi there', str(node))
            self.assertNotIn('CHAT', str(node), 'the line alone, no strip')
            self.assertIsNone(ig_chat.roam_overlay(ig, now=100.0 + ig_chat.NEW_S + 1), 'gone after a moment')
            mem['chat-stage'] = {'typing': True}
            node = ig_chat.roam_overlay(ig, now=100.0 + ig_chat.NEW_S + 1)
            self.assertEqual(ingamekit.check(node), [])
            self.assertIn('Enter to send', str(node))
            self.assertIn('hi there', str(node), 'T: the recent lines back')
            a.roam.on = False
            self.assertFalse(ig_chat.roam_ready(ig))

    def test_voice_falls_off(self):
        self.assertEqual(roamtalk.voice_gain(5), 1.0)
        self.assertEqual(roamtalk.voice_gain(roamtalk.VOICE_FAR_M), 0.0)
        self.assertEqual(roamtalk.voice_gain(None), 0.0)
        self.assertTrue(0 < roamtalk.voice_gain(60) < 1)

    def test_other_messages_pass_on_to_a_crew(self):
        got = []
        link = NS(on_crew=lambda sid, b: got.append(b), room=school.ROAM)
        a = app()
        a.ghostcars = NS(live=link)
        t = roamtalk.RoamTalk(a)
        t._wire(link)
        link.on_crew('2', 'vAAAA')                  # (a COPILOT crew's voice: theirs)
        link.on_crew('2', 'Sj{"k":"chat","b":"x","x":0,"z":0}')
        self.assertEqual(got, ['vAAAA'])


class Cat(Base):
    def test_a_round_from_the_circle_to_the_catch(self):
        a = app('1', 'Ann')
        r = self.roam(a)
        r.on = True
        said = []
        talk = NS(handlers={}, send=lambda d: said.append(dict(d)))
        cm = catmouse.CatMouse(a, talk, r)
        here = {'1': (5000.0, 5000.0, 'Ann'), '2': (5005.0, 5000.0, 'Ben')}
        cm.positions = lambda now: dict(here)
        cm.tick(0)
        cm.tick(catmouse.GATHER_S + 0.1)
        st = cm.state
        self.assertEqual(st['ph'], 'count')
        self.assertTrue(cm.host)
        self.assertEqual(sorted([st['mouse']] + st['cats']), ['1', '2'])
        t0 = catmouse.GATHER_S + 0.1
        mouse, cat = st['mouse'], st['cats'][0]
        cm.tick(t0 + catmouse.COUNT_S + 1)
        self.assertEqual(cm.state['ph'], 'run')
        here[mouse] = (5300.0, 5000.0, 'm')            # (the mouse away; the cat still waiting out its head start)
        cm.tick(t0 + catmouse.COUNT_S + 5)
        self.assertGreater(cm.state['free_in'], 0)
        here[cat] = (5295.0, 5000.0, 'c')              # (caught after the head start)
        cm.tick(t0 + catmouse.COUNT_S + catmouse.HEAD_S + 1)
        self.assertEqual((cm.state['ph'], cm.state['win'], cm.state['by']), ('end', 'cats', cat))
        self.assertIn('caught', cm.view(t0 + 30)['line'])
        cm.tick(t0 + catmouse.COUNT_S + catmouse.HEAD_S + 1 + catmouse.END_S + 1)
        self.assertEqual(cm.state['ph'], 'done')
        self.assertTrue(any(s['ph'] == 'end' for s in said), 'the end said to everyone')
        self.assertEqual(r.day()['catmouse'], 1)

    def test_the_mouse_escapes(self):
        a = app('1', 'Ann')
        r = self.roam(a)
        r.on = True
        cm = catmouse.CatMouse(a, NS(handlers={}, send=lambda d: None), r)
        cm.positions = lambda now: {'1': (5000.0, 5000.0, 'Ann'), '2': (5000.0, 5010.0, 'Ben')}
        cm.tick(0)
        cm.tick(catmouse.GATHER_S + 0.1)
        t0 = catmouse.GATHER_S + 0.1
        mouse = cm.state['mouse']
        far = {'1': (5000.0, 5000.0, 'Ann'), '2': (5000.0, 5010.0, 'Ben')}
        far[mouse] = (9000.0, 9000.0, 'm')
        cm.positions = lambda now: dict(far)
        cm.tick(t0 + catmouse.COUNT_S + 1)
        cm.tick(t0 + catmouse.COUNT_S + catmouse.ROUND_S + 1)
        self.assertEqual(cm.state['win'], 'mouse')

    def test_a_guest_shows_what_the_host_says_and_forgets_a_silent_host(self):
        a = app('2', 'Ben')
        r = self.roam(a)
        r.on = True
        talk = NS(handlers={}, send=lambda d: None)
        cm = catmouse.CatMouse(a, talk, r)
        cm.positions = lambda now: {'2': (5000.0, 5000.0, 'Ben'), '1': (5100.0, 5000.0, 'Ann')}
        talk.handlers['cm']('1', 'Ann', {'k': 'cm', 'r': '1-1', 'ph': 'run', 'mouse': '1', 'cats': ['2'], 'left': 90000,
                                         'free_in': 0, 'names': {'1': 'Ann', '2': 'Ben'}})
        v = cm.view()
        self.assertEqual(v['title'], 'CATCH ANN')
        cm.state_at -= catmouse.STALE_S + 1
        cm.tick()
        self.assertIsNone(cm.state)


class World(Base):
    """Drawn in the world (roamworld.py, world.lua, hud.lua's marks) and rated with stars (the user, 17 Dec 2026)."""

    def test_stars_either_way(self):
        self.assertEqual([roam.stars('trap-tarmac', v) for v in (90, 100, 140, 170)], [0, 1, 2, 3])
        self.assertEqual([roam.stars('lap-tarmac', v) for v in (200000, 140000, 100000, 80000)], [0, 1, 2, 3], 'times: under')
        self.assertEqual(roam.stars('climb', None), 0)
        self.assertEqual(sorted(roam.STARS), sorted(roam.BOARDS))
        self.assertEqual({roam.icon(b) for b in roam.BOARDS}, {'trap', 'drift', 'climb', 'lap', 'air'})
        self.assertEqual(roam.icon('daily'), 'daily')

    def test_props_and_marks(self):
        from acr_daily import roamworld
        roads = {'tarmac loop': square(n=400, side=1600.0), 'connector': straight(4000.0)}
        a = app()
        r = self.roam(a, roads=roads)
        r.spawns = {'tarmac_plaza': (100.0, 200.0, 420.0)}
        objs = roamworld.objs(r)
        kinds = [o['m'] for o in objs]
        self.assertEqual(kinds.count('timer'), 4, 'a timing post either side of both traps')
        self.assertEqual(kinds.count('start'), 6, 'the two climbs and the lap: a start sign either side')
        self.assertEqual((kinds.count('finish'), kinds.count('prefinish')), (4, 4), 'the climbs only')
        self.assertGreater(kinds.count('pole'), 15, 'the drift zone lined with poles')
        self.assertEqual(kinds.count('cone'), 16 + 4, "CAT AND MOUSE's ring, the drift zone's ends")
        t = next(o for o in objs if o['m'] == 'timer')
        self.assertTrue(all(isinstance(t[k], (int, float)) for k in ('x', 'y', 'z', 'yaw')))
        pair = [o for o in objs if o['m'] == 'start'][:2]
        self.assertEqual(pair[0]['yaw'], pair[1]['yaw'], 'both signs of a line face the drivers coming (in the game)')
        ring = [o for o in objs if o['m'] == 'cone'][-16:]
        self.assertTrue(all(abs(math.hypot(o['x'] / 100 - 100, o['y'] / 100 - 200) - catmouse.CIRCLE_M) < 0.05 for o in ring))
        self.assertEqual(ring[0]['z'], 42000, 'cm, from the spawn point')
        r.data['best'] = {'trap-tarmac': 150}
        ms = roamworld.marks(r)
        tr = next(m for m in ms if m['text'] == 'TARMAC STRAIGHT')
        self.assertEqual((tr['sub'], tr['stars']), ('150 km/h', 2))
        self.assertTrue(tr['img'].endswith('.png') and os.path.isfile(tr['img']), 'its badge drawn')
        self.assertIn('CAT AND MOUSE', [m['text'] for m in ms])
        cm = NS(state={'ph': 'run', 'mouse': '2', 'cats': ['1']}, positions_cache={'2': (10.0, 20.0, 'Ben', 0.0)})
        mouse = next(m for m in roamworld.marks(r, cm, '1') if m['text'] == 'MOUSE')
        self.assertEqual(mouse['far'], 100 * 100, 'the mouse over its car only within 100 m too (the user, 17 Dec 2026)')
        every = roamworld.marks(r, cm, '1')
        self.assertEqual({m['text'] for m in every} >= {'TARMAC STRAIGHT', 'CAT AND MOUSE', 'MOUSE'}, True)
        self.assertEqual({m['far'] for m in every if m['text'] != 'FINISH'}, {100 * 100},
                         'every sign over the road: only within 100 m (cm)')
        fin = [m for m in every if m['text'] == 'FINISH']
        self.assertEqual(sorted(m['sub'] for m in fin), ['GRAVEL CLIMB', 'TARMAC CLIMB'], 'which climb ends there')
        self.assertEqual({m['far'] for m in fin}, {300 * 100}, 'a climb\'s end seen from 300 m (the user, 20 Dec 2026)')
        a.last_frame = frame(0, 0, 0, 0)                 # (in the school: the world drawn, watching it too)
        w = roamworld.world(NS(app=dict_app(a, r)))
        self.assertEqual(len(w['stars']), 2)
        self.assertIs(w['objs'], roamworld.world(NS(app=dict_app(a, r)))['objs'], 'the props made once')
        # the boards and the minimap: in the free drive only (the user, 17 Dec 2026: "When in the menu of the school,
        # hide all our menus ... Only show in the free drive mode"); the props stay
        r.on = False
        w = roamworld.world(NS(app=dict_app(a, r)))
        self.assertEqual((w['marks'], w['map']), ([], None))
        self.assertTrue(w['objs'])
        r.on = True
        self.assertTrue(roamworld.world(NS(app=dict_app(a, r)))['marks'])
        # a lesson on (its "count (n cones laid)" to its "ended"): nothing of ours in the world, props and the cat and
        # mouse ring's cones neither (uzu, 18 Dec 2026)
        a._school_lessons = NS(look=lambda: 'T1')
        self.assertIsNone(roamworld.world(NS(app=dict_app(a, r))))
        a._school_lessons = NS(look=lambda: None)
        self.assertTrue(roamworld.world(NS(app=dict_app(a, r)))['objs'], 'back once it ends')


class Maps(Base):
    """The school's map (roammap.py; the user, 17 Dec 2026: "Start from world map"): the minimap's picture and its
    place in the world for hud.lua, the page's map on its side, every activity's badge on it."""

    def test_minimap_and_page_map(self):
        from acr_daily import roammap, roamworld
        from PIL import Image
        roads = {'tarmac loop': square(n=400, side=1600.0), 'connector': straight(4000.0)}
        r = self.roam(roads=roads)
        r.spawns = {'tarmac_plaza': (-800.0, 800.0, 420.0)}
        m = roammap.minimap(r)
        im = Image.open(m['img'])
        self.assertEqual(im.size, (m['w'], m['h']))
        # the connector's x is 0 and it starts at z -1000: its start in the picture is MARGIN_M in from the left edge
        # of the roads' bounds (x from -1600 - 90), at y 90
        self.assertEqual((m['x0'], m['y0'], m['ppm']), (round((-1600 - roammap.MARGIN_M) * 100),
                                                        round((-1000 - roammap.MARGIN_M) * 100), roammap.PPM))
        kinds = sorted(k for k, _x, _z in roammap.places(r))
        self.assertEqual(kinds, sorted(['trap', 'trap', 'drift', 'climb', 'climb', 'lap', 'catmouse']))
        p, w, h = roammap.page_map(r)
        self.assertGreater(w, h, 'on its side: wider than tall')
        self.assertEqual(Image.open(p).size, (w, h))
        self.assertEqual(roammap.minimap(r)['img'], m['img'], 'made once')
        mm = roamworld._minimap(r)
        self.assertTrue(all(os.path.isfile(mm[k]) for k in ('img', 'arrow', 'dot', 'mouse')))

    def test_the_whole_map_shows_everyone_and_the_daily(self):
        """The user, 20 Dec 2026: "the map (in game by clicking M) should show players currently freeroaming and also
        where the daily is": everyone in the room wherever they are (not only the cars drawn near me), every 2 s; today's
        SCHOOL DAILY's start, its badge."""
        from acr_daily import roamtalk, roamworld
        roads = {'tarmac loop': square(n=400, side=1600.0), 'connector': straight(4000.0)}
        a = app()
        r = self.roam(a, roads=roads)
        far = {'7': {'name': 'Ann', 'x': 1500.0, 'z': -900.0, 'h': 0.0}, '8': {'name': 'Ben', 'x': -3.0, 'z': 2.5, 'h': 0.0}}
        with mock.patch.object(roamtalk, 'others', return_value=far) as others, \
                mock.patch.object(roam, 'today', return_value='2027-01-05'):
            mm = roamworld._minimap(r, a)
            self.assertEqual(sorted((p['x'], p['y']) for p in mm['players']), [(-300, 250), (150000, -90000)])
            ds = roam.daily_stage('2027-01-05')
            run = next(x for x in r.runs if x['id'] == ds['run'])
            x, z, _tx, _tz = roads[run['road']].at(run['a'].s)
            self.assertEqual(mm['daily'], {'x': round(x * 100), 'y': round(z * 100)})
            self.assertTrue(os.path.isfile(mm['daily_img']), "SCHOOL DAILY's badge")
            roamworld._minimap(r, a)
            self.assertEqual(others.call_count, 1, 'the same list for 2 s: the world goes to the mod whole when it changes')

    def test_the_hill_climb_in_two(self):
        """The user, 20 Dec 2026: "the hill climb track is unclear where it ends, i think it combines both gravel tarmac
        ... Maybe split into tarmac part and gravel part": the TARMAC CLIMB ends where the gravel starts (1141 m, the
        school's own surf), the GRAVEL CLIMB starts 20 m on and ends at the top."""
        r = self.roam(roads={'connector': straight(4000.0)})
        road = r.roads['connector']
        with mock.patch.object(roam, 'today', return_value='2027-01-05'):
            runs = {x['id']: x for x in r.runs}
        self.assertEqual(sorted(runs), ['climb-gravel', 'climb-tarmac'], 'the whole one no more')
        t, g = runs['climb-tarmac'], runs['climb-gravel']
        self.assertEqual((t['a'].s, t['b'].s), (48, 1141.0))
        self.assertAlmostEqual(t['length'], 1093.0)
        self.assertEqual((g['a'].s, g['b'].s), (1161.0, road.length - 27))
        self.assertEqual(roam.icon('climb-tarmac'), 'climb')
        # (a day of before the split whose SCHOOL DAILY is the whole climb: it is timed then, from the start the tarmac
        # one shares, as the apps before time it)
        with mock.patch.object(roam, 'today', return_value='2026-12-21'):
            self.assertEqual([x['id'] for x in r.runs][0], 'climb')
        with mock.patch.object(roam, 'today', return_value='2026-12-20'):
            self.assertNotIn('climb', [x['id'] for x in r.runs])


def dict_app(a, r):
    a.roam, a.catmouse = r, None
    return a


class Pages(Base):
    def test_overlay_and_page_draw(self):
        a = app()
        r = self.roam(a)
        a.roam, a.roamtalk = r, roamtalk.RoamTalk(a)
        a.catmouse = catmouse.CatMouse(a, a.roamtalk, r)
        a.catmouse.positions = lambda now: {}
        self.drive(r, line((0, 0), (0, 60), 4), speed=50)
        ig = NS(app=a)
        node = ig_roam.overlay(ig, now=r.prev[0])
        self.assertEqual(ingamekit.check(node), [])
        self.assertIn('PINE STRAIGHT', str(node))
        self.assertNotIn('DAILY TASKS', str(node), 'no list of tasks on screen (the user: "it looks bad")')
        a.roamtalk.speaking = lambda: ['Ben']
        node = ig_roam.overlay(ig, now=r.prev[0])
        self.assertNotIn('Ben', str(node), 'who talks: a mic over their car (hud.lua), nothing at the top left')
        a.catmouse.view = lambda now=None: {'title': 'YOU ARE THE MOUSE', 'line': 'run', 'colour': 'FF0000'}
        self.assertNotIn('MOUSE', str(ig_roam.overlay(ig, now=r.prev[0])), 'no CAT AND MOUSE words over the stage')
        r.toasts = [{'words': 'Reach 130 km/h', 'at': r.prev[0]}]
        node = ig_roam.overlay(ig, now=r.prev[0])
        self.assertEqual(ingamekit.check(node), [])
        self.assertIn('Reach 130 km/h', str(node), 'the task by its name')
        self.assertIn('tick-v', str(node), 'and a tick')
        self.assertNotIn('DAILY TASK DONE', str(node))
        r.on = False
        self.assertIsNone(ig_roam.overlay(ig))
        ds = r.daily()
        r.boards = {ds['board']: [{'rank': 1, 'name': 'Ben', 'value': 101234, 'steamId': '2'}]}
        a.licences, a.save_settings = None, lambda: None
        ig2 = NS(app=a, m={'practice': {'sub': 'school'}}, mem=lambda k: ig2.m.setdefault(k, {}))
        a.school = NS(state=lambda: 'ready', busy=None, frac=None, error=None, who=[{'name': 'Cid'}], ready=lambda: True,
                      refresh_who=lambda: None, unlocked=lambda: True)
        pages = {}
        with mock.patch.object(ig_practice, 'picture', return_value=None):
            for tab in ('today', 'map', 'how'):
                ig_practice.click(ig2, 'stab', tab)
                pages[tab] = ig_practice.page(ig2)
                self.assertEqual(ingamekit.check(pages[tab]), [], tab)
                for must in ('practice.start', 'practice.tv', 'practice.stab:map', '1 player driving now'):
                    self.assertIn(must, str(pages[tab]), (tab, must))
        self.assertIn('SCHOOL DAILY', str(pages['today']))
        self.assertIn(ds['car_name'], str(pages['today']))
        self.assertIn(ds['name'], str(pages['today']))
        self.assertIn('Ben', str(pages['today']), "the day's board")
        self.assertIn('1:41.234', str(pages['today']))
        self.assertIn("TODAY'S TASKS".title()[:5], str(pages['today']).title())
        for sign in ('SPEED TRAP', 'DRIFT ZONE', 'START arch', 'Blue poles'):
            self.assertIn(sign, str(pages['map']))
        self.assertIn('CAT AND MOUSE', str(pages['how']))
        self.assertIn('300 m', str(pages['how']), 'the voice reach')
        self.assertIn('+40 credits', str(pages['how']))
        self.assertIn('+100 a day', str(pages['how']))


if __name__ == '__main__':
    unittest.main()
