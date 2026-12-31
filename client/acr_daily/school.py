"""SAPPORO TEINE RALLY SCHOOL (uzu's; the user, 17 Dec 2026: PRACTICE > SCHOOL): a mode of its own, not a stage of the
dailies. Its author's package (a zip, ~0.5 GB) holds one script, school-install.ps1, that makes the stage on this PC
from the player's own game and puts it in with the school's own mod; the app gets the package, checks it, runs the script
and shows how far it is (downloads.py, TRACKS), and in the game takes the player to it (ig_practice.py).

The menu tables. The script's stage list is ACR Extra Stages' kit's: zz_acrxs_registry_P, the very name ACR DAILY London's
has, and with another set in ~mods it merges everyone's rows into a zz_acrxs_registry_9999_P, right only for that moment
and level with ACR Remixer's tables. ACR DAILY makes one list for all the sets itself, again each time one changes
(stagelist.py), so the school only has to bring its own rows, under a name of its own (REGISTRY):

    1. every other set's index is set aside for the install (ASIDE: its .utoc renamed, London's table whole): the script
       finds nobody else's tables and puts in its plain one;
    2. 0.9.0 put it in under the kit's name (PLAIN): made again as REGISTRY (a container's id is its name's:
       community.repack_container) and the script's install record told so, its verify / update / uninstall go on
       working. From 0.9.1 the script names it REGISTRY itself and this step is skipped;
    3. the others come back, whatever happened (put_back: also as the app starts, after a crash half way), and the app
       makes its list again (communityui._lists_update).

Who is where. In the school everyone in FREE DRIVE is in one room of the live relay (room(): ROAM), so they see each
other's cars; a driver in a lesson is alone (its cones and its clock are theirs). The school says which in UE4SS.log
(Lessons). The relay tells two stages of one name apart by where they start, 1.5 km at most; the school's own starts are
2.2 km apart (entrance, snow plaza), so in a school room no start is said at all (livelink.feed: the relay then puts
everyone of that name and room together).

Watching it (the user, 17 Dec 2026: "a tv mode where people could watch people in school free roam and also use the
freecam"): WATCH's kind 'school' (watch.py), in ROAM, its FREE CAM first; the game taken to the school by the school's
own card on PROFILE, pressed by the mod (appui.lua cmd "school")."""
import hashlib
import json
import os
import re
import shutil
import subprocess
import threading
import time
import zipfile

from . import cpu, dlfolder, settings, setupprogress
from .i18n import _

NAME = 'SAPPORO TEINE RALLY SCHOOL'
AUTHOR = 'Uzu Rally Lab'                             # (as it is to be named: the user, 17 Dec 2026)
MOD = 'SapporoTeineRallySchool'
TRACK = 'AcrXsUzuSchoolFullForward'                  # (its row in DT_TracksVariants)
LEVEL = 'AcrXsUzuSchool'
# The package: its author's, as they sent it (17 Dec 2026). No address: it isn't public yet (its NOTICE.md: a few files
# derived from the game still to come out of it), so it is only taken from the player's own Downloads folder, when it is
# this very file. With its address here, the app downloads it.
# 0.9.1 (17 Dec 2026, after our notes): its own stage list name (REGISTRY) and ACR_GAME_DIR set by its script itself;
# own_registry and script_env stay for a 0.9.0 install being updated and for safety.
# (0.9.3, uzu 18 Dec 2026: the time attack's clock fixed, lessons stutter less; its installer as 0.9.1's. Hosted by
# ACR Daily on its GitHub releases, uzu's thumbs up the same day: INSTALL downloads it, no private link any more)
# (0.9.4, uzu 19 Dec 2026: school_roads.lua's "surf" after "pts" again, no crash when its stage row is missing. uzu sent
# the 14 changed files; the full zip is 0.9.3's with those over it, every file checked against 0.9.4's school.json)
# (0.9.5, uzu 22 Dec 2026: the game's off-track cut and wrong-way / height respawn, and the camera round the car at the
# start, were off on every stage with the school installed, the dailies' too, since 0.9.0: now in the school only. Made
# as 0.9.4 was, from uzu's 5 changed files)
# (0.9.6, uzu 24 Dec 2026: the snow lessons' tyres right with a stage mod that brings its own database, no run-up from
# behind the start, a fairer off-road rule, fences felt better. Made the same way, from 0.9.5 and uzu's 15 changed files,
# all 580 checked against 0.9.6's school.json. After backing up the count begins again: a second "count (...)" line with no
# "ended" between: the lesson goes on, as Lessons reads it)
# (0.9.7, uzu 28 Dec 2026: acr-ref.exe and acr-additive.exe without Windows' hardware-enforced stack protection, which .NET 9
# and later turn on: AlterEghost's install failed until it was off for them, and for Sando's UaTool.exe, which still has it.
# Not confirmed yet on such a PC. Made the same way, from 0.9.6 and uzu's 4 changed files, all 580 checked)
PACKAGE = {'version': '0.9.7', 'file': 'SapporoTeineRallySchool-0.9.7-acrdaily.zip', 'size': 547738883,
           'sha256': '4b1b9863cca26b934d9362a5f774cc093b2e72bb7ecd6aec10b74dec2653c53a',
           'url': 'https://github.com/khanhonthetrack/acr-daily/releases/download/school-0.9.7/'
                  'SapporoTeineRallySchool-0.9.7-acrdaily.zip'}
SCRIPT = 'school-install.ps1'
RECORD = 'SapporoTeineRallySchool.install.json'      # (in ~mods: what the script put in, with each file's SHA-256)
PLAIN = 'zz_acrxs_registry_P'                        # (the kit's name for a stage list: London's too)
REGISTRY = 'zz_acrxs_uzuschool_registry_P'
GROUP = 'uzuschool'                                  # (its set in stageswitch.GROUPS)
ASIDE = '.acrdaily-aside'
EXTS = ('pak', 'ucas', 'utoc')
FREE_GB = 6                                          # (the script's own 5 GB, and the package unpacked)
# how far each of the script's steps is, of the whole install (31 to 39 s on its author's PC)
STEPS = {'check': 0.12, 'prepare': 0.15, 'host': 0.20, 'stage': 0.35, 'registry': 0.75, 'copy': 0.82}
ROAM = 'school:roam'
TILE_ID = 'UZUSchool'                                # (the school's card on the game's PROFILE page: its MenuButtonId)
CHUNK = 1 << 20
_STOCK = re.compile(r'^(global|pakchunk\d+(optional)?-windows)$', re.I)


class SchoolError(Exception):
    """kind: 'running' (the game is open), 'package' (not here, or not the one expected), 'disk', 'stopped', or the
    script's own code (game_build, ue4ss_missing, old_mod...)."""

    def __init__(self, kind, detail=''):
        super().__init__(detail or kind)
        self.kind, self.detail = kind, detail


# what a build step's own words say when it couldn't reach the internet (retoc fetches the Oodle library the first time)
_OFFLINE = re.compile(r'(?i)oodle|oo2core|https?:|\bdns\b|error sending request|failed to lookup|connection|timed out|certificate')


def why(e):
    """A SchoolError in the player's words."""
    k = getattr(e, 'kind', '')
    if cpu.cant_run(getattr(e, 'detail', '')):
        return cpu.CANT_RUN
    if k in ('build_host', 'build_stage') and not _OFFLINE.search(getattr(e, 'detail', '') or ''):
        # (every failed step said "needs the internet" till 26 Dec 2026, whatever it was: the player looked at their
        # internet and nobody at the log)
        return _("Couldn't make the stage. Press Send diagnostics in SETTINGS, so we can see why.")
    return {'running': _('Close the game first.'), 'game_running': _('Close the game first.'),
            'package': _('The package is not on this PC.'),
            'game_not_found': _("Can't find the game."),
            'game_build': _('Made for another version of the game: wait for a newer school.'),
            'ue4ss_missing': _('The game mod is not in yet: start the app with the game closed, then try again.'),
            'old_mod': _('An older copy of the school is in the game: take out its folder UZUQuickStart first.'),
            'disk': _('%d GB free needed on the game\'s drive.') % FREE_GB,
            'disk_space': _('%d GB free needed on the game\'s drive.') % FREE_GB,
            'stopped': _('Stopped.'),
            'build_host': _("Couldn't make the stage. It needs the internet once, for its tools."),
            'build_stage': _("Couldn't make the stage. It needs the internet once, for its tools.")}.get(
        k, _('Error: %s') % (getattr(e, 'detail', '') or str(e)).splitlines()[0][:160])


# ---------------------------------------------------------------------- what is in the game
def _paks(game):
    return os.path.join(game, 'acr', 'Content', 'Paks')


def _mods(game):
    return os.path.join(_paks(game), '~mods')


def record(game):
    """The script's install record, or None (the school is not in the game)."""
    try:
        with open(os.path.join(_mods(game), RECORD), encoding='utf-8-sig') as f:
            r = json.load(f)
    except (OSError, ValueError, TypeError):
        return None
    return r if isinstance(r, dict) and isinstance(r.get('files'), list) else None


def fingerprint(game):
    """The game's build as its own containers say it: the script's Get-Fingerprint (names and sizes of the .utoc files)."""
    lines = []
    for n in os.listdir(_paks(game)):
        if n.lower().endswith('.utoc') and _STOCK.match(n[:-5]):
            lines.append('%s %d' % (n, os.path.getsize(os.path.join(_paks(game), n))))
    return hashlib.sha256(('\n'.join(sorted(lines)) + '\n').encode('ascii', 'replace')).hexdigest()


def state(game):
    """'none' (not in the game), 'ready', 'update' (a newer package), 'broken' (the game was updated since, or files of it
    are gone: install it again)."""
    r = record(game) if game else None
    if r is None:
        return 'none'
    try:
        if r.get('game_fingerprint') != fingerprint(game):
            return 'broken'
    except OSError:
        return 'broken'
    for f in r['files']:
        p = os.path.join(game, *re.split(r'[\\/]', str(f.get('path') or '')))
        if not os.path.isfile(p) and not os.path.isfile(p + ASIDE):
            return 'broken'
    # (a newer one than this app knows, put in by the school's own installer: up to date, not "update"; uzu, 18 Dec
    # 2026: 0.2.19.14 offered an update over his 0.9.3 and then looked for the 0.9.1 zip)
    return 'ready' if version_key(r.get('version')) >= version_key(PACKAGE['version']) else 'update'


def version_key(v):
    """'0.9.3' -> (0, 9, 3); anything else sorts first."""
    try:
        return tuple(int(x) for x in str(v or '').split('.'))
    except ValueError:
        return ()


VARIANTS = 'Database/Main/TrackSelection/DT_TracksVariants'   # (the table the school's row must be in: stagelist.TABLES)


def table_without_row(game):
    """The game's stage table as it will load it, without the school's row: the name of the container whose
    DT_TracksVariants wins (the highest in the game's load order; tied ones all checked) when it doesn't name TRACK,
    else None. A whole table comes from one container: London's stage list beside the school's with no one list of
    ACR DAILY's for both, or ACR Remixer's menu tables (above every list) made before the school went in, and the
    school's row is gone; starting it then crashed the game on its way there (EXCEPTION_ACCESS_VIOLATION reading
    0x0, a player on 0.2.21, 18 Dec 2026; Uzu Rally Lab's "no row AcrXsUzuSchoolFullForward"). The rows' names are
    plain in each container's .ucas. Not known (no game, a file not read): None."""
    from . import stagelist
    if not game:
        return None
    try:
        found = stagelist.carriers(game) + stagelist.launcher_paks(game)
        if stagelist.present(game):
            found.append((os.path.join(_mods(game), stagelist.NAME), [VARIANTS]))
        with_table = [s for s, have in found if VARIANTS in have]
        if not with_table:
            return None
        top = max(stagelist.pak_order(s) for s in with_table)
        for s in with_table:
            if stagelist.pak_order(s) != top:
                continue
            with open(s + '.ucas', 'rb') as f:
                if TRACK.encode('ascii') not in f.read():
                    return os.path.basename(s)
        return None
    except (OSError, ValueError, KeyError):
        return None


def is_track(track):
    """Is this the school, as the game's telemetry names it: its place and its variant ("Hokkaido Japan Rally School (Free
    Drive)"), cut short at 32 letters?"""
    s = re.sub(r'[^a-z0-9]+', ' ', str(track or '').lower()).strip()
    return s.startswith('hokkaido japan rally school') or 'sapporo teine' in s


# ---------------------------------------------------------------------- the package
def _sha(path, stop=None, tell=None):
    h, done, total = hashlib.sha256(), 0, max(1, os.path.getsize(path))
    with open(path, 'rb') as f:
        for b in iter(lambda: f.read(CHUNK), b''):
            if stop is not None and stop.is_set():
                raise SchoolError('stopped')
            h.update(b)
            done += len(b)
            if tell:
                tell(done / total)
    return h.hexdigest()


def _cache():
    return dlfolder.path('community', PACKAGE['file'])


LOCAL_NAMES = ('Downloads', 'Download', 'Pobrane', 'Téléchargements', 'Descargas', 'Transferências', 'Letöltések',
               'Scaricati', 'ダウンロード', '下载', '下載')


def downloads_dirs():
    """The player's Downloads folders: Windows' own (it can be moved: another drive, OneDrive...) and the usual one."""
    out = []
    try:
        import ctypes
        from ctypes import wintypes
        guid = (ctypes.c_ubyte * 16).from_buffer_copy(        # FOLDERID_Downloads {374DE290-123F-4565-9164-39C4925E467B}
            bytes.fromhex('90E24D373F126545916439C4925E467B'))
        p = ctypes.c_wchar_p()
        if ctypes.windll.shell32.SHGetKnownFolderPath(ctypes.byref(guid), 0, None, ctypes.byref(p)) == 0:
            out.append(p.value)
            ctypes.windll.ole32.CoTaskMemFree(p)
    except Exception:
        pass
    home = os.environ.get('USERPROFILE') or os.path.expanduser('~')
    # (Windows names it in the player's language in Explorer: "Pobrane" is Downloads in Polish; a folder of that name
    # made by hand is looked in too, and the same in OneDrive)
    for base in (home, os.path.join(home, 'OneDrive')):
        out += [os.path.join(base, n) for n in LOCAL_NAMES]
    seen, dirs = set(), []
    for d in out:
        k = os.path.normcase(os.path.abspath(d)) if d else None
        if k and k not in seen and os.path.isdir(d):
            seen.add(k)
            dirs.append(d)
    return dirs


def _named():
    """Every file in Downloads named like the school's package (a browser's "... (1).zip" too, or one still downloading:
    .crdownload, .part), newest first."""
    out = []
    for d in downloads_dirs():
        try:
            names = os.listdir(d)
        except OSError:
            continue
        for n in names:
            if n.lower().startswith('sapporoteinerallyschool') and n.lower().endswith(('.zip', '.crdownload', '.part')):
                p = os.path.join(d, n)
                try:
                    out.append((os.path.getmtime(p), p))
                except OSError:
                    pass
    return [p for _t, p in sorted(out, reverse=True)]


def found():
    """The package's zip on this PC (the app's own download, or in the player's Downloads folder, wherever Windows has
    it, under its name or as a browser renamed it: "... (1).zip"), by its size (its SHA-256 is checked before it is
    used), or None. (A tester's friend, 17 Dec 2026: the zip in Downloads, the school not shown.)"""
    for p in [_cache()] + [x for x in _named() if x.lower().endswith('.zip')]:
        try:
            if os.path.getsize(p) == PACKAGE['size']:
                return p
        except OSError:
            pass
    return None


def near_miss():
    """A zip named like the school's in Downloads that is not this package (a download cut short, another version):
    (its path, its size) to say so, or None."""
    if found():
        return None
    for p in _named():
        try:
            return p, os.path.getsize(p)
        except OSError:
            pass
    return None


def available():
    """Can it be installed from here: the package is on this PC, or the app knows where to get it."""
    return bool(PACKAGE.get('url') or found())


def _drop(p):
    try:
        os.remove(p)
    except OSError:
        pass


def _fetch(stop, tell):
    """The package downloaded into the app's folder (its address set only)."""
    import urllib.request
    from . import USER_AGENT
    dst = _cache()
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    req = urllib.request.Request(PACKAGE['url'], headers={'User-Agent': USER_AGENT})
    done = 0
    try:
        with urllib.request.urlopen(req, timeout=30) as r, open(dst + '.part', 'wb') as out:
            for b in iter(lambda: r.read(CHUNK), b''):
                if stop.is_set():
                    raise SchoolError('stopped')
                done += len(b)
                if done > PACKAGE['size']:
                    raise SchoolError('package', 'bigger than it should be')
                out.write(b)
                tell(done / PACKAGE['size'])
        os.replace(dst + '.part', dst)
    except OSError as e:
        raise SchoolError('package', str(e))
    finally:
        try:
            os.remove(dst + '.part')
        except OSError:
            pass
    return dst


# ---------------------------------------------------------------------- the other sets' tables set aside
def set_aside(game):
    """Every other set's stage list out of the script's sight: its index renamed (the script looks at *.utoc only), and
    London's, whose name the script's own would take, whole. -> the files renamed, as they were named."""
    from . import stagelist
    mine = {os.path.basename(str(f.get('path') or '')).lower() for f in (record(game) or {}).get('files') or ()}
    names = [os.path.basename(s) for s, _t in stagelist.carriers(game) + stagelist.launcher_paks(game)
             if os.path.dirname(s) == _mods(game)]
    if stagelist.present(game):
        names.append(stagelist.NAME)
    gone = []
    for n in names:
        if (n + '.utoc').lower() in mine:
            continue                                     # (the school's own, from the last install: the script's to change)
        for x in (EXTS if n.lower() == PLAIN.lower() else ('utoc',)):
            p = os.path.join(_mods(game), '%s.%s' % (n, x))
            if os.path.isfile(p):
                os.replace(p, p + ASIDE)
                gone.append(p)
    return gone


def put_back(game):
    """Whatever set_aside renamed back in its place (after the install, and as the app starts: one cut short). -> how many."""
    n = 0
    try:
        names = os.listdir(_mods(game))
    except (OSError, TypeError):
        return 0
    for x in names:
        if x.endswith(ASIDE):
            p = os.path.join(_mods(game), x)
            try:
                os.replace(p, p[:-len(ASIDE)])
                n += 1
            except OSError:
                pass
    return n


def own_registry(game, retoc, run=None):
    """The school's stage list, just put in under the kit's name, made again under REGISTRY, and the script's record told."""
    from . import community
    r = record(game)
    if r is None:
        raise SchoolError('error', 'no install record')
    parts = {x: os.path.join(_mods(game), '%s.%s' % (PLAIN, x)) for x in EXTS}
    if not all(os.path.isfile(p) for p in parts.values()):
        raise SchoolError('build_registry', "the school's stage list is not where it should be")
    # (the app's own retoc first, the one its stage list is made with, its Oodle already fetched; else the package's,
    # which fetches it again: the script's copy of the kit, where it was fetched, is gone by now)
    from . import stagelist
    try:
        mine = stagelist.tools(None, game)
    except Exception:
        mine = None
    tools = mine if mine and mine.get('retoc') else {'retoc': retoc}
    if not community.repack_container(game, parts, PLAIN, REGISTRY, tools=tools, run=run):
        raise SchoolError('build_registry', "the school's stage list couldn't be made")
    for x, p in parts.items():
        os.replace(p, os.path.join(_mods(game), '%s.%s' % (REGISTRY, x)))
    for f in r['files']:
        stem, _dot, x = os.path.basename(str(f['path']).replace('\\', '/')).rpartition('.')
        if stem.lower() == PLAIN.lower():
            p = os.path.join(_mods(game), '%s.%s' % (REGISTRY, x))
            f.update(path=f['path'][:-len(stem + '.' + x)] + REGISTRY + '.' + x, sha256=_sha(p), size=os.path.getsize(p))
    r['registry'] = REGISTRY
    dst = os.path.join(_mods(game), RECORD)
    with open(dst + '.tmp', 'w', encoding='utf-8') as f:
        json.dump(r, f, indent=1)
    os.replace(dst + '.tmp', dst)


# ---------------------------------------------------------------------- its script
def _powershell():
    return os.path.join(os.environ.get('SystemRoot') or r'C:\Windows', 'System32', 'WindowsPowerShell', 'v1.0',
                        'powershell.exe')


def script_env(game, work=None):
    """The script's environment. ACR_GAME_DIR: the kit's stage build opens the game a second time with no --game, from
    that variable alone, and stopped with "The game directory could not be found" where it isn't set (the in-game test,
    17 Dec 2026, a game in D:\\SteamLibrary: its author's PC has it set): the kit's own view of the game's stock
    containers, which it makes before that step (mods/common/vanilla.ps1, build-custom.ps1: work\\acr\\additive\\vanilla),
    so no mod is read in. PSModulePath: not PowerShell 7's (an app started from it): Windows PowerShell 5.1 then finds
    none of its own commands (Get-FileHash, at the copy)."""
    env = {k: v for k, v in os.environ.items() if k.upper() != 'PSMODULEPATH'}
    root = work or os.path.join(game, '_SapporoTeineSchool_work')
    env['ACR_GAME_DIR'] = os.path.join(root, 'kit', 'work', 'acr', 'additive', 'vanilla')
    return env


def run_script(pkg, action, game, work=None, on=None, popen=subprocess.Popen):
    """school-install.ps1 run on this game; on(event) for each line it says. -> its last word ('result'). Raises
    SchoolError with its code."""
    cmd = [_powershell(), '-NoProfile', '-NonInteractive', '-ExecutionPolicy', 'Bypass', '-File', os.path.join(pkg, SCRIPT),
           '-Action', action, '-Game', game, '-Json'] + (['-Work', work] if work else [])
    p = popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, cwd=pkg, env=script_env(game, work),
              creationflags=0x08000000 if os.name == 'nt' else 0)
    last, said, heard, hung = None, '', [0], []

    def watch():
        quiet = setupprogress.Quiet()
        while p.poll() is None:
            if quiet.hung(heard[0]):
                hung.append(True)
                setupprogress.end(p)
                return
            time.sleep(1.0)
    if hasattr(p, 'poll'):
        threading.Thread(target=watch, daemon=True).start()
    for raw in p.stdout:
        heard[0] += 1
        line = raw.decode('utf-8', 'replace').strip()
        try:
            ev = json.loads(line)
        except ValueError:
            said = line or said
            continue
        if isinstance(ev, dict):
            if ev.get('event') == 'result':
                last = ev
            elif on is not None:
                on(ev)
    code = p.wait()
    if last is None:
        raise SchoolError('error', _('%s stopped answering.') % SCRIPT if hung else said or 'the installer stopped (%s)' % code)
    if not last.get('ok'):
        raise SchoolError(str(last.get('code') or 'error'), str(last.get('text') or ''))
    return last


def _kept():
    """The script and its version file, kept to take the school out again (the package itself goes after the install)."""
    return os.path.join(settings.DIR, 'school')


def _build(game):
    return os.path.join(os.path.splitdrive(os.path.abspath(game))[0] + os.sep, 'ACRDaily-build', 'school')


def _running():
    from . import community
    return community.game_running()


def _keep_log(work, failed=None):
    """The script's build log kept in the app's logs (school-install.log) before its scratch folder goes: why a build
    failed is in it (the kit's own tools' words). The script removes its own scratch folder; a failed one's log it copies
    beside itself first (school-install.failed.log, in the package unpacked). failed: the SchoolError it ended in, kept
    on its own when the script left no log (a build that stopped with no error, a full disk)."""
    src = None
    for d, _dirs, names in os.walk(os.path.join(work, 'package')):
        if 'school-install.failed.log' in names:
            src = os.path.join(d, 'school-install.failed.log')
            break
    if src is None and (failed is None or failed.kind == 'stopped'):
        return
    keep = os.path.join(settings.DIR, 'logs', 'school-install.log')
    try:
        os.makedirs(os.path.dirname(keep), exist_ok=True)
        if src is not None:
            shutil.copy2(src, keep)
        else:
            with open(keep, 'w', encoding='utf-8') as f:
                f.write('%s  %s: %s\n' % (time.strftime('%Y-%m-%d %H:%M:%S'), failed.kind, failed.detail))
    except OSError:
        pass


def others_on(game):
    """The other stage sets in the game now (not parked): [group]."""
    from . import stageswitch
    return [g for g, s in stageswitch.state(game).items() if s == 'on' and g != GROUP]


def list_tools(game, tools_url, tell=None):
    """Sando's tools, which make ACR DAILY's one list for all the sets (stagelist.py), on this PC before the school goes
    in beside another set: fetched if they aren't. Without them there is no such list, the school's table and the other
    set's (London's zz_acrxs_registry_P) are both in ~mods, a whole table comes from one container, and the school's rows
    were gone: travel to it crashed the game ("no row AcrXsUzuSchoolFullForward", Uzu Rally Lab, 18 Dec 2026, a clean
    game with London). -> whether they are here."""
    from . import community, stagelist
    if stagelist.tools(None, game):
        return True
    if not tools_url or not stagelist.supported(game):
        return False
    try:
        community.registry_tools(game, {'tools': tools_url}, (lambda w: tell(w, 0.08)) if tell else None)
        return True
    except Exception:                                    # (no internet, a 404: the app then shows the school alone)
        return False


def install(game, tell=None, stop=None, popen=subprocess.Popen, run=None, tools_url=None):
    """The school put in the game: the package found (or had), checked, unpacked on the game's drive, its script run with
    the other sets' tables aside, its stage list given its own name. tell(words, fraction). tools_url: where Sando's
    tools come from (list_tools), when another set is in the game."""
    tell = tell or (lambda _w, _f: None)
    stop = stop or threading.Event()
    if not game:
        raise SchoolError('game_not_found')
    if _running():
        raise SchoolError('running')
    put_back(game)
    work, failed = _build(game), None
    try:
        os.makedirs(work, exist_ok=True)
        if shutil.disk_usage(work).free < FREE_GB * 1e9:
            raise SchoolError('disk')
        z = found()
        if z is None:
            if not PACKAGE.get('url'):
                raise SchoolError('package')
            z = _fetch(stop, lambda f: tell(_('Downloading…'), 0.05 * f))
        if _sha(z, stop, lambda f: tell(_('Checking the package…'), 0.05 + 0.03 * f)) != PACKAGE['sha256']:
            if z == _cache():
                _drop(z)                           # (the app's own download, spoilt: fetched afresh next time)
            raise SchoolError('package', 'not the package expected')
        root = os.path.join(work, 'package')
        shutil.rmtree(root, ignore_errors=True)
        tell(_('Unpacking…'), 0.08)
        with zipfile.ZipFile(z) as f:
            f.extractall(root)
        pkg = next((d for d in [root] + [os.path.join(root, n) for n in os.listdir(root)]
                    if os.path.isfile(os.path.join(d, SCRIPT))), None)
        if pkg is None:
            raise SchoolError('package_incomplete')
        if stop.is_set():
            raise SchoolError('stopped')
        os.makedirs(_kept(), exist_ok=True)
        for n in (SCRIPT, 'school.json'):
            shutil.copy2(os.path.join(pkg, n), os.path.join(_kept(), n))

        def on(ev):
            if ev.get('event') == 'step':
                tell(_('Making the stage on your PC…') if ev.get('id') != 'copy' else _('Installing…'),
                     STEPS.get(ev.get('id'), 0.12))
        if others_on(game):
            list_tools(game, tools_url, tell)
        from . import stagelist
        try:
            mine = [os.path.dirname((stagelist.tools(None, game) or {}).get('retoc') or '')]
        except Exception:
            mine = []
        cpu.plain_oodle(pkg, stagelist._paks(game), [d for d in mine if d])       # (issue #218)
        if _running():
            raise SchoolError('running')
        # (from here on the game's folder changes: no stopping half way, under a minute)
        set_aside(game)
        try:
            got = run_script(pkg, 'install', game, os.path.join(work, 'work'), on, popen)
            if (record(game) or {}).get('registry') == PLAIN:
                tell(_('Installing…'), 0.95)
                own_registry(game, os.path.join(pkg, 'kit', 'work', 'bin', 'bin', 'retoc.exe'), run)
        finally:
            put_back(game)
        tell(_('Installing…'), 1.0)
        if z == _cache():
            _drop(z)                               # (the app's own download: in the game now, 553 MB not kept)
        return got
    except SchoolError as e:
        failed = e
        raise
    except (zipfile.BadZipFile, OSError) as e:
        failed = SchoolError('error', str(e))
        raise failed
    finally:
        put_back(game)
        _keep_log(work, failed)
        shutil.rmtree(work, ignore_errors=True)
        try:
            os.rmdir(os.path.dirname(work))
        except OSError:
            pass


def uninstall(game, popen=subprocess.Popen):
    """Taken out by its own script (the player's progress and options stay, as it does)."""
    if _running():
        raise SchoolError('running')
    if record(game) is None:
        return False
    if not os.path.isfile(os.path.join(_kept(), SCRIPT)):
        raise SchoolError('package', 'install it again first')
    put_back(game)
    run_script(_kept(), 'uninstall', game, popen=popen)
    return True


# ---------------------------------------------------------------------- in a lesson, or driving freely
_LESSON = re.compile(r'\[UZUQS\] SCHOOL (\S+) (.*)')
_LEFT = re.compile(r'\[UZUQS\] (?:LEAVING the stage|MENU exit|STATE (?:menu|setup|travel))')
# the school's own replay of a lesson (its briefing before the lesson, or a run watched again): "REPLAY plays T1: ..."
# as it starts, "REPLAY over: ..." as it ends; it plays before the lesson's "count (n cones laid)"
_REPLAY = re.compile(r'\[UZUQS\] REPLAY (plays|over)\b')
# its own menu over the stage (17 Dec 2026, in the game: "MENU open (from driving)" as it comes up, "MENU trees far off: 26
# restored" as it goes, whichever way: RESUME DRIVE, DRIVE FROM HERE, a plaza, a lesson)
_MENU_ON = re.compile(r'\[UZUQS\] MENU open\b')
_MENU_OFF = re.compile(r'\[UZUQS\] (?:MENU (?:closed|trees far off|RESUME DRIVE|DRIVE FROM HERE)|LEAVING the stage)')
# the weather and the time of day set on the stage (its Main.lua set_weather / set_time: the WEATHER & TIME page, a
# lesson's own): "WEATHER clear" (clear, overcast, drizzle = LIGHT RAIN, rain, fog), "TIME 12:30"; SCHOOL DAILY counts in
# the day's only (the user, 18 Dec 2026)
_WEATHER = re.compile(r'\[UZUQS\] WEATHER (\w+)$')
_TIME = re.compile(r'\[UZUQS\] TIME (\d\d):(\d\d)$')
# the game's clock on the school's level, as ACR Daily's mod logs it when its minute changes (drive.lua school_daytime):
# the school says TIME only for a time picked, a run in its own start time went without one (20 Dec 2026)
_DAYTIME = re.compile(r'\[ACRDailyGhosts\] DAYTIME (\d\d):(\d\d)$')
# the weather the school's session starts in (its config.txt weather=, the game's weather types): until one is picked
_CFG_WEATHER = {'0': 'clear'}


class Lessons:
    """Whether the player is in a lesson, from the school's own lines in UE4SS.log, read on from where it was last:
    "SCHOOL T1 <mode> (12 cones laid)" as one is set out, "SCHOOL T1 ended (<why>)" as it is over. Nothing said (another
    version of the school, a log that can't be read): not in one."""
    LOOK_S = 0.3

    def __init__(self, path=None):
        self.path, self.at, self.lesson, self._looked = path, None, None, -1e9
        self.menu = False                    # (the school's own menu over the stage: _MENU_ON / _MENU_OFF)
        self.replay = False                  # (the school's own replay playing: _REPLAY)
        self.weather = None                  # the weather last set on the stage ('clear'...), None: not said
        self.clock = None                    # the time of day last set (minutes from midnight), None: not said

    def feed(self, text):
        for line in text.splitlines():
            line = line.rstrip()
            w = _WEATHER.search(line)
            if w:
                self.weather = w.group(1)
            tm = _TIME.search(line) or _DAYTIME.search(line)
            if tm:
                self.clock = int(tm.group(1)) * 60 + int(tm.group(2))
            if _LEFT.search(line) and 'LEAVING' in line:
                self.weather = self.clock = None         # (the stage left: the next one's set afresh)
            r = _REPLAY.search(line)
            if r:
                self.replay = r.group(1) == 'plays'
            if _MENU_ON.search(line):
                self.menu = True
            elif _MENU_OFF.search(line):
                self.menu = False
            m = _LESSON.search(line)
            if m:
                ident, rest = m.groups()
                if rest.startswith('ended'):
                    self.lesson = None
                elif 'cones laid' in rest or rest.startswith('running') or 'released, the count' in rest:
                    self.lesson = ident
            elif _LEFT.search(line):
                self.lesson = None
                self.replay = False

    def look(self, now=None):
        now = time.monotonic() if now is None else now
        if not self.path or now - self._looked < self.LOOK_S:
            return self.lesson
        self._looked = now
        try:
            n = os.path.getsize(self.path)
            if self.at is None or n < self.at:           # (the first look, or the game started again)
                self.at, self.lesson, self.menu, self.replay = max(0, n - 256 * 1024), None, False, False
            if n > self.at:
                with open(self.path, 'rb') as f:
                    f.seek(self.at)
                    data = f.read(1 << 20)
                whole = data.rfind(b'\n') + 1            # (a line half written: the next look)
                self.at += whole
                self.feed(data[:whole].decode('utf-8', 'replace'))
        except OSError:
            pass
        return self.lesson


# ---------------------------------------------------------------------- the app's side
def on_stage(app):
    """Is the player on the school's stage now (the telemetry names it)?"""
    f = getattr(app, 'last_frame', None)
    return bool(f is not None and is_track(getattr(f, 'track', None)))


def _lesson(app):
    ls = app.__dict__.get('_school_lessons') if hasattr(app, '__dict__') else None
    if ls is None:
        from .modinstall import game_dir
        try:
            g = game_dir()
        except Exception:
            g = None
        ls = Lessons(os.path.join(g, 'acr', 'Binaries', 'Win64', 'ue4ss', 'UE4SS.log') if g else None)
        app._school_lessons = ls
    return ls.look()


def conditions(app):
    """(weather, time of day in minutes) last set on the school's stage, as its log says; (None, None) not known."""
    try:
        _lesson(app)
    except Exception:
        return None, None
    ls = app.__dict__.get('_school_lessons') if hasattr(app, '__dict__') else None
    weather = getattr(ls, 'weather', None)
    if weather is None and getattr(ls, 'path', None):
        weather = start_weather(os.path.join(os.path.dirname(ls.path), 'Mods', 'SapporoTeineRallySchool', 'config.txt'))
    return weather, getattr(ls, 'clock', None)


def start_weather(cfg):
    """The weather the school's session starts in, from its config.txt (weather=0: 'clear'); None when not known. A
    run with none picked on its WEATHER & TIME page is driven in it (no line in the log says so)."""
    try:
        with open(cfg, encoding='utf-8-sig') as f:
            for line in f:
                k, _sep, v = line.strip().partition('=')
                if k.strip() == 'weather':
                    return _CFG_WEATHER.get(v.strip())
    except OSError:
        pass
    return None


def menu_open(app):
    """The school's own menu up over the stage now (its log says so): nothing of ours over it (the user, 17 Dec 2026:
    "When in the menu of the school, hide all our menus ... Only show in the free drive mode")"""
    if not on_stage(app):
        return False
    _lesson(app)
    return bool(getattr(app.__dict__.get('_school_lessons'), 'menu', False))


def room(app):
    """The relay's room for a player on the school's stage: everyone's in free drive, one of their own in a lesson."""
    if _lesson(app):
        return 'school:%s' % (re.sub(r'\D', '', str((getattr(app, 's', None) or {}).get('steamId') or '')) or 'alone')
    return ROAM


def opts(s):
    """settings['school']: 'cars': the others' cars shown in free drive (on), whatever the ghost cars' own switch."""
    o = s.setdefault('school', {}) if isinstance(s, dict) else {}
    o.setdefault('cars', True)
    return o


def roaming(app):
    """Driving freely in the school with the others' cars on: they are shown (ghostui)."""
    return on_stage(app) and bool(opts(getattr(app, 's', {}))['cars']) and room(app) == ROAM


class School:
    """The app's: installing (downloads.py), who is there now (the relay's /live/who)."""
    WHO_S = 10.0

    def __init__(self, app):
        self.app = app
        self.busy, self.frac, self.error = None, None, None   # (its words while it goes; why it failed)
        self._stop = threading.Event()
        self.who, self.who_at = None, -1e9                    # [{name, car}] or None (not known: an older relay)
        self._asking = False
        self._st = (None, -1e9)
        self._have = (False, -1e9)

    def game(self):
        g = getattr(self.app, '_community_game', None)
        if g:
            return g
        from .modinstall import game_dir
        try:
            return game_dir()
        except Exception:
            return None

    def state(self, now=None):
        """state(), looked at every 5 s at most (the pages ask ten times a second)."""
        now = time.monotonic() if now is None else now
        if now - self._st[1] > 5.0:
            self._st = (state(self.game()), now)
        return self._st[0]

    def ready(self):
        return self.state() in ('ready', 'update')

    def unlocked(self, now=None):
        """Shown to this player at all: in the game (or was), being installed, or its zip on this PC. Else COMING SOON
        (the user, 17 Dec 2026: "just write COMING SOON. But if someone actually has the zip from google drive they can
        click it"). The zip looked for every 5 s at most."""
        if self.busy or self.error or self.state(now) != 'none':
            return True
        now = time.monotonic() if now is None else now
        if now - self._have[1] > 5.0:
            self._have = (bool(available() or near_miss()), now)
        return self._have[0]

    def _do(self, words, fn, show=False):
        if self.busy:
            return
        self.busy, self.frac, self.error = words, None, None
        self._stop.clear()

        def go():
            try:
                fn()
            except SchoolError as e:
                self.error = None if e.kind == 'stopped' else why(e)
            except Exception as e:                            # (never the app's end)
                self.error = why(SchoolError('error', str(e)))
            finally:
                self.busy, self.frac, self._st = None, None, (None, -1e9)
                from .app import ui
                shown = getattr(self.app, '_show_installed', None)
                lists = getattr(self.app, '_lists_update', None)
                if show and shown is not None and self.state() != 'none':
                    # (in the game with the others, one list for all, or, with no way to make that list here, alone:
                    # two stage lists side by side, the school's rows were lost, Uzu Rally Lab, 18 Dec 2026)
                    ui(self.app.root, lambda: shown(GROUP))
                elif lists is not None:                       # (one list for all the sets, with or without the school)
                    ui(self.app.root, lambda: lists(force=True))
        threading.Thread(target=go, daemon=True, name='school').start()

    def _tools_url(self):
        f = getattr(self.app, '_tools_url', None)
        try:
            return f() if f is not None else None
        except Exception:
            return None

    def install(self):
        def tell(words, frac):
            self.busy, self.frac = words, frac
        self._do(_('Checking the package…'),
                 lambda: install(self.game(), tell, self._stop, tools_url=self._tools_url()), show=True)

    def uninstall(self):
        self._do(_('Uninstalling…'), lambda: uninstall(self.game()))

    def can_stop(self):
        return bool(self.busy) and (self.frac is None or self.frac < STEPS['check'])

    def stop(self):
        self._stop.set()

    def refresh_who(self, now=None):
        """Who is driving freely in the school now, asked in a thread every WHO_S."""
        now = time.monotonic() if now is None else now
        if self._asking or now - self.who_at < self.WHO_S:
            return
        from . import ghostcars
        url = ((self.app.s.get('ghostCars') or {}).get('liveServer') or ghostcars.LIVE_SERVER)
        url = os.environ.get('ACR_DAILY_LIVE_SERVER') or ghostcars.live_server(url)
        if not url.startswith(('ws://', 'wss://')):
            return
        self.who_at, self._asking = now, True

        def go():
            import urllib.request
            from . import USER_AGENT
            try:
                req = urllib.request.Request(who_url(url), headers={'User-Agent': USER_AGENT})
                with urllib.request.urlopen(req, timeout=8) as r:
                    d = json.loads(r.read(64 * 1024).decode('utf-8'))
                self.who = [{'name': str(x.get('name') or '')[:32], 'car': str(x.get('car') or '')[:48]}
                            for x in d.get('drivers') or () if isinstance(x, dict)]
            except Exception:                                 # (an older relay, or none: not known)
                self.who = None
            finally:
                self._asking = False
        threading.Thread(target=go, daemon=True, name='school-who').start()


def who_url(live):
    """The relay's list of who is in ROAM (relay.py GET /who?room=), from its WebSocket address (wss://host:port/live)."""
    from urllib.parse import urlsplit, urlunsplit
    u = urlsplit(live)
    return urlunsplit(('https' if u.scheme == 'wss' else 'http', u.netloc, '/who', 'room=' + ROAM, ''))


def of(app):
    """The app's School (made once)."""
    sc = getattr(app, 'school', None)
    if sc is None:
        sc = app.school = School(app)
        try:
            if sc.game() and not _running():
                put_back(sc.game())                           # (an install cut short: the other sets' tables back)
        except Exception:
            pass
    return sc
