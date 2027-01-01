"""The server busy for a moment (500, 503 with Retry-After: its database overloaded, 1 Jan 2027): what may be asked twice is
asked again (api.Api._req), never on the Tk thread, never what a timer asks anyway; and a poll waits longer while the last
answer was a refusal (api.paced)."""
import io
import json
import threading
import time
import types
import unittest
import urllib.error
from unittest import mock

from acr_daily import api as api_mod
from acr_daily.api import ApiError, paced

SIGNUP = '/api/liverallies/rally2/1794988800000/signup'


class Resp(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


class Case(unittest.TestCase):
    def setUp(self):
        self.a = api_mod.Api({'server': 'http://127.0.0.1:8787', 'token': 't'})
        self.slept, self.asked = [], []
        self.a._nap = self.slept.append

    def ask(self, method, path, answers, off_tk=True, **kw):
        """One request with these answers, in order (a status, or (status, Retry-After)), on a thread of its own (off_tk)
        -> what came back: the answer, or the ApiError."""
        answers = list(answers)
        del self.asked[:], self.slept[:]

        def urlopen(req, timeout=None):
            self.asked.append(req.full_url.split('8787')[1])
            code = answers.pop(0)
            code, wait = code if isinstance(code, tuple) else (code, None)
            if code is None:
                raise urllib.error.URLError('timed out')
            if code != 200:
                raise urllib.error.HTTPError(req.full_url, code, 'x', {'Retry-After': wait} if wait else {},
                                             io.BytesIO(json.dumps({'error': 'busy'}).encode()))
            return Resp(b'{"ok": 1}')
        out = []

        def go():
            try:
                out.append(self.a._req(method, path, {} if method == 'POST' else None, auth=True, **kw))
            except ApiError as e:
                out.append(e)
        with mock.patch('urllib.request.urlopen', urlopen):
            if off_tk:
                t = threading.Thread(target=go)
                t.start()
                t.join(5)
            else:
                go()
        return out[0]


class Again(Case):
    def test_a_get_and_a_sign_up_up_to_three_times(self):
        for method, path in (('GET', '/api/career'), ('POST', SIGNUP), ('POST', SIGNUP.replace('signup', 'queue')),
                             ('POST', SIGNUP.replace('signup', 'withdraw'))):
            self.assertEqual(self.ask(method, path, [500, 503, 200]), {'ok': 1}, path)
            self.assertEqual(self.asked, [path] * 3)
            self.assertTrue(0.7 * 0.7 <= self.slept[0] <= 0.7 * 1.3 and 1.6 * 0.7 <= self.slept[1] <= 1.6 * 1.3, self.slept)
            e = self.ask(method, path, [500, 500, 500])
            self.assertEqual((e.code, len(self.asked)), (500, 3))
            self.a._busy.clear()

    def test_not_every_app_in_the_same_moment(self):
        waits = set()
        for _i in range(5):
            self.ask('POST', SIGNUP, [500, 200])
            waits.add(round(self.slept[0], 4))
        self.assertGreater(len(waits), 1)

    def test_what_could_count_twice_is_sent_once(self):
        for path in ('/api/runs', '/api/tt/runs', '/api/h2h', '/api/inbox/send', '/api/events/12/stage', '/api/career/car/buy',
                     '/api/liverallies/rally2/1794988800000/chat', '/api/live'):
            self.assertEqual(self.ask('POST', path, [500, 200]).code, 500, path)
            self.assertEqual(len(self.asked), 1, path)

    def test_polls_are_their_own_second_try(self):
        for path in ('/api/live?date=x&slot=1', '/api/liverallies/rally2/1794988800000', '/api/events/live', '/api/party/mine',
                     '/api/liverallies/rally2/1794988800000/chat?after=0', '/api/casual/lobbies/4', '/api/copilot/lobbies/4'):
            self.ask('GET', path, [503, 200])
            self.assertEqual(len(self.asked), 1, path)
        self.a._busy.clear()
        self.assertEqual(self.ask('GET', '/api/liverallies/rally2/1794988800000', [503, 200], again=True), {'ok': 1})   # (waited for)

    def test_never_on_the_tk_thread(self):
        self.assertEqual(self.ask('GET', '/api/career', [500, 200], off_tk=False).code, 500)
        self.assertEqual((len(self.asked), self.slept), (1, []))

    def test_only_a_busy_server(self):
        for code in (400, 401, 403, 404, 409, 422, 426, 429, None):       # (a refusal is an answer; no answer at all: maybe done)
            self.ask('POST', SIGNUP, [code, 200])
            self.assertEqual(len(self.asked), 1, code)

    def test_retry_after_up_to_five_seconds(self):
        self.assertEqual(self.ask('GET', '/api/career', [(503, '2'), 200]), {'ok': 1})
        self.assertTrue(2.0 <= self.slept[0] <= 2.5, self.slept)
        self.assertEqual(self.ask('GET', '/api/career', [(503, '5'), 200]), {'ok': 1})
        e = self.ask('GET', '/api/career', [(503, '60'), 200])            # (longer: the caller's next try, not here)
        self.assertEqual((e.code, e.retry_after, len(self.asked), self.slept), (503, 60, 1, []))
        e = self.ask('POST', '/api/live', [(503, 'Fri, 01 Jan 2027 20:00:00 GMT')])   # (a date: not read)
        self.assertEqual((e.code, e.retry_after), (503, None))

    def test_an_address_that_just_failed_three_times_gets_one_try_until_it_answers(self):
        self.ask('GET', '/api/leaderboard?slot=1', [500, 500, 500])
        self.ask('GET', '/api/leaderboard?slot=2', [500, 200])
        self.assertEqual(len(self.asked), 1)
        self.ask('GET', '/api/leaderboard?slot=1', [200])
        self.assertEqual(self.ask('GET', '/api/leaderboard?slot=1', [500, 200]), {'ok': 1})

    def test_never_in_the_name_of_another_driver(self):
        """(two drivers on one PC, switched while REGISTER was being asked again: who.py)"""
        self.a._nap = lambda _s: self.a.s.update(token='theirs')
        self.assertEqual(self.ask('POST', SIGNUP, [503, 200]).code, 503)
        self.assertEqual(len(self.asked), 1)

    def test_when_the_last_try_went_out(self):
        """(the server's clock is worked out from it: with the waits taken for the round trip, the countdowns and a ranked
        start were seconds off)"""
        t = [1000.0]
        self.a._nap = lambda s: t.__setitem__(0, t[0] + s)
        got = []
        answer = lambda *a, **k: got.append(api_mod.asked_at(1000.0))                            # noqa: E731
        with mock.patch.object(api_mod, 'time', types.SimpleNamespace(time=lambda: t[0])), \
                mock.patch('json.loads', side_effect=lambda x: (answer(), {})[1]):
            self.ask('GET', '/api/liverallies', [(503, '2'), (503, '2'), 200])
        self.assertEqual((got[0], got[-1]), (1000.0, t[0]))
        self.assertGreater(t[0], 1004.0)


class Pace(Case):
    def test_twice_the_interval_while_the_last_answer_was_a_5xx(self):
        app = types.SimpleNamespace(api=self.a)
        at = '/api/liverallies/rally2/1794988800000'
        self.assertEqual(paced(app, at, 5), 5)
        self.ask('GET', at, [503])
        self.assertEqual(paced(app, at, 5), 10)
        self.assertEqual(paced(app, '/api/liverallies/classic/1794988800000', 5), 5)    # (that address alone)
        self.ask('GET', at, [None])                                                      # (no answer: as it was)
        self.assertEqual(paced(app, at, 5), 10)
        self.ask('GET', at, [200])
        self.assertEqual(paced(app, at, 5), 5)
        self.ask('POST', '/api/events/12/live', [500])
        self.assertEqual(paced(app, '/api/events/13/live', 5), 10)                       # (an address by its kind)
        self.ask('POST', '/api/events/13/live', [403])                                   # (it answers again, whatever it says)
        self.assertEqual(paced(app, '/api/events/12/live', 5), 5)

    def test_the_pages_polls_go_by_it(self):
        from acr_daily import casual, ig_custom, ig_daily, ig_watchlist, party
        now = time.monotonic()

        def asks(refresh, method, kind, every):
            """Is the server asked one and a half intervals after the last look: [while it is busy, once it answers again]?"""
            out = []
            for busy in ({kind}, set()):
                app = mock.Mock(dailies={1: {'ch': {'date': 'x'}}}, s={'token': 't'}, cu_state={'busy': False, 'at': now - 1.5 * every})
                app.api._busy = busy
                ig = mock.Mock(app=app, mem=lambda _k, m={'at': now - 1.5 * every}: m)           # noqa: B006
                with mock.patch.object(threading, 'Thread', side_effect=lambda target, **_k: mock.Mock(start=target)):
                    refresh(ig)
                out.append(getattr(app.api, method).called)
            return out

        def page(cls, at):
            def refresh(ig):
                x = cls.__new__(cls)
                x.app, x._polling, x._gen, x.options, x._opt_at = ig.app, False, 0, {}, now
                setattr(x, at, now - 1.5 * (casual.LIST_S if at == '_list_at' else party.POLL_S))
                x.refresh()
            return refresh
        for what in ((lambda ig: ig_daily.refresh_live(ig, 'daily'), 'live_now', '/api/live', ig_daily.LIVE_EVERY_S),
                     (ig_watchlist.refresh, 'events_live', '/api/events/live', ig_watchlist.EVERY_S),
                     (lambda ig: ig_custom.refresh(ig.app), 'custom_events', '/api/custom', ig_custom.LIST_EVERY_S),
                     (page(casual.Casual, '_list_at'), 'casual', '/api/casual', casual.LIST_S),
                     (page(party.Party, '_at'), 'party_mine', '/api/party/mine', party.POLL_S)):
            self.assertEqual(asks(*what), [False, True], what[2])

    def test_any_app_will_do(self):
        for app in (mock.Mock(), types.SimpleNamespace(), types.SimpleNamespace(api=None)):    # (the tests' bare ones)
            self.assertEqual(paced(app, '/api/live', 8.0), 8.0)


if __name__ == '__main__':
    unittest.main()
