"""INTERVIEWS (ig_interviews.py): the day's voice messages, daily by daily, open once that daily has been driven."""
import time
import unittest
from unittest import mock

from acr_daily import ig_interviews
from acr_daily.ingamekit import check


def an_ig(driven=(1,)):
    ig = mock.Mock()
    a = ig.app
    a.s = {'token': 't', 'steamId': 'me'}
    a.api.configured = True
    a.dailies = {1: {'ch': {'id': '2026-12-04/1', 'stageName': 'Col de Turini', 'rally': 'Monte-Carlo'}},
                 2: {'ch': {'id': '2026-12-04/2', 'stageName': 'Kakaristo', 'rally': 'Finland'}}}
    a._driven = lambda slot: slot in driven
    a.api.comments_live = mock.Mock(return_value={'answers': [
        {'id': 1, 'steamId': 's1', 'name': 'Ann', 'q': None, 'a': None, 'ms': 412300, 'status': 'finished',
         'voice': 7, 'voiceMs': 12400},
        {'id': 2, 'steamId': 'me', 'name': 'Me', 'q': None, 'a': None, 'ms': None, 'status': 'dnf', 'voice': 8,
         'voiceMs': 5000},
        {'id': 3, 'steamId': 's3', 'name': 'NoVoice', 'q': None, 'a': None, 'ms': 1, 'status': 'finished',
         'voice': None}]})
    mem = {}
    ig.mem = lambda k: mem.setdefault(k, {})
    ig.shown = True
    return ig


class Interviews(unittest.TestCase):
    def tearDown(self):
        ig_interviews._playing.update(vid=None, loading=False)

    def wait(self, ig):
        for _ in range(100):
            if not ig.mem(ig_interviews.TAB).get('busy'):
                return
            time.sleep(0.02)

    def test_only_driven_dailies_are_fetched_and_only_voices_listed(self):
        ig = an_ig(driven=(1,))
        ig_interviews.opened(ig)
        self.wait(ig)
        ig.app.api.comments_live.assert_called_once_with('2026-12-04/1')
        got = ig.mem(ig_interviews.TAB)['by']
        self.assertEqual([x['name'] for x in got['2026-12-04/1']], ['Ann', 'Me'])
        self.assertNotIn('2026-12-04/2', got)
        self.assertEqual(check(ig_interviews.page(ig)), [])

    def test_nothing_driven_nothing_fetched(self):
        ig = an_ig(driven=())
        ig_interviews.opened(ig)
        ig.app.api.comments_live.assert_not_called()
        self.assertEqual(check(ig_interviews.page(ig)), [])

    def test_play_and_stop(self):
        ig = an_ig()
        with mock.patch.object(ig_interviews, '_file', return_value='x.wav'), \
                mock.patch('winsound.PlaySound') as ps, mock.patch('acr_daily.radio.wav_ms', return_value=1000):
            ig_interviews.click(ig, 'play', '7')
            for _ in range(100):
                if ps.called:
                    break
                time.sleep(0.02)
            self.assertEqual(ig_interviews.now_playing(), 7)
            self.assertEqual(ps.call_args[0][0], 'x.wav')
            ig_interviews.click(ig, 'stop', '7')
            self.assertIsNone(ig_interviews.now_playing())

    def test_a_deleted_message_leaves_the_page_and_stops(self):
        ig = an_ig()
        ig_interviews._playing.update(vid=7, until=time.monotonic() + 60, loading=False)
        ig.app.api.comments_live.return_value = {'answers': []}      # (its daily over: deleted on the server)
        with mock.patch('winsound.PlaySound'):
            ig_interviews.opened(ig)
            self.wait(ig)
        self.assertEqual(ig.mem(ig_interviews.TAB)['by']['2026-12-04/1'], [])
        self.assertIsNone(ig_interviews.now_playing())

    def test_the_date_and_the_daily(self):
        self.assertEqual(ig_interviews.day_words('2026-12-04/1'), '4 DEC 2026')

    def test_watch_has_three_sub_tabs(self):
        from acr_daily import ig_watchtabs, ingameapp
        self.assertEqual([k for k, _w in ig_watchtabs.SUBS], ['watch', 'replay', 'interviews'])
        self.assertNotIn('replay', dict(ingameapp.TABS))
        self.assertNotIn('interviews', dict(ingameapp.TABS))
        ig = an_ig()
        ig.tab = 'interviews'
        self.assertEqual(check(ig_watchtabs.bar(ig)), [])
        self.assertEqual(ig_watchtabs.last(ig), 'interviews')
        ig_watchtabs.click(ig, 'sub', 'replay')
        self.assertEqual(ig.tab, 'replay')

    def test_signed_out(self):
        ig = an_ig()
        ig.app.s = {}
        self.assertEqual(check(ig_interviews.page(ig)), [])


if __name__ == '__main__':
    unittest.main()
