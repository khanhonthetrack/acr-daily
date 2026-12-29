"""hud.lua hands a key on when none of our displays is on screen (F9, the ghost cars' key): test_mod_freekey.lua, with a real Lua."""
import os
import subprocess
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from test_mod_ghostload import LUA, SCRIPTS  # noqa: E402


class FreeKey(unittest.TestCase):
    @unittest.skipUnless(LUA, 'no Lua here')
    def test_rules(self):
        r = subprocess.run([LUA, os.path.join(HERE, 'test_mod_freekey.lua'), SCRIPTS],
                           capture_output=True, text=True, timeout=60)
        self.assertEqual((r.returncode, r.stdout.strip()), (0, 'ok'), r.stdout + r.stderr)


if __name__ == '__main__':
    unittest.main()
