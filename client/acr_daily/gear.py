"""The tyres and the livery a driver picks for an event (0.2: COMPETITIONS in the game, ig_comp.py), passed to the game
with its in-game DRIVE (ingamedrive.py -> drive.lua). Dailies and time trials keep the game's own tyres, as everyone
drives them alike.

Tyres (probed in the game 21 Nov 2026): the game's compounds (its DT_TireCompounds rows) and TYRES of them for a rally
(its tyre screen's total, 16). Which compounds a rally takes is the game's to say (by its tracks); here they are named
by the rally's surface. drive.lua writes the counts only when they fit what the game offers, else it keeps its own.

Liveries: one official livery a car (the game's DT_Liveries row, the car's id but for the i20's spelling) and the
driver's own, a folder each in Documents\\My Games\\acr\\Liveries\\<car> (what ACR Livery Tool exports, and COMMUNITY's
INSTALL puts there), named "usergen_<folder>" in the game. The game keeps the one picked for each car, as its garage's
pick does: so it is kept here for each car too, not each event.
"""
import os
import threading

from . import liveries, settings
from .i18n import _

TYRES = 16                              # a one-stage rally's tyres, all compounds together (the game's tyre screen: 0/16)
RAIN = ('WT_LIGHT_RAIN', 'WT_HEAVY_RAIN', 'WT_STORM')


def game_total(stages, parks, rain=False):
    """The tyres the game gives a Rally Weekend: by its stages, its service parks (the first one too) and whether it rains on any stage.
    Probed in the game 1 Jan 2027, its own allocation read for 200 calendars (tests/fixtures/tyre-totals.json): the days, the stages'
    lengths, snow, the place and the car change nothing. (Counted by days before: 16 / 24 / 36. World's Monte Carlo had 44 and 60.)"""
    return 4 * -(-(5 * stages + 15 * parks + 22 + (18 if rain else 0)) // 12)


def _part_total(ev, a, b, opens=True):
    """game_total of the event's stages a to b (excluded), a rally of their own in the game. opens: a service park before the first,
    as every leg has; False: as the event has it there (set up from a later stage of its leg: leagues.calendar's start)."""
    part = ev['stages'][a:b]
    parks = sum(bool(s.get('service')) or k == 0 and (opens or (ev.get('entry') or {}).get('superrally') == a) for k, s in enumerate(part))
    return game_total(len(part), parks, any(s.get(x) in RAIN for s in part for x in ('weatherGame', 'turnsToGame')))


def tyres_total(ev, leg=None, surface=None):
    """The tyres the game gives the rally (the leg) a surface is driven in (game_total)."""
    from . import leagues                              # (late: leagues imports this module's neighbours)
    stages = ev.get('stages') or []
    try:
        legs = leagues.legs(ev) if stages else []
    except Exception:
        legs = []
    surface, n = _base(surface)
    if n and leg is None:                              # (one of a winter rally's parts: its own leg)
        leg = (_winter_parts(ev) or [None] * n)[n - 1]
    if leg is not None and 0 <= leg < len(legs):
        legs = [legs[leg]]
    elif len(legs) > 1 and leagues.shakedown_of(ev):   # (the shakedown, a rally of its own: not the one picked for)
        legs = legs[1:]
    for a, b in legs:
        part = stages[a:b]
        if surface and not any(_KEY_OF.get(tuple(_surface(s.get('track')))) == surface for s in part):
            continue
        return _part_total(ev, a, b, not leagues.carried(ev, a)) if part else TYRES
    return TYRES


GRAVEL = ('GravelSoft', 'GravelMedium', 'GravelHard')
TARMAC = ('TarmacSoft', 'TarmacMedium', 'TarmacHard', 'TarmacWet')
WINTER = TARMAC + ('TarmacWinter', 'TarmacSnow')
SNOW = ('FullSnow',)
BY_RALLY = {'wales': GRAVEL, 'greece': GRAVEL, 'portugal': GRAVEL, 'chile': GRAVEL, 'kenya': GRAVEL, 'finland': GRAVEL,
            'goworów gravel': GRAVEL, 'goworów snow': SNOW, 'goworów': TARMAC, 'spalona 1983': TARMAC, 'spalona': GRAVEL,      # (the longer name first)
            'rallye du touquet': TARMAC,                                       # (Neyte's six and Seby31's Créquy)
            'polska': TARMAC,                                                  # (Krzysztof Dej's Dobka - Partecznik)
            'alsace': TARMAC, 'london': TARMAC, 'monte carlo': WINTER, 'sweden': SNOW}
NAMES = {'GravelSoft': _('Soft'), 'GravelMedium': _('Medium'), 'GravelHard': _('Hard'), 'TarmacSoft': _('Soft'),
         'TarmacMedium': _('Medium'), 'TarmacHard': _('Hard'), 'TarmacWet': _('Wet'), 'TarmacWinter': _('Winter'),
         # (a name of its own: Monte Carlo's snow tyre for tarmac read as Sweden's, "only the full snow one" there, #184)
         'TarmacSnow': _('Tarmac snow'), 'FullSnow': _('Snow')}
OFFICIAL = {'HyundaiI20NRally2': 'Hyundaii20NRally2'}   # (the game's livery row where it isn't spelled as the car)
GAME_CARS = {'AlfaRomeoGTA1300', 'HyundaiI20NRally2', 'MiniCooperS1275', 'CitroenXsaraWRC', 'Fiat131Abarth',
             'LanciaDeltaIntegraleEvo', 'Fiat124Abarth', 'AlpineA110', 'Peugeot208Rally4', 'LanciaStratosHF',
             'LanciaRally037Evo2', 'LanciaFulviaHF', 'SkodaFabiaRSRally2', 'Peugeot306IIMaxiKitCar', 'SubaruImprezaS3',
             'AudiQuattroGr4', 'Peugeot206', 'VWPoloGTIR5', 'LanciaDeltaS4', 'LanciaDeltaS4Evo2'}
# The cars whose files are called something else (the game's class BC_<this>_C, as the mod says the car sat in: ingamehud Pulse.car) than the car
# in its tables. Taken for a mod's, a replay of a practice run in one of these seven wasn't played: "a mod that isn't in your game" (1 Jan 2027).
GAME_CLASSES = {'AlfaRomeoGiuliaGTAJunior1300': 'AlfaRomeoGTA1300', 'LanciaDeltaHFIntegraleEvo': 'LanciaDeltaIntegraleEvo',
                'LanciaDeltaS4Evo2GroupS': 'LanciaDeltaS4Evo2', 'LanciaDeltaS4GroupB': 'LanciaDeltaS4', 'LanciaFulviaCoupeHF': 'LanciaFulviaHF',
                'Peugeot206WRC': 'Peugeot206', 'Peugeot306IIMaxi': 'Peugeot306IIMaxiKitCar'}
_BY_NAME = {**{c.lower(): c for c in GAME_CARS}, **{k.lower(): v for k, v in GAME_CLASSES.items()}}
USER = 'usergen_'


def game_car(name):
    """One of the game's own cars by its id or its files' name -> its id in the game's tables, or None (a mod's)."""
    return _BY_NAME.get(str(name or '').lower())


# ---------------------------------------------------------------------- tyres
# An event in several places may cross surfaces (Alsace's tarmac, then Sweden's snow: leagues.legs, each its own Rally
# Weekend): the driver picks the tyres of each surface at the start (the user, 24 Nov 2026), each leg gets its own.
SURFACES = (('gravel', GRAVEL), ('tarmac', TARMAC), ('winter', WINTER), ('snow', SNOW))
SURFACE_NAMES = {'gravel': 'Gravel', 'tarmac': 'Tarmac', 'winter': 'Winter', 'snow': 'Snow'}   # (i18n.data / _ words)
_KEY_OF = {rows: k for k, rows in SURFACES}


def _surface(name):
    name = (name or '').strip().lower()
    for k, v in BY_RALLY.items():
        if name.startswith(k):
            return v
    return ()


def _tracks(ev, leg=None):
    tracks = [s.get('track') for s in ev.get('stages') or () if s.get('track')]
    if leg is not None and tracks:
        from . import leagues                          # (late: leagues imports this module's neighbours)
        try:
            a, b = leagues.legs(ev)[leg]
            tracks = [s.get('track') for s in ev['stages'][a:b] if s.get('track')]
        except (IndexError, KeyError):
            pass
    return tracks


def _base(k):
    """A picker's key -> (the surface, which part of a winter rally: 1.., 0 for all of it): 'winter#2' -> ('winter', 2)."""
    b, _s, n = (k or '').partition('#')
    return b or None, int(n) if n.isdigit() else 0


def surface_name(k):
    return SURFACE_NAMES[_base(k)[0]]


def _roads(ev, a, b):
    st = (ev.get('stages') or [])[a:b]
    return bool(st) and all(isinstance(s.get('road'), dict) for s in st)


def _winter_parts(ev):
    """The legs of a rally all on Monte Carlo's winter roads that the game drives as several (over 16 stages: a rally of its own from
    'leg' on), the shakedown's left out: each has other weather and its own tyres, so its own set (the user, 1 Jan 2027: "make sure
    tyres are prepared for this"). [] for one leg, several surfaces, or roads not known."""
    from . import leagues                              # (late: leagues imports this module's neighbours)
    tracks = _tracks(ev)
    if not tracks or any(_KEY_OF.get(tuple(_surface(t))) != 'winter' for t in tracks):
        return []
    try:
        ls = leagues.legs(ev)
    except Exception:
        return []
    first = 1 if leagues.shakedown_of(ev) and len(ls) > 1 else 0
    out = list(range(first, len(ls)))
    return out if len(out) > 1 and all(_roads(ev, *ls[i]) for i in out) else []


def surfaces(ev, leg=None):
    """The surfaces an event (or one of its legs) is driven on, in the order driven: ['tarmac', 'snow']. [] when its
    places aren't known here. A winter rally in several parts: a key each, 'winter#1', 'winter#2' (the shakedown: the first's)."""
    parts = _winter_parts(ev)
    if parts:
        return ['winter#%d' % (i + 1) for i in range(len(parts))] if leg is None else \
            ['winter#%d' % (parts.index(leg) + 1 if leg in parts else 1)]
    out = []
    for t in _tracks(ev, leg) or [ev.get('rally')]:
        k = _KEY_OF.get(tuple(_surface(t)))
        if k and k not in out:
            out.append(k)
    return out


def surface_stages(ev, surface):
    """The stage numbers (1.., 0 a shakedown: leagues.named) on that surface: what its picker says it is for."""
    from . import leagues
    surface, n = _base(surface)
    a, b = leagues.legs(ev)[_winter_parts(ev)[n - 1]] if n else (0, len(ev.get('stages') or ()))
    return [leagues.ss_no(ev, k) for k, s in enumerate(ev.get('stages') or ()) if a <= k < b and _KEY_OF.get(tuple(_surface(s.get('track')))) == surface]


def _one(ev, leg=None, surface=None):
    """The surface asked for, or the event's (the leg's) only one, or None."""
    if surface:
        return surface
    k = surfaces(ev, leg)
    return k[0] if len(k) == 1 else None


def compounds(ev, leg=None, surface=None):
    """An event's compounds to pick from (its rally's surface), or () when the rally isn't known here. An event on
    several surfaces: () unless one is asked for (surface) or the leg's (leg) is one."""
    k = _one(ev, leg, surface)
    if k:
        return dict(SURFACES)[_base(k)[0]]
    return _surface(ev.get('rally')) if not _tracks(ev, leg) else ()


def _kept(s, ev, surface):
    """What is kept for the event: {row: n} for its only surface (as before 24 Nov 2026), or {'@<surface>': {row: n}}
    for one on several."""
    t = (s.get('eventTyres') or {}).get(str(ev.get('id')))
    if not isinstance(t, dict):
        return None
    if any(str(k).startswith('@') for k in t):
        return t.get('@' + surface) if surface else None
    return t if len(surfaces(ev)) <= 1 else None


def tyres_of(s, ev, leg=None, surface=None):
    """The driver's counts for this event ({row: n}) on its surface (the leg's, or the one asked for), or None: the
    game's own."""
    k = _one(ev, leg, surface)
    rows = compounds(ev, leg, k)
    t = _kept(s, ev, k)
    if not isinstance(t, dict) or not rows:
        return None
    t = {r: int(v) for r, v in t.items() if r in rows and int(v) > 0}
    if not t:
        return None
    # (counted out of another total, an app before 29 Nov 2026's 16 for every rally: the same shares of this one's)
    return scaled(t, tyres_total(ev, leg, k))


def scaled(t, total):
    """Counts ({row: n}) as the same shares of `total`, the largest remainders rounded up (as drive.lua does)."""
    have = sum(t.values())
    if have == total or have <= 0:
        return dict(t)
    exact = {r: n * total / have for r, n in t.items()}
    out = {r: int(x) for r, x in exact.items()}
    for r in sorted(exact, key=lambda r: exact[r] - out[r], reverse=True)[:total - sum(out.values())]:
        out[r] += 1
    return {r: n for r, n in out.items() if n}


def _tyre_for(stages):
    """The compound for a loop of stages driven on one set, by its roads: full snow on half of them or more: Tarmac snow; any snow:
    Winter; a wet one: Wet; else Soft (cold, dry or damp)."""
    snow = [float(s['road'].get('snow') or 0) for s in stages]
    if any(snow):
        return 'TarmacSnow' if sum(x >= .75 for x in snow) * 2 >= len(snow) else 'TarmacWinter'
    return 'TarmacWet' if any(float(s['road'].get('wet') or 0) >= .5 for s in stages) else 'TarmacSoft'


def loops(ev, surface=None, start=None):
    """A winter rally's loops, from one service park to the next, each with the compound its roads ask for: [(first SS, last SS, row)].
    [] elsewhere, or where the roads aren't known. start: only what is left from that stage on."""
    from . import leagues
    k = _one(ev, surface=surface)
    base, n = _base(k)
    if base != 'winter':
        return []
    ls, parts = leagues.legs(ev), _winter_parts(ev)
    a, b = ls[parts[n - 1]] if n and parts else (leagues.shakedown_of(ev), len(ev['stages']))
    a = start if start is not None and a < start < b else a
    if not _roads(ev, a, b) or any(_KEY_OF.get(tuple(_surface(s.get('track')))) != 'winter' for s in ev['stages'][a:b]):
        return []
    at = [i for i in range(a, b) if i == a or ev['stages'][i].get('service')] + [b]
    return [(leagues.ss_no(ev, x), leagues.ss_no(ev, y - 1), _tyre_for(ev['stages'][x:y])) for x, y in zip(at, at[1:])]


def suggested(ev, surface=None, start=None):
    """A winter rally's tyres by its weather ({row: n}): a set of four for each loop, the spare sets to the longest loops. None elsewhere:
    the game's own (its automatic took no Winter tyre for Monte Carlo, 1 Jan 2027). What AUTO takes there. start: the rally set up again
    from that stage on (leagues.recover): a set for each loop left, out of that shorter rally's total."""
    ls, k = loops(ev, surface, start), _one(ev, surface=surface)
    if not ls:
        return None
    total, want = tyres_total(ev, surface=k) if start is None else _from_total(ev, start), {}
    for _a, _b, r in ls:
        want[r] = want.get(r, 0) + 4
    spare = sorted(ls, key=lambda x: x[0] - x[1])      # (the most stages first)
    i = 0
    while sum(want.values()) + 4 <= total:
        want[spare[i % len(spare)][2]] += 4
        i += 1
    return scaled(want, total)


def _from_total(ev, start):
    """The tyres of the rally set up again from stage `start` to the end of its leg (leagues.recover)."""
    from . import leagues
    a, b = leagues.legs(ev)[leagues.leg_of(ev, start)]
    return _part_total(ev, start, b, start == a and not leagues.carried(ev, a))


def start_counts(ev, surface=None):
    """The counts the picker starts from: a winter rally's by its weather (suggested), else the tyres shared out across the rally's
    compounds, the middle ones first."""
    got = suggested(ev, surface)
    if got:
        return got
    rows = [r for r in compounds(ev, surface=surface) if r not in ('TarmacWinter', 'TarmacSnow')] or \
        list(compounds(ev, surface=surface))
    if not rows:
        return {}
    total = tyres_total(ev, surface=surface)
    out = {r: total // len(rows) for r in rows}
    for r in rows[1:1 + total - sum(out.values())] or rows[:total - sum(out.values())]:
        out[r] += 1
    return out


def step_tyres(s, ev, row, d, surface=None):
    """One tyre more (d +1) or less (-1) of a compound: taken from / given to the others, so they add up to the rally's
    total (tyres_total). ->
    the new counts (kept in the settings). surface: which of an event's surfaces (its only one by default)."""
    k = _one(ev, surface=surface)
    rows = list(compounds(ev, surface=k))
    cur = dict(tyres_of(s, ev, surface=k) or start_counts(ev, k))
    for r in rows:
        cur.setdefault(r, 0)
    if row not in rows or not 0 <= cur[row] + d <= tyres_total(ev, surface=k):
        return cur
    # the other compound that gives (or takes) one: the one with the most (or the least) after it in the list
    others = [r for r in rows if r != row]
    pool = [r for r in others if cur[r] > 0] if d > 0 else others
    if not pool:
        return cur
    other = max(pool, key=lambda r: cur[r]) if d > 0 else min(pool, key=lambda r: cur[r])
    cur[row] += d
    cur[other] -= d
    kept = {r: v for r, v in cur.items() if v}
    all_ = s.setdefault('eventTyres', {})
    if len(surfaces(ev)) > 1:
        t = all_.get(str(ev['id']))
        t = t if isinstance(t, dict) and all(str(x).startswith('@') for x in t) else {}
        t['@' + k] = kept
        all_[str(ev['id'])] = t
    else:
        all_[str(ev['id'])] = kept
    settings.save(s)
    return cur


def auto_tyres(s, ev, surface=None):
    """Back to the game's own choice for this event (on that surface only, for one on several)."""
    all_ = s.get('eventTyres') or {}
    t = all_.get(str(ev['id']))
    if surface and isinstance(t, dict) and len(surfaces(ev)) > 1:
        t.pop('@' + surface, None)
        if not t:
            all_.pop(str(ev['id']), None)
    else:
        all_.pop(str(ev['id']), None)
    settings.save(s)


# ---------------------------------------------------------------------- liveries
_making = set()                         # previews being made (a thread each, one at a time)
_make_lock = threading.Lock()


def preview(car_id, name, w, h):
    """A livery's tile picture: the game's own for its official one ('ue:livery:<row>', appui.lua), else a cut of the
    livery's own paint (its body texture, as ACR Livery Tool exports it: what it looks like, flat) made once in the
    background -> a picture source, or None (none yet: a plain tile meanwhile)."""
    if not name:
        return None
    if name == official(car_id):
        return 'ue:car:%s' % car_id              # (the car as CHANGE CAR shows it: its official look)
    folder = os.path.join(liveries.root(), liveries.car_folder(car_id), name[len(USER):])
    src = os.path.join(folder, 'body_livery_albedo.dds')
    try:
        stamp = int(os.path.getmtime(src))
    except OSError:
        return None
    out = os.path.join(settings.DIR, 'hud', 'app', 'livery-%08x-%d-%dx%d.png'
                       % (zlib_crc(folder.lower()), stamp, w, h))
    if os.path.exists(out):
        return out
    with _make_lock:
        if out in _making:
            return None
        _making.add(out)

    def make():
        try:
            from PIL import Image
            im = Image.open(src).convert('RGB')
            sw, sh = im.size
            # (the middle of the texture, cut to the tile's shape: the car's sides are mostly there)
            cw = sw * 0.55
            ch_ = cw * h / w
            x0, y0 = (sw - cw) / 2, (sh - ch_) / 2
            im = im.crop((round(x0), round(y0), round(x0 + cw), round(y0 + ch_))).resize((w, h), Image.LANCZOS)
            os.makedirs(os.path.dirname(out), exist_ok=True)
            im.save(out + '.tmp', 'PNG')
            os.replace(out + '.tmp', out)
        except Exception:
            pass
        finally:
            with _make_lock:
                _making.discard(out)
    threading.Thread(target=make, daemon=True).start()
    return None


def zlib_crc(s):
    import zlib
    return zlib.crc32(s.encode('utf-8')) & 0xFFFFFFFF


def official(car_id):
    """The car's own livery in the game, or None (a car the game doesn't list: a community car)."""
    if car_id not in GAME_CARS:
        return None
    return OFFICIAL.get(car_id, car_id)


def own(car_id, base=None):
    """The driver's liveries for a car in the game's Liveries folder: [folder name] (sorted; _ off ones skipped)."""
    try:
        folder = liveries.car_folder(car_id, base=base)
        path = os.path.join(base or liveries.root(), folder)
        names = [n for n in os.listdir(path) if os.path.isdir(os.path.join(path, n)) and not n.startswith('_')]
    except Exception:
        return []
    return sorted(names, key=str.lower)[:liveries.PER_CAR]


def choices(car_id, base=None):
    """[(the game's livery name, words)]: its official one first, then the driver's own."""
    out = []
    o = official(car_id)
    if o:
        out.append((o, _('Official')))
    out += [(USER + n, n) for n in own(car_id, base)]
    return out


def livery_of(s, car_id):
    """The livery picked for a car here, or None (the game's own pick stays)."""
    v = (s.get('carLivery') or {}).get(car_id)
    return v if isinstance(v, str) and v else None


def pick_livery(s, car_id, name):
    s.setdefault('carLivery', {})[car_id] = name
    settings.save(s)


def for_daily(s, car_id):
    """A daily's / time trial's in-game DRIVE: only the livery picked (the tyres stay the game's: alike for everyone)."""
    lv = livery_of(s, car_id)
    if lv and (lv == official(car_id) or lv[len(USER):] in own(car_id)):
        return {'livery': lv}
    return {}


def _sd_leg(ev):
    from . import leagues
    return bool(leagues.shakedown_of(ev)) and len(leagues.legs(ev)) > 1


def for_setup(s, ev, car_id, leg=None, start=None):
    """What an event's in-game DRIVE adds to its set-up: {'tyres': ..., 'livery': ...}, only what was picked. leg: the
    leg being set up (an event in several places: the tyres picked only where their surface is). start: from that stage of the leg
    on (leagues.recover): AUTO's tyres for the stages left (the whole leg's mix left 2 Soft of 16 for the last stage alone, 1 Jan 2027)."""
    out = {}
    if ev.get('kind') != 'live':                        # (a ranked session: everyone alike)
        t = tyres_of(s, ev, leg)
        if not t:                                      # (AUTO in the winter: by the weather, never all slicks in the snow)
            k = _one(ev, leg)
            t = suggested(ev, k, start) if k and not (leg == 0 and _sd_leg(ev)) else None
        if t:
            out['tyres'] = t
    lv = livery_of(s, car_id)
    if lv and (lv == official(car_id) or lv[len(USER):] in own(car_id)):
        out['livery'] = lv
    return out
