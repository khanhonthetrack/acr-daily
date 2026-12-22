"""CAREER > LICENCES in the game (ig_career.py, licences.py; server src/licences.js): the page draws (loading, a licence,
one coming soon), a test picked, DRIVE asked first; the remixer builds a road written as pace notes; the medal times."""
import tempfile
import unittest
from types import SimpleNamespace as NS
from unittest import mock

from acr_daily import ig_career, ingamekit, licences, remix, settings


def test(n, medal=None):
    return {'id': 'lc:rookie-%02d' % n, 'test': 'rookie-%02d' % n, 'licence': 'rookie', 'no': n, 'code': 'R%d' % n,
            'kind': 'licence', 'title': 'Hairpins', 'focus': 'Turning a slow corner', 'objective': 'Three hairpins.',
            'learn': 'A hairpin is won on the way out.', 'notes': '100 R1 80 L1', 'track': 'Wales Hafren South · from paceno',
            'rally': 'Wales' if n == 1 else 'Greece', 'stageName': 'Hafren South', 'car': 'Mini Cooper S 1275', 'weather': 'Clear', 'time': 'midday',
            'weatherLabel': 'Clear', 'timeLabel': 'Midday (12:00)', 'remix': {'level': 'WalesS4HafrenSouth', 'notes': '100 R1 80 L1',
                                                                             'version': '0.4.5', 'name': 'SGN3FBC50FAHafrenSouth'},
            'lengthM': 1500 if n == 1 else None, 'sectionM': 380, 'section': [400, 780] if n == 1 else None,
            'medals': {'gold': 15100, 'silver': 16600, 'bronze': 18900},
            'me': {'bestMs': 80000, 'runs': 2, 'medal': medal} if medal else None, 'drivers': 3}


def walk(n):
    """Every node of a page tree."""
    yield n
    c = n.get('c') if isinstance(n, dict) else None
    for x in (c if isinstance(c, list) else [c] if isinstance(c, dict) else []):
        yield from walk(x)


DATA = {'licences': [{'id': 'rookie', 'name': 'Rookie', 'about': 'Your first licence.', 'open': True, 'earned': False,
                      'passed': 1, 'golds': 0, 'total': 2, 'tests': [test(1, 'bronze'), test(2)]},
                     {'id': 'club', 'name': 'Club', 'about': 'Club rallies.', 'open': False, 'comingSoon': True, 'tests': []}],
        'remixer': '0.4.5'}


class Ig:
    def __init__(self):
        self.m = {'career': {'sub': 'licences'}}            # (CAREER opens on HQ: ig_careerpages.py, test_ig_careerpages.py)
        self.asked = None
        lc = licences.Licences(NS(api=NS(configured=False)))
        lc.data = DATA
        lc.boards['rookie-01'] = {'entries': [{'rank': 1, 'steamId': '1', 'name': 'Ann', 'totalMs': 80000, 'medal': 'bronze'}],
                                  '_at': 1e18}
        lc.boards['rookie-02'] = {'entries': [], '_at': 1e18}
        lc._at = 1e18
        self.app = NS(s={'steamId': '1'}, licences=lc)

    def mem(self, k):
        return self.m.setdefault(k, {})

    def ask(self, title, lines, go, fn, safe=False):
        self.asked = (title, lines, go, fn)


class Career(unittest.TestCase):
    def setUp(self):
        self.p = mock.patch.object(settings, 'DIR', tempfile.mkdtemp())
        self.p.start()
        self.addCleanup(self.p.stop)

    def test_the_page_draws(self):
        import os
        f = os.path.join(settings.DIR, 'wales-1194x220-f.png')
        open(f, 'wb').close()
        for pic in (None, f):                       # (no Pillow: no picture; with it, a file: 7 Dec 2026)
            with mock.patch.object(ig_career, 'picture', return_value=pic):
                self.draws()

    def draws(self):
        ig = Ig()
        node = ig_career.page(ig)
        self.assertEqual(ingamekit.check(node), [])
        self.assertEqual(ig.mem('career')['test'], 'rookie-02', 'the first test without a medal picked (01 has its bronze: a pass)')
        ig_career.click(ig, 'test', 'rookie-01')
        self.assertEqual(ingamekit.check(ig_career.page(ig)), [])
        ig_career.click(ig, 'pane', 'board')                 # (the LEADERBOARD tab beside DESCRIPTION)
        self.assertEqual(ig.mem('career')['pane'], 'board')
        self.assertEqual(ingamekit.check(ig_career.page(ig)), [])
        ig_career.click(ig, 'pane', 'desc')
        ig_career.click(ig, 'lic', 'club')
        self.assertEqual(ingamekit.check(ig_career.page(ig)), [])
        ig.app.licences.data = None
        self.assertEqual(ingamekit.check(ig_career.page(ig)), [])

    def test_the_menu_two_tiles(self):
        # (11 Dec 2026: CAREER opens on two tiles, ROAD TO PRO locked and coming soon, LICENCE to the licences)
        import os
        f = os.path.join(settings.DIR, 'remix-908x520-f.png')
        open(f, 'wb').close()
        for pic in (None, f):
            with mock.patch.object(ig_career, 'picture', return_value=pic):
                ig = Ig()
                ig.m['career'] = {}
                node = ig_career.page(ig)
                self.assertEqual(ingamekit.check(node), [])
                words = str(node)
                self.assertIn('career.sub:pro', words)
                self.assertIn('career.sub:licences', words)
                self.assertIn('COMING SOON', words)
                self.assertIn('LICENCES', words)
                self.assertNotIn('BETA', words, 'no longer a beta (the user, 22 Dec 2026)')
                self.assertIn('NO LICENCE YET', words)
                ig_career.click(ig, 'sub', 'pro')
                self.assertEqual(ig.asked[0], 'ROAD TO PRO', 'locked: said, not opened')
                self.assertEqual(ig.mem('career').get('sub', 'menu'), 'menu')
                ig_career.click(ig, 'sub', 'hq')                     # (its pages: not while it is off)
                self.assertEqual(ig.mem('career')['sub'], 'menu')
                ig_career.click(ig, 'sub', 'licences')
                words = str(ig_career.page(ig))
                self.assertIn('career.sub:menu', words, 'back to CAREER (22 Dec 2026)')
                self.assertNotIn('BETA', words)
        ig = Ig()
        ig.app.licences.data = {'licences': [dict(DATA['licences'][0], earned=True)]}
        self.assertEqual(ig.app.licences.current(), {'id': 'rookie', 'name': 'Rookie', 'gold': False})
        ig.m['career'] = {}
        self.assertIn('YOUR LICENCE: ROOKIE', str(ig_career.page(ig)))

    def test_tiles_hold_three_lines_and_the_picked_one_reads(self):
        """In the game 14 Dec 2026: three-line titles ("THE SCANDINAVIAN FLICK", "REAR-WHEEL DRIVE IN THE WET") ran out
        of their tiles; the picked tile and licence turned PANEL2 / red under the mouse or focus, their dark words
        unreadable; the map's legend read TIMEDCREST."""
        self.assertGreaterEqual(ig_career.TILE_H, 136)
        self.assertEqual(ig_career.TITLE_LINES, 3)
        t = dict(test(1), title='The Scandinavian flick')
        on = ig_career._tile(t, True, True)
        off = ig_career._tile(t, False, True)
        btn_on = next(n for n in walk(on) if n.get('t') == 'btn')
        btn_off = next(n for n in walk(off) if n.get('t') == 'btn')
        self.assertEqual((btn_on['hov'], btn_on['foc']), (ig_career.ON_HOV, ig_career.ON_HOV))
        self.assertEqual(btn_off['hov'], ingamekit.PANEL2)
        lic = ig_career._licence_block(dict(DATA['licences'][0]), True)
        b = next(n for n in walk(lic) if n.get('t') == 'btn')
        self.assertEqual((b['hov'], b['foc']), (ig_career.ON_HOV, ig_career.ON_HOV))
        ig = Ig()
        with mock.patch.object(ig_career, 'picture', return_value=None):
            node = ig_career.page(ig)
        legend = next(n for n in walk(node) if n.get('t') == 'col' and any(
            c.get('t') == 'row' and any(x.get('s') == 'CREST' for x in c.get('c') or []) for c in n.get('c') or []))
        self.assertEqual(legend.get('al'), 'f', 'the rows across the map: TIMED and CREST apart')

    def test_drive_is_asked_first(self):
        ig = Ig()
        with mock.patch('acr_daily.ingamedrive.ready', return_value=False):
            ig_career.click(ig, 'drive', 'rookie-01')
        self.assertEqual(ig.asked[0], 'R1')
        with mock.patch.object(ig.app.licences, 'drive') as d:
            ig.asked[3]()
        d.assert_called_once_with('rookie-01')

    def test_where_on_the_stage(self):
        ch = {'section': [400, 780], 'lengthM': 1500}
        self.assertEqual([licences.stretch(ch, p) for p in (0.1, 0.4, 0.9)], ['run-up', 'timed', 'run-out'])
        self.assertIsNone(licences.stretch({'lengthM': 1500}, 0.5))
        self.assertTrue(licences.is_lc('lc:rookie-01'))
        self.assertFalse(licences.is_lc('hc:2026-12-01'))

    def test_the_section_judged_as_it_is_left(self):
        # (the user, 7 Dec 2026: after the timed section, its result: a new best, a new medal; sent at the finish)
        ch = {'section': [400, 780], 'lengthM': 1500, 'medals': {'gold': 15100, 'silver': 16600, 'bronze': 18900},
              'me': {'bestMs': 17000, 'medal': 'silver'}}
        self.assertEqual(licences.verdict(ch, 15000)[0], 'GOLD MEDAL! · NEW BEST')
        self.assertEqual(licences.verdict(ch, 16500)[0], 'SILVER · NEW BEST')
        self.assertEqual(licences.verdict(ch, 18000)[0], 'BRONZE')
        self.assertEqual(licences.verdict(ch, 25000)[0], 'NO MEDAL')
        self.assertEqual(licences.verdict(ch, 14000, resets=1)[0], 'RESPAWN · NOT COUNTED')
        self.assertEqual(licences.verdict(dict(ch, me=None), 16000)[0], 'SILVER MEDAL!', 'a first run: no best to beat')
        shown = []
        lc = licences.Licences(NS(_tt_standing=lambda *a, **k: shown.append(a)))
        t = {'ch': ch}
        j = NS(state='running', progress=0.1, total_ms=4000, resets=0, paused=False)
        lc.watch_run(t, j, ['start'])
        self.assertEqual(lc.live_view(t, j)[0], 0, 'the run-up: not timed')
        j.progress, j.total_ms = 0.3, 6000           # (into the section at 6.0 s)
        lc.watch_run(t, j, [])
        j.progress, j.total_ms = 0.4, 10000
        lc.watch_run(t, j, [])
        self.assertEqual(lc.live_view(t, j)[0], 4000, 'its own clock')
        j.progress, j.total_ms = 0.53, 21000         # (out of it at 21.0 s: 15.0 s on it)
        lc.watch_run(t, j, [])
        ms, line, _c = lc.live_view(t, j)
        self.assertEqual(ms, 15000)
        self.assertIn('GOLD MEDAL!', line)
        self.assertEqual(shown[0][1:3], ('GOLD MEDAL! · NEW BEST', 15000), 'the standings card as the section is left')
        j.progress, j.total_ms = 0.9, 30000
        lc.watch_run(t, j, [])
        self.assertEqual(lc.live_view(t, j)[0], 15000, 'kept through the run-out')
        self.assertIn('SENDING', lc.finished_view(t, None, True)[1])
        self.assertEqual(lc.finished_view(t, 'SENT · GOLD', True), (15000, 'SENT · GOLD'))

    def test_build_all_makes_every_stage_then_puts_them_in_at_once(self):
        # (the user, 7 Dec 2026: "add a button to build all stages ... press a button and go afk")
        from acr_daily import saveslot
        made, put, routes, drove = set(), [], [], []
        api = NS(configured=True, licences_route=lambda test, pts, length, sec: routes.append(test), licences=lambda: DATA)
        app = NS(api=api, root=NS(after=lambda ms, fn, *a: fn(*a)), sub_l=NS(configure=lambda **k: None))
        lc = licences.Licences(app)
        lc.data = DATA
        lc._at = 1e18
        lc.drive = drove.append
        with mock.patch.object(licences, '_game', return_value='G'), \
                mock.patch.object(remix, 'fetch', return_value=['rx']), \
                mock.patch.object(remix, 'at_once', return_value=1), \
                mock.patch.object(remix, 'build', side_effect=lambda rx, g, c, p: made.add(rx['name'])), \
                mock.patch.object(remix, 'built', side_effect=lambda n, version=None: n in made), \
                mock.patch.object(remix, 'route', return_value=([[0, 0]] * 20, 1500.0)), \
                mock.patch.object(remix, 'section', return_value=[400, 780]), \
                mock.patch.object(remix, 'installed', return_value=False), \
                mock.patch.object(remix, 'install_all', side_effect=lambda ns, g, c, say=None: put.append(list(ns))), \
                mock.patch.object(remix, 'relist'), \
                mock.patch.object(saveslot, 'game_running', return_value=False), \
                mock.patch('threading.Thread', side_effect=lambda target, args=(), daemon=None: NS(start=lambda: target(*args))):
            ig = Ig()
            ig.app, went = NS(s={}, licences=lc), []
            ig.downloads = went.append
            ig_career.click(ig, 'buildall', 'rookie')
            self.assertEqual((went, lc.batch), (['lic'], None), 'built from the app (16 Dec 2026)')
            lc.build_all('rookie')
        self.assertEqual(len(made), 1, 'the two tests share one stage name here: made once')
        self.assertEqual(routes, ['rookie-01', 'rookie-02'])
        self.assertEqual([len(p) for p in put], [1], 'into the game together, the list made once after')
        self.assertTrue(lc.batch['done'])
        self.assertIn('ready in the game', lc.batch_status())
        self.assertEqual(drove, ['rookie-01'], 'then the game on the first test without gold (01 has bronze only)')

    def test_build_all_makes_a_few_at_once(self):
        """The user, 15 Dec 2026: "is there a faster way to build licence tracks?": several at a time, the levels in turn,
        one that fails leaves the others alone, STOP lets the ones on their way end."""
        import threading
        import time
        lock, now, most, order = threading.Lock(), [0], [0], []
        gate = threading.Barrier(3, timeout=10)

        def build(rx, g, c, p):
            with lock:
                now[0] += 1
                most[0] = max(most[0], now[0])
                order.append(rx['level'])
            p(0.5, 'x')
            gate.wait()                              # (three inside together, or this times out)
            with lock:
                now[0] -= 1
            if rx['name'] == 'S4':
                raise remix.RemixError('build', 'no')
        tests = [{'test': 't%d' % i, 'code': 'C%d' % i, 'remix': {'name': 'S%d' % i, 'level': 'L%d' % (i // 3), 'version': 'v'}} for i in range(9)]
        sent, ended = [], []
        lc = licences.Licences(NS(api=NS(licences_route=lambda t, *a: sent.append(t)), root=NS(after=lambda ms, fn, *a: ended.append(a))))
        lc.batch = {'lic': 'club', 'tests': tests, 'i': 0, 'n': 9, 'code': '', 'f': 0.0, 'failed': [], 'stop': False, 'done': False}
        with mock.patch.object(remix, 'fetch', return_value=['rx']), mock.patch.object(remix, 'at_once', return_value=3), \
                mock.patch.object(remix, 'free_gb', return_value=32.0), mock.patch.object(remix, 'build', side_effect=build), \
                mock.patch.object(remix, 'route', return_value=([], 1.0)), mock.patch.object(remix, 'section', return_value=[1, 2]), \
                mock.patch.object(remix, 'built', side_effect=lambda n, version=None: n != 'S4'):
            lc._batch('G')
            self.assertEqual(most[0], 3)
            self.assertEqual(sorted(order[:3]), ['L0', 'L1', 'L2'], 'three levels, not one three times')
            self.assertEqual(len(sent), 8)
            self.assertEqual(lc.batch['failed'], ['C4 (no)'])
            self.assertEqual(len(ended[0][2]), 8, 'the eight made go into the game')
            self.assertIn('Building 9 of 9', lc.batch_status())
            self.assertEqual(lc.batch_fraction(), 1.0)
            lc.batch.update(stop=True, i=0)
            order.clear()
            lc._batch('G')
            self.assertEqual(order, [], 'stopped: none started')

    def test_a_faster_remixer_that_makes_the_same_stages(self):
        """acrd.17 makes acrd.15's stages, file for file: used for them, and they stay acrd.15's (nobody makes one again)."""
        with mock.patch.object(remix, 'fetch', side_effect=lambda v, p=None: [v]):
            self.assertEqual(remix.maker('0.4.5-acrd.15'), ['0.4.5-acrd.17'])
            self.assertEqual(remix.maker('0.4.3'), ['0.4.3'], "the upstream's: another stage")

        def offline(v, p=None):
            if v == '0.4.5-acrd.17':
                raise remix.RemixError('backend', 'no network')
            return [v]
        with mock.patch.object(remix, 'fetch', side_effect=offline):
            self.assertEqual(remix.maker('0.4.5-acrd.15'), ['0.4.5-acrd.15'], 'its own, here already')
        for old, new in remix.MADE_BY.items():
            self.assertIn(old, remix.VERSIONS)
            self.assertIn(new, remix.VERSIONS)

    def test_built_from_the_launcher_the_game_is_left_to_the_player(self):
        """Never closed on a driver, who may be on a stage: they go in once it is closed; not started after."""
        from acr_daily import saveslot
        later, drove = [], []
        lc = licences.Licences(NS(api=NS(configured=False), root=NS(after=lambda ms, fn, *a: later.append(lambda: fn(*a))),
                                  sub_l=NS(configure=lambda **k: None), _close_game_then=mock.Mock()))
        lc.data, lc._at = DATA, 1e18
        lc.drive = drove.append
        made = [t for l in DATA['licences'] for t in l.get('tests') or []][:1]
        lc.batch = {'lic': 'rookie', 'tests': made, 'n': 1, 'failed': [], 'done': False, 'drive': False}
        with mock.patch.object(remix, 'install_all') as put, mock.patch.object(remix, 'relist'), \
                mock.patch.object(remix, 'built', return_value='d'), \
                mock.patch.object(saveslot, 'game_running', side_effect=[True, True, True, False]), \
                mock.patch('threading.Thread', side_effect=lambda target, args=(), daemon=None: NS(start=lambda: target(*args))):
            lc._batch_install('G', ['rx'], made)
            self.assertTrue(lc.batch['waiting'])
            self.assertEqual(lc.batch_status(), 'Waiting for the game to close')
            later.pop()()
            put.assert_not_called()
            while later:
                later.pop(0)()
            put.assert_called_once()
        self.assertTrue(lc.batch['done'])
        self.assertFalse(lc.batch['waiting'])
        lc.app._close_game_then.assert_not_called()
        self.assertEqual(drove, [])

    def test_how_many_at_once(self):
        for cpus, free, want in ((16, 20.7, 3), (16, 14.0, 2), (16, 9.0, 1), (8, 30.0, 2), (4, 30.0, 1), (None, 0.0, 1)):
            with mock.patch('os.cpu_count', return_value=cpus), mock.patch.object(remix, 'free_gb', return_value=free):
                self.assertEqual(remix.at_once(), want, (cpus, free))
        self.assertGreater(remix.free_gb(), 0)

    def test_licence_stages_kept_apart_from_remixs(self):
        older = ['SGN1A', 'SG2B', 'SGN3C', 'SG4D', 'SG5E']
        self.assertEqual(remix._gone('SG9Z', older), ['SG5E'], "REMIX's: three kept; the licences' not counted")
        self.assertEqual(remix._gone('SGN9Z', older), [], "a licence's: all five kept, REMIX's untouched")
        # (the user, 16 Dec 2026: "fix so that i can store all licence stages": 15 before)
        many = ['SGN%02d' % i for i in range(80)]
        self.assertEqual(remix._gone('SGN99', many[:74]), [])
        self.assertEqual(remix._gone('SGN99', many), many[74:], 'past 75: the oldest, of tests that are no more')
        new = ['SGNX%02d' % i for i in range(15)]
        self.assertEqual(remix._gone(new[0], many[:60], kept=new[1:]), [])
        self.assertEqual(remix._gone('SG9Z', older, kept=['SGN7A']), ['SG5E'], "a licence's kept: REMIX's not pushed")

    def test_the_remixer_builds_a_road_from_notes(self):
        self.assertEqual(remix.build_args({'level': 'WalesS4HafrenSouth', 'notes': '100  R1 80 L1'}),
                         ['build', '--level', 'WalesS4HafrenSouth', '--pacenotes', '100 R1 80 L1'])
        self.assertEqual(remix.build_args({'level': 'GreeceS3Elatia', 'seed': 418302, 'length': 6000}),
                         ['build', '--level', 'GreeceS3Elatia', '--length', '6000', '--seed', '418302'])
        self.assertIn('0.4.5', remix.VERSIONS)

    def test_the_timer_knows_a_licence_stage(self):
        from acr_daily import ttui
        self.assertEqual(ttui.parse_id('lc:rookie-03'), licences.LC_SLOT)
        self.assertIn(licences.LC_SLOT, ttui.ONE_GO)
        self.assertEqual(ttui.listed({1: {}, licences.LC_SLOT: {}}), {1: {}})


if __name__ == '__main__':
    unittest.main()


class Pictures(unittest.TestCase):
    """licencemap.py: each test's road drawn from its pace notes, the licence emblems; files made once, then reused."""

    def setUp(self):
        self.p = mock.patch.object(settings, 'DIR', tempfile.mkdtemp())
        self.p.start()
        self.addCleanup(self.p.stop)

    def test_road_and_emblem(self):
        from acr_daily import licencemap
        self.assertEqual(licencemap.length_of('L5 R4 long L4'), 596)    # (as ACR Remixer makes it; the server's too)
        if licencemap.Image is None:
            self.skipTest('no Pillow')
        a = licencemap.road('200 R3 80', 300, 120, grid=True)
        self.assertTrue(a and a.endswith('.png'))
        with licencemap.Image.open(a) as im:
            self.assertEqual(im.size, (300, 120))
        self.assertEqual(licencemap.road('200 R3 80', 300, 120, grid=True), a, 'the same file again')
        self.assertNotEqual(licencemap.road('200 L3 80', 300, 120, grid=True), a)
        for tier in range(1, 6):
            e = licencemap.emblem(tier, 52)
            with licencemap.Image.open(e) as im:
                self.assertEqual(im.size, (52, 52))


class BrokenCar(unittest.TestCase):
    """A few tests start with the car already broken (the user, 7 Dec 2026): the damage said on the page, and kept for the
    mod (ingame-startdamage.txt, drive.lua pending_damage) for every start of that rally; any other stage: none."""

    def setUp(self):
        self.p = mock.patch.object(settings, 'DIR', tempfile.mkdtemp())
        self.p.start()
        self.addCleanup(self.p.stop)

    def test_words(self):
        self.assertEqual(licences.damage_words({'Radiator': 45, 'Engine': 55.4, 'GearBox': 50}),
                         'ENGINE 55 % · GEARBOX 50 % · RADIATOR 45 %')
        self.assertEqual(licences.damage_words(None), '')

    def test_the_file_for_the_mod(self):
        import os
        from acr_daily import ingamedrive, ttui
        p = os.path.join(settings.DIR, ingamedrive.START_DAMAGE_FILE)
        with mock.patch('time.time', return_value=1765100000):
            line = ingamedrive.pending_damage('Fiat131Abarth', 'SGNAA0375C8Saverne', {'Engine': 55, 'GearBox': 140, 'x y': 3})
        self.assertEqual(line, 'ACRDAMAGE 1 1765100000 Fiat131Abarth SGNAA0375C8Saverne Engine=55 GearBox=100')
        with open(p, encoding='ascii') as f:
            self.assertEqual(f.read(), line)
        # DRIVE on a stage whose car is whole: the file goes
        ttui.TimeTrialUI._tt_start_damage(None, {'carId': 'Fiat131Abarth', 'stageId': 'SGNFFFFFFFFSaverne', 'damage': None})
        self.assertFalse(os.path.exists(p))

    def test_the_page_says_so(self):
        t = test(2)
        t['damage'] = {'Engine': 55}
        data = {'licences': [dict(DATA['licences'][0], tests=[test(1, 'bronze'), t])], 'remixer': '0.4.5'}
        ig = Ig()
        ig.app.licences.data = data
        ig.mem('career')['test'] = 'rookie-02'
        words = str(ig_career.page(ig))
        self.assertIn('Your car starts this test damaged: ENGINE 55 %.', words)
        self.assertNotIn('BROKEN', words)                 # (read as a broken stage: the damage is in its words)
        self.assertIn('ENGINE 55 %', words)
