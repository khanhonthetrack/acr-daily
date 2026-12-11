"""The game mod's searches through every object of the engine kept off a stage being driven (hud.lua game_page, drive.lua
weather_hold; a player's "brief freezes every few seconds", 5-10 Dec 2026): test_mod_searches.lua, run with a Lua
interpreter if one is found (lua, luajit, texlua), else skipped."""
import os
import subprocess
import unittest

from test_mod_snapshot import HERE, LUA, SCRIPTS


@unittest.skipIf(LUA is None, 'no Lua interpreter')
class Searches(unittest.TestCase):
    def test_no_search_through_every_object_each_frame_or_while_driving(self):
        r = subprocess.run([LUA, os.path.join(HERE, 'test_mod_searches.lua'), SCRIPTS.replace('\\', '/')],
                           capture_output=True, text=True, timeout=60)
        self.assertEqual(r.stdout.strip().splitlines()[-1:], ['ok'], r.stdout + r.stderr)


if __name__ == '__main__':
    unittest.main()
