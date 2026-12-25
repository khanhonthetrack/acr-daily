"""The comment box over a stage keeps the keyboard until the driver leaves it (appui.lua HOLD, NemethR 25 Dec 2026)."""
import os
import shutil
import subprocess
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
APPUI = os.path.join(HERE, '..', '..', 'mod', 'ACRDailyGhosts', 'Scripts', 'appui.lua')
LUA = next((x for x in (shutil.which('lua'), shutil.which('lua5.4'), shutil.which('texlua'),
                        r'D:\MiKTeX\miktex\bin\x64\texlua.exe') if x and os.path.exists(x)), None)


@unittest.skipUnless(LUA, 'no Lua interpreter here')
class Typing(unittest.TestCase):
    def test_the_box_stays_until_it_is_left(self):
        r = subprocess.run([LUA, os.path.join(HERE, 'test_typing.lua'), APPUI], capture_output=True, text=True, timeout=60)
        self.assertEqual(r.stdout.strip(), 'ok', r.stderr)


if __name__ == '__main__':
    unittest.main()
