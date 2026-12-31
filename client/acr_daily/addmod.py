"""MY MODS: a mod the player has as a file put into the game (22 Dec 2026): a .zip, .7z or .rar, a folder, or its .pak / .ucas /
.utoc files, dropped on DOWNLOADS or picked. Only those files are taken out of it (nothing in it is ever run), each container
looked at whole (modhealth.files_problem), then into ~mods with the game closed; RECORD there lists them, so taking one out
removes exactly that. A file already in the game that isn't this mod's is never written over. The zip of a track or car of
the catalogue (Balti Racing's, from their Patreon) goes in as that one: given(), community.find_page_download. A .tcacr (a
stage to be built: tcstage), dropped or in an archive, is built and put in; its record is tcstage's."""
import json
import os
import re
import shutil
import subprocess
import threading
import time
import zipfile

from . import carlist, community, liveries, modhealth, stagelist, stageswitch, tcstage
from .i18n import _

RECORD = 'ACRDaily-added.json'
EXTS = modhealth.EXTS
STAGE = 'tcacr'
NAME = re.compile(r'^[A-Za-z0-9_][A-Za-z0-9_.+() -]{0,120}$')
MAX_FILES = 20000                        # (entries in an archive: more is no mod)


class AddError(Exception):
    """Why it couldn't go in, in words for the player. kind: 'running' (the game is open) or ''."""

    def __init__(self, words, kind=''):
        super().__init__(words)
        self.kind = kind


def added(game):
    """{id: {name, files, at, build}} of the mods put in here."""
    try:
        with open(os.path.join(community.mods_dir(game), RECORD), encoding='utf-8') as f:
            d = json.load(f)
        return {k: v for k, v in d.items() if isinstance(v, dict) and v.get('name')} if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def _save(game, d):
    p = os.path.join(community.mods_dir(game), RECORD)
    if not d:
        community._rm(p)
        return
    with open(p + '.tmp', 'w', encoding='utf-8') as f:
        json.dump(d, f, indent=1)
    os.replace(p + '.tmp', p)


def given(paths, mans):
    """The catalogue's item a dropped zip is the package of (mans: {id: its manifest}): its size and SHA-256 -> (id, path),
    or None."""
    for p in paths:
        size = modhealth._size(p) if os.path.isfile(p) else None
        for ident, m in (mans or {}).items():
            z = (m or {}).get('zip') or {} if isinstance(m, dict) else {}
            if size and z.get('sha256') and int(z.get('size') or 0) == size and community._file_sha(p) == z['sha256'].lower():
                return ident, p
    return None


def _another(stems, mans, names):
    """The catalogue's item these containers are of, by their names (a version of it the app doesn't know): its name."""
    best = None
    for ident, m in (mans or {}).items():
        theirs = {(f.get('from') or f['name']).replace('\\', '/').rsplit('/', 1)[-1].rsplit('.', 1)[0].lower()
                  for f in (m or {}).get('files') or ()} if isinstance(m, dict) else set()
        n = len(stems & theirs)                          # (Balti Racing's two share a name: the one most of them fit)
        if n and (best is None or n > best[0]):
            best = n, names.get(ident, ident)
    return best and best[1]


class Stopped(Exception):
    """CANCEL, while it was being unpacked."""


def _unpack(archive, dest, tell=None, stop=None):
    """The .pak / .ucas / .utoc files of an archive into dest. A .zip with Python's own, .7z and .rar with the app's 7-Zip or
    Windows' tar, whole (neither writes outside dest). tell(0..1): how far it is (not known with Windows' tar): 3 GB take minutes
    on a slow disk, and a bar at 0 % all that time was taken for stuck (Discord, 28 Dec 2026). stop() -> True: Stopped."""
    tell, stop = tell or (lambda _f: None), stop or (lambda: False)
    kind = liveries.archive_kind(archive)
    if kind is None:
        raise AddError(_('%s is not a supported mod file. Please use a .zip, .7z or .rar archive, a .tcacr '
                         'stage, or .pak, .ucas and .utoc files.')
                       % os.path.basename(archive))
    free = shutil.disk_usage(dest).free
    odd = ''
    if kind == 'zip':
        try:
            with zipfile.ZipFile(archive) as z:
                infos = [i for i in z.infolist() if not i.is_dir() and i.filename.rsplit('.', 1)[-1].lower() in (*EXTS, STAGE)]
                if len(infos) > MAX_FILES:
                    raise AddError(_('Too many files in %s.') % os.path.basename(archive))
                need = sum(i.file_size for i in infos)
                if need * 2 > free:
                    raise AddError(_('Not enough space on the drive of the game: it needs %s.') % community.size_text(need * 2))
                done = 0
                for i in infos:
                    dst = os.path.join(dest, *community._path_parts(i.filename))
                    os.makedirs(os.path.dirname(dst), exist_ok=True)
                    with z.open(i) as src, open(dst, 'wb') as out:
                        for b in iter(lambda: src.read(community.CHUNK), b''):
                            if stop():
                                raise Stopped
                            out.write(b)
                            done += len(b)
                            tell(min(1.0, done / need))
            return
        except NotImplementedError as e:                 # (packed another way, Windows' own over 2 GB: Deflate64. 7-Zip reads it)
            odd = str(e)
        except (zipfile.BadZipFile, RuntimeError, OSError, community.CommunityError) as e:
            raise AddError(_("Couldn't unpack %s: %s") % (os.path.basename(archive), e))
        shutil.rmtree(dest, ignore_errors=True)          # (what it began: the next one starts from nothing)
        os.makedirs(dest, exist_ok=True)
    if (modhealth._size(archive) or 0) * 3 > free:
        raise AddError(_('Not enough space on the drive of the game: it needs %s.') % community.size_text((modhealth._size(archive) or 0) * 3))
    seven, tar, said = liveries.seven_zip(), liveries.tar_exe(), ''
    for cmd in ([seven, 'x', '-y', '-bso0', '-bsp1', '-p-', '-o' + dest, archive] if seven else None,
                [tar, '-xf', archive, '-C', dest] if tar else None):
        if not cmd:
            continue
        try:
            code, words = _run(cmd, tell, stop)
            if code == 0:
                return
            said = said or words
        except (OSError, subprocess.SubprocessError) as e:
            said = said or str(e)
        for n in os.listdir(dest):                       # (what it left: the next one starts from nothing)
            p = os.path.join(dest, n)
            shutil.rmtree(p, True) if os.path.isdir(p) else community._rm(p)
    raise AddError(_("Couldn't unpack %s: %s") % (os.path.basename(archive), odd or said or '?'))


PERCENT = re.compile(rb'(\d{1,3})%')


def _run(cmd, tell, stop, limit=3600):
    """An unpacker run to its end: (its exit code, the last of what it said). 7-Zip's percent (-bsp1) goes to tell; stop() ends it."""
    p = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                         creationflags=0x08000000 if os.name == 'nt' else 0)
    said = [b'']

    def read():
        for b in iter(lambda: p.stdout.read1(4096), b''):
            said[0] = (said[0] + b)[-4000:]
    t, until = threading.Thread(target=read, daemon=True), time.monotonic() + limit
    t.start()
    try:
        while True:
            try:
                p.wait(0.3)
                break
            except subprocess.TimeoutExpired:
                if stop():
                    raise Stopped
                if time.monotonic() > until:
                    raise
                far = PERCENT.findall(said[0])
                if far:
                    tell(min(1.0, int(far[-1]) / 100.0))
    finally:
        if p.poll() is None:
            p.kill()
            p.wait()
        t.join(5)
        p.stdout.close()
    # (its percents are written over each other: only the words)
    return p.returncode, re.sub(r'\s*\d+(?:%|M Scan)[^\r\n\b]*|[\b]+', ' ', said[0].decode('utf-8', 'replace')).strip()[-160:]


def _collect(folder):
    """The containers' files in a folder and the ones in it: {name without extension: {extension: path}}. Links aren't
    followed. The same name twice (versions to choose from) is refused: which one is the player's to say."""
    out = {}
    for dirpath, dirs, names in os.walk(folder):
        dirs[:] = [d for d in dirs if not os.path.islink(os.path.join(dirpath, d))]
        for n in names:
            stem, _dot, ext = n.rpartition('.')
            p = os.path.join(dirpath, n)
            if ext.lower() in EXTS and stem and not os.path.islink(p):
                have = out.setdefault(stem.lower(), {'stem': stem})
                if ext.lower() in have:
                    raise AddError(_('It holds more than one %s, versions to choose from: unpack it, then drop the files of the one you want.') % n)
                have[ext.lower()] = p
    return out


def _stages(folder):
    """The stages to be built (.tcacr) in a folder and the ones in it, by name."""
    out = []
    for dirpath, dirs, names in os.walk(folder):
        dirs[:] = [d for d in dirs if not os.path.islink(os.path.join(dirpath, d))]
        out += [os.path.join(dirpath, n) for n in names if n.lower().endswith('.' + STAGE) and not os.path.islink(os.path.join(dirpath, n))]
    return sorted(out)


def _build(game, stages, say):
    """Each .tcacr built and put in (tcstage), in turn. -> the last one's id."""
    ident = None
    for n, p in enumerate(stages):
        more = ' (%d/%d)' % (n + 1, len(stages)) if len(stages) > 1 else ''
        try:
            ident = tcstage.install(game, p, say=lambda w, f=None, more=more: say('%s%s%s' % (w, '' if f is None else ' %d%%' % round(f * 100), more)))['id']
        except tcstage.StageError as e:
            raise AddError(str(e), e.kind if e.kind == 'running' else '')
    return ident


def check(sets, there, mine=()):
    """Each container (sets: _collect's) looked at before it goes into ~mods: its name none of the game's own, its files whole,
    and none in the game already (there: the names in Paks and ~mods, lower case) but this mod's own (mine). Raises AddError."""
    for k, v in sets.items():
        files = {x: v[x] for x in EXTS if x in v}
        if not NAME.match(v['stem']) or stagelist._STOCK.match(v['stem']) or k.startswith(stageswitch.LIST) or k == carlist.NAME.lower():
            raise AddError(_("%s has a name the game's own files use, or one it can't load.") % v['stem'])
        bad = modhealth.files_problem({x: modhealth._size(p) or 0 for x, p in files.items()}, files.get('utoc'))
        if bad:
            raise AddError('%s: %s' % (v['stem'], bad))
        for x in files:
            n = '%s.%s' % (k, x)
            if (n in there or n + stageswitch.OFF in there) and n not in mine:
                raise AddError(_('%s is already installed. Please remove it first.') % (v['stem'] + '.' + x))


def _title(paths, stems):
    base = os.path.basename(os.path.normpath(paths[0]))
    if len(paths) == 1 and not base.rsplit('.', 1)[-1].lower() in EXTS:
        return re.sub(r'\.(zip|7z|rar)$', '', base, flags=re.I)[:80]
    return sorted(stems)[0]


def add(game, paths, mans=None, names=None, say=None):
    """A mod's files (paths: what was dropped, together one mod) into ~mods. -> its id. Raises AddError."""
    say = say or (lambda _t: None)
    if not game:
        raise AddError(_("Assetto Corsa Rally isn't found on this PC."))
    closed = _('Close Assetto Corsa Rally first, then drop it again.')
    if community.game_running():
        raise AddError(closed, 'running')
    paths = [os.path.abspath(p) for p in paths if os.path.exists(p)]
    if not paths:
        raise AddError(_('Nothing to add.'))
    # (elsewhere in the game's folder it loads nothing: those may go in, modfind.py)
    inside = os.path.normcase(os.path.join(os.path.abspath(game), 'acr', 'Content', 'Paks')) + os.sep
    if any((os.path.normcase(p) + os.sep).startswith(inside) for p in paths):
        raise AddError(_("Those files are in the game's folder already."))
    mods = community.mods_dir(game)
    os.makedirs(mods, exist_ok=True)
    work = os.path.join(game, 'acr', 'Content', 'ACRDaily-adding')     # (the game's drive: moved into ~mods from there)
    shutil.rmtree(work, ignore_errors=True)
    os.makedirs(work)
    try:
        sets, loose, stages = {}, {}, []
        for i, p in enumerate(paths):
            ext = p.rsplit('.', 1)[-1].lower()
            if ext == STAGE and os.path.isfile(p):
                stages.append(p)
                continue
            if os.path.isdir(p):
                got = _collect(p)
                stages += _stages(p)
            elif ext in EXTS:
                stem = os.path.basename(p)[:-len(ext) - 1]
                loose.setdefault(stem.lower(), {'stem': stem})[ext] = p
                continue
            else:
                say(_('Unpacking…'))
                d = os.path.join(work, 'x%d' % i)
                os.makedirs(d)
                _unpack(p, d)
                got = _collect(d)
                stages += _stages(d)
            for k, v in got.items():
                if k in sets:
                    raise AddError(_('Two of them have the same files (%s): drop one at a time.') % v['stem'])
                sets[k] = v
        for k, v in loose.items():                       # (one file dropped: the others of it beside it come along)
            for x in EXTS:
                beside = next((p[:-len(p.rsplit('.', 1)[-1])] + x for p in v.values() if os.path.isabs(p)), None)
                if x not in v and beside and os.path.isfile(beside):
                    v[x] = beside
            if k in sets:
                raise AddError(_('Two of them have the same files (%s): drop one at a time.') % v['stem'])
            sets[k] = v
        if stages:
            if sets:
                raise AddError(_('It holds a stage to build and other mods: unpack it and drop them one at a time.'))
            return _build(game, stages, say)
        if not sets:
            raise AddError(_('The file contains no mod for the game (no .pak, .ucas or .utoc files and no .tcacr '
                             'stage).'))
        known = _another(set(sets), mans, names or {})
        if known:
            raise AddError(_('This is %s, but not the zip ACR Daily knows (unpacked, or another version). Press INSTALL on its row in DOWNLOADS.') % known)
        title = _title(paths, [v['stem'] for v in sets.values()])
        ident = re.sub(r'[^a-z0-9]+', '-', title.lower()).strip('-')[:60] or 'mod'
        mine = {n.lower() for n in (added(game).get(ident) or {}).get('files') or ()}
        there = {n.lower() for d in (mods, os.path.dirname(mods)) for n in os.listdir(d)}
        check(sets, there, mine)
        say(_('Installing…'))
        parts = []
        try:
            for v in sets.values():
                for x in EXTS:
                    if x in v:
                        n = v['stem'] + '.' + x
                        tmp = os.path.join(mods, n + '.part')
                        parts.append((tmp, n))
                        (shutil.move if v[x].startswith(work + os.sep) else shutil.copyfile)(v[x], tmp)
            if community.game_running():
                raise AddError(closed, 'running')
            if mine:                                     # (its older version, all of the new one here: out)
                remove(game, ident)
        except (OSError, AddError) as e:
            for tmp, _n in parts:
                community._rm(tmp)
            raise e if isinstance(e, AddError) else AddError(_('Installation failed: %s') % e)
        # (listed before the last step: whatever went in can be taken out)
        d = added(game)
        d[ident] = {'name': title, 'files': [n for _t, n in parts], 'at': int(time.time()), 'build': community.game_build(game)}
        _save(game, d)
        try:
            for tmp, n in parts:
                os.replace(tmp, os.path.join(mods, n))
        except OSError as e:
            for tmp, n in parts:
                community._rm(tmp)
            remove(game, ident)
            raise AddError(_('Installation failed: %s') % e)
        return ident
    finally:
        shutil.rmtree(work, ignore_errors=True)


def remove(game, ident):
    """A mod put in here taken out: its own files only. Raises AddError."""
    if community.game_running():
        raise AddError(_('Close the game first.'), 'running')
    d = added(game)
    r = d.get(ident)
    if not r and ident in tcstage.installed(game):
        try:
            return tcstage.remove(game, ident)
        except tcstage.StageError as e:
            raise AddError(str(e), e.kind if e.kind == 'running' else '')
    if not r and (community.installed(game).get(ident) or {}).get('mod'):     # (a driver's mod no longer on the site: drivermods)
        try:
            community.uninstall(game, ident)
        except community.CommunityError as e:
            raise AddError(str(e), e.kind if e.kind == 'running' else '')
        return
    if not r:
        return
    left = []
    for n in r.get('files') or ():
        if os.path.basename(n) != n:                     # (the record names files in ~mods only)
            continue
        for p in (os.path.join(community.mods_dir(game), n), os.path.join(community.mods_dir(game), n + stageswitch.OFF)):
            try:
                os.remove(p)
            except FileNotFoundError:
                pass
            except OSError:
                left.append(n)
    if left:
        d[ident] = dict(r, files=left)
    else:
        d.pop(ident)
    _save(game, d)
    if left:
        raise AddError(_("Couldn't remove %s.") % ', '.join(left))
