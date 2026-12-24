"""WATCH's FREE CAM (the user, 16 Dec 2026): flown like a drone, on nobody; everyone's name shown; the nearest driver's
car the one heard; LEFT / RIGHT over to the next driver; F to it and back."""
import os
import shutil
import subprocess
import tempfile
import time
import types
import unittest

from acr_daily import ghostui, watch as W

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.join(HERE, '..', '..', 'mod', 'ACRDailyGhosts', 'Scripts')


def driver(i, x, z):
    d = types.SimpleNamespace(id=i, name='D%d' % i, sid=str(i), car='Car', standing=False, pre=False, run=1)
    d.pose = lambda now: (x, 5.0, z, 0, 0, 0)
    return d


class FreeCam(unittest.TestCase):
    def setUp(self):
        self.w = W.Watch(types.SimpleNamespace(s={}, dailies={}, tt={}))
        self.w.on = True
        self.ds = [driver(1, 0, 0), driver(2, 500, 0), driver(3, 1000, 0)]
        self.w.drivers = lambda: self.ds

    def free(self):
        self.w.cam = W.CAMS.index('free')

    def test_f_goes_to_it_and_back(self):
        self.w.cam = W.CAMS.index('heli')
        self.assertTrue(self.w.key('free'))
        self.assertEqual(self.w.cam_name(), 'free')
        self.w.key('free')
        self.assertEqual(self.w.cam_name(), 'heli')

    def test_one_up_from_auto(self):
        self.w.key('up')
        self.assertTrue(self.w.free())
        self.w.key('free')
        self.assertEqual(self.w.cam_name(), 'auto')

    def test_the_nearest_to_the_camera_is_the_one_heard(self):
        self.free()
        self.w.cam_at = (480.0, 40.0, 10.0)
        self.assertEqual(self.w.followed().id, 2)
        self.w.cam_at = (740.0, 40.0, 10.0)                  # (as near to 3: 2 keeps it, no swapping back and forth)
        self.assertEqual(self.w.followed().id, 2)
        self.w.cam_at = (900.0, 40.0, 10.0)
        self.assertEqual(self.w.followed().id, 3)
        self.ds = []
        self.assertIsNone(self.w.followed())

    def test_right_flies_over_to_the_next_driver(self):
        self.free()
        self.w.cam_at = (0.0, 40.0, 0.0)
        self.assertEqual(self.w.followed().id, 1)
        before = self.w.cam_word()
        self.w.key('right')
        self.assertNotEqual(self.w.cam_word(), before, 'the mod is told to move over')
        self.assertEqual(self.w.followed().id, 2, 'theirs until the camera has got there')
        self.w._hop_until = time.monotonic() - 1
        self.w.cam_at = (495.0, 10.0, 0.0)
        self.assertEqual(self.w.followed().id, 2)

    def test_others_cameras_as_before(self):
        self.assertEqual(self.w.cam_word(), 'auto')
        self.w.cam_at = (1000.0, 0, 0)
        self.assertEqual(self.w.followed().id, 1, 'the camera\'s place says nothing outside FREE CAM')

    def test_cars_round_the_camera_go_into_the_game(self):
        self.free()
        self.w.cam_at = (3000.0, 60.0, 0.0)
        g = ghostui.GhostOverlay.__new__(ghostui.GhostOverlay)
        g.app = types.SimpleNamespace(watch=self.w)
        g._watching = lambda: True
        cars = [('L%d' % i, (x, 0, 0, 0, 0, 0), '#fff', 'D', True, ('c', None)) for i, x in ((1, 0), (2, 2900), (3, 3100))]
        self.w.ghost_id = lambda: 'L1'
        f = types.SimpleNamespace(x=0, y=0, z=0)
        self.assertEqual({c[0] for c in g._real_cars(f, cars, {})}, {'L1', 'L2', 'L3'})


class FreeCamLua(unittest.TestCase):
    """freecam.lua flown with a made-up player controller, when a Lua interpreter is at hand."""

    LUA = next((x for x in (shutil.which('lua'), shutil.which('texlua'), r'D:\MiKTeX\miktex\bin\x64\texlua.exe')
                if x and os.path.exists(x)), None)

    @unittest.skipUnless(LUA, 'no Lua interpreter')
    def test_flies(self):
        test = os.path.join(HERE, 'test_freecam.lua')
        r = subprocess.run([self.LUA, test, os.path.join(SCRIPTS, 'freecam.lua')], capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn('ok', r.stdout)

    @unittest.skipUnless(LUA, 'no Lua interpreter')
    def test_the_mod_still_compiles(self):
        """(main.lua's main chunk is at Lua's 200 locals: one more and the game has no mod at all)"""
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, 'c.lua')
            with open(p, 'w') as f:
                f.write('for i = 1, #arg do local ok, e = loadfile(arg[i]) if not ok then print(e) os.exit(1) end end print("ok")')
            files = [os.path.join(SCRIPTS, n) for n in ('main.lua', 'freecam.lua', 'appui.lua', 'pacenotes.lua')]
            r = subprocess.run([self.LUA, p] + files, capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)


if __name__ == '__main__':
    unittest.main()
