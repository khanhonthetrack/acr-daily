"""The tyres a driver picked put on this race's own participant (issue #184): test_mod_tyres.lua, run with a Lua interpreter if one
is found, else skipped."""
import os
import shutil
import subprocess
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.normpath(os.path.join(HERE, '..', '..', 'mod', 'ACRDailyGhosts', 'Scripts'))
LUA = next((p for p in (shutil.which(n) for n in ('lua', 'lua5.4', 'luajit', 'texlua')) if p), None) or next(
    (p for p in (r'D:\MiKTeX\miktex\bin\x64\texlua.exe',) if os.path.exists(p)), None)


@unittest.skipIf(LUA is None, 'no Lua interpreter')
class PickedTyres(unittest.TestCase):
    def test_on_this_races_own_participant(self):
        r = subprocess.run([LUA, os.path.join(HERE, 'test_mod_tyres.lua'), SCRIPTS.replace('\\', '/')],
                           capture_output=True, text=True, timeout=60)
        self.assertEqual(r.stdout.strip(), 'ok', r.stdout + r.stderr)


if __name__ == '__main__':
    unittest.main()
