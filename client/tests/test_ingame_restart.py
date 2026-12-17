"""The app started again while its pages are up in the game (an update), and a photo drawn anew in an update: both seen in
the game, 17 Dec 2026 (a pack opened without its movements; CAREER's tile with its old letters)."""
import os
import tempfile
import unittest

from acr_daily import ingameapp, ingamekit, photos


class Events(unittest.TestCase):
    def test_the_first_look_tells_nothing_but_keeps_what_was_there(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, 'events.txt')

            def write(lines, end):
                with open(p, 'w', encoding='utf-8') as f:
                    f.write('\n'.join(lines) + '\nend %s\n' % end)
            write(['ACRAPP 7.1 open an', 'ACRAPP 7.30 click tab:home'], '7.30')
            e = ingameapp.Events(p)
            self.assertEqual(e.poll(), [], 'said for an earlier opening')
            self.assertEqual(e.before, [('open', 'an'), ('click', 'tab:home')])
            # (the mod keeps its "open" line first, its number older than the rest: never told again)
            e.close()
            write(['ACRAPP 7.1 open an', 'ACRAPP 7.31 click tab:career'], '7.31')
            self.assertEqual(e.poll(), [('click', 'tab:career')])
            e.close()


@unittest.skipIf(ingamekit.Image is None, 'no Pillow')
class Pictures(unittest.TestCase):
    def test_a_photo_drawn_anew_is_cut_anew(self):
        m = photos.meta()['career-ladder']
        size = os.path.getsize(os.path.join(photos.DIR, m['file']))
        a = ingamekit.picture('career-ladder', 60, 40)
        self.assertIn('career-ladder.%x-60x40' % size, a)
        real = os.path.getsize
        try:
            ingamekit.os.path.getsize = lambda p: size + 1 if p.endswith(m['file']) else real(p)
            b = ingamekit.picture('career-ladder', 60, 40)
        finally:
            ingamekit.os.path.getsize = real
        self.assertNotEqual(a, b)


if __name__ == '__main__':
    unittest.main()
