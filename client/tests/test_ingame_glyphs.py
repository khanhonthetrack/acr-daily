"""The in-game pages draw in the game's font (Rajdhani), which has no symbols such as ✓ ★ ▲ ↓: they showed as "?" (the
user, 29 Nov 2026). None in the pages' code (comments aside)."""
import io
import os
import tokenize
import unittest

MISSING = set('✓✔★☆▲▼▾▴↑↓←→✕✖●○−')
HERE = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'acr_daily')


class Glyphs(unittest.TestCase):
    def test_no_symbol_the_games_font_lacks(self):
        found = []
        for name in sorted(os.listdir(HERE)):
            if not (name.startswith('ig_') and name.endswith('.py')):
                continue
            with io.open(os.path.join(HERE, name), encoding='utf-8') as f:
                for tok in tokenize.generate_tokens(f.readline):
                    if tok.type == tokenize.STRING and MISSING & set(tok.string):
                        # (marks the app strips before drawing: ingamehud's ● / ○, not drawn as words)
                        found.append('%s:%d %s' % (name, tok.start[0], tok.string[:60]))
        self.assertEqual(found, [])


if __name__ == '__main__':
    unittest.main()
