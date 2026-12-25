"""The game's mod says over a stage that ACR Daily has closed (appui.lua GONE; a ranked rally's stage driven untimed, 25 Dec
2026): test_app_gone.lua, run with a Lua interpreter if one is found, else skipped; and the words it gets from the app."""
import os
import subprocess
import unittest

from acr_daily import ingameapp
from test_typing import APPUI, HERE, LUA


class AppGone(unittest.TestCase):
    @unittest.skipUnless(LUA, 'no Lua interpreter here')
    def test_said_over_the_stage_by_where_the_run_is(self):
        r = subprocess.run([LUA, os.path.join(HERE, 'test_app_gone.lua'), APPUI], capture_output=True, text=True, timeout=60)
        self.assertEqual(r.stdout.strip(), 'ok', r.stderr)

    def test_the_words_the_mod_reads(self):
        words = ingameapp.gone_words()
        self.assertEqual(set(words), {'title', 'start', 'run', 'finish'})
        self.assertTrue(all(words.values()))
        with open(APPUI, encoding='utf-8') as f:
            self.assertIn('state.data.gone', f.read())


if __name__ == '__main__':
    unittest.main()
