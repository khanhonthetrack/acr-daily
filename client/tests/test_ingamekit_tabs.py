"""The pages' sub-tabs (ingamekit.tabs): the one shown in white with dark letters, as the top line's tab (eremo33,
11 Dec 2026: the dark grey one was hard to see)."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from acr_daily import ingamekit as k  # noqa: E402


def buttons(n, out=None):
    out = [] if out is None else out
    if isinstance(n, dict):
        if n.get('t') == 'btn':
            out.append(n)
        for v in n.values():
            buttons(v, out)
    elif isinstance(n, list):
        for v in n:
            buttons(v, out)
    return out


class SubTabs(unittest.TestCase):
    def test_the_one_shown_stands_out(self):
        bs = buttons(k.tabs('comp.sub', [('rallies', 'RALLIES'), ('h2h', '1V1', 3), ('cups', 'CUPS')], 'h2h'))
        self.assertEqual(len(bs), 3)
        on = [b for b in bs if b.get('bg') == k.WHITE]
        self.assertEqual(len(on), 1)
        self.assertEqual(on[0].get('fg'), k.BG, 'dark letters on white')
        self.assertEqual(on[0].get('foc'), k.PICK_FOC, 'and with the focus on it: never dark on dark')
        for b in bs:
            if b is not on[0]:
                self.assertNotEqual(b.get('bg'), k.WHITE)
                self.assertEqual(b.get('fg'), k.FG2)
