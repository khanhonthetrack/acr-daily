"""ghostload.lua: what the ghost cars cost the game, kept down (issue #207). Its rules are run in test_mod_ghostload.lua
with a real Lua."""
import os
import shutil
import subprocess
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from acr_daily import modinstall  # noqa: E402

SCRIPTS = os.path.join(os.path.dirname(os.path.dirname(HERE)), 'mod', 'ACRDailyGhosts', 'Scripts')
LUA = next((p for p in (shutil.which(n) for n in ('lua', 'lua5.4', 'texlua')) if p), None) or next(
    (p for p in (r'D:\MiKTeX\miktex\bin\x64\texlua.exe',) if os.path.exists(p)), None)


class GhostLoad(unittest.TestCase):
    @unittest.skipUnless(LUA, 'no Lua here')
    def test_rules(self):
        r = subprocess.run([LUA, os.path.join(HERE, 'test_mod_ghostload.lua'), os.path.join(SCRIPTS, 'ghostload.lua')],
                           capture_output=True, text=True, timeout=60)
        self.assertEqual((r.returncode, r.stdout.strip()), (0, 'ok'), r.stdout + r.stderr)

    def test_installed(self):
        self.assertIn('ghostload.lua', modinstall.MOD_FILES)          # (without it main.lua would not load)


if __name__ == '__main__':
    unittest.main()
