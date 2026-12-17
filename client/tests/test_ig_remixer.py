"""REMIX's banner on the dailies (the user, 3 Dec 2026)."""
import unittest


class RemixBanner(unittest.TestCase):
    def test_the_remix_photo_is_there(self):
        from acr_daily import photos
        self.assertTrue(photos.has('remix'))
        self.assertIsNotNone(photos._photo('remix'))


if __name__ == '__main__':
    unittest.main()
