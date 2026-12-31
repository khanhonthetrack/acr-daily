"""How each mod in the game is (22 Dec 2026): GOOD, WARN or BAD, with why in plain words, for the dots in DOWNLOADS: on the
tracks and cars the app put in (item), and on every other mod in the game's folder, by hand or dropped on MY MODS (others).
Only looks: nothing is changed here. Read in a thread (Mods, modsui.py): an index of a big stage is a few MB."""
import os

from . import acrlauncher, carlist, community, settings, stagelist, stageswitch
from .i18n import _

GOOD, WARN, BAD = 'good', 'warn', 'bad'
EXTS = ('pak', 'ucas', 'utoc')
INDEX_MAX = 64 << 20                     # (an index bigger than this isn't compared with the others')


def _size(path):
    try:
        return os.path.getsize(path)
    except OSError:
        return None


def item(game, it, rec, build=None, switch=None, notes=None):
    """A track or car the app put in (rec: community.installed()'s of it) -> (GOOD | WARN | BAD, why; '' when all is well)."""
    notes = notes or stagelist.notes()
    group = it.get('group')
    off = (switch or {}).get(group) == 'off'
    if rec.get('partial'):
        return BAD, _('The installation is incomplete. Press REPAIR.')
    for n in rec.get('files') or ():
        p = os.path.join(community.mods_dir(game), n)
        size = _size(p) if not off else _size(p + stageswitch.OFF) or _size(p)
        if size is None:
            return BAD, _('Some of its files are gone from the game: press REPAIR.')
        if size == 0:
            return BAD, _('Some of its files are empty: press REPAIR.')
    if build and rec.get('acrBuild') and str(rec['acrBuild']) != str(build):
        return BAD, _('Made for another version of the game: it needs an update from its author.')
    if off:
        return WARN, _('Hidden from the game for now.')
    gaps = notes['gaps'].get(group) or []
    if gaps:
        return WARN, _("Some of its stages may not open (%s): they name parts that aren't there.") % ', '.join(gaps[:3])
    if group in notes['converted']:
        return WARN, _('Made for an older version of the game: ACR Daily changed its stage list to work with yours.')
    return GOOD, ''


def _ours(game, ids=None):
    """The names (lower case, no extension) of the containers that have a row of their own elsewhere, or none: the app's, the
    school's, ACR Remixer's. ids: the catalogue's: a driver's mod it has no more (drivermods.orphans) has its row here."""
    from . import drivermods, school, stagecalendars, tcstage
    lone = drivermods.orphans(game, ids) if ids is not None else {}
    out = {n.rsplit('.', 1)[0].lower() for k, v in community.installed(game).items() if k not in lone for n in v.get('files') or ()}
    out |= {(v.get('registry') or {}).get('name', '').lower() for v in community.installed(game).values()}
    out |= {n.lower() for n in community.REGISTRY_NAMES} | {tcstage.REGISTRY.lower()}
    out |= {p['name'].lower() for p in stagecalendars.PACKS.values()}
    out |= {str(f.get('path') or '').replace('\\', '/').rsplit('/', 1)[-1].rsplit('.', 1)[0].lower()
            for f in (school.record(game) or {}).get('files') or ()}
    from . import langpack                           # (its row is in COMMENTARY)
    out.add(langpack.STEM.lower())
    return out - {''}


def _is_ours(stem, ours):
    low = stem.lower()
    return low in ours or low.startswith((stageswitch.LIST, *stageswitch.LAUNCHER)) or low == carlist.NAME.lower() or stagelist.REMIXER.match(stem) is not None or \
        low.startswith('pakchunk99-sg') and '_stagegen_' in low


def containers(game, items=()):
    """The other mods' containers, in Paks, ~mods and its folders (ACR Launcher sorts them into some): {(folder, name without extension):
    {extension: its size}}, a parked one's as it is. Not the catalogue's cars (items' carFiles and carSets) and what is in its pool from
    elsewhere (`paks`): they have their row in TRACKS and CARS; nor ACR Launcher's own (acrlauncher.own)."""
    ours, out = _ours(game, {x.get('id') for x in items}) | {n.rsplit('.', 1)[0] for x in items for _, names in community.car_sets(x) for n in names} | {
        str(p).lower() for x in items if x.get('install') == 'launcher' for p in x.get('paks') or ()}, {}
    for d in stagelist._folders(game):
        try:
            names = os.listdir(d)
        except OSError:
            continue
        for n in names:
            stem, dot, ext = n.rpartition('.')
            if not dot or ext.lower() not in EXTS or stagelist._STOCK.match(stem) or _is_ours(stem, ours) or acrlauncher.own(n):
                continue
            size = _size(os.path.join(d, n))
            if size is not None:
                out.setdefault((d, stem), {})[ext.lower()] = size
    return out


def chunks(utoc):
    """The ids of what a container holds (its index's, its own header left out), or None: not an index."""
    try:
        if os.path.getsize(utoc) > INDEX_MAX:
            return set()
        with open(utoc, 'rb') as f:
            head = f.read(64)
            if len(head) < 64 or not head.startswith(community.UTOC_MAGIC):
                return None
            size = int.from_bytes(head[community.HEADER_SIZE_AT:community.HEADER_SIZE_AT + 4], 'little')
            n = int.from_bytes(head[community.ENTRIES_AT:community.ENTRIES_AT + 4], 'little')
            w = community.CHUNK_ID_SIZE
            if not (64 <= size <= 4096 and 0 < n < 10_000_000):
                return None
            f.seek(size)
            ids = f.read(n * w)
    except OSError:
        return None
    if len(ids) < n * w:
        return None                                      # (cut short)
    return {ids[i:i + w] for i in range(0, n * w, w) if ids[i + 11] != community.CONTAINER_HEADER}


def files_problem(have, utoc=None):
    """What is wrong with a container's files (have: {extension: size}), or None. utoc: its index's path, looked into."""
    if any(v == 0 for v in have.values()):
        return _('One of its files is empty. Please download it again.')
    if ('utoc' in have) != ('ucas' in have) or 'pak' not in have:
        gone = ', '.join('.' + x for x in EXTS if x not in have)
        return _("Its %s file is missing: the game can't load it.") % gone
    if 'utoc' in have and utoc and chunks(utoc) is None:
        return _('Its files are damaged. Please download it again.')
    return None


def others(game, notes=None, items=()):
    """The mods in the game's folder that the app's TRACKS and CARS don't have: [{'key', 'name', 'folder', 'stems', 'size',
    'state', 'why', 'added'}] by name; added: the id MY MODS put it in under (it can take it out), else None. One added is
    one row, whatever number of containers it has. 'item': the catalogue's track it is (a .tcacr's stage, tcstage): its row is
    in TRACKS (modsui.scan)."""
    from . import addmod, drivermods, tcstage
    notes = notes or stagelist.notes()
    here = dict(addmod.added(game), **tcstage.installed(game))   # (a .tcacr's stage: built here, one row as any other)
    here.update(drivermods.orphans(game, {x.get('id') for x in items}))      # (a driver's mod taken off the site since)
    found = containers(game, items)
    owner = {}
    for ident, r in here.items():
        for n in r.get('files') or ():
            owner[n.rsplit('.', 1)[0].lower()] = (ident, r)
    rows, holds, cars = {}, {}, {}
    for (d, stem), have in sorted(found.items(), key=lambda x: x[0][1].lower()):
        ident, r = owner.get(stem.lower(), (None, None))
        key = 'added:' + ident if ident else 'file:' + stem.lower()
        x = rows.setdefault(key, {'key': key, 'name': r['name'] if r else stem, 'folder': d, 'stems': [], 'size': 0, 'state': GOOD,
                                  'why': '', 'added': ident})
        x['stems'].append(stem)
        x['size'] += sum(have.values())
        utoc = os.path.join(d, stem + '.utoc')
        bad = files_problem(have, utoc)
        if not bad and notes['left']:
            try:
                bad = stagelist.group_of(os.path.join(d, stem)) in notes['left'] and _(
                    "Its stage list can't be read with this version of the game: it needs an update from its author.")
            except OSError:
                bad = None
        if bad:
            x['state'], x['why'] = BAD, bad
        elif 'utoc' in have and stem in carlist.left():
            x['state'], x['why'] = BAD, _("This car can't be read with this version of the game: it needs an update from its author.")
        elif 'utoc' in have:
            holds.setdefault(key, set()).update(chunks(utoc) or ())
            cars.setdefault(key, set()).update(carlist.table_ids(utoc[:-len('.utoc')]))
            group = stagelist.group_of(os.path.join(d, stem))
            if x['state'] == GOOD and notes['gaps'].get(group):
                x['state'], x['why'] = WARN, _("Some of its stages may not open (%s): they name parts that aren't there.") % ', '.join(
                    notes['gaps'][group][:3])
            elif x['state'] == GOOD and group in notes['converted']:
                x['state'], x['why'] = WARN, _('Made for an older version of the game: ACR Daily changed its stage list to work with yours.')
    for ident, r in here.items():                        # (put in here, and every file of it gone since)
        if 'added:' + ident not in rows:
            rows['added:' + ident] = {'key': 'added:' + ident, 'name': r['name'], 'folder': community.mods_dir(game), 'stems': [], 'size': 0,
                                      'state': BAD, 'why': _('Its files are gone from the game.'), 'added': ident}
    lists = {stagelist._CHUNKS[t] for t in stagelist.TABLES}      # (the stage list's: put together, no clash)
    if stagelist.supported(game):
        lists |= carlist.SHARED_IDS                               # (the sound banks and the names: carlist.py's)
    ks = sorted(holds)
    for i, a in enumerate(ks):
        for b in ks[i + 1:]:
            if (holds[a] & holds[b]) - lists - (cars[a] & cars[b]):       # (two cars' tables: put together too, carlist.py)
                for x, y in ((a, b), (b, a)):
                    if rows[x]['state'] == GOOD:
                        rows[x]['state'], rows[x]['why'] = WARN, _('Changes the same game files as %s: only one of them works.') % rows[y]['name']
    ids = {str(x.get('id')) for x in items}
    for x in rows.values():
        mine = tcstage.item_of(here.get(x['added']))
        x['item'] = mine if mine in ids else None
    return sorted(rows.values(), key=lambda x: ({BAD: 0, WARN: 1, GOOD: 2}[x['state']], x['name'].lower()))


def report(game, items):
    """The mods as lines of text, for the problem report (items: the catalogue's tracks and cars)."""
    notes, build, switch = stagelist.notes(), community.game_build(game), stageswitch.state(game)
    by, out = {x['id']: x for x in items}, []
    for ident, rec in sorted(community.installed(game).items()):
        state, why = item(game, by.get(ident) or {}, rec, build, switch, notes)
        out.append('%-5s %s %s (game build %s)%s' % (state, ident, rec.get('version'), rec.get('acrBuild') or '?', '  ' + why if why else ''))
    for x in others(game, notes, items):
        out.append('%-5s %s (%s)%s' % (x['state'], x['name'], ', '.join(x['stems']), '  ' + x['why'] if x['why'] else ''))
    out.append('Remixed stages: %d' % len(stagelist.remixed_in_game(game)))
    out.append('Stage list: %s%s' % ('in the game' if stagelist.present(game) else 'none', ', made from other sets' if stagelist.stale(game) else ''))
    out += ['  left out: %s: %s' % x for x in sorted(notes['left'].items())]
    if stagelist.supported(game) and (carlist.present(game) or carlist.wanted(game)):
        out.append('Car list: %s%s' % ('in the game' if carlist.present(game) else 'none, and it should be there', ', made from other cars' if carlist.stale(game) else ''))
        out += ['  left out: %s: %s' % x for x in sorted(carlist.left().items())]
    out += ['  put under it: %s (it was %s)' % x for x in sorted(stagelist.lowered().items())]
    out += ['  without its stages that have no files: %s: %s' % (k, ', '.join(v)) for k, v in sorted((notes.get('gone') or {}).items())]
    out += ['  converted: %s' % ', '.join(notes['converted'])] if notes['converted'] else []
    return out


