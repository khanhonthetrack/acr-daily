"""A finished run on its way to the server (api.submit): on disk until the server has answered, so nothing that happens
meanwhile loses it (reports #712 and #738: runs the game had saved, on no board and with nothing in the notes on why)."""
import http.client
import json
import os
import tempfile
import unittest
from unittest import mock

from acr_daily import api, settings

RUN = {'challengeId': '2026-12-18/2', 'status': 'finished', 'clockMs': 166953, 'totalMs': 166953, 'splitsAt': (0.25, 0.5)}


class SendQueue(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        for name, f in (('DIR', self.dir), ('PENDING', os.path.join(self.dir, 'pending.json'))):
            p = mock.patch.object(settings, name, f)
            p.start()
            self.addCleanup(p.stop)
        self.a = self.app()

    def app(self):
        return api.Api({'token': 't', 'steamId': '76561190000000001', 'server': 'http://127.0.0.1:1'})

    def on_disk(self):
        try:
            with open(settings.PENDING, encoding='utf-8') as f:
                return [b['clockMs'] for b in json.load(f)]
        except OSError:
            return []

    def log(self):
        with open(os.path.join(self.dir, 'official.log'), encoding='utf-8') as f:
            return f.read()

    def test_on_disk_while_it_is_sent_and_off_once_there(self):
        seen = []

        def req(*a, **k):
            seen.append((self.on_disk(), self.a.pending_count()))
            return {'ok': True}
        self.a._req = req
        self.assertEqual(self.a.submit(RUN), {'ok': True})
        self.assertEqual(seen, [([166953], 0)])                       # (kept, and not shown as waiting)
        self.assertEqual((self.on_disk(), self.a.pending_count()), ([], 0))
        self.assertIn('2026-12-18/2 (finished, 166953): sent', self.log())

    def test_the_app_closed_while_it_is_sent_sends_it_when_it_opens_again(self):
        class Closed(BaseException):
            pass
        self.a._req = mock.Mock(side_effect=Closed)
        with self.assertRaises(Closed):
            self.a.submit(RUN)
        b = self.app()                                                # (what waits on disk, a new start)
        b._req = mock.Mock(return_value={'ok': True})
        self.assertEqual((b.pending_count(), b.flush()), (1, 0))
        self.assertEqual(b._req.call_args.args[2]['clockMs'], 166953)
        self.assertEqual(self.on_disk(), [])

    def test_a_retry_meanwhile_does_not_send_it_twice(self):
        calls = []

        def req(method, path, body, **k):
            calls.append(body['clockMs'])
            if len(calls) == 1:
                self.assertEqual(self.a.flush(), 0)
            return {'ok': True}
        self.a._req = req
        self.a.submit(RUN)
        self.assertEqual((calls, self.on_disk()), ([166953], []))

    def test_an_older_one_still_waiting_goes_first(self):
        self.a._queue(dict(RUN, clockMs=1))
        self.a._req = mock.Mock(side_effect=api.ApiError('down', unreachable=True))
        with self.assertRaises(api.ApiError):
            self.a.submit(RUN)
        self.assertEqual((self.on_disk(), self.a.pending_count()), ([1, 166953], 2))
        self.a._req = mock.Mock(return_value={})
        self.assertEqual(self.a.flush(), 0)
        self.assertEqual([c.args[2]['clockMs'] for c in self.a._req.call_args_list], [1, 166953])

    def test_an_answer_cut_off_half_way_leaves_it_waiting(self):
        r = mock.MagicMock()
        r.__enter__.return_value.read.side_effect = http.client.IncompleteRead(b'{"ok"')
        with mock.patch.object(api.Api, '_open', return_value=r), self.assertRaises(api.ApiError) as e:
            self.a.submit(RUN)
        self.assertTrue(e.exception.unreachable)
        self.assertEqual((self.on_disk(), self.a.pending_count()), ([166953], 1))

    def test_refused_for_good_is_not_kept_and_said_in_the_notes(self):
        for code, msg in ((422, 'invalid: not the challenge stage/car'), (api.TOO_OLD, 'update the app')):
            self.a._req = mock.Mock(side_effect=api.ApiError(msg, code))
            with self.assertRaises(api.ApiError):
                self.a.submit(RUN)
            self.assertEqual((self.on_disk(), self.a.pending_count()), ([], 0))
            self.assertIn('not taken by the server (%d): %s' % (code, msg), self.log())
        self.a._queue(dict(RUN))
        self.a._req = mock.Mock(side_effect=api.ApiError('too late: that challenge is over', 409))
        self.assertEqual(self.a.flush(), 0)
        self.assertIn('dropped (409): too late', self.log())

    def test_a_full_disk_does_not_stop_it(self):
        self.a._req = mock.Mock(return_value={'ok': True})
        with mock.patch.object(self.a, '_save_pending', side_effect=OSError('no space')):
            self.assertEqual(self.a.submit(RUN), {'ok': True})
        self.assertEqual(self.a._sending, [])


if __name__ == '__main__':
    unittest.main()
