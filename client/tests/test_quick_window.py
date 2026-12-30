"""The window stays quick (30 Dec 2026: DOWNLOADS stood still for a third of a second, twice a second; TRACKS came up after four)."""
import os
import sys
import tempfile
import threading
import time
import tkinter as tk
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))

from acr_daily import community, ghosts, homeui, judge, route, stagelist  # noqa: E402
from acr_daily.few import Few  # noqa: E402
from acr_daily.tiles import Tile  # noqa: E402
from acr_daily.trackfilter import put  # noqa: E402


class LookedAtOnce(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.game, self.mods = d.name, community.mods_dir(d.name)
        os.makedirs(os.path.join(self.mods, 'Rally'))
        self.write('Rally/Hill_P.ucas', b'x' * 7)
        self.man = {'files': [{'name': 'Hill_P.ucas', 'size': 7}, {'name': 'Hill_P.utoc', 'size': 1}]}

    def write(self, n, data):
        with open(os.path.join(self.mods, n), 'wb') as f:
            f.write(data)

    def test_mods_looked_through_once_for_all_the_rows(self):
        with mock.patch.object(community.os, 'walk', side_effect=os.walk) as walk:
            for _i in range(40):
                self.assertTrue(community.copy_in(self.game, self.man, fresh=False))
        self.assertLessEqual(walk.call_count, 1)

    def test_a_file_that_comes_or_goes_is_seen_at_once(self):
        self.assertTrue(community.copy_in(self.game, self.man, fresh=False))
        time.sleep(0.05)                                     # (Windows' clock for files goes in steps of 16 ms)
        os.remove(os.path.join(self.mods, 'Rally', 'Hill_P.ucas'))
        self.assertFalse(community.copy_in(self.game, self.man, fresh=False))
        self.write('Hill_P.ucas', b'y' * 7)
        self.assertTrue(community.copy_in(self.game, self.man, fresh=False))

    def test_what_installs_and_removes_never_asks_the_kept_one(self):
        self.assertTrue(community.copy_in(self.game, self.man, fresh=False))
        with open(os.path.join(self.mods, 'Rally', 'Hill_P.ucas'), 'ab') as f:       # (its size alone: no folder changed)
            f.write(b'z')
        self.assertFalse(community.copy_in(self.game, self.man))

    def test_the_record_is_read_again_when_it_changed(self):
        community._save_installed(self.game, {'a': {'version': '1'}})
        self.assertEqual(list(community.record(self.game)), ['a'])
        community._save_installed(self.game, {'a': {'version': '1'}, 'bb': {'version': '2'}})
        self.assertEqual(sorted(community.record(self.game)), ['a', 'bb'])

    def test_an_index_is_read_again_when_it_changed(self):
        p = os.path.join(self.mods, 'L_P.utoc')
        t = next(iter(stagelist.TABLES))
        self.write('L_P.utoc', b'..')
        self.assertEqual(stagelist._tables_in(p), [])
        self.write('L_P.utoc', b'....' + stagelist._CHUNKS[t])
        self.assertIn(t, stagelist._tables_in(p))


class AFewAtATime(unittest.TestCase):
    def test_never_more_than_asked_and_all_of_them_done(self):
        few, now, most, done, lock = Few(2), [0], [0], [], threading.Lock()

        def job(i):
            with lock:
                now[0] += 1
                most[0] = max(most[0], now[0])
            time.sleep(0.005)
            with lock:
                now[0] -= 1
                done.append(i)
            if i == 3:
                raise ValueError('its own trouble')
        for i in range(20):
            few.put(lambda i=i: job(i))
        end = time.monotonic() + 5
        while (len(done) < 20 or few._running) and time.monotonic() < end:
            time.sleep(0.005)
        self.assertEqual((sorted(done), few._running), (list(range(20)), 0))
        self.assertLessEqual(most[0], 2)


class Runs(unittest.TestCase):
    def test_nearest_as_it_was(self):
        import math
        import random
        rnd = random.Random(4)
        pts = [(math.cos(i / 9) * i, math.sin(i / 11) * i) for i in range(400)]
        r = route.Route(pts)

        def old(x, z, hint):
            best, bd = 0, float('inf')
            if hint is not None:
                for i in range(max(0, hint - 20), min(len(pts) - 1, hint + 80) + 1):
                    d = (pts[i][0] - x) ** 2 + (pts[i][1] - z) ** 2
                    if d < bd:
                        best, bd = i, d
                if bd <= 3600:
                    return best, math.sqrt(bd)
            for i, p in enumerate(pts):
                d = (p[0] - x) ** 2 + (p[1] - z) ** 2
                if d < bd:
                    best, bd = i, d
            return best, math.sqrt(bd)
        for _i in range(300):
            x, z, hint = rnd.uniform(-400, 400), rnd.uniform(-400, 400), rnd.choice([None, rnd.randrange(400), 399, 0])
            a, b = r.nearest(x, z, hint), old(x, z, hint)
            self.assertEqual(a[0], b[0])
            self.assertAlmostEqual(a[1], b[1])

    def test_worked_out_aside_it_is_the_same_run(self):
        ch = {'id': 'x', 'route': [[i * 5, 0] for i in range(300)], 'penaltyMs': 0}
        j = judge.Judge(ch)
        trace = [[i * 100, i * 5, 1] for i in range(300)]
        a, b = ghosts.GhostSet(j.route, 0), ghosts.GhostSet(j.route, 0)
        a.add(1, 'Ann', trace)
        b.put(1, b.make('Ann', trace))
        b.put(2, b.make('Ben', None))
        self.assertEqual((a.runs[1].g.at, list(b.runs)), (b.runs[1].g.at, [1]))
        j.set_ghost(trace, j.make_ghost(trace))
        made = j.ghost.at
        j.set_ghost(trace)
        self.assertEqual(made, j.ghost.at)
        j.set_ghost(None)
        self.assertIsNone(j.ghost)


class Behind(unittest.TestCase):
    def test_home_is_not_drawn_behind_the_launcher(self):
        class H(homeui.HomeUI if hasattr(homeui, 'HomeUI') else object):
            home_box, home_view, start_hidden, _home_tiles = mock.Mock(), True, False, {}
        h = H()
        t = mock.Mock(spec_set=['render', 'min_h', 'spec', '_w'], min_h=0, spec={}, _w=5)
        h._home_tiles = {'x': t}
        h._home_spec = h._home_tile_spec = lambda key: {}
        h.launcher = mock.Mock(on=True)
        h._render_home()
        h._home_sized(600)
        t.render.assert_not_called()
        h.launcher.on = False
        h._home_sized(600)
        h._render_home()
        self.assertEqual(t.render.call_count, 2)
        h.launcher, h.start_hidden = None, True
        h._render_home()
        self.assertEqual(t.render.call_count, 2, 'nor before the launcher is there, as the app starts')

    def test_a_cards_new_size_waits_until_it_is_seen(self):
        try:
            root = tk.Tk()
        except tk.TclError:
            self.skipTest('no display')
        self.addCleanup(root.destroy)
        t = Tile(root)
        t.frame.pack(fill='x')
        root.geometry('300x200')
        root.update()
        with mock.patch.object(Tile, 'render', autospec=True, side_effect=lambda self, spec, width=None: setattr(self, '_w', width or self._width())) as render:
            t.spec = {}
            with mock.patch.object(Tile, 'covered', staticmethod(lambda: True)):
                root.geometry('500x200')
                root.update()
                render.assert_not_called()
            Tile.uncover()
            self.assertEqual(render.call_count, 1)
            Tile.uncover()
            self.assertEqual(render.call_count, 1)

    def test_a_label_told_the_same_again_is_left_alone(self):
        w = mock.Mock(spec=['configure'])
        put(w, text='a', fg='b')
        put(w, text='a', fg='b')
        put(w, text='c', fg='b')
        self.assertEqual(w.configure.call_count, 2)


if __name__ == '__main__':
    unittest.main()
