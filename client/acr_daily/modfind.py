"""FIND MODS ON THIS PC (MY MODS, 26 Dec 2026, the user: "do some searching to find mods, if they already installed somewhere but the
app cant find it"). What the game can load the app sees already (all of Paks: community.stage_packs, modhealth.others). This looks where
the game doesn't: downloads never put in, files in another folder of the game, a second copy of the game, Vortex, a folder the player
picks; and says which mods are switched off in ACR Launcher. Only looks: nothing is moved, deleted or sent, and nothing goes in by itself.

Other Unreal games' mods have the same kinds of files. One of this game's names the game's own folder, acr, in its index (OURS), so
any without it is left out."""
import glob
import hashlib
import os
import re
import subprocess
import threading
import zipfile

from . import acrlauncher, addmod, community, dlfolder, liveries, modhealth, modinstall, stageswitch, tcstage

EXTS = modhealth.EXTS
ARCHIVES = community.ARCHIVES
OURS = re.compile(rb'\x04\x00\x00\x00acr\x00|\.\./\.\./\.\./acr/')       # (a folder's name as Unreal writes it: its length, then it)
PAK_TAIL = 4 << 20                       # (a .pak on its own: its index is at its end)
DEPTH = 4                                # folders into Downloads, Desktop, Documents
DEEP = 12                                # ... into the game's, Vortex's and a picked one
FOLDERS_MAX = 40000                      # looked at, at most
ARCHIVE_MAX = 3 << 30                    # a .7z or .rar bigger than this isn't opened to look (it is unpacked for that)
ARCHIVE_S = 120
NAMED = re.compile(r'(?<![a-z])(acr|assetto|rally|mods?)(?![a-z])', re.I)      # a drive's own folders worth a look
SKIP = {'node_modules', '$recycle.bin', 'system volume information', 'windows', acrlauncher.OFF_DIR.lower()}


def _norm(p):
    return os.path.normcase(os.path.normpath(p))


def _inside(p, folder):
    return (_norm(p) + os.sep).startswith(_norm(folder).rstrip(os.sep) + os.sep)


def _paks(game):
    return os.path.join(game, 'acr', 'Content', 'Paks')


def _drives():
    from .stageexport import _fixed_drives
    return _fixed_drives()


def _libraries():
    out = []
    for steam in modinstall._steam_dirs():
        out += [x for x in modinstall.libraries(steam) if x not in out]
    return out


def places(game):
    """[(folder, how deep, its kind)]: 'game' (this game's folder, in none of the places it loads mods from), 'copy' (another copy of the
    game), 'vortex', 'downloads'."""
    out = [(game, DEEP, 'game')]
    roots = [os.path.join(x, 'steamapps', 'common') for x in _libraries()]
    roots += [os.path.join(d, n, 'steamapps', 'common') for d in _drives() for n in ('SteamLibrary', 'Steam', os.path.join('Games', 'Steam'))]
    for r in roots:
        try:
            names = os.listdir(r)
        except OSError:
            continue
        for n in names:
            p = os.path.join(r, n)
            if os.path.isdir(_paks(p)) and _norm(p) != _norm(game):
                out.append((_paks(p), DEEP, 'copy'))
    roaming = os.environ.get('APPDATA')
    if roaming:
        out += [(p, DEEP, 'vortex') for p in sorted(glob.glob(os.path.join(glob.escape(roaming), 'Vortex', '*', 'mods')) +
                                                    glob.glob(os.path.join(glob.escape(roaming), 'Vortex', 'downloads')))]
    out += [(p, DEPTH, 'downloads') for p, _d in community.download_places()]
    for d in _drives():
        try:
            out += [(os.path.join(d, n), DEPTH, 'downloads') for n in sorted(os.listdir(d)) if NAMED.search(n) and os.path.isdir(os.path.join(d, n))]
        except OSError:
            pass
    return out


def _walk(root, depth, skip, stop, seen):
    """(folder, its files' names) of root and the ones in it: each folder once, no links followed."""
    stack = [(root, 0)]
    while stack and not stop() and len(seen) < FOLDERS_MAX:
        d, n = stack.pop()
        key = _norm(d)
        if key in seen or any(_inside(d, s) for s in skip):
            continue
        seen.add(key)
        files = []
        try:
            with os.scandir(d) as it:
                for e in it:
                    try:
                        if e.is_symlink():
                            continue
                        if e.is_dir(follow_symlinks=False):
                            low = e.name.lower()
                            if n < depth and low not in SKIP and not low.startswith(('.', 'acrdaily')):
                                stack.append((e.path, n + 1))
                        else:
                            files.append(e.name)
                    except OSError:
                        pass
        except OSError:
            continue
        yield d, files


def _what(data):
    """What an index says is in it -> (this game's?, {its stages' ids}, {its cars'})."""
    return (OURS.search(data) is not None, {m.decode() for m in community._PACENOTE.findall(data)},
            {m.decode().lower() for m in community._BLUEPRINT.findall(data)})


def _read(path, tail=0):
    try:
        size = os.path.getsize(path)
        if not tail and size > community.PACK_MAX:
            return b''
        with open(path, 'rb') as f:
            if tail and size > tail:
                f.seek(size - tail)
            return f.read()
    except OSError:
        return b''


def _seven(archive, args):
    seven = liveries.seven_zip()
    if not seven:
        return b''
    try:
        r = subprocess.run([seven, *args, '-p-', archive] + (['*.utoc', '-r'] if args[0] == 'e' else []), stdin=subprocess.DEVNULL,
                           stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=ARCHIVE_S,
                           creationflags=0x08000000 if os.name == 'nt' else 0)
        return r.stdout if r.returncode == 0 else b''
    except (OSError, subprocess.SubprocessError):
        return b''


def _archive(path):
    """An archive's containers -> ({name in small letters}, their indexes, its .tcacr stages' digests or None), or None: no mod in it."""
    builds = set()
    try:
        if path.lower().endswith('.zip'):
            with zipfile.ZipFile(path) as z:
                infos = z.infolist()
                if len(infos) > addmod.MAX_FILES:
                    return None
                names = [i.filename for i in infos]
                for i in infos:
                    if i.filename.lower().endswith('.' + addmod.STAGE) and not i.flag_bits & 1:
                        with z.open(i) as f:
                            builds.add(_digest(f))
                data = [z.read(i) for i in infos if i.filename.lower().endswith('.utoc') and i.file_size <= community.PACK_MAX and not i.flag_bits & 1]
        else:
            if os.path.getsize(path) > ARCHIVE_MAX:
                return None
            names = [x[7:].strip() for x in _seven(path, ['l', '-slt', '-ba', '-sccUTF-8']).decode('utf-8', 'replace').splitlines() if x.startswith('Path = ')]
            data = [_seven(path, ['e', '-so', '-bd'])] if any(n.lower().endswith('.utoc') for n in names) else []
    except (OSError, ValueError, RuntimeError, NotImplementedError, zipfile.BadZipFile, zipfile.LargeZipFile, MemoryError):
        return None
    base = [re.split(r'[\\/]', n)[-1].lower() for n in names]
    stems = {n.rsplit('.', 1)[0] for n in base if n.endswith('.utoc')}
    build = any(n.endswith('.' + addmod.STAGE) for n in base)
    return (stems, data, builds if build else None) if stems or build else None


def in_game(game):
    """What is in the game already, on, hidden or switched off -> ({its containers' names}, {stage keys}, {cars})."""
    names, stages, cars = set(), set(), set()
    for root in (_paks(game), os.path.join(game, acrlauncher.OFF_DIR)):
        for d, _dirs, files in os.walk(root):
            for n in files:
                low = n.lower()
                low = low[:-len(stageswitch.OFF)] if low.endswith(stageswitch.OFF) else low
                if low.rsplit('.', 1)[-1] in EXTS:
                    names.add(low.rsplit('.', 1)[0])
                if low.endswith('.utoc') and not community._STOCK.match(low) and not acrlauncher.own(low):
                    _mine, s, c = _what(_read(os.path.join(d, n)))
                    stages |= {k for i in s for k in community._stage_keys(i)}
                    cars |= c
    return names, stages, cars


def _have(x, here):
    """Is all of it in the game? By its files' names, else by the stages or cars in it (another version, or packed otherwise)."""
    names, stages, cars = here
    if x['stems'] and x['stems'] <= names:
        return True
    if x['stages']:
        return all(community._stage_keys(i) & stages for i in x['stages'])
    return bool(x['cars']) and x['cars'] <= cars


def _loose(d, files, kind, root, ours):
    """The containers in a folder: one mod, or in a folder of many (the one looked in itself, ~mods) one for each name."""
    sets = {}
    for n in files:
        stem, _dot, ext = n.rpartition('.')
        if ext.lower() in EXTS and stem:
            sets.setdefault(stem.lower(), {'stem': stem})[ext.lower()] = os.path.join(d, n)
    good = {}
    for k, v in sets.items():
        if community._STOCK.match(k + '.utoc') or modhealth._is_ours(k, ours) or acrlauncher.own(k):
            continue
        mine, stages, cars = _what(_read(v['utoc'])) if 'utoc' in v else _what(_read(v['pak'], PAK_TAIL)) if 'pak' in v else (False, set(), set())
        if mine:
            good[k] = (v, stages, cars)
    many = _norm(d) == _norm(root) or os.path.basename(d).lower() in ('~mods', 'paks') or kind == 'copy'
    for group in [[k] for k in sorted(good)] if many else [sorted(good)] if good else []:
        paths = [good[k][0][x] for k in group for x in EXTS if x in good[k][0]]
        bad = next((b for b in (modhealth.files_problem({x: modhealth._size(good[k][0][x]) or 0 for x in EXTS if x in good[k][0]},
                                                        good[k][0].get('utoc')) for k in group) if b), None)
        yield {'name': good[group[0]][0]['stem'] if many or len(group) == 1 else os.path.basename(d), 'paths': paths, 'where': d,
               'stems': set(group), 'stages': set().union(*(good[k][1] for k in group)), 'cars': set().union(*(good[k][2] for k in group)),
               'why': bad or ''}


def find(game, extra=None, stop=lambda: False, tell=lambda _d: None):
    """The mods for this game on this PC that aren't in it: [{name, paths (what addmod.add takes), where, kind, stems, stages, cars, size,
    at, why ('' or what is wrong with it)}], the newest of the same one. extra: only that folder (the player picked it)."""
    here, skip, ours = in_game(game), [_paks(game), dlfolder.root(), os.path.join(game, acrlauncher.OFF_DIR)], modhealth._ours(game)
    todo = [(extra, DEEP, 'picked')] if extra else places(game)
    built, out, seen = {r.get('digest') for r in tcstage.installed(game).values()}, [], set()
    for root, depth, kind in todo:
        for d, files in _walk(root, depth, skip, stop, seen):
            tell(d)
            got = list(_loose(d, files, kind, root, ours))
            for n in files:
                if stop():
                    break
                p, low = os.path.join(d, n), n.lower()
                if low.endswith('.' + addmod.STAGE):
                    one = _digest(p)
                    if one and one not in built:
                        got.append({'name': n.rsplit('.', 1)[0], 'paths': [p], 'where': d, 'stems': set(), 'stages': set(), 'cars': set(), 'why': ''})
                elif low.endswith(ARCHIVES):
                    a = _archive(p)
                    if not a:
                        continue
                    mine, stages, cars = _what(b'\n'.join(a[1]))
                    if a[2] and a[2] <= built:               # (a stage to build, built and in the game)
                        continue
                    if mine or a[2] is not None:
                        got.append({'name': n.rsplit('.', 1)[0], 'paths': [p], 'where': d, 'stems': a[0], 'stages': stages, 'cars': cars, 'why': ''})
            for x in got:
                try:
                    x.update(kind=kind, size=sum(os.path.getsize(p) for p in x['paths']), at=max(os.path.getmtime(p) for p in x['paths']))
                except OSError:
                    continue
                if not _have(x, here):
                    out.append(x)
    best = {}
    for x in out:                                            # (the zip and its unpacked files, or two versions: a whole one, then the newest)
        key = frozenset(x['stems']) or x['name'].lower()
        if key not in best or (not x['why'], x['at']) > (not best[key]['why'], best[key]['at']):
            best[key] = x
    return sorted(best.values(), key=lambda x: (bool(x['why']), x['name'].lower()))


def _digest(f):
    """What a .tcacr (its path, or the file open in a .zip) is told by, as tcstage's: its stage.json's SHA-256, or None: no such stage."""
    try:
        with zipfile.ZipFile(f) as z:
            info = z.getinfo('stage/stage.json')
            return hashlib.sha256(z.read(info)).hexdigest() if info.file_size <= tcstage.MAX_JSON else None
    except (OSError, KeyError, ValueError, RuntimeError, NotImplementedError, zipfile.BadZipFile):
        return None


def switched_off(game):
    """The mods that are in the game's folder but switched off in ACR Launcher, by their files' names."""
    return sorted(acrlauncher.off(game))


class Finder:
    """The look, in a thread, for the page (modsui.py)."""

    def __init__(self, app):
        self.app, self.rows, self.off = app, None, []        # rows None: not looked yet
        self.looking, self.at, self._stop = False, '', False

    def start(self, extra=None):
        game = getattr(self.app, '_community_game', None)
        if self.looking or not game:
            return False
        self.looking, self._stop, self.at = True, False, ''

        def go():
            try:
                rows = find(game, extra, lambda: self._stop, lambda d: setattr(self, 'at', d))
                self.off = switched_off(game)
                self.rows = rows
            except Exception:                                # (never a button that stays at STOP)
                self.rows = self.rows or []
            finally:
                self.looking = False
        threading.Thread(target=go, daemon=True, name='mod-find').start()
        return True

    def stop(self):
        self._stop = True

    def took(self, x):
        self.rows = [y for y in self.rows or [] if y is not x]
