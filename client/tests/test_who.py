"""Whose run it is (who.py): a run waiting to be sent goes out with its own driver's sign-in only, or from a party's seat
with the host's (docs/party-mode.md)."""
import json
import os
import tempfile
import types
import unittest
from unittest import mock

from acr_daily import api, app, leagues, settings, who

ANNA, JO = '76561190000000001', '76561190000000002'
SS1 = '2026-12-18/1'


def run(n=1, **kw):
    return dict({'challengeId': SS1, 'status': 'finished', 'clockMs': 1000 * n}, **kw)


class Case(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        for name, f in (('DIR', ''), ('PENDING', 'pending.json')):
            p = mock.patch.object(settings, name, os.path.join(self.dir, f) if f else self.dir)
            p.start()
            self.addCleanup(p.stop)
        self.sent = []
        self.down = False

    def api(self, sid=ANNA):
        a = api.Api({'token': 'tok-' + sid, 'steamId': sid, 'server': 'http://127.0.0.1:1'})

        def req(method, path, body=None, auth=False, seat=None, **kw):
            if self.down:
                raise api.ApiError('down', unreachable=True)
            self.sent.append((a.s['token'], seat, body['clockMs']))
            return {'ok': True}
        a._req = req
        return a

    def sign_in(self, a, sid):
        a.s.update(token='tok-' + sid, steamId=sid)


class Queue(Case):
    def test_another_driver_signs_in_the_waiting_run_is_not_sent_as_theirs(self):
        a = self.api()
        self.down = True
        with self.assertRaises(api.ApiError):
            a.submit(run(1))
        self.assertEqual((a.pending_count(), a.pending_ids()), (1, {SS1}))
        self.down = False
        self.sign_in(a, JO)
        self.assertEqual(a.flush(), 0, 'nothing of theirs waits')
        self.assertEqual(self.sent, [])
        self.assertEqual((a.pending_count(), a.pending_ids()), (0, frozenset()), 'and the daily is not driven for them')
        a.submit(run(2))                           # (held up by nobody)
        self.assertEqual(self.sent, [('tok-' + JO, None, 2000)])
        self.sign_in(a, ANNA)
        self.assertEqual(a.flush(), 0)
        self.assertEqual(self.sent[1:], [('tok-' + ANNA, None, 1000)])
        with open(settings.PENDING, encoding='utf-8') as f:
            self.assertEqual(json.load(f), [])

    def test_a_run_that_waited_for_the_game_while_the_driver_changed(self):
        a = self.api()
        r = who.stamp(a, run(1))
        self.sign_in(a, JO)
        with self.assertRaises(api.ApiError):
            a.submit(r)
        self.assertEqual(self.sent, [])
        self.sign_in(a, ANNA)
        a.flush()
        self.assertEqual(self.sent, [('tok-' + ANNA, None, 1000)])

    def test_driven_signed_out_or_by_an_older_app_whoever_signs_in(self):
        a = self.api('')
        a.s.update(token='')
        a._queue(run(1))
        a._queue(who.stamp(a, run(2)))
        self.sign_in(a, JO)
        a.flush()
        self.assertEqual([x[2] for x in self.sent], [1000, 2000])

    def test_a_party_s_seat_goes_with_the_host_s_sign_in(self):
        a = self.api()
        a.seat = {'id': '7', 'steamId': JO, 'name': 'Jo'}
        self.assertEqual(who.driver(a), JO)
        r = who.stamp(a, run(1))
        self.assertEqual((r['driver'], r['seat'], r['host']), (JO, '7', ANNA))
        a.seat = None                              # (the next one's turn already)
        a.submit(r)
        self.assertEqual(self.sent, [('tok-' + ANNA, '7', 1000)])
        self.down = True
        with self.assertRaises(api.ApiError):
            a.submit(who.stamp(a, dict(r, clockMs=3000)))
        self.down = False
        self.sign_in(a, JO)                        # (Jo's own sign-in has no say over the host's party)
        self.assertEqual(a.flush(), 0)
        self.sign_in(a, ANNA)
        a.flush()
        self.assertEqual(self.sent[1:], [('tok-' + ANNA, '7', 3000)])


class Driven(Case):
    def daily(self, a, **kw):
        x = types.SimpleNamespace(api=a, s=a.s, awaiting=[], local_runs=(), dailies={1: dict({'ch': {'id': SS1}, 'board': None}, **kw)})
        x._pending_ids = lambda: a.pending_ids()
        return x

    def test_each_driver_has_their_own_go(self):
        a = self.api()
        x = self.daily(a)
        driven = lambda: app.App._driven(x, 1)
        self.assertFalse(driven())
        x.awaiting = [{'result': who.stamp(a, run(1))}]
        self.assertTrue(driven(), 'mine waits for the game\'s time')
        a.seat = {'id': '7', 'steamId': JO, 'name': 'Jo'}
        self.assertFalse(driven(), 'not Jo\'s go')
        x.awaiting, x.local_runs = [], (app.ran(who.stamp(a, run(2))),)
        self.assertTrue(driven(), 'Jo\'s, on this PC')
        a.seat = None
        self.assertFalse(driven())
        x.dailies[1].update(driver=JO, judge=types.SimpleNamespace(state='running'), board={'entries': []})
        driven()
        self.assertFalse(driven(), 'Jo is on the stage: still not mine')
        a.seat = {'id': '7', 'steamId': JO, 'name': 'Jo'}
        driven()
        self.assertTrue(driven())


class Leagues(Case):
    def test_results_waiting_are_kept_for_their_driver(self):
        from acr_daily import leagueui
        with mock.patch.object(leagues, 'PENDING', os.path.join(self.dir, 'league-pending.json')):
            import threading
            a = self.api()
            begun = []
            a.league_begin = lambda ev, no, at: begun.append((a.s['steamId'], ev)) or {}
            x = types.SimpleNamespace(api=a, s=a.s, root=None, _league_lock=threading.Lock(), _league_sending=threading.Lock(), refresh_leagues=lambda: None)
            for ev, sid in ((1, ANNA), (2, JO), (3, ANNA)):
                leagues.save_pending(leagues.pending() + [{'kind': 'begin', 'eventId': ev, 'no': 0, 'driver': sid}])
            with mock.patch.object(leagueui, '_c', lambda: types.SimpleNamespace(ui=lambda root, fn, *k: None)):
                leagueui.LeaguesUI.flush_leagues(x)
                self.assertEqual(begun, [(ANNA, 1), (ANNA, 3)])
                self.assertEqual([i['eventId'] for i in leagues.pending()], [2])
                self.sign_in(a, JO)
                leagueui.LeaguesUI.flush_leagues(x)
            self.assertEqual(begun[2:], [(JO, 2)])
            self.assertEqual(leagues.pending(), [])


if __name__ == '__main__':
    unittest.main()
