"""The unit tests never touch the real app's folder nor the game's save (29 Dec 2026: a developer's settings.json and its .bak
written over by a test, the sign-in gone)."""
import os
import subprocess
import sys
import tempfile
import unittest

CLIENT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, CLIENT)

from acr_daily import saveslot, settings  # noqa: E402


class OwnFolder(unittest.TestCase):
    def test_a_test_run_has_a_folder_of_its_own(self):
        if os.environ.get('ACR_DAILY_HOME'):
            self.skipTest('a folder given')
        self.assertTrue(settings.TESTING)
        real = os.path.normcase(os.path.join(os.environ.get('APPDATA') or os.path.expanduser('~'), 'ACR Daily'))
        self.assertNotEqual(os.path.normcase(settings.DIR), real)
        self.assertTrue(os.path.normcase(settings.DIR).startswith(os.path.normcase(tempfile.gettempdir())))
        self.assertTrue(os.path.normcase(saveslot.SAVE).startswith(os.path.normcase(os.path.dirname(settings.DIR))))

    def test_the_app_itself_has_the_real_one(self):
        env = {k: v for k, v in os.environ.items() if k != 'ACR_DAILY_HOME'}
        env.update(APPDATA=os.path.join('X', 'roaming'), LOCALAPPDATA=os.path.join('X', 'local'))
        said = subprocess.run([sys.executable, '-c', 'from acr_daily import saveslot, settings; print(settings.DIR); print(saveslot.SAVE)'],
                              cwd=CLIENT, env=env, capture_output=True, text=True, timeout=60).stdout.split('\n')
        self.assertEqual(said[0].strip(), os.path.join('X', 'roaming', 'ACR Daily'))
        self.assertEqual(said[1].strip(), os.path.join('X', 'local', 'acr', 'Saved', 'SaveGames', 'PlayerDataSaveSlot.sav'))


if __name__ == '__main__':
    unittest.main()
