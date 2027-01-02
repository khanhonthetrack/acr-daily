"""The live gap to the leader on an event's stage, from their splits and the paces seen (eventgap.py)."""
import os
import sys
import time
import unittest
from types import SimpleNamespace

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from acr_daily import eventgap, ghostcars, ig_watch  # noqa: E402
from acr_daily.route import Route  # noqa: E402
from acr_daily.watch import Watch  # noqa: E402

ROUTE = Route([[i * 10.0, 0.0] for i in range(401)])              # 4 km, a point every 10 m


def clock(i, f=1.0):
    """ms at route index i: twice as slow through the first half of each kilometre (twisty, then fast)."""
    k, m = divmod(i, 100)
    return f * (k * 75000 + (min(m, 50) * 1000 + max(0, m - 50) * 500))


def car(f=1.0, upto=400, since=0, sid='a'):
    d = SimpleNamespace(id=1, sid=sid, name='A', car='', run=5, standing=False, pre=False, over=False, born=0.0, fin_ms=None)
    d.trace = ghostcars.GhostTrace({'samples': [[clock(i, f), i * 10.0, 0.0, 0.0, 0, 0, 0] for i in range(since, upto + 1)]})
    d.i = upto
    d.pose = lambda now: (d.i * 10.0, 0.0, 0.0, 0.0, 0.0, 0.0)
    d.clock_now = lambda now: clock(d.i, f)
    return d


def row(sid, total, splits, **kw):
    return {'steamId': sid, 'stages': [None, dict({'timeMs': total, 'totalMs': total, 'liveSplits': splits}, **kw)]}


LEAD = row('lead', 300000, [75000, 150000, 225000])


class Gap(unittest.TestCase):
    def watch(self, standings):
        app = SimpleNamespace(lr_data={('wrs', 1): {'queues': [[], [{'steamId': 'lead', 'name': 'L', 'timeMs': 300000}]],
                                                   'standings': standings}})
        w = Watch(app)
        w.kind, w.slot, w.on = 'event', 2, True
        w.event = {'eventId': 7, 'kind': 'live', 'session': ('wrs', 1), 'live': [], 'board': None,
                   'judge': SimpleNamespace(route=ROUTE, ghost=None)}
        ig_watch.ranked_board(app, w.event, 2)
        return w

    def drive(self, w, d, upto):
        for i in range(0, upto + 1):
            d.i = i
            at = w.where(d, 1.0)
        return at

    def test_exact_at_the_splits_and_held_till_a_pace_is_known(self):
        w = self.watch([LEAD])
        d = car(1.1, 160)
        self.assertIsNone(self.drive(w, d, 60)['gap'], 'before the first split: not known, never a guess')
        self.assertAlmostEqual(self.drive(w, d, 160)['gap'], 7500, delta=2)      # (10 % slower: 7.5 s at 25 %)

    def test_live_between_the_splits_once_a_car_was_seen_there(self):
        w = self.watch([LEAD])
        self.drive(w, car(1.05, sid='b'), 400)                   # (another car, 5 % slower, seen over the whole stage)
        d = car(1.02)
        for i in (30, 60, 130, 250, 399):
            d.__dict__.pop('_pace', None)
            d.i = i
            self.assertAlmostEqual(w.where(d, 1.0)['gap'], clock(i) * 0.02, delta=60, msg=str(i))

    def test_a_pace_too_far_from_the_leaders_is_not_used(self):
        w = self.watch([LEAD])
        self.drive(w, car(1.3, sid='b'), 400)
        d = car(1.1, 60)
        self.assertIsNone(w.where(d, 1.0)['gap'])

    def test_seen_from_the_middle_only_whole_parts_count(self):
        w = self.watch([LEAD])
        d = car(1.0, sid='b')
        for i in range(150, 401):
            d.i = i
            w.where(d, 1.0)
        self.assertEqual([len(p) for p in w.held()['paces'].parts], [0, 0, 1, 1])

    def test_the_last_part_ends_with_their_clock(self):
        w = self.watch([LEAD])
        d = car(1.0, sid='b')
        d.fin_ms = clock(398)                        # (the clock stops 20 m before the route's last point)
        self.drive(w, d, 399)
        self.assertEqual([len(p) for p in w.held()['paces'].parts], [1, 1, 1, 1])
        self.assertEqual(w.held()['paces'].parts[3][0][0], clock(398) - clock(300))

    def test_a_new_leader_and_times_kept_from_this_viewer(self):
        w = self.watch([LEAD])
        first = w.judge().ghost
        ig_watch.ranked_board(w.app, w.event, 2)
        self.assertIs(w.judge().ghost, first, 'the same leader: kept')
        w.app.lr_data[('wrs', 1)]['standings'] = [LEAD, row('new', 290000, [72000, 145000, 217000])]
        ig_watch.ranked_board(w.app, w.event, 2)
        self.assertEqual(w.judge().ghost.times, [0, 72000, 145000, 217000, 290000])
        w.app.lr_data[('wrs', 1)]['standings'] = []
        ig_watch.ranked_board(w.app, w.event, 2)
        self.assertIsNone(w.judge().ghost)

    def test_who_leads(self):
        lead = eventgap.leader
        self.assertEqual(lead([LEAD, row('b', 290000, [1, 2, 3], retired=True)], 1)[0], 'lead')
        self.assertIsNone(lead([LEAD, row('b', 290000, None)], 1), 'the leader without splits: no gap to another')
        self.assertIsNone(lead([LEAD], 0))
        self.assertEqual(lead([row('p', 300000, [75000, 150000, 305000], totalMs=310000)], 1)[1][-1], 310000)
        self.assertIsNone(lead([row('x', 300000, [75000, 75000, 225000])], 1))

    def test_the_splits_panel(self):
        w = self.watch([LEAD])
        d = car(1.1, 210)
        got = w.splits_of(d, time.monotonic())
        self.assertEqual([x['best'] for x in got], [75000, 150000, 225000, 300000])
        self.assertEqual([x['gap'] and round(x['gap']) for x in got], [7500, 15000, None, None])


if __name__ == '__main__':
    unittest.main()
