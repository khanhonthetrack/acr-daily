"""RANKED's big board is the small one on the game's results screen, off its NEXT STAGE button and its times (hud.lua
results_up; reported on Discord, 26 Dec 2026): test_mod_results.lua, run with a Lua interpreter if one is found, else
skipped."""
import os
import subprocess
import unittest

from test_mod_snapshot import HERE, LUA, SCRIPTS


@unittest.skipIf(LUA is None, 'no Lua interpreter')
class ResultsScreen(unittest.TestCase):
    def test_up_from_the_games_word_until_the_next_stage(self):
        r = subprocess.run([LUA, os.path.join(HERE, 'test_mod_results.lua'), SCRIPTS.replace('\\', '/')],
                           capture_output=True, text=True, timeout=60)
        self.assertEqual(r.stdout.strip().splitlines()[-1:], ['ok'], r.stdout + r.stderr)


if __name__ == '__main__':
    unittest.main()
