"""beside.py: what ran on the PC beside the game while a run's clock ran, for Send diagnostics (issue #130)."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from acr_daily import beside  # noqa: E402


def at(t, busy, **procs):
    return {'t': t, 'busy': busy, 'cores': 6, 'procs': {k.replace('_', ' '): v for k, v in procs.items()}}


class Words(unittest.TestCase):
    def test_shares_over_the_run(self):
        a = at(100.0, 1000.0, game=(1, 50.0), ACR_Daily=(1, 10.0), Discord=(6, 30.0), SimHub=(1, 5.0))
        b = at(300.0, 1900.0, game=(1, 650.0), ACR_Daily=(1, 30.0), Discord=(6, 36.0), OBS=(1, 80.0))
        self.assertEqual(beside.words(a, b),
                         'beside the game while the clock ran (3:20): the PC 75 % busy (6 threads), '
                         'its memory not read; of one core: game 300 %, '
                         'ACR Daily 10 %; Discord 3 %, OBS 40 %, started during it, SimHub closed during it')

    def test_one_windows_keeps_to_itself(self):
        a, b = at(0.0, 0.0, game=(1, 0.0), HWiNFO=(1, None)), at(60.0, 60.0, game=(1, 60.0), HWiNFO=(1, None))
        self.assertIn('HWiNFO running', beside.words(a, b))

    def test_the_least_memory_left(self):
        a, b = at(0.0, 0.0, game=(1, 0.0)), at(60.0, 60.0, game=(1, 60.0))
        a['free'], b['free'] = (2.5, 15.9), (0.44, 15.9)
        self.assertIn(', 0.4 of 16 GB of memory free; of one core', beside.words(a, b))

    def test_nothing_known_and_no_line(self):
        a, b = at(0.0, 0.0, game=(1, 0.0)), at(60.0, 60.0, game=(1, 60.0))
        self.assertTrue(beside.words(a, b).endswith('none of the programs it knows was running'))
        self.assertIsNone(beside.words(a, at(5.0, 5.0)))              # (too short)
        self.assertIsNone(beside.words(None, b))                       # (could not be read)
        self.assertIsNone(beside.words(a, None))


class Ticks(unittest.TestCase):
    def test_two_looks_a_run(self):
        looks = [at(0.0, 0.0, game=(1, 0.0)), at(90.0, 90.0, game=(1, 90.0))]
        notes, n = [], []
        b = beside.Beside(notes.append, look=lambda: (n.append(1), looks.pop(0))[1], spawn=lambda fn: fn())
        b.tick(False, True)                                           # (no run yet)
        for _i in range(50):
            b.tick(True, False)
        for _i in range(50):
            b.tick(False, False)                                      # (paused: the run goes on)
        self.assertEqual((len(n), notes), (1, []))
        for _i in range(50):
            b.tick(False, True)
        self.assertEqual((len(n), len(notes)), (2, 1))
        self.assertIn('(1:30)', notes[0])


@unittest.skipUnless(os.name == 'nt', 'Windows')
class Look(unittest.TestCase):
    def test_this_pc(self):
        a = beside.look()
        self.assertEqual(a['procs']['ACR Daily'][0], 1)               # (this process)
        self.assertGreater(a['procs']['ACR Daily'][1], 0)
        self.assertTrue(0 < a['free'][0] < a['free'][1])
        self.assertLessEqual(set(a['procs']), set(beside.KNOWN.values()) | {'game', 'ACR Daily'})   # (never another)
        for _i in range(300000):
            pass
        b = beside.look()
        self.assertGreaterEqual(b['busy'], a['busy'])


if __name__ == '__main__':
    unittest.main()
