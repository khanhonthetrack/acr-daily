"""The mod's NEXT STAGE save on the results screen (mod/.../stopsave.lua pick): the stage and calendar it goes by are the
race event's on the stage, so a rally's last stage is never saved past its end (issue #109, 4 Dec 2026: the game's MAIN
MENU after a rally's last stage started that stage again): test_mod_stopsave.lua, run with a Lua interpreter if one is
found (lua, luajit, texlua), else skipped."""
import os
import shutil
import subprocess
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.normpath(os.path.join(HERE, '..', '..', 'mod', 'ACRDailyGhosts', 'Scripts'))
LUA = next((p for p in (shutil.which(n) for n in ('lua', 'lua5.4', 'luajit', 'texlua')) if p), None) or next(
    (p for p in (r'D:\MiKTeX\miktex\bin\x64\texlua.exe',) if os.path.exists(p)), None)


@unittest.skipIf(LUA is None, 'no Lua interpreter')
class ResultsScreenSave(unittest.TestCase):
    def test_the_stage_and_calendar_are_the_race_events(self):
        r = subprocess.run([LUA, os.path.join(HERE, 'test_mod_stopsave.lua'), SCRIPTS.replace('\\', '/')],
                           capture_output=True, text=True, timeout=60)
        self.assertEqual(r.stdout.strip(), 'ok', r.stdout + r.stderr)


if __name__ == '__main__':
    unittest.main()
