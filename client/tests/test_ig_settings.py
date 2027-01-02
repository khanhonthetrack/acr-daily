"""SETTINGS in the game (ig_settings.py): its sub-tabs, and the post-race interview switched off (questionnaire.py)."""
import json
import re
import types
import unittest
from unittest import mock

from acr_daily import ig_settings, ingameapp, questionnaire
from acr_daily.ingamekit import box, check

DAILY = {'on': '2026-12-15/1', 'what': 'SS1', 'kind': 'daily', 'short': 'SS1'}


def app(**s):
    a = mock.MagicMock()
    a.s = dict({'token': 't', 'name': 'Me', 'steamId': '7'}, **s)
    a.ingame_keys.return_value = {'comment': 'F9', 'close': 'F10'}
    a.ingame_place.return_value = 'dock'
    a.ghost_cars_on.return_value = True
    a.ghostcars = a.gamemod = a._card_buttons = a.copilot = a.recorder = None
    a.quiz, a.quiz_done, a._mic, a._comment_said = None, set(), None, {}
    return a


def ig_for(a):
    mem = {}
    return types.SimpleNamespace(app=a, mem=lambda t: mem.setdefault(t, {}), ask=mock.Mock())


def page(ig, sub):
    ig_settings.click(ig, 'sub', sub)
    return ig_settings.page(ig)


class Tabs(unittest.TestCase):
    def test_every_setting_on_one_tab_and_one_only(self):
        """The user, 15 Dec 2026: "split it into tabs, it's too long to scroll"."""
        ig = ig_for(app(admin=True))
        seen = {}
        for sub, _label in ig_settings.SUBS:
            p = page(ig, sub)
            self.assertEqual(check(p), [], sub)
            for i in set(re.findall(r'"id": "((?:settings|copilot)\.\w+)', json.dumps(p))) - {'settings.sub'}:
                self.assertNotIn(i, seen, (sub, seen.get(i)))
                seen[i] = sub
        for i, sub in (('lang', 'general'), ('interview', 'general'), ('signout', 'general'), ('restore', 'general'),
                       ('diag', 'general'), ('record', 'general'), ('timer', 'displays'), ('key', 'displays'),
                       ('btn', 'displays'), ('ghosts', 'displays'), ('names', 'displays'), ('glass', 'displays'), ('most', 'displays'), ('chat', 'displays'),
                       ('comm_on', 'watch'), ('rpl_on', 'watch'), ('stream', 'watch'), ('mot_on', 'watch'),
                       ('whatsnew', 'about'), ('guide', 'about'), ('credits', 'about')):
            self.assertEqual(seen.get('settings.' + i), sub, i)
        self.assertEqual((seen.get('copilot.mic'), seen.get('copilot.talk')), ('mic', 'mic'))

    def test_most_cars_at_once_with_the_ghost_cars_off(self):
        """Issue #249: two drivers with them off never found the limit."""
        from acr_daily import ghostui
        a = app()
        a.ghost_cars_on.return_value = False
        ig = ig_for(a)
        p = page(ig, 'displays')
        self.assertEqual(check(p), [])
        self.assertIn('settings.most', json.dumps(p))
        self.assertNotIn('settings.glass', json.dumps(p))
        ig_settings.click(ig, 'most', '3')
        self.assertEqual(ghostui.most(ig_settings.ghost_cfg(a)), 3)

    def test_the_names_over_the_ghost_cars_on_until_switched_off(self):
        ig = ig_for(app(admin=True))
        ids = lambda: set(re.findall(r'"id": "settings\.(\w+)', json.dumps(page(ig, 'displays'))))
        self.assertTrue(ig_settings.ghost_cfg(ig.app)['names'])
        self.assertLessEqual({'names', 'always'}, ids())
        ig_settings.click(ig, 'names', 'off')
        self.assertFalse(ig_settings.ghost_cfg(ig.app)['names'])
        self.assertIn('names', ids())
        self.assertNotIn('always', ids(), 'it is about the names')
        ig_settings.click(ig, 'names', 'on')
        self.assertTrue(ig_settings.ghost_cfg(ig.app)['names'])
        # how many cars at once: 3, 5 or 10, nothing else
        from acr_daily import ghostui
        self.assertEqual(ghostui.most(ig_settings.ghost_cfg(ig.app)), 10)
        self.assertIn('most', ids())
        ig_settings.click(ig, 'most', '3')
        self.assertEqual(ghostui.most(ig_settings.ghost_cfg(ig.app)), 3)
        ig_settings.click(ig, 'most', '99')
        self.assertEqual(ghostui.most(ig_settings.ghost_cfg(ig.app)), 3)
        self.assertEqual(ghostui.most({'most': 'many'}), 10)

    def test_general_first_then_the_one_last_shown(self):
        ig = ig_for(app())
        self.assertEqual(ig_settings.sub_of(ig), 'general')
        ig_settings.click(ig, 'sub', 'watch')
        ig_settings.click(ig, 'sub', 'nope')
        self.assertEqual(ig_settings.sub_of(ig), 'watch')

    def test_each_tab_scrolls_on_its_own(self):
        a = app()
        g = ingameapp.InGameApp.__new__(ingameapp.InGameApp)
        g.app, g._mem, g._mods, g.tab, g.prep = a, {}, {}, 'settings', None
        with mock.patch.multiple(ingameapp.InGameApp, header=lambda s: box(None), status=lambda s: None,
                                 card_bar=lambda s: None):
            self.assertIn('"main:settings:general"', json.dumps(g.page()))
            ig_settings.click(g, 'sub', 'displays')
            self.assertIn('"main:settings:displays"', json.dumps(g.page()))


class InterviewOff(unittest.TestCase):
    """A player, 15 Dec 2026: "the possibility to disable the interview window post stage"."""

    def test_on_unless_switched_off(self):
        a = app()
        questionnaire.offer(a, DAILY)
        self.assertEqual(a.quiz['on'], DAILY['on'])

    def test_off_no_run_of_any_kind_asks(self):
        a = app()
        ig_settings.click(ig_for(a), 'interview', 'off')
        self.assertIs(a.s['interview'], False)
        a.save_settings.assert_called_once()
        for kind, on in (('daily', DAILY['on']), ('live', 'event:7/0'), ('league', 'event:8/1'), ('tt', 'tt:2026-12-14/1')):
            questionnaire.offer(a, dict(DAILY, kind=kind, on=on), early=True)
            questionnaire.offer(a, dict(DAILY, kind=kind, on=on))
            self.assertIsNone(a.quiz, kind)
        ig_settings.click(ig_for(a), 'interview', 'on')
        questionnaire.offer(a, dict(DAILY, on='2026-12-15/2'))
        self.assertIsNotNone(a.quiz)

    def test_switched_off_the_one_up_goes(self):
        a = app()
        questionnaire.offer(a, DAILY)
        ig_settings.click(ig_for(a), 'interview', 'off')
        self.assertIsNone(a.quiz)

    def test_switched_off_one_being_sent_still_goes(self):
        a = app()
        questionnaire.offer(a, DAILY, early=True)
        questionnaire.pick(a, 0)
        questionnaire.send(a, lambda fn, *x: fn(*x))      # (the run not on the server yet: waits)
        self.assertEqual(a.quiz['state'], 'queued')
        ig_settings.click(ig_for(a), 'interview', 'off')
        with mock.patch.object(questionnaire, '_go') as go:
            questionnaire.offer(a, DAILY)                 # (the run in: sent)
        go.assert_called_once()


class InterviewParts(unittest.TestCase):
    """NemethR, 25 Dec 2026: "I never add an audio message, would there be an option to just not even show it"."""

    def off(self, a, *parts):
        for p in parts:
            ig_settings.click(ig_for(a), 'ask', p)

    def test_all_three_until_picked_and_never_none(self):
        a = app()
        self.assertEqual(questionnaire.parts(a), questionnaire.TABS)
        self.off(a, 'voice')
        self.assertEqual(a.s['interviewParts'], ['question', 'text'])
        a.save_settings.assert_called_once()
        self.off(a, 'question', 'text')
        self.assertEqual(questionnaire.parts(a), ('text',), 'the last one stays')
        self.off(a, 'voice', 'question')
        self.assertEqual(questionnaire.parts(a), questionnaire.TABS)

    def test_shown_while_the_interview_is_on(self):
        a = app()
        self.assertIn('ask:voice', json.dumps(ig_settings.interview_panel(a)))
        a.s['interview'] = False
        self.assertNotIn('ask:voice', json.dumps(ig_settings.interview_panel(a)))

    def test_no_voice_step(self):
        a = app()
        self.off(a, 'voice')
        questionnaire.offer(a, DAILY)
        self.assertEqual(a.quiz['tab'], 'question')
        questionnaire.next_step(a)
        self.assertEqual(a.quiz['tab'], 'question', 'an answer first')
        questionnaire.pick(a, 0)
        questionnaire.next_step(a)
        self.assertEqual(a.quiz['tab'], 'text')
        questionnaire.next_step(a)
        self.assertEqual(a.quiz['tab'], 'text')
        questionnaire.back(a)
        self.assertEqual(a.quiz['tab'], 'question')
        with mock.patch.object(questionnaire, 'voice') as v:
            self.assertEqual(questionnaire.hotkey(a), 'text')      # (the comment key: to the text, nothing recorded)
            self.assertEqual(questionnaire.hotkey(a), 'type')
        v.assert_not_called()

    def test_one_alone(self):
        for part in questionnaire.TABS:
            a = app()
            self.off(a, *(t for t in questionnaire.TABS if t != part))
            questionnaire.offer(a, DAILY)
            self.assertEqual((a.quiz['tab'], a.quiz['tabs']), (part, (part,)))

    def test_no_text_an_event_that_asks_for_it_alone_shows_nothing(self):
        a = app()
        self.off(a, 'text')
        questionnaire.offer(a, dict(DAILY, kind='league', on='event:8/1'))
        self.assertIsNone(a.quiz)
        questionnaire.offer(a, DAILY)
        self.assertEqual(a.quiz['tabs'], ('question', 'voice'))

    def test_the_one_up_follows(self):
        a = app()
        questionnaire.offer(a, DAILY)
        self.off(a, 'question')
        self.assertEqual((a.quiz['tab'], a.quiz['tabs']), ('voice', ('voice', 'text')))


class News(unittest.TestCase):
    """WHAT'S NEW in the page: Previously lists every version before, each opens its own page."""

    def entry(self, n, earlier=()):
        return {'version': '0.1.%d' % n, 'date': '2026-12-01', 'title': 'T%d' % n, 'changes': ['c'], 'kinds': ['new'],
                'earlier': [self.entry(x) for x in earlier]}

    def test_previously(self):
        ig = ig_for(app())
        ig.browser = mock.Mock()
        ig.app.api.changelog.side_effect = [self.entry(20, (19, 18)), self.entry(20, (19, 18)), OSError(), self.entry(18, (17,)),
                                            self.entry(17)]

        def text():
            return json.dumps(ig_settings.news(ig.mem(ig_settings.TAB)), ensure_ascii=False)

        def press(action, arg=None):
            ig_settings.click(ig, action, arg)
            return text()
        with mock.patch.object(ig_settings.threading, 'Thread', lambda target, daemon=None: types.SimpleNamespace(start=target)):
            self.assertIn('Previously ›', press('whatsnew'))
            got = press('newslist')
            self.assertEqual(re.findall(r'T(\d+)', got), ['19', '18'])
            self.assertIn("The server can't be reached.", got)
            got = press('newslist')
            self.assertEqual(re.findall(r'T(\d+)', got), ['19', '18', '17'])
            self.assertNotIn("can't be reached", got)
            got = press('newspick', '0.1.18')
            self.assertEqual(re.findall(r'"T(\d+)"', got), ['18'])
            self.assertIn("NEW IN 0.1.18", got)
            with mock.patch.object(ig_settings.webbrowser, 'open') as site:
                press('changelog')
            self.assertTrue(site.call_args.args[0].endswith('#v0.1.18'))
            self.assertEqual(re.findall(r'T(\d+)', press('newsback')), ['19', '18', '17'])
            self.assertEqual(re.findall(r'"T(\d+)"', press('newsback')), ['20', '19', '18'])


class SplitWindow(unittest.TestCase):
    def test_the_switch_in_the_game(self):
        a = mock.Mock(s={'overlay': {}})
        a.split_window_on.return_value = True
        ig_settings.click(ig_for(a), 'splitwin', 'on')                        # (on already)
        a.toggle_split_window.assert_not_called()
        ig_settings.click(ig_for(a), 'splitwin', 'off')
        a.toggle_split_window.assert_called_once_with()


if __name__ == '__main__':
    unittest.main()
