"""The driver's own Driving Assists held as an event asks, and put back after it (mod/.../aids.lua; the user, 28 Dec 2026):
test_mod_aids.lua, run with a Lua interpreter if one is found, else skipped."""
import os
import subprocess
import unittest

from test_mod_snapshot import HERE, LUA, SCRIPTS


@unittest.skipIf(LUA is None, 'no Lua interpreter')
class DrivingAssists(unittest.TestCase):
    def test_held_for_the_event_and_put_back_even_after_a_crash(self):
        r = subprocess.run([LUA, os.path.join(HERE, 'test_mod_aids.lua'), SCRIPTS.replace('\\', '/')],
                           capture_output=True, text=True, timeout=60)
        self.assertEqual(r.stdout.strip(), 'ok', r.stdout + r.stderr)


if __name__ == '__main__':
    unittest.main()
