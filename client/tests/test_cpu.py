"""The building tools on a processor without AVX2 (issue #218, reports #817, #820 and #822: "illegal instruction" in acr-ref's Oodle)."""
import os
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))

from acr_daily import cpu  # noqa: E402


class PlainOodle(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.root = d.name
        for n in ('bin/acr-ref.exe', 'bin/acr-additive.exe', 'bin/oodle-data-shared.dll', 'retoc.exe'):
            self.put(n, b'as it came')
        self.ran = []

    def put(self, n, data):
        p = os.path.join(self.root, n)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, 'wb') as f:
            f.write(data)
        return p

    def oodle(self):
        with open(os.path.join(self.root, 'bin', cpu.OODLE), 'rb') as f:
            return f.read()

    def go(self, avx2=False, more=(), run=None):
        def fetches(cmd, **_k):
            self.ran.append(cmd)
            self.put(cpu.PLAIN_OODLE, b'2.9.10')
        with mock.patch.object(cpu, 'has', return_value=avx2):
            return cpu.plain_oodle(self.root, 'paks', more, run or fetches)

    def test_a_processor_that_can_is_left_alone(self):
        self.assertEqual((self.go(avx2=True), self.oodle(), self.ran), (0, b'as it came', []))

    def test_retocs_own_is_put_there_fetched_first_when_it_isnt(self):
        self.assertEqual((self.go(), self.oodle(), len(self.ran)), (1, b'2.9.10', 1))
        self.assertEqual(self.go(), 1)
        self.assertEqual(len(self.ran), 1, 'it has it now')

    def test_one_already_on_this_pc_is_enough(self):
        with tempfile.TemporaryDirectory() as d:
            with open(os.path.join(d, cpu.PLAIN_OODLE), 'wb') as f:
                f.write(b'the app\'s')
            self.assertEqual((self.go(more=[d]), self.oodle(), self.ran), (1, b'the app\'s', []))

    def test_never_in_the_way(self):
        for e in (OSError('no'), subprocess.TimeoutExpired('retoc', 180)):
            self.assertEqual((self.go(run=mock.Mock(side_effect=e)), self.oodle()), (0, b'as it came'))


if __name__ == '__main__':
    unittest.main()
