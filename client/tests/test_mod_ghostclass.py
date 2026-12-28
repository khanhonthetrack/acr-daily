"""What the game mod makes a ghost car from (mod/.../main.lua class_for): never from the player's own pawn while that is the
camera of a stage's film, which took the game down (28 Dec 2026). test_mod_ghostclass.lua, run with a Lua interpreter if one
is found, else skipped."""
import os
import shutil
import subprocess
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
MAIN = os.path.normpath(os.path.join(HERE, '..', '..', 'mod', 'ACRDailyGhosts', 'Scripts', 'main.lua'))
LUA = next((p for p in (shutil.which(n) for n in ('lua', 'lua5.4', 'texlua')) if p), None) or next(
    (p for p in (r'D:\MiKTeX\miktex\bin\x64\texlua.exe',) if os.path.exists(p)), None)


@unittest.skipIf(LUA is None, 'no Lua interpreter')
class GhostClass(unittest.TestCase):
    def test_a_car_never_the_films_camera(self):
        r = subprocess.run([LUA, os.path.join(HERE, 'test_mod_ghostclass.lua'), MAIN.replace('\\', '/')],
                           capture_output=True, text=True, timeout=60)
        self.assertEqual(r.stdout.strip(), 'ok', r.stdout + r.stderr)


if __name__ == '__main__':
    unittest.main()
