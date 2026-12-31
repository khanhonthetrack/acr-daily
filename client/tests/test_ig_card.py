"""The card up (the comment on a run, the next daily) on ACR DAILY's pages too (ingameapp.card_bar): the pages open by
themselves back in the game's menus after a stage and cover the game's own card (the user, 29 Nov 2026: "the comment
box shouldn't disappear after the scene changes"); its box and buttons work there."""
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from acr_daily import ingameapp  # noqa: E402


class FakeCard:
    def __init__(self):
        self.acts = []

    def snapshot(self):
        return {'id': 'c1', 'kind': 'comment', 'title': 'SS1 · YOUR RUN', 'title_c': '#FFFFFF', 'what': 'SS1 · Loutraki · 3:21.4',
                'line': 'Comment on your run (one line)', 'note': '', 'text': '', 'max': 140, 'msg': None,
                'keys': [('F9', 'COMMENT', True, 'comment'), ('F10', 'CLOSE', False, 'close')]}

    def act(self, action, text=''):
        self.acts.append((action, text))


def walk(n, out):
    if isinstance(n, dict):
        if n.get('t') == 'btn' and n.get('id'):
            out.append(n['id'])
        if n.get('t') == 'edit' and n.get('id'):
            out.append('edit:' + n['id'])
        if n.get('t') == 'txt' and n.get('s'):
            out.append(n['s'])
        for v in n.values():
            walk(v, out)
    elif isinstance(n, list):
        for v in n:
            walk(v, out)
    return out


class CardOnThePages(unittest.TestCase):
    def setUp(self):
        self.ig = ingameapp.InGameApp.__new__(ingameapp.InGameApp)
        self.card = FakeCard()
        self.ig.app = mock.Mock()
        self.ig.app._cards_up.return_value = [self.card]
        self.ig._card_id, self.ig._card_words = None, ''
        self.ig._running, self.ig._agreed = None, {}

    def test_shown_typed_and_sent(self):
        out = walk(self.ig.card_bar(), [])
        for x in ('SS1 · YOUR RUN', 'SS1 · Loutraki · 3:21.4', 'edit:card.words', 'card:comment', 'card:close'):
            self.assertIn(x, out)
        self.ig.text('card.words', 'Clean run, late on the brakes once')
        self.ig.click('card:comment')
        self.assertEqual(self.card.acts, [('comment', 'Clean run, late on the brakes once')])
        self.ig.click('card:close')
        self.assertEqual(self.card.acts[-1], ('close', ''))

    def test_none_without_a_card(self):
        self.ig.app._cards_up.return_value = []
        self.assertIsNone(self.ig.card_bar())
        self.ig.click('card:close')                      # (nothing up: nothing done)


if __name__ == '__main__':
    unittest.main()
