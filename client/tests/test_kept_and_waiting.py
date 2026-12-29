"""A comment not sent before the app went away is asked again at its next start (questionnaire.restore, 29 Dec 2026), and a
game is never closed for new stages while the driver is on one (leagueui._close_when_off, issue #133)."""
import json
import os
import sys
import tempfile
import types
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from acr_daily import leagueui, questionnaire as q, settings, waiting  # noqa: E402


def offer(k, kind='league'):
    return {'on': 'event:7/%d' % k, 'what': 'Rally · SS%d' % (k + 1), 'kind': kind, 'short': 'SS%d' % (k + 1), 'mode': 'driver'}


class Kept(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        p = mock.patch.object(settings, 'DIR', d.name)
        p.start()
        self.addCleanup(p.stop)

    def app(self, sid='7'):
        a = types.SimpleNamespace(s={'steamId': sid})
        q.restore(a)
        return a

    def test_asked_again_with_what_was_written(self):
        a = self.app()
        q.offer(a, offer(1), 'SS2 FINISHED')
        q.text(a, 'Lost the rear')
        q.toggle_open(a)
        b = self.app()
        z = q.pending(b)
        self.assertEqual((z['on'], z['text'], z['title'], z['ready'], z['open']),
                         ('event:7/1', 'Lost the rear', 'SS2 FINISHED', True, True))

    def test_put_away_or_sent_not_asked_again(self):
        a = self.app()
        q.offer(a, offer(1))
        q.later(a)
        self.assertIsNone(q.pending(self.app()))
        a = self.app()
        a.api, a.flush_leagues = mock.Mock(), mock.Mock()
        q.offer(a, offer(2))
        q.text(a, 'GG')
        with mock.patch.object(q.threading, 'Thread', side_effect=lambda target, daemon: mock.Mock(start=target)):
            q.send(a, lambda fn, *x: fn(*x))
        a.api.comment.assert_called_once()
        self.assertIsNone(q.pending(self.app()))

    def test_not_another_drivers_nor_an_old_one(self):
        q.offer(self.app(), offer(1))
        self.assertIsNone(q.pending(self.app('8')))
        q.offer(self.app(), offer(1))
        path = os.path.join(settings.DIR, q.KEEP_FILE)
        with open(path, encoding='utf-8') as f:
            items = json.load(f)
        items[0]['at'] -= q.KEEP_S + 60
        with open(path, 'w', encoding='utf-8') as f:
            json.dump(items, f)
        self.assertIsNone(q.pending(self.app()))

    def test_a_broken_file(self):
        with open(os.path.join(settings.DIR, q.KEEP_FILE), 'w') as f:
            f.write('{nonsense')
        self.assertIsNone(q.pending(self.app()))

    def test_its_run_still_waiting_send_waits_too(self):
        a = self.app()
        q.offer(a, offer(1), early=True)
        with mock.patch.object(waiting, 'load', return_value=[{'id': 'x'}]):
            b = self.app()
        self.assertFalse(q.pending(b)['ready'])
        q.offer(b, offer(1))
        self.assertTrue(q.pending(b)['ready'])

    def test_the_held_ones_one_after_another(self):
        a = self.app()
        a.league_run = {'ev': {'id': 7, 'stages': [1, 2, 3]}}
        q.offer(a, offer(0, 'live'))
        q.offer(a, offer(1, 'live'))
        self.assertIsNone(q.pending(a))
        b = self.app()
        self.assertEqual(q.pending(b)['on'], 'event:7/0')
        q.later(b)
        self.assertEqual(q.pending(b)['on'], 'event:7/1')


class WhenOff(unittest.TestCase):
    def run_it(self, states, running=lambda n: True):
        """states(second) -> 'stage', 'park', 'menu' or 'gone' (the mod not heard). -> (second closed, second gone on)."""
        got, jobs, now = {}, [], [0]
        st = lambda: states(now[0])                                                          # noqa: E731
        a = types.SimpleNamespace(
            _on_stage=lambda: st() == 'stage', _driving=lambda: False, sub_l=mock.Mock(),
            _pulse=lambda: types.SimpleNamespace(alive=lambda: st() != 'gone', in_menus=lambda: st() == 'menu'),
            root=types.SimpleNamespace(after=lambda ms, fn: jobs.append(fn)),
            _close_game_then=lambda what, then: got.setdefault('closed', now[0]))
        for k in ('CLEAR_S', 'CLEAR_AFTER_S', 'MOD_GONE_S'):
            setattr(a, k, getattr(leagueui.LeaguesUI, k))
        with mock.patch.object(leagueui.time, 'monotonic', lambda: float(now[0])), \
                mock.patch.object(leagueui.saveslot, 'game_running', lambda: running(now[0])), \
                mock.patch.object(leagueui.waiting, 'note'):
            leagueui.LeaguesUI._close_when_off(a, 'Rally', lambda: got.setdefault('then', now[0]))
            while jobs and now[0] < 1000:
                now[0] += 1
                jobs.pop()()
        return got.get('closed'), got.get('then')

    def test_in_the_menus_soon(self):
        self.assertEqual(self.run_it(lambda n: 'menu'), (4, None))

    def test_never_on_a_stage_nor_in_the_service_park(self):
        self.assertEqual(self.run_it(lambda n: 'stage' if n % 2 else 'park'), (None, None))

    def test_not_while_the_next_stage_loads(self):
        def rally(n):
            return 'stage' if n < 100 else 'menu' if n < 120 else 'stage' if n < 200 else 'menu'
        self.assertEqual(self.run_it(rally), (230, None))
        self.assertEqual(self.run_it(lambda n: 'stage' if n < 100 or n > 160 else 'gone'), (None, None))

    def test_the_game_closed_by_the_driver(self):
        self.assertEqual(self.run_it(lambda n: 'stage', lambda n: n < 50), (None, 50))


if __name__ == '__main__':
    unittest.main()
