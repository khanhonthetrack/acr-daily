"""What a run was driven with (assists.py): ABS, TC and the cockpit view, as the game mod reads them while the stage
clock runs, put into the run's result as it ends (the website's icons: the user, 20 Dec 2026)."""
import os
import sys
import unittest
from types import SimpleNamespace as NS

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from acr_daily import assists  # noqa: E402
from acr_daily.app import App  # noqa: E402


class Noting(unittest.TestCase):
    def test_nothing_read_is_not_known(self):
        n = assists.Noted()
        n.note(None, None, None, now=0)
        self.assertEqual(n.result(), {'abs': None, 'tc': None, 'cockpit': None, 'controller': None})

    def test_an_aid_on_once_is_used(self):
        n = assists.Noted()
        n.note({'abs': 0, 'tc': 0}, {'abs': 0, 'tc': 0}, None, now=0)
        self.assertEqual(n.result()['abs'], False)
        n.note({'abs': 0, 'tc': 0}, {'abs': 0, 'tc': 1}, None, now=1)      # (switched on in the car: its dash)
        n.note({'abs': 0, 'tc': 0}, {'abs': 0, 'tc': 0}, None, now=2)
        self.assertEqual((n.result()['abs'], n.result()['tc']), (False, True))

    def test_cockpit_the_whole_way_and_a_blink_past_another_view(self):
        n = assists.Noted()
        n.note(None, None, {'ok': 1, 'cam': assists.CINE}, now=0)         # (the countdown's fly-by: neither)
        self.assertIsNone(n.result()['cockpit'])
        n.note(None, None, {'ok': 1, 'cam': 3}, now=1)
        n.note(None, None, {'ok': 0, 'cam': 6}, now=2)                    # (cycling past the chase view)
        n.note(None, None, {'ok': 1, 'cam': 2}, now=2.3)
        self.assertIs(n.result()['cockpit'], True)
        n.note(None, None, {'ok': 0, 'cam': 0}, now=3)
        n.note(None, None, {'ok': 0, 'cam': 0}, now=3 + assists.OUTSIDE_S)
        n.note(None, None, {'ok': 1, 'cam': 3}, now=9)
        self.assertIs(n.result()['cockpit'], False, 'driven in the bumper view for a while')


class Judge(object):
    def __init__(self):
        self.state, self.result = 'armed', None


class IntoTheResult(unittest.TestCase):
    def test_noted_while_the_clock_runs_and_put_into_the_result(self):
        pulse = NS(aids=lambda: {'abs': 1, 'tc': 0}, dash=lambda: None, camera=lambda: {'ok': 1, 'cam': 3})
        app = NS(_pulse=lambda: pulse, _watch_rules=lambda holder, j, evs, rules: [])
        holder, j = {}, Judge()
        watch = App._watch_run.__get__(app)
        self.assertEqual(watch(holder, j, ['start'], {}), [])
        j.state = 'running'
        watch(holder, j, [], {})
        j.state, j.result = 'finished', {'status': 'finished'}
        watch(holder, j, ['finished'], {})
        self.assertEqual(j.result['assists'], {'abs': True, 'tc': False, 'cockpit': True, 'controller': None})
        self.assertIsNone(holder['assists'], 'one run each')

    def test_a_dnf_for_a_rule_broken_carries_them_too(self):
        pulse = NS(aids=lambda: None, dash=lambda: None, camera=lambda: {'ok': 0, 'cam': 6})
        j = Judge()

        def rules(holder, j_, evs, r):
            if j_.state == 'running' and not evs:
                j_.state, j_.result = 'dnf', {'status': 'dnf'}
                return ['dnf']
            return []
        app = NS(_pulse=lambda: pulse, _watch_rules=rules)
        watch = App._watch_run.__get__(app)
        holder = {}
        watch(holder, j, ['start'], {})
        j.state = 'running'
        self.assertEqual(watch(holder, j, [], {}), ['dnf'])
        self.assertEqual(j.result['assists'], {'abs': None, 'tc': None, 'cockpit': None, 'controller': None})


if __name__ == '__main__':
    unittest.main()
