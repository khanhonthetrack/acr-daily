"""The game's pace notes handed to the car WATCH follows once, not again and again (mod pacenotes.lua; issue #174, replays
and TV stuttering on the interior cameras): test_mod_pacenotes.lua, run with a Lua interpreter if one is found (lua,
luajit, texlua), else skipped."""
import os
import shutil
import subprocess
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.join(HERE, '..', '..', 'mod', 'ACRDailyGhosts', 'Scripts')
LUA = next((x for x in (shutil.which('lua'), shutil.which('lua5.4'), shutil.which('luajit'), shutil.which('texlua')) if x), None)


@unittest.skipIf(LUA is None, 'no Lua interpreter')
class PaceNotes(unittest.TestCase):
    def test_handed_over_once_and_the_component_kept(self):
        r = subprocess.run([LUA, os.path.join(HERE, 'test_mod_pacenotes.lua'), os.path.abspath(SCRIPTS).replace('\\', '/')],
                           capture_output=True, text=True, timeout=60)
        self.assertEqual(r.stdout.strip().splitlines()[-1:], ['ok'], r.stdout + r.stderr)


if __name__ == '__main__':
    unittest.main()
