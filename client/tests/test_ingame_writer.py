"""ingame-app.txt (ingameapp.Writer): the mod reads all of it every few frames on the game's thread, so it is cut to
what was just written (a players' freezes, Dec 2026: a file only ever padded kept the length of the biggest page ever
sent, 218 KB read 8 times a second on a stage whose update is 6 KB)."""
import os
import re
import tempfile
import unittest

from acr_daily import ingameapp


class CutToLength(unittest.TestCase):

    def setUp(self):
        self.path = os.path.join(tempfile.mkdtemp(), 'ingame-app.txt')
        self.w = ingameapp.Writer(self.path)
        self.addCleanup(self.w.close)

    def read(self):
        with open(self.path, 'rb') as f:
            return f.read().decode('utf-8')

    def test_a_smaller_page_leaves_no_tail(self):
        big = '{"page":"%s"}' % ('x' * 200000)
        self.assertTrue(self.w.write(big, now=0.0))
        self.assertGreater(os.path.getsize(self.path), 200000)
        self.assertTrue(self.w.write('{"page":null}', now=0.1))
        text = self.read()
        self.assertEqual(text, 'ACRAPP 1 2 %s\n{"page":null}\nend 2\n' % self.w.rev)
        self.assertLess(os.path.getsize(self.path), 100)

    def test_what_the_mod_reads_is_whole(self):
        # (appui.lua: "^ACRAPP 1 (%d+) (%S+)\r?\n(.*)$", then the body up to the first "\nend <seq>")
        for i, body in enumerate(('{"a":%d}' % n for n in (10 ** 9, 1, 12345))):
            self.w.write(body, now=i * 2.0)
            m = re.match(r'ACRAPP 1 (\d+) (\S+)\n(.*?)\nend (\d+)\n$', self.read(), re.S)
            self.assertIsNotNone(m)
            self.assertEqual((m.group(1), m.group(3), m.group(4)), (str(i + 1), body, str(i + 1)))

    def test_unchanged_is_written_once_a_second_only(self):
        self.assertTrue(self.w.write('{}', now=0.0))
        self.assertFalse(self.w.write('{}', now=0.5))
        self.assertTrue(self.w.write('{}', now=1.2))


if __name__ == '__main__':
    unittest.main()
