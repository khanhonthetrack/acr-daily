"""ACR Remixer (github.com/vale981/acr-remixer, GPL-3.0-or-later, by hiro98 and its contributors), for WIDOWMAKER
(hardcore.py): it makes a stage nobody has driven by cutting one of the game's stages into pieces and joining them in a
new order, on this PC from this PC's own game files (nothing of the game's comes from or goes anywhere).

ACR DAILY runs it as a program of its own (its command line: `build`, `install`, `uninstall`), never as part of the
app. Which one (backend()):
  1. ACR_DAILY_REMIXER: a command line of one's own (development: 'python -m stagegen.cli', with PYTHONPATH at its
     source);
  2. else the release the day asks for (VERSIONS: its address and SHA-256 as GitHub publishes them), downloaded once
     into the app's folder, checked, and its backend taken out of it (the window carries it whole: unpack_backend).

The day's stage is three numbers (level, seed, length) and the remixer's version: the same make the same stage, with
the same name in the game (hardcore.js stageNames): SG<seed>L<length><stage>. Made into the app's folder (remix\\),
then put into the game's Paks\\~mods (the remixer's install: its files and its shared menu tables), with the game
closed: the game reads its mods as it starts. ACR DAILY's stage list for all sets (stagelist.py) is made again after,
so the stage shows with every other set's.

The route for the app's judge (route()): the remixer's layout (layout.json: the stage's centre line every 10 m, before
it is moved off the original map) moved by the build's offset ("placed at offset (x, y, z) m"): the game's x and z are
the remixer's x and y (checked in the game 2 Dec 2026: the car on the start line 2 m from it). It starts some 100 m
before the start line (where the car is put): the judge anchors it at the start line (Judge, ch 'anchorStart').
"""
import glob
import hashlib
import json
import os
import re
import shlex
import shutil
import struct
import subprocess
import sys
import time

from . import settings

# The releases the app can fetch (GitHub's own SHA-256 of each asset). A day asks for one by version (hardcore.js
# HC.remixer); a version not here can only be made with a backend already on the PC.
VERSIONS = {
    '0.4.3': {'url': 'https://github.com/vale981/acr-remixer/releases/download/v0.4.3/acr-remixer.exe',
              'size': 57019904, 'sha256': '9ee809c4856ff2ad91e954e271dedbcc1432e0cf19f826fc5441317cab0ace15'},
}
CREDIT = 'ACR Remixer by hiro98 (vale981) and contributors, GPL-3.0-or-later: github.com/vale981/acr-remixer'
SETTING = 'remix'                         # settings: {'installed': [stage names this app put in the game], 'offsets': {}}
OFFSET_RE = re.compile(r'placed at offset \(([-\d.]+), ([-\d.]+), ([-\d.]+)\) m')
PROGRESS_RE = re.compile(r'^@progress ([\d.]+) (.*)$')
NO_WINDOW = 0x08000000 if os.name == 'nt' else 0


class RemixError(Exception):
    """kind: 'backend' (no remixer here), 'build' (it failed: its last words), 'game' (the game is running)."""

    def __init__(self, kind, detail=''):
        super().__init__(detail or kind)
        self.kind, self.detail = kind, detail


def work_dir():
    return os.path.join(settings.DIR, 'remix')


def paks(game):
    return os.path.join(game, 'acr', 'Content', 'Paks')


def mods(game):
    return os.path.join(paks(game), '~mods')


def container(name):
    """The stage's container in ~mods, without its extension."""
    return 'pakchunk99-%s_Stagegen_9_P' % name


def installed(game, name):
    """Is the stage `name` (SG418302L6000Elatia) in the game?"""
    return bool(game) and os.path.isfile(os.path.join(mods(game), container(name) + '.utoc'))


def installed_at(name):
    """When this app put the stage into the game (unix seconds), or None."""
    _s, st = _state()
    return (st.get('at') or {}).get(name)


def built(name):
    """The stage's build in the app's folder (its layout and offset kept), or None."""
    d = os.path.join(work_dir(), name)
    return d if os.path.isfile(os.path.join(d, 'layout.json')) and os.path.isfile(os.path.join(d, 'offset.json')) else None


# ---------------------------------------------------------------------- the program

def backend(version=None):
    """The remixer's command line (a list), or None: ACR_DAILY_REMIXER, else the app's own copy of `version` (never the
    remixer window's own copy on the PC: its version can't be told, and another version makes another stage of the
    same numbers)."""
    own = os.environ.get('ACR_DAILY_REMIXER')
    if own:
        return shlex.split(own, posix=False)
    if version:
        exe = os.path.join(work_dir(), 'bin', version, 'stagegen-backend.exe')
        if os.path.isfile(exe):
            return [exe]
    return None


def unpack_backend(data):
    """The backend program carried whole inside the remixer's window (acr-remixer.exe embeds its PyInstaller one-file
    build: a Windows program followed by its archive, whose last bytes say how long it is). -> its bytes. Raises
    RemixError('backend')."""
    magic = b'MEI\x0c\x0b\x0a\x0b\x0e'
    at = data.rfind(magic)
    if at < 0 or at + 88 > len(data):
        raise RemixError('backend', "the remixer's program isn't inside it")
    _m, length, _toc, _toc_len, _pyver, _lib = struct.unpack('!8sIIii64s', data[at:at + 88])
    end = at + 88
    start = end - length
    if start <= 0:
        raise RemixError('backend', "the remixer's program doesn't look as expected")
    # the program before the archive: the last Windows program header whose sections end where the archive starts
    k = start
    while True:
        k = data.rfind(b'MZ', 0, k)
        if k < 0:
            raise RemixError('backend', "the remixer's program has no start")
        try:
            pe = k + struct.unpack_from('<I', data, k + 0x3c)[0]
            if data[pe:pe + 4] == b'PE\0\0':
                n, opt = struct.unpack_from('<H', data, pe + 6)[0], struct.unpack_from('<H', data, pe + 20)[0]
                sec = pe + 24 + opt
                raw_end = max(sum(struct.unpack_from('<II', data, sec + 40 * i + 16)) for i in range(n))
                if raw_end == start - k:
                    return data[k:end]
        except struct.error:
            pass


def fetch(version, progress=None):
    """The remixer `version` (VERSIONS) downloaded, checked and its backend taken out into the app's folder. -> its
    command line. Raises RemixError('backend')."""
    have = backend(version)
    if have:
        return have
    v = VERSIONS.get(version)
    if not v:
        raise RemixError('backend', 'ACR Remixer %s is not one this app knows: update ACR DAILY' % version)
    import urllib.request
    req = urllib.request.Request(v['url'], headers={'User-Agent': 'ACR-Daily'})
    h, got, parts = hashlib.sha256(), 0, []
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            while True:
                b = r.read(1 << 20)
                if not b:
                    break
                h.update(b)
                parts.append(b)
                got += len(b)
                if progress:
                    progress(min(1.0, got / v['size']), 'downloading ACR Remixer %s' % version)
    except OSError as e:
        raise RemixError('backend', "ACR Remixer couldn't be downloaded: %s" % e) from None
    if got != v['size'] or h.hexdigest() != v['sha256']:
        raise RemixError('backend', 'the ACR Remixer download is not the published one (size or SHA-256)')
    exe = unpack_backend(b''.join(parts))
    d = os.path.join(work_dir(), 'bin', version)
    os.makedirs(d, exist_ok=True)
    tmp = os.path.join(d, 'stagegen-backend.tmp')
    with open(tmp, 'wb') as f:
        f.write(exe)
    os.replace(tmp, os.path.join(d, 'stagegen-backend.exe'))
    return [os.path.join(d, 'stagegen-backend.exe')]


def _run(cmd, args, progress=None, timeout=1800):
    """The remixer with these arguments; its progress lines to progress(fraction, what). -> its output. Raises
    RemixError('build') with its last lines when it fails."""
    env = dict(os.environ, PYTHONIOENCODING='utf-8', PYTHONUTF8='1')
    p = subprocess.Popen(list(cmd) + list(args), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                         stderr=subprocess.STDOUT, creationflags=NO_WINDOW, env=env)
    out = []
    try:
        for raw in p.stdout:
            line = raw.decode('utf-8', 'replace').rstrip()
            m = PROGRESS_RE.match(line)
            if m:
                if progress:
                    try:
                        progress(float(m.group(1)), m.group(2))
                    except ValueError:
                        pass
                continue
            out.append(line)
        p.wait(timeout=timeout)
    except subprocess.TimeoutExpired:
        p.kill()
        raise RemixError('build', 'ACR Remixer took too long') from None
    if p.returncode != 0:
        tail = [x for x in out if x.strip()][-3:]
        raise RemixError('build', ' / '.join(tail) or 'ACR Remixer stopped (%d)' % p.returncode)
    return out


# ---------------------------------------------------------------------- the stage

def build(remix, game, cmd, progress=None):
    """Make the day's stage (remix: {level, seed, length, name}) in the app's folder (the game may run: only its files
    are read). -> the build's folder. Raises RemixError."""
    name = remix['name']
    if built(name):
        return built(name)
    out = os.path.join(work_dir(), 'out')
    shutil.rmtree(out, ignore_errors=True)
    os.makedirs(out, exist_ok=True)
    lines = _run(cmd, ['build', '--level', remix['level'], '--length', str(int(remix['length'])), '--seed',
                       str(int(remix['seed'])), '--paks', paks(game), '--out', out], progress)
    off = next((OFFSET_RE.search(x) for x in lines if OFFSET_RE.search(x)), None)
    made = [d for d in glob.glob(os.path.join(out, '*')) if glob.glob(os.path.join(d, container(name) + '.utoc'))]
    if not made or off is None:
        raise RemixError('build', 'ACR Remixer made no stage %s' % name)
    dst = os.path.join(work_dir(), name)
    shutil.rmtree(dst, ignore_errors=True)
    shutil.move(made[0], dst)
    with open(os.path.join(dst, 'offset.json'), 'w', encoding='utf-8') as f:
        json.dump({'offset': [float(off.group(i)) for i in (1, 2, 3)], 'log': lines[-60:]}, f)
    shutil.rmtree(out, ignore_errors=True)
    return dst


def display(name):
    """The stage's name in the game's menu ('Elatia · seed 418302 · 6.7 km'), from its build, or None."""
    d = built(name)
    try:
        with open(os.path.join(d, container(name) + '.stagegen.json'), encoding='utf-8') as f:
            return json.load(f).get('display')
    except (OSError, ValueError, TypeError):
        return None


def route(name):
    """The stage's centre line in the game's x, z (the build's layout moved by its offset), every ~10 m: [[x, z]...],
    and its length (m). Raises RemixError('build') without a build."""
    d = built(name)
    if not d:
        raise RemixError('build', 'the stage %s is not made yet' % name)
    with open(os.path.join(d, 'layout.json'), encoding='utf-8') as f:
        lay = json.load(f)
    with open(os.path.join(d, 'offset.json'), encoding='utf-8') as f:
        ox, oy, _oz = json.load(f)['offset']
    pts = [[round(p[0] + ox, 2), round(p[1] + oy, 2)] for p in lay.get('preview') or []]
    if len(pts) < 10:
        raise RemixError('build', 'the stage %s has no route' % name)
    return pts, float(lay.get('length_m') or 0)


def _state():
    s = settings.load()
    st = s.get(SETTING) if isinstance(s.get(SETTING), dict) else {}
    st.setdefault('installed', [])
    return s, st


def install(name, game, cmd, keep=()):
    """The made stage into the game (the game closed), with the remixer's own install; the stages this app put there
    before (an earlier day's) taken out, all but `keep`; then ACR DAILY's one list for every set made again. Raises
    RemixError."""
    from .saveslot import game_running
    if game_running():
        raise RemixError('game', 'close the game first: it reads its mods as it starts')
    d = built(name)
    if not d:
        raise RemixError('build', 'the stage %s is not made yet' % name)
    s, st = _state()
    gone = [x for x in st['installed'] if x != name and x not in keep]
    for old in gone:
        try:
            _run(cmd, ['uninstall', '--stage', old, '--paks', paks(game)])
        except RemixError:
            pass
        shutil.rmtree(os.path.join(work_dir(), old), ignore_errors=True)
    save_guard(gone)
    _run(cmd, ['install', d, '--paks', paks(game)])
    st['installed'] = [x for x in st['installed'] if x == name or x in keep or installed(game, x)]
    if name not in st['installed']:
        st['installed'].append(name)
    # (when: a game started before this runs without it; the files keep their build's times, so they can't say)
    st['at'] = {k: v for k, v in (st.get('at') or {}).items() if k in st['installed']}
    st['at'][name] = time.time()
    s[SETTING] = st
    settings.save(s)
    relist(game)


def remove(game, cmd, name=None):
    """Take this app's remixed stages (or one) out of the game."""
    s, st = _state()
    gone = [x for x in st['installed'] if name is None or x == name]
    for old in gone:
        try:
            _run(cmd, ['uninstall', '--stage', old, '--paks', paks(game)])
        except RemixError:
            pass
        st['installed'].remove(old)
    s[SETTING] = st
    settings.save(s)
    save_guard(gone)
    relist(game)


def save_guard(gone):
    """The save's Rally Weekend (not one in progress) on a remixed stage just taken out: set back to one of the game's
    own (the game's calendar editor crashes on a stage it doesn't have: rallyweekend.calendar_gone)."""
    if not gone:
        return
    from . import rallyweekend, saveslot
    try:
        b = saveslot.read_save()
        if not rallyweekend.has_weekend(b):
            return
        w = rallyweekend.read_weekend(b)
        if not w['in_progress'] and any(st['stage'].startswith(tuple(gone)) for st in w['stages']):
            saveslot.replace(rallyweekend.reset_to_game(b))
    except (saveslot.SaveError, OSError, ValueError, KeyError):
        pass


def relist(game):
    """ACR DAILY's one stage list for every set (stagelist.py), made again for the stages in the game now: our list
    loads over the remixer's tables, so without it a new stage wouldn't show. Quiet when it can't be made (the sets
    then show one at a time, as before)."""
    from . import stagelist
    try:
        if stagelist.present(game) or stagelist.needed(game):
            stagelist.build(game)
    except stagelist.ListError:
        pass


def short_name(level):
    """'GreeceS3Elatia' -> 'Elatia' (the remixer's stage part)."""
    m = re.match(r'[A-Z][a-z]+(?:[A-Z][a-z]+)?S\d+(.*)$', level or '')
    return m.group(1) if m and m.group(1) else level


if __name__ == '__main__':                 # (python -m acr_daily.remix <level> <seed> <length> <game>: a build by hand)
    lv, seed, length, game_dir = sys.argv[1:5]
    nm = 'SG%sL%s%s' % (seed, length, short_name(lv))
    c = backend()
    print(build({'level': lv, 'seed': int(seed), 'length': int(length), 'name': nm}, game_dir, c,
                lambda f, w: print('%3d%% %s' % (f * 100, w))))
