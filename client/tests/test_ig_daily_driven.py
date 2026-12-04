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


class RemixBanner(unittest.TestCase):
    def test_the_remix_card_has_its_picture(self):
        # (3 Dec 2026: the card held picture()'s path as it is, no node, so the game drew no banner)
        ig = mock.Mock()
        hc = ig.app.hardcore
        hc.day, hc.board, hc.phase = {'on': True}, None, 'idle'
        hc.driven.return_value = False
        hc.status.return_value = ''
        ig.app.s = {}
        with mock.patch.object(ig_daily, 'picture', return_value='C:/pics/remix-594x300-f.png'):
            card = ig_daily.hc_card(ig, 594)
        found = []

        def walk(n):
            if isinstance(n, dict):
                if n.get('t') == 'img':
                    found.append(n.get('src'))
                    return
                for v in n.values():
                    walk(v)
            elif isinstance(n, (list, tuple)):
                for v in n:
                    walk(v)
            else:
                self.assertNotEqual(n, 'C:/pics/remix-594x300-f.png', 'the path itself, not a picture')
        walk(card)
        self.assertIn('C:/pics/remix-594x300-f.png', found)


if __name__ == '__main__':
    unittest.main()
