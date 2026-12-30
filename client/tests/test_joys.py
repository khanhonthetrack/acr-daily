"""The controllers read in a process of their own (joys.py, issue #217: the app gone inside a wheel's driver)."""
import mmap
import os
import re
import struct
import subprocess
import sys
import time
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))

from acr_daily import joys  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))


class Winmm:
    """Windows' joysticks: a wheel at 2."""

    def __init__(self):
        self.finds, self.reads, self.there = 0, 0, {2: (0x046D, 0xC24F)}

    def joyGetDevCapsW(self, jid, caps, size):
        self.finds += jid == 0
        if jid not in self.there:
            return 165
        struct.pack_into('<HH', caps, 0, *self.there[jid])
        return 0

    def joyGetPosEx(self, jid, ref):
        self.reads += 1
        i = ref._obj
        i.dwXpos, i.dwButtons, i.dwPOV = 40000, 0b101, 9000
        return 0 if jid in self.there else 167


class Process(unittest.TestCase):
    """The process's own loop, time and Windows made up."""

    def setUp(self):
        self.mem, self.w, self.t, self.n = bytearray(joys.SIZE), Winmm(), 0.0, 5
        self.look, self.plan = 0, {}

    def go(self, until, looking):
        def wait(s):
            self.t += s
            if looking(self.t):
                self.look += 1
                struct.pack_into('<I', self.mem, joys.AT_LOOKS, self.look)
            for at in [a for a in self.plan if a <= self.t]:
                self.plan.pop(at)()
            return self.t >= until
        joys.run(self.mem, joys.Reader(self.w), lambda: self.n, wait, clock=lambda: self.t)

    def slot(self, jid):
        return joys.SLOT.unpack_from(self.mem, joys.HEAD.size + jid * joys.SLOT.size)

    def test_one_search_and_read_while_somebody_looks(self):
        self.go(600, lambda t: t < 60)
        self.assertEqual(self.w.finds, 1, 'ten minutes: looked for once')
        self.assertEqual(self.slot(2)[:4] + self.slot(2)[9:], (1, 0x046D, 0xC24F, 40000, 5, 9000))
        self.assertEqual(self.slot(0)[0], 0)
        self.assertLess(self.w.reads, 64 * joys.READ_HZ, 'nobody looking: not read')

    def test_nobody_ever_looks_nothing_is_read(self):
        self.go(300, lambda t: False)
        self.assertLessEqual(self.w.reads, 3 * joys.READ_HZ)

    def test_plugged_in_and_asked_for(self):
        def plug():
            self.n, self.w.there[4] = 8, (0x0EB7, 0x0001)

        def ask():
            struct.pack_into('<I', self.mem, joys.AT_RESCAN, struct.unpack_from('<I', self.mem, joys.AT_RESCAN)[0] + 1)
        self.plan = {20: plug, 100: ask, 101: ask, 102: ask}
        self.go(200, lambda t: True)
        self.assertEqual(self.slot(4)[1:3], (0x0EB7, 0x0001))
        self.assertLessEqual(self.w.finds, 4, 'asked three times in two seconds: twice at most')


class Popen:
    def __init__(self):
        self.code, self.killed = None, False

    def poll(self):
        return self.code

    def kill(self):
        self.killed = True


class Side(unittest.TestCase):
    """The app's side, with no process."""

    def setUp(self):
        self.t, self.procs, self.mems = 100.0, [], []
        real = mmap.mmap

        def memory(_f, size, tagname=None):
            self.mems.append(real(-1, size))
            return self.mems[-1]
        for p in (mock.patch.object(joys.mmap, 'mmap', memory), mock.patch.object(joys, '_note')):
            self.note = p.start()
            self.addCleanup(p.stop)

        def spawn(name):
            self.procs.append(Popen())
            return self.procs[-1]
        self.j = joys.Joys(spawn, lambda: self.t, lambda job: job())

    def beat(self, slot=None, writes=2):
        m = self.mems[-1]
        joys._put(m, joys.AT_BEAT, joys._get(m, joys.AT_BEAT) + 1)
        if slot:
            m[joys.HEAD.size:joys.HEAD.size + joys.SLOT.size] = joys.SLOT.pack(*slot)
        joys._put(m, joys.AT_WRITES, writes)

    def test_read_and_never_in_the_middle_of_a_write(self):
        self.assertEqual(self.j.states(), {})
        self.beat((1, 1, 2, 9, 0, 0, 0, 0, 0, 4, 0xFFFF))
        self.assertEqual(self.j.states(), {0: (1, 2, (9, 0, 0, 0, 0, 0), 4, 0xFFFF)})
        # (Windows puts the process aside in the middle of a write: as it was a moment ago, not "no wheel", or a button held
        # would count as pressed again)
        self.beat((0, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7), writes=3)
        self.assertEqual(self.j.states(), {0: (1, 2, (9, 0, 0, 0, 0, 0), 4, 0xFFFF)})
        self.t += joys.STALE_S + 0.1
        self.assertEqual(self.j.states(), {}, 'but not for long')
        self.assertEqual(len(self.procs), 1)

    def test_gone_by_itself_started_again_a_few_times(self):
        for _i in range(20000):                              # (it dies each time, at once)
            self.j.states()
            self.procs[-1].code = 0xC0000374
            self.t += 1.0
        self.assertEqual(len(self.procs), 1 + len(joys.AGAIN_S))
        self.assertIn('0xC0000374', self.note.call_args_list[0][0][0])
        self.assertIn('not started again', self.note.call_args_list[-1][0][0])
        self.assertEqual(self.j.states(), {})

    def test_hung_in_a_driver(self):
        self.j.states()
        self.beat((1, 1, 2, 9, 0, 0, 0, 0, 0, 4, 0xFFFF))
        self.assertTrue(self.j.states())
        self.t += joys.STALE_S + 0.1
        self.assertEqual(self.j.states(), {}, 'an old state is no state: a button would stay held')
        for _i in range(int(joys.HUNG_S) + 1):               # (somebody looks all the while)
            self.t += 1.0
            self.j.states()
        self.assertTrue(self.procs[0].killed)
        self.t += joys.AGAIN_S[0]
        self.j.states()
        self.assertEqual(len(self.procs), 2)

    def test_nobody_looked_for_a_while_is_no_hang(self):
        # (report #823, 29 Dec 2026: 0.2.36 ended a sound process at the first look after 30 s without one, four times in half
        # an hour, and at the fifth read no wheel any more)
        self.j.states()
        for _i in range(12):
            self.beat((1, 1, 2, 9, 0, 0, 0, 0, 0, 4, 0xFFFF))
            self.t += joys.HUNG_S * 10
            self.assertTrue(self.j.states(), 'read at the first look')
        self.assertFalse(self.procs[0].killed)
        self.assertEqual(len(self.procs), 1)
        self.note.assert_not_called()

    def test_the_pc_slept(self):
        self.j.states()
        self.beat((1, 1, 2, 9, 0, 0, 0, 0, 0, 4, 0xFFFF))
        self.assertTrue(self.j.states())
        self.t += 3600.0                                     # (its beats stood still as well)
        self.assertEqual(self.j.states(), {}, 'an hour old: no state')
        self.assertFalse(self.procs[0].killed)
        self.beat((1, 1, 2, 9, 0, 0, 0, 0, 0, 4, 0xFFFF))
        self.assertTrue(self.j.states())

    def test_ended_as_the_app_closes(self):
        self.j.states()
        self.j.close()
        self.assertTrue(self.procs[0].killed)
        self.t += 1000
        self.assertEqual((self.j.states(), len(self.procs)), ({}, 1), 'not started again')

    def test_closed_while_it_is_being_started(self):
        # (started on a thread of its own: it comes up only after the app has closed)
        jobs = []
        j = joys.Joys(self.j._spawn, lambda: self.t, jobs.append)
        j.states()
        j.close()
        jobs[0]()
        self.assertTrue(self.procs[-1].killed)
        self.assertEqual((j._proc, j.states()), (None, {}))

    def test_it_cant_be_started(self):
        j = joys.Joys(mock.Mock(side_effect=OSError('no')), lambda: self.t, lambda job: job())
        self.assertEqual((j.states(), j.states()), ({}, {}))
        j.rescan()


class SlowStart(unittest.TestCase):
    def test_a_look_never_waits_for_the_process_to_start(self):
        # (issue #209, report #832: started again by the window's own look, and the window stood still)
        import threading
        go, started = threading.Event(), []

        def spawn(_name):
            started.append(1)
            go.wait(10)
            return Popen()
        self.addCleanup(go.set)
        real = mmap.mmap
        with mock.patch.object(joys.mmap, 'mmap', lambda _f, size, tagname=None: real(-1, size)):
            j = joys.Joys(spawn)
            t = time.monotonic()
            for _i in range(50):
                self.assertEqual(j.states(), {})
                j.rescan()
            self.assertLess(time.monotonic() - t, 1.0)
            go.set()
            end = time.monotonic() + 5
            while j._proc is None and time.monotonic() < end:
                time.sleep(0.01)
        self.assertIsNotNone(j._proc)
        self.assertEqual(len(started), 1, 'one start, however many look')


class OnlyHere(unittest.TestCase):
    def test_no_other_part_of_the_app_asks_winmm_for_joysticks(self):
        d = os.path.join(HERE, '..', 'acr_daily')
        for n in os.listdir(d):
            if n.endswith('.py') and n != 'joys.py':
                with open(os.path.join(d, n), encoding='utf-8') as f:
                    self.assertIsNone(re.search(r'\.joyGet', f.read()), n)


@unittest.skipUnless(os.name == 'nt', 'Windows only')
class Real(unittest.TestCase):
    def test_the_real_process_beats_and_ends_with_the_app(self):
        code = ("import sys, time; sys.path.insert(0, %r)\nfrom acr_daily import joys\nj = joys.shared(); t = time.time()\n"
                "while time.time() - t < 15:\n    j.states()\n    if j._mem and joys._get(j._mem, joys.AT_SCANS) and joys._get(j._mem, joys.AT_WRITES): break\n"
                "    time.sleep(0.05)\nprint(j._proc.pid, joys._get(j._mem, joys.AT_SCANS), joys._get(j._mem, joys.AT_BEAT) > 0, flush=True)\n"
                % os.path.join(HERE, '..'))
        r = subprocess.run([sys.executable, '-c', code], capture_output=True, text=True, timeout=40)
        pid, scans, beats = r.stdout.split()
        self.assertEqual((scans, beats), ('1', 'True'), r.stderr)
        import ctypes
        k = ctypes.WinDLL('kernel32')
        h = k.OpenProcess(0x00100000, False, int(pid))
        if h:                                                 # (gone already: no handle)
            self.assertEqual(k.WaitForSingleObject(h, 5000), 0, 'it ends with the app')
            k.CloseHandle(h)


if __name__ == '__main__':
    unittest.main()
