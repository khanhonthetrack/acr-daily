"""A driver who set no flag shows a "?" one (avatars.py NO_FLAG), a code that can't be drawn shows as before."""
import os
import shutil
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from acr_daily import avatars, ig_profile, ig_ranked, settings  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


@unittest.skipIf(avatars.Image is None, 'no Pillow')
class NoFlag(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        for target, name, value in ((settings, 'DIR', self.tmp), (ig_ranked, '_flags', {}), (ig_profile, '_pics', {})):
            p = mock.patch.object(target, name, value)
            p.start()
            self.addCleanup(p.stop)

    def test_the_websites_own_picture(self):
        with open(os.path.join(ROOT, 'brand', 'no-flag.png'), 'rb') as f:
            self.assertEqual(avatars.base64.b64decode(avatars._NO_FLAG_PNG), f.read(), 'brand/no-flag.png changed: here too')

    def test_none_set_is_the_question_mark_and_asks_nobody(self):
        with mock.patch.object(avatars, '_raw_of', side_effect=AssertionError('nothing to download')):
            for none in (None, ''):
                for f in (ig_ranked.flag_png, ig_profile.flag_png):
                    path = f(none)
                    with avatars.Image.open(path) as im:
                        self.assertEqual(im.width * 2, im.height * 3, path)

    def test_a_code_that_isnt_a_countrys_is_none(self):
        self.assertIsNone(ig_ranked.flag_png('gb-eng'))
        self.assertIsNone(ig_profile.flag_png('x1'))

    def test_on_the_boards_in_the_game(self):
        self.assertIn('flag-none', repr(ig_ranked.driver({'name': 'Ann', 'country': None})))


if __name__ == '__main__':
    unittest.main()
