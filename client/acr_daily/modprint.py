"""Which files a run on a mod was driven with (26 Dec 2026, after a look at how other games do it: a server of Assetto Corsa's compares
the car's and the track's files with its own; here nothing said which version of a stage a time was from, or that it was the
same road at all).

A stage or a car of a mod is known by its id, whoever put it in the game and whatever its files are called (community.pack_of), so
DRIVE takes any copy of it: an older version, or one somebody has changed. With each time on one goes what was in the game: the names,
sizes and CRC-32s of the containers that stage (and that car) is in, as a zip's own list has them, so the site can tell which version
it is without anybody's file (server src/modprints.js). It refuses nothing: an event's organizer sees who drove other files than most.
It is no lock either (an app can be changed too): it finds the versions that got mixed and the file somebody edited.

Only the containers of that very stage and car are read, and only when one is driven that a mod has: `over` names the others in the
game that change something in them. Read once: 1 to 4 GB take seconds, so it starts at DRIVE, in a thread, and what was read is kept
(KEPT) until the file changes. A stage built on this PC (tcstage, Stage Exporter, its author's kit) is never byte for byte the same on two: `made`."""
import json
import os
import threading
import time
import zlib

from . import acrlauncher, carlist, community, modhealth, settings, stagecalendars, stagelist

EXTS = ('pak', 'ucas', 'utoc')
KEPT = 'modfiles.json'                   # (in settings.DIR: {path: [size, time, crc]})
KEEP = 300                               # files remembered at most
STEP = 4 << 20
SETS = 4                                 # containers of one stage or car at most (a mod's other stages aren't this one's)

_lock = threading.Lock()                 # one read of the disk at a time
_crcs = None                             # KEPT, once read
_seen = {}                               # (game, stage, car) -> (the mods' folders as they stood, what of() said, {path: (size, time)})


def _stat(path):
    st = os.stat(path)
    return st.st_size, st.st_mtime_ns


def _load():
    global _crcs
    if _crcs is None:
        try:
            with open(os.path.join(settings.DIR, KEPT), encoding='utf-8') as f:
                d = json.load(f)
            _crcs = {k: v for k, v in d.items() if isinstance(v, list) and len(v) == 3} if isinstance(d, dict) else {}
        except (OSError, ValueError):
            _crcs = {}
    return _crcs


def _save():
    keep = {k: v for k, v in list(_crcs.items())[-KEEP:] if os.path.isfile(k)}
    path = os.path.join(settings.DIR, KEPT)
    try:
        os.makedirs(settings.DIR, exist_ok=True)
        with open(path + '.tmp', 'w', encoding='utf-8') as f:
            json.dump(keep, f)
        os.replace(path + '.tmp', path)
    except OSError:                                      # (read again next time, then)
        pass


def crc(path):
    """A file's CRC-32, as eight letters: read whole the first time, then from KEPT while its size and time are the same."""
    size, at = _stat(path)
    had = _load().get(path)
    if had and had[0] == size and had[1] == at:
        return had[2]
    c, n, busy = 0, 0, community.game_running()
    with open(path, 'rb') as f:
        for b in iter(lambda: f.read(STEP), b''):
            c = zlib.crc32(b, c)
            n += 1
            if n % 64 == 0:
                busy = community.game_running()
            if busy:                                     # (the game is loading from the same disk: it goes first)
                time.sleep(0.01)
    if _stat(path) != (size, at):
        raise OSError('%s changed as it was read' % os.path.basename(path))
    _crcs.pop(path, None)
    _crcs[path] = [size, at, '%08x' % c]
    _save()
    return _crcs[path][2]


def _no_mod(stem):
    """A list ACR Daily or ACR Launcher makes from the mods in the game: a different one on every PC, and no mod."""
    low = stem.lower()
    return acrlauncher.own(low) or modhealth._is_ours(stem, {n.lower() for n in (*stagelist.OLD_NAMES, *community.REGISTRY_NAMES)}
                                                      | {p['name'].lower() for p in stagecalendars.PACKS.values()})


def _containers(game):
    """The mods' containers in the game: [path without its extension]."""
    paks, out = os.path.join(game, 'acr', 'Content', 'Paks'), []
    for d, dirs, names in os.walk(paks):
        if d[len(paks):].count(os.sep) >= 3:
            dirs[:] = []
        for n in sorted(names):
            stem, ext = os.path.splitext(n)
            if ext.lower() == '.utoc' and not community._STOCK.match(n) and not _no_mod(stem):
                out.append(os.path.join(d, stem))
    return out


def _at(game):
    """The folders the mods are in, as they stand: Paks itself, ~mods and its own, ACR Launcher's switched-off ones."""
    try:
        return (os.stat(os.path.join(game, 'acr', 'Content', 'Paks')).st_mtime_ns, *acrlauncher.stamp(game))
    except OSError:
        return ()


def _part(game, stems, item):
    """What goes with the run of one stage or car: its containers' files, and what this app knows of how they got here."""
    from . import drivermods
    names = {os.path.basename(s).lower() for s in stems}
    files = []
    for s in sorted(stems, key=lambda x: os.path.basename(x).lower())[:SETS]:
        for x in EXTS:
            p = s + '.' + x
            if os.path.isfile(p):
                files.append([os.path.basename(p), _stat(p)[0], crc(p)])
    out = {'files': files}
    if item:
        out['item'] = item
    rec, made = drivermods._records(game)
    r = rec.get(item) if item else None
    if r and names & {str(n).rsplit('.', 1)[0].lower() for n in r.get('files') or ()}:      # (put in by this app, as that version)
        out['version'] = str(r.get('version') or '')[:40]
        if r.get('built'):                               # (its author's kit made it here, from this PC's game)
            out['made'] = True
    m = next((v for v in made.values() if names & {str(n).rsplit('.', 1)[0].lower() for n in v.get('files') or ()}), None)
    if m:
        out['made'] = True
        if m.get('version'):
            out['version'] = str(m['version'])[:40]
    elif any(n.startswith('pakchunk99-wrcg') for n in names):       # (Stage Exporter's, from this PC's own WRC Generations)
        out['made'] = True
    return out


def of(game, stage_id=None, car_id=None, stage_item=None, car_item=None):
    """Reads what is in the game of this stage and this car (None: the game's own) -> {'stage': {...}, 'car': {...}, 'over': [names]},
    each only when there is something to say; {} when no mod of the game has either."""
    all_ = _containers(game)
    out, mine = {}, {}
    if stage_id:
        want = community._stage_keys(stage_id)
        ids = [(stage_id, stage_id.encode())]
        mine['stage'] = [s for s in all_ if any(want & community._stage_keys(i) for i in community.pack_stages(s + '.utoc', ids))]
    if car_id:
        mine['car'] = [s for s in all_ if str(car_id).lower() in community.blueprints(s + '.utoc')]
    for k, item in (('stage', stage_item), ('car', car_item)):
        if mine.get(k):
            out[k] = _part(game, mine[k], item)
    over = _over(all_, mine)
    if over:
        out['over'] = over
    return out


def _over(all_, mine):
    """The other mods' containers with something in them that this stage's or this car's have too: only one of the two is loaded. Not
    those of the same set (a maker's stages share what they have in common), nor the stage list's and the cars' tables, which are put
    together from all of them."""
    own = [s for v in mine.values() for s in v]
    lists = {stagelist._CHUNKS[t] for t in stagelist.TABLES}
    have = [(s, (modhealth.chunks(s + '.utoc') or set()) - lists, carlist.table_ids(s), stagelist.group_of(s)) for s in own]
    out = []
    for o in all_:
        if o in own or not have:
            continue
        ids = (modhealth.chunks(o + '.utoc') or set()) - lists
        if any((ids & c) - (t & carlist.table_ids(o)) and g != stagelist.group_of(o) for _s, c, t, g in have):
            out.append(os.path.basename(o)[:120])
    return sorted(out)[:8]


def now(game, stage_id=None, car_id=None):
    """What of() said of this stage and car, if it was read and nothing of it has changed since; None: not (yet). Never reads a mod:
    for the window's own thread."""
    kept = _seen.get((game, stage_id, car_id))
    if not kept or kept[0] != _at(game):
        return None
    try:
        return kept[1] if all(_stat(p) == s for p, s in kept[2].items()) else None
    except OSError:
        return None


def read(game, stage_id=None, car_id=None, stage_item=None, car_item=None):
    """of(), kept for now(). -> it, or None: it couldn't be read."""
    with _lock:
        had = now(game, stage_id, car_id)
        if had is not None:
            return had
        try:
            at = _at(game)
            got = of(game, stage_id, car_id, stage_item, car_item)
            paths = {s + '.' + x for s in _containers(game) for x in EXTS
                     if any(f[0] == os.path.basename(s) + '.' + x for k in ('stage', 'car') for f in (got.get(k) or {}).get('files') or ())}
            _seen[(game, stage_id, car_id)] = (at, got, {p: _stat(p) for p in paths})
            return got
        except OSError:                                  # (a file taken out or written meanwhile)
            return None


def warm(game, jobs):
    """Reads these in a thread, one after the other: jobs, [(stage id, car id, the stage's item, the car's item)]."""
    jobs = [j for j in jobs if (j[2] or j[3]) and now(game, j[0], j[1]) is None] if game else []
    if not jobs:
        return None
    t = threading.Thread(target=lambda: [read(game, *j) for j in jobs], daemon=True)
    t.start()
    return t


def job(stage, car):
    """An event's stage and car, or a time trial's ({stageId, requires}, {id, requires}) -> warm's job: the car only when it is a mod's."""
    stage, car = stage or {}, car or {}
    mod = car.get('requires')
    return stage.get('stageId') if stage.get('requires') else None, car.get('id') if mod else None, stage.get('requires'), mod
