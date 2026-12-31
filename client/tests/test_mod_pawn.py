"""What the game mod takes for your car (main.lua): never the main menu's camera, whose livery it asked for until the game crashed on a return
to the menu (31 Dec 2026): test_mod_pawn.lua, run with a Lua interpreter if one is found, else skipped."""
import os
import subprocess
import unittest

from test_mod_snapshot import HERE, LUA, SCRIPTS


@unittest.skipIf(LUA is None, 'no Lua interpreter')
class Pawn(unittest.TestCase):
    def test_only_a_car_is_asked_for_what_a_car_has(self):
        r = subprocess.run([LUA, os.path.join(HERE, 'test_mod_pawn.lua'), os.path.join(SCRIPTS, 'main.lua').replace('\\', '/')],
                           capture_output=True, text=True, timeout=60)
        self.assertEqual(r.stdout.strip().splitlines()[-1:], ['ok'], r.stdout + r.stderr)


if __name__ == '__main__':
    unittest.main()
