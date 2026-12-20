"""FREE ROAM in SAPPORO TEINE RALLY SCHOOL (the user, 17 Dec 2026: "in free roam mode only design and add activities
similar to Forza Horizon ... some daily tasks (reach some speed), no credits yet; timed stage challenges which go on
some leaderboard for fun; cat and mouse; more", then "a proximity based chat"). Everything is judged by the app from the
game's telemetry (20 frames a second: where the car is, its speed, its heading, whether it is in the air) and the school's
own map of its roads, read from its installed mod (school_roads.lua: uzu's, in map centimetres; the telemetry's metres
are those / 100, its z the map's y).

The activities (only while driving freely in the school: not in a lesson, not while watching):
  SPEED TRAPS   a point on a straight: your speed as you pass it (either way).
  DRIFT ZONES   300 m of the loops' twistiest roads, in the loop's own direction: points for every metre driven sideways
                (the car's heading at least DRIFT_DEG off its path, at DRIFT_KMH or more), times the speed.
  TIMED         the TARMAC CLIMB and the GRAVEL CLIMB (the road from the entrance up to the snow plaza, 4 km, 240 m up,
                in two at the surface's change: 1.1 km of tarmac, then 2.8 km of gravel) and a flying lap of each loop
                (tarmac, gravel, snow), from their own start lines, every quarter passed in order.
  AIRTIME       the longest time with all four wheels off the ground, anywhere.
  DAILY TASKS   three a day (UTC), the same for everyone (DAILY_POOL, picked by the day): reach a speed, drive so far,
                drift so long, pass a trap so fast, finish a lap, visit the plazas, fly so long, play cat and mouse.
  SCHOOL DAILY  one of these timed runs and one car a day: its time in that car goes on the day's board (src/roam.js).
Each other result is the driver's own best (kept in roam.json), with its stars: no board of everyone's (the user, 17 Dec
2026: "remove other leaderboards we had, it's too complicated").

CAT AND MOUSE (catmouse.py) and the proximity chat and voice (roamtalk.py) go through the live relay's room of the
school's free drive (school.ROAM).
"""
import hashlib
import json
import math
import os
import re
import threading
import time

from . import settings
from .i18n import _

DRIFT_DEG, DRIFT_KMH = 15.0, 30.0
GATE_HALF_W = 14.0                    # a line across the road: this far either side of its middle counts
OFF_ROAD_M, OFF_ROAD_S = 25.0, 3.0    # a timed run is over when the car is this far off its road this long
JUMP_M = 60.0                         # the car moved this far between two frames: a respawn or the school's teleport
STILL_S = 30.0                        # a timed run standing this long: over
VISIT_M = 45.0
EVENT_S = 6.0                         # a result shown this long
FILE = 'roam.json'

# where they are: road, metres along it (the school's own roads, school_roads.lua; their lengths 17 Dec 2026: connector
# 3975 m from the entrance up to the snow plaza, tarmac loop 2472, gravel loop 2939, snow loop 2000)
TRAPS = (
    {'id': 'trap-connector', 'name': _('PINE STRAIGHT'), 'road': 'connector', 'at': 1030},
    {'id': 'trap-tarmac', 'name': _('TARMAC STRAIGHT'), 'road': 'tarmac loop', 'at': 1030},
    {'id': 'trap-gravel', 'name': _('GRAVEL STRAIGHT'), 'road': 'gravel loop', 'at': 135},
    {'id': 'trap-snow', 'name': _('SNOW STRAIGHT'), 'road': 'snow loop', 'at': 170},
)
DRIFTS = (
    {'id': 'drift-tarmac', 'name': _('TARMAC ESSES'), 'road': 'tarmac loop', 'from': 1051, 'to': 1351},
    {'id': 'drift-gravel', 'name': _('GRAVEL HAIRPINS'), 'road': 'gravel loop', 'from': 2379, 'to': 2679},
    {'id': 'drift-snow', 'name': _('SNOW BENDS'), 'road': 'snow loop', 'from': 1467, 'to': 1767},
)
# (their start / finish lines where the school's own are, its gates: school_loops.lua's exams TE / GE / SE start 82.5 m,
# 78.5 m, 95 m along their loops, its HC from 48 m up the connector, DH from 3948 m down it; the user, 17 Dec 2026, could
# not find the snow loop's start: ours were 80-95 m before the gate)
# The hill climb in two, a run for each surface (the user, 20 Dec 2026: "the hill climb track is unclear where it ends, i
# think it combines both gravel tarmac so it isnhard. Maybe split into tarmac part and gravel part"): the connector is
# tarmac to SURFACE_AT m, gravel from there (school_roads.lua surf = { 0, "tarmac", 1141.0, "gravel" }). The TARMAC CLIMB
# ends at that line; the GRAVEL CLIMB starts GRAVEL_GAP m on and ends at the top as the whole one did. ('to': metres along
# the road; one below 0 from its end.)
SURFACE_AT, GRAVEL_GAP = 1141.0, 20.0
RUNS = (
    {'id': 'climb-tarmac', 'name': _('TARMAC CLIMB'), 'road': 'connector', 'from': 48, 'to': SURFACE_AT},
    {'id': 'climb-gravel', 'name': _('GRAVEL CLIMB'), 'road': 'connector', 'from': SURFACE_AT + GRAVEL_GAP, 'to': -27},
    {'id': 'lap-tarmac', 'name': _('TARMAC LOOP'), 'road': 'tarmac loop', 'lap': True, 'at': 82.5},
    {'id': 'lap-gravel', 'name': _('GRAVEL LOOP'), 'road': 'gravel loop', 'lap': True, 'at': 78.5},
    {'id': 'lap-snow', 'name': _('SNOW LOOP'), 'road': 'snow loop', 'lap': True, 'at': 95.0},
)
# the whole HILL CLIMB, as before SPLIT_FROM: only on a day of before whose SCHOOL DAILY it is (an app and the ones before
# it pick the same run for a day), nowhere else (Roam.runs)
OLD_CLIMB = {'id': 'climb', 'name': _('HILL CLIMB'), 'road': 'connector', 'from': 48, 'to': -27, 'old': True}
AIR = {'id': 'airtime', 'name': _('AIRTIME')}
PLAZAS = (('tarmac_plaza', _('TARMAC PLAZA')), ('gravel_plaza', _('GRAVEL PLAZA')), ('snow_plaza', _('SNOW PLAZA')))
# the boards: kind ('kmh' the higher the better, 'ms' the lower, 'pts' the higher), their names
BOARDS = {**{t['id']: ('kmh', t['name']) for t in TRAPS}, **{d['id']: ('pts', d['name']) for d in DRIFTS},
          **{r['id']: ('ms', r['name']) for r in RUNS}, AIR['id']: ('ms_hi', AIR['name'])}

# each board's stars, as the open-world games rate their stunts (1 to 3): the values for 1, 2 and 3 stars (times: under)
STARS = {
    'trap-connector': (100, 130, 160), 'trap-tarmac': (100, 130, 160), 'trap-gravel': (90, 120, 150),
    'trap-snow': (80, 105, 130),
    'drift-tarmac': (800, 1800, 3000), 'drift-gravel': (800, 1800, 3000), 'drift-snow': (800, 1800, 3000),
    'climb-tarmac': (64000, 51000, 42000), 'climb-gravel': (162000, 129000, 108000),
    'lap-tarmac': (148000, 111000, 89000), 'lap-gravel': (192000, 147000, 118000), 'lap-snow': (144000, 111000, 90000),
    'airtime': (800, 1500, 2500),
}
ICON = {'trap': 'trap', 'drift': 'drift', 'climb': 'climb', 'lap': 'lap', 'airtime': 'air', 'daily': 'daily'}

# SCHOOL DAILY (the user, 17 Dec 2026: "the daily stage to do ... and some particular car, call it SCHOOL DAILY ...
# remove other leaderboards we had, it's too complicated", "treat it as time attack but for 24 hours only", then "i like
# when people do the daily inside free roam"): one of the free drive's timed runs and one car a day (UTC), the same for
# everyone, timed by the app from its START arch as any run; a time in that car goes on the day's board (the server's
# daily-YYYYMMDD). The other activities keep only my own bests and stars.
DAILY_RUNS = (('climb-tarmac', _('TARMAC CLIMB')), ('climb-gravel', _('GRAVEL CLIMB')), ('lap-tarmac', _('TARMAC LOOP')),
              ('lap-gravel', _('GRAVEL LOOP')), ('lap-snow', _('SNOW LOOP')))
# the days before SPLIT_FROM pick from the runs as they were (server src/roam.js: the same): the apps before this one
# pick so, and a day's board is one run for everyone. SPLIT_FROM: the first day this app is required (the release).
SPLIT_FROM = '2026-12-22'
OLD_DAILY_RUNS = (('climb', _('HILL CLIMB')), ('lap-tarmac', _('TARMAC LOOP')), ('lap-gravel', _('GRAVEL LOOP')),
                  ('lap-snow', _('SNOW LOOP')))
DAILY_CARS = (                         # (the game's car key, cameras.json; its name as the school's own picker says it)
    ('Peugeot208Rally4', 'Peugeot 208 Rally4'), ('VWPoloGTIR5', 'VW Polo GTI R5'),
    ('SkodaFabiaRSRally2', 'Skoda Fabia RS Rally2'), ('HyundaiI20NRally2', 'Hyundai i20 N Rally2'),
    ('SubaruImprezaS3', 'Subaru Impreza S3'), ('LanciaDeltaHFIntegraleEvo', 'Lancia Delta Integrale Evo'),
    ('Peugeot206WRC', 'Peugeot 206 WRC'), ('CitroenXsaraWRC', 'Citroen Xsara WRC'), ('AlpineA110', 'Alpine A110 1.8'),
    ('Fiat131Abarth', 'Fiat 131 Abarth'), ('LanciaStratosHF', 'Lancia Stratos HF'), ('AudiQuattroGr4', 'Audi Quattro Gr.4'),
    ('LanciaDeltaS4GroupB', 'Lancia Delta S4'), ('MiniCooperS1275', 'Mini Cooper S'),
    ('LanciaFulviaCoupeHF', 'Lancia Fulvia Coupe HF'), ('Peugeot306IIMaxi', 'Peugeot 306 Maxi'),
    ('LanciaRally037Evo2', 'Lancia 037 Evo2'), ('Fiat124Abarth', 'Fiat 124 Abarth'),
)


# its weather and time of day (the user, 18 Dec 2026: "in the school one can pick weather and time. So, a school daily
# can only count for particular setting"): set on the school's WEATHER & TIME page (its names, as the school shows them;
# its log's: school.conditions), the time in its 30 min steps
DAILY_CREDITS, TASK_CREDITS = 40, 20      # (server src/roam.js ROAM_CREDITS: a time on SCHOOL DAILY's board, a task)
DAILY_WEATHERS = (('clear', 'CLEAR'), ('overcast', 'OVERCAST'), ('drizzle', 'LIGHT RAIN'), ('rain', 'RAIN'), ('fog', 'FOG'))
DAILY_TIMES = (8 * 60, 10 * 60, 12 * 60, 14 * 60, 16 * 60, 17 * 60 + 30)


def hhmm(minutes):
    return '%02d:%02d' % (minutes // 60, minutes % 60)


# From this day SCHOOL DAILY counts in any weather and time of day; each time's are on the board (the user, 18 Dec
# 2026: "School daily should count for any time and weather condition, but in the leaderboard it should give this info
# (so people are free to compare with each other)"; server src/roam.js ANY_CONDITIONS_FROM). Before it: the day's own.
ANY_CONDITIONS_FROM = '2026-12-19'
WEATHER_NAMES = dict(DAILY_WEATHERS)


def daily_stage(day):
    """The day's SCHOOL DAILY: {'day', 'board', 'run' (its timed run's id, RUNS), 'name', 'car', 'car_name', 'weather',
    'weather_name', 'time' (minutes from midnight), 'when' ("CLEAR · 12:00")}. From ANY_CONDITIONS_FROM: weather,
    weather_name and time None, when '' (any count)."""
    seed = int(hashlib.sha256(('acr-school-daily|' + day).encode()).hexdigest(), 16)
    runs = DAILY_RUNS if day >= SPLIT_FROM else OLD_DAILY_RUNS
    run, name = runs[seed % len(runs)]
    car, car_name = DAILY_CARS[(seed // len(runs)) % len(DAILY_CARS)]
    out = {'day': day, 'board': 'daily-' + day.replace('-', ''), 'run': run, 'name': name, 'car': car,
           'car_name': car_name, 'weather': None, 'weather_name': None, 'time': None, 'when': ''}
    if day >= ANY_CONDITIONS_FROM:
        return out
    more = int(hashlib.sha256(('acr-school-daily-conditions|' + day).encode()).hexdigest(), 16)
    weather, weather_name = DAILY_WEATHERS[more % len(DAILY_WEATHERS)]
    clock = DAILY_TIMES[(more // len(DAILY_WEATHERS)) % len(DAILY_TIMES)]
    return dict(out, weather=weather, weather_name=weather_name, time=clock, when='%s · %s' % (weather_name, hhmm(clock)))


def _norm(s):
    import unicodedata
    s = unicodedata.normalize('NFKD', str(s or '')).encode('ascii', 'ignore').decode().lower()
    return re.sub(r'[^a-z0-9]', '', s)


_CAR_NAMES = {}


def car_names(key):
    """Every name a car goes by (the game's telemetry says one of them: cameras.json's), normalised."""
    if not _CAR_NAMES:
        try:
            with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'cameras.json'), encoding='utf-8') as f:
                cars = json.load(f).get('cars') or {}
            for k, v in cars.items():
                _CAR_NAMES[k] = {_norm(n) for n in ([k] + list((v or {}).get('names') or []))}
        except (OSError, ValueError):
            _CAR_NAMES[''] = set()
    out = set(_CAR_NAMES.get(key) or ())
    out |= {_norm(key)} | {_norm(n) for k, n in DAILY_CARS if k == key}
    return out


def car_is(telemetry_name, key):
    """Is the car the game says (telemetry: "Peugeot 208 Rally4") this one (DAILY_CARS' key)?"""
    n = _norm(telemetry_name)
    return bool(n) and n in car_names(key)


def stars(board, value):
    """0 to 3: how many of the board's star values this one reaches."""
    if value is None or board not in STARS:
        return 0
    lower = BOARDS[board][0] == 'ms'
    return sum(1 for s in STARS[board] if (value <= s if lower else value >= s))


def icon(board):
    """The kind of picture of a board (roamart.py): 'trap', 'drift', 'climb', 'lap', 'air'."""
    return ICON.get(board.split('-')[0], 'task')


# the daily tasks: (kind, what it needs, its words); three a day, picked by the day
DAILY_POOL = (
    ('speed', 130, _('Reach %d km/h')), ('speed', 150, _('Reach %d km/h')), ('speed', 165, _('Reach %d km/h')),
    ('distance', 5, _('Drive %d km in the school')), ('distance', 10, _('Drive %d km in the school')),
    ('drift', 20, _('Drift for %d seconds in all')), ('drift', 45, _('Drift for %d seconds in all')),
    ('trap', 120, _('Pass any speed trap at %d km/h')), ('trap', 140, _('Pass any speed trap at %d km/h')),
    ('lap', 1, _('Finish a lap of any loop')), ('climb', 1, _('Finish the TARMAC or GRAVEL CLIMB')),
    ('visit', 3, _('Visit all three plazas')), ('air', 1, _('Fly for %d second')),
    ('driftzone', 1500, _('Score %d in a drift zone')), ('catmouse', 1, _('Play a round of CAT AND MOUSE')),
)


def today(now=None):
    return time.strftime('%Y-%m-%d', time.gmtime(now))


def daily_tasks(day):
    """The day's three tasks (the same for everyone): [{'id', 'kind', 'need', 'words'}], three of different kinds."""
    seed = int(hashlib.sha256(('acr-roam|' + day).encode()).hexdigest(), 16)
    order = sorted(range(len(DAILY_POOL)), key=lambda i: hashlib.sha256(('%d|%d' % (seed, i)).encode()).hexdigest())
    out, kinds = [], set()
    for i in order:
        kind, need, words = DAILY_POOL[i]
        if kind in kinds:
            continue
        kinds.add(kind)
        out.append({'id': '%s-%s' % (kind, need), 'kind': kind, 'need': need,
                    'words': words % need if '%d' in words else words})
        if len(out) == 3:
            break
    return out


# ---------------------------------------------------------------------- the school's map
class Road:
    """A road as a line of points (x, z, height in metres), every ~4 m."""

    def __init__(self, name, pts, loop):
        self.name, self.loop = name, loop
        self.x = [p[0] for p in pts]
        self.z = [p[1] for p in pts]
        self.h = [p[2] for p in pts]
        self.cum = [0.0]
        for i in range(1, len(pts)):
            self.cum.append(self.cum[-1] + math.hypot(self.x[i] - self.x[i - 1], self.z[i] - self.z[i - 1]))
        self.length = self.cum[-1]

    def _idx(self, s):
        if self.loop:
            s %= self.length
        s = min(max(s, 0.0), self.length)
        lo, hi = 0, len(self.cum) - 1
        while lo < hi - 1:
            mid = (lo + hi) // 2
            if self.cum[mid] <= s:
                lo = mid
            else:
                hi = mid
        return lo, s

    def at(self, s):
        """(x, z, tx, tz): the point s metres along and the road's way there (a unit vector)."""
        i, s = self._idx(s)
        j = min(i + 1, len(self.x) - 1)
        if j == i:
            i, j = i - 1, i
        seg = max(1e-6, self.cum[j] - self.cum[i])
        f = (s - self.cum[i]) / seg
        tx, tz = (self.x[j] - self.x[i]) / seg, (self.z[j] - self.z[i]) / seg
        return self.x[i] + tx * seg * f, self.z[i] + tz * seg * f, tx, tz

    def height(self, s):
        """The road's height s metres along (m)."""
        i, s = self._idx(s)
        j = min(i + 1, len(self.h) - 1)
        seg = max(1e-6, self.cum[j] - self.cum[i]) if j != i else 1.0
        return self.h[i] + (self.h[j] - self.h[i]) * min(1.0, max(0.0, (s - self.cum[i]) / seg))

    def nearest(self, x, z, hint=None, span=40):
        """(s, how far off the road in m) for the point x, z: searched around the hint (a point index) when given."""
        n = len(self.x)
        rng = range(n) if hint is None else (k % n if self.loop else min(max(k, 0), n - 1)
                                             for k in range(hint - span, hint + span))
        best, bi = 1e18, 0
        for k in rng:
            d = (self.x[k] - x) ** 2 + (self.z[k] - z) ** 2
            if d < best:
                best, bi = d, k
        return self.cum[bi], math.sqrt(best), bi


def parse_lua_roads(text):
    """school_roads.lua -> {name: Road} (its points in map cm: x, y, height)."""
    # (each road's fields read on their own, in any order: the school's 0.9.3 put "surf" between "loop" and "pts", and
    # a reader that wanted them side by side found no road at all)
    out = {}
    starts = [m for m in re.finditer(r'\bname\s*=\s*"([^"]+)"', text)]
    for k, m in enumerate(starts):
        part = text[m.end():starts[k + 1].start() if k + 1 < len(starts) else len(text)]
        pm = re.search(r'\bpts\s*=\s*\{([^}]*)\}', part)
        if not pm:
            continue
        lm = re.search(r'\bloop\s*=\s*(true|false)\b', part)
        try:
            nums = [float(v) for v in pm.group(1).split(',') if v.strip()]
        except ValueError:
            continue
        pts = [(nums[i] / 100.0, nums[i + 1] / 100.0, nums[i + 2] / 100.0) for i in range(0, len(nums) - 2, 3)]
        if len(pts) > 10:
            out[m.group(1)] = Road(m.group(1), pts, bool(lm) and lm.group(1) == 'true')
    return out


def parse_lua_spawns(text):
    """school_spawns.lua -> {name: (x, z, height)} in metres."""
    out = {}
    for m in re.finditer(r'name = "([^"]+)".*?x = (-?[\d.]+), y = (-?[\d.]+), z = (-?[\d.]+)', text):
        out[m.group(1)] = (float(m.group(2)) / 100.0, float(m.group(3)) / 100.0, float(m.group(4)) / 100.0)
    return out


def load_map(game):
    """The school's roads and spawn points from its installed mod: ({name: Road}, {spawn: (x, z)}), or ({}, {})."""
    d = os.path.join(game or '', 'acr', 'Binaries', 'Win64', 'ue4ss', 'Mods', 'SapporoTeineRallySchool', 'Scripts')
    try:
        with open(os.path.join(d, 'school_roads.lua'), encoding='utf-8') as f:
            roads = parse_lua_roads(f.read())
    except OSError:
        roads = {}
    try:
        with open(os.path.join(d, 'school_spawns.lua'), encoding='utf-8') as f:
            spawns = parse_lua_spawns(f.read())
    except OSError:
        spawns = {}
    return roads, spawns


# ---------------------------------------------------------------------- the car, frame to frame
def slip_deg(heading, dx, dz):
    """The angle between where the car points (telemetry.py: forward = (-sin h, cos h)) and where it goes, 0..180."""
    if dx * dx + dz * dz < 1e-6:
        return 0.0
    fx, fz = -math.sin(heading), math.cos(heading)
    move = math.atan2(dx, dz)
    point = math.atan2(fx, fz)
    return abs(math.degrees((move - point + math.pi) % (2 * math.pi) - math.pi))


def fmt_ms(ms):
    ms = int(ms)
    return '%d:%02d.%d' % (ms // 60000, ms // 1000 % 60, ms // 100 % 10)


def fmt(kind, v):
    if kind == 'kmh':
        return _('%d km/h') % v
    if kind == 'pts':
        return _('%d pts') % v
    if kind == 'ms_hi':
        return '%.1f s' % (v / 1000.0)
    return fmt_ms(v)


def better(kind, new, old):
    if old is None:
        return True
    return new < old if kind == 'ms' else new > old


class _Gate:
    """A line across a road at s: crossed between two frames when the car's side of it changes, near its middle."""

    def __init__(self, road, s):
        self.road, self.s = road, s
        self.x, self.z, self.tx, self.tz = road.at(s)

    def side(self, x, z):
        return (x - self.x) * self.tx + (z - self.z) * self.tz

    def crossed(self, a, b):
        """a, b: (x, z) before and now -> +1 crossed the road's way, -1 against it, 0 not; and the fraction between."""
        sa, sb = self.side(*a), self.side(*b)
        if (sa < 0) == (sb < 0) or sa == sb:
            return 0, 0.0
        f = sa / (sa - sb)
        px, pz = a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f
        lat = abs((px - self.x) * -self.tz + (pz - self.z) * self.tx)
        if lat > GATE_HALF_W:
            return 0, 0.0
        return (1 if sb > sa else -1), f


class Roam:
    """The app's free roam: fed every frame (App._tick), judges the activities, keeps the day's tasks and bests."""

    def __init__(self, app, game=None, roads=None, spawns=None):
        self.app = app
        self._map_at = time.monotonic()
        if roads is None:
            roads, spawns = load_map(game)
        self.set_map(roads, spawns)
        self.prev = None                  # the last frame: (t, x, z, speed)
        self.run = None                   # a timed run going: {'def', 't0', 'quarters': set, 'hint', 'off_since', 'still'}
        self.zone = None                  # a drift zone going: {'def', 'pts', 'hint'}
        self.air_since = None
        self.event = None                 # the result on screen: {'words', 'sub', 'good', 'at'}
        self.queue = []                   # ... and the ones waiting their turn (recent)
        self.toasts = []                  # daily tasks done: {'words', 'at'}, at the right a moment (toasts)
        self.drift_since = None
        self.on = False                   # driving freely in the school now (fed() decides)
        self.data = self._load()
        self.boards = None                # the server's: {id: [{'name', 'value', ...}]}, fetched now and then
        self._boards_at = -1e9
        self._sending = False

    def set_map(self, roads, spawns):
        """The school's roads and spawn points (load_map), and the activities placed on them."""
        self.roads, self.spawns = roads or {}, spawns or {}
        roads = self.roads
        self.traps = [dict(t, gate=_Gate(roads[t['road']], t['at'])) for t in TRAPS if t['road'] in roads]
        self.drifts = []
        for d in DRIFTS:
            if d['road'] in roads:
                self.drifts.append(dict(d, a=_Gate(roads[d['road']], d['from']), b=_Gate(roads[d['road']], d['to'])))
        self._runs = []
        for r in (OLD_CLIMB,) + RUNS:           # (the old one first: on its day it is timed from the shared start)
            road = roads.get(r['road'])
            if road is None:
                continue
            if r.get('lap'):
                a = b = _Gate(road, r.get('at', 0.0))
                length = road.length
            else:
                end = r['to'] if r['to'] > 0 else road.length + r['to']
                a, b = _Gate(road, r['from']), _Gate(road, end)
                length = end - r['from']
            self._runs.append(dict(r, a=a, b=b, length=length))
        self.run = self.zone = None

    @property
    def runs(self):
        """The timed runs today: the whole HILL CLIMB (OLD_CLIMB) only on a day of before SPLIT_FROM whose SCHOOL DAILY it
        is."""
        old = daily_stage(today())['run']
        return [r for r in getattr(self, '_runs', []) if not r.get('old') or r['id'] == old]

    @runs.setter
    def runs(self, v):
        self._runs = list(v)

    # ---- what is kept: the day's progress and my bests
    def _path(self):
        return os.path.join(settings.DIR, FILE)

    def _load(self):
        try:
            with open(self._path(), encoding='utf-8') as f:
                d = json.load(f)
            return d if isinstance(d, dict) else {}
        except (OSError, ValueError):
            return {}

    def _save(self):
        try:
            os.makedirs(settings.DIR, exist_ok=True)
            with open(self._path() + '.tmp', 'w', encoding='utf-8') as f:
                json.dump(self.data, f)
            os.replace(self._path() + '.tmp', self._path())
        except OSError:
            pass

    def day(self, when=None):
        """Today's progress: {'date', 'speed', 'distance', 'drift', 'trap', 'lap', 'climb', 'visit': [...], 'air',
        'driftzone', 'catmouse', 'done': [task ids]}, a new one each day."""
        d = today(when)                   # (when: the wall clock's seconds; None: now. Never the monotonic one)
        p = self.data.get('day')
        if not isinstance(p, dict) or p.get('date') != d:
            p = self.data['day'] = {'date': d, 'speed': 0, 'distance': 0.0, 'drift': 0.0, 'trap': 0, 'lap': 0,
                                    'climb': 0, 'visit': [], 'air': 0.0, 'driftzone': 0, 'catmouse': 0, 'done': []}
        return p

    def tasks(self):
        """The day's tasks with how far: [{'id', 'words', 'done', 'have', 'need'}]."""
        p = self.day()
        out = []
        for t in daily_tasks(p['date']):
            have = len(p['visit']) if t['kind'] == 'visit' else p.get(t['kind'], 0)
            out.append(dict(t, have=have, done=t['id'] in p['done']))
        return out

    def best(self, board):
        return (self.data.get('best') or {}).get(board)

    # ---- every frame
    def feed(self, f, now=None):
        """A telemetry frame (App._tick, 20 a second): judged when driving freely in the school."""
        from . import school
        now = time.monotonic() if now is None else now
        w = getattr(self.app, 'watch', None)

        free = (f is not None and school.is_track(getattr(f, 'track', None)) and not (w is not None and w.on)
                and school.room(self.app) == school.ROAM and not school.menu_open(self.app))
        self.on = bool(free)
        if not free:
            self.prev, self.run, self.zone, self.air_since, self.drift_since = None, None, None, None, None
            return
        if not self.roads and now - self._map_at > 60:
            self._map_at = now                 # (the school put in since the app started: its map read now)
            self.set_map(*load_map(school.of(self.app).game()))
        t = getattr(f, 't', now) or now
        cur = (t, f.x, f.z, f.speed)
        prev, self.prev = self.prev, cur
        p = self.day()
        if prev is None:
            self.run = self.zone = None            # (where the car was is not known: nothing goes on across it)
            return
        dt = max(0.0, t - prev[0])
        dist = math.hypot(f.x - prev[1], f.z - prev[2])
        if dist > JUMP_M or dt > 1.0:          # (a respawn, the school's teleport, a pause: nothing across it counts)
            self.run, self.zone, self.air_since, self.drift_since = None, None, None, None
            return
        a, b = (prev[1], prev[2]), (f.x, f.z)
        p['distance'] += dist / 1000.0
        if f.speed > p['speed']:
            p['speed'] = int(f.speed)
        # drifting: the car's heading off its path
        sideways = f.speed >= DRIFT_KMH and dist > 0.05 and slip_deg(getattr(f, 'heading', 0.0), b[0] - a[0], b[1] - a[1]) >= DRIFT_DEG
        if sideways:
            p['drift'] += dt
        # in the air
        if getattr(f, 'airborne', False):
            if self.air_since is None:
                self.air_since = t
        elif self.air_since is not None:
            ms = int((t - self.air_since) * 1000)
            self.air_since = None
            if ms >= 500:
                p['air'] = max(p['air'], ms / 1000.0)
                self._result(AIR['id'], ms, now)
        # the plazas
        for key, _name in PLAZAS:
            sp = self.spawns.get(key)
            if sp and key not in p['visit'] and math.hypot(f.x - sp[0], f.z - sp[1]) < VISIT_M:
                p['visit'].append(key)
        # speed traps
        for tr in self.traps:
            d, _f = tr['gate'].crossed(a, b)
            if d:
                kmh = int(max(prev[3], f.speed))
                p['trap'] = max(p['trap'], kmh)
                self._result(tr['id'], kmh, now)
        self._drift_zone(a, b, f, dt, dist, sideways, now)
        self._timed(a, b, prev, cur, f, now)
        self._check_tasks(now)

    def _drift_zone(self, a, b, f, dt, dist, sideways, now):
        z = self.zone
        if z is None:
            for d in self.drifts:
                way, _f = d['a'].crossed(a, b)
                if way > 0:
                    self.zone = {'def': d, 'pts': 0.0, 'hint': None}
                    return
            return
        d = z['def']
        road = self.roads[d['road']]
        s, off, z['hint'] = road.nearest(f.x, f.z, z['hint'])
        if off > OFF_ROAD_M:
            self.zone = None
            self._say(_('DRIFT ZONE'), _('%s: off the road') % d['name'], False, now)
            return
        if sideways:
            z['pts'] += dist * f.speed / 10.0
        way, _f = d['b'].crossed(a, b)
        if way > 0:
            self.zone = None
            pts = int(z['pts'])
            p = self.day()
            p['driftzone'] = max(p['driftzone'], pts)
            self._result(d['id'], pts, now)
        elif d['a'].crossed(a, b)[0] < 0:
            self.zone = None                   # (back out the way it came)

    def _timed(self, a, b, prev, cur, f, now):
        r = self.run
        if r is None:
            for d in self.runs:
                way, frac = d['a'].crossed(a, b)
                if way > 0:
                    self.run = {'def': d, 't0': prev[0] + (cur[0] - prev[0]) * frac, 'quarters': set(), 'hint': None,
                                'off_since': None, 'still_since': None}
                    return
            return
        d = r['def']
        road = self.roads[d['road']]
        s, off, r['hint'] = road.nearest(f.x, f.z, r['hint'])
        t = cur[0]
        if off > OFF_ROAD_M:
            if r['off_since'] is None:
                r['off_since'] = t
            if t - r['off_since'] > OFF_ROAD_S:
                self.run = None
                self._say(d['name'], _('Off the road: run over'), False, now)
                return
        else:
            r['off_since'] = None
        if f.speed < 3:
            if r['still_since'] is None:
                r['still_since'] = t
            if t - r['still_since'] > STILL_S:
                self.run = None
                return
        else:
            r['still_since'] = None
        start = d['a'].s
        rel = (s - start) % road.length if road.loop else s - start
        q = int(4 * rel / max(1.0, d['length']))
        if 1 <= q <= 3 and (q - 1 in r['quarters'] or q == 1):
            r['quarters'].add(q)
        way, frac = d['b'].crossed(a, b)
        if way > 0 and {1, 2, 3} <= r['quarters']:
            ms = int(((prev[0] + (cur[0] - prev[0]) * frac) - r['t0']) * 1000)
            self.run = None
            p = self.day()
            p['lap' if d.get('lap') else 'climb'] = 1
            if not self._daily(d, ms, now):
                self._result(d['id'], ms, now)
            if d.get('lap'):                     # (a flying lap: the next one starts here)
                self.run = {'def': d, 't0': prev[0] + (cur[0] - prev[0]) * frac, 'quarters': set(), 'hint': r['hint'],
                            'off_since': None, 'still_since': None}

    # ---- results
    def _say(self, words, sub, good, now, board=None, n_stars=None):
        """A result to show: after the one on screen (a lap and the daily task it did, in the same frame: both seen)."""
        e = {'words': words, 'sub': sub, 'good': good, 'at': now, 'board': board, 'stars': n_stars}
        cur = self.event
        if cur is not None and now - cur['at'] < 1.5:
            self.queue.append(e)
        else:
            self.event = e

    def _result(self, board, value, now):
        """A result: my own best kept, its stars; no board of everyone's (only SCHOOL DAILY has one)."""
        kind, name = BOARDS[board]
        best = self.best(board)
        new = better(kind, value, best)
        if new:
            self.data.setdefault('best', {})[board] = value
        sub = fmt(kind, value) + ('  ·  ' + _('NEW BEST') if new and best is not None else
                                  '  ·  ' + _('BEST %s') % fmt(kind, best) if best is not None else '')
        self._say(name, sub, new, now, board=board, n_stars=stars(board, value))
        self._save()

    def daily(self, when=None):
        """Today's SCHOOL DAILY (daily_stage) with my best of the day: + 'mine' (ms or None)."""
        ds = daily_stage(today(when))
        mine = self.data.get('daily') if isinstance(self.data.get('daily'), dict) else {}
        return dict(ds, mine=mine.get('ms') if mine.get('day') == ds['day'] else None)

    def _daily(self, run, ms, now):
        """A timed run just done: today's SCHOOL DAILY's? In today's car its time goes on the day's board (my best of
        the day sent). -> True when it was today's run (its banner is the daily's), False for any other."""
        ds = self.daily()
        if run['id'] != ds['run']:
            return False
        best = self.best(run['id'])
        if better('ms', ms, best):
            self.data.setdefault('best', {})[run['id']] = ms       # (the run's own best, as any)
        car = getattr(getattr(self.app, 'last_frame', None), 'car', '') or ''
        if not car_is(car, ds['car']):
            self._say(_('SCHOOL DAILY'), fmt_ms(ms) + '  ·  ' + _("not in today's car: %s") % ds['car_name'], False, now,
                      board='daily')
            self._save()
            return True
        from . import school
        weather, clock = school.conditions(self.app)
        if ds['weather'] is not None and (weather != ds['weather'] or clock != ds['time']):
            # (another weather or time of day than the day's, or none set on the school's WEATHER & TIME page)
            self._say(_('SCHOOL DAILY'), fmt_ms(ms) + '  ·  ' + _("not in today's weather and time: %s") % ds['when'],
                      False, now, board='daily')
            self._save()
            return True
        new = ds['mine'] is None or ms < ds['mine']
        if new:
            self.data['daily'] = {'day': ds['day'], 'ms': ms}
        sub = fmt_ms(ms) + ('  ·  ' + _('NEW BEST') if new and ds['mine'] is not None else
                            '  ·  ' + _('BEST %s') % fmt_ms(ds['mine']) if ds['mine'] is not None else '')
        self._say(_('SCHOOL DAILY'), sub, new, now, board='daily')
        self._save()
        self._send_daily(ds, ms, first=ds['mine'] is None, weather=weather, clock=clock)
        return True

    def _send_daily(self, ds, ms, first, weather=None, clock=None):
        """The lap to the day's board (every one: the server keeps the best), then what became of it said, with my
        place (the user, 17 Dec 2026: "there should be a notification that daily has been submitted/updated and
        current position"): SUBMITTED / UPDATED / NOT FASTER · P2 OF 5; or why it did not go."""
        api = getattr(self.app, 'api', None)
        if api is None or not hasattr(api, 'roam_score'):
            return
        if not self.app.s.get('token'):
            self._say(_('SCHOOL DAILY'), _('Not on the board: sign in to ACR Daily first'), False, time.monotonic(),
                      board='daily')
            return
        car = getattr(getattr(self.app, 'last_frame', None), 'car', '') or ''

        def go():
            try:
                # (the weather and time of day it was driven in, the school's log's: on the board beside it)
                r = api.roam_score(ds['board'], ms, car, weather=weather, tod=clock) or {}
            except Exception:
                self._say(_('SCHOOL DAILY'), _('Not on the board: no connection'), False, time.monotonic(), board='daily')
                return
            self._boards_at = -1e9                       # (the page's board asked again: mine on it)
            place = _('P%d OF %d') % (r['rank'], r['of']) if r.get('rank') and r.get('of') else ''
            if r.get('paid'):
                place = (place + '  ·  ' if place else '') + _('+%d CREDITS') % r['paid']
                self._credits_changed()
            if r.get('best'):
                words = _('SUBMITTED') if first else _('UPDATED')
            else:
                words = _('NOT FASTER')
                if r.get('mine'):
                    place = (_('still %s') % place if place else '') + '  ·  ' + _('BEST %s') % fmt_ms(r['mine'])
            self._say(_('SCHOOL DAILY') + '  ·  ' + words, place.strip(' ·'), bool(r.get('best')), time.monotonic(),
                      board='daily')
        threading.Thread(target=go, daemon=True, name='roam-daily').start()
    def _check_tasks(self, now):
        """A task done: a note at the right a moment (toasts; the user, 17 Dec 2026: "If a daily task is done, show a
        notification on the right saying it's done"), no list on screen."""
        p = self.day()
        for t in self.tasks():
            if not t['done'] and t['have'] >= t['need']:
                p['done'].append(t['id'])
                toast = {'words': t['words'], 'at': now}
                self.toasts.append(toast)
                self._save()
                self._send_task(p['date'], t['id'], toast)

    def _send_task(self, day, task, toast):
        """A task done to the server: its +20 credits (TASK_CREDITS, once); the note at the right says so when paid."""
        api = getattr(self.app, 'api', None)
        if api is None or not hasattr(api, 'roam_task') or not self.app.s.get('token'):
            return

        def go():
            try:
                r = api.roam_task(day, task) or {}
            except Exception:
                return
            if r.get('paid'):
                toast['paid'] = r['paid']
                self._credits_changed()
        threading.Thread(target=go, daemon=True, name='roam-task').start()

    def _credits_changed(self):
        fn = getattr(self.app, 'refresh_credits', None)
        if fn is not None:
            try:
                ui = getattr(self.app, 'root', None)
                ui.after(0, fn) if ui is not None else fn()
            except Exception:
                pass

    def toasts_now(self, now=None):
        """The tasks done in the last EVENT_S: [{'words', 'at'}]."""
        now = time.monotonic() if now is None else now
        self.toasts = [x for x in self.toasts if now - x['at'] < EVENT_S]
        return list(self.toasts)

    def catmouse_played(self, now=None):
        self.day()['catmouse'] = 1
        self._check_tasks(time.monotonic() if now is None else now)

    # ---- the server's boards
    def _send(self, board, value):
        api = getattr(self.app, 'api', None)
        if api is None or not self.app.s.get('token') or not hasattr(api, 'roam_score'):
            return
        car = getattr(getattr(self.app, 'last_frame', None), 'car', '') or ''

        def go():
            try:
                api.roam_score(board, value, car)
                self._boards_at = -1e9            # (asked again: mine on it)
            except Exception:
                pass
        threading.Thread(target=go, daemon=True, name='roam-score').start()

    def refresh_boards(self, now=None, every=30.0):
        now = time.monotonic() if now is None else now
        api = getattr(self.app, 'api', None)
        if self._sending or api is None or not hasattr(api, 'roam_boards') or now - self._boards_at < every:
            return
        self._boards_at, self._sending = now, True

        def go():
            try:
                d = api.roam_boards()
                self.boards = d.get('boards') if isinstance(d, dict) else None
            except Exception:
                pass
            finally:
                self._sending = False
        threading.Thread(target=go, daemon=True, name='roam-boards').start()

    # ---- for the overlay
    def now_line(self, now=None):
        """What is going on: (title, words) of a run / zone going, or None."""
        now = time.monotonic() if now is None else now
        r = self.run
        if r is not None:
            ms = int((self.prev[0] - r['t0']) * 1000) if self.prev else 0
            best = self.best(r['def']['id'])
            return r['def']['name'], fmt_ms(max(0, ms)) + ('   ' + _('BEST %s') % fmt_ms(best) if best else '')
        z = self.zone
        if z is not None:
            return z['def']['name'], _('%d pts') % int(z['pts'])
        return None

    def recent(self, now=None):
        """The result on screen now (each EVENT_S, the next waiting one after it), or None."""
        now = time.monotonic() if now is None else now
        e = self.event
        if e is not None and now - e['at'] >= EVENT_S and self.queue:
            e = self.event = dict(self.queue.pop(0), at=now)
        return e if e is not None and now - e['at'] < EVENT_S else None

    def nearest_start(self, x, z):
        """The nearest activity start within 400 m: (name, metres, (x, z), its board id) or None."""
        best = None
        for d in [dict(t, g=t['gate']) for t in self.traps] + [dict(d, g=d['a']) for d in self.drifts] + \
                 [dict(r, g=r['a']) for r in self.runs]:
            m = math.hypot(d['g'].x - x, d['g'].z - z)
            if m < 400 and (best is None or m < best[1]):
                best = (d['name'], m, (d['g'].x, d['g'].z), d['id'])
        return best


def way_word(heading, x, z, to):
    """Where `to` is from the car: AHEAD / AHEAD LEFT / LEFT / BEHIND ..."""
    fx, fz = -math.sin(heading), math.cos(heading)       # (telemetry.py: forward; left = (cos h, sin h) = (fz, -fx))
    dx, dz = to[0] - x, to[1] - z
    ang = math.degrees(math.atan2(dx * fz - dz * fx, fx * dx + fz * dz))   # (+: to the left)
    a = abs(ang)
    if a < 30:
        return _('AHEAD')
    if a > 150:
        return _('BEHIND')
    side = _('LEFT') if ang > 0 else _('RIGHT')
    return (_('AHEAD %s') % side) if a < 75 else side
