"""The mod reads the app's files beside the game, so a read that Windows holds up (3 s in the middle of a stage: issue #201,
27 and 28 Dec 2026) no longer holds the game up (mod/.../appfile.lua, the threads of acrnative.dll): test_mod_appfile.lua,
run with a Lua interpreter (5.3 or later) if one is found, else skipped."""
import os
import re
import shutil
import subprocess
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
MOD = os.path.normpath(os.path.join(HERE, '..', '..', 'mod'))
SCRIPTS = os.path.join(MOD, 'ACRDailyGhosts', 'Scripts')
LUA = next((p for p in (shutil.which(n) for n in ('lua', 'lua5.4', 'texlua')) if p), None) or next(
    (p for p in (r'D:\MiKTeX\miktex\bin\x64\texlua.exe',) if os.path.exists(p)), None)


def script(name):
    with open(os.path.join(SCRIPTS, name), encoding='utf-8') as f:
        return f.read()


class ReadBesideTheGame(unittest.TestCase):

    @unittest.skipIf(LUA is None, 'no Lua interpreter')
    def test_what_the_app_wrote_by_the_dll_and_without_it(self):
        with tempfile.TemporaryDirectory() as d:
            r = subprocess.run([LUA, os.path.join(HERE, 'test_mod_appfile.lua'), SCRIPTS.replace('\\', '/'),
                                os.path.join(d, 'app.txt').replace('\\', '/')], capture_output=True, text=True, timeout=60)
        self.assertEqual(r.stdout.strip(), 'ok', r.stdout + r.stderr)

    def test_no_script_reads_them_on_the_games_thread(self):
        for name, var in (('main.lua', 'GHOSTS_FILE'), ('hud.lua', 'FILE'), ('appui.lua', 'FILE')):
            s = script(name)
            self.assertIsNone(re.search(r'io\.open\(%s\b' % var, s), name)
            self.assertIn('require("appfile").open(%s,' % var, s)

    def test_the_dll_is_the_one_with_the_threads(self):
        """(the one built from acrnative.c as it is: build.ps1. Its timer comes from winmm.dll, that the one before didn't need)"""
        with open(os.path.join(SCRIPTS, 'acrnative.dll'), 'rb') as f:
            dll = f.read()
        self.assertTrue(b'winmm.dll' in dll.lower(), 'an acrnative.dll from before: run mod/native/build.ps1')
        self.assertTrue(b'GetModuleHandleExW' in dll)


if __name__ == '__main__':
    unittest.main()
