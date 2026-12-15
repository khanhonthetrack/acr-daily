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


class OneGrid(unittest.TestCase):
    """Every card on the same grid (the user, 14 Dec 2026: "Make the dailies windows align somehow, you can also see some
    overlap in text"): the photo clipped to the card, the panel under it INFO_H tall whatever its words."""

    def cards(self):
        a = mock.Mock()
        a.s = {'steamId': '7'}
        a._driven.return_value = True
        a.dailies = {1: {'ch': {'rally': 'Greece', 'stageName': 'Zeli - Elatia', 'lengthM': 11700, 'surface': 'gravel',
                                'car': 'Fiat 131 Abarth', 'carClass': 'H1', 'stageId': 'X', 'reward': 50},
                         'board': {'entries': [{'steamId': '7', 'name': 'me', 'totalMs': 476022}]},
                         'live': [{'state': 'live'}]}}
        hc = a.hardcore
        hc.day, hc.board, hc.phase = {'on': True, 'reward': 50}, None, 'idle'
        hc.driven.return_value = False
        hc.status.return_value = ''
        cp = a.copilot
        cp.day, cp.board = {'on': True, 'reward': 100}, None
        ig = mock.Mock()
        ig.app = a
        with mock.patch.object(ig_daily, 'picture', return_value=None), \
                mock.patch.object(ingamekit, 'shade_png', return_value=None):
            return [ig_daily.card(ig, 1, 439), ig_daily.hc_card(ig, 439), ig_daily.cp_card(ig, 439)]

    def test_the_panels_are_level(self):
        for c in self.cards():
            self.assertEqual(ingamekit.check(c), [])
            head, info, _sheet = c['c']
            self.assertEqual((head['t'], head.get('h'), head.get('clip')), ('size', ig_daily.HEAD_H, True))
            self.assertEqual((info['t'], info.get('h')), ('size', ig_daily.INFO_H))
            # (the words in a room of their own over the buttons, clipped to it: DRIVE at the same height on every card
            # whatever the words; in the game 14 Dec 2026 REMIX's pushed its DRIVE half off the panel)
            words, filler, buttons = info['c']['c']['c']
            self.assertEqual((words['t'], words.get('h'), words.get('clip')), ('size', ig_daily.WORDS_H, True))
            self.assertEqual(filler.get('fill'), 1)
            self.assertEqual(buttons['t'], 'row')
        self.assertGreaterEqual(ig_daily.WORDS_H, 148, 'five lines: REMIX\'s in Spanish and Polish')

    def test_remix_rules_off_the_photo(self):
        # (HARDCORE · NO ABS · TC · START ASSIST · NO RESPAWNS · ONE GO on one line ran over CODRIVER's card)
        _ss, hc, _cp = self.cards()
        self.assertIn('HARDCORE · ONE GO', repr(hc['c'][0]))
        self.assertNotIn('NO RESPAWNS', repr(hc['c'][0]))
        self.assertIn('NO RESPAWNS', repr(hc['c'][1]))
        self.assertIn('FINISH  +50 CR', repr(hc['c'][0]))


if __name__ == '__main__':
    unittest.main()
