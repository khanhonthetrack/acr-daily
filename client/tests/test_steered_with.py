"""What a run was steered with, by the game's own controls (main.lua STEERING, ingamehud.ModPulse.steering, assists.Noted):
the user drove one run with the wheel, then with the keys, 29 Dec 2026, and controller.py alone said "wheel" for all of it."""
import os
import subprocess
import sys
import unittest
from types import SimpleNamespace as NS
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from acr_daily import assists, controller, ingamehud  # noqa: E402
from acr_daily.app import App  # noqa: E402
from test_mod_ghostload import LUA, SCRIPTS  # noqa: E402


def line(tail):
    return ('CAM 5 1.00 2.00 3.00 0.1000 0.2000 0.3000 60.0000 5 M weekend 5' + tail).ljust(259) + '\n'


class TheMod(unittest.TestCase):
    @unittest.skipUnless(LUA, 'no Lua here')
    def test_rules(self):
        r = subprocess.run([LUA, os.path.join(HERE, 'test_mod_steering.lua'), os.path.join(SCRIPTS, 'main.lua')],
                           capture_output=True, text=True, timeout=60)
        self.assertEqual((r.returncode, r.stdout.strip()), (0, 'ok'), r.stdout + r.stderr)


class Read(unittest.TestCase):
    def test_the_line(self):
        with mock.patch.object(controller, 'oem_name', return_value=''), mock.patch.object(ingamehud, '_wheels', {}):
            for said, want in ((' T k 5', 'keyboard'), (' T p 5', 'gamepad'), (' T - 5', ''), (' T w 5', 'wheel'),
                               (' T w046DC29A 5', 'wheel'), (' T w054C0CE6 5', 'gamepad'),      # (a DualSense bound as a wheel)
                               ('', None), (' T w046DC29A', None), (' T x 5', None), (' K 13 5', None)):
                self.assertEqual(ingamehud.ModPulse._steering_of(line(said)), want, said)

    def test_the_car_the_player_sits_in(self):
        """"B <name>" (main.lua LOOK.car): a replay in a mod's car needs its id, which the telemetry and the save don't say."""
        of = ingamehud.ModPulse._car_of
        self.assertEqual(of(line(' K 12 5 T k 5 B FordFocusWRC06 5')), 'FordFocusWRC06')
        self.assertEqual((of(line(' T k 5')), of(line(' B FordFocusW'))), (None, None))

    def test_the_longest_line_is_read_whole(self):
        s = '1234567'
        long = ('CAM %s -381234.56 -381234.56 -381234.56 -179.1234 -179.1234 -179.1234 100.1234 %s M weekend %s N 1 %s S 11111111 %s '
                'A 111111 %s V 1111 %s P 1200000 0 %s C 1 %s K 13 %s T w046DC29A %s G 10 %s' % ((s,) * 12))
        self.assertLessEqual(len(long), 259, "the mod's line: nothing of a longer one left behind it")
        g = ingamehud.camera_groups(long.split())
        self.assertEqual((g['T'], g['G'], g['K']), (['w046DC29A'], ['10'], ['13']))


class Noted(unittest.TestCase):
    def run_of(self, *parts):
        n, t = assists.Noted(), 0.0
        n.steering = mock.Mock(result=lambda: 'by its steering')
        for said, seconds in parts:
            for _i in range(int(seconds * 20)):
                t += 0.05
                n.steered(0.1, now=t, said=said)
        return n

    def test_the_one_used_longest(self):
        self.assertEqual(self.run_of(('wheel', 60), ('keyboard', 90)).result()['controller'], 'keyboard')
        self.assertEqual(self.run_of(('wheel', 60), ('keyboard', 20), ('', 100)).result()['controller'], 'wheel')

    def test_the_old_way_only_where_the_game_says_nothing(self):
        n = self.run_of(('wheel', 60))
        n.steering.note.assert_not_called()
        for said, looks in ((None, 600), ('', 400)):             # (its controls read, none moved: from QUIET_S on)
            n = self.run_of((said, 30))
            self.assertAlmostEqual(n.steering.note.call_count, looks, delta=2)
            self.assertEqual(n.result()['controller'], 'by its steering')
        self.assertEqual(self.run_of((None, 30), ('wheel', 3)).result()['controller'], 'by its steering', 'a moment is no word')

    def test_no_helper_process_while_the_game_says_it(self):
        with mock.patch.object(controller, 'Steering') as made:
            n = assists.Noted()
            for i in range(200):
                n.steered(0.1, now=i / 20.0, said='wheel' if i > 80 else '')
            made.assert_not_called()
        self.assertEqual(n.result()['controller'], 'wheel')

    def test_a_pause_is_not_driving(self):
        n = assists.Noted()
        n.steered(0, now=0, said='wheel')
        n.steered(0, now=600, said='wheel')
        for i in range(200):
            n.steered(0, now=600 + i / 20.0, said='keyboard')
        self.assertEqual(n.result()['controller'], 'keyboard')

    def test_from_the_pulse_into_the_result(self):
        pulse = NS(aids=lambda: None, dash=lambda: None, camera=lambda: None, steering=lambda: 'gamepad')
        app = NS(_pulse=lambda: pulse, _watch_rules=lambda holder, j, evs, rules: [])
        holder, j, now = {}, NS(state='armed', result=None), [0.0]
        watch, f = App._watch_run.__get__(app), NS(speed=80, steer=0.2)
        with mock.patch.object(assists.time, 'monotonic', lambda: now[0]):
            watch(holder, j, ['start'], {}, f)
            j.state = 'running'
            for _i in range(200):
                now[0] += 0.05
                watch(holder, j, [], {}, f)
            j.state, j.result = 'finished', {}
            watch(holder, j, ['finished'], {}, f)
        self.assertEqual(j.result['assists']['controller'], 'gamepad')


if __name__ == '__main__':
    unittest.main()
