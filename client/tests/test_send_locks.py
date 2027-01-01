"""Sending never holds the window up (#246, report #836: the app stood still after a rally stage until Windows closed it). widget.after() from
another thread waits for the Tk thread; the Tk thread waited for the lock the sender held."""
import os
import tempfile
import threading
import types
import unittest
from unittest import mock

from acr_daily import api as api_mod, leagues, leagueui, settings
from acr_daily.api import ApiError

WAIT = 5


def stage(no, ev=1):
    return {'kind': 'stage', 'eventId': ev, 'no': no, 'timeMs': 1000 + no, 'penaltyMs': 0}


class Rallies(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        for m in (mock.patch.object(leagues, 'PENDING', os.path.join(d.name, 'league-pending.json')),
                  mock.patch.object(settings, 'DIR', d.name)):
            m.start()
            self.addCleanup(m.stop)
        self.sent = []
        self.x = types.SimpleNamespace(s={'token': 't', 'steamId': '7'}, root=None, sub_l=mock.Mock(), check_update=None,
                                       _league_lock=threading.Lock(), _league_sending=threading.Lock(), refresh_leagues=None,
                                       _career_after=None, league_run=None, league_view=True, _render_leagues=lambda: None,
                                       _league_autofollow=lambda: None, _budget_now=None, api=mock.Mock())
        self.x.api.league_stage.side_effect = self.take

    def take(self, ev, body):
        self.sent.append(body['no'])
        return {}

    def flush(self, ui=lambda root, fn, *a: None):
        with mock.patch.object(leagueui, '_c', lambda: types.SimpleNamespace(ui=ui)):
            t = threading.Thread(target=leagueui.LeaguesUI.flush_leagues, args=(self.x,), daemon=True)
            t.start()
            t.join(WAIT)
        self.assertFalse(t.is_alive(), 'the sender still waits')

    def test_the_list_of_events_arrives_while_a_stage_is_sent(self):
        leagues.save_pending([stage(0)])
        in_ui, listed = threading.Event(), threading.Event()

        def tk():                                      # (the Tk thread: busy with the list of events as the sender calls)
            in_ui.wait(WAIT)
            leagueui.LeaguesUI._set_league_events(self.x, [{'id': 1, 'stages': [{}, {}], 'entry': {'status': 'running', 'done': 0}}], '')
            listed.set()

        def ui(root, fn, *a):                          # (widget.after from another thread: waits until Tk is free)
            in_ui.set()
            self.assertTrue(listed.wait(WAIT - 2), 'Tk waits for the sender, the sender for Tk')
        t = threading.Thread(target=tk, daemon=True)
        t.start()
        self.flush(ui)
        t.join(WAIT)
        self.assertTrue(listed.is_set())
        self.assertEqual((self.sent, leagues.pending()), ([0], []))

    def test_the_lock_is_free_during_a_request_and_what_comes_meanwhile_goes_after(self):
        leagues.save_pending([stage(0), stage(1)])

        def slow(ev, body):
            free = self.x._league_lock.acquire(timeout=1)
            self.assertTrue(free, 'the window would stand still')
            if body['no'] == 0:                        # (_league_send: the next stage ends while this one is on its way)
                leagues.save_pending(leagues.pending() + [stage(2)])
            self.x._league_lock.release()
            return self.take(ev, body)
        self.x.api.league_stage.side_effect = slow
        self.flush()
        self.assertEqual((self.sent, leagues.pending()), ([0, 1, 2], []))

    def test_no_network_keeps_all_of_them_in_order_with_the_new_one(self):
        leagues.save_pending([stage(0), stage(1)])

        def down(ev, body):
            leagues.save_pending(leagues.pending() + [stage(2)])
            raise ApiError('offline')
        self.x.api.league_stage.side_effect = down
        self.flush()
        self.assertEqual([i['no'] for i in leagues.pending()], [0, 1, 2])

    def test_sent_again_after_3_6_and_12_seconds_then_with_the_apps_minute(self):
        """1 Jan 2027: a ranked start the busy server refused waited for the app's minute, three turns of 20 s."""
        self.x.root, self.x.refresh_leagues, self.x._career_after = mock.Mock(), mock.Mock(), mock.Mock()
        self.x.flush_leagues = lambda: leagueui.LeaguesUI.flush_leagues(self.x)
        ui = lambda root, fn, *a: fn(*a)                                                     # noqa: E731
        leagues.save_pending([stage(0)])
        self.x.api.league_stage.side_effect = ApiError('busy', 503)
        timers = []
        self.x.root.after = lambda ms, fn: timers.append((ms, fn))
        with mock.patch.object(leagueui.threading, 'Thread', side_effect=lambda target, daemon: mock.Mock(start=target)), \
                mock.patch.object(leagueui, '_c', lambda: types.SimpleNamespace(ui=ui)):
            self.x.flush_leagues()
            self.x.flush_leagues()                         # (the app's minute meanwhile, refused too: still one timer)
            self.assertEqual([ms for ms, _fn in timers], [3000])
            for n in range(4):
                if n < len(timers):
                    timers[n][1]()
            self.assertEqual([ms for ms, _fn in timers], [3000, 6000, 12000])
            self.assertEqual([i['no'] for i in leagues.pending()], [0])
            self.x.api.league_stage.side_effect = self.take
            self.x.flush_leagues()                         # (the minute's: it gets there)
            self.assertEqual((self.sent, leagues.pending()), ([0], []))
            leagues.save_pending([stage(1)])
            self.x.api.league_stage.side_effect = ApiError('no connection', unreachable=True)
            self.x.flush_leagues()                         # (the next one: counted from the first again)
            self.assertEqual([ms for ms, _fn in timers][3:], [3000])
            timers[3][1]()
            self.x.api.league_stage.side_effect = ApiError('signed out', 401)
            timers[4][1]()                                 # (signed out: nothing to hurry for)
            self.assertEqual(len(timers), 5)

    def test_two_senders_send_each_once(self):
        leagues.save_pending([stage(n) for n in range(6)])
        with mock.patch.object(leagueui, '_c', lambda: types.SimpleNamespace(ui=lambda *a: None)):
            ts = [threading.Thread(target=leagueui.LeaguesUI.flush_leagues, args=(self.x,), daemon=True) for _ in range(4)]
            [t.start() for t in ts]
            [t.join(WAIT) for t in ts]
        self.assertEqual((self.sent, leagues.pending()), (list(range(6)), []))


class Dailies(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        for m in (mock.patch.object(settings, 'PENDING', os.path.join(d.name, 'pending.json')), mock.patch.object(settings, 'DIR', d.name),
                  mock.patch.object(api_mod.waiting, 'note', lambda *_a: None)):
            m.start()
            self.addCleanup(m.stop)
        self.a = api_mod.Api({'token': 't', 'steamId': '7', 'server': 'http://x'})

    def test_the_window_asks_and_a_run_ends_while_older_ones_are_sent(self):
        run = lambda c: {'challengeId': c, 'status': 'finished', 'totalMs': 1, 'driver': '7'}
        self.a._queue(run('2026-12-30/1'))
        self.a._queue(run('2026-12-30/2'))
        sent = []

        def req(_m, _p, body, **_k):
            free = self.a.lock.acquire(timeout=1)
            self.assertTrue(free, 'the window would stand still')
            self.a.lock.release()
            sent.append(body['challengeId'])
            if len(sent) == 1:
                self.a._queue(run('2026-12-31/1'))
                self.assertIn('2026-12-31/1', self.a.pending_ids())
            return {}
        with mock.patch.object(self.a, '_req', side_effect=req):
            self.assertEqual(self.a.flush(), 1)
            self.assertEqual([b['challengeId'] for b in self.a._pending()], ['2026-12-31/1'], 'the new one is kept')
            self.assertEqual(self.a.flush(), 0)
        self.assertEqual(sent, ['2026-12-30/1', '2026-12-30/2', '2026-12-31/1'])


if __name__ == '__main__':
    unittest.main()
