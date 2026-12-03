"""The in-game DAILIES cards (ig_daily.py): DRIVE until today's daily is started, then DRIVEN, which does nothing (one go a
day; REMIX's DRIVEN on every daily, 3 Dec 2026)."""
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from acr_daily import ig_daily, ingamekit  # noqa: E402


class DriveButton(unittest.TestCase):
    def test_drive_then_driven(self):
        a = mock.Mock()
        a._driven.return_value = False
        self.assertIn(ingamekit.tab_id('daily', 'drive', 1), repr(ig_daily.drive_btn(a, 1)))
        a._driven.return_value = True
        btn = repr(ig_daily.drive_btn(a, 2))
        self.assertIn(ingamekit.tab_id('daily', 'driven', 2), btn)
        self.assertNotIn(ingamekit.tab_id('daily', 'drive', 2), btn)
        a._driven.side_effect = RuntimeError('no board yet')      # (unknown: DRIVE stays)
        self.assertIn(ingamekit.tab_id('daily', 'drive', 1), repr(ig_daily.drive_btn(a, 1)))

    def test_driven_click_does_nothing(self):
        ig = mock.Mock()
        with mock.patch('acr_daily.ig_prep.open_') as prep:
            ig_daily.click(ig, 'driven', '1')
        prep.assert_not_called()


if __name__ == '__main__':
    unittest.main()
