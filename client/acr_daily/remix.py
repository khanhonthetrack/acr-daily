"""ACR Remixer (github.com/vale981/acr-remixer, GPL-3.0-or-later, by hiro98 and its contributors), for the
licence tests alone (REMIX and events' remixed stages are gone, 29 Dec 2026; drop_events takes what they left off the PC): it
makes a stage on this PC from this PC's own game files (nothing of the game's comes from or goes anywhere).

ACR DAILY runs it as a program of its own (its command line: `build`, `install`, `uninstall`), never as part of the
app. Which one (backend()):
  1. ACR_DAILY_REMIXER: a command line of one's own (development: 'python -m stagegen.cli', with PYTHONPATH at its
     source);
  2. else the release the day asks for (VERSIONS: its address and SHA-256 as GitHub publishes them), downloaded once
     into the app's folder and checked.

A test's stage is a road written as pace notes on a level, and the remixer's version: the same make the same stage, with
the same name in the game (licences.js): SGN<hash><stage>. Made into the app's folder (remix\\),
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
import subprocess
import threading
import time

from . import dlfolder, settings
from .i18n import _

# The one build of the remixer the app uses: it makes the licences' stages (server licences.js LC.build), puts them into the game
# and writes its menu tables. ACR DAILY's own (remixer/ in the repository, remixer/ACRDAILY.md), the backend alone ('bare'), from
# .github/workflows/remixer.yml, with GitHub's own SHA-256 of it. (Twenty older ones were listed here until 29 Dec 2026; every app
# the server still takes runs has this one.) A newer one is learnt from the server (learn).
VERSIONS = {
    '0.4.5-acrd.21': {'url': 'https://github.com/khanhonthetrack/acr-daily/releases/download/remixer-v0.4.5-acrd.21/'
                              'stagegen-backend.exe',
                      'size': 59563212, 'sha256': '5ef939570ef46c6324a1e6fc333af5b48e4670f1efd7e8a9c69ca2c751bde081',
                      'bare': True},
}
# What makes the stages puts them into the game too, and takes them out (install / uninstall / tables: the stage's files copied, the
# game's stage tables merged with every set's). Older ones broke those tables: the game hung or crashed as it started (issue #140).
INSTALLER = '0.4.5-acrd.21'
TABLES_AS = frozenset({'0.4.5-acrd.16', '0.4.5-acrd.17', '0.4.5-acrd.18', '0.4.5-acrd.19'})  # (whose menu tables are INSTALLER's: not made again for its number, tables_due)

# The build a stage is asked for with (the server's LC.build) -> the one that makes it now: the same roads, so a stage made with acrd.19 is kept
# and stays 'made with 0.4.5-acrd.19' (75 of them are 90 GB). acrd.19 stops at a mod's stage list it can't read ("only 60 of 70 rows
# found", 31 Dec 2026), as it makes a stage and as it puts it in.
MADE_BY = {'0.4.5-acrd.19': '0.4.5-acrd.21'}

# ---------------------------------------------------------------------- versions the server lists (no app update)
# The server lists ACR DAILY's remixer builds (server src/remixers.js, GET /api/remixers) with their size and SHA-256:
# the app adds the ones it hasn't to VERSIONS, keeps them (LEARNED, so they are known before the server answers), names
# them in X-ACR-Remixers (api.py), and puts stages in with the server's installer when it is newer than its own. So a
# new remixer reaches every player at their next stage, with no app update to say yes to (the user, 13 Dec 2026). Only
# this repository's remixer releases are taken, the backend alone, and each download is checked by its size and SHA-256
# (fetch), as the app's own update is by the server's SHA-256. A version built into the app is never replaced.
LEARNED = 'versions.json'                 # in state_dir(): {'installer': v, 'versions': {v: {url, size, sha256, bare}}}
LEARN_URL = 'https://github.com/khanhonthetrack/acr-daily/releases/download/remixer-v%s/stagegen-backend.exe'
LEARN_RE = re.compile(r'^\d+\.\d+\.\d+-acrd\.\d+$')
_BUILT_IN = frozenset(VERSIONS)


def _acrd(v):
    """'0.4.5-acrd.12' -> (0, 4, 5, 12) (ACR DAILY's builds in order), else None."""
    m = re.match(r'^(\d+)\.(\d+)\.(\d+)-acrd\.(\d+)$', str(v or ''))
    return tuple(int(x) for x in m.groups()) if m else None


def _learnable(v, x):
    """A version the server lists that the app may fetch: ours, from this repository's release of it, the backend
    alone, with a size and a SHA-256 to check the download by."""
    return (isinstance(v, str) and bool(LEARN_RE.match(v)) and isinstance(x, dict) and x.get('url') == LEARN_URL % v
            and isinstance(x.get('size'), int) and 10_000_000 < x['size'] < 300_000_000
            and isinstance(x.get('sha256'), str) and bool(re.fullmatch(r'[0-9a-f]{64}', x['sha256']))
            and x.get('bare') is True)


def learn(data, save=True):
    """The server's list ({installer, versions}: api.remixers) into VERSIONS; its installer the app's when it is one of
    them and newer. -> the versions added. Never raises."""
    global INSTALLER
    added = []
    try:
        for v, x in ((data or {}).get('versions') or {}).items():
            if v in VERSIONS or not _learnable(v, x) or _acrd(v) < _acrd(INSTALLER):    # (an older one: for nothing here)
                continue
            VERSIONS[v] = {'url': x['url'], 'size': x['size'], 'sha256': x['sha256'], 'bare': True}
            added.append(v)
        inst = (data or {}).get('installer')
        if inst in VERSIONS and _acrd(inst) and _acrd(INSTALLER) and _acrd(inst) > _acrd(INSTALLER):
            INSTALLER = inst
        if save:
            keep = {v: x for v, x in VERSIONS.items() if v not in _BUILT_IN}
            os.makedirs(state_dir(), exist_ok=True)
            path = os.path.join(state_dir(), LEARNED)
            with open(path + '.tmp', 'w', encoding='utf-8') as f:
                json.dump({'installer': INSTALLER, 'versions': keep}, f)
            os.replace(path + '.tmp', path)
    except (OSError, TypeError, ValueError, AttributeError):
        pass
    return added


def load_learned():
    """The versions learnt before (LEARNED), back into VERSIONS as the app starts."""
    try:
        with open(os.path.join(state_dir(), LEARNED), encoding='utf-8') as f:
            learn(json.load(f), save=False)
    except (OSError, ValueError):
        pass


def known():
    """The versions this app can fetch now, for X-ACR-Remixers: 'v1,v2,...'. (acrd.11 is only a word, no download: a server from
    before 29 Dec 2026 shows JAnVi's stages, Touquet and Ouninpohja to an app that names it.)"""
    return ','.join(sorted({'0.4.5-acrd.11', *MADE_BY, *VERSIONS}))


CREDIT ='ACR Remixer by hiro98 (vale981) and contributors, GPL-3.0-or-later: github.com/vale981/acr-remixer'
SETTING = 'remix'                         # (settings.json's, before 3 Dec 2026: read once into STATE, never written)
STATE = 'state.json'                      # in state_dir(): {'installed': [stage names this app put in the game], 'at': {}}
OFFSET_RE = re.compile(r'placed at offset \(([-\d.]+), ([-\d.]+), ([-\d.]+)\) m')
PROGRESS_RE = re.compile(r'^@progress ([\d.]+) (.*)$')
NO_WINDOW = 0x08000000 if os.name == 'nt' else 0
# A licence test's stages (SGN...: roads written as pace notes, licences.py) are kept apart: all five
# licences' (the user, 16 Dec 2026: "fix so that i can store all licence stages"; 15 before, as the game crashed as it
# started with two licences in, 12 Dec: the tables of issue #140, put right since acrd.16). About 1.2 GB each, 90 GB for all: kept once, in the game (_once), and REMOVE takes a
# licence's out (take_out).
LC_KEEP = 75
LC_PREFIX = 'SGN'
STAGE_GB = 1.3                            # (a licence's fifteen: 18 GB, 15 Dec 2026)


class RemixError(Exception):
    """kind: 'backend' (no remixer here), 'build' (it failed: its last words), 'game' (the game is running)."""

    def __init__(self, kind, detail=''):
        super().__init__(detail or kind)
        self.kind, self.detail = kind, detail


def work_dir():
    """The stages made and the remixer's programs: big, where the player keeps the downloads (dlfolder.py)."""
    return dlfolder.path('remix')


def state_dir():
    """STATE and LEARNED: always in the app's own folder, so what is in the game is known whatever drive is there."""
    return os.path.join(settings.DIR, 'remix')


def paks(game):
    return os.path.join(game, 'acr', 'Content', 'Paks')


def mods(game):
    return os.path.join(paks(game), '~mods')


def container(name):
    """The stage's container in ~mods, without its extension."""
    return 'pakchunk99-%s_Stagegen_9_P' % name


def installed(game, name):
    """Is the stage `name` (SG418302L6000Elatia) in the game, as made last (a build made again since, by another
    remixer version, isn't: it goes in again)?"""
    if not (bool(game) and os.path.isfile(os.path.join(mods(game), container(name) + '.utoc'))):
        return False
    _s, st = _state()
    return name not in (st.get('stale') or [])


def installed_at(name):
    """When this app put the stage into the game (unix seconds), or None. One still to come, from while the PC's clock was
    ahead: 0, before any game now running (else the game was started again on every press, ingamedrive.py)."""
    _s, st = _state()
    at = (st.get('at') or {}).get(name)
    return 0.0 if at is not None and at > time.time() + 60 else at


IN_GAME = 'in-game.json'                   # in a build's folder: {'mods': the folder its big files are in}


def _once(game, names):
    """The licence stages among `names` kept once: in the game, the big files taken off the app's own copy (its layout and
    offset stay: its route, its name, made by which version). Only once the game's copy is whole."""
    for n in names:
        d, c = os.path.join(work_dir(), n), container(n)
        try:
            src, dst = os.path.join(d, c + '.ucas'), os.path.join(mods(game), c + '.ucas')
            if not n.startswith(LC_PREFIX) or not os.path.isfile(src) or not installed(game, n) or \
                    os.path.getsize(src) != os.path.getsize(dst):
                continue
            with open(os.path.join(d, IN_GAME), 'w', encoding='utf-8') as f:
                json.dump({'mods': mods(game)}, f)
            for ext in ('.ucas', '.utoc', '.pak'):
                if os.path.isfile(os.path.join(d, c + ext)):
                    os.remove(os.path.join(d, c + ext))
        except OSError:
            pass                                 # (a file held: both copies stay, taken off the next time)


def built(name, version=None):
    """The stage's build in the app's folder (its layout and offset kept), made by `version` when one is given, or
    None."""
    d = os.path.join(work_dir(), name)
    if not (os.path.isfile(os.path.join(d, 'layout.json')) and os.path.isfile(os.path.join(d, 'offset.json'))):
        return None
    try:                                         # (its big files are in the game alone: made as long as they are there)
        with open(os.path.join(d, IN_GAME), encoding='utf-8') as f:
            if not os.path.isfile(os.path.join(str(json.load(f).get('mods')), container(name) + '.utoc')):
                return None
    except FileNotFoundError:
        pass
    except (OSError, ValueError, AttributeError):
        return None
    if version:
        try:
            with open(os.path.join(d, 'offset.json'), encoding='utf-8') as f:
                have = json.load(f).get('version')
        except (OSError, ValueError, AttributeError):
            have = None
        if have != version:
            return None
    return d


# ---------------------------------------------------------------------- the program

def backend(version=None):
    """The remixer's command line (a list), or None: ACR_DAILY_REMIXER, else the app's own copy of `version` (never the
    remixer window's own copy on the PC: its version can't be told, and another version makes another stage of the
    same numbers)."""
    own = os.environ.get('ACR_DAILY_REMIXER')
    if own:
        return shlex.split(own, posix=False)
    version = MADE_BY.get(version, version)
    if version:
        exe = os.path.join(work_dir(), 'bin', version, 'stagegen-backend.exe')
        if os.path.isfile(exe):
            return [exe]
    return None


def _into_place(tmp, path, tries=5):
    """The builder's file under its own name. An antivirus looking at it holds it for a moment: tried again over two seconds."""
    for n in range(tries):
        try:
            return os.replace(tmp, path)
        except PermissionError:
            if n == tries - 1 or not os.path.isfile(tmp):
                raise
            time.sleep(0.5)


def _taken(path, e=None):
    """The builder gone right after it was written, or Windows not letting it be opened (225: "contains a virus"): an antivirus
    took it for one (Bitdefender, issue #231, 30 Dec 2026: the published file, unchanged). -> the RemixError that says so, or None."""
    # (5, access denied, to a file of ours just written beside it: Bitdefender again, 0.3.2's "[WinError 5]")
    if getattr(e, 'winerror', None) in (5, 225, 226) or not os.path.isfile(path):
        return RemixError('backend', _('Your antivirus removed the stage builder (%s). It is a false alarm: allow this file in the '
                                       'antivirus, then try again.') % path)
    return None


def fetch(version, progress=None):
    """The remixer `version` (VERSIONS) downloaded, checked and its backend taken out into the app's folder. -> its
    command line. Raises RemixError('backend')."""
    version = MADE_BY.get(version, version)
    have = backend(version)
    if have:
        return have
    if dlfolder.ready():
        raise RemixError('backend', dlfolder.ready())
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
    # (ACR DAILY's own build of the remixer, remixer/ in its repository: the backend alone, not inside a window)
    exe = b''.join(parts)
    d = os.path.join(work_dir(), 'bin', version)
    os.makedirs(d, exist_ok=True)
    tmp, path = os.path.join(d, 'stagegen-backend.tmp'), os.path.join(d, 'stagegen-backend.exe')
    try:
        with open(tmp, 'wb') as f:
            f.write(exe)
    except OSError as e:
        raise (_taken(tmp, e) if getattr(e, 'winerror', None) in (225, 226) else None) or RemixError('backend', str(e)) from None
    try:
        _into_place(tmp, path)
    except OSError as e:
        raise _taken(tmp, e) or RemixError('backend', str(e)) from None
    if _taken(path):
        raise _taken(path)
    return [path]


def installer(cmd):
    """The remixer to put stages in and take them out with: INSTALLER (fetched once), else `cmd` (the one that made it)
    when it can't be had."""
    try:
        return fetch(INSTALLER)
    except RemixError:
        return cmd


WRITTEN = re.compile(r'^\s*wrote .*\.stagegen\.json$')      # (the last of a build's lines about its files: the stage is whole)
CHECK_S = 30.0                                              # the check it then does for its log (4 s here) waited for this long


def _run(cmd, args, progress=None, timeout=1800, flags=0):
    """The remixer with these arguments; its progress lines to progress(fraction, what). -> its output. Raises
    RemixError('build') with its last lines when it fails."""
    if args[:1] and args[0] in ('install', 'uninstall', 'tables') and '--paks' in args:
        # (its menu tables are written from the lists in ~mods: ours, which has ACR Launcher's rows checked, not theirs too)
        from . import stagelist
        game = os.path.dirname(os.path.dirname(os.path.dirname(args[args.index('--paks') + 1])))
        # (its tables put under our list, tables_under: ours has their rows in, and it would add each licence stage a second time)
        under = os.path.isfile(os.path.join(mods(game), UNDER_TABLES + '.utoc'))
        if stagelist.present(game) and (under or stagelist.launcher_paks(game)):
            with stagelist.launcher_aside(game, ours=under):
                return _run_now(cmd, args, progress, timeout, flags)
    return _run_now(cmd, args, progress, timeout, flags)


def _end(p):
    """A program of ours stopped with the one it started (the remixer is one file: it unpacks itself and runs that)."""
    if os.name == 'nt':
        subprocess.run(['taskkill', '/PID', str(p.pid), '/T', '/F'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                       creationflags=NO_WINDOW)
    if p.poll() is None:
        p.kill()


def _run_now(cmd, args, progress, timeout, flags):
    """timeout: seconds without a word from it."""
    env = dict(os.environ, PYTHONIOENCODING='utf-8', PYTHONUTF8='1')
    try:
        p = subprocess.Popen(list(cmd) + list(args), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                             stderr=subprocess.STDOUT, creationflags=NO_WINDOW | flags, env=env)
    except OSError as e:                                 # (it was there a moment ago: fetch)
        raise _taken(str(cmd[0]), e) or RemixError('build', str(e)) from None
    out, silent, quiet, whole = [], [0.0], threading.Event(), []

    def watch():
        # (its lines are read until it ends, so p.wait's limit never came: one that hung kept the page at its last percent for good)
        # (counted a second or two at a time: a PC that slept meanwhile isn't a program that hung)
        last = time.monotonic()
        while p.poll() is None:
            now = time.monotonic()
            passed, last = min(now - last, 2.0), now
            silent[0] += passed
            if silent[0] > timeout:
                quiet.set()
                _end(p)
                return
            if whole:
                whole[0] += passed
            if whole and whole[0] > CHECK_S:      # (up to 10 minutes at 99%, "finishing", for a line in a log)
                whole.append('ended')
                _end(p)
                return
            time.sleep(0.5)
    threading.Thread(target=watch, daemon=True).start()
    try:
        for raw in p.stdout:
            silent[0] = 0.0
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
            if WRITTEN.match(line):
                whole[:] = [0.0]
        p.wait(timeout=timeout)
    except subprocess.TimeoutExpired:
        _end(p)
        quiet.set()
    if quiet.is_set():
        raise RemixError('build', 'ACR Remixer took too long')
    if p.returncode != 0 and 'ended' not in whole:
        tail = [x for x in out if x.strip()][-3:]
        raise RemixError('build', ' / '.join(tail) or 'ACR Remixer stopped (%d)' % p.returncode)
    return out


# ---------------------------------------------------------------------- the stage

BELOW_NORMAL = 0x4000 if os.name == 'nt' else 0      # (a build's priority: the game may run meanwhile)
# How many stages are made at once (BUILD ALL). Measured 15 Dec 2026 on 8 cores, six Club stages from five levels: three
# at a time 430 s with 12.8 GB at most, the same six one by one about 930 s; every file the same either way. One alone
# takes up to 6.9 GB.
AT_ONCE = 3
BUILD_GB, SPARE_GB = 5.5, 3.0      # (acrd.18: up to 7.8 GB on Sweden for a moment, 3.4 to 6.8 elsewhere)


def free_gb():
    """The PC's free memory in GB (0 when it can't be told)."""
    try:
        import ctypes

        class Mem(ctypes.Structure):
            _fields_ = [('size', ctypes.c_ulong), ('load', ctypes.c_ulong)] + [
                (n, ctypes.c_ulonglong) for n in ('total', 'free', 'page', 'page_free', 'virt', 'virt_free', 'ext')]
        m = Mem()
        m.size = ctypes.sizeof(m)
        return m.free / 2 ** 30 if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m)) else 0.0
    except Exception:
        return 0.0


def at_once():
    """How many stages this PC makes at once, by its threads (four each) and its free memory now: 1 to AT_ONCE."""
    return max(1, min(AT_ONCE, (os.cpu_count() or 1) // 4, int((free_gb() - SPARE_GB) // BUILD_GB)))


def build(remix, game, cmd, progress=None):
    """Make the day's stage (remix: {level, seed, length, name}) in the app's folder (the game may run: only its files
    are read). -> the build's folder. Raises RemixError."""
    name = remix['name']
    if built(name, remix.get('version')):
        return built(name, remix.get('version'))
    if dlfolder.ready():
        raise RemixError('build', dlfolder.ready())
    out = os.path.join(work_dir(), 'out', name)     # (a folder of its own: BUILD ALL makes several at a time)
    shutil.rmtree(out, ignore_errors=True)
    os.makedirs(out, exist_ok=True)
    lines = _run(cmd, build_args(remix) + ['--paks', paks(game), '--out', out], progress, flags=BELOW_NORMAL)
    off = next((OFFSET_RE.search(x) for x in lines if OFFSET_RE.search(x)), None)
    made = [d for d in glob.glob(os.path.join(out, '*')) if glob.glob(os.path.join(d, container(name) + '.utoc'))]
    if not made or off is None:
        raise RemixError('build', 'ACR Remixer made no stage %s' % name)
    dst = os.path.join(work_dir(), name)
    shutil.rmtree(dst, ignore_errors=True)
    shutil.move(made[0], dst)
    with open(os.path.join(dst, 'offset.json'), 'w', encoding='utf-8') as f:
        json.dump({'offset': [float(off.group(i)) for i in (1, 2, 3)], 'log': lines[-60:], 'version': remix.get('version')}, f)
    shutil.rmtree(out, ignore_errors=True)
    with _state_lock:                       # (made again: the game's copy, an older build's, goes in again)
        _s, st = _state()
        st['stale'] = sorted(set(st.get('stale') or []) | {name})
        _put(st)
    return dst


def build_args(remix):
    """The remixer's build for a licence test's stage: a road written as pace notes between the level's start and finish."""
    return ['build', '--level', remix['level'], '--pacenotes', ' '.join(str(remix['notes']).split())]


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


def section(name):
    """A pace-notes stage's timed section: where its road written as notes starts and ends along the centre line (m),
    the build's layout's connector piece (between the level's own start and finish pieces: the run-up and the run-out).
    -> [from, to], or None (no build, or no connector in it)."""
    d = built(name)
    if not d:
        return None
    try:
        with open(os.path.join(d, 'layout.json'), encoding='utf-8') as f:
            pieces = json.load(f).get('pieces') or []
        c = [p for p in pieces if isinstance(p, dict) and p.get('kind') == 'connector']
        a, b = float(c[0]['s_start']), float(c[-1]['s_end'])
    except (OSError, ValueError, TypeError, KeyError, IndexError):
        return None
    return [round(a, 1), round(b, 1)] if b > a else None


_state_lock = threading.Lock()            # (builds ending together: each one's line in the state kept)


def _state():
    """What this app put in the game, and when: a file of its own (it was settings.json's 'remix' until 3 Dec 2026,
    where the app's own copy of the settings, saved whole on any change, wrote it over: the install time gone, DRIVE
    closed the game for the stage on every press). -> (None, state)."""
    st = None
    try:
        with open(os.path.join(state_dir(), STATE), encoding='utf-8') as f:
            st = json.load(f)
    except (OSError, ValueError):
        old = settings.load().get(SETTING)
        st = dict(old) if isinstance(old, dict) else {}
    if not isinstance(st, dict):
        st = {}
    if not isinstance(st.get('installed'), list):
        st['installed'] = []
    if not isinstance(st.get('at'), dict):
        st['at'] = {}
    return None, st


def _put(st):
    os.makedirs(state_dir(), exist_ok=True)
    path = os.path.join(state_dir(), STATE)
    with open(path + '.tmp', 'w', encoding='utf-8') as f:
        json.dump(st, f)
    os.replace(path + '.tmp', path)


def mark_installed(name, when=None):
    """The stage `name` is in the game from now (when: unix seconds): a game started after this runs with it."""
    _s, st = _state()
    if name not in st['installed']:
        st['installed'].append(name)
    st['at'][name] = time.time() if when is None else when
    _put(st)


def install(name, game, cmd, keep=(), relist_after=True):
    """The made stage into the game (the game closed), with the remixer's own install; the stages this app put there
    before (an earlier day's) taken out, all but `keep`; then ACR DAILY's one list for every set made again. Raises
    RemixError."""
    from .saveslot import game_running
    if game_running():
        raise RemixError('game', 'close the game first: it reads its mods as it starts')
    d = built(name)
    if not d:
        raise RemixError('build', 'the stage %s is not made yet' % name)
    given, cmd = cmd, installer(cmd)
    _s, st = _state()
    # (the stages this app put in before, past the licences' LC_KEEP: each is ~1 GB, and taken out its build goes too)
    at = st.get('at') or {}
    older = sorted((x for x in st['installed'] if x != name and x not in keep), key=lambda x: at.get(x, 0), reverse=True)
    gone = _gone(name, older, kept=[x for x in keep if x != name])
    for old in gone:
        try:
            _run(cmd, ['uninstall', '--stage', old, '--paks', paks(game)])
        except RemixError:
            pass
        shutil.rmtree(os.path.join(work_dir(), old), ignore_errors=True)
    save_guard(gone)
    _run(cmd, ['install', d, '--paks', paks(game)])
    _tables_written(st, cmd is not given, game)
    st['installed'] = [x for x in st['installed'] if x == name or x in keep or installed(game, x)]
    if name not in st['installed']:
        st['installed'].append(name)
    # (when: a game started before this runs without it; the files keep their build's times, so they can't say)
    st['at'] = {k: v for k, v in (st.get('at') or {}).items() if k in st['installed']}
    st['at'][name] = time.time()
    st['stale'] = [x for x in st.get('stale') or [] if x != name]
    _put(st)
    _once(game, st['installed'])
    if relist_after:
        relist(game)


def _take_out_files(game, name):
    for p in glob.glob(os.path.join(glob.escape(mods(game)), container(name) + '.*')):
        os.remove(p)


def install_all(names, game, cmd, say=None):
    """Several made stages into the game together (a licence's, BUILD ALL; the game closed): what the remixer's own
    install and uninstall do for each, its files copied or taken out, but its menu tables written once, at the end. One
    at a time they were written again after each stage taken out and each put in: a whole licence in place of another
    took 9 minutes, 5 of them before the first one went in (the user, 15 Dec 2026: "ive been waiting for a whiile").
    say(n, of, fraction): the one going in, and how much of them all is in. The list: relist, after. Raises RemixError."""
    from .saveslot import game_running
    if game_running():
        raise RemixError('game', 'close the game first: it reads its mods as it starts')
    names = list(dict.fromkeys(names))
    dirs = {n: built(n) for n in names}
    for n, d in dirs.items():
        if not d or not (installed(game, n) or os.path.isfile(os.path.join(d, container(n) + '.utoc'))):
            raise RemixError('build', 'the stage %s is not made yet' % n)
    if not names:
        return
    given, cmd = cmd, installer(cmd)
    _s, st = _state()
    at = st.get('at') or {}
    older = sorted((x for x in st['installed'] if x not in names), key=lambda x: at.get(x, 0), reverse=True)
    gone = _gone(names[0], older, kept=names[1:])
    new = [n for n in names if not installed(game, n)]
    try:
        os.makedirs(mods(game), exist_ok=True)
        for old in gone:
            _take_out_files(game, old)
            shutil.rmtree(os.path.join(work_dir(), old), ignore_errors=True)
        save_guard(gone)
        # (the .utoc last: a stage copied half way is none to the game, nor to installed)
        size = lambda n: os.path.getsize(os.path.join(dirs[n], container(n) + '.ucas'))      # noqa: E731
        total, done = sum(size(n) for n in new) or 1, 0
        for i, n in enumerate(new):
            _take_out_files(game, n)
            for ext in ('.ucas', '.pak', '.stagegen.json', '.layout.json', '.utoc'):
                src = os.path.join(dirs[n], 'layout.json' if ext == '.layout.json' else container(n) + ext)
                if not os.path.isfile(src):
                    continue
                dst = os.path.join(mods(game), container(n) + ext)
                with open(src, 'rb') as f, open(dst, 'wb') as o:
                    while True:
                        b = f.read(8 << 20)
                        if not b:
                            break
                        o.write(b)
                        if ext == '.ucas':
                            done += len(b)
                            if say:
                                say(i + 1, len(new), done / total)
                shutil.copystat(src, dst)
    except OSError as e:                             # (the drive full, a file held)
        raise RemixError('install', str(e)) from None
    finally:
        st['installed'] = [x for x in st['installed'] if x not in gone and (x in names or installed(game, x))]
        st['at'] = {k: v for k, v in at.items() if k in st['installed']}
        _put(st)
    _run(cmd, ['tables', '--paks', paks(game), '--force'], timeout=900)
    _tables_written(st, cmd is not given, game)
    now = time.time()
    st['installed'] += [n for n in names if n not in st['installed']]
    st['at'].update({n: now for n in names})
    st['stale'] = [x for x in st.get('stale') or [] if x not in names and x not in gone]
    _put(st)
    _once(game, st['installed'])


def take_out(names, game):
    """Made stages out of the game and off this PC (the launcher's LICENCES: REMOVE; the game closed), the menu tables and
    the list made again after. Raises RemixError."""
    from .saveslot import game_running
    if game_running():
        raise RemixError('game', 'close the game first: it reads its mods as it starts')
    try:
        for n in names:
            _take_out_files(game, n)
            shutil.rmtree(os.path.join(work_dir(), n), ignore_errors=True)
    except OSError as e:
        raise RemixError('install', str(e)) from None
    _s, st = _state()
    st['installed'] = [x for x in st['installed'] if x not in names]
    st['at'] = {k: v for k, v in st['at'].items() if k not in names}
    st['stale'] = [x for x in st.get('stale') or [] if x not in names]
    _put(st)
    save_guard(names)
    refresh_tables(game, force=True)
    relist(game)


def short_of_space(n, game):
    """Room for n licence stages to be made and put in: (GB needed, the drive) of the first drive without it, or None. The
    app's drive holds them until they are in the game."""
    need = {}
    for path in (work_dir(), mods(game)):
        drive = os.path.splitdrive(os.path.abspath(path))[0] or os.sep
        need[drive] = need.get(drive, 0) + STAGE_GB * n + 2
    for drive, gb in need.items():
        try:
            if shutil.disk_usage(drive + os.sep).free < gb * 2 ** 30:
                return round(gb), drive
        except OSError:
            pass
    return None


def _gone(name, older, kept=()):
    """The stages to take out as `name` goes in: past LC_KEEP of the licences' (`name` and `kept`, going in with it, never taken
    out, counted too), and any an event had made (drop_events'). older: newest first. (12 Dec 2026: a whole licence put in
    kept 14 of the last licence's as well: 29 stages, ~49 GB, and the game crashed as it started)"""
    lcs = [x for x in older if x.startswith(LC_PREFIX)]
    return [x for x in older if not x.startswith(LC_PREFIX)] + lcs[max(LC_KEEP - 1 - len(kept), 0):]


EVENT_RE = re.compile(r'^SG\d{1,9}L\d{3,6}[A-Z]\w*$')      # a stage an event had made: SG<seed>L<length><stage>


def drop_events(game):
    """The stages ACR Remixer made for events, and for REMIX, off this PC: 1 to 2 GB each (the user, 29 Dec 2026: "can we remove
    anything related to acr remixer apart from licences"; the last event with one ended on 28 Dec 2026). Only what the app put
    in the game itself, with the game closed, and never one of a rally in progress in the save. The licences' stay. The programs
    of older remixers go too. -> their
    names (the menu tables and the list are then to be made again), [] for none. Never raises."""
    from . import rallyweekend
    from .saveslot import game_running, read_save, SaveError
    _s, st = _state()
    names = [x for x in st['installed'] if EVENT_RE.match(str(x))]
    try:
        made = [x for x in os.listdir(work_dir()) if EVENT_RE.match(x) and os.path.isdir(os.path.join(work_dir(), x))]
    except OSError:
        made = []
    try:                                             # (the older remixers' programs, 58 MB each: nothing asks for them)
        old = [os.path.join(work_dir(), 'bin', v) for v in os.listdir(os.path.join(work_dir(), 'bin')) if v not in VERSIONS]
    except OSError:
        old = []
    if not (names or made or old) or not game or game_running():
        return []
    try:
        w = rallyweekend.read_weekend(read_save())
        if w['in_progress'] and any(s['stage'].startswith(x) for s in w['stages'] for x in names):
            return []
    except (SaveError, OSError, ValueError, KeyError):
        pass                                         # (no rally in the save)
    gone = []
    # (the menu tables must be written again right after: a stage they name whose files are gone crashes the game as it is
    # picked. So only with the program that writes them here already; else they stay until it is, refresh_tables fetches it)
    for n in names if backend(INSTALLER) else ():
        try:
            _take_out_files(game, n)
            gone.append(n)
        except OSError:                              # (held by something: the next start)
            pass
    for d in [os.path.join(work_dir(), x) for x in made if x in gone or x not in names] + old:
        shutil.rmtree(d, ignore_errors=True)
    if gone:
        st['installed'] = [x for x in st['installed'] if x not in gone]
        st['at'] = {k: v for k, v in st['at'].items() if k not in gone}
        st['stale'] = [x for x in st.get('stale') or [] if x not in gone]
        try:
            _put(st)
        except OSError:
            pass
        save_guard(gone)
    return gone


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


REMIXER_TABLES = 'pakchunk99-Tables_Stagegen_9999_P'   # (the remixer's menu tables: above every other list in the game)


def tables_tool_here():
    """What writes the menu tables is on this PC: else refresh_tables fetches it first (58 MB)."""
    return backend(INSTALLER) is not None


def refresh_tables(game, force=False):
    """ACR Remixer's menu tables made again when other sets' tables changed (its own `tables`, which its window runs as
    it starts): they hold a copy of every set's rows and rank above every other list, so a community stage put in or
    taken out by the app wasn't in the game's menu until the next remixed stage went in (13 Dec 2026: Neyte's stages
    installed, the Single Rally Stage set on one fell back to the game's Wales). force: made again even when the sets'
    tables are the ones it noted (it says "up to date" without looking at what it wrote). -> True when it ran. Never
    raises."""
    if not game or not os.path.isfile(os.path.join(mods(game), REMIXER_TABLES + '.utoc')) and not tables_wrong(game):
        return False
    try:
        cmd = installer(None)
        if not cmd:
            raise RemixError('backend', "the program that writes them couldn't be had")
        _run(cmd, ['tables', '--paks', paks(game)] + (['--force'] if force else []), timeout=900)
        _s, st = _state()
        _tables_written(st, True, force=force)       # (not forced, "up to date" writes nothing: as they were)
        if force:                                    # (what it leaves so, it leaves so again: not made at every look)
            st[TABLES_LEFT] = _tables_differ(game)
        _put(st)
        return True
    except (RemixError, OSError) as e:
        from . import rebuild                        # (said: until 0.3.3 nothing was, and issue #251 came back again and again)
        rebuild.log("the licence stages' menu tables couldn't be made again: %s" % (str(e) or type(e).__name__), 'remixer')
        return False


UNDER_TABLES = 'pakchunk99-Tables_Stagegen_9_P'      # (its tables put under our list. Its own name for them once: it takes them out itself
#                                                       as it writes new ones)


def rows_hidden(game):
    """The rows our list brings that ACR Remixer's menu tables, which load over it, don't have: the tracks that are in the game's
    folder and not in the game. By the names in the tables' .ucas (an FName's number at its end is no part of it)."""
    from . import stagelist
    p = os.path.join(mods(game), REMIXER_TABLES)
    rows = settings.load().get(stagelist.ROWS)
    if not isinstance(rows, list) or not rows or not stagelist.present(game) or not os.path.isfile(p + '.utoc'):
        return []
    try:
        with open(p + '.ucas', 'rb') as f:
            data = f.read().lower()
    except OSError:
        return []
    return [n for n in rows if str(n).isascii() and re.sub(r'_(0|[1-9]\d*)$', '', str(n)).lower().encode('ascii') not in data]


def _not_read(game, found):
    """One of these stage lists (stagelist.carriers') in ~mods itself wasn't there as the menu tables were written (the remixer's own note of what it
    read): a file's time doesn't say it, one unzipped or moved in keeps its old one."""
    try:
        with open(os.path.join(mods(game), REMIXER_TABLES + '.sources.json'), encoding='utf-8') as f:
            read = {str(x[0]).lower() for x in json.load(f)}
    except (OSError, ValueError, TypeError, IndexError, KeyError):
        return False
    theirs = {'DT_Levels', 'DT_Tracks', 'DT_TracksVariants', 'DT_TracksLocations', 'DT_TracksTextures'}      # (the ones it writes)
    return any(os.path.basename(s).lower() + '.utoc' not in read for s, have in found
               if os.path.dirname(s) == mods(game) and '_stagegen_' not in s.lower() and theirs.intersection(t.rsplit('/', 1)[-1] for t in have))


def _tables_to(game, a, b):
    """ACR Remixer's menu tables renamed from a to b: all of their files, or none."""
    done = []
    try:
        for x in ('.utoc', '.ucas', '.pak', '.sources.json'):
            if os.path.isfile(os.path.join(mods(game), a + x)):
                os.replace(os.path.join(mods(game), a + x), os.path.join(mods(game), b + x))
                done.append(x)
        return bool(done)
    except OSError:
        for x in reversed(done):
            try:
                os.replace(os.path.join(mods(game), b + x), os.path.join(mods(game), a + x))
            except OSError:
                pass
        return False


def tables_under(game, tool=None, tell=None):
    """ACR Remixer's menu tables load over every list and only its own program can write them again. Where that can't run (an
    antivirus takes it, no download) or leaves a list out, they stayed as they were, and every track put in since was "Installed"
    and not in the game (issues #197, #235, #251). Then they go under our list, which takes the licence stages' rows from them, so the
    game takes ours with everything in it. Its next install or `tables` that works writes them above again. -> whether it did."""
    from . import rebuild, stagelist
    from .saveslot import game_running
    if game_running() or not stagelist.supported(game) or not stagelist.tools(tool, game) or \
            not _tables_to(game, REMIXER_TABLES, UNDER_TABLES):
        return False
    try:
        stagelist.build(game, tool, tell=tell)
        if stagelist.present(game):
            rebuild.log("the licence stages' menu tables hid tracks: put under ACR Daily's list", 'remixer')
            return True
    except stagelist.ListError as e:
        rebuild.log("the list over the licence stages' menu tables couldn't be made: %s" % e, 'remixer')
    _tables_to(game, UNDER_TABLES, REMIXER_TABLES)       # (as they were: the licence stages stay in the game)
    try:
        stagelist.build(game, tool)
    except stagelist.ListError:
        pass
    return False


def tables_after(game, tool=None, force=False, made=False, tell=None):
    """The menu tables made right once our list is: made again (refresh_tables), and put under it when that didn't bring every
    track into the game (tables_under). made: our list was just made from the sets there now. -> whether nothing is hidden now."""
    from . import stagelist
    was_under = os.path.isfile(os.path.join(mods(game), UNDER_TABLES + '.utoc'))
    ran = refresh_tables(game, force=force)
    if ran and made:
        stagelist.resign(game)
    if ran and was_under and stagelist.present(game) and stagelist.stale(game):
        try:                                         # (above again: our list without their rows, then theirs from it)
            stagelist.build(game, tool)
            refresh_tables(game, force=True)
        except stagelist.ListError:
            pass
    return not tables_behind(game) or tables_under(game, tool, tell)


# Remixed stages (a REMIX day's, the licences') switched off or on by another program: ACR Launcher moves a mod's files out
# of ~mods and back. ACR Remixer's menu tables then still name a stage whose files are gone (picked in the game's menu, the
# game crashes), or lack one that is back; nothing here noticed, its own check looks at the other sets only (25 Dec 2026).
TABLES_LEFT = 'tablesLeft'         # state: what they differed in right after they were made again


# the levels ACR Remixer makes stages on, as their stages' names end
LEVELS = ('HafrenSouth', 'HafrenNorth', 'Elatia', 'Loutraki', 'Munster', 'Saverne', 'Bollene', 'Sisteron', 'Vargasen', 'Fredriksberg')


def _tables_differ(game):
    """The remixed stages in the game's files or in the remixer's menu tables but not in both, sorted (the tables' names
    are plain in their .ucas). A stage of no menu entry of its own (no .stagegen.json) isn't one."""
    from .stagelist import STAGE_NAME
    d = mods(game)
    try:
        names = os.listdir(d)
    except OSError:
        return []
    here = {n.lower() for n in names}
    want = set()
    for n in names:
        m = re.match(r'^pakchunk99-(' + STAGE_NAME + r'[A-Za-z]+)_Stagegen_\d+_P\.utoc$', n)
        if m and n[:-len('.utoc')].lower() + '.stagegen.json' in here:
            want.add(m.group(1).lower())
    told = set()
    above = (REMIXER_TABLES + '.utoc').lower() in here
    if above or (UNDER_TABLES + '.utoc').lower() in here:
        try:
            with open(os.path.join(d, (REMIXER_TABLES if above else UNDER_TABLES) + '.ucas'), 'rb') as f:
                data = f.read()
        except OSError:
            return []
        shorts = '|'.join(sorted(LEVELS, key=len, reverse=True))
        told = {x.decode('ascii').lower() for x in re.findall(('(?i)' + STAGE_NAME + '(?:' + shorts + ')').encode('ascii'), data)}
    return sorted(want ^ told if above else want - told)   # (under our list: it leaves out the stages gone since)


def tables_wrong(game):
    """The remixer's menu tables name a remixed stage that isn't in the game, or lack one that is (_tables_differ), and
    making them again hasn't been tried for that."""
    differ = _tables_differ(game) if game else []
    return bool(differ) and _state()[1].get(TABLES_LEFT) != differ


# Which remixer wrote the menu tables (state 'tablesBy'): INSTALLER, or None when another one did (or it isn't known).
# 0.2.13's wrote one of the game's own texture rows as two when a whole licence went in, and the game hung on its
# loading screen as it started; 0.2.14's installer writes them right, but nothing wrote them again for a player who had
# put the Rookie tests in with 0.2.13: updating didn't help (13 Dec 2026, Discord: Perma_Bronze, Blah). Tables not known
# to be INSTALLER's are made again once, with the game closed (tables_due, communityui._lists_update).
TABLES_BY = 'tablesBy'
# Tables written from a list of ours that carried their own rows (an app before 0.2.16, stagelist.remixer_above): every
# remixed stage twice, and stages taken out since named still (issue #140). Made again once, whatever the sets' tables
# say (refresh_tables force): FROM_LIST in the state (TABLES_FROM) once they are.
TABLES_FROM = 'tablesFrom'
FROM_LIST = 2


def _tables_written(st, by_installer, game=None, force=False):
    """The remixer's tables just written (by INSTALLER or not): from our list as it is now (game: when it's the one for
    the game, or there's none, they are right: FROM_LIST), or made again whatever the sets say (force)."""
    st[TABLES_BY] = INSTALLER if by_installer else None
    if by_installer and (force or (game and _list_current(game))):
        st[TABLES_FROM] = FROM_LIST
    elif not by_installer or game:
        st.pop(TABLES_FROM, None)


def _list_current(game):
    """Our list isn't in the game, or it is the one for the sets there now (a list of before, with the remixer's rows
    in, isn't: stagelist.remixer_above)."""
    from . import stagelist
    try:
        return not stagelist.present(game) or not stagelist.stale(game)
    except OSError:
        return False


def tables_due(game):
    """ACR Remixer's menu tables are in the game but weren't written by INSTALLER (an older app's, or not known), or
    not made again since our list leaves their rows out (FROM_LIST)."""
    if not game or not os.path.isfile(os.path.join(mods(game), REMIXER_TABLES + '.utoc')):
        return False
    _s, st = _state()
    return (st.get(TABLES_BY) != INSTALLER and st.get(TABLES_BY) not in TABLES_AS) or st.get(TABLES_FROM) != FROM_LIST


def tables_behind(game):
    """ACR Remixer's menu tables older than a stage list below them (a set put in or made again since: ACR DAILY's one
    list, a set's own): they rank above every list and hold a copy of every set's rows, so that set's rows aren't in
    the game. Their own check says "up to date" from its notes. SAPPORO TEINE RALLY SCHOOL installed beside remixed
    stages: its row only in its own list, the Remixer's tables winning, and the game crashed on its way to the school
    ("no row AcrXsUzuSchoolFullForward", a player on 0.2.21, 18 Dec 2026). Or their own stages aren't the ones there
    (tables_wrong)."""
    if not game:
        return False
    if tables_wrong(game):
        return True
    p = os.path.join(mods(game), REMIXER_TABLES + '.utoc')
    try:
        t = os.path.getmtime(p)
    except OSError:
        return False
    from . import stagelist
    try:
        found = stagelist.carriers(game)
        stems = [s for s, _have in found if os.path.basename(s).lower() != REMIXER_TABLES.lower()]
        if stagelist.present(game):
            stems.append(os.path.join(mods(game), stagelist.NAME))
        if rows_hidden(game) or _not_read(game, found):
            return True
        return any(os.path.getmtime(s + '.utoc') > t + 2 for s in stems if os.path.isfile(s + '.utoc'))
    except OSError:
        return False


def relist(game, tell=None):
    """ACR DAILY's one stage list for every set (stagelist.py) made again when it isn't the one for the game now, then
    ACR Remixer's menu tables made again from it. Its install writes them from the list in the game as it runs, and
    they load over every list: written from a list made before, they named the stages taken out since, and the game
    crashed as it started (a whole licence put in at once, 14 Dec 2026, issue #140). Quiet when the list can't be made
    (the sets then show one at a time, as before). tell(step, 0..1 or None): how far ('list', then 'tables':
    setupprogress.Job.tell)."""
    from . import stagelist
    tell = tell or (lambda _k, _f=None: None)
    try:
        need, have = stagelist.needed(game), stagelist.present(game)
        if need == have and not (have and stagelist.stale(game)):
            return                               # (the list the game has is the one for it: the tables were made from it)
        try:
            stagelist.build(game, tell=lambda f: tell('list', f))
        except stagelist.ListError:
            pass
    except OSError:
        return
    tell('tables')
    tables_after(game, force=True)               # (our list made again, or taken out: the remixer's from it)


TRACKS_TABLE = 'Database/Main/TrackSelection/DT_TracksVariants'   # (the game's stage table: stagelist.TABLES)
GAME_ROW = b'weless4hafrensouthfullforward'         # (a stage of the game's own, in every whole table, lower case)


def table_without(game, stage_id):
    """The container whose stage table the game loads (the highest in its load order; tied ones all looked at), when it
    has no row for `stage_id`: its name; '' when no table of ours is there at all; else None (there, or not known: a
    table whose names can't be read, the game's own stage not found in it either). A stage whose files are in ~mods but
    not in this table counts as installed(), and the game crashes setting a rally up on it (its tyres picked for a
    stage it has no row for): the tables' writing failed after the files went in, and nothing wrote them again (what
    most likely became of the Continental tests of report #765)."""
    from . import stagelist
    if not game or not stage_id:
        return None
    try:
        found = stagelist.carriers(game) + stagelist.launcher_paks(game)
        if stagelist.present(game):
            found.append((os.path.join(mods(game), stagelist.NAME), [TRACKS_TABLE]))
        with_table = [s for s, have in found if TRACKS_TABLE in have]
        if not with_table:
            return ''
        top = max(stagelist.pak_order(s) for s in with_table)
        for s in with_table:
            if stagelist.pak_order(s) != top:
                continue
            with open(s + '.ucas', 'rb') as f:
                data = f.read().lower()
            if stage_id.encode('ascii').lower() not in data and GAME_ROW in data:
                return os.path.basename(s)
    except (OSError, ValueError, KeyError):
        pass
    return None


def tables_with(game, stage_id):
    """The game closed: the menu tables written again when they have no row for `stage_id` (table_without). Raises
    RemixError when it still isn't there: the game would crash on it."""
    if table_without(game, stage_id) is None:
        return
    cmd = installer(None)
    if not cmd:
        raise RemixError('backend', "the stage isn't in the game's stage list, and the tool that adds it couldn't be had")
    try:
        _run(cmd, ['tables', '--paks', paks(game), '--force'], timeout=900)
        _s, st = _state()
        _tables_written(st, True, force=True)
        _put(st)
    except OSError as e:                             # (the tool not started: said, not a page left "installing")
        raise RemixError('install', str(e)) from None
    bad = table_without(game, stage_id)
    if bad is not None:
        raise RemixError('install', _hidden_by(bad))


def _hidden_by(name):
    """Why a stage still isn't in the stage table the game loads, by the container that has that table (table_without's
    answer), named: another mod's above ours is only the player's to take out (report #806, 27 Dec 2026: a licence test
    that never started, and nothing said which file)."""
    from . import stagelist
    if name and name != stagelist.NAME and not stagelist.REMIXER.match(name):
        return _("another mod's stage list hides it (%s). Take that mod out of the game's ~mods folder, then press DRIVE again.") % name
    return "the stage isn't in the game's stage list (%s)" % (name or 'no list in the game')
