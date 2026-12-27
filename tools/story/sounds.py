"""The story's sounds: client/acr_daily/story/sound/*.mp3, made from the raw recordings (their pages: client/acr_daily/story/
CREDITS.txt) and what is made up here: the stings, booms and falls are sums of sines and noise.

    python tools/story/sounds.py <folder: music/*.mp3, bsb/<number>.mp3> <ffmpeg.exe> [name ...]

Needs numpy. A sting begins at its loudest: story.py fires it as a figure goes, not before.
"""
import os
import subprocess
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(os.path.dirname(os.path.dirname(HERE)), 'client', 'acr_daily', 'story', 'sound')
SR = 44100
rng = np.random.default_rng(1993)

# the music: file, from s, for s, how loud (LUFS). Faded at both ends: it goes round
MUSIC = {
    'interview': ('Long_Note_Three', 6, 120, -27), 'cold': ('Aftermath', 4, 130, -25), 'low': ('Ossuary_6_Air', 5, 130, -26),
    'ava': ('I_Knew_a_Guy', 0, 160, -25), 'sun': ('Bittersweet', 0, 130, -25), 'drive1': ('I_Can_Feel_it_Coming', 0, 206, -24),
    'drive2': ('Crypto', 0, 198, -24), 'drive3': ('Constance', 0, 136, -23), 'grief': ('Heartbreaking', 0, 94, -25),
    'tape': ('Colorless_Aura', 0, 150, -26), 'end': ('At_Rest', 0, 200, -24),
}


def read(path, ff, start=0.0, dur=None):
    cmd = [ff, '-v', 'error', '-ss', str(start)] + (['-t', str(dur)] if dur else []) + ['-i', path, '-f', 'f32le', '-ac', '2', '-ar', str(SR), '-']
    raw = subprocess.run(cmd, stdout=subprocess.PIPE, check=True).stdout
    return np.frombuffer(raw, dtype='<f4').reshape(-1, 2).astype(np.float64)


def T(s):
    return np.arange(int(s * SR)) / SR


def two(x):
    return np.stack([x, x], 1) if x.ndim == 1 else x


def mix(*parts):
    """(sound, at s, how loud) each, one over the other."""
    n = max(int(at * SR) + len(x) for x, at, _g in parts)
    out = np.zeros((n, 2))
    for x, at, g in parts:
        i = int(at * SR)
        out[i:i + len(x)] += two(x) * g
    return out


def fade(x, a=0.005, b=0.05):
    x = two(x).copy()
    n, m = max(1, int(a * SR)), max(1, int(b * SR))
    x[:n] *= np.linspace(0, 1, n)[:, None]
    x[-m:] *= np.linspace(1, 0, m)[:, None]
    return x


def level(x, peak=0.8):
    return x * (peak / max(1e-9, np.abs(x).max()))


def speed(x, k):
    """Played k times as fast (its pitch with it)."""
    x = two(x)
    at = np.arange(0, len(x) - 1, k)
    return np.stack([np.interp(at, np.arange(len(x)), x[:, c]) for c in (0, 1)], 1)


def band(x, lo=None, hi=None):
    """Only what is between two pitches (Hz)."""
    x = two(x)
    f = np.fft.rfftfreq(len(x), 1 / SR)
    g = np.ones(len(f))
    if lo:
        g *= 1 / (1 + (lo / np.maximum(f, 1e-3)) ** 4)
    if hi:
        g *= 1 / (1 + (f / hi) ** 4)
    return np.fft.irfft(np.fft.rfft(x, axis=0) * g[:, None], n=len(x), axis=0)


def hall(x, s=2.2, wet=0.35, dark=3500):
    """A big empty room round it."""
    x = two(x)
    n = int(s * SR)
    tail = rng.normal(size=(n, 2)) * np.exp(-6.0 * np.arange(n) / n)[:, None]
    tail = band(tail, 90, dark)
    tail /= np.sqrt((tail ** 2).sum(0))
    m = len(x) + n
    y = np.fft.irfft(np.fft.rfft(x, m, axis=0) * np.fft.rfft(tail, m, axis=0), m, axis=0)
    out = np.zeros((m, 2))
    out[:len(x)] = x * (1 - wet)
    return out + y * wet


def boom(f=46.0, s=2.4, fall=0.6):
    """Low, felt more than heard, falling."""
    t = T(s)
    ph = 2 * np.pi * np.cumsum(f * (fall + (1 - fall) * np.exp(-t * 5))) / SR
    return np.tanh(np.sin(ph) * 1.8) * np.exp(-t * 2.1)


def cluster(notes, s, bright=9, shake=6.0, decay=1.6):
    """Strings, too many and too close together, all at once."""
    t = T(s)
    out = np.zeros((len(t), 2))
    for f in notes:
        for side in (0, 1):
            for d in (-0.35, 0.0, 0.42):
                g = f * 2 ** (d / 12 / 3) * (1 + 0.006 * np.sin(2 * np.pi * (shake + rng.uniform(-1, 1)) * t + rng.uniform(0, 6)))
                ph = 2 * np.pi * np.cumsum(g) / SR + rng.uniform(0, 6)
                for h in range(1, bright + 1):
                    if f * h < 15000:
                        out[:, side] += np.sin(h * ph) / h ** 1.15
    return out * np.exp(-t * decay)[:, None]


def hiss(s, lo, hi, decay=0.0):
    t = T(s)
    return band(rng.normal(size=(len(t), 2)), lo, hi) * np.exp(-t * decay)[:, None]


def effects(raw):
    """name -> (sound, its peak)."""
    def r(n, start=0.0, dur=None):
        return raw(n, start, dur)

    def loudest(x, before=0.01, s=1.0):
        """From just before its loudest moment."""
        env = np.abs(x).max(1)
        i = max(0, int(np.argmax(env > 0.55 * env.max())) - int(before * SR))
        return x[i:i + int(s * SR)]
    out = {}
    # the four stings: a wrong chord, all at once, over a fall into nothing
    out['sting1'] = mix((level(cluster((932, 988, 1047, 1109, 1480), 2.4, 7, 7.0, 1.9)), 0, 0.75), (level(boom(52, 2.6)), 0, 0.9),
                        (level(hiss(0.5, 1500, 9000, 12)), 0, 0.5))
    out['sting2'] = mix((level(cluster((622, 659, 698, 1319, 1397), 2.8, 9, 8.5, 1.5)), 0, 0.8), (level(boom(41, 3.0, 0.45)), 0, 1.0),
                        (level(speed(loudest(r(2371), s=3.0), 0.55)), 0, 0.55))
    out['sting3'] = mix((level(cluster((220, 233, 311, 330), 3.0, 12, 5.0, 1.3)), 0, 0.8), (level(boom(36, 3.4, 0.5)), 0, 1.0),
                        (level(speed(loudest(r(1159), s=3.0), 0.6)), 0, 0.6))
    out['sting4'] = mix((level(cluster((1568, 1661, 1760, 1865, 2093), 1.9, 4, 9.0, 2.2)), 0, 0.7), (level(boom(48, 2.2)), 0, 1.0),
                        (level(loudest(r(1778), s=2.0)), 0, 0.7))
    # somebody screaming: a voice taken down to a grown woman's, a man's, in a big cold place
    woman = speed(loudest(r(1663), 0.02, 2.2), 0.74)
    out['scream'] = mix((level(hall(np.tanh(level(woman) * 1.9), 2.6, 0.3)), 0, 1.0), (level(boom(44, 2.6)), 0, 0.7),
                        (level(cluster((1047, 1109, 1175), 1.6, 5, 9, 2.6)), 0, 0.35))
    man = speed(loudest(r(1679), 0.02, 2.4), 0.6)
    out['scream93'] = level(band(hall(np.tanh(level(man) * 1.5), 2.0, 0.45, 2200), 160, 2300))
    out['crash'] = mix((level(loudest(r(2371), s=1.2)), 0, 0.5), (level(boom(58, 2.2, 0.4)), 0.75, 1.0), (level(loudest(r(1778), s=3.0)), 0.75, 0.9),
                       (level(loudest(r(148), s=1.6)), 0.8, 0.8), (level(speed(loudest(r(1776), s=3.0), 0.7)), 1.35, 0.8),
                       (level(boom(50, 1.6)), 1.4, 0.8), (level(loudest(r(387), s=1.6)), 1.9, 0.5), (level(speed(loudest(r(1776), s=3.0), 0.55)), 2.3, 0.4))
    # the co-driver's side of the car
    out['whisper'] = level(hall(band(r(3255, 1.0, 4.2), 500, 9000), 1.6, 0.45, 6000))
    out['breath'] = level(band(r(2195, 2.0, 6.5), 150, 7000))
    knock = loudest(r(95), 0.006, 0.42)
    out['knock1'] = mix((level(knock), 0, 1.0), (level(boom(70, 0.7, 0.5)), 0, 0.8))
    out['knock3'] = mix((level(knock), 0, 0.8), (level(knock), 0.48, 0.9), (level(knock), 0.93, 1.0))
    out['heart'] = level(band(r(1929, 1.0, 6.0), 28, 700))
    t = T(1.9)
    fall = np.sin(2 * np.pi * np.cumsum(300 * np.exp(-t * 2.3) + 22) / SR) * np.exp(-t * 1.5)
    out['powerdown'] = mix((level(loudest(r(3061), s=0.5)), 0, 1.0), (level(fall), 0.03, 0.55), (level(hiss(1.2, 200, 2500, 4)), 0.03, 0.2))
    out['pedal'] = mix((level(loudest(r(3104), s=0.6)), 0, 0.7), (level(boom(80, 0.35, 0.6)), 0.06, 0.7), (level(loudest(r(1490), s=0.9)), 0.1, 0.35))
    # what is round it
    out['pass'] = level(speed(r(2987, 3.0, 11.0), 1.75))
    out['glass'] = level(loudest(r(771), s=3.0))
    out['phone'] = level(r(22, 0.0, 3.2))
    out['static'] = level(band(r(313, 0.0, 2.2), 300, 5000))
    out['hazard'] = level(r(1021, 0.5, 6.0))
    out['cardoor'] = level(hall(loudest(r(1526), 0.05, 1.8), 1.3, 0.14, 2500))
    out['rain'] = level(r(1295, 5.0, 14.0))
    out['cassette'] = level(loudest(r(565), 0.05, 3.2))
    return out


PEAK = {'sting1': 0.86, 'sting2': 0.9, 'sting3': 0.9, 'sting4': 0.86, 'scream': 0.88, 'crash': 0.92, 'scream93': 0.6, 'whisper': 0.62, 'breath': 0.4,
        'knock1': 0.8, 'knock3': 0.6, 'heart': 0.75, 'powerdown': 0.7, 'pedal': 0.6, 'pass': 0.45, 'glass': 0.6, 'phone': 0.4, 'static': 0.4,
        'hazard': 0.35, 'cardoor': 0.5, 'rain': 0.35, 'cassette': 0.5}


def write(name, x, ff, rate):
    x = np.clip(x, -1, 1)
    p = os.path.join(OUT, name + '.mp3')
    subprocess.run([ff, '-v', 'error', '-y', '-f', 'f32le', '-ac', '2', '-ar', str(SR), '-i', '-', '-map_metadata', '-1', '-c:a', 'libmp3lame',
                    '-b:a', rate, '-joint_stereo', '1', p], input=x.astype('<f4').tobytes(), check=True)
    return os.path.getsize(p)


def main(folder, ff, only=()):
    os.makedirs(OUT, exist_ok=True)
    total = 0
    if not only or set(only) - set(MUSIC):
        held = {}

        def raw(n, start=0.0, dur=None):
            if n not in held:
                held[n] = read(os.path.join(folder, 'bsb', '%04d.mp3' % n), ff)
            x = held[n]
            return x[int(start * SR):int((start + dur) * SR) if dur else None]
        for name, x in effects(raw).items():
            if not only or name in only:
                total += write(name, level(fade(x, 0.0007, 0.12), PEAK[name]), ff, '112k')
    for name, (f, start, dur, lufs) in MUSIC.items():
        if only and name not in only:
            continue
        p = os.path.join(OUT, name + '.mp3')
        af = 'afade=t=in:d=1.2,afade=t=out:st=%s:d=2.5,loudnorm=I=%s:TP=-3:LRA=9' % (dur - 2.5, lufs)
        subprocess.run([ff, '-v', 'error', '-y', '-ss', str(start), '-t', str(dur), '-i', os.path.join(folder, 'music', f + '.mp3'), '-af', af,
                        '-map_metadata', '-1', '-vn', '-ar', str(SR), '-ac', '2', '-c:a', 'libmp3lame', '-b:a', '72k', '-joint_stereo', '1', p], check=True)
        total += os.path.getsize(p)
    print('%.1f MB' % (total / 1e6))


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2], sys.argv[3:])
