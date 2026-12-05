"""TV holding its cut while WATCH's commentators say a line (commentator.talking): the director's next driver, the
studio's next page, the move to the other daily. (The stream overlay's own AI voice is gone: the user, 2 Dec 2026,
"remove the AI commentary from the stream overlay, i will only use the one in game".)"""
import array
import os
import time
import unittest
from types import SimpleNamespace
from unittest import mock

from acr_daily import commentator, ig_tv, ig_watch
from acr_daily.watch import Watch


class Holds(unittest.TestCase):
    def setUp(self):
        self.on = False
        p = mock.patch.object(commentator, 'talking', lambda now=None: self.on)
        p.start()
        self.addCleanup(p.stop)

    def test_the_director_waits_for_the_line(self):
        ds = [SimpleNamespace(id=1, standing=False), SimpleNamespace(id=2, standing=False)]
        w = Watch(SimpleNamespace(dailies={}))
        w.start('daily', 1)
        w.drivers = lambda: ds
        w.where = lambda d, now=None: {'gap': 500 if d.id == 2 else 900}
        w.auto_driver, w.target, w._auto_at = True, 1, 0.0
        self.on = True
        self.assertEqual(w.followed().id, 1, 'held: still the car the line is about')
        self.on = False
        self.assertEqual(w.followed().id, 2, 'the line said: the director\'s pick')

    def test_the_studio_page_waits_for_the_line(self):
        w = SimpleNamespace(kind='daily', slot=1, ch=lambda: {}, judge=lambda: None, held=lambda: {})
        entries = [{'name': 'osiek', 'totalMs': 520000}]
        p = ig_watch.STUDIO_PAGE_S
        with mock.patch.object(ig_watch, '_stage_map', lambda w: None):
            ig_watch._studio(w, entries, 1000.0)
            first = w._studio_now[0]
            self.on = True
            for k in range(1, int(p * 1.5) + 1):                          # (a second at a time, as frames come)
                ig_watch._studio(w, entries, 1000.0 + k)
            self.assertEqual(w._studio_now[0], first, 'held on its page while the line is said')
            self.on = False
            ig_watch._studio(w, entries, 1000.0 + p * 1.5 + 1)
            self.assertEqual(w._studio_now[0], first, 'a moment more once the line ends (TV 3 Dec 2026)')
            end = 1000.0 + p * 1.5 + 1
            for k in range(1, int(ig_watch.STUDIO_TAIL_S) + 2):
                ig_watch._studio(w, entries, end + k)
            self.assertNotEqual(w._studio_now[0], first, 'then on to the next page')
            # (not shown for a minute: on from where it was, not jumped)
            was = w._studio_now[0]
            ig_watch._studio(w, entries, end + int(ig_watch.STUDIO_TAIL_S) + 61)
            self.assertEqual(w._studio_now[0], was)

    def test_the_studio_page_waits_for_its_names_but_not_for_ever(self):
        w = SimpleNamespace(kind='daily', slot=1, ch=lambda: {}, judge=lambda: None, held=lambda: {})
        entries = [{'name': 'Ann', 'steamId': 1, 'totalMs': 520000}, {'name': 'Bob', 'steamId': 2, 'totalMs': 520400}]
        p = ig_watch.STUDIO_PAGE_S
        self.assertGreaterEqual(p, 20.0, 'slow enough to talk a page through')
        with mock.patch.object(ig_watch, '_stage_map', lambda w: None), \
                mock.patch.object(ig_watch, '_studio_talk', lambda: True):
            ig_watch._studio(w, entries, 1000.0)
            self.assertEqual(w._studio_now[0], 'top')
            self.assertEqual([(c['name'], c['role'], c['gap']) for c in w._studio_cast],
                             [('Ann', 'top', None), ('Bob', 'second', 400)])
            for k in range(1, int(p + ig_watch.STUDIO_HOLD_MAX_S) - 1):
                ig_watch._studio(w, entries, 1000.0 + k)
            self.assertEqual(w._studio_now[0], 'top', 'held while its names are said')
            for k in range(int(p + ig_watch.STUDIO_HOLD_MAX_S), int(p + ig_watch.STUDIO_HOLD_MAX_S) + 3):
                ig_watch._studio(w, entries, 1000.0 + k)
            self.assertEqual(w._studio_now[0], 'stage', 'never stuck on one page')

    def test_tv_moves_after_the_line(self):
        a = SimpleNamespace(dailies={1: {'live': []}, 2: {'live': [{'state': 'live', 'name': 'Ann'}]}})
        a.watch = SimpleNamespace(on=True, kind='daily', slot=1, rows=lambda now: [])
        a._pulse = lambda: SimpleNamespace(in_menus=lambda: False)
        a.tv = {'on': True, 'slot': 1, 'empty_at': None, 'move': None}
        ig = SimpleNamespace(app=a, cmd={'n': 0, 'do': None})
        import acr_daily.ig_daily as igd
        old, igd.refresh_live = igd.refresh_live, lambda ig, kind: None
        try:
            t0 = time.monotonic()
            ig_tv.tick(ig, t0)
            self.on = True
            ig_tv.tick(ig, t0 + ig_tv.EMPTY_S + 1)
            self.assertIsNone(a.tv['move'], 'the line about the studio\'s page first')
            self.on = False
            ig_tv.tick(ig, t0 + ig_tv.EMPTY_S + 2)
            self.assertEqual(a.tv['move']['to'], 2)
            self.on = True
            ig_tv.tick(ig, t0 + ig_tv.EMPTY_S + ig_tv.NOTICE_S + 3)
            self.assertEqual(ig.cmd['do'], None, 'the notice held while the line says where we go')
            self.on = False
            ig_tv.tick(ig, t0 + ig_tv.EMPTY_S + ig_tv.NOTICE_S + 4)
            self.assertEqual(ig.cmd['do'], 'menu')
        finally:
            igd.refresh_live = old


class ReporterSegment(unittest.TestCase):
    """Jimmie's segment said to its end, the driver's team radio in it (the user, 2 Dec 2026: "jimmie is with some
    driver xxx but then nothing happens. I cant hear any voice message"): a line whose number can't be said (the words
    after the number missing from the pack) is replaced, not the end of it; no replay cuts in."""

    def booth(self, events=('reporter_call', 'reporter_thanks', 'replay_intro', 'replay_crash')):
        import os
        import random
        import tempfile
        bank = commentator.Bank('xx', folder=tempfile.mkdtemp())
        for e in events:
            bank.by_event[e] = [{'id': '%s%d' % (e, i), 'e': e, 'v': 'lead', 't': e, 'f': '%s%d.mp3' % (e, i),
                                 'ms': 2000} for i in range(3)]
        bank.voices = {'lead': {'label': 'COMMENTARY'}, 'colour': {'label': 'ANALYSIS'}}

        class Player:
            def __init__(self):
                self.busy, self.played = False, []

            def play(self, path, volume):
                self.played.append(os.path.basename(path))

            def stop(self):
                pass
        return commentator.Booth(bank, Player(), None, clock=lambda: 0.0, rnd=random.Random(1))

    RADIO = {'id': 'radio-9', 'e': 'radio', 'v': 'radio', 't': '', 'path': 'r9.wav', 'ms': 4000}
    # ("Jimmie's found a driver who did {TIME}!": its words after the number not in the pack)
    ANON = {'id': 'anon', 'e': 'reporter_anon_time', 'v': 'lead', 't': 'A driver who did {TIME}! Go ahead!',
            'f': 'a1.mp3', 'parts': [{'f': 'a1.mp3', 'ms': 900}, {'slot': 'TIME'}, {'f': 'gone.mp3', 'ms': 700}]}

    def say_all(self, b, t=0.0, n=12):
        for _ in range(n):
            t += 3.0
            b.step(t, 80)
        return b.player.played

    def test_a_line_it_cannot_say_is_replaced_and_the_radio_still_plays(self):
        b = self.booth()
        b.push('reporter_call', 0.0, prio=7, exp=8.0, line=self.ANON, rest=[self.RADIO], rest_event='reporter',
               vals={'TIME': 295396})
        played = self.say_all(b)
        self.assertTrue(played[0].startswith('reporter_call'), played)
        self.assertIn('r9.wav', played)

    def test_none_to_say_instead_the_rest_goes_on(self):
        b = self.booth(events=('reporter_thanks',))
        b.push('reporter_call', 0.0, prio=7, exp=8.0, line=self.ANON, rest=[self.RADIO], rest_event='reporter',
               vals={'TIME': 295396})
        self.assertIn('r9.wav', self.say_all(b))

    def test_no_replay_starts_in_the_middle_of_it(self):
        from acr_daily import tvshow
        b = self.booth()
        self.assertFalse(tvshow.reporting(b, 0.0))
        b.push('reporter', 0.0, prio=7, chain=True, exp=12.0, line=self.RADIO, rest_event='reporter')
        self.assertTrue(tvshow.reporting(b, 0.0))


class RadioPick(unittest.TestCase):
    """Which answer Jimmie tells: someone else's team radio first (the viewer's own was played when they came), and
    with nothing new, a team radio again now and then (the user, 2 Dec 2026)."""

    def reporter(self):
        from acr_daily import tvshow
        r = tvshow.Reporter()
        r.mine_sid = '1'
        r.live = {'answers': [dict(id=11, steamId='1', name='me', q=None, a=None, updated=5, ms=1, voice=2),
                              dict(id=12, steamId='2', name='them', q=None, a=None, updated=4, ms=1, voice=3)]}
        r.radio = {2: ('r2.wav', 4000), 3: ('r3.wav', 4000)}
        return r

    def test_someone_else_s_first_and_not_mine(self):
        r = self.reporter()
        bank = commentator.Bank('xx', folder='.')
        self.assertEqual(r.pick(bank, 0.0)['name'], 'them')
        r.told.add((12, 4))
        self.assertIsNone(r.pick(bank, None))

    def test_another_driver_before_the_same_one_again(self):
        # (joi's answer on daily 1, then theirs on daily 2 seven minutes later: the Spanish TV watch, 5 Dec 2026)
        from acr_daily import tvshow
        r = tvshow.Reporter()
        r.live = {'answers': [dict(id=21, steamId='5', name='joi', q=None, a=None, updated=9, ms=1, voice=5),
                              dict(id=22, steamId='6', name='kei', q=None, a=None, updated=8, ms=1, voice=6)]}
        r.radio = {5: ('r5.wav', 4000), 6: ('r6.wav', 4000)}
        bank = commentator.Bank('xx', folder='.')
        r.heard['joi'] = 100.0
        self.assertEqual(r.pick(bank, 400.0)['name'], 'kei')
        self.assertEqual(r.pick(bank, 100.0 + tvshow.SAME_DRIVER_S + 1)['name'], 'joi')

    def test_played_again_after_a_while(self):
        from acr_daily import tvshow
        r = self.reporter()
        bank = commentator.Bank('xx', folder='.')
        r.told.add((12, 4))
        r.radio_at[3] = 100.0
        self.assertIsNone(r.pick(bank, 100.0 + tvshow.RADIO_AGAIN_S - 1))
        self.assertEqual(r.pick(bank, 100.0 + tvshow.RADIO_AGAIN_S + 1)['name'], 'them')


class VoicePerRun(unittest.TestCase):
    """A voice message recorded for daily 1 is not daily 2's (the user, 2 Dec 2026)."""

    def test_the_last_run_s_recording_is_not_taken(self):
        from acr_daily import questionnaire, radio
        m = radio.Mic('.', '', 1.0)
        m.on, m.state, m.path, m.ms = '2026-12-02/1', 'saved', 'a.wav', 3000
        app = SimpleNamespace(_mic=m)
        z = {'on': '2026-12-02/2', 'voice': None}
        questionnaire._voice_state(app, z)
        self.assertIsNone(z['voice'])
        z1 = {'on': '2026-12-02/1', 'voice': None}
        questionnaire._voice_state(app, z1)
        self.assertEqual(z1['voice']['path'], 'a.wav')

    def test_recorded_again_after_delete_is_kept(self):
        """RECORD, DELETE, RECORD again: the second recording is the message (it was "Nothing recorded yet": both
        saved to the run's one file, the path already taken; the user, 2 Dec 2026)."""
        import tempfile
        from acr_daily import questionnaire, radio
        # (a second of a loud 2 kHz tone at 16 kHz; samples in pairs: the recorder halves the rate by their mean)
        loud = array.array('h', [9000, 9000, -9000, -9000] * 4000).tobytes()

        class FakeMic:                                                    # (voice.Mic: one read, then STOP)
            ok = True

            def __init__(self, name):
                self.n = 0

            def read(self):
                self.n += 1
                if self.n > 1:
                    m._stop.set()
                    return None
                return loud

            def close(self):
                pass

        class Now:                                                        # (the mic thread run there and then)
            def __init__(self, target=None, **kw):
                self.target = target

            def start(self):
                self.target()

        with tempfile.TemporaryDirectory() as d, mock.patch('acr_daily.voice.Mic', FakeMic), \
                mock.patch('acr_daily.radio.threading.Thread', Now):
            m = radio.Mic(d, '', 1.0)
            app = SimpleNamespace(_mic=m, quiz={'on': '2026-12-02/1', 'state': 'ask', 'voice': None})
            with mock.patch.object(questionnaire, 'mic', lambda app_: m):
                questionnaire.voice(app, 'rec')                          # (recorded and saved at once)
                questionnaire._voice_state(app, app.quiz)
                self.assertIsNotNone(app.quiz['voice'])
                questionnaire.voice(app, 'redo')                         # DELETE
                questionnaire._voice_state(app, app.quiz)
                self.assertIsNone(app.quiz['voice'])                     # (the deleted one doesn't come back)
                questionnaire.voice(app, 'rec')                          # RECORD again
                self.assertEqual(m.state, 'saved')
                questionnaire._voice_state(app, app.quiz)
                self.assertIsNotNone(app.quiz['voice'])                  # (kept: SEND sends it)
                self.assertEqual(app.quiz['voice']['path'], m.path)

    def test_each_run_records_into_its_own_file(self):
        from acr_daily import radio
        m = radio.Mic('.', '', 1.0)
        with mock.patch('threading.Thread'):
            m.start('2026-12-02/1')
            f1 = m.file
            m.state = 'idle'
            m.start('2026-12-02/2')
        self.assertNotEqual(f1, m.file)


class PackFiles(unittest.TestCase):
    """The commentary pack carries every piece of a line with a number in it (tools/commentary/pack.py)."""

    def test_the_words_after_the_number_go_in(self):
        import importlib.util
        import os
        path = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
                            'tools', 'commentary', 'pack.py')
        spec = importlib.util.spec_from_file_location('pack', path)
        pack = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(pack)
        bank = {'lines': [{'f': 'a.mp3', 'parts': [{'f': 'a.mp3'}, {'slot': 'TIME'}, {'f': 'b.mp3'}]}],
                'nums': {'lead': {'m5': {'f': 'n5.mp3'}}},
                'names': {'7': {'lines': {'rep': [{'f': 'x.mp3'}], 'go': {'f': 'y.mp3'}}}}}
        self.assertEqual(pack.bank_files(bank), {'a.mp3', 'b.mp3', 'n5.mp3', 'x.mp3', 'y.mp3'})


class RankedAnswers(unittest.TestCase):
    """RANKED TV's reporter: the ranked stage watched, its drivers' answers and voice messages (the user, 2 Dec 2026:
    "Players should be able to record and upload message for each (daily or ranked) event. And everyone else should be
    able to hear it")."""
    def w(self, kind, ch, held=None):
        return SimpleNamespace(kind=kind, ch=lambda: ch, held=lambda: held or {})

    def test_what_the_answers_are_on(self):
        from acr_daily import tvshow
        self.assertEqual(tvshow.answers_on(self.w('daily', {'id': '2026-12-02/1'})), '2026-12-02/1')
        ranked = self.w('event', {'id': 'league:41:2', 'eventId': 41, 'stageNo': 2}, {'kind': 'live', 'session': ('x', 1)})
        self.assertEqual(tvshow.answers_on(ranked), 'event:41/2')
        club = self.w('event', {'id': 'league:5:0', 'eventId': 5, 'stageNo': 0}, {'kind': 'league'})
        self.assertIsNone(tvshow.answers_on(club))                  # (a club's comments: for whoever runs it)
        self.assertIsNone(tvshow.answers_on(self.w('tt', {'id': 'tt:2026-11-30/1'})))

    def test_daily_tv_hears_both_dailies(self):
        # (the user, 2 Dec 2026: "i want to hear both dailies, there is description already": the card says DAILY 2)
        from acr_daily import tvshow
        a = SimpleNamespace(dailies={1: {'ch': {'id': '2026-12-02/1'}}, 2: {'ch': {'id': '2026-12-02/2'}}})
        self.assertEqual(tvshow.answers_ons(a, self.w('daily', {'id': '2026-12-02/2'})), ['2026-12-02/2', '2026-12-02/1'])
        ranked = self.w('event', {'id': 'league:41:2', 'eventId': 41, 'stageNo': 2}, {'kind': 'live', 'session': ('x', 1)})
        self.assertEqual(tvshow.answers_ons(a, ranked), ['event:41/2'])          # (RANKED TV: its stage only)
        live = {'2026-12-02/1': {'answers': [{'id': 1, 'updated': 100}], 'poll': {'n': 3}},
                '2026-12-02/2': {'answers': [{'id': 2, 'updated': 200}], 'poll': {'n': 5}}}
        a.api = SimpleNamespace(comments_live=lambda on: live[on])
        r = tvshow.Reporter()
        a.s = {}
        r._ask_live(a, ['2026-12-02/1', '2026-12-02/2'])
        self.assertEqual([(x['id'], x['on']) for x in r.live['answers']], [(2, '2026-12-02/2'), (1, '2026-12-02/1')])
        self.assertEqual(r.live['poll'], {'n': 3})                               # (the poll: the daily on screen)

        def down(on):
            raise OSError('offline')
        a.api.comments_live = down
        r._ask_live(a, ['2026-12-02/1', '2026-12-02/2'])
        self.assertEqual(len(r.live['answers']), 2)                              # (none answered: the list kept)

    def test_the_other_dailys_message_is_said_so(self):
        import random
        import tempfile
        import time as t_
        from acr_daily import tvshow
        bank = commentator.Bank('xx', folder=tempfile.mkdtemp())
        for e, v in (('radio_recall', 'lead'), ('radio_react', 'lead'), ('radio_intro', 'reporter'),
                     ('radio_other_intro', 'reporter'), ('radio_other_recall', 'lead'), ('reporter_other', 'lead'),
                     ('reporter_call', 'lead'), ('reporter_time', 'lead')):
            bank.by_event[e] = [{'id': '%s%d' % (e, i), 'e': e, 'v': v, 't': e, 'f': '%s%d.mp3' % (e, i), 'ms': 2000}
                                for i in range(3)]
        b = commentator.Booth(bank, None, None, clock=lambda: 0.0, rnd=random.Random(2))
        r = tvshow.Reporter()
        r.on, r.here = ('2026-12-02/1', '2026-12-02/2'), '2026-12-02/1'
        r.live = {'answers': [{'id': 5, 'steamId': '7', 'name': 'Kalle', 'q': None, 'a': None, 'ms': 250000,
                               'voice': 9, 'on': '2026-12-02/2', 'updated': t_.time() * 1000 - 3600 * 1000}]}
        r.radio[9] = ('r9.wav', 4000)
        self.assertTrue(r.tell(b, 100.0))
        p = b.pending[0]
        self.assertEqual(p['line']['e'], 'radio_other_recall')
        self.assertEqual(p['rest'][0]['on'], '2026-12-02/2')                # (its card: DAILY 2)

    def test_not_the_driver_on_the_stage_now(self):
        # (the TV watch of 3 Dec 2026: なぽりたん's answer from an earlier run told while they drove again on screen,
        # Jimmie "fresh out of the car" with them at 84 % of the stage)
        from acr_daily import tvshow
        bank = SimpleNamespace(has=lambda ev: True)
        r = tvshow.Reporter()
        r.live = {'answers': [{'id': 1, 'steamId': '7', 'name': 'Kalle', 'q': 1, 'a': 2, 'ms': 1, 'updated': 2}]}
        driving = SimpleNamespace(sid='7', name='Kalle', fin_ms=None)
        w = SimpleNamespace(replay=None, drivers=lambda: [driving])
        r.driving = tvshow.on_road(w)
        self.assertIsNone(r.pick(bank))
        driving.sid = ''                                  # (no Steam id from the relay: by name)
        r.driving = tvshow.on_road(w)
        self.assertIsNone(r.pick(bank))
        driving.fin_ms = 250000                           # (finished: now it is news)
        r.driving = tvshow.on_road(w)
        self.assertEqual(r.pick(bank)['id'], 1)

    def test_no_daily_words_on_ranked_tv(self):
        from acr_daily import tvshow
        bank = SimpleNamespace(by_event={'radio_intro': [{'t': "Here's a message from today's daily!"},
                                                         {'t': 'A word from the stage!'}]})
        r = tvshow.Reporter()
        self.assertEqual(len(r._lines(bank, 'radio_intro')), 2)
        r.ranked = True
        self.assertEqual([x['t'] for x in r._lines(bank, 'radio_intro')], ['A word from the stage!'])

class Recall(unittest.TestCase):
    """A team radio heard again, or sent a while ago: the booth recalls it for those just tuned in, with its card (the
    user, 2 Dec 2026: "let commentators recall or replay the answer for those tuning in")."""
    def booth(self):
        import random
        import tempfile
        bank = commentator.Bank('xx', folder=tempfile.mkdtemp())
        for e, v in (('radio_recall', 'lead'), ('radio_react', 'lead'), ('radio_intro', 'reporter'),
                     ('reporter_call', 'lead'), ('reporter_time', 'lead')):
            bank.by_event[e] = [{'id': '%s%d' % (e, i), 'e': e, 'v': v, 't': e, 'f': '%s%d.mp3' % (e, i), 'ms': 2000}
                                for i in range(3)]
        bank.voices = {'lead': {'label': 'COMMENTARY'}, 'colour': {'label': 'ANALYSIS'}}
        return commentator.Booth(bank, None, None, clock=lambda: 0.0, rnd=random.Random(2))

    def reporter(self, updated):
        from acr_daily import tvshow
        r = tvshow.Reporter()
        r.on = '2026-12-02/1'
        r.live = {'answers': [{'id': 5, 'steamId': '7', 'name': 'Kalle', 'q': None, 'a': None, 'updated': updated,
                               'ms': 250000, 'voice': 9}]}
        r.radio[9] = ('r9.wav', 4000)
        return r

    def chain(self, b):
        p = b.pending[0]
        return [p['line'].get('e')] + [y.get('e') for y in p['rest']]

    def test_an_old_message_is_recalled(self):
        import time as t_
        b = self.booth()
        r = self.reporter(t_.time() * 1000 - 3600 * 1000)        # (sent an hour ago)
        self.assertTrue(r.tell(b, 100.0))
        self.assertEqual(self.chain(b), ['radio_recall', 'radio', 'radio_react'])
        clip = b.pending[0]['rest'][0]
        self.assertEqual((clip['who'], clip['sid'], clip['on']), ('Kalle', '7', '2026-12-02/1'))   # (its card)

    def test_a_fresh_one_is_news_then_recalled_when_played_again(self):
        from acr_daily import tvshow
        import time as t_
        b = self.booth()
        r = self.reporter(t_.time() * 1000 - 60 * 1000)          # (sent a minute ago)
        self.assertTrue(r.tell(b, 100.0))
        self.assertNotEqual(self.chain(b)[0], 'radio_recall')
        b.pending = []
        self.assertTrue(r.tell(b, 100.0 + tvshow.RADIO_AGAIN_S + 1))   # (nothing new: played again)
        self.assertEqual(self.chain(b)[0], 'radio_recall')

    def test_the_card_of_a_ranked_message(self):
        from acr_daily import tvshow
        a = SimpleNamespace(dailies={}, s={})
        w = SimpleNamespace(ch=lambda: {'id': 'league:41:2'}, held=lambda: {})
        f = tvshow.radio_facts(a, w, {'sid': '7', 'on': 'event:41/2'})
        self.assertEqual(f['daily'], 'RANKED · SS3')
        self.assertEqual(tvshow.radio_facts(a, w, {'sid': '7', 'on': '2026-12-02/2'})['daily'], 'DAILY 2')


class TimeLeft(unittest.TestCase):
    def test_hours_and_minutes_with_their_units(self):
        """The user, 2 Dec 2026: "dont write 1:30 ... Write like 1h30m"."""
        from acr_daily import i18n
        self.assertEqual(i18n.time_left(7 * 3600 + 40 * 60 + 59), '7h 40m')
        self.assertEqual(i18n.time_left(3600 + 5 * 60), '1h 05m')
        self.assertEqual(i18n.time_left(45 * 60), '45m')
        self.assertEqual(i18n.time_left(-5), '0m')

class SilentOrNoisy(unittest.TestCase):
    """Voice messages that sounded like noise on TV (the user, 2 Dec 2026): two were silence from start to end (a muted
    microphone: their loudest sample 1 of 32767) made into 20 s of static, and the radio made a voice's background as
    loud as the voice."""
    def wav(self, samples, rate=8000):
        import array
        import tempfile
        import wave
        path = os.path.join(tempfile.mkdtemp(), 'in.wav')
        with wave.open(path, 'wb') as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(rate)
            w.writeframes(array.array('h', (max(-32767, min(32767, int(x))) for x in samples)).tobytes())
        return path

    def test_silence_is_no_message(self):
        import random
        from acr_daily import radio
        rnd = random.Random(1)
        silent = self.wav([rnd.choice((-1, 0, 1)) for _ in range(8000 * 12)])
        self.assertFalse(radio.wav_voiced(silent))
        with self.assertRaises(radio.Silent):
            radio.team_radio(silent, silent[:-4] + '-r.wav')

    def test_a_silent_recording_is_not_kept_and_says_why(self):
        from acr_daily import radio
        import tempfile
        mic = SimpleNamespace(ok=True, read=mock.Mock(side_effect=[bytes(3200)] * 5 + [None] * 1000),
                              close=lambda: None)
        m = radio.Mic(tempfile.mkdtemp(), '', 1.0)
        with mock.patch('acr_daily.voice.Mic', return_value=mic), mock.patch.object(radio, 'MAX_S', 0.2):
            m._run()
        self.assertEqual(m.state, 'failed')
        self.assertIn('SETTINGS', m.err)
        self.assertIsNone(m.path)

    def test_the_room_between_words_stays_down(self):
        """Speech (a tone in bursts) over a mic's hiss: between the bursts the radio is much quieter than in them."""
        import math
        import random
        import wave
        import array
        from acr_daily import radio
        rnd = random.Random(2)
        rate, xs = 8000, []
        for k in range(8):                                   # (0.5 s of voice, 0.5 s of the room's hiss, in turn)
            for i in range(rate // 2):
                hiss = rnd.uniform(-300, 300)
                xs.append(hiss + (6000 * math.sin(2 * math.pi * 700 * i / rate) if k % 2 == 0 else 0))
        src = self.wav(xs)
        dst = src[:-4] + '-r.wav'
        radio.team_radio(src, dst)
        with wave.open(dst, 'rb') as w:
            a = array.array('h')
            a.frombytes(w.readframes(w.getnframes()))
        lead = len(a) - len(xs) - int(rate * 0.06)            # (the static, beep and gap before the voice)
        lead = max(0, lead - int(rate * (0.11 + 0.035 + 0.06)))
        def rms(lo, hi):
            seg = a[lead + lo:lead + hi]
            return math.sqrt(sum(x * x for x in seg) / max(1, len(seg)))
        voice = rms(int(rate * 0.1), int(rate * 0.4))
        room = rms(int(rate * 0.75), int(rate * 0.95))
        self.assertGreater(voice / max(1.0, room), 6.0)

if __name__ == '__main__':
    unittest.main()
