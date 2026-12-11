"""PROFILE in the game (ig_profile.py): the splits of the dailies (the server's /splits, from 12 Dec 2026) linked from
the rating and from each daily's change, opened on the website."""
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from acr_daily import ig_profile  # noqa: E402
from test_ig_card import walk  # noqa: E402
from test_profileui import page  # noqa: E402


class Splits(unittest.TestCase):
    def test_linked_from_the_rating_and_each_change(self):
        d = page()
        d['recent'][0].update({'split': 2, 'splitPlace': 4, 'splitField': 25})
        self.assertIn('profile.splits', walk(ig_profile.rating(d), []))
        got = walk(ig_profile.last_dailies(d), [])
        self.assertIn('profile.splits:2026-11-08/1/2', got)
        self.assertIn('profile.splits:2026-11-07/2/0', got)
        self.assertIn('P4 / 25', got)

    def test_a_click_opens_the_page(self):
        ig = mock.Mock()
        ig.mem.return_value = {}
        ig.app.shop_data = None
        ig_profile.click(ig, 'splits', '2026-12-12/2/3')
        ig.app.open_page.assert_called_with('/splits?date=2026-12-12&slot=2#split3')
        ig_profile.click(ig, 'splits', '2026-12-12/1/0')
        ig.app.open_page.assert_called_with('/splits?date=2026-12-12&slot=1')
        ig_profile.click(ig, 'splits', None)
        ig.app.open_page.assert_called_with('/splits')
        ig.browser.assert_called()


if __name__ == '__main__':
    unittest.main()
