"""HOW WAS IT? (howwasit.py): the finish of any stage seen, which community track it was, asked once and never while driving or between
an event's stages; the stars given, NO THANKS, with the interview and without."""
import os
import sys
import tempfile
import time
import unittest
from types import SimpleNamespace as NS
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
from acr_daily import howwasit as hw, questionnaire, settings  # noqa: E402
from acr_daily.ingameapp import InGameApp  # noqa: E402
from acr_daily.ingamekit import check  # noqa: E402

STAGE, STAGE2 = 'HillRoadFullForward', 'QuarryFullForward'
TRACKS = [{'id': 'hill', 'name': 'Hill Road', 'stages': [{'stageId': STAGE}]},
          {'id': 'mod-7', 'name': 'Quarry', 'stages': [{'stageId': STAGE2}], 'mod': {'id': 7, 'by': 'ann'}}]


def data(**ratings):
    return {'categories': [{'id': 'tracks', 'items': TRACKS}, {'id': 'cars', 'items': []}], 'ratings': ratings}


class Now:
    def __init__(self, target=None, daemon=None, name=None):
        self.go = target

    def start(self):
        self.go()


def an_app(**s):
    a = NS(s=dict({'token': 't', 'steamId': 'me'}, **s), api=mock.Mock(configured=True), community_data=data(), league_run=None, watch=None,
           quiz=None, dailies={}, finish_watch=hw.Finish(), _community_status=lambda it: 'install', save_settings=mock.Mock(),
           _save_says=mock.Mock(return_value=(STAGE, 'Car')), item_rate=mock.Mock(), _on_stage=lambda: True, root=None)
    a.finish_watch.state = 'over'
    return a


def finish(a, stage=STAGE):
    a._save_says.return_value = (stage, 'Car')
    with mock.patch.object(hw.threading, 'Thread', Now), mock.patch.object(questionnaire, '_app_ui', lambda _a: lambda fn, *x: fn(*x)):
        hw.finished(a, {'track': 'GB Hill Road', 'car': 'Car'})
    return [x['id'] for x in hw.up(a)]


def ids(n):
    """The ids of a page's buttons, and its words."""
    out, words = [], []

    def walk(x):
        if isinstance(x, dict):
            out.append(x['id']) if x.get('t') == 'btn' else None
            words.append(x['s']) if x.get('s') else None
            for k in ('c',):
                for y in x[k] if isinstance(x.get(k), list) else [x.get(k)]:
                    walk(y)
    walk(n)
    return out, ' | '.join(words)


class Seen(unittest.TestCase):
    """Finish: the telemetry of a run, 20 times a second."""

    def setUp(self):
        self.w, self.t, self.x, self.clock, self.got = hw.Finish(), 0.0, 0.0, 0, []

    def run_(self, secs, kmh=100.0, clock=True, track='GB Hill Road', frames=True):
        for _ in range(round(secs * 20)):
            self.t += 0.05
            self.x += kmh / 3.6 * 0.05
            self.clock += 50 if clock else 0
            f = NS(t=self.t, x=self.x, z=0.0, speed=kmh, clock_ms=self.clock, track=track, car='Car') if frames else None
            got = self.w.feed(f, self.t)
            if got:
                self.got.append(got['track'])

    def start(self):
        self.clock = 0
        self.run_(1, 0, clock=False)
        self.run_(20)

    def test_a_finish_once(self):
        self.start()
        self.assertEqual((self.w.state, self.got), ('running', []))
        self.run_(8, 40, clock=False)
        self.assertEqual((self.w.state, self.got), ('over', ['GB Hill Road']))
        self.run_(3, 0, clock=False)
        self.run_(3, frames=False)
        self.assertEqual(len(self.got), 1)
        self.start()                                          # (the same stage again)
        self.run_(8, 40, clock=False)
        self.assertEqual(len(self.got), 2)

    def test_the_pause_menu_and_a_reset_are_none(self):
        self.start()
        self.run_(60, 0, clock=False)                         # paused: the car stands still
        self.run_(5)
        self.x += 60                                          # put back on the road, the clock standing for a moment
        self.run_(4, 0, clock=False)
        self.x += 40
        self.run_(4, 0, clock=False)
        self.run_(5)
        self.assertEqual((self.w.state, self.got), ('running', []))
        self.run_(4, 40, clock=False)                         # ... and the finish still counts
        self.assertEqual(self.got, ['GB Hill Road'])

    def test_left_at_once_or_given_up(self):
        self.start()
        self.run_(1, 40, clock=False)
        self.run_(1, frames=False)                            # (its results screen left within a second)
        self.assertEqual(self.got, ['GB Hill Road'])
        self.start()
        self.run_(5, frames=False)                            # (left in the middle of the stage)
        self.clock = 0
        self.run_(1, 0, clock=False)
        self.assertEqual((self.w.state, len(self.got)), ('idle', 1))


class Asked(unittest.TestCase):
    def test_the_save_is_never_waited_for_until_it_is_the_next_stages(self):
        from acr_daily import app
        self.assertLessEqual(hw.SURE_S + hw.SAVE_S, app.MOD_SAVE_S)

    def test_a_community_track_driven(self):
        a = an_app()
        self.assertEqual(finish(a), ['hill'])
        self.assertEqual(finish(a), ['hill'], 'once, driven twice')
        self.assertEqual(finish(a, STAGE2), ['hill', 'mod-7'])

    def test_not_asked(self):
        self.assertEqual(finish(an_app(), 'WalesS4HafrenSouthFullForward'), [], "one of the game's own")
        self.assertEqual(finish(an_app(), None), [], "the save doesn't say")
        for s in ({'interview': False}, {'askStars': False}, {'token': ''}, {'starsAsked': ['hill']}):
            self.assertEqual(finish(an_app(**s)), [], s)
        self.assertEqual(finish(an_app(steamId='ann'), STAGE2), [], 'my own mod')
        a = an_app()
        a.community_data = data(hill={'votes': 1, 'stars': 4, 'mine': 4})
        self.assertEqual(finish(a), [], 'rated already')
        del a.community_data['ratings']
        self.assertEqual(finish(a, STAGE2), [], 'a server without stars')
        a = an_app()
        a.watch = NS(on=True)
        self.assertEqual(finish(a), [], 'watching')

    def test_the_list_not_here_yet(self):
        a = an_app()
        a.community_data, a.api.community = None, mock.Mock(return_value=data())
        self.assertEqual(finish(a), ['hill'])
        a = an_app()
        a.community_data, a.api.community = None, mock.Mock(side_effect=OSError('no internet'))
        self.assertEqual(finish(a), [])

    def test_the_one_in_the_game_of_two_with_that_stage(self):
        a = an_app()
        a.community_data['categories'][0] = {'id': 'tracks', 'items': [dict(TRACKS[0], id='old'), TRACKS[0]]}
        a._community_status = lambda it: 'installed' if it['id'] == 'hill' else 'install'
        self.assertEqual(finish(a), ['hill'])

    def test_an_event_once_it_is_over(self):
        a = an_app()
        a.league_run = {'ev': {'id': 5, 'stages': [{'stageId': STAGE, 'shakedown': True}, {'stageId': STAGE2}, {'stageId': STAGE}]}, 'no': 0}
        self.assertEqual((finish(a), finish(a, STAGE2)), ([], []), 'its stages one after another: no window')
        a.league_run['over'] = True
        self.assertEqual([x['id'] for x in hw.up(a)], ['hill', 'mod-7'])
        b = an_app()                                          # (an event left for later, another stage driven meanwhile)
        b.league_run = {'ev': {'id': 5, 'stages': [{'stageId': STAGE2}]}, 'no': 0}
        self.assertEqual(finish(b), ['hill'])


class Drawn(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        for p in (mock.patch.object(settings, 'DIR', d.name),):
            p.start()
            self.addCleanup(p.stop)
        self.kit = InGameApp._quiz_kit()

    def test_five_stars_a_track_and_no_thanks(self):
        a = an_app()
        self.assertIsNone(hw.panel(a, self.kit))
        finish(a), finish(a, STAGE2)
        n = hw.stage_panel(a, self.kit)
        self.assertEqual(check(n), [])
        got, words = ids(n)
        self.assertEqual(got, ['quiz:star:no'] + ['quiz:star:%d:%s' % (k, i) for i in ('hill', 'mod-7') for k in range(1, 6)])
        for w in ('HOW WAS IT?', 'Hill Road', 'Quarry'):
            self.assertIn(w, words)
        with mock.patch.object(hw, 'star_png', return_value=None):       # (an app built without Pillow)
            self.assertEqual(check(hw.panel(a, self.kit)), [])
            self.assertIn('5', ids(hw.panel(a, self.kit))[1])

    def test_given(self):
        a = an_app()
        finish(a), finish(a, STAGE2)
        hw.click(a, '4:hill')
        hw.click(a, '2:hill')                                 # (a second click on its way: the first counts)
        self.assertEqual([c.args[:2] for c in a.item_rate.call_args_list], [('hill', 4)])
        why, thanks = a.item_rate.call_args.args[2:]
        why('no connection')
        self.assertIn('Not sent: no connection', ids(hw.panel(a, self.kit))[1])
        hw.click(a, '3:hill')
        a.item_rate.call_args.args[3]()
        self.assertIn('Thanks!', ids(hw.panel(a, self.kit))[1])
        with mock.patch.object(hw.time, 'monotonic', return_value=time.monotonic() + 5):
            self.assertEqual([x['id'] for x in hw.up(a)], ['mod-7'])
        for bad in ('9:mod-7', 'x:mod-7', '3:nothing', ''):
            hw.click(a, bad)
        self.assertEqual(a.item_rate.call_count, 2)

    def test_no_thanks_is_not_asked_again(self):
        a = an_app()
        finish(a)
        hw.click(a, 'no')
        self.assertEqual((a.s['starsAsked'], hw.up(a)), (['hill'], []))
        a.save_settings.assert_called_once()
        self.assertEqual(finish(a), [])
        self.assertEqual(finish(a, STAGE2), ['mod-7'], 'another track: asked')
        for i in range(6):                                    # (an event over a lot of tracks: four lines at a time, one NO THANKS)
            hw.ask(a, {'id': 't%d' % i, 'name': 'T%d' % i})
        self.assertEqual(len(hw.up(a)), hw.SHOWN)
        hw.click(a, 'no')
        self.assertEqual((hw.up(a), len(a.s['starsAsked'])), ([], 8))

    def test_over_the_stage_only_at_its_finish(self):
        a = an_app()
        finish(a)
        self.assertEqual(hw.stage_state(a), {'text': '', 'hint': '', 'key': '', 'act': 'none'})
        for state in ('idle', 'running'):
            a.finish_watch.state = state
            self.assertEqual((hw.stage_panel(a, self.kit), hw.stage_state(a)), (None, None), 'the next run: not in its way')
        self.assertIsNotNone(hw.panel(a, self.kit), 'the menu still has it')

    def test_with_the_interview(self):
        a = an_app()
        finish(a)
        # a comment alone: the stars under it; sent, they stay; LATER, both go, and the next finish asks
        offer = {'on': 'event:5/2', 'what': 'Hill Night', 'kind': 'league', 'short': 'SS3'}
        questionnaire.offer(a, offer)
        self.assertEqual((hw.panel(a, self.kit), hw.stage_state(a)), (None, None), 'one window, not two')
        n = questionnaire.stage_panel(a, self.kit)
        self.assertEqual(check(n), [])
        self.assertIn('quiz:star:5:hill', ids(n)[0])
        questionnaire.later(a)
        self.assertEqual((hw.up(a), a.s.get('starsAsked')), ([], None))
        self.assertEqual(finish(a), ['hill'])
        # its three steps: the stars after them
        questionnaire.offer(a, {'on': '2026-12-26/1', 'what': 'SS1', 'kind': 'daily', 'short': 'SS1'})
        self.assertNotIn('quiz:star:5:hill', ids(questionnaire.panel(a, self.kit))[0])
        self.assertIsNone(hw.panel(a, self.kit))
        a.quiz = None                                         # (sent)
        self.assertIsNotNone(hw.panel(a, self.kit))
        questionnaire.turned_off(a)
        self.assertEqual(hw.up(a), [])


if __name__ == '__main__':
    unittest.main()
