"""Two lines of a chat said at once (the user, 2 Dec 2026: "some arguing (sometimes with both parties saying at the
same time)"): "L&:" / "L>:" in a scene (tools/commentary/record.py parse), the two clips mixed into one by ffmpeg
(record.mix), one line of the bank with both texts ('t', 't2') and both voices ('v', 'v2')."""
import importlib.util
import os
import shutil
import subprocess
import tempfile
import unittest
from unittest import mock

TOOLS = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), 'tools', 'commentary')
# (record.py by its path, not tools/commentary on sys.path: its numbers.py would hide Python's own module from every
# test after this one)
_spec = importlib.util.spec_from_file_location('commentary_record', os.path.join(TOOLS, 'record.py'))
record = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(record)


class Parse(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        os.makedirs(os.path.join(self.dir, 'xx'))
        self.addCleanup(shutil.rmtree, self.dir, True)

    def parse(self, text):
        with open(os.path.join(self.dir, 'xx', '01.txt'), 'w', encoding='utf-8') as f:
            f.write(text)
        with mock.patch.object(record, 'HERE', self.dir):
            return record.parse('xx')

    def test_together_and_cut_in(self):
        out = self.parse('## scene a | any\nL&: Turbo!\nC: Gravel!\nL~>: Well, actually...\nC!: No!\n')
        self.assertEqual([(x['v'], x.get('over'), x['energy']) for x in out],
                         [('lead', '&', 'normal'), ('colour', None, 'normal'), ('lead', '>', 'laugh'),
                          ('colour', None, 'high')])
        self.assertEqual(out[0]['t'], 'Turbo!')

    def test_said_over_nothing(self):
        with self.assertRaises(ValueError):
            self.parse('## scene a | any\nL: Hello.\nC&: Hi!\n')

    def test_only_two_at_once(self):
        with self.assertRaises(ValueError):
            self.parse('## scene a | any\nL&: One!\nC&: Two!\nL: Three!\n')

    def test_no_number_said_over(self):
        with self.assertRaises(ValueError):
            self.parse('## scene a | any\nL&: It took {TIME}!\nC: Wow!\n')


@unittest.skipUnless(shutil.which('ffmpeg'), 'no ffmpeg')
class Mix(unittest.TestCase):
    def test_one_clip_as_long_as_both(self):
        d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, d, True)
        for name, secs in (('a.mp3', 1.0), ('b.mp3', 1.5)):
            subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', 'sine=f=300:d=%s' % secs, '-ar', '24000',
                            '-ac', '1', '-b:a', '48k', os.path.join(d, name)], check=True)
        a = {'id': 'aaa', 'f': 'a.mp3', 'ms': 1000}
        b = {'id': 'bbb', 'f': 'b.mp3', 'ms': 1500}
        f, ms = record.mix(d, a, b, '&')
        self.assertEqual(f, 'mix-aaa-bbb.mp3')
        self.assertAlmostEqual(ms, 1680, delta=150)            # (b starts 180 ms in)
        f, ms = record.mix(d, dict(a, id='ccc'), b, '>')
        self.assertAlmostEqual(ms, 620 + 1500, delta=150)      # (b cuts in at 62 % of a)


if __name__ == '__main__':
    unittest.main()
