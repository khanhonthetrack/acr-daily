"""Rally Weekend for WRC Generations' stages (the COMMUNITY page's 'wrcg' set, stageexport.py).

Stage Exporter's pack (Sando Rally's Stage Export Tool underneath) adds its stages to the game's stage list, marks their
tracks Free Practice only (DT_Tracks RaceEventTypes [FreePractice]) and adds no Rally Weekend calendar, and the game's
Rally Weekend menu lists a location only with calendars of its own. So beside the pack goes a small container of ours,
NAME, loaded after it (its name sorts after the pack's, and starts as the 'wrcg' set's files do: the stage switch
shows and hides it with the pack), holding three tables:
  DT_Tracks                      the pack's, its tracks opened to Free Practice and the offline Rally Weekend (never the
                                 online or challenge modes: TYPES);
  DT_TracksLocations             the pack's, the [MOD] locations' text without "Free Practice only";
  DT_RallyWeekendCalendarPreset  the game's calendars and three per [MOD] location, <location>WeekendShort / Medium /
                                 Long (1, 2 and 3 days, copies of Wales', each day on the location's stages).
It is made on the player's PC with Sando's own tools in their copy of the Stage Export Tool (bin\\retoc\\retoc.exe,
bin\\uatool\\UaTool.exe dumpjson / fromjson, bin\\acr_stage.usmap): the game's and the pack's tables are read from their
containers there, edited as JSON, packed again, and never leave the PC. The tables are the pack's own, so after the pack
changes (a stage made or taken out, a rebuild) they are made again (build), or taken out when they can't be (remove):
an old copy would hide the new stages (stale).

Albert Palahí's Tossa de Mar is a pack made with the same tools (the same tables, the same Free Practice only): it gets
calendars of ours the same way (PACKS: a pack's kind is its COMMUNITY set; his locations' text is kept).
"""
import copy
import json
import os
import re
import shutil
import subprocess

from . import settings

NAME = 'pakchunk99-wrcgzcalendars_P'
PACK = 'pakchunk99-WrcgStages_P'
EXTS = ('pak', 'ucas', 'utoc')
# The packs made this way, by the COMMUNITY page's set: Stage Exporter's, and Albert Palahí's Tossa de Mar (a pack of
# his made with the same tools, the same Free Practice only; the user, 4 Dec 2026: "make Tossa work in Rally Weekend
# too"). Each: its container; ours beside it (named to load after it and to start as its set's files do, for the stage
# switch); the settings keys of the pack it was made for and of its stages' locations; the calendars' text; whether
# its locations' text is changed (Stage Exporter's says "Free Practice only"; Albert's is his own, kept).
PACKS = {
    'wrcg': {'pack': PACK, 'name': NAME, 'setting': 'wrcgCalendars', 'locations': 'wrcgLocations',
             'text': 'Stages imported from WRC Generations.', 'word': True},
    'palahi': {'pack': 'tossasantfeliudemo_P', 'name': 'tossasantfeliuzcalendars_P', 'setting': 'palahiCalendars',
               'locations': 'palahiLocations', 'text': 'Stages by Albert Palahí (patreon.com/cw/AlbertPalahi).',
               'word': False},
}
PREFIX = 'Wrcg'                                   # (the pack's location, track and variant rows)
TYPES = ('FreePractice', 'Rally')                 # (DT_RaceEventTypes rows: Free Practice, the offline Rally Weekend)
TEMPLATE = 'Wales'                                # (whose calendars are copied: their days, service parks, weather)
LENGTHS = (('Short', 1), ('Medium', 2), ('Long', 3))
DB = 'acr/Content/Data/Database/Main/'
TABLES = {'tracks': DB + 'TrackSelection/DT_Tracks', 'locations': DB + 'TrackSelection/DT_TracksLocations',
          'calendars': DB + 'Common/DT_RallyWeekendCalendarPreset'}
TEXT = 'Stages imported from WRC Generations.'
SETTING = 'wrcgCalendars'                         # settings: the pack's signature the calendars were made for
LOCATIONS = 'wrcgLocations'                       # settings: {stage id: its location row} (rallyweekend.location_preset)
WORK = 'ACRDaily-build'


class CalendarError(Exception):
    """kind: 'tools' (the Stage Export Tool's own tools aren't there), 'build' (a step failed: its words)."""

    def __init__(self, kind, detail=''):
        super().__init__(detail or kind)
        self.kind, self.detail = kind, detail


# ---------------------------------------------------------------------- the pack and its calendars

def _paks(game):
    return os.path.join(game, 'acr', 'Content', 'Paks')


def pack_dir(game, kind='wrcg'):
    """The folder the pack is in (~mods; Stage Exporter's before its 1.5 and Albert's own installer: Paks), or None
    without one in the game."""
    pack = PACKS[kind]['pack']
    for d in (os.path.join(_paks(game), '~mods'), _paks(game)):
        if os.path.isfile(os.path.join(d, pack + '.utoc')):
            return d
    return None


def parked(game, kind='wrcg'):
    """The pack is in the game but hidden by the stage switch (its files renamed <name>.acrdaily-off)."""
    return any(os.path.isfile(os.path.join(d, PACKS[kind]['pack'] + '.utoc.acrdaily-off'))
               for d in (os.path.join(_paks(game), '~mods'), _paks(game)))


def signature(game, kind='wrcg'):
    """The pack as it is now (its index's and data's sizes and times) and the game's build, or None without a pack.
    (The build: the game's 0.7 changed the calendars' table, so calendars made before an update are made again.)"""
    d = pack_dir(game, kind)
    if not d:
        return None
    from .community import game_build
    try:
        return ';'.join(['%d-%d' % (os.path.getsize(p), int(os.path.getmtime(p)))
                         for p in (os.path.join(d, PACKS[kind]['pack'] + '.' + x) for x in ('utoc', 'ucas'))] +
                        ['build %s' % (game_build(game) or '?')])
    except OSError:
        return None


def present(game, kind='wrcg'):
    """The folders holding our calendars (shown, not parked)."""
    return [d for d in (os.path.join(_paks(game), '~mods'), _paks(game))
            if os.path.isfile(os.path.join(d, PACKS[kind]['name'] + '.utoc'))]


def stale(game, kind='wrcg'):
    """Our calendars are in the game but were made for another pack (or none is there now)."""
    return bool(present(game, kind)) and (settings.load().get(PACKS[kind]['setting']) or None) != signature(game, kind)


def remove(game, kind='wrcg'):
    """Our calendars out of the game (shown or parked). -> whether any were there."""
    gone = False
    name = PACKS[kind]['name']
    for d in (os.path.join(_paks(game), '~mods'), _paks(game)):
        for x in EXTS:
            for n in (name + '.' + x, name + '.' + x + '.acrdaily-off'):
                try:
                    os.remove(os.path.join(d, n))
                    gone = True
                except OSError:
                    pass
    s = settings.load()
    if s.pop(PACKS[kind]['setting'], None) is not None:
        settings.save(s)
    return gone


def remove_all(game):
    """Every pack's calendars of ours out of the game. -> whether any were there."""
    return any([remove(game, k) for k in PACKS])


def drop_orphans(game):
    """Calendars of ours whose pack is gone from the game (not hidden: taken out, Tossa uninstalled) out too: their
    tracks table names stages that aren't there. -> the packs' kinds whose calendars went."""
    return [k for k in PACKS if not pack_dir(game, k) and not parked(game, k) and remove(game, k)]


def tools(tool, game=None):
    """Sando's tools: {retoc, uatool, usmap}, in the Stage Export Tool (tool: its folder), else wherever else the app
    has them (stagelist.tools: a stage download of his, his tool unpacked in the app's folder: Tossa's players may have
    no Stage Export Tool), or None. game: its build's mappings in the app (stagelist.mappings), if any, in place of his
    (the game's 0.7 changed the calendars' table)."""
    from .stagelist import tools as anywhere
    return anywhere(tool, game)


# ---------------------------------------------------------------------- the tables, as UaTool's JSON (UAssetAPI)

def _rows(asset):
    return asset['Exports'][0]['Table']['Data']


def _prop(row, name):
    return next((p for p in row['Value'] if p.get('Name') == name), None)


def _ref(prop):
    """A DBReference struct's (table, row)."""
    v = {p['Name']: p['Value'] for p in prop['Value']}
    return v.get('Table'), v.get('Row')


def _set_ref(prop, row):
    for p in prop['Value']:
        if p['Name'] == 'Row':
            p['Value'] = row


def _text(prop, s):
    """A text shown as it is in every language (as the pack's own [MOD] names are)."""
    for k in ('TableId', 'Namespace', 'SourceString', 'LocalizedString'):
        prop.pop(k, None)
    prop.update({'Flags': 0, 'HistoryType': 'None', 'CultureInvariantString': s, 'Value': None})


def _name(asset, *names):
    """Names an edited table refers to, in its name map: among the names its data uses (the first
    NamesReferencedFromExportDataCount), which are the only ones a package packed for the game keeps (the rest are
    lost: a row named UnknownExport). Names are strings in the JSON, so the ones after move up a place."""
    have = set(asset['NameMap'])
    at = int(asset.get('NamesReferencedFromExportDataCount') or len(asset['NameMap']))
    for n in names:
        if n and n not in have:
            asset['NameMap'].insert(at, n)
            at += 1
            have.add(n)
    if 'NamesReferencedFromExportDataCount' in asset:
        asset['NamesReferencedFromExportDataCount'] = at


def open_tracks(tracks, types=TYPES):
    """The pack's Wrcg tracks opened to `types`. -> {location row: [its stages' variant rows]} (in the table's order)."""
    stages = {}
    for row in _rows(tracks):
        loc = _prop(row, 'Location')
        if loc is None or not str(_ref(loc)[1] or '').startswith(PREFIX):
            continue
        variants = _prop(row, 'Variants')
        stages.setdefault(_ref(loc)[1], []).extend(_ref(v)[1] for v in (variants or {}).get('Value') or [])
        ev = _prop(row, 'RaceEventTypes')
        if ev is None or not ev.get('Value'):
            raise CalendarError('build', '%s has no race event types to open' % row['Name'])
        model = ev['Value'][0]
        ev['Value'] = []
        for i, t in enumerate(types):
            e = copy.deepcopy(model)
            e['Name'] = str(i)
            _set_ref(e, t)
            ev['Value'].append(e)
        _name(tracks, *types)
    return stages


def word_locations(locations, text=TEXT):
    """The [MOD] locations' text, without "Free Practice only"."""
    for row in _rows(locations):
        if row['Name'].startswith(PREFIX):
            p = _prop(row, 'HistoryAndTrivia')
            if p is not None:
                _text(p, text)


def add_calendars(calendars, stages, location_names=None, keys=None, text=TEXT):
    """Three calendars per location with stages (copies of TEMPLATE's), each day's entries cut to its stages; keyed
    <keys[location] or the location>Weekend<length>, described `text`."""
    added = []
    for loc, variants in stages.items():
        if not variants:
            continue
        name = (location_names or {}).get(loc) or '[MOD] ' + loc[len(PREFIX):]
        for length, days in LENGTHS:
            key = '%sWeekend%s' % ((keys or {}).get(loc, loc), length)
            if any(r['Name'] == key for r in _rows(calendars)):
                raise CalendarError('build', 'a calendar %s is there already' % key)
            src = next((r for r in _rows(calendars) if r['Name'].lower() == ('%sWeekend%s' % (TEMPLATE, length)).lower()), None)
            if src is None:
                raise CalendarError('build', 'no %sWeekend%s calendar to copy' % (TEMPLATE, length))
            row = copy.deepcopy(src)
            row['Name'] = key
            # ('Rally [MOD] France - 2 days'; a location named a rally already as it is: 'Costa Brava Rally - 2 days',
            # 'Rallye du Touquet - 2 days')
            _text(_prop(row, 'Name'), '%s - %d day%s' % (name if re.search(r'\bRall(?:y|ye)\b', name) else 'Rally ' + name,
                                                         days, 's' if days > 1 else ''))
            _set_ref(_prop(row, 'Location'), loc)
            desc = _prop(row, 'PresetDescription')
            if desc is not None:
                _text(desc, text)
            for day in _prop(row, 'CalendarDays')['Value']:
                entries = _prop(day, 'Entries')
                entries['Value'] = entries['Value'][:len(variants)]
                for e, entry in zip(entries['Value'], variants):
                    _set_ref(_prop(e, 'Track'), entry)
            _rows(calendars).append(row)
            _name(calendars, key, 'TracksLocations', 'TracksVariants', loc, *variants)
            added.append(key)
    return added


def location_names(locations):
    """{location row: its name as the game shows it} for the pack's locations ('[MOD] France')."""
    out = {}
    for row in _rows(locations):
        p = _prop(row, 'Name')
        if row['Name'].startswith(PREFIX) and p is not None and p.get('CultureInvariantString'):
            out[row['Name']] = p['CultureInvariantString']
    return out


# ---------------------------------------------------------------------- made on the PC

def _run(args, what):
    r = subprocess.run(args, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                       creationflags=0x08000000 if os.name == 'nt' else 0, timeout=900)
    if r.returncode != 0:
        tail = r.stdout.decode('utf-8', 'replace').strip().splitlines()[-2:]
        raise CalendarError('build', '%s failed: %s' % (what, ' / '.join(tail) or 'exit %d' % r.returncode))


def work_dir(game):
    """Where they are made: the top of the game's drive (the pack is linked there, not copied: the same drive)."""
    drive = os.path.splitdrive(os.path.abspath(game))[0] or os.path.abspath(os.sep)
    return os.path.join(drive + os.sep, WORK, 'calendars')


def _stock_dir(game, into):
    """The game's own containers (only: none of the mods', ours or the other packs' calendars of ours), linked into
    `into` (the same drive), for reading the game's calendars."""
    from .stagelist import _STOCK
    os.makedirs(into, exist_ok=True)
    for n in os.listdir(_paks(game)):
        stem = n.split('.', 1)[0]
        if _STOCK.match(stem) and os.path.isfile(os.path.join(_paks(game), n)):
            try:
                os.link(os.path.join(_paks(game), n), os.path.join(into, n))
            except OSError:
                shutil.copy2(os.path.join(_paks(game), n), os.path.join(into, n))
    return into


def build(game, tool, run=None, kind='wrcg'):
    """Our calendars made for the pack in the game now and put beside it (None: no pack, and any calendars of ours
    taken out). -> the calendars added. Raises CalendarError ('tools', 'build'): then any old ones are taken out too."""
    run = run or _run
    spec = PACKS[kind]
    pack, name = spec['pack'], spec['name']
    d = pack_dir(game, kind)
    if not d:
        if not parked(game, kind):                # (hidden by the stage switch: left as they are, with the pack)
            remove(game, kind)
        return None
    t = tools(tool, game)
    if not t:
        remove(game, kind)
        raise CalendarError('tools', "the Stage Export Tool's own tools aren't there")
    work = work_dir(game)
    shutil.rmtree(work, ignore_errors=True)
    remove(game, kind)
    try:
        sig = signature(game, kind)
        paks = os.path.join(work, 'paks')
        os.makedirs(paks)
        for x in EXTS:
            os.link(os.path.join(d, pack + '.' + x), os.path.join(paks, pack + '.' + x))
        for n in os.listdir(_paks(game)):
            if n.lower().startswith('global.'):
                shutil.copy2(os.path.join(_paks(game), n), os.path.join(paks, n))
        legacy = os.path.join(work, 'legacy')
        run([t['retoc'], 'to-legacy', '--version', 'UE5_6', '--no-shaders', '--filter', 'DT_Tracks', paks, legacy],
            "reading the pack's tables")
        run([t['retoc'], 'to-legacy', '--version', 'UE5_6', '--no-shaders', '--filter', 'DT_RallyWeekendCalendarPreset',
             _stock_dir(game, os.path.join(work, 'game')), legacy], "reading the game's calendars")
        js = {}
        for k, rel in TABLES.items():
            src = os.path.join(legacy, *rel.split('/')) + '.uasset'
            if not os.path.isfile(src):
                raise CalendarError('build', '%s is not where it should be' % rel.rsplit('/', 1)[-1])
            out = os.path.join(work, k + '.json')
            run([t['uatool'], 'dumpjson', src, t['usmap'], out], 'reading %s' % rel.rsplit('/', 1)[-1])
            with open(out, encoding='utf-8') as f:
                js[k] = json.load(f)
        stages = open_tracks(js['tracks'])
        if spec['word']:
            word_locations(js['locations'], spec['text'])
        added = add_calendars(js['calendars'], stages, location_names(js['locations']), text=spec['text'])
        mod = os.path.join(work, 'mod')
        for k, rel in TABLES.items():
            jp = os.path.join(work, k + '.edited.json')
            with open(jp, 'w', encoding='utf-8') as f:
                json.dump(js[k], f)
            dst = os.path.join(mod, *rel.split('/')) + '.uasset'
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            run([t['uatool'], 'fromjson', jp, t['usmap'], dst], 'writing %s' % rel.rsplit('/', 1)[-1])
        out = os.path.join(work, 'out')
        os.makedirs(out)
        run([t['retoc'], 'to-zen', '--no-parallel', '--version', 'UE5_6', mod, os.path.join(out, name + '.utoc')], 'packing')
        remove(game, kind)
        for x in EXTS:
            shutil.move(os.path.join(out, name + '.' + x), os.path.join(d, name + '.' + x))
        s = settings.load()
        s[spec['setting']] = sig
        s[spec['locations']] = {v: loc for loc, variants in stages.items() for v in variants}  # (whose calendar a stage is in)
        settings.save(s)
        return added
    except CalendarError:
        remove(game, kind)
        raise
    except (OSError, ValueError, KeyError, TypeError, StopIteration, subprocess.SubprocessError) as e:
        remove(game, kind)
        raise CalendarError('build', str(e))
    finally:
        shutil.rmtree(work, ignore_errors=True)
        try:
            os.rmdir(os.path.dirname(work))
        except OSError:
            pass
