"""One stage list for every set of stages in the game (the COMMUNITY page's TRACKS, communityui.py).

The game lists its stages in nine tables (LISTING: levels, tracks, variants, locations, their pictures, the Rally
Weekend calendars, the loading screens). Every set of stages carries its own copy of them, the game's rows with its
own added: ACR DAILY London's and Lousã's lists (their zz_acrxs_*registry_P), Stage Exporter's WRC Generations pack
and our calendars for it (stagecalendars.py), Sando Rally's list (his Stage Manager's pakchunk99-SandoRegistry_*_P).
The game loads one copy of each table, so on their own only one set's stages show (stageswitch.py parks the others).

With two sets or more in the game, the app makes one more copy, NAME, in ~mods: the game's own tables with every
set's rows added (no set changes a row of the game's: they only add theirs). The game loads it over the sets'
copies: a container whose name ends _<n>_P comes after the plain _P ones and the lower numbers (Sando's list is
_2_P, ACR Remixer's tables _9_P), so _10_P. It is made on the player's PC with Sando's own tools (tools(): retoc, UaTool, the mappings, from the
Stage Export Tool or Sando's stage download), from the game's own files and the sets' tables as they are in the game:
nothing of any set is changed (their files stay where they are, only read), and it never leaves the PC. A set
added, taken out or made again makes it stale (signature): it is made again, or taken out when it can't be.

Before it goes in it is read back from the container just packed, and every table must hold the rows put in it (_check);
the one in the game before, made from the same sets, stays until then (_swap). A set whose tables can't be read is left
out and the others go in (notes: said on its row in DOWNLOADS). One made for an older build of the game, its tables laid
out as they were then, is read with that build's mappings and its rows written as the game has them now (_convert): its
author's files are never changed.

The sets whose own tables keep their tracks to Free Practice and bring no Rally Weekend calendar (OPEN: the overtake.gg
ones) are opened to the offline Rally Weekend in it, with three calendars for each of their locations, as
stagecalendars.py does for Stage Exporter's and Tossa's: events and time trials set a Rally Weekend up on them
(rallyweekend.location_preset, by LOCATIONS in the settings). Such a set alone needs the list too.

ACR Launcher (github.com/VictorLab75/AssettoCorsaRally-Launcher) makes merged tables of its own, LAUNCHER, and sorts the
player's mods into folders in ~mods. Agreed with its developer, 25 Dec 2026: with ACR Daily on the PC its stage tables are
AcrLauncherTables_998_P in ~mods itself, just under our list, with the stages of its folders; it never reads our lists, and
has ours made again before it starts the game (rebuild.py). The sets are looked for in ~mods' folders too, and its tables
are read as one more set, after them: they only add what no set brings (merge), and only while every stage they add is in
the game (launcher_gone): a copy keeps the rows of a stage taken out since. Our list is made whenever they have stages in
them, with every stage table they have (needed, build).
"""
import copy
import json
import os
import queue
import re
import shutil
import subprocess
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager

from . import dlfolder, settings, stageentry
from .setupprogress import Phases

NAME = 'zz_acrdaily_stagelist_999_P'
# Our list's names before (made again under NAME, the old copies taken out: remove). _9_P tied with ACR Remixer's own
# tables, pakchunk99-Tables_Stagegen_9_P (the REMIX stages, 3 Dec 2026: the game's list, London's and the remixed
# stages only), and the game took its copy: Lousã's, Thiérache's and Tossa's Rally Weekends were on stages the game
# didn't have, and the calendar editor crashed (the user, 4 Dec 2026, Tossa's calendar). _10_P loads after it.
# _999_P (13 Dec 2026): Seby31's Créquy brings its stage list as zzz_ACR_MapsTablesCrequy_100_P, above _10_P (the game's
# and Créquy's stages only, with no remixed stage in); still below ACR Remixer's _9999_P (remix.refresh_tables).
OLD_NAMES = ('zz_acrdaily_stagelist_9_P', 'zz_acrdaily_stagelist_10_P')
EXTS = ('pak', 'ucas', 'utoc')
OFF = '.acrdaily-off'
# the tables (under /Game/Data, the game's acr/Content/Data): the stage list
LISTING = ('Database/Main/Common/DT_Levels', 'Database/Main/Common/DT_RallyWeekendCalendarPreset',
           'Database/Main/TrackSelection/DT_Tracks', 'Database/Main/TrackSelection/DT_TracksLocations',
           'Database/Main/TrackSelection/DT_TracksLocationsBackgrounds',
           'Database/Main/TrackSelection/DT_TracksLocationsLogos', 'Database/Main/TrackSelection/DT_TracksTextures',
           'Database/Main/TrackSelection/DT_TracksVariants', 'UI/Datatable/DT_LoadingScreen')
# ... and two more a set's stages may need, put together the same way (22 Dec 2026): the data layers its variants load
# (Balti Racing's Fafe and Ouninpohja, JAnVi's demo: without its own rows a stage has no start, finish or marshals, and
# only one set's copy of the table loads), and the rally plates. A mod with only these is no set of stages (sets).
# (and which AI cars drive a stage: ACR Map Generator's stages bring a row of theirs. ACR Launcher's merged tables have the table too, without it,
# and win: Rally de Côja crashed the game as it loaded, address 0x38, 31 Dec 2026)
AI_CARS = 'Database/Main/AI/DT_AITrackVariantsCarsData'
TABLES = LISTING + ('Database/Main/Common/DT_DataLayers', 'Database/Main/Customization/DT_StickersTrackLogos', AI_CARS)
FILTERS = ('Database/Main/', '/DT_LoadingScreen.')  # (retoc's: parts of the paths of the files it reads)
# the game builds whose tables Sando's mappings (acr_stage.usmap) read right; a build with mappings of its own in the
# app (MAPPINGS\<build>.usmap) is read with those instead. On another the list isn't made (the sets then show one at a
# time) until one for it is checked. (The game's 0.7, build 26756580, changed two of the tables, the Rally Weekend
# calendars and the loading screens: Sando's mappings read them as no table at all. Its mappings were dumped from the
# game itself, by UE4SS, 19 Nov 2026.)
BUILDS = ('25170642',)
MAPPINGS = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'mappings')
SETTING = 'stageList'                            # settings: the containers the list was made from
# The sets whose rows come first in the list: ACR Extra Stages' (London, Lousã: AcrXs). After Stage Exporter's rows,
# their Rally Weekends had no tyres to allocate and the game crashed on the tyre allocation's J (18 Nov 2026: London
# and Lousã, with the very same rows; why is not known). First, they and every other set's after them work (London,
# Lousã and Arena Panzerplatte checked in a Rally Weekend). The others keep the game's own load order. (Oxmod's Thierache:
# ACR Extra Stages' too.)
FIRST = ('acrdaily', 'lousa', 'oxmod', 'uzuschool', 'tcacr')
WORK = 'ACRDaily-build'
READERS = max(1, min(4, (os.cpu_count() or 2) // 2))   # tables read at once (UaTool, one core each: half the PC's at most)
_STOCK = re.compile(r'^(global|pakchunk\d+(optional)?-windows)$', re.I)
# ACR Remixer's tables (remix.py, REMIX): written by its install from the copy of the tables that wins in ~mods then (its
# 0.4.3 reads ~mods in name order: Oxmod's zz_acrxs_oxmod_registry_P, or ours), with its stages' rows added. A copy, so
# it keeps every set's rows as they were then, and nothing rewrites it when a set goes: read as a set's, Thiérache's
# rows came back into our list with Thiérache taken out, listed with no stages, and the game crashed on it (Tossa
# installed in its place, #bug-reports, 5-10 Dec 2026, issue #104). Only its own rows are taken from it: its stages'
# (REMIXED: SG<seed>L<length><stage>...) and the game's rows it adds them to (remixer_rows).
REMIXER = re.compile(r'^pakchunk99-Tables_Stagegen_\d+_P$', re.I)
# ACR Launcher's merged tables (its TableMods.cs; the zz_ one its first versions'): the game's, with every mod's rows as
# they were when it made them
LAUNCHER = re.compile(r'^(zz_)?AcrLauncherTables_\d+_P$', re.I)
# (its stages' names: a REMIX day's SG<seed>L<length><stage>, a licence test's SGN<FNV-1a of its notes><stage>: both
# its own, 11 Dec 2026: the licences' left out of our list, the game's rows naming them kept, and the game crashed on
# DT_TracksTextures as a licence stage went in, "Serial size mismatch")
STAGE_NAME = r'SG(?:\d{1,9}L\d{3,6}|N[0-9A-F]{8})'
REMIXED = re.compile(r'^' + STAGE_NAME + r'[A-Z]')
# The sets whose tracks are Free Practice only in their own tables (DT_Tracks RaceEventTypes [FreePractice]) and that
# bring no Rally Weekend calendar: Neyte's Côte d'Opale, Seby31's Créquy, JAnVi Sim Tech's demo (13 Dec 2026). In our list
# their tracks are opened to the offline Rally Weekend (stagecalendars.TYPES added: never the online modes) and each of
# their locations without calendars gets three (stagecalendars.add_calendars: copies of Wales', 1, 2 and 3 days), so
# events and time trials can be driven on them (the user, 14 Dec 2026: "add the community stages to the list/pool of
# tracks, to the csv league templates and everywhere else"; server leagues.js COMMUNITY_EVENT_GROUPS, from 0.2.16). Their
# calendars' text: who made the stages. (Not checked in the game yet.)
OPEN = {'neyte': 'Stages by Neyte (overtake.gg).', 'crequy': 'Stage by Seby31 (overtake.gg).',
        'janvi': 'Stages by JAnVi Sim Tech (overtake.gg).',
        # (22 Dec 2026)
        'balti': 'Stages by Balti Racing (patreon.com/cw/BaltiRacingTracks).',
        'laukaa': 'Stage by Lari Hoppula (acr.lari.dev).',
        # (24 Dec 2026: SKNN's RP24 Szuter, Free Practice only in its own list: three calendars of its place here)
        'sknn': 'Stage by SKNN (Google Drive).',
        # (24 Dec 2026: Albert Palahí's full Tossa, no calendars in its own list, and Semetín, one of its own)
        'albert': 'Stages by Albert Palahí (patreon.com/cw/AlbertPalahi).',
        # (25 Dec 2026: generaljudas' four Contour stages, Free Practice only, all under one place, Contour Stages: UNION)
        'contour': 'Contour Stages by generaljudas (generaljudas.github.io/contour-track-painter).',
        # (25 Dec 2026: PF track creator's Fafe, a place of its own beside Lousã's: rallyweekend.OWN_PLACE)
        'pftrack': 'Stage by PF track creator (ko-fi.com/pftrackcreator).',
        # (25 Dec 2026: ACR Map Generator's stages, vbrdjgreg's Giraglia the first: none brings a calendar)
        'acrmg': 'Made with ACR Map Generator (github.com/icq4ever/ACRMapGenerator).',
        # (29 Dec 2026: Krzysztof Dej's Dobka - Partecznik, its place called Polska: rallyweekend.OWN_PLACE)
        'dobka': 'Stage by Krzysztof Dej.'}


def is_open(group):
    """A set whose stages have their Rally Weekend from our list: OPEN's, every driver's mod's (drivermods.py: whatever its
    own tables say, its stages can be raced in rallies; a location with calendars of its own keeps them), and since 26 Dec 2026
    any set the app doesn't know, whoever put it in: by hand, or ACR Launcher, from its library or not, and the stages only its merged
    tables list (LAUNCHER_SET). Its stages can be in the pool like the others (server src/poolmods.js), and most of these mods
    are Free Practice only."""
    return group in OPEN or _drivers(group) or _anyones(group)


def _anyones(group):
    """A set nobody here knows (group_of), or ACR Launcher's: not ACR Remixer's, whose stages are the game's own."""
    g = str(group or '')
    return g == LAUNCHER_SET or g.startswith('other:') and not REMIXER.match(g[len('other:'):])


def _drivers(group):
    """A driver's mod's set (stageswitch.learn)."""
    from . import stageswitch
    return str(group or '').startswith(stageswitch.MOD)


def open_text(group, other=None):
    """Its calendars' text in the game: who made the stages."""
    from . import stageswitch
    by = stageswitch.mod_author(group)
    return OPEN.get(group) or ('Stages by %s.' % by if by else other)


# The list Albert Palahí's own installer adds beside his stages (one of a fixed set, by which of them it found): every row of
# it is in the stages' own containers, and after a stage is taken out here it still names it, a stage the game hasn't.
MENU = re.compile(r'^tramosmenu_\d+_P$', re.I)
# Lari Hoppula's Laukaa brings none of TABLES: its database (DA_DBMain, its own copy) names tables of its own for the
# stage list, each made of the game's (whichever copy loads: ours) and its own rows, so it needs nothing of our list to
# show, and its rows stay where they are (own_db). Only its location's Rally Weekend calendars are missing: they go in
# our list's, made from its tracks (OWN_TRACKS).
OWN_TRACKS = 'Database/Rsg/DT_TracksRsg'
OWN_FILTERS = ('Database/Rsg/',)
ROWS = 'listRows'                                # settings: the rows the sets bring, as the tables' names have them (remix.rows_hidden)
NOTES = 'listNotes'                              # settings: what notes() says
LOCATIONS = 'listLocations'                      # settings: {stage id: its calendars' key} (rallyweekend.location_preset)
CALENDARS = 'Database/Main/Common/DT_RallyWeekendCalendarPreset'
TRACKS = 'Database/Main/TrackSelection/DT_Tracks'
LEVELS = 'Database/Main/Common/DT_Levels'
PLACES = 'Database/Main/TrackSelection/DT_TracksLocations'
NAMED = (LEVELS, TRACKS, 'Database/Main/TrackSelection/DT_TracksVariants')      # (the tables whose rows ROWS notes)


def _game_running():
    try:
        from .saveslot import game_running
        return game_running()
    except Exception:
        return False


class ListError(Exception):
    """kind: 'tools' (Sando's tools aren't on this PC), 'build' (a step failed: its words)."""

    def __init__(self, kind, detail=''):
        super().__init__(detail or kind)
        self.kind, self.detail = kind, detail


class _Unwritable(ListError):
    """A table can't be written because of these sets' rows (bad: {set: why}): the list is made without them (build)."""

    def __init__(self, bad):
        super().__init__('build', ' / '.join(bad.values()))
        self.bad = bad


# ---------------------------------------------------------------------- which containers carry the tables

_M = (1 << 64) - 1
_K0, _K1, _K2, _KMUL = 0xc3a5c85c97cb3127, 0xb492b66fbe98f273, 0x9ae16a3b2f90404f, 0x9ddfea08eb382d69


def _f64(s, i):
    return int.from_bytes(s[i:i + 8], 'little')


def _rot(v, n):
    return v if n == 0 else ((v >> n) | (v << (64 - n))) & _M


def _h16(u, v, mul=_KMUL):
    a = ((u ^ v) * mul) & _M
    a ^= a >> 47
    b = ((v ^ a) * mul) & _M
    b ^= b >> 47
    return (b * mul) & _M


def _weak(s, i, a, b):
    w, x, y, z = _f64(s, i), _f64(s, i + 8), _f64(s, i + 16), _f64(s, i + 24)
    a = (a + w) & _M
    b = _rot((b + a + z) & _M, 21)
    c = a
    a = (a + x + y) & _M
    b = (b + _rot(a, 44)) & _M
    return (a + z) & _M, (b + c) & _M


def _swap8(v):
    return int.from_bytes(v.to_bytes(8, 'little'), 'big')


def _short(s):
    """CityHash64 of 8 to 64 bytes (a level's package: '/Game/Levels/Olecko' is 38 of them)."""
    n = len(s)
    if n < 8:
        raise ValueError('only names of 8 bytes or more')
    mul = (_K2 + 2 * n) & _M
    if n <= 16:
        a, b = (_f64(s, 0) + _K2) & _M, _f64(s, n - 8)
        return _h16((_rot(b, 37) * mul + a) & _M, ((_rot(a, 25) + b) * mul) & _M, mul)
    if n <= 32:
        a, b = (_f64(s, 0) * _K1) & _M, _f64(s, 8)
        c, d = (_f64(s, n - 8) * mul) & _M, (_f64(s, n - 16) * _K2) & _M
        return _h16((_rot((a + b) & _M, 43) + _rot(c, 30) + d) & _M, (a + _rot((b + _K2) & _M, 18) + c) & _M, mul)
    a, b, c, d = (_f64(s, 0) * _K2) & _M, _f64(s, 8), _f64(s, n - 24), _f64(s, n - 32)
    e, f, g, h = (_f64(s, 16) * _K2) & _M, (_f64(s, 24) * 9) & _M, _f64(s, n - 8), (_f64(s, n - 16) * mul) & _M
    u = (_rot((a + g) & _M, 43) + (_rot(b, 30) + c) * 9) & _M
    v = (((a + g) & _M ^ d) + f + 1) & _M
    w = (_swap8(((u + v) * mul) & _M) + h) & _M
    x = (_rot((e + f) & _M, 42) + c) & _M
    y = ((_swap8(((v + w) * mul) & _M) + g) * mul) & _M
    z = (e + f + c) & _M
    a = (_swap8(((x + z) * mul + y) & _M) + b) & _M
    b = ((z + a) * mul + d + h) & _M
    return ((b ^ (b >> 47)) * mul + x) & _M


def cityhash64(s):
    """CityHash64 (v1.1, as Unreal Engine has it) of 8 bytes or more (a package's name: package_id)."""
    n = len(s)
    if n <= 64:
        return _short(s)
    x = _f64(s, n - 40)
    y = (_f64(s, n - 16) + _f64(s, n - 56)) & _M
    z = _h16((_f64(s, n - 48) + n) & _M, _f64(s, n - 24))
    v = _weak(s, n - 64, n, z)
    w = _weak(s, n - 32, (y + _K1) & _M, x)
    x = (x * _K1 + _f64(s, 0)) & _M
    left, i = (n - 1) & ~63, 0
    while True:
        x = (_rot((x + y + v[0] + _f64(s, i + 8)) & _M, 37) * _K1) & _M
        y = (_rot((y + v[1] + _f64(s, i + 48)) & _M, 42) * _K1) & _M
        x ^= w[1]
        y = (y + v[0] + _f64(s, i + 40)) & _M
        z = (_rot((z + w[0]) & _M, 33) * _K1) & _M
        v = _weak(s, i, (v[1] * _K1) & _M, (x + w[0]) & _M)
        w = _weak(s, i + 32, (z + w[1]) & _M, (y + _f64(s, i + 16)) & _M)
        z, x = x, z
        i += 64
        left -= 64
        if left == 0:
            break
    return _h16((_h16(v[0], w[0]) + (y ^ (y >> 47)) * _K1 + z) & _M, (_h16(v[1], w[1]) + x) & _M)


def package_id(name):
    """A package's id in the game's containers (FPackageId: CityHash64 of its name, lower case, UTF-16)."""
    return cityhash64(name.lower().encode('utf-16-le'))


# a table's data in a container's index: its package id, then chunk 0 of type 1 (ExportBundleData)
_CHUNKS = {t: package_id('/Game/Data/' + t).to_bytes(8, 'little') + b'\x00\x00\x00\x01' for t in (*TABLES, OWN_TRACKS)}


def _paks(game):
    return os.path.join(game, 'acr', 'Content', 'Paks')


def _folders(game):
    """Paks, ~mods and every folder in it (the game loads those too: ACR Launcher sorts the mods into them)."""
    return [_paks(game)] + [d for d, _dirs, _files in os.walk(os.path.join(_paks(game), '~mods'))]


def in_subfolder(game, stem):
    """The container is in a folder of ~mods, not in Paks or ~mods itself (where the app puts its own)."""
    return os.path.dirname(stem) not in (_paks(game), os.path.join(_paks(game), '~mods'))


def pak_order(stem):
    """Where the game loads a container among the others (a higher one wins a table both have): as Unreal does it,
    a patch (_P) above the rest, by its number (_<n>_P) when it has one."""
    base = os.path.basename(stem)
    order = 4 if base.lower().startswith('acr-') else 3
    if base.endswith('_P'):
        m = re.search(r'_(\d+)_P$', base)
        n = int(m.group(1)) if m else 0
        order += 100 * (n + 1 if n >= 1 else 1)
    return order


LOWERED = 'listsLowered'                         # settings: {the name it has now (lower case): the name it came with}
UNDER = 997                                      # (ours is _999_P, ACR Launcher's _998_P: agreed with its developer)


def lowered():
    """The other programs' lists put under ours: {name now, lower case: the name it came with}."""
    got = settings.load().get(LOWERED)
    return got if isinstance(got, dict) else {}


def over_ours(game, found):
    """The lists among these containers (carriers') that would load over ours, or level with it (the game then takes the first by name):
    [path without extension]. ACR Builder's zz_acrb_registry_9999_P, in two players' logs and in the Cévennes stages shared on the site,
    and worldlaps' worldlaps_menu_999_P: the game took them, and the tracks and Rally Weekends only ours has were missing (issue #235).
    A driver's mod's, one put in by hand or by a program nobody here knows; not ACR Remixer's, written from ours."""
    return [s for s, t in found if pak_order(s) >= pak_order(NAME) and not REMIXER.match(os.path.basename(s)) and
            any(x in LISTING for x in t) and (group_of(s).startswith('other:') or _drivers(group_of(s)))]


def _owner(game, stem):
    """The app's record that has this container's files (put in from DOWNLOADS, or from MY MODS) -> (its records, how they are saved,
    its id), or None."""
    from . import addmod, community
    low = stem.lower()
    for recs, save in ((community.installed(game), community._save_installed), (addmod.added(game), addmod._save)):
        for k, r in recs.items():
            if any(str(n).rsplit('.', 1)[0].lower() == low for n in r.get('files') or ()):
                return recs, save, k
    return None


def lower(game, found, over=None, under=UNDER):
    """Those lists (over: others than over_ours, the cars': carlist.py) put under ours, with a lower number in their name, nothing in them changed: ours stays _999_P, the name ACR Launcher
    knows, and has their stages in. One made anew by its program takes the place of the one lowered before; two mods' of one name stay
    two. The app's record of a mod says its new name, so REMOVE takes it out. -> {name now: before}."""
    names, done = lowered(), {}
    for stem in over_ours(game, found) if over is None else over:
        d, was = os.path.split(stem)
        for n in range(under, under - 50, -1):
            now = re.sub(r'_\d+_P$', '_%d_P' % n, was)
            if not any(os.path.exists(os.path.join(d, now + '.' + x)) for x in EXTS) or \
                    names.get(now.lower()) == was and not _owner(game, now) and not _owner(game, was):
                break
        else:
            continue
        moved = []
        try:
            for x in ('utoc', 'ucas', 'pak'):            # (its index first: without it the game sees none of it)
                if os.path.isfile(stem + '.' + x):
                    os.replace(stem + '.' + x, os.path.join(d, now + '.' + x))
                    moved.append(x)
            own = _owner(game, was)
            if own:
                recs, save, k = own
                files = recs[k]['files']
                recs[k]['files'] = [now + n[len(was):] if str(n).rsplit('.', 1)[0].lower() == was.lower() else n for n in files]
                save(game, recs)
        except OSError:                                  # (held by another program: as it was)
            for x in reversed(moved):
                try:
                    os.replace(os.path.join(d, now + '.' + x), stem + '.' + x)
                except OSError:
                    pass
            continue
        done[now] = names[now.lower()] = was
    if done:
        s = settings.load()
        s[LOWERED] = names
        settings.save(s)
    return done


def carriers(game):
    """The containers in the game (not parked) that carry the stage list's tables, other than the game's own and
    ours: [(path without extension, [its tables])], in the order the game loads them (the last wins). ACR Launcher's
    merged tables are none of them (launcher_paks)."""
    return [c for c in _carrying(game) if not LAUNCHER.match(os.path.basename(c[0]))]


def describe(game):
    """The diagnostics' lines about the stage tables in the game (issue #251: tracks said to be installed and not in the game, and nothing sent
    named the files that decide it): every container with one, in the order the game loads them, whose copy of each table it takes, and the files
    of an installed track that aren't there. For us, so in English. Never raises."""
    out = []
    try:
        root = _paks(game)
        found = _carrying(game)
        for d in _folders(game):
            for n in (NAME, *OLD_NAMES):
                if os.path.isfile(os.path.join(d, n + '.utoc')):
                    found.append((os.path.join(d, n), _tables_in(os.path.join(d, n + '.utoc'))))
        found.sort(key=lambda c: (pak_order(c[0]), c[0].lower()))
        for stem, tables in found:
            st = os.stat(stem + '.utoc')
            gone = [x for x in ('ucas', 'pak') if not os.path.isfile(stem + '.' + x)]
            out.append('%5d  %s (%s UTC): %s%s' % (pak_order(stem), os.path.relpath(stem, root).replace(os.sep, '/'),
                                                   time.strftime('%Y-%m-%d %H:%M', time.gmtime(st.st_mtime)),
                                                   ', '.join(t.rsplit('/', 1)[-1] for t in tables) or 'no stage table',
                                                   ''.join('; NO .%s' % x for x in gone)))
        takes = {}
        for t in LISTING:
            have = [s for s, tables in found if t in tables]
            if have:                                     # (level with one another: the first by name, over_ours)
                top = max(pak_order(s) for s in have)
                takes.setdefault(min((os.path.basename(s) for s in have if pak_order(s) == top), key=str.lower), []).append(t.rsplit('/', 1)[-1])
        out += ['the game takes from %s: %s' % (s, ', '.join(t)) for s, t in takes.items()]
        from . import community
        there = {n.lower() for d in _folders(game) for n in os.listdir(d)}
        for k, r in community.installed(game).items():
            gone = [str(n) for n in r.get('files') or () if os.path.basename(str(n)).lower() not in there]
            if gone:
                out.append('installed by DOWNLOADS, but not there: %s: %s' % (k, ', '.join(gone[:6]) + (' and %d more' % (len(gone) - 6) if len(gone) > 6 else '')))
    except Exception as e:                               # (a folder that can't be read must not cost the diagnostics)
        out.append('not read: %s' % e.__class__.__name__)
    return out


def launcher_paks(game):
    """ACR Launcher's merged tables in the game, when they have any of the stage list's: as carriers."""
    return [c for c in _carrying(game) if LAUNCHER.match(os.path.basename(c[0]))]


@contextmanager
def launcher_aside(game, ours=False):
    """(ours: our own list too, for ACR Remixer while its tables are under it: remix._run.) ACR Launcher's merged tables out of the game while another tool reads its folder and would copy their rows into
    its own (school.py's script, ACR Remixer over our list, Stage Exporter, Sando's manager): their index renamed as
    school.set_aside does, so one left by a crash comes back as the app starts (school.put_back)."""
    from .school import ASIDE
    away = []
    try:
        for stem, _t in (launcher_paks(game) + ([(os.path.join(_paks(game), '~mods', NAME), ())] if ours else [])) if game else ():
            try:
                os.replace(stem + '.utoc', stem + '.utoc' + ASIDE)
                away.append(stem + '.utoc')
            except OSError:                              # (the game has it open: read as it is)
                pass
        yield
    finally:
        for p in away:
            try:
                if os.path.exists(p):                    # (made again meanwhile: the new one stays)
                    os.remove(p + ASIDE)
                else:
                    os.replace(p + ASIDE, p)
            except OSError:
                pass


def _levels_of(row):
    """The packages a DT_Levels row names ('/Game/Levels/Olecko')."""
    return {x.split('.')[0] for x in re.findall(r'"(/[A-Za-z0-9_][^"\\:]*)"', json.dumps(row)) if not x.startswith('/Script/')}


def launcher_gone(game, rows, base):
    """The stages ACR Launcher's merged tables add that aren't in the game (rows, base: DT_Levels' in them and in the game): their
    level's package in no container's index, or no package named. They are from before a mod was taken out: {row}. Until 0.2.37
    one of them, and nothing of ACR Launcher's was read: its other tracks, there and "Installed", were missing in the game (7
    players' logs, issue #235)."""
    have = {r['Name'] for r in base}
    wants = {r['Name']: {package_id(p).to_bytes(8, 'little') + b'\x00\x00\x00\x01' for p in _levels_of(r)}
             for r in rows if r['Name'] not in have}
    want = set().union(*wants.values()) if wants else set()
    for d in _folders(game) if want else ():
        try:
            names = os.listdir(d)
        except OSError:
            continue
        for n in names:
            if want and n.lower().endswith('.utoc') and not LAUNCHER.match(n[:-len('.utoc')]):
                try:
                    with open(os.path.join(d, n), 'rb') as f:
                        data = f.read()
                except OSError:
                    continue
                want = {i for i in want if i not in data}
    return {n for n, ids in wants.items() if not ids or ids & want}


def _refs(v):
    """Every reference to another table's row in a row or a part of one: [(table, row)]."""
    out = []
    if isinstance(v, dict):
        val = v.get('Value')
        if isinstance(val, list):
            named = {p.get('Name'): p.get('Value') for p in val if isinstance(p, dict)}
            if set(named) == {'Table', 'Row'}:
                return [(str(named['Table']), str(named['Row']))]
            for x in val:
                out += _refs(x)
    return out


def without(tables, bases, gone):
    """ACR Launcher's tables without some stages (gone: DT_Levels' rows): their tracks and variants, the places and calendars left
    with none of their own, and the pictures and data layers only they name. A place keeps its other tracks; a calendar with one
    of them in it goes whole (open_calendars makes the place new ones). tables, bases: {table: its asset}, theirs changed in
    place, and the game's own, whose rows are never dropped. -> tables."""
    from . import stagecalendars as sc
    if not gone:
        return tables
    stock = {t: {r['Name'] for r in _rows(b)} for t, b in bases.items() if b is not None}
    short = {t: t.rsplit('/DT_', 1)[-1] for t in tables}
    dead = {('Levels', n) for n in gone} | {('Tracks', n) for n in gone}   # (a track is named as its level, when it names none)

    def own(t):
        return [r for r in _rows(tables[t]) if r['Name'] not in stock.get(t, ())]

    def prune(row, name):
        """A row's list of references without the dead ones -> whether any is left (True: no such list, or none in it before)."""
        p = sc._prop(row, name)
        items = p.get('Value') if p else None
        if not isinstance(items, list) or not items:
            return True
        keep = [x for x in items if not dead.intersection(_refs(x))]
        if len(keep) != len(items):
            for i, x in enumerate(keep):
                x['Name'] = str(i)
            p['Value'] = keep
        return bool(keep)

    variants = next((t for t in tables if t.endswith('/DT_TracksVariants')), None)
    before = -1
    while before != len(dead):
        before = len(dead)
        for r in own(TRACKS) if TRACKS in tables else ():
            if any(x[0] == 'Levels' and x in dead for x in _refs(r)) or not prune(r, 'Variants'):
                dead.add(('Tracks', r['Name']))
        for r in own(variants) if variants else ():
            if any(x[0] == 'Tracks' and x in dead for x in _refs(r)):
                dead.add(('TracksVariants', r['Name']))
        for r in _rows(tables[PLACES]) if PLACES in tables else ():
            if not prune(r, 'Tracks') and r['Name'] not in stock.get(PLACES, ()):
                dead.add(('TracksLocations', r['Name']))
    names = {n for _t, n in dead}
    first = {}                                           # (a place's stage shown first: one it still has)
    for r in _rows(tables[TRACKS]) if TRACKS in tables else ():
        ids = [x[1] for x in _refs(sc._prop(r, 'Variants') or {})]
        if ids and ('Tracks', r['Name']) not in dead:
            first[r['Name']] = ids[0]
    for r in own(PLACES) if PLACES in tables else ():
        p = sc._prop(r, 'DefaultVariant')
        if p and dead.intersection(_refs(p)):
            left = [first[x[1]] for x in _refs(sc._prop(r, 'Tracks') or {}) if x[1] in first]
            if left:
                sc._set_ref(p, left[0])
                sc._name(tables[PLACES], left[0])
    only, used = set(), set()                            # (rows of the other tables: named by the gone alone)
    for t in tables:
        for r in _rows(tables[t]):
            (only if (short[t], r['Name']) in dead else used).update(_refs(r))
    for t in tables:
        mine = stock.get(t, ())

        def goes(r, t=t, mine=mine):
            key = (short[t], r['Name'])
            if r['Name'] in mine:
                return False
            if t == CALENDARS:
                return bool(dead.intersection(_refs(r)))
            return key in dead or key in only - used or key not in used and r['Name'] in names
        _rows(tables[t])[:] = [r for r in _rows(tables[t]) if not goes(r)]
    return tables


def _launcher_tables(game):
    """The stage list's tables in ACR Launcher's merged tables; none when it has no LISTING one (no stages in it)."""
    have = {t for _s, tables in launcher_paks(game) for t in tables}
    return have if have.intersection(LISTING) else set()


_tables_of = {}                  # a container's index -> (its size and time, the tables in it)


def _tables_in(p):
    """The stage list's tables in a container, by its index; read again only when it changed. Raises OSError."""
    st = os.stat(p)
    key = (st.st_size, st.st_mtime_ns)
    if _tables_of.get(p, (None,))[0] != key:
        with open(p, 'rb') as f:
            data = f.read()
        _tables_of[p] = (key, [t for t in TABLES if _CHUNKS[t] in data])
    return list(_tables_of[p][1])


def _carrying(game):
    from . import stageswitch
    stageswitch.learn(game)                              # (group_of, for each of them: whose it is)
    out = []
    for d in _folders(game):
        try:
            names = os.listdir(d)
        except OSError:
            continue
        for n in names:
            if not n.lower().endswith('.utoc'):
                continue
            stem = n[:-len('.utoc')]
            if _STOCK.match(stem) or MENU.match(stem) or stem.lower() in (NAME.lower(), *(o.lower() for o in OLD_NAMES)):
                continue
            try:
                have = _tables_in(os.path.join(d, n))
            except OSError:
                continue
            if have:
                out.append((os.path.join(d, stem), have))
    out.sort(key=lambda c: (pak_order(c[0]), c[0].lower()))
    return out


def own_db(game):
    """The containers in the game (not parked) with a stage list of their own beside the game's (OWN_TRACKS), of OPEN's
    sets: [path without extension]."""
    from . import stageswitch
    stageswitch.learn(game)
    out = []
    for d in _folders(game):
        try:
            names = sorted(os.listdir(d))
        except OSError:
            continue
        for n in names:
            stem = n[:-len('.utoc')]
            # (by its name first: an index of a big stage isn't read for nothing)
            if not n.lower().endswith('.utoc') or _STOCK.match(stem) or not _own_group(stem):
                continue
            try:
                with open(os.path.join(d, n), 'rb') as f:
                    if _CHUNKS[OWN_TRACKS] in f.read():
                        out.append(os.path.join(d, stem))
            except OSError:
                continue
    return out


def _own_group(stem):
    from . import stageswitch
    g = stageswitch._group_of(os.path.basename(stem) + '.utoc')
    return g if is_open(g) else None


def _stock(game):
    """The game's own containers that carry the tables (in its Paks)."""
    out = []
    try:
        names = os.listdir(_paks(game))
    except OSError:
        return out
    for n in names:
        if n.lower().endswith('.utoc') and _STOCK.match(n[:-len('.utoc')]) and not n.lower().startswith('global'):
            try:
                with open(os.path.join(_paks(game), n), 'rb') as f:
                    data = f.read()
            except OSError:
                continue
            if any(_CHUNKS[t] in data for t in TABLES):
                out.append(os.path.join(_paks(game), n[:-len('.utoc')]))
    return sorted(out)


def group_of(stem):
    """The set a container is part of (stageswitch's groups; any other container a set of its own)."""
    from . import stageswitch
    base = os.path.basename(stem) + '.utoc'
    g = stageswitch._group_of(base)
    if g:
        return g
    try:
        with open(stem + '.utoc', 'rb') as f:
            data = f.read()
    except OSError:
        data = b''
    if b'DT_PacenoteSando' in data or b'SandoRegistry' in base.encode():
        return 'sando'
    return 'other:' + os.path.basename(stem).lower()


LAUNCHER_SET = 'launcher'                        # (ACR Launcher's merged tables, among the sets read: build)


def sets(game, found=None):
    """The sets whose stage lists are in the game: [group], in the order the game loads them."""
    out = []
    for stem, have in (carriers(game) if found is None else found):
        if not any(t in LISTING for t in have):
            continue                                     # (another mod's plates or layers: no stages of its own)
        g = group_of(stem)
        if g not in out:
            out.append(g)
    return out


def mappings(game):
    """The app's own mappings for the game's build (MAPPINGS\\<build>.usmap), or None (none for it: Sando's)."""
    from .community import game_build
    b = game_build(game) if game else None
    p = os.path.join(MAPPINGS, '%s.usmap' % b) if b and str(b).isdigit() else None
    return p if p and os.path.isfile(p) else None


def supported(game):
    """The game's build is one the list can be made for (BUILDS, or one with mappings in the app)."""
    from .community import game_build
    return game_build(game) in BUILDS or mappings(game) is not None


def remixer_above(found):
    """ACR Remixer's menu tables load above our list (its _9999_P over our _999_P: ACR DAILY's remixer since 13 Dec
    2026, remix.REMIXER_TABLES). The game then takes those five tables from the remixer's copy, which its install writes
    from the copy that wins below it: ours. So our list leaves the remixer's rows out (build): with them in, every
    remixed stage was in the game's tables twice, and a stage taken out since our list was made came back from it, a
    stage the game hasn't (a whole licence put in at once pushed the last one's stages out: the game crashed as it
    started, on 0.2.15 and here, 14 Dec 2026, issue #140). found: carriers'."""
    return any(REMIXER.match(os.path.basename(s)) and pak_order(s) > pak_order(NAME) for s, _t in found)


def _listed(found):
    """The carriers whose rows go into our list: all but ACR Remixer's when its tables load above ours."""
    if not remixer_above(found):
        return list(found)
    return [c for c in found if not REMIXER.match(os.path.basename(c[0]))]


def needed(game, found=None):
    """The list is wanted, on a build it can be made for."""
    return supported(game) and wanted(game, found)


def wanted(game, found=None):
    """Two sets or more in the game: the list is needed (one set shows its own). ACR
    Remixer's tables below ours count as two: alone they may name remixed stages not (or not all) in the game, and the
    game crashes on one picked (remixed_in_game); our list carries only the ones there. Above ours they don't count:
    the game takes their copy anyway (remixer_above). An OPEN set alone too: only our list gives it a Rally Weekend
    (and Neyte's three lists each name only their own stage). ACR Launcher's merged tables with stages in them: always,
    they load over a set's own list and are as the mods were when it made them (a stage put in since missing, one taken
    out still listed). A set in a folder of ~mods under ACR Remixer's tables: they are made from what is in ~mods itself,
    so only our list brings them its rows."""
    found = carriers(game) if found is None else found
    mine = _listed(found)
    names = lowered()                                    # (one put under ours may name stages gone since: ours over it)
    return len(sets(game, mine)) >= 2 or any(REMIXER.match(os.path.basename(s)) for s, _t in mine) or \
        any(os.path.basename(s).lower() in names for s, _t in mine) or bool(stageentry.stages(game)) or \
        _opens(game, found) or bool(own_db(game)) or bool(_launcher_tables(game)) or \
        remixer_above(found) and any(in_subfolder(game, s) for s, _t in mine)


def open_present(game, found=None):
    """An OPEN set is in the game: its stages are in the game's Rally Weekend only through our list, whatever the
    game's build (needed is False on a build the list can't be made for)."""
    found = carriers(game) if found is None else found
    return _opens(game, found) or bool(own_db(game)) or bool(_launcher_tables(game)) and brings(game)


def _opens(game, found):
    """One of the sets found is open (is_open). One nobody here knows: only when it lists stages and there is a new stage in the
    game (brings): a mod that only shows the game's own in another way keeps its own list, as before."""
    known = [(group_of(s), t) for s, t in found]
    return any(is_open(g) and not _anyones(g) for g, _t in known) or \
        any(_anyones(g) and any(x in LISTING for x in t) for g, t in known) and brings(game)


_stages = {}                                     # brings(): {container's index: (its size and time, whether it has a new stage)}


def brings(game):
    """A stage nobody here knows is in the game: its pace notes in a container of no set of ours, of a stage that isn't the
    game's own."""
    from . import acrlauncher, community, rallyweekend, saveslot
    def new(i):
        m = saveslot.STAGE_RE.match(i.encode('ascii', 'replace'))
        return not (m and m.group(1).decode() in rallyweekend.PRESETS)
    for d in _folders(game):
        try:
            names = os.listdir(d)
        except OSError:
            continue
        for n in names:
            stem, p = n[:-len('.utoc')], os.path.join(d, n)
            if not n.lower().endswith('.utoc') or _STOCK.match(stem) or acrlauncher.own(n) or stem.lower().startswith(NAME.lower()):
                continue
            try:
                st = os.stat(p)
            except OSError:
                continue
            key = (st.st_size, st.st_mtime_ns)
            if _stages.get(p, (None,))[0] != key:
                _stages[p] = (key, _anyones(group_of(p[:-len('.utoc')])) and any(new(i) for i in community.pack_stages(p)))
            if _stages[p][1]:
                return True
    return False


def _known(game, stem, ident):
    """What the site calls a driver's mod's stage in the telemetry (its card's, kept with what is put in: drivermods.fill), or None,
    and the names its card has for its place."""
    from . import community
    low = os.path.basename(stem).lower() + '.utoc'
    rec = next((r for r in community.installed(game).values() if low in {str(n).lower() for n in r.get('files') or ()}), {})
    about = rec.get('about') or {}
    want = community._stage_keys(ident + 'FullForward') | {ident.lower()}
    track = next((t for i, t in (about.get('tracks') or {}).items() if want & (community._stage_keys(i) | {str(i).lower()})), None)
    return track, [about.get('location'), about.get('name')]


def signature(game, found=None):
    """What the list is made from (the sets' containers' and the game's own index sizes and times), or None without
    the game."""
    try:
        own = sorted(os.path.join(_paks(game), n[:-len('.utoc')]) for n in os.listdir(_paks(game))
                     if n.lower().endswith('.utoc') and _STOCK.match(n[:-len('.utoc')]))
    except OSError:
        return None
    parts = []
    found = carriers(game) if found is None else found
    for stem, exts in [(s, ('utoc',)) for s in own] + [(c[0], ('utoc', 'ucas')) for c in _listed(found)] + \
            [(s, ('utoc', 'ucas')) for s in own_db(game)] + \
            [(s, ('utoc', 'ucas')) for s, _t in (launcher_paks(game) if _launcher_tables(game) else ())]:
        for x in exts:
            try:
                st = os.stat(stem + '.' + x)
            except OSError:
                return None
            parts.append('%s.%s:%d-%d' % (os.path.basename(stem).lower(), x, st.st_size, int(st.st_mtime)))
    if remixer_above(found):
        # (the remixer's rows left out: its tables written again, a remixed stage come or gone, don't change our list;
        # a list made before this, with them in, is made again once)
        # (rows: a list made before its rows were noted, 2 Jan 2027, is made again once: remix.rows_hidden)
        parts += ['remixer:above', 'rows:1']
    else:
        whole = sorted(remixed_in_game(game))            # (a remixed stage come or gone: made again)
        if whole:
            parts.append('remixed:' + ','.join(whole))
    if open_present(game, found):                        # (a list made before OPEN, 14 Dec 2026: made again, with their
        parts.append('open:1')                           # Rally Weekend)
    # (another program's list over ours: the list made again, which puts it under; one that can't be moved stays named here)
    parts += ['under:' + os.path.basename(s).lower() for s in over_ours(game, found)]
    # (ACR Builder's stages: their entries made here when they have none, under the names the site knows them by)
    parts += ['built:%s=%s' % (i, _known(game, s, i)[0] or '') for s, i in stageentry.stages(game)]
    return ';'.join(parts)


def present(game):
    """Our list is in the game (shown)."""
    return os.path.isfile(os.path.join(_paks(game), '~mods', NAME + '.utoc'))


def resign(game):
    """The list in the game noted as made from the sets as they are now: after ACR Remixer's menu tables were made again
    from the same sets (remix.refresh_tables, right after the list): only their own rows are taken into the list
    (remixer_rows), the same again. (Their file's new size and time made the list stale every time, and every start of
    the app with the game closed made it again, ~1 min: a game started meanwhile ran with no list, 14 Dec 2026.)"""
    if present(game):
        s, new = settings.load(), signature(game)
        # (its tables were under our list, which has their rows in, and are above it now: every licence stage would be in them twice,
        # issue #140, so the list is stale and made again without them)
        if 'remixer:above' in (new or '') and 'remixer:above' not in (s.get(SETTING) or ''):
            return
        s[SETTING] = new
        settings.save(s)


def stale(game):
    """Our list is in the game but made from other sets (or none is needed now), or under an old name."""
    if any(os.path.isfile(os.path.join(_paks(game), '~mods', o + '.utoc')) for o in OLD_NAMES):
        return True
    return present(game) and (settings.load().get(SETTING) or None) != signature(game)


def remove(game):
    """Our list out of the game (shown or parked), and any under an old name. -> whether it was there."""
    gone = False
    for x in EXTS:
        for n in [m + '.' + x + o for m in (NAME, *OLD_NAMES) for o in ('', OFF)]:
            try:
                os.remove(os.path.join(_paks(game), '~mods', n))
                gone = True
            except OSError:
                pass
    s = settings.load()
    if [s.pop(k, None) for k in (SETTING, LOCATIONS, NOTES, ROWS)] != [None] * 4:   # (its calendars gone with it)
        settings.save(s)
    return gone


def tools(tool=None, game=None):
    """Sando's tools ({retoc, uatool, usmap}): in the Stage Export Tool (tool: its folder), else in a stage download of
    his this app has (its files\\bin), else None. game: its build's mappings in the app, if any, in place of his."""
    places = [os.path.join(tool, 'bin')] if tool else []
    try:
        community = dlfolder.path('community')
        places += [os.path.join(community, n, 'files', 'bin') for n in sorted(os.listdir(community))]
    except OSError:
        pass
    try:                     # (his Stage Export Tool unpacked in the downloads' folder: community.registry_tools, stageexport)
        own = dlfolder.path('tools')
        for n in sorted(os.listdir(own)):
            places.append(os.path.join(own, n, 'bin'))
            if os.path.isdir(os.path.join(own, n)):          # (or the one folder its zip held)
                places += [os.path.join(own, n, m, 'bin') for m in sorted(os.listdir(os.path.join(own, n)))]
    except OSError:
        pass
    for b in places:
        t = {'retoc': os.path.join(b, 'retoc', 'retoc.exe'), 'uatool': os.path.join(b, 'uatool', 'UaTool.exe'),
             'usmap': os.path.join(b, 'acr_stage.usmap')}
        if all(os.path.isfile(p) for p in t.values()):
            his = t['usmap']
            t['usmap'] = mappings(game) or his
            # (the other builds' too: a set made for one of them is read with its own, _convert)
            t['older'] = [p for p in dict.fromkeys([his] + _all_mappings() + [os.path.join(x, 'acr_stage.usmap') for x in places])
                          if p != t['usmap'] and os.path.isfile(p)]
            return t
    return None


def _all_mappings():
    """Every build's mappings in the app, the newest first."""
    try:
        return [os.path.join(MAPPINGS, n) for n in sorted(os.listdir(MAPPINGS), reverse=True) if n.endswith('.usmap')]
    except OSError:
        return []


def notes():
    """What the last list made said of the sets: {'left': {set: why it was left out}, 'gaps': {set: [stages of it that
    name something not there]}, 'converted': [sets made for an older build of the game], 'gone': {set: [its stages whose files
    aren't in the game, left out of the list]}}."""
    n = settings.load().get(NOTES)
    n = n if isinstance(n, dict) else {}
    return {'left': n.get('left') or {}, 'gaps': n.get('gaps') or {}, 'converted': n.get('converted') or [], 'gone': n.get('gone') or {}}


# ---------------------------------------------------------------------- the tables put together (UaTool's JSON)

def _rows(asset):
    ex = [e for e in asset['Exports'] if isinstance(e.get('Table'), dict)]
    if len(ex) != 1:
        raise ListError('build', 'a table that is not one table')
    return ex[0]['Table']['Data']


def _same(a, b):
    return json.dumps(a, sort_keys=True) == json.dumps(b, sort_keys=True)


def _imports_used(x):
    """Whether a row refers to an import (an object property holding a negative package index): its copy's imports
    must then be the game's. Texts name their string table by key, pictures their package by path: neither does."""
    if isinstance(x, dict):
        if str(x.get('$type', '')).startswith('UAssetAPI.PropertyTypes.Objects.ObjectPropertyData') and \
                isinstance(x.get('Value'), int) and x['Value'] < 0:
            return True
        return any(_imports_used(v) for v in x.values())
    if isinstance(x, list):
        return any(_imports_used(v) for v in x)
    return False


# sets whose copies of the game's own rows are another build's (JAnVi Sim Tech's demo carries every row of the game's
# tables as they were when it was made): only the rows the game hasn't are taken from them (13 Dec 2026)
NEW_ONLY = ('janvi',)
# a row two copies both bring whose list is put together, not the later one taken: a location's stages (Neyte's three
# Rallye du Touquet stages each bring Côte d'Opale naming only its own stage: with the last one's, two would be missing)
UNION = {'DT_TracksLocations': ('Tracks',)}


def _union(old, new, prop):
    """new (a row) with old's entries of its list `prop` that it hasn't, old's first. -> a new row."""
    def entries(row):
        return next((p for p in row.get('Value') or [] if p.get('Name') == prop and isinstance(p.get('Value'), list)), None)
    a, b = entries(old), entries(new)
    if a is None or b is None:
        return new

    def key(e):
        # (an entry by what it names, e.g. Table Tracks / Row FrencqWidehem: two copies of one set's row may write the
        # same entry with other bookkeeping, and a set holds each once; 13 Dec 2026 Wales listed its stages 9 times)
        v = e.get('Value') if isinstance(e, dict) else e
        if isinstance(v, list):
            return json.dumps([(p.get('Name'), p.get('Value')) if isinstance(p, dict) else p for p in v])
        return json.dumps(v, sort_keys=True)
    got, have = [], set()
    for e in a['Value'] + b['Value']:
        k = key(e)
        if k not in have:
            have.add(k)
            got.append(copy.deepcopy(e))
    for i, e in enumerate(got):
        e['Name'] = str(i)
    out = copy.deepcopy(new)
    entries(out)['Value'] = got
    return out


def _added(row, other, prop):
    """row with the entries of other's list `prop` that it hasn't."""
    both = next((p for p in _union(row, other, prop).get('Value') or [] if p.get('Name') == prop), None)
    out = copy.deepcopy(row)
    for p in out.get('Value') or []:
        if p.get('Name') == prop and both is not None:
            p['Value'] = both['Value']
    return out


def _shape(rows):
    """The properties a table's rows have, each by its path of names (a list's entries, named by number, as one)."""
    out = set()

    def walk(v, at):
        if isinstance(v, list):
            for e in v:
                if isinstance(e, dict) and 'Name' in e:
                    here = at + ('#' if str(e['Name']).isdigit() else e['Name'],)
                    out.add(here)
                    walk(e.get('Value'), here)
    for r in rows:
        walk(r.get('Value'), ())
    return out


def _convert(asset, stock):
    """A set's table read with an older build's mappings, its rows as the game's table (stock) has them now: what the
    game's rows don't have any more goes; what they have and it hasn't is the game's default. -> asset."""
    shape = _shape(_rows(stock))

    def fit(v, at):
        if not isinstance(v, list):
            return
        keep = []
        for e in v:
            if isinstance(e, dict) and 'Name' in e:
                here = at + ('#' if str(e['Name']).isdigit() else e['Name'],)
                if here not in shape and here[-1] != '#':
                    continue
                if here in shape:
                    fit(e.get('Value'), here)
            keep.append(e)
        v[:] = keep
    for r in _rows(asset):
        fit(r.get('Value'), ())
    return asset


def _foreign(stock, asset, new_only=False):
    """The first row of a set's copy that can't go into the game's: it refers to an import, and its copy's imports
    aren't the game's. None: they all can."""
    if _same(asset.get('Imports'), stock.get('Imports')):
        return None
    base = {r['Name']: r for r in _rows(stock)}
    return next((r['Name'] for r in _rows(asset) if _imports_used(r) and not (
        r['Name'] in base and (new_only or _same(r, base[r['Name']])))), None)


def gaps(tables, brought):
    """The sets' tracks that name a stage or a place none of the tables has (tables: {DT_ table: its rows' names},
    brought: DT_Tracks' merge's, tracks: its rows): {set: [track]}. Picked in the game's menu, one shows nothing."""
    from . import stagecalendars as sc
    out = {}
    for who, names in brought.items():
        for r in tables['rows']:
            if r['Name'] not in names:
                continue
            loc = sc._prop(r, 'Location')
            place = sc._ref(loc)[1] if loc is not None and isinstance(loc.get('Value'), list) else None
            stages = [sc._ref(v)[1] for v in (sc._prop(r, 'Variants') or {}).get('Value') or []]
            if (place and place not in tables['places']) or any(v and v not in tables['variants'] for v in stages):
                out.setdefault(who, []).append(r['Name'])
    return out


def merge(stock, theirs, converted=()):
    """The game's table (stock, UaTool's JSON) with the rows each set adds or changes (theirs: [(the set's name, its
    copy)], in the order the game loads them: a later one wins a row both have). A row brought that refers to an
    import needs its copy's imports to be the game's (the sets' rows name their pictures by path and their texts'
    string tables by key: none does so far; a copy read on its own can't name an import of another package of the
    game's, which reads back as /Engine/UnknownPackage). converted: the sets made for an older build (_convert): the
    game's own rows stay the game's, a location's list with their stages added; so for every driver's mod: nobody's mod
    changes the game's own stages, which the dailies are driven on; ACR Launcher's (LAUNCHER_SET, the last) likewise over
    the game's and every set's. -> (the table, {set: [rows it brought]}, [rows two sets both
    have, the later one's kept])."""
    base = {r['Name']: r for r in _rows(stock)}
    rows = _rows(stock)
    by, brought, clash = {}, {}, []
    union = UNION.get(_table_name(stock), ())
    for who, asset in theirs:
        same = _same(asset.get('Imports'), stock.get('Imports'))
        for r in _rows(asset):
            name = r['Name']
            if name in base and _same(r, base[name]):
                continue                                 # (the game's own row, as it is)
            at = next((i for i, x in enumerate(rows) if x['Name'] == name), None)
            if at is not None and (who == LAUNCHER_SET or name in base and (who in converted or _drivers(who))):
                for prop in union:
                    both = _union(rows[at], r, prop)
                    have = next((p for p in rows[at].get('Value') or [] if p.get('Name') == prop), None)
                    more = next((p for p in both.get('Value') or [] if p.get('Name') == prop), None)
                    if have is not None and more is not None:
                        rows[at] = copy.deepcopy(rows[at])
                        next(p for p in rows[at]['Value'] if p.get('Name') == prop)['Value'] = more['Value']
                continue
            if name in base and who in NEW_ONLY:
                continue                                 # (the game's row as another build had it: the game's stays)
            if not same and _imports_used(r):
                raise ListError('build', "%s's %s refers to other packages" % (who, _table_name(stock)))
            if at is None:
                rows.append(r)
            else:
                for prop in union:
                    r = _union(rows[at], r, prop)
                if by.get(name, who) != who and not _same(r, rows[at]):
                    clash.append(name)
                rows[at] = r
            if by.get(name) != who:
                brought.setdefault(who, []).append(name)
            by[name] = who
        _names(stock, asset)
    return stock, brought, clash


def remixed_stage(name):
    """The remixed stage a row is of ('SG418302L6000HafrenSouthFullForward' -> 'SG418302L6000HafrenSouth'), or None."""
    from .remix import LEVELS
    m = re.match(r'^(%s(?:%s))' % (STAGE_NAME, '|'.join(sorted(LEVELS, key=len, reverse=True))), name or '')
    return m.group(1) if m else None


def remixed_in_game(game):
    """The remixed stages whose containers are whole in ~mods (pak, ucas and utoc, none empty): {stage name}. A batch
    of ACR Remixer's builds stopped half way (or the game closed under it) leaves its tables naming stages that are not
    there, or only some of their files: picked in the game's menu, the game crashes (a driver, 11 Dec 2026: 15 stages
    at once stopped, then no rally would start and switching stage crashed the game, until ~mods was emptied)."""
    out = set()
    d = os.path.join(_paks(game), '~mods')
    try:
        names = os.listdir(d)
    except OSError:
        return out
    for n in names:
        m = re.match(r'^pakchunk99-(' + STAGE_NAME + r'[A-Za-z]+)_Stagegen_\d+_P\.utoc$', n)
        if not m:
            continue
        stem = os.path.join(d, n[:-len('.utoc')])
        try:
            if all(os.path.getsize(stem + '.' + x) > 0 for x in EXTS):
                out.add(m.group(1))
        except OSError:
            pass
    return out


def remixer_rows(asset, stock, whole=None):
    """ACR Remixer's copy of a table (REMIXER) cut to its own rows: its stages' and the game's (stock: the game's
    copy), the other sets' it copied left out (each set brings its own, if still in the game). whole: the remixed
    stages in the game (remixed_in_game), None for all: a row of one not in it is left out, and a game's row that names
    one is the game's own (its other remixed stages then wait for the remixer's tables to be right again). Of a location's
    row only the remixed stages it adds are taken: the copy names every set's stages there were as it was made, and may be old
    (issue #251); so a game's row that names no remixed stage is the game's own too. -> asset."""
    game = {r['Name']: r for r in _rows(stock)}
    union = UNION.get(_table_name(stock), ())

    def stages_of(x):
        return {remixed_stage(n) for n in re.findall(STAGE_NAME + r'[A-Za-z]+', json.dumps(x))} - {None}
    keep = []
    for r in _rows(asset):
        if REMIXED.match(r['Name']):
            st = remixed_stage(r['Name'])
            if whole is None or st is None or st in whole:
                keep.append(r)
        elif r['Name'] in game:
            if whole is not None:
                if union:
                    mine = copy.deepcopy(r)
                    for p in mine.get('Value') or []:
                        if p.get('Name') in union and isinstance(p.get('Value'), list):
                            p['Value'] = [e for e in p['Value'] if stages_of(e) and stages_of(e) <= whole]
                    r = copy.deepcopy(game[r['Name']])
                    for prop in union:
                        r = _added(r, mine, prop)
                elif not stages_of(r) or stages_of(r) - whole:
                    continue                             # (names a stage not in the game: the game's own row)
            keep.append(r)
    _rows(asset)[:] = keep
    return asset


def open_sets(tracks, brought):
    """The OPEN sets' rows of the list's DT_Tracks (brought: merge's, {set: [rows it brought]}) opened to the offline
    Rally Weekend: stagecalendars.TYPES added to their RaceEventTypes, the ones they have kept (none: every mode, as the
    game's own rows, left so). -> ({location row: [its stages' variant rows]}, {location row: the set})."""
    from . import stagecalendars as sc
    whose = {n: who for who in brought if is_open(who) for n in brought[who]}
    stages, owner = {}, {}
    for at, row in enumerate(_rows(tracks)):
        who = whose.get(row['Name'])
        if who is None:
            continue
        new = copy.deepcopy(row) if _anyones(who) else row
        try:
            loc = sc._prop(new, 'Location')
            if loc is None or not sc._ref(loc)[1]:
                continue
            ev = sc._prop(new, 'RaceEventTypes')
            if ev is not None and ev.get('Value'):
                have = [sc._ref(e)[1] for e in ev['Value']]
                for t in sc.TYPES:
                    if t not in have:
                        e = copy.deepcopy(ev['Value'][0])
                        sc._set_ref(e, t)
                        ev['Value'].append(e)
                for i, e in enumerate(ev['Value']):
                    e['Name'] = str(i)
                sc._name(tracks, *sc.TYPES)
            place = sc._ref(loc)[1]
            ids = [v for v in (sc._ref(x)[1] for x in (sc._prop(new, 'Variants') or {}).get('Value') or []) if v]
        except (TypeError, KeyError, AttributeError, IndexError, StopIteration):
            if not _anyones(who):
                raise
            continue                                     # (a mod nobody here has seen, written another way: in the list as it is)
        _rows(tracks)[at] = new
        stages.setdefault(place, []).extend(ids)
        owner.setdefault(place, who)
    return stages, owner


def _open(opened, owner, more):
    """open_sets' answer added to what is opened so far."""
    for place, ids in more[0].items():
        opened.setdefault(place, []).extend(i for i in ids if i not in opened.get(place, ()))
        owner.setdefault(place, more[1][place])


def _place_name(row):
    """A location row's name as the game shows it, when the table holds its words (a set's own: not a string table's)."""
    from . import stagecalendars as sc
    p = sc._prop(row, 'Name') or {}
    return p.get('CultureInvariantString') or p.get('SourceString') or p.get('LocalizedString') or None


def open_calendars(calendars, stages, owner=None, places=None):
    """Three calendars (1, 2 and 3 days: stagecalendars.add_calendars) for each location of open_sets' with stages and
    none of its own, keyed by its row's letters (the save's preset is letters + Weekend<length>: rallyweekend.PRESET_RE),
    named after the location (places: the list's DT_TracksLocations), described with who made them (OPEN). A location
    with calendars of its own keeps them. -> {stage id (variant row): its calendars' key}."""
    from . import stagecalendars as sc
    rows = _rows(calendars)
    names = {r['Name']: _place_name(r) for r in _rows(places)} if places else {}
    out = {}
    for place, variants in stages.items():
        if not variants:
            continue
        own = [r['Name'] for r in rows if r['Name'].endswith('WeekendShort') and sc._prop(r, 'Location') is not None
               and sc._ref(sc._prop(r, 'Location'))[1] == place]
        key = own[0][:-len('WeekendShort')] if own else re.sub(r'[^A-Za-z]', '', place) or 'Community'
        if not own:
            while any(r['Name'] == '%sWeekend%s' % (key, n) for r in rows for n, _d in sc.LENGTHS):
                key += 'X'                               # (another location's calendars have its letters)
            before = list(rows)
            try:
                sc.add_calendars(calendars, {place: variants}, {place: names.get(place) or place}, {place: key},
                                 text=open_text((owner or {}).get(place), sc.TEXT))
            except sc.CalendarError as e:
                if not _anyones((owner or {}).get(place)):
                    raise ListError('build', str(e))
                rows[:] = before                         # (a mod nobody here has seen: the others go on without it)
                continue
        if re.fullmatch(r'[A-Za-z]+', key):
            out.update({v: key for v in variants})
    return out


def _table_name(asset):
    return next((n for n in asset.get('NameMap') or [] if n.startswith('DT_')), 'table')


def _names(stock, asset):
    """The names a set's copy has that the game's hasn't, put in the game's copy's name map among the names its data
    uses (the first NamesReferencedFromExportDataCount: a packed package keeps only those, stagecalendars._name)."""
    have = set(stock['NameMap'])
    at = int(stock.get('NamesReferencedFromExportDataCount') or len(stock['NameMap']))
    for n in asset['NameMap']:
        if n not in have:
            stock['NameMap'].insert(at, n)
            at += 1
            have.add(n)
    if 'NamesReferencedFromExportDataCount' in stock:
        stock['NamesReferencedFromExportDataCount'] = at
    for g in stock.get('Generations') or []:
        if isinstance(g, dict) and 'NameCount' in g:
            g['NameCount'] = len(stock['NameMap'])


# ---------------------------------------------------------------------- made on the PC

def why(out):
    """What a tool's output says is wrong. A .NET program ends with its stack ("   at Program.<Main>$..."), the reason is above it:
    the last two of these lines only said where, never what (issue #243)."""
    said = [x.strip() for x in out.decode('utf-8', 'replace').splitlines() if x.strip()]
    words = [x for x in said if not re.match(r'at \S|--- End of ', x)]
    at = next((x for x in said if re.match(r'at \S', x)), '')
    first = next((i for i, x in enumerate(words) if 'xception' in x), None)
    words = words[-2:] if first is None else words[first:first + 2]
    return ' / '.join(x[:300] for x in words + [at] if x)


def _run(args, what):
    r = subprocess.run(args, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                       creationflags=0x08000000 if os.name == 'nt' else 0, timeout=900)
    if r.returncode != 0:
        raise ListError('build', '%s failed: %s' % (what, why(r.stdout) or 'exit %d' % r.returncode))


def work_dir(game):
    """Where it is made: the top of the game's drive (the containers are linked there, not copied: the same drive)."""
    drive = os.path.splitdrive(os.path.abspath(game))[0] or os.path.abspath(os.sep)
    return os.path.join(drive + os.sep, WORK, 'stagelist')


def _link(src, dst):
    try:
        os.link(src, dst)
    except OSError:
        shutil.copy2(src, dst)                           # (no hard links on this drive: a copy)


def _read(t, run, game, stems, out, filters=FILTERS):
    """The tables of these containers (linked into a folder of their own with the game's global one) as legacy
    files under out."""
    src = out + '-paks'
    os.makedirs(src)
    for n in os.listdir(_paks(game)):
        if n.lower().startswith('global.'):
            shutil.copy2(os.path.join(_paks(game), n), os.path.join(src, n))
    for stem in stems:
        for x in EXTS:
            if os.path.isfile(stem + '.' + x):
                _link(stem + '.' + x, os.path.join(src, os.path.basename(stem) + '.' + x))
    for f in filters:
        run([t['retoc'], 'to-legacy', '--version', 'UE5_6', '--no-shaders', '--filter', f, src, out],
            'reading %s' % os.path.basename(stems[0]))


def _check(t, run, game, stem, wants, load, ahead, out):
    """The list just packed (stem), read back: every table (wants: {table: its rows' names}) with the rows put in it.
    Raises ListError('build')."""
    _read(t, run, game, [stem], out)
    ahead([(out, table, 'check-%d' % k) for k, table in enumerate(wants)])
    for k, (table, names) in enumerate(wants.items()):
        name = table.rsplit('/', 1)[-1]
        got = load(out, table, 'check-%d' % k)
        have = [r['Name'] for r in _rows(got)] if got is not None else []
        if have != names:
            raise ListError('build', 'the list made has %d of the %d rows of %s' % (len(set(have) & set(names)), len(names), name))


def _swap(out, mods, work):
    """The list made (its files in out) in ~mods in place of the one there, which comes back if they can't all go in.
    The .utoc last in and first out: a list half there is no list (present)."""
    kept, put = [], []
    order = ('utoc', 'ucas', 'pak')
    try:
        for x in order:
            p, k = os.path.join(mods, NAME + '.' + x), os.path.join(work, 'before.' + x)
            if os.path.isfile(p):
                shutil.move(p, k)
                kept.append((k, p))
        for x in reversed(order):
            p = os.path.join(mods, NAME + '.' + x)
            put.append(p)
            shutil.move(os.path.join(out, NAME + '.' + x), p)
    except OSError:
        for p in put:
            try:
                os.remove(p)
            except OSError:
                pass
        for k, p in reversed(kept):
            shutil.move(k, p)
        raise


def _entries(t, run, game, built, work, copies, base_of, load, left):
    """The entries of ACR Builder's stages (built: stageentry.stages') that no list in the game has. One that can't be read is left
    out and said (left). -> {table: [(set, its copy of the table: these rows)]}."""
    va = TABLES.index(stageentry.VARIANTS)
    have = {r['Name'].lower() for mine in copies.values() if va in mine for r in _rows(mine[va])}
    want, out = [(s, i) for s, i in built if (i + 'FullForward').lower() not in have], {}
    if not want:
        return out
    stock = {table: _rows(base_of(table)) for table in stageentry.TABLES}
    packages = {p.rsplit('/', 1)[-1]: r['Name'] for r in stock[LEVELS] for p in _levels_of(r)}
    for n, (stem, ident) in enumerate(want):
        who = group_of(stem)
        try:
            with open(stem + '.utoc', 'rb') as f:
                index = f.read()
            at = stageentry.host(game, index, packages)
            if at is None:
                raise ListError('build', "%s: the game's level it was built on isn't known" % ident)
            notes = os.path.join(work, 'n%d' % n)
            _read(t, run, game, [stem], notes, ('/DT_Pacenote',))
            src = next((os.path.join(d, x) for d, _dirs, files in os.walk(notes) for x in files
                        if x.lower() == ('DT_Pacenote%s.uasset' % ident).lower()), None)
            km = None
            if src:
                dst = os.path.join(work, 'json', 'notes%d.json' % n)
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                run([t['uatool'], 'dumpjson', src, t['usmap'], dst], "reading %s's pace notes" % ident)
                with open(dst, encoding='utf-8') as f:
                    km = stageentry.length(_rows(json.load(f)))
            track, places = _known(game, stem, ident)
            own = stageentry.rows(stock, ident, packages[at], km or 5.0, stageentry.surface(index, ident), *stageentry.names(ident, track, places))
            for table, rows in own.items():
                out.setdefault(table, []).append((who, stageentry.table(base_of(table), rows)))
        except (ListError, OSError, ValueError, KeyError, TypeError, IndexError, StopIteration, subprocess.SubprocessError) as e:
            left[who] = "%s: no entry could be made for it in the game's stage list (%s)" % (ident, e)
    return out


def _culprits(t, run, table, stock, theirs, converted, work):
    """A table with everybody's rows couldn't be written: written again with one set more each time, over the game's own (stock: its
    JSON's file), and the sets it can't be written with are left out: one bad by itself, or beside another. theirs: [(set, its
    copy)]. -> {set: why}, empty when none of them can be written (then it isn't theirs: the tool, or the game's build)."""
    good, bad = [], {}
    for n, who in enumerate(dict.fromkeys(w for w, _a in theirs)):
        try:
            with open(stock, encoding='utf-8') as f:
                some = merge(json.load(f), [(w, copy.deepcopy(a)) for w, a in theirs if w == who or w in good], converted)[0]
            jp = os.path.join(work, 'json', 'some-%d.json' % n)
            with open(jp, 'w', encoding='utf-8') as f:
                json.dump(some, f)
            dst = os.path.join(work, 'some', table.rsplit('/', 1)[-1] + '.uasset')
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            run([t['uatool'], 'fromjson', jp, t['usmap'], dst], 'writing %s' % table.rsplit('/', 1)[-1])
            good.append(who)
        except (ListError, OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as e:
            bad[who] = str(e)
    return bad if good else {}


def build(game, tool=None, run=None, tell=None):
    """_build, and once more without the sets whose rows can't be written (each is said in the notes' `left`): one bad stage took
    every other out of the game (issue #243)."""
    skip = {}
    while True:
        try:
            return _build(game, tool, run, tell, skip)
        except _Unwritable as e:
            if not set(e.bad) - set(skip):
                raise ListError('build', e.detail)
            skip.update(e.bad)


def _build(game, tool, run, tell, skip):
    """The list made for the sets in the game now and put in ~mods (None: fewer than two sets, and any list of ours
    taken out). -> {set: number of rows it brought}. Raises ListError ('tools', 'build'): then no list of ours is
    left in the game, save one made from these very sets before (still right: a forced remake that failed).
    tell(0..1): how far it is (its programs' runs counted, setupprogress.Phases)."""
    real, tool_run, ph = run is None or run is _run, run or _run, Phases(tell)

    def run(args, what):
        tool_run(args, what)
        ph.done()
    if real and _game_running():                  # (never under a running game: it read the old list as it
        raise ListError('running', 'the game is running')   # started, and runs with it; the tests' run fakes skip this)
    found = carriers(game)                               # (never ours: the sets' copies are read as they are)
    same = present(game) and not stale(game)
    if not same:
        remove(game)                                     # (made from other sets: it may name stages not there)
    if not needed(game, found):
        remove(game)
        return None
    t = tools(tool, game)
    if not t:
        remove(game)
        raise ListError('tools', "Sando's tools aren't on this PC")
    if lower(game, found):                               # (another program's list over ours: under it)
        found = carriers(game)
    work = work_dir(game)
    shutil.rmtree(work, ignore_errors=True)
    try:
        sig = signature(game, found)
        stock = _stock(game)
        if not stock:
            raise ListError('build', "the game's stage list isn't where it should be")
        theirs_too = launcher_paks(game) if _launcher_tables(game) else []
        merged = {group_of(s) for s, _t in found if os.path.basename(s).lower() in lowered()}   # (it may name stages gone since)
        ph.phase(0.35, (1 + len(found) + len(theirs_too)) * len(FILTERS))
        _read(t, run, game, stock, os.path.join(work, 'stock'))
        legacy, left, converted, gone = [], dict(skip), set(), {}
        found = [c for c in _listed(found) if group_of(c[0]) not in skip]   # (ACR Remixer's above ours: left out, remixer_above)
        found = sorted(found, key=lambda x: FIRST.index(group_of(x[0])) if group_of(x[0]) in FIRST else len(FIRST))
        for i, (stem, _have) in enumerate(found):
            out = os.path.join(work, 'c%d' % i)
            try:
                _read(t, run, game, [stem], out)
            except (ListError, subprocess.SubprocessError) as e:
                left[group_of(stem)] = str(e)
                continue
            legacy.append((group_of(stem), out, bool(REMIXER.match(os.path.basename(stem)))))
        own = len(legacy)
        for i, (stem, _have) in enumerate(theirs_too):   # (ACR Launcher's merged tables, after every set)
            out = os.path.join(work, 'l%d' % i)
            try:
                _read(t, run, game, [stem], out)
            except (ListError, subprocess.SubprocessError) as e:
                left[LAUNCHER_SET] = str(e)
                continue
            legacy.append((LAUNCHER_SET, out, False))

        spare = queue.Queue()                            # (UaTool holds its mappings to itself: a copy each reader)
        for n in range(READERS):
            d = os.path.join(work, 'maps', str(n))
            os.makedirs(d)
            shutil.copy2(t['usmap'], d)
            spare.put(os.path.join(d, os.path.basename(t['usmap'])))
        ready = {}                                       # key -> a table read ahead (ahead), or why it couldn't be

        def ahead(jobs):
            def one(job):
                mine = spare.get()
                try:
                    ready[job[2]] = load(*job, mine)
                except Exception as e:                   # (raised where it is asked for: load)
                    ready[job[2]] = e
                finally:
                    spare.put(mine)
            with ThreadPoolExecutor(READERS) as ex:
                list(ex.map(one, jobs))

        def load(root, table, key, usmap=None):
            if key in ready:
                got = ready.pop(key)
                if isinstance(got, Exception):
                    raise got
                return got
            src = os.path.join(root, 'acr', 'Content', 'Data', *table.split('/')) + '.uasset'
            if not os.path.isfile(src):
                return None
            dst = os.path.join(work, 'json', key + '.json')
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            run([t['uatool'], 'dumpjson', src, usmap or t['usmap'], dst], 'reading %s' % table.rsplit('/', 1)[-1])
            with open(dst, encoding='utf-8') as f:
                return json.load(f)

        def theirs_of(root, table, key, base):
            """A set's copy of a table -> (it, or None; whether it was an older build's, converted)."""
            why = None
            for n, usmap in enumerate([t['usmap']] + t.get('older', [])):
                try:
                    j = load(root, table, '%s-%d' % (key, n), usmap)
                    if j is None:
                        return None, False
                    _rows(j)
                    return (_convert(j, base), True) if n else (j, False)
                except (ListError, OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as e:
                    why = why or e
            raise ListError('build', str(why))

        # every set's tables read first: one that can't be is left out whole, the others go on
        bases, copies = {}, {}
        built = [(s, i) for s, i in stageentry.stages(game) if group_of(s) not in skip]
        jobs = [(root, table, 'c%d-%d-0' % (i, k)) for i, (_w, root, _r) in enumerate(legacy) for k, table in enumerate(TABLES)] \
            + [(os.path.join(work, 'stock'), table, 'stock-%d' % k) for k, table in enumerate(TABLES)
               if any(table in have for _s, have in found + theirs_too) or built and table in stageentry.TABLES]
        ph.phase(0.7, sum(os.path.isfile(os.path.join(root, 'acr', 'Content', 'Data', *table.split('/')) + '.uasset')
                          for root, table, _k in jobs))
        ahead(jobs)
        for i, (who, root, remixer) in enumerate(legacy):
            mine = {}
            try:
                for k, table in enumerate(TABLES):
                    if not os.path.isfile(os.path.join(root, 'acr', 'Content', 'Data', *table.split('/')) + '.uasset'):
                        continue
                    if k not in bases:
                        bases[k] = load(os.path.join(work, 'stock'), table, 'stock-%d' % k)
                    if bases[k] is None:                 # (the game's own: nothing can be made without it)
                        raise ListError('stock', "the game's %s isn't where it should be" % table.rsplit('/', 1)[-1])
                    mine[k], old = theirs_of(root, table, 'c%d-%d' % (i, k), bases[k])
                    if old:
                        converted.add(who)
                    bad = _foreign(bases[k], mine[k], who in NEW_ONLY or _drivers(who) or old or who == LAUNCHER_SET or who in merged)
                    if bad:
                        raise ListError('build', "%s's %s refers to other packages" % (bad, table.rsplit('/', 1)[-1]))
                lv = TABLES.index(LEVELS)
                # (it may keep them in two containers, one with no stage list's table in it: its AI cars alone, 31 Dec 2026)
                if who == LAUNCHER_SET and lv not in mine and any(TABLES[k] in LISTING for k in mine):
                    raise ListError('build', "ACR Launcher's merged tables name no levels")
                if lv in mine and (who == LAUNCHER_SET or who in merged):
                    out_of_it = launcher_gone(game, _rows(mine[lv]), _rows(bases[lv]))
                    if out_of_it:                        # (the rest of its list as it is: issue #235)
                        without({TABLES[k]: a for k, a in mine.items()}, {TABLES[k]: bases[k] for k in mine}, out_of_it)
                        gone[who] = sorted(set(gone.get(who, ())) | out_of_it)
            except ListError as e:
                if e.kind == 'stock':
                    raise ListError('build', e.detail)
                left[who] = str(e)
                continue
            copies[i] = mine
        if own and not copies or found and not own:
            raise ListError('build', ' / '.join(left.values()))
        made = {}                                        # (ACR Builder's stages no list here has: {table: [(set, its rows)]})
        if built:
            def base_of(table):
                k = TABLES.index(table)
                if bases.get(k) is None:
                    bases[k] = load(os.path.join(work, 'stock'), table, 'stock-%d' % k)
                return bases[k]
            made = _entries(t, run, game, built, work, copies, base_of, load, left)

        mod, counts, whole = os.path.join(work, 'mod'), {}, remixed_in_game(game)
        opened, owner, places, keys = {}, {}, None, {}
        ph.phase(0.75, len(own_db(game)) * (len(OWN_FILTERS) + 1))
        for i, stem in enumerate(own_db(game)):          # (a stage list of its own: its tracks read, for its calendars)
            out, who = os.path.join(work, 'own%d' % i), group_of(stem)
            try:
                _read(t, run, game, [stem], out, OWN_FILTERS)
                own = load(out, OWN_TRACKS, 'own%d' % i)
                if own is None:
                    raise ListError('build', "%s's own tracks aren't where they should be" % who)
                _open(opened, owner, open_sets(own, {who: [r['Name'] for r in _rows(own)]}))
            except (ListError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as e:
                left[who] = str(e)
        wants, tracks, variants, over, named = {}, None, None, _launcher_tables(game), set()
        ph.phase(0.85, len({k for mine in copies.values() for k in mine}))
        # (the calendars last: the OPEN sets' tracks and locations, merged first, say what theirs hold)
        for k in sorted(range(len(TABLES)), key=lambda i: TABLES[i] == CALENDARS):
            table = TABLES[k]
            theirs = [(legacy[i][0], mine[k], legacy[i][2]) for i, mine in copies.items() if k in mine] + \
                [(who, a, False) for who, a in made.get(table, ())]
            # (one ACR Launcher's merged tables have and no set does: the game's own, over the rows of mods gone since)
            if not theirs and not (table == CALENDARS and opened) and table not in over:
                continue
            base = bases.get(k) or load(os.path.join(work, 'stock'), table, 'stock-%d' % k)
            if base is None:
                raise ListError('build', "the game's %s isn't where it should be" % table.rsplit('/', 1)[-1])
            theirs = [(who, remixer_rows(j, base, whole) if remixer else j) for who, j, remixer in theirs]
            stock = {r['Name'] for r in _rows(base)}
            merged, brought, _clash = merge(base, theirs, converted)
            for who, names in brought.items():
                counts[who] = counts.get(who, 0) + len(names)
                if table in NAMED:
                    named.update(n for n in names if n not in stock and not REMIXED.match(n))
            if table == TRACKS:
                # (what a mod nobody knows changes of the game's own places isn't its to open)
                _open(opened, owner, open_sets(merged, {who: [n for n in names if not (_anyones(who) and n in stock)]
                                                        for who, names in brought.items()}))
                tracks = (_rows(merged), brought)
            elif table.endswith('/DT_TracksVariants'):
                variants = {r['Name'] for r in _rows(merged)}
            elif table == PLACES:
                places = merged
            elif table == CALENDARS and opened:
                keys = open_calendars(merged, opened, owner, places)
            wants[table] = [r['Name'] for r in _rows(merged)]
            jp = os.path.join(work, 'json', 'merged-%d.json' % k)
            with open(jp, 'w', encoding='utf-8') as f:
                json.dump(merged, f)
            dst = os.path.join(mod, 'acr', 'Content', 'Data', *table.split('/')) + '.uasset'
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            try:
                run([t['uatool'], 'fromjson', jp, t['usmap'], dst], 'writing %s' % table.rsplit('/', 1)[-1])
            except (ListError, subprocess.SubprocessError):
                bad = _culprits(t, run, table, os.path.join(work, 'json', 'stock-%d.json' % k), theirs, converted, work)
                if not bad:
                    raise
                raise _Unwritable(bad)
        if not wants:                                    # (nothing left of it to write)
            raise ListError('build', ' / '.join(left.values()))
        out = os.path.join(work, 'out')
        os.makedirs(out)
        ph.phase(1.0, 1 + len(FILTERS) + len(wants))
        run([t['retoc'], 'to-zen', '--no-parallel', '--version', 'UE5_6', mod, os.path.join(out, NAME + '.utoc')], 'packing')
        _check(t, run, game, os.path.join(out, NAME), wants, load, ahead, os.path.join(work, 'check'))
        mods = os.path.join(_paks(game), '~mods')
        os.makedirs(mods, exist_ok=True)
        if real and _game_running():                     # (the game started meanwhile: the list left out, made again
            raise ListError('running', 'the game started')   # with the game closed; it never changes under the game)
        _swap(out, mods, work)
        same = False                                     # (the one before is gone: its settings are written now)
        holes = gaps({'rows': tracks[0], 'variants': variants, 'places': {r['Name'] for r in _rows(places)}}, tracks[1]) \
            if tracks and variants is not None and places else {}
        s = settings.load()
        said = {k: v for k, v in (('left', left), ('gaps', holes), ('converted', sorted(converted - set(left))), ('gone', gone)) if v}
        if said:
            s[NOTES] = said
        else:
            s.pop(NOTES, None)
        s[SETTING] = sig
        s[ROWS] = sorted(named)
        if keys:
            s[LOCATIONS] = keys
        else:
            s.pop(LOCATIONS, None)
        settings.save(s)
        return counts
    except ListError:
        if not same:
            remove(game)
        raise
    except (OSError, ValueError, KeyError, TypeError, StopIteration, subprocess.SubprocessError) as e:
        if not same or not present(game):
            remove(game)
        raise ListError('build', str(e))
    finally:
        shutil.rmtree(work, ignore_errors=True)
        try:
            os.rmdir(os.path.dirname(work))
        except OSError:
            pass
