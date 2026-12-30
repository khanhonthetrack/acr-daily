"""The wheels and other controllers Windows calls joysticks, read in a small process of their own (issue #217).

Asking Windows about them (winmm's joyGetDevCapsW, joyGetPosEx) runs their drivers' own code in the process that asks.
The app was gone by itself, "heap corrupted" (0xc0000374), for 5 of 23 drivers whose logs we have, and in 10 of the 18
crashes that search was what ran: four parts of the app each did it on a thread of its own, three of them once a minute.
So no part of the app calls winmm's joysticks any more. This one process does, for all of them, on one thread: what
harms its memory ends it, not the app; the app starts it again (a few times) and notes it in official.log.

    in the app      shared() -> Joys: devices() {jid: (vid, pid)}, states() {jid: (axes, buttons, hat)}: only a look at
                    shared memory, never a call into a driver. The process starts at the first look.
    the process     ACR-Daily.exe --joys <memory's name> <the app's pid>: serve(). The controllers looked for as it
                    starts, when one is plugged in or out, and when asked (rescan()); read READ_HZ times a second while
                    somebody looks, not at all otherwise. Ends with the app.

(XInput pads are asked in the app as before: that is Windows' own code, no maker's driver.)"""
import ctypes
import mmap
import os
import struct
import subprocess
import sys
import threading
import time
from ctypes import wintypes

FLAG = '--joys'
SLOTS = 16
HEAD = struct.Struct('<4sIIIIII')     # magic, writes (odd: in the middle of one), beat, scans, | looks, rescans asked, 0
SLOT = struct.Struct('<IHH6III')      # there, vid, pid, six axes (0..65535), buttons, hat
SIZE = HEAD.size + SLOTS * SLOT.size
MAGIC = b'ACJ1'
AT_WRITES, AT_BEAT, AT_SCANS, AT_LOOKS, AT_RESCAN = 4, 8, 12, 16, 20
READ_HZ = 60
IDLE_S = 0.25                         # nobody looking: this long between two looks at whether somebody is
LOOKED_S = 2.0                        # ... and this long after the last look
CHANGED_S = 2.0                       # Windows' count of input devices looked at this often: one plugged in or out
SETTLE_S = 1.5                        # (a wheel just plugged in is several devices, one after the other)
RESCAN_S = 10.0                       # asked for: this often at most
STALE_S = 1.0                         # no beat for this long: nothing is known of them
HUNG_S = 30.0                         # ... for this long: hung inside a driver, ended
PAUSE_S = 5.0                         # nobody looked for this long: the time before says nothing about a hang
AGAIN_S = (5.0, 30.0, 120.0, 600.0)   # gone by itself: started again after these, then no more until the app starts again
CENTRED = 0xFFFF


class JOYINFOEX(ctypes.Structure):
    _fields_ = [(n, wintypes.DWORD) for n in ('dwSize', 'dwFlags', 'dwXpos', 'dwYpos', 'dwZpos', 'dwRpos', 'dwUpos', 'dwVpos',
                                              'dwButtons', 'dwButtonNumber', 'dwPOV', 'dwReserved1', 'dwReserved2')]


# ---------------------------------------------------------------------- in the process of its own
class Reader:
    """The controllers, asked on the one thread there is."""

    def __init__(self, winmm):
        self.winmm, self.ids = winmm, {}

    def find(self):
        found, caps = {}, ctypes.create_string_buffer(728)              # (sizeof(JOYCAPSW))
        for jid in range(SLOTS):
            if self.winmm.joyGetDevCapsW(jid, caps, 728) == 0:
                found[jid] = struct.unpack_from('<HH', caps.raw, 0)
        self.ids = found

    def slots(self):
        """-> the slots' bytes, as they stand now."""
        out, info = [], JOYINFOEX(dwSize=ctypes.sizeof(JOYINFOEX))
        for jid in range(SLOTS):
            ids = self.ids.get(jid)
            info.dwFlags = 0xFF                                          # (JOY_RETURNALL)
            if ids is None or self.winmm.joyGetPosEx(jid, ctypes.byref(info)) != 0:
                out.append(SLOT.pack(0, *(ids or (0, 0)), 0, 0, 0, 0, 0, 0, 0, CENTRED))
                continue
            out.append(SLOT.pack(1, *ids, *(min(65535, getattr(info, a)) for a in (
                'dwXpos', 'dwYpos', 'dwZpos', 'dwRpos', 'dwUpos', 'dwVpos')), info.dwButtons, info.dwPOV))
        return b''.join(out)


def _put(mem, at, v):
    struct.pack_into('<I', mem, at, v & 0xFFFFFFFF)


def _get(mem, at):
    return struct.unpack_from('<I', mem, at)[0]


def run(mem, reader, devices, wait, clock=time.monotonic):
    """The process's loop, until wait(s) -> True (the app gone). devices() -> Windows' count of input devices."""
    looks = _get(mem, AT_LOOKS)
    asked, count, beat, writes = _get(mem, AT_RESCAN), devices(), 0, 0
    now = clock()
    looked, counted, found, due = now, now, -1e9, now                    # (due: when they are to be looked for)
    while True:
        now = clock()
        if now - counted >= CHANGED_S:
            counted, n = now, devices()
            if n != count:
                count, due = n, now + SETTLE_S
        if _get(mem, AT_RESCAN) != asked:
            asked = _get(mem, AT_RESCAN)
            due = max(now, found + RESCAN_S) if due is None else due
        if due is not None and now >= due:
            due, found = None, now
            reader.find()
            _put(mem, AT_SCANS, _get(mem, AT_SCANS) + 1)
        if _get(mem, AT_LOOKS) != looks:
            looks, looked = _get(mem, AT_LOOKS), now
        busy = now - looked < LOOKED_S
        if busy:
            got = reader.slots()
            writes += 1
            _put(mem, AT_WRITES, writes)                                 # (odd: a reader waits for the next one)
            mem[HEAD.size:SIZE] = got
            writes += 1
            _put(mem, AT_WRITES, writes)
        beat += 1
        _put(mem, AT_BEAT, beat)
        if wait(1.0 / READ_HZ if busy else IDLE_S):
            return


def note_end(pid, code, folder=None):
    """The app is gone and wrote no "closed" line: how it ended, into its crash.txt (issue #209, report #827, 29 Dec 2026: gone in
    the middle of a stage, no crash, nothing in Windows' records). Exit code 1: ended from outside, as the Task Manager or
    an antivirus does it; 0xC...: a crash."""
    try:
        if folder is None:
            from . import settings
            folder = os.path.join(settings.DIR, 'logs')
        path = os.path.join(folder, 'crash.txt')
        with open(path, encoding='utf-8', errors='replace') as f:
            text = f.read()
        if '(pid %d)' % pid not in text or any(s.startswith('== closed ') and s.endswith('(pid %d)' % pid) for s in text.splitlines()):
            return False
        with open(path, 'a', encoding='utf-8') as f:
            f.write('== gone %s (pid %d): exit code 0x%08X\n' % (time.strftime('%Y-%m-%d %H:%M:%S'), pid, code & 0xFFFFFFFF))
        return True
    except (OSError, ValueError):
        return False


def serve(argv=None):
    """ACR-Daily.exe --joys <name> <pid>."""
    argv = sys.argv if argv is None else argv
    name, pid = argv[argv.index(FLAG) + 1], int(argv[argv.index(FLAG) + 2])
    k32, u32 = ctypes.WinDLL('kernel32'), ctypes.WinDLL('user32')
    k32.SetErrorMode(0x0001 | 0x0002)                                    # (no Windows box over the game when it ends badly)
    k32.OpenProcess.restype = wintypes.HANDLE
    k32.WaitForSingleObject.argtypes = (wintypes.HANDLE, wintypes.DWORD)
    k32.GetExitCodeProcess.argtypes = (wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD))
    app = k32.OpenProcess(0x00100000 | 0x1000, False, pid)               # (SYNCHRONIZE, QUERY_LIMITED_INFORMATION)
    if not app:
        return 1
    mem = mmap.mmap(-1, SIZE, tagname=name)
    if mem[:4] != MAGIC:
        return 1

    def devices():
        n = wintypes.UINT(0)
        u32.GetRawInputDeviceList(None, ctypes.byref(n), 2 * ctypes.sizeof(ctypes.c_void_p))
        return n.value
    try:
        run(mem, Reader(ctypes.WinDLL('winmm')), devices, lambda s: k32.WaitForSingleObject(app, max(1, int(s * 1000))) == 0)
    except Exception:                                                    # (a driver's error raised: no box of the exe's either)
        return 2
    code = wintypes.DWORD(0)
    if k32.GetExitCodeProcess(app, ctypes.byref(code)):
        note_end(pid, code.value)
    return 0


# ---------------------------------------------------------------------- in the app
def _command(name):
    tail = [FLAG, name, str(os.getpid())]
    if getattr(sys, 'frozen', False):
        return [sys.executable] + tail
    return [sys.executable, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'run.py')] + tail


def _spawn(name):
    return subprocess.Popen(_command(name), stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                            creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))


def _note(text):
    try:
        from . import waiting
        waiting.note(text)
    except Exception:
        pass


def _aside(job):
    threading.Thread(target=job, daemon=True, name='joys').start()


class Joys:
    """The app's side. Every look is cheap and never waits; {} while nothing is known (not started yet, gone, hung). The process
    is started and ended on a thread of its own (aside): Windows can take its time over a new program (an antivirus reading it, a
    PC busy with VR), and the look that started it was the window's, with the others waiting for the lock: the window stood still
    after a stage and Windows ended the app (issue #209, report #832, 30 Dec 2026)."""

    def __init__(self, spawn=_spawn, clock=time.monotonic, aside=_aside):
        self._spawn, self._clock, self._aside = spawn, clock, aside
        self._lock = threading.RLock()                                   # (the app's Tk thread and the judge's)
        self._starting = False
        self._mem = self._proc = None
        self._looks = self._rescans = 0
        self._last = None                                                # (what was read last from this process)
        self._beat, self._beat_at = None, clock()
        self._still = self._looked_at = clock()                          # (its beat seen standing still since; the last look)
        self._gone, self._again_at, self._over = 0, -1e9, False

    def _up(self, now):
        """The process there, started (again) when it is time. -> its memory, or None."""
        if self._proc is not None:
            code = self._proc.poll()
            # (its beat read before it is judged, and never by a time nobody looked: 0.2.36 took the first look after 30 s
            # without one for a hang, ended a sound process and gave up at the fifth; report #823, 29 Dec 2026)
            beat = _get(self._mem, AT_BEAT)
            if beat != self._beat:
                self._beat, self._beat_at, self._still = beat, now, now
            elif now - self._looked_at > PAUSE_S:                        # (the PC asleep, say: its beats stood still too)
                self._still = now
            self._looked_at = now
            hung = code is None and now - self._still > HUNG_S
            if code is None and not hung:
                return self._mem
            proc, self._proc = self._proc, None
            if self._gone < len(AGAIN_S):
                self._again_at = now + AGAIN_S[self._gone]
            else:
                self._over = True
            self._gone += 1
            said = 'controllers: their process %s%s' % (
                'hung in a driver, ended' if hung else 'went by itself (0x%08X)' % (code & 0xFFFFFFFF),
                ': not started again' if self._over else '')

            def end():
                if hung:
                    try:
                        proc.kill()
                    except OSError:
                        pass
                _note(said)
            self._aside(end)
        if self._over or self._starting or now < self._again_at:
            return None
        self._starting = True
        self._aside(self._begin)
        return self._mem if self._proc is not None else None

    def _begin(self):
        """A new process, with the lock only once it is there."""
        mem = proc = None
        try:
            name = 'Local\\acrdaily-joys-%d-%s' % (os.getpid(), os.urandom(4).hex())
            mem = mmap.mmap(-1, SIZE, tagname=name)
            mem[:HEAD.size] = HEAD.pack(MAGIC, 0, 0, 0, 0, 0, 0)
            proc = self._spawn(name)
        except (OSError, ValueError, TypeError, AttributeError) as e:    # (TypeError: no tagname, not Windows)
            _note('controllers: not read: %r' % (e,))
        with self._lock:
            self._starting = False
            if proc is None:
                self._over = True
                return
            if self._over:                                               # (closed meanwhile: close)
                self._kill(proc)
                return
            now = self._clock()
            self._mem, self._proc, self._beat, self._beat_at, self._last = mem, proc, None, now, None
            self._still = self._looked_at = now
            self._looks = self._rescans = 0

    def _look(self):
        """-> [(there, vid, pid, axes, buttons, hat)] by jid, or None."""
        with self._lock:
            now = self._clock()
            mem = self._up(now)
            if mem is None:
                return None
            self._looks += 1
            _put(mem, AT_LOOKS, self._looks)
            beat = _get(mem, AT_BEAT)
            if beat == 0 or now - self._beat_at > STALE_S:
                return None
            for _k in range(5):
                w = _get(mem, AT_WRITES)
                raw = bytes(mem[HEAD.size:SIZE])
                if w and not w & 1 and _get(mem, AT_WRITES) == w:
                    self._last = raw
                    break
            # (always in the middle of a write: Windows put the process aside there. As it was a moment ago, not "no wheel": a
            # button held would let go and count as pressed again; three times in ten minutes in the game, 29 Dec 2026)
            raw = self._last
            if raw is None:
                return None
        out = []
        for jid in range(SLOTS):
            x = SLOT.unpack_from(raw, jid * SLOT.size)
            out.append((x[0], x[1], x[2], x[3:9], x[9], x[10]))
        return out

    def states(self):
        """{jid: (vid, pid, axes, buttons, hat)} of every controller that answers."""
        return {j: x[1:] for j, x in enumerate(self._look() or ()) if x[0]}

    def rescan(self):
        """Look for them again soon (a bound one isn't there, a button is about to be set)."""
        with self._lock:
            if self._mem is not None and self._proc is not None:
                self._rescans += 1
                _put(self._mem, AT_RESCAN, self._rescans)

    def close(self):
        """Their process ended now, hung in a driver or not, and not started again."""
        with self._lock:
            self._over = True
            if self._proc is not None:
                self._kill(self._proc)
                self._proc = self._mem = None

    @staticmethod
    def _kill(proc):
        try:
            proc.kill()
        except OSError:
            pass


_shared = None


def shared():
    """The one the whole app reads."""
    global _shared
    if _shared is None:
        _shared = Joys()
    return _shared


def close():
    if _shared is not None:
        _shared.close()
