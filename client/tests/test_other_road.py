"""Semetín in two versions under one name (issue #252): said on the start line, before the clock makes it a run that won't count."""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))

from acr_daily import judge  # noqa: E402
from acr_daily.app import App  # noqa: E402
from acr_daily.telemetry import Frame  # noqa: E402

START = (-3836.9, -845.2)                       # (our route's first point; the newer version's start, from report #848, below)
NEWER = (-3772.9, -643.7)
CH = {'track': 'Barum Czech Rally Zlín Tam', 'car': 'Skoda Fabia RS Rally2', 'stageId': 'SemetinFull'}


def at(xy, clock=0, n=1, speed=0.0):
    return Frame(100.0 + n * 0.05, 9000 + n, clock, xy[0], xy[1], speed, CH['car'], CH['track'])


class OtherRoad(unittest.TestCase):
    def judge(self, **ch):
        j = judge.Judge(dict(CH, route=[list(START), [START[0] + 300, START[1]], [START[0] + 900, START[1]]], **ch))
        return j

    def test_the_other_version_on_the_start_line(self):
        j = self.judge()
        for n in range(3):
            j.feed(at(NEWER, n=n))
        self.assertEqual((j.state, j.other_road), ('armed', 211))
        head, points, kind = App.other_road_alert(j)
        self.assertEqual((head, kind), ("THIS RUN WON'T COUNT", 'stop'))
        self.assertIn('211 m', points[0])
        self.assertEqual(App.other_road_alert(j, dnf=True)[0], 'THIS RUN WILL BE A DNF')
        j.feed(at(NEWER, clock=50, n=4, speed=5.0))
        self.assertEqual(j.state, 'invalid')

    def test_the_right_one_and_any_other_stage_say_nothing(self):
        for j, where in ((self.judge(), START), (self.judge(stageId='AlsaceS4SaverneFullForward'), NEWER)):
            for n in range(3):
                j.feed(at(where, n=n))
            self.assertEqual((j.state, j.other_road, App.other_road_alert(j)), ('armed', None, None))

    def test_driving_past_it_to_the_start_is_not_it(self):
        j = self.judge()
        for n in range(3):
            j.feed(at(NEWER, n=n, speed=40.0))
        self.assertIsNone(j.other_road)


if __name__ == '__main__':
    unittest.main()
