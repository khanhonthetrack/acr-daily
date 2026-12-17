"""The STORE's sounds, made here from noise and sines (nobody's recordings): client/acr_daily/careerart/packs/sounds/*.wav.
From the repository's root: python tools/career_art/sounds.py"""
import math
import os
import random
import struct
import wave

RATE = 22050
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'client', 'acr_daily', 'careerart', 'packs', 'sounds')
R = random.Random(7)


def blank(s):
    return [0.0] * int(s * RATE)


def put(buf, at, snd, g=1.0):
    i0 = int(at * RATE)
    for i, v in enumerate(snd):
        if 0 <= i0 + i < len(buf):
            buf[i0 + i] += v * g


def noise(s, lo, hi, env, sweep=None):
    """Noise through a band (two one-pole filters), its top moving from hi to sweep."""
    n, a, b, out = int(s * RATE), 0.0, 0.0, []
    for i in range(n):
        u = i / n
        h = hi + ((sweep or hi) - hi) * u
        k1, k2 = 1 - math.exp(-2 * math.pi * h / RATE), 1 - math.exp(-2 * math.pi * lo / RATE)
        a += k1 * (R.uniform(-1, 1) - a)
        b += k2 * (a - b)
        out.append((a - b) * env(u))
    return out


def tone(s, f0, f1, env, harm=((1, 1.0),)):
    n, ph, out = int(s * RATE), 0.0, []
    for i in range(n):
        u = i / n
        ph += 2 * math.pi * (f0 + (f1 - f0) * u) / RATE
        out.append(sum(g * math.sin(ph * h) for h, g in harm) * env(u))
    return out


def dec(p):
    return lambda u: (1 - u) ** p


def swell(p):
    return lambda u: u ** p


def hump(u):
    return math.sin(math.pi * u)


def thud(g=1.0):
    b = blank(0.5)
    put(b, 0, tone(0.5, 120, 38, dec(3)), 0.9 * g)
    put(b, 0, noise(0.12, 80, 2500, dec(4)), 0.8 * g)
    return b


def bell(f, s=1.4, g=0.2):
    return [v * g for v in tone(s, f, f, dec(3), ((1, 1.0), (2.01, 0.5), (3.02, 0.28), (4.1, 0.12)))]


def whoosh(s=0.35):
    return noise(s, 300, 900, hump, 5200)


def crackle(s, n):
    """Foil: many tiny sharp ticks."""
    b = blank(s)
    for _ in range(n):
        put(b, R.uniform(0, s * 0.95), noise(R.uniform(0.004, 0.016), 1800, 9000, dec(2)), R.uniform(0.3, 1.0))
    return b


def rip(s=0.42):
    b = noise(s, 900, 5200, lambda u: (0.35 + 0.65 * u) * (1 if u < 0.93 else (1 - u) / 0.07), 9500)
    saw = [v * (0.55 + 0.45 * ((i * 74 / RATE) % 1.0)) for i, v in enumerate(b)]      # (tooth by tooth)
    put(saw, 0, crackle(s, 90), 0.9)
    return saw


def save(name, b, peak=0.8):
    m = max(abs(v) for v in b) or 1
    b = [math.tanh(1.5 * v / m) / math.tanh(1.5) * peak for v in b]
    k = int(0.02 * RATE)
    for i in range(k):
        b[-1 - i] *= i / k
    os.makedirs(OUT, exist_ok=True)
    with wave.open(os.path.join(OUT, name + '.wav'), 'wb') as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(b''.join(struct.pack('<h', int(v * 32767)) for v in b))
    print(name, os.path.getsize(os.path.join(OUT, name + '.wav')))


if __name__ == '__main__':
    d = blank(1.1)                                       # the pack landing (0.38 s in), its bounce
    put(d, 0.02, whoosh(0.36), 0.5)
    put(d, 0.38, thud())
    put(d, 0.38, crackle(0.25, 30), 0.4)
    put(d, 0.62, thud(0.5), 0.6)
    save('drop', d, 0.6)
    chords = {'bronze': (523, 659), 'silver': (587, 740, 880), 'gold': (659, 831, 988, 1319)}
    for pack, notes in chords.items():                   # torn (0.1-0.5), the light, the cards up (0.95..), flying out (2.0..)
        o = blank(3.0)
        put(o, 0.0, crackle(0.2, 26), 0.5)
        put(o, 0.12, rip(), 1.0)
        put(o, 0.5, thud(), 0.9)
        put(o, 0.48, noise(1.3, 500, 2500, hump, 7000), 0.35)
        for i, f in enumerate(notes):
            put(o, 0.52 + i * 0.07, bell(f, 2.0), 1.0)
        for i in range(len(notes) + 1):
            put(o, 0.62 + i * 0.07, whoosh(0.22), 0.4)
            put(o, 1.75 + i * 0.07, whoosh(0.26), 0.5)
        put(o, 1.5, noise(0.4, 100, 900, dec(1.5), 300), 0.4)
        save('open-' + pack, o, 0.75)
    t = blank(0.5)
    put(t, 0, whoosh(0.2), 0.8)
    put(t, 0.13, noise(0.05, 600, 6000, dec(3)), 1.0)
    put(t, 0.16, bell(880, 0.3), 0.6)
    save('turn', t, 0.5)
    e = blank(1.7)
    put(e, 0, whoosh(0.24), 0.8)
    put(e, 0.16, thud(0.8), 0.8)
    for i, f in enumerate((659, 988, 1319, 1976)):
        put(e, 0.16 + i * 0.06, bell(f, 1.4), 1.1)
    save('epic', e, 0.65)
    w = blank(4.6)                                       # the walk-out: three hits (0.25, 1.05, 1.85), the car in (2.1-2.6), its card (3.1)
    put(w, 0, tone(2.0, 55, 110, swell(1.3), ((1, 1.0), (2, 0.6), (3, 0.3))), 0.35)
    put(w, 0.0, noise(1.9, 200, 500, swell(2), 6000), 0.4)
    for at, g in ((0.27, 0.8), (1.07, 0.9), (1.87, 1.3)):
        put(w, at, thud(g))
        put(w, at, noise(0.5, 2500, 9000, dec(4)), 0.4)
    rev = tone(0.9, 95, 250, hump, ((1, 1.0), (1.5, 0.5), (2, 0.8), (3, 0.6), (4, 0.4), (6, 0.25)))     # (an engine by)
    put(w, 2.02, rev, 0.32)
    put(w, 2.05, whoosh(0.6), 0.9)
    for i, f in enumerate((523, 659, 784, 1047)):
        put(w, 2.1 + i * 0.05, bell(f, 2.2), 0.9)
    put(w, 3.1, whoosh(0.2), 0.6)
    put(w, 3.3, bell(1319, 1.2), 0.8)
    save('walk', w, 0.8)
