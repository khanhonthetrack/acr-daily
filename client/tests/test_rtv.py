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


class NewDay(unittest.TestCase):
    def test_midnight_sets_up_the_new_days_stage_from_the_menu(self):
        """5 Dec 2026: at midnight UTC TV stayed on yesterday's stage, today's drivers followed off its map."""
        from unittest import mock
        w = SimpleNamespace(on=True, kind='daily', slot=1, on_stage=True, rows=lambda now: [])
        a = SimpleNamespace(dailies={1: {'ch': {'id': '2026-12-04/1'}, 'live': [q('live')]}, 2: {'live': []}},
                            watch=w, _pulse=lambda: SimpleNamespace(in_menus=lambda: False))
        a.tv = {'on': True, 'slot': 1, 'plan': [1, 2, 1], 'stage': 0, 'empty_at': None, 'move': None,
                'cid': '2026-12-04/1'}
        ig = SimpleNamespace(app=a, cmd={'n': 3, 'do': None})
        with mock.patch('acr_daily.ig_daily.refresh_live', lambda ig, k: None), \
                mock.patch.object(ig_tv, '_talking', lambda now: False):
            ig_tv.tick(ig, now=10.0)
            self.assertIsNone(a.tv['move'])                               # (the same day: nothing)
            a.dailies[1]['ch'] = {'id': '2026-12-05/1'}
            ig_tv.tick(ig, now=20.0)
            self.assertTrue(a.tv['move']['newday'])
            ig_tv.tick(ig, now=21.0)
        self.assertEqual(ig.cmd, {'n': 4, 'do': 'menu'})                  # (not NEXT STAGE: yesterday's rally)

    def test_tv_started_on_another_stage_goes_to_the_dailys(self):
        from unittest import mock
        w = SimpleNamespace(on=True, kind='daily', slot=1, on_stage=True, rows=lambda now: [])
        a = SimpleNamespace(dailies={1: {'ch': {'id': '2026-12-05/1', 'track': 'MonteCarlo_PeiraCava'},
                                         'live': [q('live')]}},
                            watch=w, shm=SimpleNamespace(read=lambda: SimpleNamespace(track='Sweden_Vargasen')),
                            _pulse=lambda: SimpleNamespace(in_menus=lambda: False))
        a.tv = {'on': True, 'slot': 1, 'empty_at': None, 'move': None, 'cid': '2026-12-05/1'}
        ig = SimpleNamespace(app=a, cmd={'n': 3, 'do': None})
        with mock.patch('acr_daily.ig_daily.refresh_live', lambda ig, k: None), \
                mock.patch.object(ig_tv, '_talking', lambda now: False), \
                mock.patch('acr_daily.names.same_track', lambda track, ch: track.startswith('MonteCarlo')):
            ig_tv.tick(ig, now=10.0)
            self.assertIsNone(a.tv['move'])                               # (not at once: a moment of loading)
            ig_tv.tick(ig, now=10.0 + ig_tv.WRONG_S)
            self.assertTrue(a.tv['move']['newday'])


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

    def test_the_stages_routes_fetched_before_watching(self):
        from unittest import mock
        from acr_daily import ig_watch
        key = ('sixties', 1)
        got = []
        a = SimpleNamespace(root=None, lr_data={key: {'event': {'stages': [{'track': 'A'}, {'track': 'B'}, {'track': 'C'}],
                                                                 'id': 9, 'cars': [{'id': 'X', 'name': 'X'}]}}},
                            api=SimpleNamespace(route=lambda t: got.append(t) or [[0, 0], [1, 1]]))
        ig = SimpleNamespace(app=a)
        again = []

        class Now:                                                          # (the thread run at once)
            def __init__(self, target, **k):
                self.t = target

            def start(self):
                self.t()
        with mock.patch('threading.Thread', Now), \
                mock.patch.object(ig_watch, '_c', lambda: SimpleNamespace(ui=lambda w, fn: fn())), \
                mock.patch.object(ig_watch, 'start_ranked', lambda ig, k, no, routes_ready=False: again.append(no)):
            self.assertTrue(ig_watch._fetch_routes(ig, key, 2))
        self.assertEqual((got, again), (['B', 'C'], [2]))                  # (from the watched stage on)
        self.assertFalse(ig_watch._fetch_routes(ig, key, 2))               # (here now)
        x = ig_watch._ranked_x(a, key, 2)
        self.assertEqual(x['stage']['route'], [[0, 0], [1, 1]])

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
        car = {'id': 7}
        self.assertFalse(b._ranked({'ranked': rk, 'car': car}, 0.0))     # (the first stage: the welcome says it)
        self.assertFalse(b._ranked({'ranked': dict(rk, stage=2)}, 0.5))  # (still loading: not yet)
        self.assertTrue(b._ranked({'ranked': dict(rk, stage=2), 'car': car}, 1.0))
        self.assertEqual((b.pending[-1]['event'], b.pending[-1]['vals']), ('ranked_stage', {'STAGE': 2}))
        self.assertTrue(b._ranked({'ranked': dict(rk, stage=3), 'studio': 'entry'}, 2.0))
        self.assertEqual(b.pending[-1]['event'], 'ranked_final_stage')
        b.pending = []
        self.assertTrue(b._ranked({'ranked': dict(rk, stage=3, over=True)}, 3.0))
        self.assertEqual([p['event'] for p in b.pending],
                         ['ranked_over', 'colour_ranked_over', 'ranked_winner', 'ranked_thanks'])
        b.pending = []
        self.assertFalse(b._ranked({'ranked': dict(rk, stage=3, over=True)}, 4.0))   # (once)
        self.assertFalse(b._ranked({'ranked': dict(rk, key=('junior', 2), stage=1, over=False)}, 5.0))
        self.assertFalse(b._concluded)                                    # (another session: from its start)

    def test_no_word_of_the_dailies_on_ranked(self):
        b = self.booth([])
        b.bank.by_event['tv_move'] = [
            {'id': 'd', 'e': 'tv_move', 'v': 'lead', 't': "Let's head over to the other daily.", 'f': 'd.mp3', 'ms': 900},
            {'id': 's', 'e': 'tv_move', 'v': 'lead', 't': 'Time to switch stages!', 'f': 's.mp3', 'ms': 900}]
        b.bank.by_event['welcome'] = [
            {'id': 'w', 'e': 'welcome', 'v': 'lead', 't': "Welcome to today's daily.", 'f': 'w.mp3', 'ms': 900}]
        b.bank.scenes = {'sd': {'id': 'sd', 'when': 'any', 'lines': [
            {'id': 'a', 'v': 'lead', 't': 'Predict the winner.', 'f': 'a.mp3', 'sc': 'sd'},
            {'id': 'b', 'v': 'colour', 't': "Of today's daily?", 'f': 'b.mp3', 'sc': 'sd'}]}}
        b.player = SimpleNamespace(play=lambda path, volume: None, stop=lambda: None, busy=False)
        b.ranked_on = True
        said = []
        b.history = None
        for _k in range(20):
            if b._say({'event': 'tv_move', 'prio': 5, 'at': 0.0}, 0.0, 1.0):
                said.append(b.now_line['line']['t'])
            b.now_line = None
        self.assertEqual(set(said), {'Time to switch stages!'})
        self.assertFalse(b._say({'event': 'welcome', 'prio': 5, 'at': 0.0}, 0.0, 1.0))   # (none left: nothing)
        b.last_scene, b.rnd = -1e9, SimpleNamespace(random=lambda: 0.0, choice=random.choice, uniform=random.uniform,
                                                    shuffle=random.shuffle)
        b.when = lambda view, now: {'any'}
        view = {'car': {'id': 7}, 'ranked': {'key': 1}}
        self.assertFalse(b._chat(view, 1000.0))                           # (its only chat speaks of the daily)
        b.ranked_on = False
        self.assertTrue(b._chat(view, 1000.0))
        self.assertTrue(b._say({'event': 'welcome', 'prio': 5, 'at': 0.0}, 0.0, 1.0))      # (a daily's TV: said)
        self.assertIn('ACR Daily TV', 'Welcome to ACR Daily TV!' if cm.DAILY_WORD.search('Welcome to ACR Daily TV!')
                      is None else '')                                       # (the show's own name isn't "a daily")


if __name__ == '__main__':
    unittest.main()


class WrsTv(unittest.TestCase):
    """The World Rally Series' sessions on RANKED TV (16 Dec 2026): two countries, SS6 a rally of its own, SS3 = SS1."""
    KEY = ('wrs001a', 1)
    IDS = ['WalesS3HafrenNorthFullForward', 'WalesS4HafrenSouthFullForward', 'WalesS3HafrenNorthFullForward',
           'GreeceS3ElatiaFullForward', 'GreeceS1ZeliFullForward', 'GreeceS3ElatiaFullForward']

    def view(self, driving=None, **more):
        st = [{'stageId': s, 'track': s, 'name': s} for s in self.IDS]
        st[5]['leg'] = True
        qs = [[] for _ in st]
        for no, sid in driving or ():
            qs[no - 1].append(q('driving', steamId=sid, name='D' + sid))
        return dict({'event': {'id': 9, 'stages': st, 'cars': [{'id': 'Peugeot206WRC', 'name': 'Peugeot 206 WRC'}]},
                     'standings': [], 'queues': qs, 'phase': 'running', 'now': 0}, **more)

    def test_its_rallies(self):
        v = self.view()
        self.assertTrue(ig_rtv.same_rally(v, 1, 3))
        self.assertFalse(ig_rtv.same_rally(v, 3, 4))                        # (Wales, then Greece)
        self.assertTrue(ig_rtv.same_rally(v, 4, 5))
        self.assertFalse(ig_rtv.same_rally(v, 5, 6))                        # (SS6: a rally of its own)

    def test_only_the_stages_of_one_rally_set_up(self):
        from unittest import mock
        from acr_daily import ig_watch, ingamedrive
        for no, want in ((1, 3), (3, 1), (4, 2), (6, 1)):
            a = SimpleNamespace(lr_data={self.KEY: self.view()})
            got = []
            with mock.patch.object(ingamedrive, 'setup_of', lambda stages, *x, **k: got.append(stages) or {}), \
                    mock.patch.object(ig_watch, '_when_ready', lambda ig, fn: None):
                ig_watch.start_ranked(SimpleNamespace(app=a, say=self.fail), self.KEY, no, routes_ready=True)
            self.assertEqual([x['stage'] for x in got[0]], self.IDS[no - 1:no - 1 + want], no)

    def move(self, cur, to):
        from unittest import mock
        w = SimpleNamespace(on=True, kind='event', slot=cur, rows=lambda now: [])
        a = SimpleNamespace(watch=w, _pulse=lambda: SimpleNamespace(in_menus=lambda: False))
        t = {'on': True, 'key': self.KEY, 'empty_at': 1.0, 'move': {'to': to, 'at': 0.0, 'phase': 'notice'}}
        ig = SimpleNamespace(app=a, cmd={'n': 3, 'do': None})
        with mock.patch.object(ig_tv, '_talking', lambda now: False), \
                mock.patch('acr_daily.ig_watch.rewatch_ranked', lambda *x: None):
            ig_rtv._move_on(ig, t, t['move'], self.view([(to, '1')]), 20.0)
        return ig.cmd['do']

    def test_next_stage_within_a_rally_the_menu_between_two(self):
        self.assertEqual([self.move(k, k + 1) for k in range(1, 6)], ['nextstage', 'nextstage', 'menu', 'nextstage', 'menu'])

    def test_not_over_while_a_retired_driver_may_come_back(self):
        out = [{'status': 'dnf', 'done': 2}, {'status': 'dnf', 'done': 4}]
        self.assertFalse(ig_rtv.over(self.view(standings=out)))
        self.assertTrue(ig_rtv.over(self.view(standings=out, resultsOut=True)))

    def test_the_same_road_twice_each_stage_its_own_drivers(self):
        from acr_daily.watch import Watch
        a = SimpleNamespace(lr_data={self.KEY: self.view([(3, '7'), (1, '8')])})
        w = Watch(a)
        w.on, w.kind, w.slot = True, 'event', 1
        w.event = {'session': self.KEY, 'live': [], 'board': {'entries': [{'steamId': '7', 'totalMs': 1000}]}, 'cars': []}
        d7, d8 = (SimpleNamespace(sid=x, name='D' + x, standing=False, born=0) for x in '78')
        self.assertEqual((w.in_event(d7, 100.0), w.in_event(d8, 100.0)), (False, True))
        w.slot = 3
        self.assertEqual((w.in_event(d7, 100.0), w.in_event(d8, 100.0)), (True, False))
