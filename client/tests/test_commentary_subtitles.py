"""WATCH's commentary subtitles (the user, 3 Dec 2026: "commentary subtitles at the very top (not in a box, just text)
for the english commentaries, for all 10 ... languages. Make sure that any replay signs should be below the subtitles.
Add in settings that you can turn off or on subtitles"): the line said, in the app's language from the pack's
subs/<lang>.json (English words where none), numbers written in, a switch in SETTINGS, the band kept at the top."""
import json
import os
import random
import sys
import tempfile
import unittest
from types import SimpleNamespace
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from acr_daily import commentator as cm  # noqa: E402
from test_commentator import ALL, PLAIN_DAY, FakePlayer, bank_of  # noqa: E402


class Subtitles(unittest.TestCase):
    def setUp(self):
        self.t = [1000.0]
        self.b = cm.Booth(bank_of(ALL), FakePlayer(), cm.History(os.path.join(tempfile.mkdtemp(), 'h.json')),
                          clock=lambda: self.t[0], rnd=random.Random(5))
        self.b.bank.lang = 'en'
        self.b.today = lambda: PLAIN_DAY
        self.b.reset(('daily', 1, 0))
        cm._welcomed_at = cm._tv_seen_at = -1e9
        cm._subs_cache.clear()

    def say(self, line):
        self.b.push('scene', self.t[0], line=dict({'e': 'scene', 'v': 'lead', 'f': 'x.mp3', 'ms': 1500, 'sc': 's',
                                                   'n': 0}, **line))
        self.assertEqual(self.b.step(self.t[0], 80), 'scene')

    def test_english_words_then_nothing_once_said(self):
        self.say({'id': 'a1', 't': 'Flat out over the crest!'})
        self.assertEqual(self.b.subtitle('en', self.t[0]), {'text': 'Flat out over the crest!', 'voice': 'lead'})
        self.assertIsNone(self.b.subtitle('en', self.b.now_line['until'] + cm.CAPTION_LINGER_S + 0.1))

    def test_the_apps_language_from_the_pack_else_english(self):
        os.makedirs(os.path.join(self.b.bank.folder, 'subs'))
        with open(os.path.join(self.b.bank.folder, 'subs', 'fr.json'), 'w', encoding='utf-8') as f:
            json.dump({'lines': {'a1': 'À fond sur la bosse !'}}, f)
        self.say({'id': 'a1', 't': 'Flat out over the crest!'})
        self.assertEqual(self.b.subtitle('fr', self.t[0])['text'], 'À fond sur la bosse !')
        self.assertEqual(self.b.subtitle('de', self.t[0])['text'], 'Flat out over the crest!')   # (no de yet)

    def test_numbers_written_in(self):
        self.assertEqual(cm.fill_slots('A {TIME} for him, {GAP} back.', {'TIME': 83456, 'GAP': 1234}),
                         'A 1:23.5 for him, 1.2 back.')
        self.assertEqual(cm.fill_slots('{TIME} !', {'TIME': 83456}, 'fr'), '1:23,5 !')
        self.assertEqual(cm.fill_slots('It is {CLOCK}.', {'CLOCK': (14, 5)}), 'It is 14:05.')
        self.assertEqual(cm.fill_slots('A {TIME} run', {}), 'A run')

    def test_japanese_and_chinese_read_a_time_not_a_clock(self):
        self.assertEqual(cm.fill_slots('{TIME}', {'TIME': 83456}, 'ja'), '1分23秒5')
        self.assertEqual(cm.fill_slots('{GAP}', {'GAP': 1234}, 'zh'), '1.2')
        self.assertEqual(cm.fill_slots('{TIME}', {'TIME': 59960}, 'en'), '1:00.0')   # (never 0:60.0)

    def test_a_drivers_line_is_a_template_with_their_name(self):
        os.makedirs(os.path.join(self.b.bank.folder, 'subs'))
        with open(os.path.join(self.b.bank.folder, 'subs', 'de.json'), 'w', encoding='utf-8') as f:
            json.dump({'lines': {'n1': 'Schauen wir bei {n} vorbei.'}}, f)
        self.say({'id': 'n1', 't': 'Let\'s join Németh Roland.', 'nm': 'Németh Roland'})
        self.assertEqual(self.b.subtitle('de', self.t[0])['text'], 'Schauen wir bei Németh Roland vorbei.')
        self.assertEqual(self.b.subtitle('en', self.t[0])['text'], 'Let\'s join Németh Roland.')

    def test_two_said_at_once_the_second_half_keyed_id_hash_2(self):
        os.makedirs(os.path.join(self.b.bank.folder, 'subs'))
        with open(os.path.join(self.b.bank.folder, 'subs', 'fr.json'), 'w', encoding='utf-8') as f:
            json.dump({'lines': {'m1': 'Quelle bosse !', 'm1#2': 'Incroyable !'}}, f)
        self.say({'id': 'm1', 't': 'What a crest!', 't2': 'Incredible!'})
        self.assertEqual(self.b.subtitle('fr', self.t[0])['text'], 'Quelle bosse ! Incroyable !')
        self.t[0] += 30
        self.say({'id': 'm2', 'id2': 'own', 't': 'What a crest!', 't2': 'Incredible!'})   # (id2: its own key)
        self.assertEqual(self.b.subtitle('fr', self.t[0])['text'], 'What a crest! Incredible!')

    def test_the_switch_in_settings(self):
        from acr_daily import ig_settings
        a = SimpleNamespace(s={}, save_settings=lambda: None)
        self.assertTrue(cm.opts(a.s)['subs'])                         # (on unless turned off)
        ig_settings.click(SimpleNamespace(app=a), 'comm_subs', 'off')
        self.assertFalse(cm.opts(a.s)['subs'])
        self.assertIsNotNone(ig_settings.commentary_panel(a))
        ig_settings.click(SimpleNamespace(app=a), 'comm_subs', 'on')
        self.assertTrue(cm.opts(a.s)['subs'])

    def test_module_subtitle_follows_the_switch(self):
        self.say({'id': 'a1', 't': 'Here he comes!'})
        app = SimpleNamespace(s={})
        with mock.patch.object(cm, '_booth', self.b), mock.patch.object(self.b, 'session', ('daily', 1, 0)), \
                mock.patch.object(cm, 'app_lang', lambda: 'en'):
            self.assertEqual(cm.subtitle(app, self.t[0])['text'], 'Here he comes!')
            app.s['commentary'] = {'subs': False}
            self.assertIsNone(cm.subtitle(app, self.t[0]))


class TopBand(unittest.TestCase):
    """The words at the very top, everything else (the REPLAY bug first) below them."""

    def test_band_and_the_words_over_it(self):
        from acr_daily import ig_watch
        a = SimpleNamespace(s={})
        self.assertIsNotNone(ig_watch._band(a))
        node = ig_watch.col(ig_watch._band(a), ig_watch.txt('REPLAY'))
        with mock.patch.object(cm, 'subtitle', lambda a, now=None: {'text': 'Big moment!', 'voice': 'lead'}):
            out = ig_watch._with_subtitle(a, node)
        self.assertEqual(out['t'], 'stack')
        words = json.dumps(out)
        self.assertIn('Big moment!', words)
        self.assertLess(words.index('REPLAY'), words.index('Big moment!'))   # (the broadcast under, the words on top)
        a.s['commentary'] = {'subs': False}
        self.assertIsNone(ig_watch._band(a))
        self.assertIs(ig_watch._with_subtitle(a, node), node)


if __name__ == '__main__':
    unittest.main()


class SubsTool(unittest.TestCase):
    """tools/commentary/subs.py: what is translated, and a translation checked before it is kept."""

    def setUp(self):
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
                                        'tools', 'commentary'))
        import subs
        self.subs = subs

    def test_collect_unique_texts_templates_and_second_halves(self):
        bank = {'lines': [{'id': 'a', 'e': 'x', 't': 'Hello {TIME}'}, {'id': 'b', 'e': 'x', 't': 'Hello {TIME}'},
                          {'id': 'c', 'e': 'x', 't': 'One', 't2': 'Two'}, {'id': 'd', 'e': 'x', 't': 'Three', 't2': 'Four',
                                                                           'id2': 'd2'},
                          {'id': 'num', 'e': 'nl_5', 't': 'five'}],
                'names': {'1': {'name': 'Bob', 'lines': {'join': [{'id': 'j1', 't': "Let's join Bob."},
                                                                  {'id': 'j2', 't': "Let's join Bob."}]},
                                }, '2': {'name': 'Eve', 'lines': {'join': [{'id': 'j3', 't': "Let's join Eve."}]}}}}
        u = self.subs.collect(bank)
        self.assertEqual(u['Hello {TIME}'], ['a', 'b'])
        self.assertEqual(u['Two'], ['c#2'])
        self.assertEqual(u['Four'], ['d2'])
        self.assertEqual(sorted(u["Let's join {n}."]), ['j1', 'j2', 'j3'])      # (one text for every driver)
        self.assertNotIn('five', u)

    def test_a_translation_must_keep_its_slots(self):
        c = self.subs.check
        self.assertTrue(c('A {TIME} run', 'Un temps de {TIME}'))
        self.assertFalse(c('A {TIME} run', 'Un temps'))
        self.assertFalse(c("Let's join {n}.", 'Rejoignons {TIME}.'))
        self.assertFalse(c('Hi', ''))
        self.assertFalse(c('Hi', None))
