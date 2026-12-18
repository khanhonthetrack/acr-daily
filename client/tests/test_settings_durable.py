"""#146: a hard crash (the PC going down) must not sign the player out or reset the app (settings.py), nor leave the game's
save or its backup empty (saveslot.replace)."""
import json
import os
import shutil
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from acr_daily import saveslot, settings  # noqa: E402


class Settings(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self._dir = settings.DIR
        settings.DIR = self.tmp

    def tearDown(self):
        settings.DIR = self._dir
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _signed_in(self):
        s = settings.load()
        s.update(token='tok', steamId='765', name='Driver', lang='en')
        settings.save(s)

    def _main(self):
        return os.path.join(self.tmp, 'settings.json')

    def test_save_keeps_a_copy_and_no_temp_file(self):
        self._signed_in()
        with open(self._main(), encoding='utf-8') as f, open(self._main() + '.bak', encoding='utf-8') as g:
            self.assertEqual(json.load(f), json.load(g))
        self.assertEqual(sorted(os.listdir(self.tmp)), ['settings.json', 'settings.json.bak'])

    def test_a_broken_settings_file_is_read_from_the_copy(self):
        for broken in (b'', b'\0' * 512, b'{"token": "to', b'null', b'\xff\xfe'):
            self._signed_in()
            with open(self._main(), 'wb') as f:
                f.write(broken)
            s = settings.load()
            self.assertEqual((s['token'], s['steamId'], s.get('lang')), ('tok', '765', 'en'), broken)
            self.assertEqual(s['overlay']['scale'], 1.0)              # (the defaults still under what was saved)

    def test_both_broken_or_none_gives_the_defaults(self):
        self.assertEqual(settings.load()['token'], '')                # (a new install)
        self._signed_in()
        for p in (self._main(), self._main() + '.bak'):
            with open(p, 'wb') as f:
                f.write(b'\0' * 64)
        self.assertEqual(settings.load()['token'], '')

    def test_settings_json_taken_away_is_not_brought_back(self):
        self._signed_in()                                             # (a player who deletes it to start afresh)
        os.remove(self._main())
        self.assertEqual(settings.load()['token'], '')


class GameSave(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self._dir, self._save = settings.DIR, saveslot.SAVE
        settings.DIR = os.path.join(self.tmp, 'app')
        saveslot.SAVE = os.path.join(self.tmp, 'PlayerDataSaveSlot.sav')
        with open(saveslot.SAVE, 'wb') as f:
            f.write(b'old save')

    def tearDown(self):
        settings.DIR, saveslot.SAVE = self._dir, self._save
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_replace_writes_the_save_and_keeps_the_old_one(self):
        saveslot.replace(b'new save')
        with open(saveslot.SAVE, 'rb') as f:
            self.assertEqual(f.read(), b'new save')
        (b,) = os.listdir(saveslot.backup_dir())
        with open(os.path.join(saveslot.backup_dir(), b), 'rb') as f:
            self.assertEqual(f.read(), b'old save')
        self.assertFalse(os.path.exists(saveslot.SAVE + '.acrdaily.tmp'))


if __name__ == '__main__':
    unittest.main()
