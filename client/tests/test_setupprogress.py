"""How far a set-up of the game is, in % (setupprogress.py), and the windows that say it (the user, 24 Dec 2026: "it
should show progress (in %) instead of just moving bar and time elapsed")."""
import os
import shutil
import tempfile
import tkinter as tk
import unittest
from types import SimpleNamespace as NS
from unittest import mock

from acr_daily import installprogress, restartwin, saveslot, setupprogress as sp


class Own(unittest.TestCase):
    """The times kept in a folder of the test's own; no job left going."""

    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.dir, ignore_errors=True)
        for p in (mock.patch.object(sp.settings, 'DIR', self.dir), mock.patch.object(sp, '_took', None),
                  mock.patch.object(sp, '_jobs', [])):
            p.start()
            self.addCleanup(p.stop)
        self.t = [100.0]
        self.now = lambda: self.t[0]


class Jobs(Own):
    def test_by_the_clock_never_done(self):
        self.assertEqual(sp.by_clock(0, 10), 0)
        self.assertAlmostEqual(sp.by_clock(5, 10), 0.5)
        last = 0.0
        for s in range(0, 60, 5):
            f = sp.by_clock(s, 10)
            self.assertTrue(last <= f < 1)
            last = f

    def test_a_step_far_longer_than_guessed_doesnt_stand_at_99(self):
        # (players, 30 Dec 2026: "the progress bar is stuck at 99%": the menu tables, 40 s as a guess, 2 minutes and more on their PCs)
        j = sp.job(['list', 'tables'], now=self.now).begin()
        self.t[0] += 90
        j.tell('tables')
        self.assertIsNone(j.late())
        seen = []
        for _s in range(6):
            self.t[0] += 40
            seen.append(int(j.fraction() * 100))
        self.assertLess(seen[-1], 99)
        self.assertEqual(seen, sorted(seen))
        self.assertGreater(seen[-1], seen[1])
        self.assertEqual(j.late(), 240, 'and it is said that it takes longer')
        self.assertIn('4:00', sp.still(240))
        j.tell('tables', 0.5)
        self.assertIsNone(j.late(), 'one that can count says so itself')
        j.__exit__(None, None, None)
        self.assertIsNone(j.late())

    def test_steps_by_their_length_and_never_back(self):
        j = sp.job(['install', 'install', 'list', 'tables'], now=self.now)     # (60 + 60 + 90 + 40 s: 250)
        self.t[0] += 30
        self.assertAlmostEqual(j.fraction(), 30 / 250)
        j.step(1)
        self.assertAlmostEqual(j.fraction(), 60 / 250)
        j.tell('list', 0.5)
        self.assertAlmostEqual(j.fraction(), 165 / 250)
        j.tell('list', 0.1)                                         # (made a second time: it doesn't go back)
        self.assertAlmostEqual(j.fraction(), 165 / 250)
        j.step(0)
        self.assertEqual(j.i, 2)
        j.tell('tables')
        self.t[0] += 4000
        self.assertLessEqual(j.fraction(), 0.99)

    def test_the_time_left_from_how_fast_it_goes(self):
        j = sp.job(['list', 'tables'], now=self.now)
        self.assertAlmostEqual(j.left(), 130)
        self.t[0] += 120
        j.tell('list', 0.25)                                        # (a slow PC: a quarter in 2 minutes)
        self.assertAlmostEqual(j.left(), 360 + 40)

    def test_as_long_as_the_last_time_on_this_pc(self):
        with sp.job(['install', 'tables'], now=self.now) as j:
            self.assertIs(sp.current(), j)
            self.t[0] += 200
            j.tell('tables')
            self.t[0] += 20
        self.assertIsNone(sp.current())
        sp._took = None                                             # (read again, as by the next start)
        self.assertEqual((sp.usual('install'), sp.usual('tables'), sp.usual('list')), (200, 20, sp.GUESS['list']))

    def test_one_that_failed_is_over_and_teaches_nothing(self):
        with self.assertRaises(ValueError):
            with sp.job(['install'], now=self.now):
                self.t[0] += 50
                raise ValueError
        self.assertIsNone(sp.current())
        self.assertEqual(sp.usual('install'), sp.GUESS['install'])

    def test_a_broken_file_of_times(self):
        for text in ('[]', '{"install": "x"}', 'no'):
            with open(os.path.join(self.dir, sp.TOOK), 'w') as f:
                f.write(text)
            sp._took = None
            self.assertEqual(sp.usual('install'), sp.GUESS['install'])

    def test_stages_copied_one_after_another(self):
        j = sp.job(['copy'] * 4 + ['tables'], now=self.now)         # (4 x 30 + 40)
        j.share(0.375, 4)
        self.assertEqual(j.i, 1)
        self.assertAlmostEqual(j.fraction(), 45 / 160)
        j.share(1.0, 4)
        self.assertEqual(j.keys[j.i], 'tables')

    def test_phases_count_the_runs(self):
        said = []
        p = sp.Phases(said.append)
        p.phase(0.5, 2)
        p.done()
        p.done()
        p.phase(1.0, 4)
        p.done()
        self.assertEqual(said, [0.25, 0.5, 0.625])


@unittest.skipIf(os.environ.get('DISPLAY') is None and os.name != 'nt', 'no display')
class Windows(Own):
    def setUp(self):
        super().setUp()
        try:
            self.root = tk.Tk()
        except tk.TclError:
            self.skipTest('no display')
        self.root.withdraw()
        self.addCleanup(self.root.destroy)

    def test_the_restart_window_goes_from_0_to_100(self):
        app = NS(root=self.root, sub_l=tk.Label(self.root, text='x'), to_front=mock.Mock())
        seen = []

        def tick(w, running, launched=None):
            with mock.patch.object(saveslot, 'game_running', return_value=running), \
                    mock.patch.object(saveslot, 'LAUNCHED_AT', launched):
                w._tick()
            seen.append(int(w.pct.cget('text').rstrip('%')))
        with mock.patch.object(saveslot, 'game_running', return_value=True), mock.patch.object(saveslot, 'LAUNCHED_AT', None):
            w = restartwin.RestartWindow(app, 'Showcase', now=self.now)
        self.addCleanup(w.close)
        self.t[0] += 10
        tick(w, True)
        self.t[0] += 5
        tick(w, False)
        with sp.job(['list'], now=self.now) as j:
            for f in (0.2, 0.6):
                self.t[0] += 60
                j.tell('list', f)
                tick(w, False)
            self.assertEqual(seen[-1], 5 + int(85 * 0.6))
            self.assertIn('about 2 minutes left', w.clock.cget('text'))     # (80 s of the list, 25 s of the start)
            self.assertIn('2:15', w.clock.cget('text'))
        tick(w, False)                                              # (done, the game not started yet: it stays)
        self.t[0] += 5
        launched = self.t[0]
        tick(w, False, launched)
        self.t[0] += 20
        tick(w, False, launched)
        self.assertNotIn('Steam', w.detail.cget('text'))
        self.t[0] += 30                                             # (Steam asks something, and the game doesn't come)
        tick(w, False, launched)
        self.assertIn('Steam', w.detail.cget('text'))
        tick(w, True, launched)
        self.assertEqual(seen, sorted(seen))
        self.assertGreaterEqual(seen[-2], 90)
        self.assertEqual(seen[-1], 100)
        self.assertEqual(sp.usual('close'), 15)
        self.assertEqual(sp.usual('start'), 50)

    def test_the_install_window_says_the_lists_share(self):
        p = installprogress.InstallProgress(self.root)
        self.addCleanup(p.close)
        p.show(what='London', step='Installing', frac=0.64)
        self.assertEqual(p.pct_l.cget('text'), '64%')
        j = sp.job(['list'], now=self.now)
        self.t[0] += 100
        j.tell('list', 0.5)
        p.show(step='The list', job=j)
        self.assertTrue(p.pct_l.cget('text').startswith('50%'), p.pct_l.cget('text'))
        self.assertIn('2 minutes left', p.pct_l.cget('text'))
        p.show(step='Closing', clock='close')
        self.assertEqual(p.pct_l.cget('text'), '0%')
        p._since -= 100
        p._draw()
        self.assertIn('1:40', p.pct_l.cget('text'))


class Standing(unittest.TestCase):
    def test_a_bar_that_stands_still_says_it_is_still_working(self):
        t = [0.0]
        s = sp.Stood(lambda: t[0])
        self.assertEqual(s.on('a', '94%'), '')
        t[0] = 44
        self.assertEqual(s.on('a', '94%'), '')
        t[0] = 200
        self.assertIn('3:20', s.on('a', '94%'))
        self.assertEqual(s.on('a', '95%'), '', 'it moved')

    def test_a_hung_program_is_told_from_a_slow_one_and_a_sleeping_pc(self):
        t = [0.0]
        q = sp.Quiet(10, lambda: t[0])
        for i in range(30):                              # (its log grows)
            t[0] += 1
            self.assertFalse(q.hung(i))
        t[0] += 5000                                     # (the PC slept)
        self.assertFalse(q.hung(29))
        for _i in range(7):
            t[0] += 1
            self.assertFalse(q.hung(29))
        t[0] += 2
        self.assertTrue(q.hung(29))


if __name__ == '__main__':
    unittest.main()
