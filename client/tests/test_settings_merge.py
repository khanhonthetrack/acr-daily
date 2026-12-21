"""settings.save keeps what others wrote to the file since a copy was loaded (#156, timo_08389, 18 Dec 2026: an
overtake.gg stage "not in the game" after a time trial: the app's own copy of the settings, loaded at its start, saved
over the one stage list's record of the stages it put in the game)."""
import os
import shutil
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from acr_daily import settings  # noqa: E402


class Merge(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self._dir = settings.DIR
        settings.DIR = self.tmp
        self.addCleanup(self._back)

    def _back(self):
        settings.DIR = self._dir
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_the_apps_old_copy_keeps_what_the_list_wrote(self):
        app = settings.load()                          # (the app's, for its whole run)
        app['name'] = 'MaybeIWill'
        settings.save(app)
        other = settings.load()                        # (the one stage list, in its thread)
        other['stageList'] = 'sig-1'
        other['listLocations'] = {'FrencqWidehemNord': 'CoteOpale'}
        settings.save(other)
        app['ttSeen'] = 3                              # (a time trial driven: the app saves its copy)
        settings.save(app)
        now = settings.load()
        self.assertEqual(now['listLocations'], {'FrencqWidehemNord': 'CoteOpale'})
        self.assertEqual((now['stageList'], now['ttSeen'], now['name']), ('sig-1', 3, 'MaybeIWill'))
        self.assertEqual(app['listLocations'], {'FrencqWidehemNord': 'CoteOpale'}, 'the app\'s copy has it now too')

    def test_what_a_copy_changed_or_took_out_wins(self):
        a = settings.load()
        b = settings.load()
        b['lang'] = 'de'
        b['overlay']['scale'] = 1.5
        settings.save(b)
        a['lang'] = 'fr'                               # (both changed it: the last save's)
        a.pop('interview')
        settings.save(a)
        now = settings.load()
        self.assertEqual((now['lang'], now['overlay']['scale']), ('fr', 1.5))
        self.assertTrue(now['interview'], '(a default: back as load() fills them in)')
        c = settings.load()
        c['stageList'] = 'x'
        settings.save(c)
        c.pop('stageList')
        settings.save(c)
        self.assertNotIn('stageList', settings.load())

    def test_a_plain_dict_is_written_as_it_is(self):
        settings.save({'name': 'A'})
        self.assertEqual(settings.load()['name'], 'A')


if __name__ == '__main__':
    unittest.main()
