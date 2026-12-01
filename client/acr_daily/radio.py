"""The post-race interview's voice message (the user, 1 Dec 2026: "use microphone for any comments to the interviewer (max
30secs) ... Then the recording can be played (and introduced by Jimmie) with a radio sound just like in F1"):

  Mic        records from Windows' default microphone with winmm's MCI (no extra library), 8 kHz mono 16-bit, MAX_S at
             most, into a WAV (its own thread: MCI's device belongs to the thread that opened it)
  team_radio a WAV made to sound like F1's team radio: a telephone's band (300 Hz - 3.2 kHz), a little drive and hiss,
             the radio's beep and a click of static at each end -> another WAV (pure Python: a 30 s message takes a second
             or two, done in a thread)

What a driver says is theirs: it is sent only when they press SEND, kept three days on the server (src/comments.js),
played on TV to who watches, taken down with their comment by the site's admin."""
import array
import ctypes
import math
import os
import queue
import random
import threading
import time
import wave

MAX_S = 30.0
RATE = 8000


def _mci(cmd, want=False):
    buf = ctypes.create_unicode_buffer(256)
    try:
        err = ctypes.windll.winmm.mciSendStringW(cmd, buf, 255, None)
    except (AttributeError, OSError):
        return None if want else 1
    return buf.value if want else err


class Mic:
    """One recording at a time: start() -> recording; stop() -> the WAV saved (path) and its length; or MAX_S and it
    stops itself. state: 'idle' | 'recording' | 'saved' | 'failed'; err: why it failed."""

    def __init__(self, folder):
        self.folder = folder
        self.state, self.err, self.path, self.ms, self.started = 'idle', None, None, 0, None
        self._q = queue.Queue()
        self._t = None

    def elapsed(self):
        return 0.0 if self.started is None or self.state != 'recording' else time.monotonic() - self.started

    def start(self):
        if self.state == 'recording':
            return
        if self._t is None or not self._t.is_alive():
            self._t = threading.Thread(target=self._loop, daemon=True, name='mic')
            self._t.start()
        self.state, self.err, self.path, self.ms, self.started = 'recording', None, None, 0, time.monotonic()
        self._q.put('start')

    def stop(self):
        if self.state == 'recording':
            self._q.put('stop')

    def _loop(self):
        while True:
            cmd = self._q.get()
            if cmd != 'start':
                continue
            _mci('close acrmic')
            if _mci('open new type waveaudio alias acrmic') != 0:
                self.state, self.err = 'failed', 'no microphone'
                continue
            _mci('set acrmic time format ms bitspersample 16 channels 1 samplespersec %d bytespersec %d alignment 2'
                 % (RATE, RATE * 2))
            if _mci('record acrmic') != 0:
                _mci('close acrmic')
                self.state, self.err = 'failed', 'the microphone could not record'
                continue
            t0 = time.monotonic()
            while time.monotonic() - t0 < MAX_S:            # (until STOP, or MAX_S)
                try:
                    if self._q.get(timeout=0.1) == 'stop':
                        break
                except queue.Empty:
                    pass
            _mci('stop acrmic')
            os.makedirs(self.folder, exist_ok=True)
            path = os.path.join(self.folder, 'interview-voice.wav')
            try:
                os.remove(path)
            except OSError:
                pass
            ok = _mci('save acrmic "%s"' % path) == 0
            _mci('close acrmic')
            if not ok or not os.path.exists(path):
                self.state, self.err = 'failed', 'the recording could not be saved'
                continue
            self.path, self.ms, self.state = path, wav_ms(path), 'saved'


def wav_ms(path):
    try:
        with wave.open(path, 'rb') as w:
            return int(w.getnframes() * 1000 / max(1, w.getframerate()))
    except (OSError, wave.Error, EOFError):
        return 0


def _read(path):
    """-> (samples as floats -1..1, rate), mono 16-bit (another width or several channels: the first channel)."""
    with wave.open(path, 'rb') as w:
        ch, width, rate, n = w.getnchannels(), w.getsampwidth(), w.getframerate(), w.getnframes()
        raw = w.readframes(n)
    if width != 2:
        raise ValueError('not 16-bit')
    a = array.array('h')
    a.frombytes(raw[:len(raw) - len(raw) % 2])
    if ch > 1:
        a = a[::ch]
    return [x / 32768.0 for x in a], rate


def _write(path, xs, rate):
    a = array.array('h', (max(-32767, min(32767, int(x * 32767))) for x in xs))
    with wave.open(path, 'wb') as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(a.tobytes())


def _biquad(xs, rate, kind, f0, q=0.707):
    """A second-order filter (RBJ's cookbook): 'hp' or 'lp' at f0 Hz."""
    w0 = 2 * math.pi * f0 / rate
    c, s = math.cos(w0), math.sin(w0)
    al = s / (2 * q)
    if kind == 'lp':
        b0, b1, b2 = (1 - c) / 2, 1 - c, (1 - c) / 2
    else:
        b0, b1, b2 = (1 + c) / 2, -(1 + c), (1 + c) / 2
    a0, a1, a2 = 1 + al, -2 * c, 1 - al
    b0, b1, b2, a1, a2 = b0 / a0, b1 / a0, b2 / a0, a1 / a0, a2 / a0
    out, x1, x2, y1, y2 = [], 0.0, 0.0, 0.0, 0.0
    for x in xs:
        y = b0 * x + b1 * x1 + b2 * x2 - a1 * y1 - a2 * y2
        x2, x1, y2, y1 = x1, x, y1, y
        out.append(y)
    return out


def _beep(rate, hz, ms, level=0.35):
    n = int(rate * ms / 1000)
    return [level * math.sin(2 * math.pi * hz * i / rate) * min(1.0, i / 40.0, (n - i) / 40.0) for i in range(n)]


def _static(rate, ms, level=0.25, rnd=None):
    rnd = rnd or random.Random(3)
    n = int(rate * ms / 1000)
    return [level * (rnd.random() * 2 - 1) * (1 - i / n) for i in range(n)]


def team_radio(src, dst, seed=0):
    """src's voice as F1's team radio -> dst (a WAV at src's rate): its length in ms."""
    xs, rate = _read(src)
    peak = max((abs(x) for x in xs), default=0.0) or 1.0
    xs = [x / peak for x in xs]                                     # (as loud as it goes, before the drive)
    for _k in range(2):                                             # (the band of a radio: 4th order each side)
        xs = _biquad(xs, rate, 'hp', 320.0)
        xs = _biquad(xs, rate, 'lp', min(3200.0, rate * 0.45))
    rnd = random.Random(seed)
    xs = [math.tanh(2.2 * x) * 0.8 + (rnd.random() * 2 - 1) * 0.012 for x in xs]   # (driven a little; a hiss)
    gap = [0.0] * int(rate * 0.06)
    out = (_static(rate, 45, rnd=rnd) + _beep(rate, 1250, 90) + gap + xs + gap + _beep(rate, 950, 110)
           + _static(rate, 35, 0.15, rnd))
    _write(dst, out, rate)
    return int(len(out) * 1000 / rate)
