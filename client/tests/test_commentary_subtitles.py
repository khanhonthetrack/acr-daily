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

    def subs(self, lang, doc):
        d = tempfile.mkdtemp()
        import gzip
        with gzip.open(os.path.join(d, lang + '.json.gz'), 'wt', encoding='utf-8') as f:
            json.dump(doc, f)
        cm._subs_cache.clear()
        return mock.patch.object(cm, 'SUBS_DIR', d)

    def test_the_apps_language_by_the_english_words_else_english(self):
        with self.subs('fr', {'lines': {'Flat out over the crest!': 'À fond sur la bosse !'}}):
            self.say({'id': 'a1', 't': 'Flat out over the crest!'})
            self.assertEqual(self.b.subtitle('fr', self.t[0])['text'], 'À fond sur la bosse !')
            self.assertEqual(self.b.subtitle('de', self.t[0])['text'], 'Flat out over the crest!')   # (no de)

    def test_two_at_once_both_translated(self):
        with self.subs('pl', {'lines': {'No way!': 'Nie ma mowy!', 'Yes way!': 'Właśnie że tak!'}}):
            self.say({'id': 'a1', 't': 'No way!', 't2': 'Yes way!', 'v2': 'colour'})
            self.assertEqual(self.b.subtitle('pl', self.t[0])['text'], 'Nie ma mowy! Właśnie że tak!')

    def test_a_drivers_own_line_by_its_template(self):
        with self.subs('de', {'names': {"Let's join {n} on the stage.": 'Schalten wir zu {n} auf die WP.'}}):
            self.b.push('name_join', self.t[0], line={'e': 'name_join', 'v': 'lead', 'f': 'x.mp3', 'ms': 1500,
                                                     'id': 'n1', 't': "Let's join Speedy Joe on the stage."})
            self.b.step(self.t[0], 80)
            self.assertEqual(self.b.subtitle('de', self.t[0])['text'], 'Schalten wir zu Speedy Joe auf die WP.')

    def test_numbers_written_in(self):
        self.assertEqual(cm.fill_slots('A {TIME} for him, {GAP} back.', {'TIME': 83456, 'GAP': 1234}),
                         'A 1:23.5 for him, 1.2 back.')
        self.assertEqual(cm.fill_slots('{TIME} !', {'TIME': 83456}, 'fr'), '1:23,5 !')
        self.assertEqual(cm.fill_slots('It is {CLOCK}.', {'CLOCK': (14, 5)}), 'It is 14:05.')
        self.assertEqual(cm.fill_slots('A {TIME} run', {}), 'A run')
        self.assertEqual(cm.fill_slots('Number {RANK} from {COUNTRY}.', {'RANK': 12, 'COUNTRY': 'pl'}, 'de',
                                       {'pl': 'Polen'}), 'Number 12 from Polen.')
        self.assertEqual(cm.fill_slots('From {COUNTRY}.', {'COUNTRY': 'xx'}), 'From XX.')
        self.assertEqual(cm.fill_slots("{COUNTRY} à l'honneur !", {'COUNTRY': 'fr'}, 'fr', {'fr': 'la France'}),
                         "La France à l'honneur !")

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
