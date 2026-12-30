"""The entry a stage made with ACR Builder needs in the game's stage list, made here when its package came without one.

ACR Builder puts a stage in a container of its own (acrb_s_<name>_P) and the entries of every stage on its maker's PC in one more,
zz_acrb_registry_9999_P. Shared without that one, the stage is in ~mods and nowhere in the game: five of the nine stages waiting on
/mods on 30 Dec 2026. Shared with it, it names its maker's other stages too, ones nobody else has (stagelist.lower, launcher_gone).

What an entry says is read from the stage's own files, the rest is the game's own row of a stage of that surface:
  its level           /Game/ACRB/Stages/<id>/<id>, and <id>FullForward the one way it is driven
  its host            the game's level it was built on: two of that level's cells are in it. Its data layers, weather and AI lines are
                      the host's: with another level's the game crashes as the stage loads
  its length          the pace notes' "Finish" less the run-up (250 m: within 25 m of ACR Builder's own on the three Cévennes stages)
  its surface         ACR Builder's tarmac ("Goudron") is among its materials, else gravel
  its map             its own pictures, drawn by ACR Builder
  its name            the one the site knows it by in the game's telemetry, when somebody has driven it; else from its id. The same on
                      every PC: events and runs know a stage by it

Tried in the game with the five (test entries with these values): each loads and drives."""
import copy
import os
import re

PART = re.compile(r'^acrb_s_.+_P$', re.I)
CELL = re.compile(rb'(?<![0-9A-Za-z_])[0-9A-Z]{25}(?=\.umap)')
START_M = 250.0
# whose rows are the model, by the stage's surface
MODEL = {'Tarmac': 'AlsaceS4SaverneFullForward', 'Gravel': 'WelesS4HafrenSouthFullForward'}
# ... and what is the host level's instead
HOSTS = ('DataLayers', 'CarsData', 'WeatherConfig')
LEVELS, TRACKS, VARIANTS, PLACES, TEXTURES = TABLES = (
    'Database/Main/Common/DT_Levels', 'Database/Main/TrackSelection/DT_Tracks', 'Database/Main/TrackSelection/DT_TracksVariants',
    'Database/Main/TrackSelection/DT_TracksLocations', 'Database/Main/TrackSelection/DT_TracksTextures')
_seen = {}                                           # stages(): {index: (its size and time, [ids])}


def package(ident):
    return '/Game/ACRB/Stages/%s/%s' % (ident, ident)


def stages(game):
    """ACR Builder's stages in the game: [(container without its extension, id)], whether they have an entry or not."""
    from . import community, stagelist
    out = []
    for d in stagelist._folders(game) if game else ():
        try:
            names = sorted(os.listdir(d))
        except OSError:
            continue
        for n in names:
            if not n.lower().endswith('.utoc') or not PART.match(n[:-len('.utoc')]):
                continue
            p = os.path.join(d, n)
            try:
                st = os.stat(p)
                key = (st.st_size, st.st_mtime_ns)
                if _seen.get(p, (None,))[0] != key:
                    with open(p, 'rb') as f:
                        data = f.read()
                    _seen[p] = (key, [i for i in community.pack_stages(p)
                                      if stagelist.package_id(package(i)).to_bytes(8, 'little') + b'\x00\x00\x00\x01' in data])
            except OSError:
                continue
            out += [(p[:-len('.utoc')], i) for i in _seen[p][1]]
    return out


def host(game, index, levels):
    """The game's level a stage was built on: the one whose cells are in it (index: its .utoc's bytes; levels: the names of the
    game's own levels' packages). None: not known."""
    cells, votes = set(CELL.findall(index)), {}
    if not cells:
        return None
    for p in _stock_indexes(game):
        with open(p, 'rb') as f:
            data = f.read()
        n = sum(c + b'.umap' in data for c in cells)
        if n:
            for lv in levels:
                if (lv + '.umap').encode('ascii', 'replace') in data:
                    votes[lv] = votes.get(lv, 0) + n
    best = sorted(votes, key=lambda k: -votes[k])
    return best[0] if best and (len(best) == 1 or votes[best[0]] > votes[best[1]]) else None


def _stock_indexes(game):
    from . import stagelist
    d = stagelist._paks(game)
    return [os.path.join(d, n) for n in sorted(os.listdir(d))
            if n.lower().endswith('.utoc') and stagelist._STOCK.match(n[:-len('.utoc')]) and not n.lower().startswith('global')]


def surface(index, ident):
    return 'Tarmac' if re.search(('MI_%s_Goudron' % re.escape(ident)).encode('ascii', 'replace'), index) else 'Gravel'


def length(notes):
    """The stage's length in km, from its pace notes' rows (DT_Pacenote<id>). None: they say no finish."""
    from .stagecalendars import _prop
    end = None
    for r in notes:
        words = [t.get('Value') for v in (_prop(r, 'TokenList') or {}).get('Value') or [] for t in v.get('Value') or []]
        at = (_prop(r, 'SplineDistanceM') or {}).get('Value')
        if 'Finish' in words and isinstance(at, (int, float)):
            end = float(at)
    return round(max(0.1, (end - START_M) / 1000), 1) if end else None


def words(ident):
    """'AcrbStradaProvinciale72DelPassoDelle' -> 'Strada Provinciale 72 Del Passo Delle'."""
    s = re.sub(r'^Acrb', '', str(ident))
    return ' '.join(re.findall(r'[A-Z]+(?![a-z])|[A-Z]?[a-z]+|\d+', s)) or str(ident)


def names(ident, track=None, places=()):
    """(its place, its name) in the game's menu: together, cut at 32 characters, what the telemetry calls it (track, when the site
    knows it). places: names to try as the place's, its card's."""
    own = words(ident)
    if not track:
        return own, own
    track = str(track)
    for p in places:
        if p and track.lower().startswith(str(p).lower() + ' '):
            return track[:len(p)], track[len(p) + 1:]
    half = len(track) // 2
    if len(track) % 2 and track[:half] == track[half + 1:] and track[half] == ' ':
        return track[:half], track[:half]                # ("Durdos 556 Haj Durdos 556 Haj")
    a, _sp, b = track.partition(' ')
    return (a, b) if b else (own, own)


def rows(bases, ident, lv, km, surf, place, name):
    """Its rows in each of TABLES, from the game's own (bases: {table: its rows}). lv: its host's row in DT_Levels.
    Raises KeyError: the game has no such row."""
    from . import stagecalendars as sc
    by = {t: {r['Name']: r for r in bases[t]} for t in TABLES}
    track_of = {sc._ref(sc._prop(r, 'Asset'))[1]: r for r in bases[TRACKS]}
    host_v = next(r for r in bases[VARIANTS] if r['Name'].endswith('FullForward') and
                  sc._ref(sc._prop(r, 'Track'))[1] == track_of[lv]['Name'])
    model = by[VARIANTS][MODEL[surf]]
    model_t = by[TRACKS][sc._ref(sc._prop(model, 'Track'))[1]]
    model_p = by[PLACES][sc._ref(sc._prop(model_t, 'Location'))[1]]
    forward, where = ident + 'FullForward', ident + 'Place'

    def new(r, called):
        r = copy.deepcopy(r)
        r['Name'] = called
        return r

    def take(row, prop, other):
        p = copy.deepcopy(sc._prop(other, prop))
        row['Value'] = [p if x.get('Name') == prop else x for x in row['Value']]

    def one(row, prop, ref):
        """A list of references with this one alone."""
        p = sc._prop(row, prop)
        first = copy.deepcopy(p['Value'][0])
        first['Name'] = '0'
        sc._set_ref(first, ref)
        p['Value'] = [first]

    level = new(by[LEVELS][lv], ident)
    path = sc._prop(level, 'Value')['Value']['AssetPath']
    path['PackageName'], path['AssetName'] = package(ident), ident
    track = new(model_t, ident)
    sc._text(sc._prop(track, 'Name'), name)
    sc._set_ref(sc._prop(track, 'Map'), ident + 'Map')
    sc._set_ref(sc._prop(track, 'Asset'), ident)
    sc._set_ref(sc._prop(track, 'Location'), where)
    one(track, 'Variants', forward)
    take(track, 'WeatherTypesDistribution', track_of[lv])
    variant = new(model, forward)
    for p in ('Name', 'StageName'):
        sc._text(sc._prop(variant, p), name)
    sc._set_ref(sc._prop(variant, 'Track'), ident)
    sc._set_ref(sc._prop(variant, 'MapSmall'), ident + 'VariantMap')
    sc._set_ref(sc._prop(variant, 'ElevationMap'), ident + 'Elevation')
    for p in HOSTS:
        take(variant, p, host_v)
    sc._prop(variant, 'Length')['Value'] = km
    parts = (sc._prop(variant, 'Sectors') or {}).get('Value') or []
    for s in parts:
        sc._prop(s, 'Length')['Value'] = round(km / len(parts), 1)
    spot = new(model_p, where)
    sc._text(sc._prop(spot, 'Name'), place)
    sc._text(sc._prop(spot, 'HistoryAndTrivia'), 'Made with ACR Builder.')
    sc._set_ref(sc._prop(spot, 'Logo'), 'TEST_ACR')      # (the game's own neutral plate: not "Rally Alsace" on the car)
    sc._set_ref(sc._prop(spot, 'Country'), 'Other')
    one(spot, 'Tracks', ident)
    sc._set_ref(sc._prop(spot, 'DefaultVariant'), forward)
    pics = []
    for row, file in (('Map', 'Map'), ('VariantMap', 'MapVariant'), ('Elevation', 'Elevation')):
        r = new(bases[TEXTURES][0], ident + row)
        path = sc._prop(r, 'Value')['Value']['AssetPath']
        path['PackageName'], path['AssetName'] = '/Game/ACRB/Stages/%s/UI/T_%s%s' % (ident, ident, file), 'T_%s%s' % (ident, file)
        pics.append(r)
    return {LEVELS: [level], TRACKS: [track], VARIANTS: [variant], PLACES: [spot], TEXTURES: pics}


def table(base, own):
    """The game's table (UaTool's JSON) with these rows alone, their words in its name map: one more set's copy (stagelist.merge)."""
    from . import stagecalendars as sc
    from .stagelist import _rows
    a = dict(base, NameMap=list(base['NameMap']), Exports=[
        dict(e, Table=dict(e['Table'], Data=list(own))) if isinstance(e, dict) and 'Table' in e else e for e in base['Exports']])
    _rows(a)[:] = own

    def said(v):
        if isinstance(v, dict):
            for k, x in v.items():
                if isinstance(x, str) and k in ('Name', 'Value', 'PackageName', 'AssetName'):
                    yield x
                elif isinstance(x, (dict, list)):
                    yield from said(x)
        elif isinstance(v, list):
            for x in v:
                yield from said(x)
    sc._name(a, *dict.fromkeys(said(own)))
    return a
