"""TV between the dailies by NEXT STAGE, and RANKED TV (the user, 1 Dec 2026: "learn how to switch dailies without going
back to the menu ... a full tv mode for ranked ... When everything finishes ... conclude the event")."""
import random
import unittest
from types import SimpleNamespace

from acr_daily import commentator as cm
from acr_daily import ig_rtv, ig_tv


def q(state, **k):
    return dict({'state': state, 'name': 'X', 'steamId': '1'}, **k)


class DailyTvMoves(unittest.TestCase):
    def test_the_other_daily_by_next_stage(self):
        t = {'plan': [1, 2, 1, 2, 1, 2], 'stage': 0}
        self.assertTrue(ig_tv._next_is(t, 2))
        self.assertFalse(ig_tv._next_is(t, 1))
        self.assertFalse(ig_tv._next_is(dict(t, stage=5), 1))           # (its stages used up: the menu then)
        self.assertFalse(ig_tv._next_is({}, 2))

    def test_the_move_sends_nextstage_and_watches_the_other_daily(self):
        started = []
        w = SimpleNamespace(on=True, kind='daily', slot=1, rows=lambda now: [],
                            start=lambda kind, slot, **k: started.append((kind, slot)))
        a = SimpleNamespace(dailies={1: {'live': []}, 2: {'live': [{'name': 'Kalle', 'state': 'live'}]}}, watch=w,
                            _pulse=lambda: SimpleNamespace(in_menus=lambda: False))
        a.tv = {'on': True, 'slot': 1, 'plan': [1, 2, 1, 2], 'stage': 0, 'empty_at': None,
                'move': {'to': 2, 'at': 0.0, 'phase': 'notice', 'name': 'Kalle'}}
        ig = SimpleNamespace(app=a, cmd={'n': 3, 'do': None})
        from unittest import mock
        with mock.patch.object(ig_tv, '_talking', lambda now: False):
            ig_tv._move_on(ig, a.tv, a.tv['move'], 20.0)
        self.assertEqual(ig.cmd, {'n': 4, 'do': 'nextstage'})
        self.assertEqual((a.tv['slot'], a.tv['stage'], a.tv['move']), (2, 1, None))
        self.assertEqual(started, [('daily', 2)])
        self.assertTrue(w.tv)


class WatchRallyNotThePlayers(unittest.TestCase):
    def test_tvs_rally_remembered_and_forgotten(self):
        import os
        import tempfile
        from acr_daily import ingamedrive
        with tempfile.TemporaryDirectory() as d:
            f = os.path.join(d, 'w.json')
            ingamedrive.note_setup({'stages': [{'track': 'A'}, {'track': 'B'}]}, True, path=f)
            self.assertTrue(ingamedrive.watch_rally({'stages': [{'stage': 'A'}, {'stage': 'B'}], 'done': 1}, path=f))
            self.assertFalse(ingamedrive.watch_rally({'stages': [{'stage': 'A'}], 'done': 0}, path=f))
            ingamedrive.note_setup({'stages': [{'track': 'A'}, {'track': 'B'}]}, False, path=f)   # (my own DRIVE)
            self.assertFalse(os.path.exists(f))
            self.assertFalse(ingamedrive.watch_rally({'stages': [{'stage': 'A'}, {'stage': 'B'}]}, path=f))

    def test_tv_waits_for_watch_anyway(self):
        a = SimpleNamespace(dailies={}, watch=SimpleNamespace(on=False))
        a.tv = {'on': True, 'slot': 1, 'move': None, 'empty_at': None, 'asked': 100.0}
        ig = SimpleNamespace(app=a)
        from unittest import mock
        with mock.patch('acr_daily.ig_daily.refresh_live', lambda ig, k: None):
            ig_tv.tick(ig, now=150.0)
            self.assertTrue(a.tv['on'])                                    # (the question still open)
            ig_tv.tick(ig, now=100.0 + ig_tv.ASK_S + 1)
            self.assertFalse(a.tv['on'])                                   # (not answered: TV over)


class RankedTv(unittest.TestCase):
    def view(self, standings, queues=None, n=3):
        return {'event': {'stages': [{}] * n}, 'standings': standings, 'queues': queues or [[], [], []],
                'phase': 'running', 'now': 0}

    def test_over_when_everyone_has_a_time_or_is_out(self):
        self.assertFalse(ig_rtv.over(self.view([{'status': 'running', 'done': 2}, {'status': 'finished', 'done': 3}])))
        self.assertTrue(ig_rtv.over(self.view([{'status': 'dnf', 'done': 1}, {'status': 'finished', 'done': 3}])))
        self.assertTrue(ig_rtv.over(dict(self.view([{'status': 'running'}]), resultsOut=True)))
        self.assertFalse(ig_rtv.over(self.view([])))
        self.assertTrue(ig_rtv.special('santa12'))
        self.assertFalse(ig_rtv.special('junior'))

    def test_moves_on_to_the_stage_someone_drives(self):
        v = self.view([], queues=[[], [q('driving')], []])
        self.assertEqual(ig_rtv.driving(v, 2)[0]['state'], 'driving')
        self.assertFalse(ig_rtv.due(v, 1, 0))
        v2 = self.view([], queues=[[q('waiting', turnAt=60000)], [], []])
        self.assertTrue(ig_rtv.due(v2, 1, 0))

    def booth(self, events):
        b = cm.Bank('xx', folder='.')
        for e in events:
            b.by_event[e] = [{'id': e, 'e': e, 'v': 'lead', 't': e, 'f': e + '.mp3', 'ms': 1000}]
        b.voices = {}
        bo = cm.Booth(b, None, None, clock=lambda: 0.0, rnd=random.Random(1))
        bo.welcomed = True
        return bo

    def test_a_new_stage_called_and_the_session_concluded_once(self):
        b = self.booth(['ranked_stage', 'ranked_final_stage', 'ranked_over', 'colour_ranked_over', 'ranked_winner',
                        'ranked_thanks'])
        rk = {'key': ('junior', 1), 'stage': 1, 'stages': 3, 'over': False, 'leader': None}
        self.assertFalse(b._ranked({'ranked': rk}, 0.0))                 # (the first stage: the welcome says it)
        self.assertTrue(b._ranked({'ranked': dict(rk, stage=2)}, 1.0))
        self.assertEqual((b.pending[-1]['event'], b.pending[-1]['vals']), ('ranked_stage', {'STAGE': 2}))
        self.assertTrue(b._ranked({'ranked': dict(rk, stage=3)}, 2.0))
        self.assertEqual(b.pending[-1]['event'], 'ranked_final_stage')
        b.pending = []
        self.assertTrue(b._ranked({'ranked': dict(rk, stage=3, over=True)}, 3.0))
        self.assertEqual([p['event'] for p in b.pending],
                         ['ranked_over', 'colour_ranked_over', 'ranked_winner', 'ranked_thanks'])
        b.pending = []
        self.assertFalse(b._ranked({'ranked': dict(rk, stage=3, over=True)}, 4.0))   # (once)
        self.assertFalse(b._ranked({'ranked': dict(rk, key=('junior', 2), stage=1, over=False)}, 5.0))
        self.assertFalse(b._concluded)                                    # (another session: from its start)


if __name__ == '__main__':
    unittest.main()
