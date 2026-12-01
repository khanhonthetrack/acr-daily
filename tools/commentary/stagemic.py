"""The reporter's voice as heard from the side of the stage (the user, 1 Dec 2026: "the mic effect should be as that
person is next to the stage"): a field reporter's handheld mic (the voice band only, its presence pushed, a little
grit) with the crowd around her (a murmur that swells and falls, a few cheers far off), a moment of it before she
speaks and after.

    stage_mic(wav_bytes) -> wav_bytes      (a WAV, 16-bit mono, as Azure gives it: riff-24khz-16bit-mono-pcm)

Plain Python (no numpy in the app's build): a few filters sample by sample, a second or two for a report, done in a
thread before it is played (tvshow.Reporter)."""
import array
import io
import math
import random
import wave

LEAD_S, TAIL_S = 0.7, 0.6                   # the crowd alone before and after her
CROWD_DB = -23.0                            # the crowd under her voice, against its loudness


class Biquad:
    """RBJ's cookbook filters: 'hp', 'lp', 'peak'."""

    def __init__(self, kind, f, rate, q=0.707, gain_db=0.0):
        w = 2 * math.pi * f / rate
        cw, sw = math.cos(w), math.sin(w)
        al = sw / (2 * q)
        if kind == 'lp':
            b = ((1 - cw) / 2, 1 - cw, (1 - cw) / 2)
            a = (1 + al, -2 * cw, 1 - al)
        elif kind == 'hp':
            b = ((1 + cw) / 2, -(1 + cw), (1 + cw) / 2)
            a = (1 + al, -2 * cw, 1 - al)
        else:
            A = 10 ** (gain_db / 40.0)
            b = (1 + al * A, -2 * cw, 1 - al * A)
            a = (1 + al / A, -2 * cw, 1 - al / A)
        self.b = [x / a[0] for x in b]
        self.a = [a[1] / a[0], a[2] / a[0]]

    def run(self, xs):
        b0, b1, b2 = self.b
        a1, a2 = self.a
        x1 = x2 = y1 = y2 = 0.0
        out = [0.0] * len(xs)
        for i, x in enumerate(xs):
            y = b0 * x + b1 * x1 + b2 * x2 - a1 * y1 - a2 * y2
            x2, x1, y2, y1 = x1, x, y1, y
            out[i] = y
        return out


def _crowd(n, rate, rnd):
    """A crowd far around: noise in the voices' band, its level swelling and falling, a few cheers -> RMS 1."""
    noise = [rnd.gauss(0.0, 1.0) for _i in range(n)]
    murmur = Biquad('lp', 2200.0, rate).run(Biquad('hp', 200.0, rate).run(noise))
    cheers = [rnd.uniform(0, n / rate) for _k in range(max(1, int(n / rate / 4)))]
    p1, p2 = rnd.uniform(0, 6), rnd.uniform(0, 6)
    for i in range(n):
        t = i / rate
        env = 0.6 + 0.25 * math.sin(2 * math.pi * 0.23 * t + p1) + 0.15 * math.sin(2 * math.pi * 0.61 * t + p2)
        for at in cheers:
            d = (t - at) / 0.35
            if -3 < d < 3:
                env += 0.9 * math.exp(-d * d)
        murmur[i] *= env
    rms = math.sqrt(sum(x * x for x in murmur) / max(1, n)) or 1.0
    return [x / rms for x in murmur]


def stage_mic(data, seed=7):
    try:
        with wave.open(io.BytesIO(data)) as w:
            rate, ch, width = w.getframerate(), w.getnchannels(), w.getsampwidth()
            raw = w.readframes(w.getnframes())
    except (wave.Error, EOFError):
        return data
    if width != 2 or ch != 1 or not raw:
        return data
    pcm = array.array('h')
    pcm.frombytes(raw)
    voice = [x / 32768.0 for x in pcm]
    rms = math.sqrt(sum(x * x for x in voice) / len(voice)) or 1e-4
    rnd = random.Random(seed)
    v = [0.0] * int(LEAD_S * rate) + voice + [0.0] * int(TAIL_S * rate)
    # the mic: the voice's band, its presence up, pushed into a little grit
    v = Biquad('lp', 4200.0, rate).run(Biquad('hp', 260.0, rate).run(v))
    v = Biquad('peak', 2400.0, rate, q=1.0, gain_db=5.0).run(v)
    drive = 2.2 / (rms * 6.0)
    v = [math.tanh(x * drive) / drive for x in v]
    crowd = _crowd(len(v), rate, rnd)
    k = 10 ** (CROWD_DB / 20.0) * rms
    n, ramp = len(v), int(0.25 * rate)
    out = [0.0] * n
    for i in range(n):
        f = min(1.0, i / ramp, (n - 1 - i) / ramp) if ramp else 1.0
        out[i] = (v[i] + crowd[i] * k) * f
    peak = max(1e-9, max(abs(x) for x in out))
    g = 0.89 * 32767.0 / peak
    res = array.array('h', (int(x * g) for x in out))
    buf = io.BytesIO()
    with wave.open(buf, 'wb') as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(res.tobytes())
    return buf.getvalue()


def length_ms(data):
    try:
        with wave.open(io.BytesIO(data)) as w:
            return int(w.getnframes() * 1000 / w.getframerate())
    except (wave.Error, EOFError):
        return 0
