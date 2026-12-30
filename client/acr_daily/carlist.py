"""One car list for every community car in the game (DOWNLOADS, CARS), as stagelist.py makes one for the stages.

The game lists its cars in tables (DT_Cars, their classes, liveries, tyres, gears, pictures...) and its sound banks in
one more (BANKS). A car mod carries its own copy of the ones it needs: the game's rows with its own added. The game
loads one copy of each, so of two cars only the one loaded last is in the game: JJ SimLab's Evo VIII (_3000_P) hid
X7R1's Ford Puma Rally1 (_1_P), 23 Dec 2026.

With two car mods or more in the game the app makes one more copy, NAME, in ~mods: the game's tables with every car's
rows added. Only the tables two of them carry: one that a single car carries is loaded from that car as it is. It is made
on the player's PC with the stage list's tools (stagelist.tools: retoc, UaTool, the game's mappings), from the game's own
files and the cars' as they are in the game: nothing of a car is changed, and it never leaves the PC. A car put in, taken
out or updated makes it stale (signature): made again, or taken out when it can't be.

Two of the tables are other mods' too (SHARED: the sound banks, and the names and texts, DT_StringIds): a language pack's,
a sound mod's. The Japanese Language Pack 0.10.0 beside X7R1's Puma: both brought the sound banks, the Puma's copy won and
the co-driver was silent (Uzu Rally Lab, 24 Dec 2026). So whatever brings one of the two that something else brings as well
is in the list, with that table only when it is no car.

A car's rows may refer to a file of its own (its liveries to the class that places the stickers): the reference goes into the list
with them (merge_rows). The game's own rows stay the game's. A car that can't be read is left out alone (SETTING_LEFT says which), not the
whole list with it: ACR Launcher's Audi beside X7R1's Puma left the game with one of the two, 30 Dec 2026.

It is read back from the container just packed before it goes in, and every table must hold what was put in it.
"""
import copy
import json
import os
import queue
import re
import shutil
import subprocess
from concurrent.futures import ThreadPoolExecutor

from . import settings
from . import stagelist as sl
from .stagelist import ListError

# above every car's own copy (JJ SimLab's beside his private cars: _3201_P)
NAME = 'zz_acrdaily_carlist_9000_P'
UNDER = 8997                                     # (a car mod that would load over it is put here: stagelist.lower)
SETTING = 'carList'                              # settings: the containers the list was made from
SETTING_LEFT = 'carListLeft'                     # settings: {a car mod it couldn't be made with: why}
CARS = 'Database/Main/CarSelection/DT_Cars'      # (what makes a container a car mod)
BANKS = 'Audio/PrivateIntegrationData/FMBL_BankLookup'
STRINGS = 'Database/Main/Options/DT_StringIds'   # (the names and texts, by key)
SHARED = (BANKS, STRINGS)                        # (the ones a mod that is no car may bring)
FILTERS = ('Database/Main/', 'Audio/PrivateIntegrationData/')
_CARS_ID = sl.package_id('/Game/Data/' + CARS).to_bytes(8, 'little') + b'\x00\x00\x00\x01'
_BANKS_ID = sl.package_id('/Game/Data/' + BANKS).to_bytes(8, 'little') + b'\x00\x00\x00\x01'
_STRINGS_ID = sl.package_id('/Game/Data/' + STRINGS).to_bytes(8, 'little') + b'\x00\x00\x00\x01'
SHARED_IDS = frozenset((_BANKS_ID, _STRINGS_ID))  # (as a container's index has them: modhealth.chunks)


class CarError(ListError):
    """One car mod's (who) tables can't go in: the rest can."""

    def __init__(self, who, detail):
        super().__init__('build', detail)
        self.who = who


def _held(stem, *ids):
    """Which of ids a container holds."""
    try:
        with open(stem + '.utoc', 'rb') as f:
            data = f.read()
    except OSError:
        return set()
    return {i for i in ids if i in data}


def _holds(stem, *ids):
    return bool(_held(stem, *ids))


# where the tables a car brings are (table_ids)
DIRS = ('Database/Main/CarSelection/', 'Database/Main/Common/', 'Database/Main/Customization/', 'Audio/PrivateIntegrationData/')


def table_ids(stem):
    """The chunks of the cars' tables a car mod's container may carry: two cars that have the same ones don't clash, they are put
    together here. (set(): it is no car.)"""
    try:
        with open(stem + '.utoc', 'rb') as f:
            data = f.read()
    except OSError:
        return set()
    if _CARS_ID not in data:
        return set()
    names = {n.decode() for n in re.findall(rb'DT_[A-Za-z0-9_]{2,60}', data)} | {BANKS.rsplit('/', 1)[1], CARS.rsplit('/', 1)[1]}
    return {sl.package_id('/Game/Data/' + d + n).to_bytes(8, 'little') + b'\x00\x00\x00\x01' for d in DIRS for n in names}


def carriers(game):
    """The car mods in the game, and any other mod with a table of SHARED that one more mod has: [path without extension],
    in the order the game loads them (the last wins)."""
    held = {}
    for d in sl._folders(game):
        try:
            names = os.listdir(d)
        except OSError:
            continue
        for n in names:
            stem = n[:-len('.utoc')]
            if n.lower().endswith('.utoc') and not sl._STOCK.match(stem) and stem.lower() != NAME.lower() and \
                    not sl.LAUNCHER.match(stem):
                ids = _held(os.path.join(d, stem), _CARS_ID, *SHARED_IDS)
                if ids:
                    held[os.path.join(d, stem)] = ids
    twice = {i for i in SHARED_IDS if sum(i in ids for ids in held.values()) >= 2}
    return sorted((s for s, ids in held.items() if _CARS_ID in ids or ids & twice), key=lambda s: (sl.pak_order(s), s.lower()))


def needed(game, found=None):
    """Two car mods or more in the game (or two mods with one table of SHARED), on a build the list can be made for."""
    return sl.supported(game) and wanted(game, found)


def wanted(game, found=None):
    """needed, whatever the game's build. Every car in folders of ~mods, with ACR Launcher's merged tables there: its
    cars, left to it."""
    found = carriers(game) if found is None else found
    return len(found) >= 2 and (any(not sl.in_subfolder(game, s) for s in found) or not _launcher(game))


def over_ours(found):
    """The car mods that would load over the list, and hide every other car (as other tools' stage lists did, issue #235)."""
    return [s for s in found if sl.pak_order(s) >= sl.pak_order(NAME)]


def left():
    """{car mod's container: why it isn't in the list}."""
    return settings.load().get(SETTING_LEFT) or {}


def _launcher(game):
    """ACR Launcher's merged tables are in the game, with the cars' in them."""
    for d in sl._folders(game):
        try:
            stems = [n[:-len('.utoc')] for n in os.listdir(d) if n.lower().endswith('.utoc')]
        except OSError:
            continue
        if any(sl.LAUNCHER.match(s) and _holds(os.path.join(d, s), _CARS_ID) for s in stems):
            return True
    return False


def _stock(game):
    """The game's own containers with the tables."""
    paks = sl._paks(game)
    return sorted(os.path.join(paks, n[:-len('.utoc')]) for n in os.listdir(paks)
                  if n.lower().endswith('.utoc') and sl._STOCK.match(n[:-len('.utoc')])
                  and _holds(os.path.join(paks, n[:-len('.utoc')]), _CARS_ID, *SHARED_IDS))


def signature(game, found=None):
    """What the list is made from (the cars' and the game's own containers, sizes and times), or None."""
    try:
        parts = []
        for stem in _stock(game) + (carriers(game) if found is None else found):
            for x in ('utoc', 'ucas'):
                st = os.stat(stem + '.' + x)
                parts.append('%s.%s:%d-%d' % (os.path.basename(stem).lower(), x, st.st_size, int(st.st_mtime)))
        return ';'.join(parts)
    except OSError:
        return None


def _path(game, x):
    return os.path.join(sl._paks(game), '~mods', NAME + '.' + x)


def present(game):
    return os.path.isfile(_path(game, 'utoc'))


def stale(game, found=None):
    """Our list is in the game but made from other cars."""
    return present(game) and (settings.load().get(SETTING) or None) != signature(game, found)


def due(game):
    """The list isn't as it should be: missing, not needed any more, or made from other cars."""
    found = carriers(game)
    return needed(game, found) != present(game) or stale(game, found) or present(game) and bool(over_ours(found))


def remove(game):
    """Our list out of the game. -> whether it was there. (The .utoc first: a list half there is no list.)"""
    gone = False
    for x in ('utoc', 'ucas', 'pak'):
        try:
            os.remove(_path(game, x))
            gone = True
        except OSError:
            pass
    s = settings.load()
    if [s.pop(k, None) for k in (SETTING, SETTING_LEFT)] != [None, None]:
        settings.save(s)
    return gone


# ---------------------------------------------------------------------- the sound banks' table
def _outer(asset):
    """The banks' table: its export's number and the export (each row names another export, a table of one bank)."""
    at = [i for i, e in enumerate(asset['Exports'], 1) if e.get('ObjectName') == 'DataTable']
    if len(at) != 1:
        raise ListError('build', "a sound bank list that isn't one")
    return at[0], asset['Exports'][at[0] - 1]


def _bank_of(row):
    v = next((p for p in row.get('Value') or [] if p.get('Name') == 'Banks'), None)
    if v is None or not isinstance(v.get('Value'), int):
        raise ListError('build', 'a sound bank with no table')
    return v


def bank_rows(asset):
    """{a bank's row name: the rows of its own table}."""
    out = {}
    for r in _outer(asset)[1]['Table']['Data']:
        n = _bank_of(r)['Value']
        if not 0 < n <= len(asset['Exports']):
            raise ListError('build', 'a sound bank with no table')
        out[r['Name']] = asset['Exports'][n - 1]['Table']['Data']
    return out


def merge_banks(stock, theirs):
    """The game's sound bank list (stock) with the banks each car adds (theirs: [its copy]); one changed is the last
    car's. -> stock."""
    at, outer = _outer(stock)
    for asset in theirs:
        if not sl._same(asset.get('Imports'), stock.get('Imports')):
            raise ListError('build', "a car's sound bank list refers to other packages")
        have, base = bank_rows(stock), {r['Name']: r for r in outer['Table']['Data']}
        their_at, their_outer = _outer(asset)
        for r in their_outer['Table']['Data']:
            table = asset['Exports'][_bank_of(r)['Value'] - 1]
            if r['Name'] in have:
                if not sl._same(have[r['Name']], table['Table']['Data']):
                    stock['Exports'][_bank_of(base[r['Name']])['Value'] - 1]['Table']['Data'] = \
                        copy.deepcopy(table['Table']['Data'])
                continue
            new = copy.deepcopy(table)
            if new.get('OuterIndex') != their_at:
                raise ListError('build', 'a sound bank out of its list')
            new['OuterIndex'] = at
            for k in [k for k in new if k.endswith('Dependencies')]:
                if any(i > 0 and i != their_at for i in new[k]):
                    raise ListError('build', 'a sound bank that needs another')
                new[k] = [at if i > 0 else i for i in new[k]]
            stock['Exports'].append(new)
            n = len(stock['Exports'])
            if isinstance(stock.get('DependsMap'), list):
                stock['DependsMap'].append([])
            row = copy.deepcopy(r)
            _bank_of(row)['Value'] = n
            outer['Table']['Data'].append(row)
            outer.setdefault('CreateBeforeSerializationDependencies', []).append(n)
        sl._names(stock, asset)
    for g in stock.get('Generations') or []:
        if isinstance(g, dict) and 'ExportCount' in g:
            g['ExportCount'] = len(stock['Exports'])
    return stock


def _refs(x):
    """The properties of a row that refer to an import (an object of another package): [the property]."""
    if isinstance(x, dict):
        if str(x.get('$type', '')).startswith('UAssetAPI.PropertyTypes.Objects.ObjectPropertyData') and isinstance(x.get('Value'), int) \
                and x['Value'] < 0:
            return [x]
        return [p for v in x.values() for p in _refs(v)]
    return [p for v in x for p in _refs(v)] if isinstance(x, list) else []


def _import(stock, asset, index):
    """The import `index` (negative) of a car's table, in the game's table too, with the package it is in. -> its index there. One it
    can't name (of a package that isn't the car's) can't be put in: ValueError."""
    x = asset['Imports'][-index - 1]
    if 'Unknown' in str(x.get('ObjectName')):
        raise ValueError('refers to a file that is not its own')
    new = dict(copy.deepcopy(x), OuterIndex=_import(stock, asset, x['OuterIndex']) if x.get('OuterIndex') else 0)
    for i, y in enumerate(stock['Imports']):
        if sl._same(y, new):
            return -i - 1
    stock['Imports'].append(new)
    return -len(stock['Imports'])


def merge_rows(stock, theirs):
    """The game's table with the rows each car adds (theirs: [(its name, its copy)], in the order the game loads them: of two of one name the
    last car's). The game's own rows stay as they are: a car brings them as they were when it was made. -> (stock, {car: [rows]})."""
    rows, brought = sl._rows(stock), {}
    own, at = {r['Name'] for r in rows}, {}
    ex = next(e for e in stock['Exports'] if isinstance(e.get('Table'), dict))
    for who, asset in theirs:
        for r in sl._rows(asset):
            if r['Name'] in own:
                continue
            r = copy.deepcopy(r)
            for p in _refs(r):
                try:
                    p['Value'] = _import(stock, asset, p['Value'])
                except (ValueError, IndexError) as e:
                    raise CarError(who, "%s's %s: %s %s" % (who, sl._table_name(stock), r['Name'], e))
                # (loaded before the table is read, as the game's own table has it for its cars)
                if p['Value'] not in ex.setdefault('CreateBeforeSerializationDependencies', []):
                    ex['CreateBeforeSerializationDependencies'].append(p['Value'])
            if r['Name'] in at:
                rows[at[r['Name']]] = r
            else:
                at[r['Name']] = len(rows)
                rows.append(r)
            brought.setdefault(who, []).append(r['Name'])
        sl._names(stock, asset)
    return stock, brought


def _holding(table, asset):
    """What a table holds, to compare the one made with the one read back."""
    if table == BANKS:
        return {k: [p.get('Value') for r in v for p in r.get('Value') or []] for k, v in bank_rows(asset).items()}
    return [(r['Name'], len(_refs(r))) for r in sl._rows(asset)]


# ---------------------------------------------------------------------- made on the PC
def _tables(root):
    """The tables a container carries, as read under root ({table: its file}): the stage list's own are left to it."""
    top, out = os.path.join(root, 'acr', 'Content', 'Data'), {}
    for d, _dirs, files in os.walk(top):
        for n in files:
            t = os.path.relpath(os.path.join(d, n), top).replace(os.sep, '/')
            if t.endswith('.uasset') and (n.startswith('DT_') or t[:-7] == BANKS) and t[:-7] not in sl.TABLES:
                out[t[:-7]] = os.path.join(d, n)
    return out


def build(game, tool=None, run=None):
    """_build, without a car whose tables can't be read or put in (left()): the others are in the game."""
    out = {}
    while True:
        try:
            return _build(game, tool, run, out)
        except CarError as e:
            if e.who in out:
                raise
            out[e.who] = str(e)


def _build(game, tool, run, out_of_it):
    """The list made for the car mods in the game now and put in ~mods (None: fewer than two, and any list of ours taken
    out). -> {car mod: number of rows it brought}. Raises ListError ('running', 'tools', 'build'): then no list of
    ours made from other cars is left in the game."""
    real = run is None
    run = run or sl._run
    if real and sl._game_running():
        raise ListError('running', 'the game is running')
    found = carriers(game)
    if not needed(game, found):
        remove(game)
        return None
    if real and over_ours(found):
        sl.lower(game, [], over_ours(found), UNDER)
        found = carriers(game)
    same = present(game) and not stale(game, found)
    if not same:
        remove(game)
    t = sl.tools(tool, game)
    if not t:
        raise ListError('tools', "Sando's tools aren't on this PC")
    work = os.path.join(os.path.dirname(sl.work_dir(game)), 'carlist')
    shutil.rmtree(work, ignore_errors=True)
    try:
        sig = signature(game, found)                     # (the ones left out too: another version of one, and it is made again)
        found = [s for s in found if os.path.basename(s) not in out_of_it]
        if len(found) < 2:
            raise ListError('build', ' / '.join(out_of_it.values()))
        os.makedirs(os.path.join(work, 'json'))
        roots = [os.path.join(work, 'c%d' % i) for i in range(len(found))]
        for stem, root in zip(found, roots):
            try:
                sl._read(t, run, game, [stem], root, FILTERS)
            except (ListError, OSError) as e:
                raise CarError(os.path.basename(stem), str(e))
        # (a mod that is no car: only the tables any mod may share)
        carried = [t_ if _holds(stem, _CARS_ID) else {k: v for k, v in t_.items() if k in SHARED}
                   for stem, t_ in zip(found, map(_tables, roots))]
        shared = sorted(k for k in set().union(*carried) if sum(k in c for c in carried) >= 2)
        if not shared or CARS not in shared and sum(_holds(s, _CARS_ID) for s in found) >= 2:
            raise ListError('build', "the cars' lists can't be read")
        sl._read(t, run, game, _stock(game), os.path.join(work, 'stock'), FILTERS)
        stock = _tables(os.path.join(work, 'stock'))
        spare = queue.Queue()                            # (UaTool holds its mappings to itself: a copy each)
        for n in range(sl.READERS):
            d = os.path.join(work, 'maps', str(n))
            os.makedirs(d)
            shutil.copy2(t['usmap'], d)
            spare.put(os.path.join(d, os.path.basename(t['usmap'])))

        def each(fn, jobs):
            def one(job):
                mine = spare.get()
                try:
                    return fn(mine, *job)
                finally:
                    spare.put(mine)
            with ThreadPoolExecutor(sl.READERS) as ex:
                return list(ex.map(one, jobs))

        def load(usmap, src, key):
            dst = os.path.join(work, 'json', key + '.json')
            run([t['uatool'], 'dumpjson', src, usmap, dst], 'reading %s' % os.path.basename(src))
            with open(dst, encoding='utf-8') as f:
                return json.load(f)

        gone = [k for k in shared if k not in stock]
        if gone:
            raise ListError('build', "the game's %s isn't where it should be" % gone[0].rsplit('/', 1)[-1])
        jobs = [(stock[k], 's%d' % n) for n, k in enumerate(shared)]
        jobs += [(c[k], 'c%d-%d' % (i, n)) for n, k in enumerate(shared) for i, c in enumerate(carried) if k in c]
        whose = {'c%d-%d' % (i, n): os.path.basename(s) for i, s in enumerate(found) for n in range(len(shared))}

        def theirs_or_not(usmap, src, key):
            try:
                return load(usmap, src, key)
            except (ListError, OSError, ValueError) as e:
                if key in whose:
                    raise CarError(whose[key], '%s: %s' % (whose[key], e))
                raise
        read = dict(zip([j[1] for j in jobs], each(theirs_or_not, jobs)))
        counts, wants, writes, mod = {}, {}, [], os.path.join(work, 'mod')
        for n, k in enumerate(shared):
            theirs = [(os.path.basename(found[i]), read['c%d-%d' % (i, n)]) for i, c in enumerate(carried) if k in c]
            if k == BANKS:
                merged = read['s%d' % n]
                for who, j in theirs:
                    try:
                        merged = merge_banks(merged, [j])
                    except ListError as e:
                        raise CarError(who, '%s: %s' % (who, e))
            else:
                merged, brought = merge_rows(read['s%d' % n], theirs)
                for who, names in brought.items():
                    counts[who] = counts.get(who, 0) + len(names)
            wants[k] = _holding(k, merged)
            jp = os.path.join(work, 'json', 'merged-%d.json' % n)
            with open(jp, 'w', encoding='utf-8') as f:
                json.dump(merged, f)
            dst = os.path.join(mod, 'acr', 'Content', 'Data', *k.split('/')) + '.uasset'
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            writes.append((jp, dst))
        each(lambda usmap, jp, dst: run([t['uatool'], 'fromjson', jp, usmap, dst], 'writing %s' % os.path.basename(dst)), writes)
        out = os.path.join(work, 'out')
        os.makedirs(out)
        run([t['retoc'], 'to-zen', '--no-parallel', '--version', 'UE5_6', mod, os.path.join(out, NAME + '.utoc')], 'packing')
        back = os.path.join(work, 'check')
        sl._read(t, run, game, [os.path.join(out, NAME)], back, FILTERS)
        packed = _tables(back)
        if set(packed) != set(shared):
            raise ListError('build', 'the list made has %d of its %d tables' % (len(set(packed) & set(shared)), len(shared)))
        for k, got in zip(shared, each(load, [(packed[k], 'check-%d' % n) for n, k in enumerate(shared)])):
            if _holding(k, got) != wants[k]:
                raise ListError('build', "the list made hasn't all of %s" % k.rsplit('/', 1)[-1])
        if real and sl._game_running():                  # (never under a running game)
            raise ListError('running', 'the game started')
        os.makedirs(os.path.dirname(_path(game, 'pak')), exist_ok=True)
        remove(game)
        try:
            for x in ('pak', 'ucas', 'utoc'):            # (the .utoc last: a list half there is no list)
                shutil.move(os.path.join(out, NAME + '.' + x), _path(game, x))
        except OSError:
            remove(game)
            raise
        s = settings.load()
        s[SETTING] = sig
        if out_of_it:
            s[SETTING_LEFT] = dict(out_of_it)
        settings.save(s)
        return counts
    except ListError:
        raise
    except (OSError, ValueError, KeyError, TypeError, IndexError, StopIteration, subprocess.SubprocessError) as e:
        raise ListError('build', str(e))
    finally:
        shutil.rmtree(work, ignore_errors=True)
        try:
            os.rmdir(os.path.dirname(work))
        except OSError:
            pass
