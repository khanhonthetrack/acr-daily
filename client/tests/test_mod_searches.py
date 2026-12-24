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


class WatchPaceNotes(unittest.TestCase):
    def test_the_game_pace_notes_not_handed_to_the_car_watched(self):
        """(issue #174, 24 Dec 2026: replays and TV stuttered on the interior cameras only, where the game's pace notes were
        handed to the car followed again and again after a search through every object; never heard on TV either)"""
        with open(os.path.join(SCRIPTS, 'main.lua'), encoding='utf-8') as f:
            src = f.read()
        self.assertNotIn('OnPossessedPawnChanged', src)
        self.assertNotIn('FindAllOf("PacenoteStateComponent")', src)


if __name__ == '__main__':
    unittest.main()
