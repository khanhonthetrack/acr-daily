"""The recorded clips made to sit together (the user, 1 Dec 2026, from the TV test's suggestions: "apply suggestions 1 to
9"): (1) the silence the voice leaves at each end trimmed, so a time put together from number clips ("seven", "sixteen",
"point", "eight": commentator.compose) runs as one phrase and the two answer each other without a dead gap; (2) each
voice brought to the same loudness with ONE gain for all its clips (not each clip on its own: a scream stays louder than
a quiet word), so Ava doesn't sound louder than David nor Jimmie quieter than both.

    python tools/commentary/polish.py --measure      each voice's loudness now (a sample of its clips)
    python tools/commentary/polish.py                every clip not done yet (polish.json says which), 8 at a time

record.py runs clip() on each new clip as it records it. Needs ffmpeg."""
import argparse
import json
import os
import random
import re
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
FOLDER = os.path.join(HERE, 'recorded', 'en')          # (record.out_folder)
DONE = os.path.join(HERE, 'polish.json')        # {file: voice}: clips done (a clip is never done twice)
TARGET_LUFS = {'lead': -19.0, 'colour': -19.0, 'reporter': -20.0}   # (the reporter a touch under: he's on the stage)
# each voice's gain (dB) to reach its target, measured once over a sample of its clips (--measure); fixed after that, so
# clips recorded later get the same
GAIN_DB = {'lead': 0.0, 'colour': 0.0, 'reporter': 0.0}
GAIN_FILE = os.path.join(HERE, 'polish_gain.json')


def set_lang(lang):
    """Every language's clips polished the same (the user, 5 Dec 2026: the other languages "kinda slow": their clips
    kept the voice's silence at each end, 0.2 s in Polish). English keeps its old files' names."""
    global FOLDER, DONE, GAIN_FILE, LANG
    LANG = lang
    tail = '' if lang == 'en' else '_' + lang
    FOLDER = os.path.join(HERE, 'recorded', lang)
    DONE = os.path.join(HERE, 'polish%s.json' % tail)
    GAIN_FILE = os.path.join(HERE, 'polish_gain%s.json' % tail)
KEEP_S = 0.04                                   # silence left at each end (a word cut off sounds worse than a gap)
TRIM = ('silenceremove=start_periods=1:start_threshold=-48dB:start_silence=%.2f,areverse,'
        'silenceremove=start_periods=1:start_threshold=-48dB:start_silence=%.2f,areverse' % (KEEP_S, KEEP_S + 0.03))


# each language's pace: (tempo, semitones up). The user, 6 Dec 2026: "THEY ARE COMMENTATING RALLY, NOT GOING TO SLEEP":
# these banks' voices sped up 12 % and lifted half a semitone after recording (free; Polish and Hungarian were
# re-recorded faster instead). Clips recorded later get the same in clip(); --pace does the ones made before.
PACE = {l: (1.12, 0.5) for l in ('de', 'fr', 'it', 'es', 'pt', 'ja', 'zh')}
LANG = 'en'


def pace_filter(lang=None):
    """The ffmpeg filter for a language's pace, or None."""
    p = PACE.get(lang or LANG)
    if not p:
        return None
    tempo, semis = p
    r = 2 ** (semis / 12.0)                     # (pitch up by playing faster, then the tempo set back to `tempo`)
    return 'asetrate=%d,aresample=24000,atempo=%.4f' % (round(24000 * r), tempo / r)


def gains():
    try:
        with open(GAIN_FILE, encoding='utf-8') as f:
            return dict(GAIN_DB, **json.load(f))
    except (OSError, ValueError):
        return dict(GAIN_DB)


def loudness(path):
    """Integrated loudness (LUFS) of a file, or None."""
    r = subprocess.run(['ffmpeg', '-hide_banner', '-nostats', '-i', path, '-af', 'ebur128', '-f', 'null', '-'],
                       capture_output=True, text=True, errors='replace')
    m = re.findall(r'I:\s+(-?\d+(?:\.\d+)?) LUFS', r.stderr)
    return float(m[-1]) if m else None


def clip(path, voice, gain_db=None):
    """One clip trimmed and its voice's gain applied, in place (re-encoded as record.py's: 24 kHz mono 48 kbit/s)."""
    g = gains().get(voice, 0.0) if gain_db is None else gain_db
    af = TRIM + (',volume=%.2fdB,alimiter=limit=0.95:level=false' % g if abs(g) > 0.05 else '')
    if pace_filter():
        af += ',' + pace_filter()
    tmp = path + '.p.mp3'
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', path, '-af', af, '-ar', '24000', '-ac', '1', '-b:a', '48k',
                    tmp], check=True)
    if os.path.getsize(tmp) < 400:              # (all of it trimmed away: a clip of silence? keep the original)
        os.remove(tmp)
        return False
    os.replace(tmp, path)
    return True


def voices_of_bank():
    """{file: voice} for every clip of the bank (its lines, their number pieces, the drivers' names)."""
    with open(os.path.join(FOLDER, 'bank.json'), encoding='utf-8') as f:
        bank = json.load(f)
    out = {}
    for x in bank.get('lines') or ():
        v = x.get('v') or 'lead'
        out[x['f']] = v
        for p in x.get('parts') or ():
            if 'f' in p:
                out[p['f']] = v
    for d in (bank.get('names') or {}).values():
        for xs in d['lines'].values():
            for x in (xs if isinstance(xs, list) else [xs]):
                out[x['f']] = x.get('v') or 'lead'
    return out


def load_done():
    try:
        with open(DONE, encoding='utf-8') as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def pace_old(files, workers):
    """PACE on the clips recorded before it, once each: pace_<lang>.json keeps the time of the first run (clips newer
    than that were made with it) and the clips done. The chats said at once (mix-*) are deleted: record.py --bank-only
    makes them again from the new clips, and measures every clip's length again."""
    af = pace_filter()
    if not af:
        sys.exit('no pace for %s' % LANG)
    path = os.path.join(HERE, 'pace_%s.json' % LANG)
    try:
        with open(path, encoding='utf-8') as f:
            st = json.load(f)
    except (OSError, ValueError):
        st = {'cutoff': time.time(), 'pace': PACE[LANG], 'done': []}
    done = set(st['done'])
    todo = [f for f in files if f not in done and os.path.exists(os.path.join(FOLDER, f))
            and os.path.getmtime(os.path.join(FOLDER, f)) < st['cutoff']]
    print('%s: %d clips, %d to pace' % (LANG, len(files), len(todo)), flush=True)

    def one(f):
        p = os.path.join(FOLDER, f)
        tmp = p + '.t.mp3'
        try:
            subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', p, '-af', af, '-ar', '24000', '-ac', '1', '-b:a', '48k',
                            tmp], check=True)
        except subprocess.CalledProcessError:
            return None
        os.replace(tmp, p)
        return f

    n = 0
    with ThreadPoolExecutor(max_workers=workers) as pool:
        for r in pool.map(one, todo):
            if r:
                done.add(r)
                n += 1
                if n % 2000 == 0:
                    print('  %d / %d' % (n, len(todo)), flush=True)
    st['done'] = sorted(done)
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(st, f, separators=(',', ':'))
    gone = 0
    for f in os.listdir(FOLDER):
        if f.startswith('mix-') and f.endswith('.mp3'):
            os.remove(os.path.join(FOLDER, f))
            gone += 1
    print('paced %d; %d mixed chats to make again (record.py --bank-only)' % (n, gone))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--measure', action='store_true')
    ap.add_argument('--workers', type=int, default=8)
    ap.add_argument('--lang', default='en')
    ap.add_argument('--pace', action='store_true', help="the language's pace on the clips made before it (once)")
    a = ap.parse_args()
    set_lang(a.lang)
    files = voices_of_bank()
    if a.measure:
        rnd = random.Random(1)
        measured = {}
        for voice in TARGET_LUFS:
            mine = [f for f, v in files.items() if v == voice and not f.startswith(('nl_', 'nc_'))]
            if not mine:
                continue
            sample = rnd.sample(mine, min(120, len(mine)))
            with ThreadPoolExecutor(max_workers=a.workers) as pool:
                vals = [v for v in pool.map(lambda f: loudness(os.path.join(FOLDER, f)), sample) if v is not None]
            vals.sort()
            med = vals[len(vals) // 2]
            measured[voice] = round(TARGET_LUFS[voice] - med, 2)
            print('%-8s %d clips: median %.1f LUFS -> gain %+.1f dB' % (voice, len(vals), med, measured[voice]))
        with open(GAIN_FILE, 'w', encoding='utf-8') as f:
            json.dump(measured, f, indent=1)
        return
    if a.pace:
        return pace_old(files, a.workers)
    done = load_done()
    todo = [(f, v) for f, v in files.items() if f not in done and os.path.exists(os.path.join(FOLDER, f))]
    print('%d clips, %d to do' % (len(files), len(todo)), flush=True)
    g = gains()
    n = [0]

    def one(item):
        f, v = item
        try:
            clip(os.path.join(FOLDER, f), v, g.get(v, 0.0))
        except subprocess.CalledProcessError:
            return None
        n[0] += 1
        if n[0] % 1000 == 0:
            print('  %d / %d' % (n[0], len(todo)), flush=True)
        return f, v

    with ThreadPoolExecutor(max_workers=a.workers) as pool:
        for r in pool.map(one, todo):
            if r:
                done[r[0]] = r[1]
    with open(DONE, 'w', encoding='utf-8') as fh:
        json.dump(done, fh, separators=(',', ':'))
    print('done: %d clips' % len(done))


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    main()
