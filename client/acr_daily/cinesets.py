"""DON'T STOP's sets: every scene of the story, played in the game's own engine (the mod's cine.lua) behind the STORY page. A
set is built of the game's own pieces and people; here is where everything stands, who does what, how it is lit and what the
camera does.

A place of the script (storyscript.pic) is the set of that name. What is said picks the shot: whoever speaks, else the set's
next wide one; cut() picks one by its name, cue() has people and cars do something. Where a set can't be built, the page
shows its photograph (story/pics/<name>.jpg, taken in the game: tools/story/stills.py).

Metres from the set's middle: x away from the camera's usual place, y to its right, z up; yaw 0 looks along x, 90 along y.
"""
import math

from .storybots import SIGNED_93

CROWD, MARSHAL = 'Characters/Crowd/Animation/', 'Characters/Common/Marshal/Animation/'
SHARED, CC = 'Characters/Common/Shared/', 'Characters/Common/Marshal/CC/'
PARK, CARS, RALLY_ = 'Props/ServicePark/', 'Props/NonDrivableVehicles/', 'Props/RallyProps/'
TREES, NATURE, DRESS = 'Foliage/Trees/', 'Props/Nature/', 'Props/Dressing/'
MONTE, MONTE_P, ALS = 'Props/MonteCarloBuildings/', 'Props/MonteCarloProps/', 'Props/AlsaceProps/'
LAMPED = CARS + 'Blueprints/BC_%s.BC_%s_C'                   # (the game's parked cars as it parks them)
# what the ground is made of
SNOW = NATURE + 'SnowPiles/MI_SmoothTiledSnow'
COBBLES = MONTE + 'MonBolCity/MI_BolleneTownAsphalt'
TARMAC = 'Environments/MonteCarloShared/MonteCarloServicePark/MI_MonteCarloSP_Asphalt'
GRAVEL = 'Environments/WalesS4HafrenSouth/GravelMaterial/MI_WalesS4HafrenSouthGravelRoad1'
DUST = 'Environments/GreeceS4Loutraki/GravelMaterial/MI_LoutrakiGravel1'
MUD = 'Props/Misc/PileOfClay/MI_PileOfClay'
PLANKS = 'Props/LivignoBuildings/ItaLivDrivingSchool/MI_ItaLivDrivingSchoolWood01_A'
PAVING = 'Environments/MonteCarloS2Sisteron/TileableMaterials/MI_SisteronPavement01'
CONCRETE = 'Environments/AlsaceS2Munster/TileableMaterials/MI_DampMoldyConcreteUgfldhalw'
PLASTER = 'Props/GreeceBuildings/GreLouBldResidentialA/MI_GreLouBldResidentialAPlaster01'
WATER = 'Environments/RallyShared/Materials/M_Water'
TURN = -90.0                    # the game's people look along their y: turned by this, a yaw is the way they face

_T = MARSHAL + 'Standing/Talking/AS_Marshal_Talking_'
# Folded arms, only ever behind the board (hands.lua): these bodies aren't those the movement was made for, and the hands stop
# short of them, held flat before the chest. HandsPocket's AS_Idle_01 folds them as well, some seconds in
FOLDED = CROWD + 'Standing/Idle/AS_ArmCrossed_'
ACT = {'talk1': CROWD + 'Talk/AS_Crowd_Tent_Talk_A', 'talk2': CROWD + 'Talk/AS_Crowd_Tent_Talk_D', 'talk3': CROWD + 'Talk/AS_Crowd_Tent_Talk_F',
       'talk4': _T + 'A1', 'talk5': _T + 'B1', 'talk6': _T + 'C1', 'listen': CROWD + 'Talk/AS_Crowd_Tent_Talk_B', 'listen2': _T + 'A2', 'listen3': _T + 'B2',
       'pockets': CROWD + 'HandsPocket/01/Idle/AS_Idle_03', 'phone': CROWD + 'Phone/Idle/AS_Idle_01', 'smoke': CROWD + 'Smoke/Idle/AS_Idle_01',
       'walk': CROWD + 'Locomotion/AS_Walk_01_BS', 'walkpocket': CROWD + 'Locomotion/AS_Walk_01_Pocket', 'run': CROWD + 'Locomotion/AS_Run_01',
       'stand': SHARED + 'Animation/AS_idle_standing_male_A', 'look': MARSHAL + 'Standing/Idle/AS_Marshall_Idle_LookAround', 'notes': MARSHAL + 'Notepad/Idle/AS_Marshal_Idle_01',
       'wave1': CROWD + 'Standing/Cheering/AS_Cheer_oneHand_01', 'wave2': CROWD + 'Standing/Cheering/AS_Cheer_oneHand_03', 'cheer': CROWD + 'CameraA/Cheering/AS_Cheering_01',
       'clap': CROWD + 'Standing/Cheering/AS_Clapping_02', 'hold': FOLDED + '01', 'flinch': CROWD + 'Crash/AS_React_Medium_01', 'shock': CROWD + 'Crash/AS_React_Heavy_02',
       'sit': CROWD + 'Sitting_Chair/Idle/AS_Idle_02', 'sit2': CROWD + 'Sitting_Chair/Idle/AS_Idle_04', 'sit3': MARSHAL + 'Sitting_Chair/Idle/AS_Marshall_Idle_02',
       'desk': MARSHAL + 'Sitting/Action/AS_Marshal_StartSequence_Sit_lookDoc_Loop', 'floor': CROWD + 'Sitting/Idle/AS_Crowd_Sitting_Floor_02', 'floor2': CROWD + 'Sitting/Idle/AS_Crowd_Sitting_Floor_04',
       'kneel': MARSHAL + 'Camera/LookAt/AS_Marshal_Kneeling_LookAt_Idle_Middle', 'kneel2': MARSHAL + 'Camera/LookAt/AS_Marshal_Kneeling_LookAt_Idle_Middle_02', 'rock': MARSHAL + 'Sitting_Rock/Idle/AS_Marshall_Idle_01', 'radio': MARSHAL + 'Radio/Actions/AS_Marshal_Radio_Talk'}

WAVES, KNOCKS = [.95, 2.3], [3.2, 4.7]                     # (the raised part of 'wave1' and of 'cheer', s)

# who wears what: a body, a head, its hair; the crews' suits have their hands and shoes apart
_SUIT, HIRES, STEW = SHARED + 'Suit/SK_Suit_', 'Characters/Crowd_HiRes/Clothes/SK_CrowdHiRes_', 'Characters/Common/Marshal/Clothes/SK_Marshal'
_ENDS = (SHARED + 'Gloves/SK_Hands_MH', SHARED + 'Shoes/SK_Shoes_MH')
_DAN = ('Characters/Common/Cooper/SK_Cooper', CC + 'SK_Marshal_Hair_004')
_GAR = ('Characters/Common/Ettore/SK_Ettore',)


def _head(i, hat=False):
    return CC + 'SK_Marshal_Head_%03d' % i, CC + 'SK_Marshal_Hair%s_%03d' % ('Hat' if hat else '', i)


LOOKS = {
    'dan': (_SUIT + 'Driver_Male',) + _DAN + _ENDS, 'dan_c': (HIRES + 'SpringMale_01',) + _DAN, 'dan_s': (HIRES + 'SummerMale_02',) + _DAN,
    'gareth': (_SUIT + 'CoDriver_Male',) + _GAR + _ENDS, 'gareth_c': (HIRES + 'WinterMale_02',) + _GAR, 'gareth_s': (HIRES + 'SummerMale_01',) + _GAR,
    'signe': (HIRES + 'WinterFemale_01',) + _head(1), 'signe_s': (HIRES + 'SpringFemale_01',) + _head(1),
    'ava': (HIRES + 'WinterFemale_01',) + _head(11), 'ava_s': (HIRES + 'SummerFemale_01',) + _head(11),
    'mikko': (_SUIT + 'Driver_Male',) + _head(12) + _ENDS, 'mikko_c': (HIRES + 'SpringMale_02',) + _head(12),
    'lasse': (HIRES + 'WinterMale_03',) + _head(8, True) + (CC + 'SK_Hat',), 'roland': (HIRES + 'SummerMale_02',) + _head(4),
    'helen': (STEW + 'Female_winter',) + _head(3), 'helen_c': (HIRES + 'SpringFemale_01',) + _head(3), 'vaughan': (HIRES + 'SpringFemale_01',) + _head(7),
    'amory': (HIRES + 'SummerMale_02', CC + 'SK_Marshal_Head_015', CC + 'SK_Marshal_Hair_004'), 'nurse': (HIRES + 'SpringFemale_01',) + _head(5),
    'alastair': (_SUIT + 'Driver_Male',) + _head(6) + _ENDS, 'ron': (_SUIT + 'CoDriver_Male',) + _head(14) + _ENDS,
    'gareth93': (HIRES + 'SpringMale_01',) + _head(10), 'brandt93': (HIRES + 'SpringMale_01',) + _head(4), 'amory93': (HIRES + 'SpringMale_03',) + _head(15),
    'helen93': (HIRES + 'SpringFemale_01',) + _head(3),
    'mechanic': (HIRES + 'WinterMale_02',) + _head(6), 'chief': (HIRES + 'WinterMale_03',) + _head(13), 'medic': (STEW + 'Male_Winter',) + _head(2),
}
for _i in range(16):                                         # (whoever else is about: faces nobody of the story has)
    LOOKS['x%d' % _i] = (HIRES + 'WinterFemale_01',) + _head(5 if _i // 2 % 2 else 9) if _i in (1, 3, 5, 7, 9, 11) else (HIRES + 'WinterMale_0%d' % (2 + _i // 2 % 2),) + _head((2, 10, 13, 0)[_i // 2 % 4])
COLS = {'dan_c': ['2B2F38', '1A1C21'], 'dan_s': ['5C6B7A', '2A2C33'], 'gareth_c': ['3C4A3A', '24221F'], 'gareth_s': ['B9482E', '8C7B5C'], 'signe': ['24406B', '15181E'],
        'signe_s': ['3E5F8F', '1E222B'], 'ava': ['8E1B22', '141416'], 'ava_s': ['A32A30', 'D8D2C4'], 'mikko_c': ['6E7480', '2B2E36'], 'lasse': ['8A5A22', '2A2622'], 'roland': ['E6E2D8', '26272B'],
        'helen': None, 'helen_c': ['4A3B52', '22222A'], 'vaughan': ['55504A', '1D1E22'], 'amory': ['D9CDB2', '8B7F68'], 'nurse': ['4E8C8A', '2A4A55'],
        'gareth93': ['31507A', '1D2027'], 'brandt93': ['1E1F24', '141519'], 'amory93': ['5A5148', '2B2925'], 'helen93': ['7A4452', '23222A'],
        'mechanic': ['3A3E45', '1C1D20'], 'chief': ['5A1518', '1C1D20'], 'medic': None}
# (the older ones have gone grey)
HAIR = {'dan': '21160E', 'dan_c': '21160E', 'dan_s': '21160E', 'lasse': 'D2CEC6', 'roland': 'C9C5BC', 'amory': 'ECE9E2', 'helen': 'A8A29A', 'helen_c': 'A8A29A'}
_WEAR = (('2B3140', '1B1D22'), ('3A2F28', '23252A'), ('4A1F22', '1D1E22'), ('2F3B30', '24221F'), ('55565A', '1E2026'), ('26282D', '303745'), ('6B5B3E', '22201D'))
for _i in range(16):
    COLS['x%d' % _i] = list(_WEAR[_i * 5 % len(_WEAR)])


# ---------------------------------------------------------------------- the pieces of a set
def part(m, x, y, z=0.0, yaw=0.0, **o):
    return dict({'m': m, 'x': x, 'y': y, 'z': z, 'yaw': yaw}, **o)


def thing(folder, name, x, y, z=0.0, yaw=0.0, **o):
    """One of the game's props: <folder><name>/SM_<name>."""
    return part('%s%s/SM_%s' % (folder, name, name), x, y, z, yaw, **o)


def parked(kind, x, y, yaw=0.0, z=0.0):
    return part(LAMPED % (kind, kind), x, y, z, yaw)


def block(x, y, z, sx, sy, sz, col=None, **o):
    """A plain block, its middle at (x, y, z), sx by sy by sz metres."""
    return part('block', x, y, z, s=[sx, sy, sz], col=col, **o)


def words(x, y, z, yaw, text, size, col='08080C', **o):
    """Something written, lying face up (its top away from whoever looks along -yaw)."""
    return dict(part('text', x, y, z, yaw), pitch=90.0, text=text, size=size, col=col, **o)


def table_lamp(x, y, z, col='FFD9A0', shine=2.2):
    """A lamp with a drum shade, standing at z. (Its light: a lamp of the set's own, at z + 0.36.)"""
    return [part('tube', x, y, z + .012, s=[.15, .15, .024], col='2A2018'), part('tube', x, y, z + .14, s=[.022, .022, .26], col='7A5C34'),
            part('tube', x, y, z + .36, s=[.27, .27, .19], col=col, glow=shine, noshadow=True)]


def tube(x, y, z, d, h, col, **o):
    """A round thing standing at z: a bottle, a cup, a post."""
    return part('tube', x, y, z + h / 2, s=[d, d, h], col=col, **o)


def bottle(x, y, z, col='14261A'):
    return [tube(x, y, z, .074, .19, col), part('ball', x, y, z + .19, s=[.074, .074, .06], col=col), tube(x, y, z + .2, .028, .10, col), tube(x, y, z + .27, .031, .035, '5A1018'), tube(x, y, z + .05, .0755, .08, 'D9D0B8')]


def glass(x, y, z, col='5E0C18'):
    return [tube(x, y, z, .062, .005, 'A9B2B8'), tube(x, y, z, .009, .085, 'A9B2B8'), part('ball', x, y, z + .11, s=[.072, .072, .075], col=col)]


def helmet(x, y, z, yaw=0.0):
    """The crew's own helmet, set down at z."""
    return part(SHARED + 'Helmets/SK_Helmet_MH', x, y, z - 1.425, yaw)


def notes(x, y, z, yaw=0.0):
    """A co-driver's book of notes, lying at z."""
    return part(SHARED + 'Pacenotes/SK_Pacenotes', x, y, z + .012, yaw, roll=90.0)


def ring_box(x, y, z, yaw=0.0):
    """Open, a ring in it."""
    r = math.radians(yaw)
    return [block(x, y, z + .014, .052, .052, .028, '3A0A14', yaw=yaw), block(x, y, z + .0285, .042, .042, .002, '14060A', yaw=yaw), part('ball', x, y, z + .033, s=[.016, .016, .012], col='F2D48A', glow=1.2),
            block(x + .034 * math.cos(r), y + .034 * math.sin(r), z + .046, .012, .052, .040, '3A0A14', yaw=yaw, pitch=-18.0)]


def light_far(x, y, z, col='FFD9A0', glow=30.0, r=0.09):
    """A lamp a long way off: nothing it lights, only a bright spot (out of focus, a soft disc)."""
    return part('ball', x, y, z, s=[r, r, r], col=col, glow=glow, noshadow=True)


def lamp(x, y, z, cd, col='FFFFFF', r=14.0, **o):
    return dict({'k': 'point', 'x': x, 'y': y, 'z': z, 'cd': cd, 'col': col, 'r': r}, **o)


def spot(x, y, z, pitch, yaw, cd, col='FFFFFF', cone=38.0, r=24.0, **o):
    return dict(lamp(x, y, z, cd, col, r), k='spot', pitch=pitch, yaw=yaw, cone=cone, **o)


def aimed(frm, at, cd, col='FFFFFF', cone=38.0, r=30.0, **o):
    """A spot from a place at a place."""
    dx, dy, dz = at[0] - frm[0], at[1] - frm[1], at[2] - frm[2]
    return spot(frm[0], frm[1], frm[2], math.degrees(math.atan2(dz, math.hypot(dx, dy))), math.degrees(math.atan2(dy, dx)), cd, col, cone, r, **o)


def glow(cd=1.0, col='FFFFFF'):
    """The light of the sky round the set."""
    return {'k': 'sky', 'x': 0, 'y': 0, 'z': 3, 'cd': cd, 'col': col}


def shot(frm, look, fov=40.0, to=None, look2=None, s=0.0, **o):
    return dict({'from': list(frm), 'look': list(look), 'fov': fov, 'to': list(to or frm), 'look2': list(look2 or look), 's': s}, **o)


def mist(d=0.06, col='1B232D', e=1.0, h=0.12, start=1.0):
    """Fog all over the set, of a colour of its own; the lamps shine in it."""
    return {'k': 'mist', 'x': 0.0, 'y': 0.0, 'z': 0.0, 'd': d, 'h': h, 'col': col, 'e': e, 'from': start}


def ground(mat, size=44.0, tile=5.0, z=0.0, x=0.0, y=0.0, wide=None):
    """The ground, in tiles turned about so that they don't repeat; its top at z."""
    n, m = int(round(size / tile)), int(round((wide or size) / tile))
    return [part('block', x + (i + .5) * tile - n * tile / 2, y + (k + .5) * tile - m * tile / 2, z - 0.5, 90.0 * ((i * 7 + k * 3) % 4), s=[tile, tile, 1.0], mat=mat)
            for i in range(n) for k in range(m)]


def sky(col='0B1220', shine=1.0, size=110.0, high=46.0):
    """The far walls and lid round a set, giving their own faint light: the colour of its hour."""
    h, t = size / 2, 0.02                                    # (thin, and only just meeting: what glows is seen through)
    side = [(h, 0, t, size), (-h, 0, t, size), (0, h, size - t, t), (0, -h, size - t, t)]
    return [block(x, y, high / 2 - 6, sx, sy, high + 12, col, glow=shine, noshadow=True) for x, y, sx, sy in side] + [
        block(0, 0, high, size, size, t, col, glow=shine, noshadow=True)]


def dice(i, k=0):
    """A number 0..1, the same every time for the same i, k."""
    v = math.sin(i * 127.1 + k * 311.7 + 74.7) * 43758.5453
    return v - math.floor(v)


def forest(kinds, n=54, road=3.6, x0=-26.0, x1=44.0, deep=17.0, s0=0.8, s1=1.15, clear=()):
    """Trees either side of a road along x (road: its half width and verge). clear: places kept free, (x, y, metres)."""
    out = []
    for i in range(n * 3):
        if len(out) >= n:
            break
        x, side = x0 + (x1 - x0) * dice(i, 1), 1 if i % 2 else -1
        y = side * (road + 1.6 + (deep - 1.6) * dice(i, 2) ** 1.35)
        if any(math.hypot(x - a, y - b) < r for a, b, r in clear):
            continue
        k = s0 + (s1 - s0) * dice(i, 3)
        out.append(part(TREES + kinds[i % len(kinds)], round(x, 2), round(y, 2), -0.1, round(360 * dice(i, 4)), s=[k, k, k]))
    return out


SWEDISH = ['SpruceSweden/SM_SpruceSweden01', 'SpruceSweden/SM_SpruceSweden02', 'SpruceSweden/SM_SpruceSweden04', 'BlackpineSweden/SM_BlackpineSweden01']
WELSH = ['SpruceWales/SM_SpruceWales01', 'SpruceWales/SM_SpruceWales02', 'SpruceWales/SM_SpruceWales03', 'Spruce/SM_Spruce01']


# ---------------------------------------------------------------------- putting one together
class Set:
    """A set being put together: put() people, talk() has two of them speak to each other, wide() and named() are its shots,
    move() is what a cue does."""

    def __init__(self, parts=(), lamps=(), fog=(), ev=-2.1, cars=(), falls=None):
        self.d = {'parts': list(parts), 'people': [], 'cars': list(cars), 'lamps': list(lamps), 'fog': list(fog), 'falls': falls, 'ev': ev, 'wides': [], 'by': {}, 'named': {},
                  'moves': {}}
        self.at = {}

    def add(self, *parts):
        self.d['parts'] += parts
        return self

    def put(self, who, x, y, faces, act='stand', look=None, z=0.0, at=None, **o):
        """Somebody at (x, y), looking at somebody else already there (their name), at a place, or a yaw."""
        self.at[who] = (x, y, z)
        yaw = self.towards((x, y), faces)
        look = look or who
        same = sum(q['anim'] == ACT[act] for q in self.d['people'])      # (two of them at the same: not together)
        if act == 'hold':
            o['board'] = True
        self.d['people'].append(dict({'id': who, 'wear': list(LOOKS[look]), 'cols': COLS.get(look), 'hair': HAIR.get(look), 'x': x, 'y': y, 'z': z, 'yaw': yaw + TURN, 'anim': ACT[act],
                                      'at': 0.9 * len(self.d['people']) + 4.3 * same if at is None else at}, **o))
        return self

    def towards(self, a, to):
        if isinstance(to, str):
            to = self.at[to]
        if isinstance(to, (tuple, list)):
            return math.degrees(math.atan2(to[1] - a[1], to[0] - a[0]))
        return to

    def turn(self, who, to):
        p = next(x for x in self.d['people'] if x['id'] == who)
        p['yaw'] = self.towards(self.at[who], to) + TURN
        return self

    def face(self, who, to, side=1, dist=1.9, up=1.6, fov=29.0, eye=22.0, ang=24.0, head=1.49, push=0.12, s=8.0, **o):
        """The shot of somebody speaking to somebody (or to a place): from a little beside whoever listens."""
        x, y, z = self.at[who]
        r = math.radians(self.towards((x, y), to) + side * ang)
        far, near = (x + dist * math.cos(r), y + dist * math.sin(r), z + up), (x + (dist - push) * math.cos(r), y + (dist - push) * math.sin(r), z + up)
        return shot(far, (x, y, z + head), fov, to=near, s=s, focus=dist - push / 2, eye=eye, **o)

    def talk(self, a, b, side=1, **o):
        """Two people speaking: each seen from the same side of the line between them, close, or past the other's shoulder."""
        over = dict(o, dist=2.55, ang=16.5, fov=27.0, s=9.0)
        self.d['by'][a] = [self.face(a, b, side, **o), self.face(a, b, side, **over)]
        self.d['by'][b] = [self.face(b, a, -side, **over), self.face(b, a, -side, **o)]
        return self

    def speaks(self, who, to, side=1, **o):
        self.d['by'][who] = self.face(who, to, side, **o)
        return self

    def wide(self, *shots):
        self.d['wides'] += shots
        return self

    def named(self, name, s):
        self.d['named'][name] = s
        return self

    def move(self, name, *steps):
        """steps: {who / car, act, span, go: (x, y, seconds), faces, then, to: (x, y, z), gone; shot, by, wides}"""
        self.d['moves'][name] = list(steps)
        return self


SETS = {}


def a_set(f):
    SETS[f.__name__.lstrip('_')] = f
    return f


# ---------------------------------------------------------------------- the rally cars
# Where the game hangs each panel, window and wheel (its collider skin's and suspension's bones, read in the game), cm:
# the car's own x to its left, y ahead, z up.
RALLY = {
    'fabia': {'dir': 'Vehicles/Rally2/SkodaFabiaRS/', 'crew': 'Characters/Cars/SkodaFabia/', 'act': 'SkodaFabia',
              'at': {'Boot': (0, -136, 138), 'BumperF': (-50, 197, 41), 'BumperR': (-25, -203, 39), 'DoorFL': (83, 77, 63), 'DoorFR': (-83, 77, 63),
                     'DoorRL': (83, -29, 66), 'DoorRR': (-83, -29, 66), 'FenderFL': (91, 108, 80), 'FenderFR': (-91, 108, 80), 'Hood': (0, 90, 96),
                     'LightsFL': (62, 174, 72), 'LightsFR': (-62, 174, 72), 'LightsRL': (68, -178, 89), 'LightsRR': (-68, -178, 89),
                     'MirrorL': (84, 59, 102), 'MirrorR': (-84, 59, 102)},
              'wheels': ((80, 124, 32), (-80, 124, 32), (80, -133, 32), (-80, -133, 32)), 'glass': 'SK_', 'rim': 'OZRim05', 'tire': 'MichelinT01'},
    'impreza': {'dir': 'Vehicles/GroupA/SubaruImprezaS3/', 'crew': 'Characters/Cars/SubaruImprezaS3/', 'act': 'SubaruImprezaS3',
                'at': {'Boot': (0, -141, 100), 'BumperF': (-47, 213, 41), 'BumperR': (-28, -221, 53), 'DoorFL': (79, 77, 73), 'DoorFR': (-79, 77, 73),
                       'DoorRL': (80, -27, 73), 'DoorRR': (-80, -27, 73), 'FenderFL': (80, 109, 75), 'FenderFR': (-80, 109, 75), 'Hood': (0, 93, 86),
                       'LightsFL01': (53, 196, 60), 'LightsFL02': (73, 189, 61), 'LightsFR01': (-53, 196, 60), 'LightsFR02': (-73, 189, 61),
                       'LightsRL': (58, -202, 73), 'LightsRR': (-58, -202, 73), 'MirrorL': (77, 58, 95), 'MirrorR': (-77, 58, 95),
                       'BumperFAuxLightsFL': (54, 210, 38), 'BumperFAuxLightsFR': (-54, 210, 38)},
                'wheels': ((73, 127, 32), (-73, 127, 32), (73, -126, 32), (-73, -126, 32)), 'glass': 'SM_', 'rim': 'SpeedlineRim02', 'tire': 'MichelinT01'},
    'peugeot': {'dir': 'Vehicles/Rally4/Peugeot208/', 'crew': 'Characters/Cars/Peugeot208_Rally4/', 'act': 'Peugeot208Rally4',
                'at': {'Boot': (0, -131, 140), 'BumperF': (-51, 194, 48), 'BumperR': (-27, -204, 45), 'DoorFL': (79, 75, 86), 'DoorFR': (-79, 75, 86),
                       'DoorRL': (80, -32, 91), 'DoorRR': (-80, -32, 91), 'FenderFL': (83, 104, 86), 'FenderFR': (-83, 104, 86), 'Hood': (0, 91, 99),
                       'LightsFL': (63, 165, 76), 'LightsFR': (-63, 165, 76), 'LightsRL': (62, -173, 99), 'LightsRR': (-62, -173, 99),
                       'MirrorL': (86, 51, 106), 'MirrorR': (-86, 51, 106), 'AuxLights': (0, 200, 87)},
                'wheels': ((76, 118, 31), (-76, 118, 31), (75, -137, 31), (-75, -137, 31)), 'glass': 'SK_', 'rim': 'SpeedlineRim05', 'tire': 'MichelinT01'},
}


def rally(car, cid, x, y, faces, z=0.0, without=(), crew=(), beams=0.0, tails=0.0, **o):
    """A whole rally car. without: what is off it ('DoorFL', 'Hood', 'wheels', 'glass', 0..3: a wheel). crew: ('dan', 'gareth'),
    the driver and the co-driver, sat in it. beams / tails: its headlamps / tail lamps, candelas."""
    c, d = RALLY[car], RALLY[car]['dir']
    cm = lambda p: {'x': p[0] / 100.0, 'y': p[1] / 100.0, 'z': p[2] / 100.0}        # noqa: E731
    pieces = [{'m': d + 'Deformable/SK_Body'}, {'m': d + 'Animated/SK_Interior'}, {'m': d + 'Animated/SK_Suspension'}, {'m': d + 'Static/SM_SeatCoDriver'}]
    pieces += [dict(cm(p), m=d + 'Deformable/SK_' + n) for n, p in c['at'].items() if n not in without]
    if 'glass' not in without:
        for n in ('F', 'R', 'FL', 'FR', 'RL', 'RR'):
            door = 'Door' + n
            if len(n) == 2 and door in without:
                continue
            pieces.append(dict(cm(c['at'][door]) if len(n) == 2 else {}, m=d + 'Static/' + c['glass'] + 'ExtWindow' + n))
    if 'wheels' not in without:
        for i, p in enumerate(c['wheels']):
            if i not in without:
                turn = 0.0 if p[0] > 0 else 180.0
                for m in ('VehiclesShared/Rims/%s/SM_%s' % (c['rim'], c['rim']), 'VehiclesShared/Tires/%s/SM_%s' % (c['tire'], c['tire'])):
                    pieces.append(dict(cm(p), m=m, yaw=turn))
    for k, who in enumerate(crew):
        if who:
            folder = {'fabia': ('DriverAnimations', 'CodriverAnimations'), 'impreza': ('Driver', 'CoDriver'),
                      'peugeot': ('Driver_Animations', 'CoDriver_ANimations')}[car][k]
            pose = ('base' if car == 'impreza' else 'Base') if k == 0 else {'impreza': 'cutsceneNODamage_CoDriver'}.get(car, 'cutscene_CoDriver')
            anim = '%s%s/AS_%s_%s' % (c['crew'], folder, c['act'], pose)
            for m in LOOKS[who]:
                pieces.append({'m': m, 'anim': anim, 'cols': COLS.get(who) if m == LOOKS[who][0] else None, 'at': 0.7 * k})
    yaw = faces + TURN
    r = math.radians(yaw)
    lamps = []

    def on_car(px, py, pz, **k):
        return dict(k, x=x + (px * math.cos(r) - py * math.sin(r)) / 100.0, y=y + (px * math.sin(r) + py * math.cos(r)) / 100.0, z=z + pz / 100.0)
    for side in (1, -1):
        if beams:
            lamps.append(on_car(62 * side, 215, 70, k='spot', pitch=-3.0, yaw=faces, cd=beams, col='FFF1D6', cone=24.0, r=60.0))
            lamps.append(on_car(62 * side, 260, 72, k='point', cd=beams / 30.0, col='FFF1D6', r=16.0, shadow=False, soft=.1))     # (what spills)
        if tails:
            lamps.append(on_car(66 * side, -215, 88, k='point', cd=tails, col='FF2414', r=5.0, shadow=False))
    return dict({'id': cid, 'x': x, 'y': y, 'z': z, 'yaw': yaw, 'pieces': pieces, 'lamps': lamps}, **o)


def _turned(q, v):
    x, y, z, w = q
    tx, ty, tz = 2 * (y * v[2] - z * v[1]), 2 * (z * v[0] - x * v[2]), 2 * (x * v[1] - y * v[0])
    return v[0] + w * tx + y * tz - z * ty, v[1] + w * ty + z * tx - x * tz, v[2] + w * tz + x * ty - y * tx


def in_car(car, px, py, pz):
    """A place in a car (its own cm: x to its left, y ahead, z up) -> where that is on the set."""
    p, y, r = (math.radians(car.get(k) or 0.0) / 2 for k in ('pitch', 'yaw', 'roll'))
    sp, cp, sy, cy, sr, cr = math.sin(p), math.cos(p), math.sin(y), math.cos(y), math.sin(r), math.cos(r)
    q = (cr * sp * sy - sr * cp * cy, -cr * sp * cy - sr * cp * sy, cr * cp * sy - sr * sp * cy, cr * cp * cy + sr * sp * sy)
    o = _turned(q, (px / 100.0, py / 100.0, pz / 100.0))
    return car['x'] + o[0], car['y'] + o[1], (car.get('z') or 0.0) + o[2]


# ---------------------------------------------------------------------- places used more than once
def field(mat, size=44.0, tile=5.0, **o):
    """The ground of a set: fine tiles near, one great one far."""
    return ground(mat, size, tile, **o) + [part('block', 0, 0, -0.56, s=[112.0, 112.0, 1.0], mat=mat)]


def camp(mat, floor=True):
    """The team's service tent, its things and trucks round it; open to the camera's side (-x)."""
    return field(mat) + [
        part(PARK + 'ServiceParkTentInflatable/SM_TentInflatableBig', 6.5, 0.0), thing(PARK, 'ServiceParkTarpFloor', 6.5, 0.0, 0.01),
        thing(PARK, 'ToolCabinetA', 9.3, -2.6, 0.02, 180.0), thing(PARK, 'DeskA', 9.2, 2.5, 0.02, 90.0),
        thing(PARK, 'JobsiteRadio', 9.2, 2.2, 0.76, 200.0), part(PARK + 'TyreRackA/SM_TyreRackAShort', 4.0, 3.5, 0.02, 0.0),
        thing(PARK, 'SeatA', 5.0, -3.3, 0.02, 30.0), thing(PARK, 'TrashbinA', 4.2, -3.9, 0.02), thing(PARK, 'JackA', 5.0, 2.6, 0.02, 60.0),
        thing(CARS, 'MotorhomeA', 5.5, -9.5, 0.0, 12.0), thing(CARS, 'ServiceTruckA', 15.5, 7.5, 0.0, 84.0), part(CARS + 'VanA/SM_VanCrew', 3.0, 10.2, 0.0, -8.0),
        part(PARK + 'CrowdBarrier1/SM_CrowdBarrier', -4.4, 5.6, 0.0, 78.0), part(PARK + 'CrowdBarrier1/SM_CrowdBarrier', -4.0, 7.8, 0.0, 82.0),
        thing(RALLY_, 'PortableLightA', 14.0, -4.6, 0.0, 200.0)]


CAMP_LAMPS = [
    lamp(6.5, 0.0, 3.6, 330, 'EAF1FF', 13.0, k='rect', pitch=-90.0, yaw=0.0, w=3.0, h=0.4),           # the tent's own tube
    spot(14.0, -4.6, 7.2, -30.0, 162.0, 1000, 'F2EEE6', 46.0, 45.0),                                 # the floodlight behind
    spot(-6.5, 5.0, 4.6, -26.0, -40.0, 1500, 'FFC27A', 50.0, 26.0),                                  # a street lamp, warm, from the side
    lamp(-5.0, -4.5, 2.6, 26, 'A9C4FF', 14.0, soft=0.6, shadow=False),                              # the sky's own, faint and blue
    lamp(3.6, -8.2, 2.2, 22, 'FFD9A0', 9.0)]                                                        # the motorhome's window
IN_WORK = ('wheels', 'glass', 'Hood', 'DoorFL', 'DoorRL', 'BumperF', 'FenderFL')                    # (what is off a car being worked on)


def room(w=6.0, d=7.0, h=2.7, wall='8A8578', floor=PLANKS, mat=None, lid='C9C5BA'):
    """Four walls: x from -d/2 to d/2, y from -w/2 to w/2."""
    side = dict(mat=mat) if mat else dict(col=wall)
    return ground(floor, d + 1, 1.0, wide=w + 1) + [
        block(d / 2 + .1, 0, h / 2, .2, w + .4, h, **side), block(-d / 2 - .1, 0, h / 2, .2, w + .4, h, **side),
        block(0, w / 2 + .1, h / 2, d, .2, h, **side), block(0, -w / 2 - .1, h / 2, d, .2, h, **side), block(0, 0, h + .1, d + .4, w + .4, .2, lid),
        block(d / 2 - .02, 0, .06, .04, w, .12, '3A342C'), block(0, w / 2 - .02, .06, d, .04, .12, '3A342C'), block(0, -w / 2 + .02, .06, d, .04, .12, '3A342C')]


def window(x, y, z, w=1.3, h=1.2, col='1B2B4C', shine=2.0, along='y'):
    """A window in a wall: the hour outside, in a white frame. along: the wall's way."""
    a, b = (0.03, w) if along == 'y' else (w, 0.03)
    k = 0.06
    fr = [block(x, y, z + s * (h / 2 + .03), a + k, b + .12, .06, 'D8D4C8') for s in (1, -1)]
    for s in (1, 0, -1):
        fr.append(block(x if along == 'y' else x + s * w / 2, y + s * w / 2 if along == 'y' else y, z, k + .02, k, h, 'D8D4C8') if along == 'y' else
                  block(x + s * w / 2, y, z, k, k + .02, h, 'D8D4C8'))
    return [block(x, y, z, a, b, h, col, glow=shine, noshadow=True)] + fr


def paper(x, y, z, yaw=0.0, col='E8E2D2', w=0.21, h=0.30):
    return block(x, y, z, h, w, .003, col, yaw=yaw)


def printed(x, y, z, yaw, rows, col='DED2B2', top=0.0):
    """A sheet with something on it: rows of (how far down it, m; how high, m; the words)."""
    r = math.radians(yaw)
    return [paper(x, y, z, yaw, col)] + [words(x + (d - .15) * math.cos(r), y + (d - .15) * math.sin(r), z + .0028, yaw, t, h) for d, h, t in rows]


STATEMENT = [(.035, .017, 'RALLY OF WALES 1993'), (.062, .014, 'STATEMENT'), (.095, .0085, 'The undersigned state'), (.108, .0085, 'that no board was shown.')] + [
    (.135 + .0165 * i, .0075, '    '.join(n if k == 0 and i < 2 else '%s. %s' % (n[0], n.split(' ', 1)[1]) for k, n in enumerate(SIGNED_93[i::14]))) for i in range(8)]   # (its first lines, as on the paper)
NOTES = [(.04 + .03 * i, .014, t) for i, t in enumerate(('L4 long / 120', 'R5 > R3', '80 crest', 'L4 tightens 3', 'over crest !!', '60 R2 dont cut', 'L6 / 200'))]


def board(who, x, y, faces, z=1.16, w=0.62, h=0.46, dist=0.42):
    """The red SOS board, held up before somebody standing at (x, y), looking at `faces`: over the hands, under the chin."""
    r = math.radians(faces)
    bx, by = x + dist * math.cos(r), y + dist * math.sin(r)
    fx, fy = x + (dist + .022) * math.cos(r), y + (dist + .022) * math.sin(r)
    return [block(bx, by, z, .02, w, h, 'B00E12', yaw=faces, **{'with': who}), block(bx - .012 * math.cos(r), by - .012 * math.sin(r), z, .012, w + .03, h + .03, 'E9E4DA', yaw=faces, **{'with': who}),
            dict(part('text', fx, fy, z, faces), text='SOS', size=0.27, col='FFFFFF', **{'with': who})]


# ---------------------------------------------------------------------- 1. Monte Carlo
@a_set
def mc_service():
    s = Set(camp(SNOW) + sky('0A111F', 1.2) + [
        part(TREES + 'BlackpineMonteCarlo/SM_BlackpineMonteCarlo01', 19.0, -13.0, 0.0, 20.0), part(TREES + 'BlackpineMonteCarlo/SM_BlackpineMonteCarlo01', 23.0, 1.0, 0.0, 130.0),
        part(TREES + 'BlackpineMonteCarlo/SM_BlackpineMonteCarlo01', 20.0, 17.0, 0.0, 250.0), part(TREES + 'BlackpineMonteCarlo/SM_BlackpineMonteCarlo04', 14.0, -15.0, 0.0, 70.0),
        # behind the camera's back, what is seen past Signe: the hotel across the road, windows and lamps
        thing(MONTE, 'MonBolHotelA', -24.0, -3.0, 0.0, 90.0),
        light_far(-15.5, -9.0, 3.4), light_far(-15.0, -5.2, 3.5, 'FFC27A'), light_far(-16.0, -1.0, 3.3), light_far(-15.0, 3.6, 3.6, 'FFC27A'),
        light_far(-14.0, -7.4, 0.7, 'FF2A1A', 14.0, 0.07), light_far(-14.0, -6.2, 0.7, 'FF2A1A', 14.0, 0.07), light_far(-17.0, -3.4, 6.4, 'FFE7C0', 16.0), light_far(-17.0, 1.6, 6.4, 'FFE7C0', 16.0),
        part(NATURE + 'SnowPiles/SM_SnowEmbankmentE', 12.0, 13.0, -0.1, 90.0), part(NATURE + 'SnowPiles/SM_SnowEmbankmentF', 11.0, -13.5, -0.1, 90.0),
        part(NATURE + 'SnowPiles/SM_SnowPileScatterA', 1.8, -5.4, 0.0, 40.0), part(NATURE + 'SnowPiles/SM_SnowPileScatterC', -0.5, 6.0, 0.0, 120.0)],
        CAMP_LAMPS + [lamp(-13.0, -4.0, 5.0, 160, 'FFC890', 18.0, shadow=False), glow(1.0)], [mist(.03)],
        cars=[rally('fabia', 'car', 7.2, 0.1, 278.0, 0.02, without=IN_WORK)], falls={'k': 'snow', 'n': 260, 'x': -3.0, 'y': 0.0, 'r': 9.0}, ev=-2.0)
    s.put('dan', -0.25, 0.3, 200.0, 'pockets').put('signe', -1.25, -0.35, 'dan', 'talk1').put('gareth', 1.3, 1.9, 215.0, 'listen3')
    s.put('mechanic', 5.0, 1.7, 20.0, 'stand', at=2.0).put('chief', 8.6, 2.0, 200.0, 'notes', at=1.0)
    s.talk('dan', 'signe').speaks('gareth', 'dan', ang=16.0, dist=2.4)
    s.wide(shot((-7.4, -2.2, 1.75), (2.2, 0.5, 1.45), 40, to=(-6.2, -1.7, 1.7), s=11.0), shot((-3.9, 3.1, 1.6), (0.4, -0.2, 1.5), 38, to=(-3.6, 2.5, 1.6), s=9.0),
           shot((-5.2, -0.9, 1.5), (1.0, 1.0, 1.42), 27, to=(-4.8, -0.8, 1.5), s=9.0, focus=6.6))
    s.named('go', shot((-.05, 1.4, 1.62), (-3.6, -1.9, 1.35), 38, to=(-.2, 1.25, 1.62), s=7.0))
    s.move('signe goes', {'who': 'signe', 'go': (-10.5, -5.8, 9.0), 'then': 'stand'}, {'shot': 'go'})
    return s


def sospel(night=True):
    """The street before the hotel: its wooden balconies over it (the first floor's at z 7), a crowd down here."""
    parts = field(COBBLES) + sky('0A101C', 1.3) if night else field(COBBLES) + sky('8593A6', 2.6)
    parts += [thing(MONTE, 'MonBolHotelB', 24.0, 0.0, 0.0, 180.0), thing(MONTE, 'MonBolHotelD', 17.0, -21.0, 0.0, 180.0), thing(MONTE, 'MonBolHotelF', 16.0, 17.0, 0.0, 180.0),
              thing(MONTE, 'MonBolHotelA', -27.0, 2.0, 0.0, 0.0), thing(MONTE, 'MonBolApartmentA', -14.0, -26.0, 0.0, 90.0), thing(MONTE, 'MonBolCommercialA', -12.0, 21.0, 0.0, 270.0),
              thing(MONTE_P, 'MonBolStreetLampA', -7.5, 7.6, 0.0, 180.0), thing(MONTE_P, 'MonBolStreetLampA', 1.0, -11.0, 0.0, 0.0),
              part(NATURE + 'SnowPiles/SM_SnowEmbankmentF', -1.5, 9.6, -0.35, 4.0), part(NATURE + 'SnowPiles/SM_SnowPileScatterA', 0.2, -7.6, 0.0, 40.0), part(NATURE + 'SnowPiles/SM_SnowPileScatterC', -8.0, -8.0, 0.0, 120.0),
              parked('SedanB', 4.6, 7.0, 96.0), parked('HatchbackA', -14.5, -9.5, 20.0)]
    if night:
        parts += [light_far(11.6, y, z, 'FFCB86', 9.0, 0.3) for y, z in ((-4.6, 8.0), (2.6, 8.2), (-1.2, 11.2), (-6.0, 5.0))]
        parts += [light_far(-13.0, y, z, 'FFCB86', 22.0, 0.12) for y, z in ((-6.0, 3.0), (-2.0, 3.2), (3.0, 3.1), (7.0, 5.6), (-9.0, 5.4))]
    return parts


@a_set
def mc_street():
    s = Set(sospel(), [
        aimed((-7.4, 6.4, 7.6), (-3.0, 0.5, 1.0), 2800, 'FFC078', 58.0, 40.0), aimed((1.0, -9.4, 7.6), (-3.0, -3.0, 0.5), 900, 'FFC078', 58.0, 34.0),
        aimed((-8.0, -6.0, 3.0), (9.6, -1.0, 8.0), 2600, 'FFD6A2', 30.0, 50.0),                               # the house front, from the street's lamps
        lamp(10.3, -0.4, 8.9, 34, 'FFC98A', 7.0, shadow=False), lamp(9.9, -3.6, 9.2, 26, 'FFC98A', 7.0, shadow=False),     # his room behind him
        lamp(3.2, -3.0, 4.8, 60, 'FFB870', 12.0, shadow=False), lamp(-9.0, 1.0, 3.0, 22, 'A9C4FF', 14.0, soft=0.6, shadow=False), glow(1.0)],
        [mist(.025)], cars=[rally('fabia', 'car', 0.4, 4.2, 205.0, crew=())], falls={'k': 'snow', 'n': 300, 'x': -5.0, 'y': 0.0, 'r': 9.0}, ev=-1.95)
    s.put('dan', -4.0, 0.9, (9.4, -1.0), 'pockets', 'dan_c').put('signe', -4.35, -0.25, (9.4, -1.0), 'listen').put('gareth', -3.3, 1.95, (9.4, -1.0), 'stand', 'gareth_c')
    s.put('roland', 9.45, -1.1, 188.0, 'wave1', z=7.03, at=1.0, span=WAVES)
    for i, (x, y, f, a) in enumerate(((-1.6, -2.2, 15, 'look'), (-1.1, -3.1, 60, 'talk3'), (-2.0, -3.6, 80, 'listen'), (0.8, -1.2, 5, 'look'), (1.6, 1.4, 190, 'smoke'), (-0.8, 2.4, 40, 'phone'),
                                      (-5.9, -3.2, 20, 'talk2'), (-5.2, -3.9, 110, 'listen2'), (-6.6, 3.8, 0, 'pockets'), (2.4, -4.8, 170, 'pockets'), (-1.9, 3.9, 60, 'stand'), (2.6, 3.0, 200, 'talk5'))):
        s.put('x%d' % i, x, y, f, a)
    s.speaks('dan', (2.0, 1.4), 1, ang=20.0, up=1.5, head=1.54).speaks('signe', (2.0, -1.4), -1, ang=20.0, up=1.5, head=1.54).speaks('gareth', (3.0, 2.4), 1, ang=24.0, up=1.5, head=1.54)
    s.wide(shot((-12.6, -3.4, 1.9), (6.0, -0.4, 4.6), 52, to=(-11.6, -2.6, 1.9), s=12.0), shot((-7.6, 0.6, 1.72), (6.0, -0.6, 5.2), 40, to=(-7.0, 0.5, 1.72), s=10.0),
           shot((0.4, -6.8, 1.9), (-3.8, 0.6, 1.45), 46, to=(0.0, -6.2, 1.85), s=11.0))
    s.named('roland', shot((-9.6, 0.7, 1.75), (9.5, -1.05, 8.15), 11.5, to=(-9.0, 0.65, 1.75), s=9.0))
    s.move('everyone waves', *([{'who': w, 'act': 'wave1', 'span': WAVES} for w in ('dan', 'signe', 'gareth')] + [
        {'who': 'x%d' % i, 'act': 'wave1', 'span': WAVES if i % 3 else None, 'faces': 6.0 - 3 * (i % 4)} for i in range(12)]))
    s.move('they stop', *[{'who': w, 'act': a} for w, a in (('dan', 'pockets'), ('signe', 'listen'), ('gareth', 'stand'))])
    s.move('they leave', *[{'who': w, 'go': (x, y, 9.0), 'then': 'stand'} for w, x, y in (('dan', -15.0, 3.4), ('signe', -15.5, 1.8), ('gareth', -14.0, 5.0), ('x6', -15.0, -6.0), ('x7', -14.0, -7.5), ('x0', -13.0, -3.0))])
    return s


@a_set
def mc_yard():
    s = Set(field(SNOW) + sky('0C1424', 1.4) + [
        thing(MONTE, 'MonBolHotelE', 16.0, 0.0, 0.0, 180.0), parked('VanA', -9.0, -7.0, 70.0), parked('StationWagonA', 0.5, -9.5, 8.0), thing(MONTE_P, 'DumpsterD', 4.1, 6.4, 0.0, 90.0),
        thing('Props/Containers/', 'WoodenCrateUgzgagwga', 4.3, 3.7, 0.0, 14.0), thing('Props/Containers/', 'CrateBlueVifpccsaw', 4.2, 4.5, 0.0, 80.0), thing('Props/Misc/', 'WoodenPalletVh1icei', 4.0, 2.8, 0.0, 30.0),
        part(NATURE + 'SnowPiles/SM_SnowEmbankmentF', -5.0, 8.5, -0.2, 8.0), part(NATURE + 'SnowPiles/SM_SnowPileScatterA', 2.6, -6.0, 0.0, 40.0),
        light_far(4.75, -2.6, 4.75, 'FFD9A0', 24.0, 0.10), light_far(-22.0, 4.0, 4.0, 'FFC27A', 24.0, 0.14), light_far(-21.0, -2.5, 3.2, 'FFC27A', 24.0, 0.12), light_far(-20.0, 1.2, 2.2, 'FFE7C0', 16.0, 0.1)] + [
        part(TREES + 'BlackpineMonteCarlo/SM_BlackpineMonteCarlo0%d' % (1 if i % 2 else 4), x, y, -0.1, 60.0 * i) for i, (x, y) in enumerate(((-17, 9), (-19, 1), (-16, -14), (-20, -8), (-13, 15), (6, 17), (9, -16)))],
        [aimed((4.5, -2.6, 4.7), (1.2, 0.9, 0.9), 420, 'FFC68A', 62.0, 20.0, soft=0.12), aimed((-9.0, 7.0, 6.0), (1.6, 1.0, 1.0), 520, '8FB2FF', 34.0, 30.0), lamp(-18.0, 2.0, 4.0, 60, 'FFC890', 14.0, shadow=False),
         aimed((9.0, 14.0, 9.0), (2.0, 0.0, 1.0), 700, '9DBBFF', 40.0, 40.0), glow(1.2)],
        [mist(.03)], falls={'k': 'snow', 'n': 160, 'x': 0.0, 'y': 0.0, 'r': 7.0}, ev=-1.7)
    s.put('dan', 0.95, 0.75, 20.0, 'listen3', 'dan_c').put('ava', 1.9, 1.35, 'dan', 'talk2').turn('dan', 'ava')
    s.talk('dan', 'ava', 1, eye=24.0)
    s.wide(shot((-6.4, 2.9, 1.7), (2.6, 0.0, 2.0), 42, to=(-5.3, 2.5, 1.65), s=12.0), shot((-3.2, 4.6, 1.55), (1.8, 0.7, 1.45), 34, to=(-2.8, 4.1, 1.55), s=10.0, focus=6.2),
           shot((3.6, -4.2, 3.4), (1.2, 1.2, 1.1), 44, to=(3.3, -3.7, 3.2), s=12.0))
    return s


@a_set
def mc_morning():
    s = Set(sospel(False) + [
        parked('Ambulance', 3.4, -5.4, 160.0), parked('SecurityCarA', -2.2, 7.4, 30.0), part(PARK + 'CrowdBarrier1/SM_CrowdBarrier', 1.3, -0.6, 0.0, 90.0), part(PARK + 'CrowdBarrier1/SM_CrowdBarrier', 1.4, 1.7, 0.0, 84.0)],
        [aimed((-14.0, -14.0, 16.0), (0.0, 0.0, 0.0), 3600, 'DCE6F6', 60.0, 60.0, soft=1.5), lamp(2.0, -3.6, 2.9, 36, '4A78FF', 14.0, blink=0.9, shadow=False), glow(1.6)],
        [mist(.02, '7E8A9C', .35)], falls={'k': 'snow', 'n': 240, 'x': -4.0, 'y': 0.0, 'r': 9.0}, ev=-1.35)
    s.put('dan', -3.6, 0.55, 210.0, 'pockets', 'dan_c').put('signe', -4.75, -0.1, 'dan', 'listen').turn('dan', 'signe').put('gareth', -3.0, 2.0, 215.0, 'stand', 'gareth_c')
    s.put('medic', 2.3, -3.2, 200.0, 'radio').put('x4', 1.0, 3.2, 20.0, 'look').put('x9', 0.5, 4.0, 30.0, 'phone').put('x2', -7.4, -5.0, 40.0, 'smoke').put('x7', 2.9, 0.9, 185.0, 'pockets')
    s.talk('dan', 'signe', eye=8.0).speaks('gareth', 'dan', ang=18.0, dist=2.3, eye=8.0)
    s.wide(shot((-10.6, -3.0, 1.8), (4.0, -0.6, 3.6), 48, to=(-9.7, -2.5, 1.8), s=12.0), shot((-9.6, 0.7, 1.75), (9.5, -1.05, 8.05), 15, to=(-9.1, 0.65, 1.75), s=10.0),
           shot((-7.2, 2.7, 1.6), (-2.8, 0.4, 1.45), 38, to=(-6.8, 2.4, 1.6), s=9.0))
    return s


def _things_of_his(x, y, z):
    """His father's box, what came out of it: the papers, the tape."""
    return [thing('Props/Containers/', 'WoodenCrateVijncb3', x + 0.1, y + 1.05, 0.0, 20.0, s=0.8)] + printed(x + .02, y - .02, z, 4.0, STATEMENT) + printed(x - .12, y - .36, z, -16.0, NOTES, 'E6E0D0') + [paper(x - .15, y + .27, z, 24.0, 'DDD3B8')] + [
        block(x + .10, y + .33, z + .008, .064, .10, .016, '1B1C20', yaw=30.0), block(x + .10, y + .33, z + .017, .03, .07, .002, 'E6DFC8', yaw=30.0), words(x + .10, y + .33, z + .0195, 30.0, 'WALES 93', .009)]


@a_set
def mc_desk():
    s = Set(room(5.0, 6.0, 2.6, '6E6250', PLANKS) + window(2.96, -1.1, 1.55, 1.2, 1.25, '16233F', 2.2) + [
        thing(PARK, 'DeskA', 1.45, 0.55, 0.0, 90.0), thing(DRESS, 'WoodenChairA', 2.15, 0.5, 0.0, 180.0), thing(DRESS, 'WoodenChairA', -1.9, -1.9, 0.0, 50.0), part(PARK + 'Laptop/SM_LaptopA_2', 1.60, .96, .729, 150.0)] + table_lamp(1.62, .07, .729) + _things_of_his(1.42, .55, .7305),
        [lamp(1.62, .07, 1.09, 30, 'FFC07A', 6.0, soft=0.09, shadow=False), aimed((1.4, -0.4, 2.3), (1.9, 0.5, 0.9), 60, 'FFC88C', 60.0, 6.0), aimed((2.7, -1.1, 1.9), (-0.6, 0.4, 0.4), 70, '86A8FF', 60.0, 9.0)], ev=-2.0)
    s.put('dan', 2.05, 0.5, 180.0, 'desk', 'dan_c')
    s.wide(shot((-1.8, -1.2, 1.5), (1.7, 0.45, 1.0), 42, to=(-0.9, -0.8, 1.42), s=14.0), shot((0.45, 0.95, 1.28), (2.0, 0.46, 1.10), 34, to=(0.55, 0.88, 1.26), s=12.0, focus=1.6, eye=4.0),
           shot((1.0, 1.55, 1.55), (1.45, 0.45, 0.78), 40, to=(1.05, 1.35, 1.45), s=12.0), shot((1.50, 1.12, 1.24), (1.43, 0.50, 0.73), 34, to=(1.50, 1.04, 1.18), s=12.0, focus=0.82, fstop=5.6))
    return s


# ---------------------------------------------------------------------- 2. Sweden
def cold(shine=1.4, col='0E1A30'):
    return field(SNOW) + sky(col, shine)


@a_set
def se_service():
    s = Set(cold(2.0, '1C2C4C') + forest(SWEDISH, 30, 12.0, 8.0, 46.0, 24.0) + forest(SWEDISH, 14, 13.0, -40.0, -14.0, 20.0) + [
        parked('StationWagonA', 1.7, -1.9, 160.0), part(PARK + 'ServiceParkTentInflatable/SM_TentInflatableBig', 11.5, 4.5, 0.0, 0.0), thing(PARK, 'ServiceParkTarpFloor', 11.5, 4.5, 0.01), parked('ServiceTruck', 13.0, -7.0, 100.0),
        thing(DRESS, 'OutdoorTableA', 1.6, 1.7, 0.0, 80.0), thing(DRESS, 'MokaEspresso', 1.5, 1.5, .98, 30.0, s=0.32), tube(1.3, 1.25, .98, .07, .09, 'D9D4C8'), tube(1.42, 1.02, .98, .07, .09, 'D9D4C8'), thing('Props/SwedenProps/', 'SweStreetlightC', 3.6, 3.9, 0.0, 200.0), parked('MotorhomeA', 5.0, 11.5, -10.0),
        part(NATURE + 'SnowPiles/SM_SnowEmbankmentF', 5.0, -6.4, -0.2, 90.0), light_far(-24.0, -6.0, 3.4, 'FFC27A', 24.0, .14), light_far(-23.0, 2.0, 3.0, 'FFC27A', 24.0, .12), light_far(-24.0, 6.4, 4.0, 'FFE7C0', 20.0, .12)],
        [aimed((3.4, 4.2, 5.2), (-0.2, 0.0, 0.8), 1000, 'FFC27A', 62.0, 24.0), lamp(11.5, 4.5, 3.6, 330, 'EAF1FF', 13.0, k='rect', pitch=-90.0, w=3.0, h=0.4), aimed((-8.0, -8.0, 5.0), (0.0, 0.0, 1.0), 460, '8FB2FF', 40.0, 30.0),
         lamp(1.0, -1.9, 1.75, 26, 'FF9A2A', 8.0, blink=1.1, shadow=False), glow(1.3)],
        [mist(.025)], cars=[rally('fabia', 'car', 11.8, 4.6, 262.0, 0.02, without=IN_WORK)], falls={'k': 'snow', 'n': 160, 'x': -2.0, 'y': 0.0, 'r': 8.0})
    s.put('dan', -0.95, 0.75, -30.0, 'pockets').put('lasse', 0.15, 0.05, 'dan', 'talk4').turn('dan', 'lasse').put('ava', -9.0, -7.0, 40.0, 'walk', gone=True).put('mechanic', 9.6, 3.0, 40.0, 'stand').put('x3', 4.4, 3.0, 250.0, 'phone')
    s.at['ava'] = (-0.75, -0.95, 0.0)
    s.talk('dan', 'lasse', -1).speaks('ava', 'lasse', 1, ang=20.0)
    s.wide(shot((-6.4, 2.6, 1.7), (1.4, -0.5, 1.35), 40, to=(-5.4, 2.2, 1.65), s=11.0), shot((-4.4, -3.6, 1.6), (0.3, 0.4, 1.4), 36, to=(-4.0, -3.1, 1.6), s=9.0), shot((3.6, 1.4, 1.62), (-0.6, 0.1, 1.42), 36, to=(3.2, 1.2, 1.62), s=9.0))
    s.named('ava', shot((1.6, 1.5, 1.62), (-3.4, -2.6, 1.3), 40, look2=(-0.8, -0.8, 1.42), s=3.6))
    s.move('ava comes', {'who': 'ava', 'gone': False, 'go': (-0.75, -0.95, 3.4), 'faces': 48.0, 'then': 'talk2'}, {'shot': 'ava'})
    return s


@a_set
def se_woods():
    s = Set(cold(1.7, '16243F') + forest(SWEDISH, 62, 4.0, -26.0, 42.0, 18.0, clear=((2.6, 1.6, 4.4), (0, -1, 3.0), (-6, -3, 4.0))) + [
        part(NATURE + 'SnowPiles/SM_SnowEmbankmentE', 6.0, 4.6, -0.55, 0.0), part(NATURE + 'SnowPiles/SM_SnowEmbankmentE', 6.0, -4.9, -0.55, 0.0), light_far(27.0, 0.6, 2.4, 'FFC27A', 26.0, .16), light_far(30.0, -1.0, 3.0, 'FFE7C0', 22.0, .16),
        light_far(-24.0, 0.8, 2.4, 'FFC27A', 22.0, .14)],
        [aimed((14.0, -1.6, 6.5), (0.4, 0.2, 0.6), 3000, 'FFC78A', 26.0, 40.0), aimed((-9.0, 4.0, 5.0), (0.4, 0.0, 1.0), 520, '8FB2FF', 34.0, 26.0), lamp(1.0, -0.4, 2.6, 16, 'FFD2A0', 5.0, soft=.5, shadow=False), glow(1.3)],
        [mist(.045)], cars=[rally('fabia', 'car', 2.7, 1.7, 196.0)], falls={'k': 'snow', 'n': 340, 'x': -1.0, 'y': 0.0, 'r': 8.0})
    s.put('signe', 0.6, 0.35, 230.0, 'pockets').put('dan', -0.35, -0.55, 'signe', 'pockets').turn('signe', 'dan')
    s.talk('dan', 'signe', -1)
    s.wide(shot((-7.6, -1.6, 1.7), (2.0, 0.5, 1.5), 38, to=(-6.6, -1.4, 1.65), s=11.0), shot((-2.6, 3.4, 1.55), (0.6, -0.2, 1.42), 36, to=(-2.4, 3.0, 1.55), s=9.0), shot((5.6, -2.4, 1.6), (-0.2, 0.0, 1.4), 34, to=(5.0, -2.1, 1.6), s=9.0))
    s.move('signe waits', {'who': 'dan', 'to': (-11.0, -1.4), 'go': (-0.35, -0.55, 8.5), 'act': 'walkpocket', 'faces': 43.0, 'then': 'pockets'}, {'who': 'signe', 'act': 'listen', 'faces': 200.0})
    return s


def snow_road(n=70):
    """A forest road in the snow, along x."""
    return cold(1.1, '0C1628') + forest(SWEDISH, n, 5.0, -26.0, 46.0, 17.0, clear=((1.5, 4.4, 5.0),)) + [
        part(NATURE + 'SnowPiles/SM_SnowEmbankmentE', x, y, -0.45, 0.0) for x, y in ((14.0, 6.4), (14.0, -4.6), (-22.0, 6.4), (-22.0, -4.6))] + [part(NATURE + 'SnowPiles/SM_SnowEmbankmentF', 1.0, -4.7, -0.3, 0.0)]


HAZARD = [lamp(-0.55, 3.0, 0.8, 16, 'FF8A1A', 9.0, blink=0.95, shadow=False), lamp(3.9, 3.0, 0.8, 16, 'FF8A1A', 9.0, blink=0.95, shadow=False)]


@a_set
def se_road():
    s = Set(snow_road() + [parked('StationWagonA', 1.7, 3.6, 0.0), light_far(-0.72, 2.9, .82, 'FF8A1A', 9.0, .06), light_far(-0.72, 4.3, .82, 'FF8A1A', 9.0, .06)],
            HAZARD + [aimed((-9.6, -0.9, 0.8), (1.0, 2.0, 0.7), 1600, 'FFF1D6', 24.0, 50.0, soft=.1), aimed((-9.6, 0.4, 0.8), (1.0, 3.4, 0.9), 1200, 'FFF1D6', 24.0, 50.0, soft=.1),
                      aimed((8.0, -8.0, 7.0), (0.6, 1.6, 0.6), 420, '8FB2FF', 34.0, 30.0), glow(1.2)],
            [mist(.05)], falls={'k': 'snow', 'n': 260, 'x': 0.0, 'y': 0.5, 'r': 8.0})
    s.put('lasse', 0.55, 2.15, 262.0, 'floor')
    s.wide(shot((-6.4, -2.6, 1.5), (1.4, 2.6, 0.8), 40, to=(-5.2, -2.0, 1.35), s=14.0), shot((2.3, -0.7, 0.95), (0.5, 2.15, 0.72), 34, to=(2.0, -0.4, 0.92), s=13.0, focus=3.2, eye=12.0),
           shot((-14.0, 2.2, 2.3), (4.0, 2.0, 1.0), 34, to=(-12.6, 2.0, 2.2), s=14.0))
    return s


def ambulance(extra=(), cars=()):
    return Set(snow_road() + [parked('StationWagonA', 4.2, 3.7, 0.0), light_far(1.78, 3.0, .82, 'FF8A1A', 9.0, .06), light_far(1.78, 4.4, .82, 'FF8A1A', 9.0, .06), parked('Ambulance', -5.6, 1.6, 4.0)] + list(extra),
               [lamp(1.9, 3.0, 0.8, 16, 'FF8A1A', 9.0, blink=0.95, shadow=False), lamp(-4.6, 0.2, 2.9, 90, '3A6CFF', 16.0, blink=0.8, shadow=False), aimed((9.0, -2.0, 5.0), (0.0, 0.0, 1.0), 1500, 'FFE2B8', 30.0, 40.0),
                aimed((-6.0, -7.0, 5.0), (0.0, 0.3, 1.0), 420, '8FB2FF', 36.0, 30.0), lamp(-0.6, 0.6, 2.7, 26, 'FFE8CC', 6.0, soft=.5, shadow=False), glow(1.2)],
               [mist(.04)], cars=cars, falls={'k': 'snow', 'n': 260, 'x': 0.0, 'y': 0.0, 'r': 8.0})


@a_set
def se_dead():
    s = ambulance([thing(RALLY_, 'TrafficConeA', 1.4, 1.8), thing(RALLY_, 'TrafficConeA', 6.6, 1.8), block(4.0, 1.8, 0.86, 5.2, .01, .08, 'D8D2C0', noshadow=True), block(4.0, 1.8, 0.5, 5.2, .01, .08, 'C01A1A', noshadow=True)])
    s.put('signe', 0.0, 0.0, 200.0, 'listen').put('dan', -1.05, -0.5, 'signe', 'pockets').turn('signe', 'dan').put('medic', 2.9, 0.8, 80.0, 'notes').put('x8', 5.6, 0.4, 100.0, 'radio').put('x12', -3.0, 3.8, 0.0, 'look')
    s.talk('dan', 'signe', 1)
    s.wide(shot((-3.4, -4.6, 1.7), (2.6, 2.6, 1.1), 44, to=(-2.8, -4.0, 1.65), s=12.0), shot((9.4, -1.4, 1.5), (0.0, 1.4, 1.2), 36, to=(8.6, -1.2, 1.5), s=11.0), shot((-0.4, -3.0, 1.55), (4.2, 3.4, 0.8), 34, to=(0.1, -2.6, 1.5), s=11.0))
    return s


@a_set
def se_saved():
    s = ambulance([thing(DRESS, 'PlasticChairA', -1.35, 0.95, 0.0, 200.0)])
    s.put('lasse', -1.35, 0.9, 290.0, 'sit').put('dan', -0.6, -0.5, 'lasse', 'pockets').put('medic', -2.4, 0.4, 'lasse', 'notes').put('gareth', 1.8, 0.4, 190.0, 'stand')
    # (he sits bent over his knees: his head is half a metre before the chair and low, so the camera is too)
    s.d['by']['lasse'] = shot((-1.62, -1.25, .92), (-1.19, .48, 1.0), 31, to=(-1.58, -1.1, .92), s=8.0, focus=1.75, eye=18.0)
    s.speaks('dan', 'lasse', -1, up=1.5, dist=2.0)
    s.wide(shot((-0.4, -4.8, 1.6), (-1.6, 1.0, 1.1), 42, to=(-0.5, -4.2, 1.55), s=12.0), shot((4.8, -1.6, 1.5), (-2.4, 0.8, 1.2), 36, to=(4.2, -1.3, 1.5), s=11.0))
    return s


@a_set
def se_cabin():
    s = Set(cold(1.4, '0E1930') + forest(SWEDISH, 50, 6.0, -26.0, 42.0, 18.0, clear=((5.5, 0, 8.0),)) + [
        thing('Props/SwedenBuildings/', 'SweVarCabinB', 6.2, 0.0, 1.0, 90.0), part('Props/SwedenBuildings/SweVarCabinB/SM_SweVarCabinBSnow01', 6.2, 0.0, 1.0, 90.0), part(DRESS + 'FirewoodA/SM_FireWoodStackA2', 2.6, 3.2, 0.0, 90.0),
        parked('SuvA', 0.0, -7.6, 12.0), light_far(3.02, 0.9, 2.35, 'FFD9A0', 20.0, .07), part(NATURE + 'SnowPiles/SM_SnowPileScatterA', 2.0, -3.0, 0.0, 40.0)],
        [aimed((2.9, 0.9, 2.5), (0.6, 0.4, 0.8), 300, 'FFBE78', 66.0, 14.0, soft=.1), aimed((-9.0, -7.0, 7.0), (0.8, 0.0, 1.0), 640, '8FB2FF', 36.0, 30.0), glow(1.3)],
        [mist(.035)], falls={'k': 'snow', 'n': 220, 'x': -1.0, 'y': 0.0, 'r': 8.0})
    s.put('dan', 1.5, 0.95, 220.0, 'listen3', 'dan_c').put('gareth', 0.45, 0.05, 'dan', 'pockets', 'gareth_c').turn('dan', 'gareth')
    s.talk('dan', 'gareth', 1)
    s.wide(shot((-6.8, -2.6, 1.7), (3.4, 0.6, 1.9), 42, to=(-5.8, -2.1, 1.65), s=12.0), shot((-1.2, 4.0, 1.55), (1.2, 0.3, 1.4), 38, to=(-1.0, 3.5, 1.55), s=10.0))
    return s


@a_set
def se_van():
    s = Set(cold(1.5, '101C34') + forest(SWEDISH, 44, 9.0, -26.0, 44.0, 18.0) + [
        parked('MediaVan', 2.6, 1.4, 186.0), thing(RALLY_, 'PortableLightA', 9.0, -5.0, 0.0, 150.0), parked('MpvA', 8.6, 5.6, 170.0), part('Props/CrowdProps/VideoCamera/SM_Videocamera', 1.2, 2.7, 0.0, 200.0),
        light_far(-20.0, -3.0, 3.0, 'FFC27A', 24.0, .14), light_far(-21.0, 3.0, 3.4, 'FFC27A', 24.0, .14)],
        [aimed((9.0, -5.0, 6.6), (0.0, -0.4, 0.8), 1900, 'F4E8D2', 32.0, 40.0), lamp(0.3, 0.7, 2.5, 30, 'FFB870', 6.0, soft=.4, shadow=False), aimed((-8.0, 5.0, 5.0), (0.0, 0.0, 1.0), 480, '8FB2FF', 34.0, 30.0), glow(1.3)],
        [mist(.03)], falls={'k': 'snow', 'n': 260, 'x': -1.0, 'y': 0.0, 'r': 8.0})
    s.put('dan', -0.55, -0.75, 40.0, 'pockets').put('ava', 0.25, -0.15, 'dan', 'talk1').turn('dan', 'ava')
    s.talk('dan', 'ava', -1)
    s.wide(shot((-6.0, -3.0, 1.7), (1.4, 0.4, 1.5), 40, to=(-5.0, -2.5, 1.65), s=11.0), shot((-3.4, 2.8, 1.55), (0.2, -0.5, 1.42), 32, to=(-3.1, 2.5, 1.55), s=9.0, focus=4.8))
    return s


# ---------------------------------------------------------------------- 3. Greece
GREEK, LOU = 'Props/GreeceBuildings/', 'Props/GreeceProps/GreLouMount/SM_GreeLouMount'


def sun(pitch, yaw, lux=60.0, col='FFEAC8', soft=0.6):
    return {'k': 'sun', 'x': 0, 'y': 0, 'z': 30, 'pitch': pitch, 'yaw': yaw, 'cd': lux, 'col': col, 'soft': soft}


def shore(sky_col='6FA6E4', shine=6.0, far='5E6E7C'):
    """A quay by the sea (the sea from x 6 outwards), hills across the bay."""
    return sky(sky_col, shine, 150.0, 60.0) + ground(DUST, 24.0, 4.0, x=-6.0, wide=60.0) + [
        part('block', -44.0, 0, -0.56, s=[60.0, 140.0, 1.0], mat=DUST), part('block', 40.0, 0, -1.85, s=[70.0, 149.0, 1.0], mat=WATER), block(6.1, 0, -0.75, .5, 60.0, 1.6, 'B9AF9C'),
        block(6.0, 0, 0.12, .7, 60.0, .26, 'C9C0AE')] + [
        part(LOU + 'A', 66.0, -34.0, -2.0, 40.0, s=[.021, .021, .016]), part(LOU + 'C', 62.0, 30.0, -2.0, 200.0, s=[.017, .017, .017])]


@a_set
def gr_sea():
    s = Set(shore() + [
        part(TREES + 'Olivetree/SM_Olivetree01', 1.5, 9.5, 0.0, 40.0, s=[.6, .6, .6]), part(TREES + 'Cypress/SM_Cypress01', -7.0, -12.0, 0.0, 0.0), part(TREES + 'Cypress/SM_Cypress01', -9.5, -13.5, 0.0, 90.0),
        part('Props/GreeceProps/ParketBoatA/SM_ParkedBoatA', 12.0, -5.0, -2.05, 70.0), part('Props/GreeceProps/ParketBoatA/SM_ParkedBoatA', 16.5, 7.0, -2.1, 120.0), thing(ALS, 'ParkBenchA', 4.3, -4.4, 0.0, 90.0),
        thing(GREEK, 'GreLouBldResidentialA', -34.0, 8.0, 0.0, 0.0), parked('HatchbackA', -9.0, 8.6, 80.0), part(DRESS + 'FlowerPotTmrlbdaiw/SM_FlowerPotTmrlbdaiw', 5.2, 2.8, 0.0, 0.0)],
        [sun(-42.0, 148.0, 95.0), glow(1.25, 'EAF2FF')], ev=-3.2, cars=[rally('fabia', 'car', 0.6, 3.5, 250.0)])
    s.put('gareth', 2.6, 0.15, 8.0, 'look', 'gareth_s').put('dan', 2.3, 1.35, 'gareth', 'pockets', 'dan_s').turn('gareth', (4.2, 1.6))
    s.speaks('gareth', (4.4, 1.6), 1, ang=10.0, dist=2.1, eye=40.0).speaks('dan', 'gareth', -1, ang=30.0, dist=2.1, eye=40.0)
    s.wide(shot((-5.6, -3.0, 1.8), (6.0, 1.4, 1.2), 50, to=(-4.6, -2.4, 1.75), s=13.0), shot((5.4, -3.4, 1.5), (1.8, 1.4, 1.2), 44, to=(5.4, -2.8, 1.5), s=11.0), shot((-0.6, -0.6, 1.75), (14.0, 1.0, 0.6), 42, to=(-0.1, -0.4, 1.7), s=12.0))
    return s


def strings(x0, x1, y0, y1, z=3.0, n=11):
    """A string of bulbs from one corner to another."""
    out = []
    for i in range(n):
        u = i / (n - 1.0)
        out.append(light_far(x0 + (x1 - x0) * u, y0 + (y1 - y0) * u, z - 0.42 * math.sin(math.pi * u), 'FFCE8A', 26.0, 0.055))
    return out


def garden(col, shine):
    """The hotel's garden by the sea: its terrace, the pool of light, the little sauna cabin at the end."""
    return field(PAVING) + sky(col, shine) + [
        thing(GREEK, 'GreLouBldResidentialB', 24.5, -1.0, -3.2, 180.0), part('Props/SwedenProps/SweSaunaA/SM_SweSaunaA', 7.6, 7.4, 0.2, 128.0), part(TREES + 'Cypress/SM_Cypress01', 9.6, 2.6, 0.0, 0.0),
        part(TREES + 'Cypress/SM_Cypress01', 10.0, -8.4, 0.0, 60.0), part(TREES + 'Olivetree/SM_Olivetree01', 4.0, 13.0, 0.0, 40.0, s=[.55, .55, .55]), part(TREES + 'Olivetree/SM_Olivetree01', -13.0, -8.0, 0.0, 140.0, s=[.6, .6, .6]),
        part(TREES + 'Cypress/SM_Cypress01', -14.0, 4.0, 0.0, 200.0), part(TREES + 'Cypress/SM_Cypress01', -14.4, 7.0, 0.0, 20.0), thing(GREEK, 'GreLouBldResidentialA', -38.0, -4.0, 0.0, 0.0),
        thing(ALS, 'TerracottaPlanterA', 3.2, 3.2, 0.0, 0.0), thing(ALS, 'TerracottaPlanterB', 3.4, -4.6, 0.0, 0.0)]


@a_set
def gr_bar():
    s = Set(garden('3A3A66', 2.4) + strings(-4.5, 6.4, -4.6, -4.6) + strings(-4.5, 6.4, 3.4, 3.4) + strings(6.4, 6.4, -4.6, 3.4, n=8) + [
        thing(ALS, 'DiningTableA', 2.4, 1.6, 0.0, 10.0), thing(ALS, 'DiningTableA', 3.4, -2.6, 0.0, 60.0), thing(ALS, 'DiningTableA', -3.6, 2.8, 0.0, 30.0), thing(ALS, 'UmbrellaOpenA', 4.6, 0.6, 0.0, 0.0),
        thing(ALS, 'RoundTableA', 0.95, 0.05, 0.0, 0.0), tube(.80, .20, .684, .07, .15, 'B9741E'), tube(1.12, -.14, .684, .07, .15, 'B9741E'), tube(.80, .20, .829, .072, .02, 'EFE6D0'), tube(1.12, -.14, .829, .072, .02, 'EFE6D0'), part('ball', 0.95, 0.05, .715, s=[.06, .06, .07], col='FFB050', glow=30.0, noshadow=True),
        light_far(12.0, -3.0, 2.0, 'FFCB86', 20.0, .2), light_far(12.0, 1.0, 2.1, 'FFCB86', 20.0, .2)],
        [lamp(0.6, -1.4, 2.9, 170, 'FFBE78', 10.0, soft=.4), lamp(4.4, 1.6, 2.8, 170, 'FFBE78', 9.0, soft=.4), lamp(-3.0, 1.6, 2.8, 150, 'FFBE78', 9.0, soft=.4), aimed((12.0, 9.0, 8.0), (0.5, 0.0, 1.0), 900, '8FA6FF', 34.0, 34.0),
         aimed((5.0, -7.0, 4.0), (14.0, -2.0, 2.0), 1100, 'FFC98A', 60.0, 26.0), glow(1.8)], ev=-2.0)
    s.put('dan', 0.05, 0.75, -30.0, 'pockets', 'dan_s').put('gareth', 0.2, -0.75, 70.0, 'stand', 'gareth_s').put('amory', -1.25, 0.05, 20.0, 'talk1').turn('dan', (-0.9, 0.0)).turn('gareth', 'amory')
    s.put('x2', 2.6, 0.7, 90.0, 'talk2').put('x7', 2.4, 2.5, 270.0, 'listen').put('x5', 3.4, -3.6, 90.0, 'talk3').put('x10', 3.3, -1.6, 270.0, 'smoke').put('x13', -3.5, 3.9, 270.0, 'talk5').put('x1', -3.7, 1.9, 90.0, 'listen3')
    for k in ('x1', 'x5', 'x7', 'x2', 'x10', 'x13'):         # (summer people)
        p = next(q for q in s.d['people'] if q['id'] == k)
        p['wear'][0] = HIRES + ('SummerFemale_01' if int(k[1:]) in (1, 5, 7) else 'SummerMale_03')
    s.speaks('amory', (0.1, 0.0), 1, ang=22.0).speaks('dan', 'amory', -1, ang=20.0).speaks('gareth', 'amory', 1, ang=22.0)
    s.wide(shot((-6.8, -2.6, 1.8), (1.6, 0.2, 1.45), 44, to=(-5.8, -2.1, 1.7), s=12.0), shot((-1.6, 3.4, 1.55), (0.0, -0.2, 1.4), 40, to=(-1.4, 3.0, 1.55), s=9.0), shot((3.0, -0.4, 1.6), (-0.8, 0.0, 1.42), 40, to=(2.7, -0.4, 1.6), s=9.0))
    s.named('go', shot((1.9, 0.75, 1.6), (-3.4, 0.6, 1.35), 40, to=(1.7, 0.7, 1.6), s=6.0))
    s.move('amory goes', {'who': 'amory', 'go': (-9.5, 2.4, 8.0), 'then': 'stand'}, {'who': 'dan', 'faces': -88.0, 'act': 'listen3'}, {'who': 'gareth', 'faces': 95.0},
           {'shot': 'go'}, {'by': {'dan': s.face('dan', 'gareth', 1, ang=24.0), 'gareth': s.face('gareth', 'dan', -1, ang=24.0)}})
    return s


# (the sauna's glass door, somebody in there with the heat right up)
SAUNA_DOOR = [block(7.6 + 1.235 * math.cos(math.radians(218)), 7.4 + 1.235 * math.sin(math.radians(218)), 1.42, .02, 1.7, 1.6, 'FF6A24', yaw=218.0, glow=1.5, noshadow=True)]


@a_set
def gr_terrace():
    s = Set(garden('121C38', 1.5) + SAUNA_DOOR + strings(-3.0, 5.0, -3.4, -3.4, 2.8, 9) + [
        thing(ALS, 'RoundTableA', 0.0, 0.0), thing(DRESS, 'WoodenChairA', 0.0, 0.92, 0.0, 270.0), thing(DRESS, 'WoodenChairA', 0.0, -0.92, 0.0, 90.0)] + bottle(.30, .12, .684) + glass(-.14, .20, .684) + glass(-.10, -.24, .684) + [
        tube(.16, -.05, .684, .05, .05, 'E9E0C8'), part('ball', .16, -.05, .752, s=[.018, .018, .045], col='FFB050', glow=60.0, noshadow=True)],
        [lamp(.16, -.05, .88, 12, 'FFAC5C', 4.0, soft=.06, shadow=False), aimed((-3.0, -3.4, 3.0), (0.0, 0.0, 1.0), 170, 'FFC98A', 56.0, 12.0, soft=.2), aimed((10.0, 8.0, 9.0), (0.0, 0.0, 1.0), 800, '86A2FF', 36.0, 34.0),
          aimed((3.0, -8.0, 3.0), (12.0, -4.0, 2.0), 700, 'FFC98A', 60.0, 26.0), glow(1.5)], ev=-2.1)
    s.put('dan', 0.0, 0.86, 270.0, 'sit2', 'dan_s', at=3.0).put('ava', 0.0, -0.86, 90.0, 'sit2', 'ava_s')
    s.put('amory', 7.6 + 1.42 * math.cos(math.radians(218)), 7.4 + 1.42 * math.sin(math.radians(218)), 218.0, 'cheer', z=.36, at=3.3, span=KNOCKS)      # (a shadow against the glass)
    s.talk('dan', 'ava', 1, up=1.28, head=1.12, dist=1.95, eye=9.0)
    s.wide(shot((-5.4, -2.6, 1.6), (1.8, 1.8, 1.1), 42, to=(-4.6, -2.0, 1.55), s=12.0), shot((-1.4, -2.8, 1.5), (5.6, 5.6, 1.25), 36, to=(-1.2, -2.5, 1.5), s=11.0), shot((3.4, -1.8, 1.4), (-0.2, 0.2, 1.05), 38, to=(3.0, -1.6, 1.4), s=11.0))
    return s


@a_set
def gr_sauna():
    s = Set(garden('9FB6D2', 4.2) + [thing(DRESS, 'WoodenChairA', 6.18, 6.28, 0.0, 38.0), parked('Ambulance', -2.0, 9.6, 200.0), parked('SecurityCarA', -9.0, -4.4, 30.0),
            part(PARK + 'CrowdBarrier1/SM_CrowdBarrier', 3.0, 6.2, 0.0, 30.0)],
            [sun(-24.0, 130.0, 50.0, 'FFE0B8', 1.0), glow(1.6), lamp(-1.0, 7.6, 2.9, 70, '4A78FF', 12.0, blink=0.9, shadow=False)], ev=-2.9)
    s.put('signe', 0.35, 0.65, 220.0, 'listen', 'signe_s').put('dan', -0.65, -0.05, 'signe', 'pockets', 'dan_s').turn('signe', 'dan').put('medic', 4.6, 4.9, 60.0, 'stand').put('x12', 3.7, 5.0, 20.0, 'notes').put('x9', -5.0, 4.0, 40.0, 'phone')
    s.talk('dan', 'signe', 1, eye=36.0)
    s.wide(shot((-6.2, -0.3, 1.7), (3.4, 3.0, 1.4), 46, to=(-5.4, -0.1, 1.65), s=12.0), shot((1.6, 1.0, 1.55), (6.4, 6.8, 1.2), 34, to=(1.9, 1.3, 1.55), s=10.0), shot((1.3, -2.9, 1.55), (-0.3, 0.4, 1.4), 38, to=(1.1, -2.5, 1.55), s=9.0))
    s.named('go', shot((-1.6, -0.9, 1.6), (6.0, -0.6, 1.3), 38, to=(-1.4, -0.8, 1.6), s=8.0))
    s.move('signe goes', {'who': 'signe', 'go': (13.0, -3.4, 10.0), 'then': 'stand'}, {'shot': 'go'})
    return s


@a_set
def gr_end():
    s = Set(shore('D8A48C', 3.4) + [
        part(TREES + 'Cypress/SM_Cypress01', -3.0, -12.0, 0.0, 0.0), part(TREES + 'Olivetree/SM_Olivetree01', 1.0, 11.0, 0.0, 40.0, s=[.6, .6, .6]), part('Props/GreeceProps/ParketBoatA/SM_ParkedBoatA', 13.0, 5.0, -2.05, 70.0),
        thing(ALS, 'ParkBenchA', 4.6, -1.7, 0.0, 90.0), parked('MpvA', -8.0, 9.0, 100.0), thing(GREEK, 'GreLouBldResidentialA', -34.0, 8.0, 0.0, 0.0), thing(MONTE_P, 'MonBolStreetLampA', 4.4, 6.0, 0.0, 180.0), light_far(4.3, 4.4, 7.2, 'FFD9A0', 20.0, .12)],
        [sun(-7.0, 205.0, 34.0, 'FF9A58', 1.6), glow(1.0), aimed((-6.0, -4.0, 4.0), (2.0, 0.4, 1.0), 330, 'FFE2CC', 50.0, 20.0, soft=.6)], ev=-2.6, cars=[rally('fabia', 'car', -0.8, 3.7, 262.0)])
    s.put('dan', 2.4, 0.9, 260.0, 'pockets', 'dan_s').put('gareth', 2.2, -0.35, 'dan', 'listen3', 'gareth_s').turn('dan', 'gareth')
    s.talk('dan', 'gareth', 1, eye=26.0)
    s.wide(shot((-5.6, -2.6, 1.7), (6.0, 1.0, 1.2), 46, to=(-4.8, -2.1, 1.65), s=12.0), shot((-1.0, -0.8, 1.7), (12.0, 2.6, 0.9), 40, to=(-0.4, -0.5, 1.65), s=12.0), shot((5.2, 3.6, 1.5), (2.2, 0.3, 1.35), 36, to=(5.0, 3.2, 1.5), s=10.0))
    s.move('gareth goes', {'who': 'gareth', 'go': (-9.0, -6.5, 10.0), 'act': 'walkpocket', 'then': 'stand'}, {'who': 'dan', 'faces': 6.0})
    return s


# ---------------------------------------------------------------------- 4. Wales
WET = [mist(.05)]


@a_set
def wa_service():
    s = Set(camp(GRAVEL) + sky('0A1018', 1.2) + forest(WELSH, 30, 13.0, 14.0, 46.0, 24.0) + forest(WELSH, 16, 9.0, -40.0, -13.0, 22.0) + [
        light_far(-15.0, -6.0, 3.4), light_far(-16.0, -1.6, 3.2, 'FFC27A'), light_far(-15.0, 4.4, 3.6, 'FFC27A'), light_far(-13.0, 2.0, 0.7, 'FF2A1A', 14.0, .07), light_far(-13.0, 3.2, 0.7, 'FF2A1A', 14.0, .07),
        part(RALLY_ + 'Signs/SM_RaceTimePreControl', 1.6, -4.4, 0.0, 200.0)],
        CAMP_LAMPS + [lamp(-12.0, 1.0, 4.0, 90, 'FFC890', 14.0, shadow=False), glow(1.0)], [mist(.05)], cars=[rally('fabia', 'car', 7.2, 0.1, 278.0, 0.02, without=IN_WORK)],
        falls={'k': 'rain', 'n': 420, 'x': -2.5, 'y': 0.0, 'r': 7.0})
    s.put('dan', -0.25, 0.3, 210.0, 'pockets').put('gareth', -1.15, 1.05, 'dan', 'stand').put('signe', -9.5, -6.5, 40.0, 'walk', gone=True).put('mechanic', 5.0, 1.7, 20.0, 'stand', at=2.0).put('chief', 8.6, 2.0, 200.0, 'notes', at=1.0)
    s.turn('dan', 'gareth')
    s.at['signe'] = (-1.25, -0.4, 0.0)
    s.talk('dan', 'gareth', 1).speaks('signe', 'dan', 1)
    s.wide(shot((-7.4, -2.2, 1.75), (2.2, 0.5, 1.45), 40, to=(-6.2, -1.7, 1.7), s=11.0), shot((-1.9, 4.5, 1.6), (-0.6, 0.6, 1.42), 38, to=(-1.8, 4.0, 1.6), s=9.0), shot((-5.2, -0.9, 1.5), (1.0, 1.0, 1.42), 27, to=(-4.8, -0.8, 1.5), s=9.0, focus=6.0))
    s.named('signe', shot((1.0, 1.2, 1.62), (-5.0, -3.0, 1.35), 36, look2=(-1.2, -0.3, 1.45), s=3.4))
    s.move('signe comes', {'who': 'signe', 'gone': False, 'go': (-1.25, -0.4, 3.4), 'faces': 35.0, 'then': 'talk1'}, {'who': 'dan', 'faces': 215.0}, {'who': 'gareth', 'to': (1.4, 1.9), 'faces': 215.0}, {'shot': 'signe'},
           {'by': {'dan': s.face('dan', 'signe', -1)}})
    s.move('signe is gone', {'who': 'signe', 'gone': True})
    return s


def welsh_road(n=64, shine=0.8, clear=(), col='0B1016'):
    """The forest road at the corner, along x: gravel, wet verges, spruces in the fog."""
    return ground(GRAVEL, 60.0, 5.0, x=6.0, wide=10.0) + [part('block', 0, 0, -0.56, s=[112.0, 112.0, 1.0], mat=MUD)] + sky(col, shine) + forest(WELSH, n, 4.6, -26.0, 46.0, 17.0, clear=clear) + [
        part('Foliage/GroundCover/WildGrass/SM_WildGrass01Wide', -20.0 + 3.6 * i, side * (5.4 + dice(i, 9)), 0.0, 70.0 * i) for i in range(16) for side in (1, -1)]


@a_set
def wa_crest():
    s = Set(welsh_road() + board('signe', 6.0, 0.35, 180.0),
            [aimed((-9.0, -0.75, 0.75), (6.0, 0.3, 1.0), 2600, 'FFF1D6', 20.0, 60.0, soft=.09), aimed((-9.0, 0.55, 0.75), (6.0, 0.6, 1.0), 900, 'FFF1D6', 20.0, 60.0, soft=.09), aimed((14.0, 6.0, 8.0), (5.0, 0.0, 1.0), 420, '8FA6CC', 34.0, 30.0), glow(0.9)],
            [mist(.15)], falls={'k': 'rain', 'n': 700, 'x': 1.0, 'y': 0.0, 'r': 8.0}, ev=-2.1)
    s.put('signe', 6.0, 0.35, 180.0, 'hold')
    s.wide(shot((-5.4, -0.2, 1.25), (6.0, 0.3, 1.25), 38, to=(-3.0, -0.1, 1.25), s=16.0, shake=.2), shot((2.2, -0.9, 1.4), (6.0, 0.35, 1.45), 34, to=(2.7, -0.7, 1.42), s=11.0, focus=3.8, eye=5.0),
           shot((12.0, 2.0, 1.9), (-6.0, -0.2, 0.9), 40, to=(11.2, 1.8, 1.85), s=12.0))
    return s


def crashed(z=0.0, x=4.2, y=4.9, faces=140.0, roll=168.0, pitch=0.0, **o):
    """Mikko's car, on its roof among the trees."""
    c = rally('fabia', 'wreck', x, y, faces, 1.42 + z, without=('Hood', 'BumperF', 'DoorFL', 'Boot', 1), **o)
    return dict(c, roll=roll, pitch=pitch)


@a_set
def wa_corner():
    s = Set(welsh_road(56, clear=((4.2, 5.2, 4.2), (0, 0, 3.0), (-6, 4, 3.4), (10, -4, 4))) + [
        parked('Ambulance', -6.4, 2.6, 8.0), parked('SecurityCarA', 11.5, -1.6, 186.0), part(RALLY_ + 'TapePlasticPoleA/SM_PlasticTapePoleA', 1.6, 2.5), part(RALLY_ + 'TapePlasticPoleA/SM_PlasticTapePoleA', 6.8, 2.6),
        block(4.2, 2.55, 0.92, 5.2, .01, .07, 'D8D2C0', noshadow=True), thing(RALLY_, 'PortableLightA', 9.4, 5.0, 0.0, 220.0), thing(RALLY_, 'FireExtiguisher', 2.6, 3.4, 0.0, 30.0),
        block(1.7, 1.2, 0.03, .46, .62, .02, 'B00E12', yaw=24.0), dict(part('text', 1.7, 1.2, 0.045, 24.0), pitch=90.0, text='SOS', size=.27, col='E8E2DA')],
        [aimed((9.4, 5.0, 6.6), (2.0, 1.4, 0.4), 2200, 'F2EEE6', 44.0, 40.0), lamp(-5.0, 1.0, 2.9, 110, '3A6CFF', 18.0, blink=0.8, shadow=False), lamp(9.4, -1.6, 1.8, 60, 'FFA030', 12.0, blink=1.1, shadow=False),
         aimed((-7.0, -7.0, 5.0), (0.0, 0.0, 1.0), 420, '8FA6CC', 36.0, 30.0), glow(0.9)], [mist(.08)], cars=[crashed()], falls={'k': 'rain', 'n': 520, 'x': 0.0, 'y': 0.0, 'r': 7.5}, ev=-2.1)
    s.put('helen', 0.45, 0.1, 200.0, 'talk4').put('dan', -0.7, -0.4, 'helen', 'pockets').put('gareth', -0.35, -1.75, 'dan', 'stand').turn('helen', 'dan')
    s.put('medic', 3.0, 4.1, 30.0, 'kneel').put('x8', 5.7, 3.6, 120.0, 'look').put('x4', 6.8, 1.4, 170.0, 'radio').put('x12', -3.6, 1.8, 200.0, 'listen2')
    s.speaks('helen', 'dan', -1).speaks('dan', 'helen', 1).speaks('gareth', 'dan', 1, ang=30.0, dist=2.1)
    s.wide(shot((-4.8, -3.6, 1.7), (3.0, 2.0, 1.1), 46, to=(-4.0, -3.0, 1.65), s=13.0), shot((0.6, -2.0, 1.5), (4.4, 4.9, 0.8), 40, to=(0.9, -1.6, 1.5), s=11.0), shot((3.2, -2.6, 1.55), (-0.6, -0.4, 1.4), 38, to=(2.9, -2.4, 1.55), s=10.0))
    return s


# ---------------------------------------------------------------------- 5. No board was shown
@a_set
def police():
    s = Set(room(4.6, 5.4, 2.6, '5E6A70', CONCRETE, lid='A8ADAF') + [
        thing(PARK, 'DeskA', 0.0, 0.0, 0.0, 90.0), thing(DRESS, 'PlasticChairA', 0.95, 0.0, 0.0, 180.0), thing(DRESS, 'PlasticChairA', -0.95, 0.0, 0.0, 0.0), thing(DRESS, 'PlasticChairA', 2.2, 1.8, 0.0, 220.0),
        thing(PARK, 'JobsiteRadio', .06, -.44, .729, 100.0, s=0.5), paper(.18, .12, .7305, 6.0), paper(.22, -.12, .7312, -10.0), tube(-.12, .3, .729, .075, .095, 'E9E6DC'), tube(-.12, .3, .817, .066, .008, '2A1A10'),
        block(0.0, 0.0, 2.57, .22, 1.3, .05, 'F4F8FF', glow=14.0, noshadow=True), block(2.68, -1.0, 1.0, .03, .95, 2.05, '3E464A'), block(-0.2, 2.28, 1.5, 1.7, .03, .85, '0A0D10')],
        [lamp(-.15, 0.0, 2.5, 44, 'E6F0FF', 7.0, k='rect', pitch=-90.0, w=.3, h=1.2, flicker=.35), lamp(0.0, 0.0, 1.2, 5, 'BFD0E0', 5.0, soft=.6, shadow=False)], ev=-2.1)
    s.put('vaughan', 0.90, 0.0, 180.0, 'sit2').put('dan', -0.90, 0.0, 0.0, 'sit2', 'dan_c', at=4.0)
    s.talk('dan', 'vaughan', 1, up=1.28, head=1.14, dist=1.8, eye=9.0)
    for k in s.d['by']['vaughan']:                           # (her pale face right under the tube: white in Daniel's light)
        k.update(eye=2.0, ev=-.8)
    s.wide(shot((-2.2, 1.75, 1.75), (0.3, -0.2, 1.0), 52, to=(-2.0, 1.5, 1.7), s=12.0), shot((1.9, 1.7, 1.6), (-0.6, -0.1, 1.0), 46, to=(1.7, 1.5, 1.55), s=11.0), shot((0.0, 2.0, 1.35), (0.0, 0.0, 1.05), 56, to=(0.0, 1.8, 1.3), s=11.0))
    s.move('vaughan alone', {'who': 'dan', 'gone': True}, {'who': 'vaughan', 'act': 'desk'})
    return s


FORM = [(.032, .0155, 'RALLY OF WALES 2026'), (.058, .009, "COMPETITOR'S STATEMENT TO THE STEWARDS"), (.112, .0135, 'DID YOU SEE AN SOS BOARD'), (.132, .0135, 'ON THIS STAGE?'),
        (.172, .017, '[    ]  YES          [    ]  NO'), (.235, .0085, 'Signed  . . . . . . . . . . . . . . . . . . .')]


@a_set
def stewards():
    pins = [paper(2.95, -1.5 + .3 * i, 1.35 + .34 * (i % 2), 0.0) for i in range(6)]
    for p in pins:                                           # (the notices on the board: up on the wall)
        p['s'] = [.006, .21, .30]
    s = Set(room(5.4, 6.0, 2.6, '8B8468', PLANKS) + window(0.4, 2.66, 1.5, 1.8, 1.1, '6E7F92', 3.4, 'x') + pins + [
        block(2.97, -0.75, 1.5, .03, 2.1, 1.0, '6B4A2C'), thing(PARK, 'DeskA', 0.35, 0.1, 0.0, 90.0), part(PARK + 'Laptop/SM_LaptopA', .42, .52, .729, 200.0),
        thing(DRESS, 'WoodenChairA', 1.15, .1, 0.0, 180.0), thing(DRESS, 'WoodenChairA', -2.2, 1.6, 0.0, 300.0), thing(DRESS, 'MokaEspresso', .42, -.40, .729, 0.0, s=.30), block(.10, -.16, .737, .14, .009, .009, '1A2A6A', yaw=20.0),
        thing(PARK, 'ToolCabinetA', 2.5, 2.0, 0.0, 180.0), block(.4, 0.0, 2.57, .22, 1.3, .05, 'FFF2DC', glow=9.0, noshadow=True)] + printed(.12, .03, .7305, 174.0, FORM, 'E9E8E2') + [paper(.47, -.02, .7305 + .004 * i, 2.0 * i) for i in range(10)],
        [lamp(.4, 0.0, 2.5, 34, 'FFE6C0', 7.0, k='rect', pitch=-90.0, w=.3, h=1.2), aimed((0.4, 2.5, 1.8), (-0.1, -0.4, 0.9), 120, 'C6D8F0', 70.0, 8.0, soft=.5)], ev=-1.7)
    s.put('helen', 1.09, 0.1, 180.0, 'sit2', 'helen_c').put('dan', -0.65, 0.15, 'helen', 'pockets')
    s.speaks('helen', 'dan', 1, up=1.4, head=1.13, dist=1.85, eye=6.0).speaks('dan', 'helen', -1, up=1.5, dist=1.9, eye=6.0)
    s.wide(shot((-2.5, -1.9, 1.65), (0.8, 0.4, 1.1), 50, to=(-2.2, -1.6, 1.6), s=12.0), shot((2.4, -1.5, 1.6), (-0.4, 0.3, 1.2), 46, to=(2.2, -1.3, 1.6), s=11.0))
    s.named('form', shot((-0.42, -0.46, 1.36), (.12, .03, .77), 34, to=(-0.35, -0.40, 1.30), s=8.0))
    return s


def bed(x, y, sheet='8FB4C0', steel='B9BFC4'):
    """A hospital bed, its head at x + 1, somebody lying in it under a blanket (one of the game's scanned cloths)."""
    out = [block(x, y, .52, 2.02, .92, .17, 'EEF1F0'), block(x, y, .40, 2.06, .94, .07, steel)]
    out += [tube(x + i, y + k * .43, .0, .045, .42, steel) for i in (-.95, .95) for k in (-1, 1)]
    for i, h in ((1.06, 1.06), (-1.06, .86)):                # (the two ends: posts and rails of steel tube)
        out += [tube(x + i, y + k * .46, .36, .04, h - .36, steel) for k in (-1, 1)]
        out += [part('tube', x + i, y, z, s=[.034, .034, .92], roll=90.0, col=steel) for z in (h, h - .16, h - .32)]
    out += [part('tube', x + .12, y + k * .49, z, s=[.026, .026, .95], pitch=90.0, col=steel) for k in (-1, 1) for z in (.80, .68)]
    return out + [part('ball', x + .82, y, .68, s=[.46, .70, .20], col='F7F8F8'), block(x - .43, y, .79, 1.72, .95, .40, sheet),
                  part('Props/Debris/WrinkledTarpVh2mee1/SM_WrinkledTarpVh2mee1', x - .43, y, .985, 0.0, s=[1.0, .87, 1.5], col=sheet),
                  part('ball', x + .42, y, .90, s=[.24, 1.0, .24], col='F2F4F4')]


def ward(patient, by, look, extra=()):
    """A hospital room in the rain: the patient in the bed, somebody beside it."""
    s = Set(room(5.0, 5.4, 2.7, 'A3B3AD', CONCRETE, lid='D6DBD8') + window(-0.4, 2.46, 1.55, 1.7, 1.3, '7488A0', 3.4, 'x') + bed(1.15, 0.0) + [
        block(2.42, -.98, 1.36, .07, .40, .29, '1C2126'), block(2.38, -.98, 1.36, .004, .36, .25, '0A1210'), tube(2.46, -.98, .0, .035, 1.25, '9AA0A5'), tube(2.46, -.98, .0, .42, .04, '6E747A'),
        dict(part('text', 2.376, -1.06, 1.42, 180.0), text='72', size=.13, col='54F09A'), dict(part('text', 2.376, -.90, 1.31, 180.0), text='98%', size=.075, col='5AC8F0'),
        tube(2.40, .78, .0, .028, 1.95, 'B9BFC4'), tube(2.40, .78, .0, .44, .035, '6E747A'), part('ball', 2.38, .78, 1.80, s=[.05, .13, .22], col='DDE9EC'), thing(DRESS, 'PlasticChairA', -.35, -1.55, 0.0, 40.0),
        thing(PARK, 'ToolCabinetA', 2.3, 1.75, 0.0, 180.0, s=.8), tube(2.25, 1.7, .72, .07, .11, 'E9EEEE'), tube(2.2, 1.9, .72, .05, .16, 'C9DDE4')] + list(extra),
        [lamp(0.2, 0.0, 2.6, 40, 'E8F2FF', 7.0, k='rect', pitch=-90.0, w=.8, h=.8), aimed((-0.4, 2.35, 1.9), (1.4, -0.2, 0.9), 150, 'C6D8F0', 68.0, 8.0, soft=.6), lamp(2.2, -.95, 1.36, 1.2, '58E0A0', 2.0, shadow=False)], ev=-1.8)
    s.put(patient, .34, 0.0, 180.0, 'stand', look[0], z=.73, roll=-84.0)           # (laid back, the head on the pillow)
    s.at[patient] = (1.95, 0.0, 0.0)
    s.put(by, .55, -1.12, patient, 'pockets', look[1])
    s.d['by'][patient] = [shot((.92, -.74, 1.42), (1.96, 0.0, .93), 34, to=(.98, -.70, 1.40), s=8.0, focus=1.3, eye=6.0), shot((1.15, .95, 1.30), (1.96, 0.0, .95), 36, to=(1.18, .90, 1.28), s=9.0, focus=1.28, eye=6.0)]
    s.d['by'][by] = shot((1.95, .62, 1.30), (.55, -1.12, 1.50), 32, to=(1.90, .56, 1.30), s=8.0, focus=2.2, eye=9.0)
    s.wide(shot((-.05, -2.35, 1.68), (1.75, .0, 1.08), 40, to=(.05, -2.2, 1.64), s=13.0, focus=2.9), shot((2.1, 1.5, 1.60), (.65, -1.0, 1.30), 38, to=(2.0, 1.42, 1.58), s=11.0, focus=2.9))
    return s


@a_set
def hospital():
    return ward('mikko', 'dan', ('mikko_c', 'dan_c'))


@a_set
def hospital_end():
    s = ward('dan', 'gareth', ('dan_s', 'gareth_c'), [thing(PARK, 'JobsiteRadio', 0.62, -.36, .84, 160.0, s=.55)])
    s.put('nurse', -1.35, 0.9, -40.0, 'notes')
    s.d['by']['nurse'] = shot((0.3, -0.1, 1.55), (-1.35, 0.9, 1.5), 32, to=(0.2, -0.05, 1.55), s=7.0, focus=1.9, eye=5.0)
    return s


@a_set
def post12():
    s = Set(welsh_road(56, 2.4, ((3.4, 5.4, 4.6), (0, 2, 3.0), (-6, 4, 3.4)), '3A4656') + [
        part(RALLY_ + 'CanopyTent/SM_CanopyTent3mt', 3.4, 5.2, 0.0, 6.0), part(RALLY_ + 'Signs/SM_RaceRadioPointA', 0.9, 4.3, 0.0, 200.0), thing(PARK, 'DeskA', 3.9, 6.0, 0.0, 0.0), thing('Props/CrowdProps/', 'TwoWayRadio', 3.6, 5.95, .729, 30.0),
        part('Props/CrowdProps/PicnicChairA/SM_PicnicChairA1', 3.1, 5.3, 0.0, 200.0), part(PARK + 'FuelBarrelB/SM_FuelBarrelB', 4.6, 5.0, 0.0, 0.0, s=.6), tube(4.6, 5.0, .30, .372, .03, 'C01A28'), block(4.42, 4.84, .33, .012, .07, .07, 'C01A28', yaw=222.0, roll=45.0), block(4.46, 4.80, .16, .012, .13, .09, 'FF6A20', yaw=222.0, glow=3.0, noshadow=True),
        parked('Ambulance', -6.8, 3.0, 8.0), ],
        [lamp(3.4, 5.1, 2.3, 30, 'FFD2A0', 7.0, soft=.3), lamp(4.35, 4.8, .35, 7, 'FF7A30', 3.5, shadow=False), lamp(-5.4, 1.4, 2.9, 80, '3A6CFF', 16.0, blink=0.8, shadow=False), aimed((-8.0, -6.0, 6.0), (2.0, 3.0, 0.8), 1500, 'B6C6DA', 50.0, 34.0, soft=.8), glow(3.0, 'D0DCEC')],
        [mist(.06, '3A4450', .8)], ev=-1.7)
    s.put('gareth', -1.2, .6, 50.0, 'stand').put('dan', -.4, 0.0, 55.0, 'pockets').put('medic', 2.2, 4.0, 30.0, 'stand').put('helen', -5.0, 1.2, 270.0, 'sit', z=.55, gone=True)
    s.wide(shot((-3.6, -2.4, 1.6), (2.6, 4.0, 1.1), 42, to=(-2.8, -1.9, 1.55), s=13.0), shot((1.4, 2.4, 1.4), (4.4, 5.1, .5), 34, to=(1.7, 2.7, 1.3), s=12.0), shot((5.6, 0.2, 1.3), (0.6, 2.2, 1.1), 40, to=(5.0, .5, 1.3), s=11.0))
    s.move('helen is saved', {'who': 'helen', 'gone': False}, {'who': 'gareth', 'gone': True}, {'who': 'dan', 'to': (-3.6, .1), 'faces': 140.0}, {'who': 'medic', 'to': (-6.2, .9), 'faces': 10.0, 'act': 'notes'},
           {'wides': [shot((-2.4, -2.6, 1.6), (-4.8, 1.4, 1.2), 42, to=(-2.7, -2.2, 1.55), s=13.0)]})
    return s


@a_set
def wa_bag():
    s = Set(field(GRAVEL) + sky('0A1018', 1.0) + forest(WELSH, 26, 11.0, -40.0, 44.0, 22.0) + [
        part(PARK + 'ServiceParkTentInflatable/SM_TentInflatableBig', 0.0, 0.0), thing(PARK, 'ServiceParkTarpFloor', 0.0, 0.0, .01), thing(PARK, 'DeskA', 0.0, 0.0, .02, 90.0), thing(PARK, 'ToolCabinetA', 2.7, -2.4, .02, 180.0),
        part(PARK + 'TyreRackA/SM_TyreRackAShort', -2.6, 3.2, .02, 0.0), thing(PARK, 'SeatA', 2.4, 2.8, .02, 210.0), thing(PARK, 'TrashbinA', 3.0, 1.0, .02), part(PARK + 'TyreRackA/SM_TyreRackAShort', 3.2, -.4, .02, 90.0),
        thing(PARK, 'JobsiteRadio', .16, .44, .748, 240.0, s=.55), helmet(-.02, -.42, .748, 235.0), notes(-.14, .42, .748, 70.0)] + printed(-.10, .0, .7495, 186.0, STATEMENT) + ring_box(.14, -.12, .748, 160.0) + [block(.09, .17, .757, .064, .10, .016, '1B1C20', yaw=40.0), block(.09, .17, .7655, .03, .07, .002, 'E6DFC8', yaw=40.0), thing(CARS, 'ServiceTruckA', 9.5, 6.0, 0.0, 84.0)],
        [lamp(0.0, 0.0, 3.3, 300, 'F2ECDC', 10.0, k='rect', pitch=-90.0, w=2.4, h=.3, flicker=.2), lamp(-6.0, -4.0, 3.0, 40, '9DB4E0', 12.0, soft=.6, shadow=False), aimed((8.0, 5.0, 5.0), (0.0, 0.0, 1.0), 500, 'FFC98A', 40.0, 20.0), glow(.9)], [mist(.03)],
        cars=[rally('fabia', 'car', -7.6, 1.6, 24.0)], falls={'k': 'rain', 'n': 360, 'x': -8.0, 'y': -1.0, 'r': 4.6}, ev=-2.4)
    s.put('gareth', .80, .1, 180.0, 'stand').put('dan', -.85, -.15, 'gareth', 'pockets').turn('gareth', 'dan')
    s.talk('dan', 'gareth', 1)
    s.wide(shot((-5.6, -2.8, 1.7), (.8, .4, 1.2), 42, to=(-4.6, -2.2, 1.65), s=13.0), shot((-.6, 2.9, 1.6), (0.0, -.1, 1.25), 44, to=(-.5, 2.6, 1.55), s=11.0), shot((.55, -.75, 1.45), (-.02, .16, .80), 34, to=(.5, -.62, 1.38), s=12.0, focus=1.25))
    return s


# ---------------------------------------------------------------------- 6. 1993
OLD = .62                                                    # (how much colour is left in it)


@a_set
def w93_car():
    car = rally('impreza', 'car', 0.0, 0.0, 180.0, crew=('alastair', 'ron'), beams=60.0)
    s = Set(field(GRAVEL) + sky('0C1016', 1.0) + forest(WELSH, 30, 9.0, -40.0, 44.0, 22.0) + [
        thing(CARS, 'ServiceTruckA', 7.6, 5.0, 0.0, 84.0), thing(PARK, 'ServiceParkTarpFloor', 0.0, 0.0, .005), part(PARK + 'TyreRackA/SM_TyreRackAShort', 2.4, 3.2, .02, 20.0), part(PARK + 'FuelBarrelA/SM_FuelBarrelA', 3.6, -3.0, 0.0),
        light_far(-16.0, -4.0, 3.2, 'FFC27A', 26.0, .12), light_far(-17.0, 2.6, 3.4, 'FFC27A', 26.0, .12), parked('VanA', 5.0, -6.6, 160.0)],
        [aimed((-5.4, -4.6, 4.2), (0.0, 0.0, .9), 2000, 'FFC27A', 44.0, 20.0), aimed((-3.6, 3.6, 2.6), (0.0, .1, 1.05), 620, 'C8D6F0', 44.0, 14.0, soft=.4), aimed((7.0, -3.0, 6.0), (0.0, 0.0, 1.0), 900, 'F2E6D0', 40.0, 30.0), glow(.9)],
        WET, cars=[car], falls={'k': 'rain', 'n': 700, 'x': -2.0, 'y': 0.0, 'r': 6.5}, ev=-1.8)
    a, r = in_car(car, 37, -14, 106), in_car(car, -37, -14, 104)
    s.d['by']['alastair'] = shot(in_car(car, 56, 192, 122), a, 31, to=in_car(car, 54, 184, 121), s=9.0, eye=26.0)
    s.d['by']['ron'] = shot(in_car(car, -56, 192, 122), r, 31, to=in_car(car, -54, 184, 121), s=9.0, eye=26.0)
    s.wide(shot((-5.2, -1.6, 1.5), (0.0, 0.0, .8), 40, to=(-4.4, -1.2, 1.4), s=12.0), shot((-3.0, 3.6, 1.3), (0.1, 0.0, .85), 42, to=(-2.8, 3.2, 1.25), s=11.0), shot(in_car(car, 0, 330, 140), in_car(car, 0, -10, 100), 32, to=in_car(car, 0, 290, 134), s=11.0))
    s.d['sat'] = OLD
    return s


@a_set
def w93_crest():
    pass_by = rally('impreza', 'pass', -46.0, -1.0, 0.0, beams=1500.0, tails=4.0)
    s = Set(welsh_road(60) + board('gareth93', 5.0, 1.7, 192.0) + [part('Foliage/GroundCover/WildGrass/SM_WildGrass01Wide', 5.0, 4.0, 0.0, 30.0)],
            [aimed((12.0, 6.0, 8.0), (4.0, 1.0, 1.0), 900, '9DB4DC', 36.0, 34.0), aimed((-6.0, -6.0, 5.0), (5.0, 1.6, 1.2), 800, 'D6DCE8', 30.0, 26.0, soft=.4), glow(1.0)],
            [mist(.09)], cars=[pass_by, rally('impreza', 'pass2', -76.0, -1.0, 0.0, beams=1500.0, tails=4.0)],
            falls={'k': 'rain', 'n': 900, 'x': 2.0, 'y': 0.5, 'r': 7.5}, ev=-1.6)
    s.put('gareth93', 5.0, 1.7, 192.0, 'hold')
    s.wide(shot((-.6, .5, 1.4), (5.0, 1.65, 1.35), 36, to=(.4, .7, 1.4), s=13.0), shot((9.6, 3.9, 1.7), (-2.0, -.2, .9), 44, to=(9.2, 3.7, 1.65), s=13.0), shot((2.8, .9, 1.42), (5.0, 1.7, 1.5), 32, to=(3.0, .98, 1.42), s=12.0, focus=2.3, eye=7.0))
    s.move('cars go past', {'car': 'pass', 'go': (-46.0, -1.0, 60.0, -1.0, 5.6)}, {'car': 'pass2', 'go': (-92.0, -1.0, 62.0, -1.0, 11.5)})
    s.d['sat'] = OLD
    return s


def typewriter(x, y, z, col='2C3A34'):
    """An old one, a sheet in it; its keys towards +x."""
    keys = [tube(x + .055 + .032 * r, y - .13 + .0325 * k + .008 * r, z + .072 - .017 * r, .019, .008, 'DAD6C8') for r in range(4) for k in range(9)]
    return keys + [block(x - .04, y, z + .055, .16, .34, .11, col), block(x + .105, y, z + .034, .17, .34, .03, col, pitch=-27.0), block(x + .105, y, z + .015, .19, .34, .03, col), block(x - .075, y, z + .115, .08, .30, .03, '1B2320'),
                   part('tube', x - .075, y, z + .145, s=[.042, .042, .40], roll=90.0, col='15181A'), tube(x - .075, y + .205, z + .128, .05, .03, '8A8F92', roll=90.0), dict(paper(x - .098, y, z + .25), s=[.002, .21, .20], pitch=7.0)]


@a_set
def w93_office():
    s = Set(room(6.0, 7.0, 2.6, '7A6A4C', PLANKS) + window(1.0, 2.96, 1.5, 1.8, 1.1, '66788C', 3.0, 'x') + [
        thing(PARK, 'DeskA', 1.3, 0.0, 0.0, 90.0), thing(DRESS, 'WoodenChairA', 2.05, 0.0, 0.0, 180.0),  block(1.48, -.42, .755, .22, .30, .05, 'D9CFB4'), block(1.3, 0.0, 2.57, .22, 1.3, .05, 'FFE2B0', glow=7.0, noshadow=True), block(3.47, 1.0, 1.5, .03, 1.7, 1.0, '5C4028')] + typewriter(1.42, .10, .729) + printed(1.17, -.36, .7305, 184.0, STATEMENT) + [block(1.07, -.24, .736, .14, .009, .009, '1A2A6A', yaw=-20.0),
        thing(PARK, 'ToolCabinetA', 3.0, -2.2, 0.0, 180.0)],
        [lamp(1.3, 0.0, 2.5, 38, 'FFD9A0', 8.0, k='rect', pitch=-90.0, w=.3, h=1.2), aimed((1.0, 2.8, 1.9), (-.4, -.6, .9), 190, 'C0D0E8', 70.0, 9.0, soft=.5)], ev=-1.7)
    s.put('helen93', 2.0, 0.0, 180.0, 'desk').put('brandt93', 2.55, .85, 215.0, 'pockets').put('amory93', 2.5, -1.15, 160.0, 'notes').put('alastair', .52, -.5, 5.0, 'pockets').put('ron', -.35, -.80, 10.0, 'stand')
    for i, (x, y, act) in enumerate(((-1.15, -.25, 'listen2'), (-1.95, -.85, 'smoke'), (-2.75, -.2, 'look'))):
        s.put('d%d' % i, x, y, 5.0, act, ('mikko', 'x4', 'x10')[i])
    s.wide(shot((-1.2, 2.3, 1.7), (1.3, -.3, 1.05), 52, to=(-.8, 2.0, 1.65), s=14.0), shot((2.9, .38, 1.78), (-1.2, -.62, 1.25), 46, to=(2.75, .48, 1.75), s=13.0), shot((.72, .05, 1.26), (1.18, -.36, .74), 34, to=(.76, .0, 1.2), s=12.0))
    s.d['sat'] = OLD
    return s


# ---------------------------------------------------------------------- 7. The forty-second car
@a_set
def wreck():
    # (nose down against a tree, the driver's door gone, one headlamp still burning into the fog; the road is up the bank, at y 11)
    car = dict(rally('fabia', 'car', 1.0, .8, 15.0, .10, without=('DoorFL', 'Hood', 'BumperF', 'FenderFL', 'glass', 0), crew=('dan', None)), roll=5.0, pitch=-7.0)
    d = in_car(car, 38, 2, 112)
    s = Set(welsh_road(0, 1.3) + forest(WELSH, 58, 1.0, -26.0, 34.0, 12.0, clear=((1.0, .4, 3.8), (2.6, -2.0, 3.4), (-3.6, -1.6, 3.2), (-2.6, 2.6, 2.8), (-.6, 6.4, 3.4), (3.0, 7.0, 3.2), (6.0, -2.6, 2.4))) + [
        part('block', 4.0, 11.4, 2.05, s=[90.0, 5.4, 1.0], mat=GRAVEL), block(4.0, 11.6, .7, 90.0, 5.6, 1.7, '1A1612'), part('block', 4.0, 7.4, .72, 0.0, s=[90.0, 5.2, 1.0], roll=-27.0, mat=MUD),
        part('Props/NatureMossy/MossyTreeLogRdeu3/SM_MossyTreeLogRdeu3', 1.98, -1.60, .0, 14.0, s=[.36, .46, .50]), part(TREES + WELSH[1], 3.55, 1.5, -.1, 40.0), part(TREES + WELSH[2], -4.75, 3.3, -.1, 10.0)] + [
        part(TREES + WELSH[i % 4], -22.0 + 4.6 * i, 15.4 + 3.0 * dice(i, 7), 2.2, 40.0 * i) for i in range(11)] + [
        part('Foliage/GroundCover/WildGrass/SM_WildGrass01Wide', -7.0 + 1.7 * i, -5.4 + 2.6 * dice(i, 5), 0.0, 50.0 * i) for i in range(10)],
        [aimed((1.62, -.92, 1.02), d, 46, 'FFE6C4', 50.0, 6.0, soft=.04),                                   # Ava's torch, on him
         lamp(1.55, -.30, .92, 13, 'FFDDB4', 3.5, soft=.25, shadow=False),                                   # ...and what comes back of it, on her
         aimed(in_car(car, 62, 205, 66), in_car(car, 62, 900, 20), 900, 'FFF1D6', 26.0, 40.0, soft=.08),
         aimed((-7.0, -7.0, 7.5), (.8, .0, .6), 1100, '9DB6E6', 36.0, 34.0, soft=.3), aimed((9.0, -6.0, 7.0), (1.4, -.6, .8), 620, '9DB6E6', 34.0, 30.0, soft=.3), aimed((-6.0, -3.0, 11.0), (4.0, 11.5, 3.0), 1500, '9DB6E6', 40.0, 40.0, soft=.4), glow(1.6)],
        [mist(.055, '1F2934')], cars=[car, rally('peugeot', 'pass', 54.0, 11.0, 180.0, 2.55, beams=5200.0, tails=12.0)], ev=-1.7)
    s.at['dan'] = (d[0], d[1], 0.0)
    s.put('ava', 1.90, -1.38, 'dan', 'sit2').put('gareth', -4.2, 2.6, 235.0, 'floor2')
    her = (1.88, -1.28, 1.13)
    s.d['by']['ava'] = [shot(in_car(car, 66, 42, 116), her, 36, to=in_car(car, 70, 44, 116), s=10.0, focus=1.45, eye=8.0), shot((.55, -.68, 1.16), her, 33, to=(.64, -.72, 1.16), s=10.0, focus=1.48, eye=8.0)]
    s.d['by']['dan'] = [shot(in_car(car, 164, 30, 122), d, 34, to=in_car(car, 155, 28, 121), s=9.0, focus=1.3, eye=7.0), shot(in_car(car, 64, 172, 128), d, 32, to=in_car(car, 62, 164, 127), s=9.0, focus=1.65, eye=7.0)]
    s.d['by']['gareth'] = shot((-2.9, 1.0, 1.0), (-4.2, 2.6, .62), 34, to=(-3.0, 1.12, 1.0), s=8.0, focus=2.1, eye=12.0)
    s.wide(shot((4.9, -3.1, 1.35), (1.1, -.35, .88), 42, to=(4.4, -2.8, 1.3), s=14.0), shot((-3.6, -2.9, 1.5), (1.3, -.1, .85), 42, to=(-3.0, -2.5, 1.45), s=13.0))
    s.named('road', shot((-3.3, -.7, 1.25), (15.0, 9.4, 2.4), 52, to=(-3.1, -.3, 1.25), look2=(-1.0, 9.8, 2.9), s=6.0))
    s.named('tree', s.d['by']['gareth'])                     # (where he sat; without him, once he is gone)
    s.move('a car goes past', {'car': 'pass', 'go': (50.0, 11.0, -46.0, 11.0, 7.0)}, {'shot': 'road'})
    s.move('gareth is gone', {'who': 'gareth', 'gone': True}, {'by': {'gareth': s.d['named']['road']}})     # (up on the road: only heard)
    s.move('gareth comes down', {'who': 'gareth', 'to': (3.05, -.35, 0.0), 'act': 'stand', 'faces': 215.0},
           {'by': {'gareth': shot((1.55, -1.0, 1.42), (3.05, -.35, 1.5), 34, to=(1.62, -.97, 1.42), s=8.0, focus=1.65, eye=12.0)}})
    return s


@a_set
def road42():
    s = Set(welsh_road(70, shine=.6), [aimed((16.0, 8.0, 9.0), (4.0, 0.0, .5), 420, '8FA6CC', 34.0, 34.0), glow(.8)], [mist(.15)],
            cars=[rally('peugeot', 'car', 7.0, -.3, 180.0, beams=900.0, tails=6.0)], falls={'k': 'rain', 'n': 160, 'x': 0.0, 'y': 0.0, 'r': 7.0}, ev=-2.3)
    s.wide(shot((-4.6, 1.7, .75), (7.0, -.2, .9), 38, to=(-3.4, 1.5, .8), s=14.0), shot((12.0, -2.2, 1.4), (4.0, .3, .8), 42, to=(11.4, -2.0, 1.35), s=12.0))
    return s


@a_set
def end_crest():
    s = Set(welsh_road(64) + board('gareth', 6.0, .3, 180.0), [
        aimed((-6.4, -.75, .75), (6.0, .3, 1.1), 1500, 'FFF1D6', 22.0, 50.0, soft=.09), aimed((-6.4, .55, .75), (6.0, .5, 1.1), 900, 'FFF1D6', 22.0, 50.0, soft=.09), aimed((14.0, 6.0, 8.0), (5.0, 0.0, 1.0), 460, '8FA6CC', 34.0, 30.0), glow(.9)],
        [mist(.12)], cars=[rally('peugeot', 'car', -8.4, -.1, 0.0)], falls={'k': 'rain', 'n': 200, 'x': 2.0, 'y': 0.0, 'r': 7.0}, ev=-2.3)
    s.put('gareth', 6.0, .3, 180.0, 'hold')
    s.d['by']['gareth'] = [shot((3.9, -.35, 1.45), (6.0, .3, 1.52), 32, to=(4.1, -.28, 1.45), s=9.0, focus=2.1, eye=6.0), shot((3.4, 1.0, 1.4), (6.0, .3, 1.48), 32, to=(3.6, .95, 1.4), s=9.0, focus=2.6, eye=6.0)]
    s.wide(shot((-2.6, -.4, 1.3), (6.0, .3, 1.25), 38, to=(-.8, -.2, 1.3), s=14.0), shot((9.8, 1.5, 1.85), (-6.0, .5, .8), 44, to=(9.2, 1.4, 1.75), s=12.0))
    return s


@a_set
def dawn():
    s = Set(ground(GRAVEL, 60.0, 5.0, x=6.0, wide=10.0) + [part('block', 0, 0, -0.56, s=[112.0, 112.0, 1.0], mat=MUD)] + sky('D2B0A2', 3.4) + forest(WELSH, 58, 5.2, -26.0, 46.0, 17.0, clear=((3.0, 3.4, 2.6),)) + [
        part('Foliage/GroundCover/WildGrass/SM_WildGrass01Wide', -18.0 + 3.6 * i, side * (5.0 + dice(i, 9)), 0.0, 70.0 * i) for i in range(15) for side in (1, -1)] + [
        block(3.0, 3.55, .65, .07, .07, 1.3, '4A3826'), block(2.95, 3.55, 1.22, .04, .95, .30, 'E9E2D0', yaw=0.0), dict(part('text', 2.925, 3.55, 1.22, 180.0), text="Owen's", size=.24, col='1E2A22'),
        part(DRESS + 'FlowerPotTmrlbdaiw/SM_FlowerPotTmrlbdaiw', 2.8, 3.1, 0.0, 0.0, s=.8), part(DRESS + 'FlowerPotTmrlbdaiw/SM_FlowerPotTmrlbdaiw', 2.75, 4.05, 0.0, 70.0, s=.7),
        part('ball', 2.6, 3.4, .10, s=[.07, .07, .12], col='F4E8D0', glow=2.0), part('ball', 2.55, 3.75, .10, s=[.07, .07, .12], col='F4E8D0', glow=2.0)],
        [sun(-9.0, 196.0, 40.0, 'FFB27A', 1.4), glow(1.2)], [mist(.06, 'C2A598', .5)], cars=[rally('fabia', 'car', -5.2, -.9, 4.0, crew=('dan', 'gareth'))], ev=-2.0)
    c = s.d['cars'][0]
    s.d['by']['dan'] = shot(in_car(c, 56, 192, 122), in_car(c, 37, -14, 106), 33, to=in_car(c, 54, 184, 121), s=9.0, eye=42.0)
    s.d['by']['gareth'] = shot(in_car(c, -56, 192, 122), in_car(c, -37, -14, 104), 33, to=in_car(c, -54, 184, 121), s=9.0, eye=42.0)
    s.wide(shot((-.6, 1.4, 1.35), (3.0, 3.5, 1.1), 40, to=(.1, 1.8, 1.3), s=14.0), shot((-10.0, 1.6, 1.7), (6.0, .4, 1.2), 42, to=(-8.8, 1.4, 1.65), s=14.0), shot((9.0, -1.4, 1.5), (-5.0, .6, .9), 32, to=(8.0, -1.2, 1.5), s=14.0))
    s.move('nobody there', {'car': 'car', 'gone': True}, {'wides': [s.d['wides'][0], shot((-7.0, .8, 1.7), (9.0, .4, 1.4), 44, to=(-5.6, .7, 1.65), s=16.0)]})
    return s


# ---------------------------------------------------------------------- the title: somebody on the crest, with the board
@a_set
def cover():
    s = Set(welsh_road(70, shine=.9) + board('gareth', 8.4, .1, 180.0),
            [aimed((17.0, -.9, .8), (8.0, 0.0, 1.1), 5200, 'FFF1D6', 22.0, 60.0, soft=.09), aimed((17.0, .7, .8), (8.0, .2, 1.1), 5200, 'FFF1D6', 22.0, 60.0, soft=.09), aimed((-6.0, -3.0, 1.4), (8.4, .1, 1.3), 2600, 'FFE2BC', 12.0, 40.0), glow(.9)],
            [mist(.12)], falls={'k': 'rain', 'n': 420, 'x': 0.0, 'y': 0.0, 'r': 7.0}, ev=-2.2)
    s.put('gareth', 8.4, .1, 180.0, 'hold', 'signe')
    s.wide(shot((.6, -1.0, 1.05), (8.4, -1.75, 1.5), 44, to=(1.7, -.85, 1.05), s=30.0), shot((-1.6, -.5, .95), (8.4, .2, 1.5), 40, to=(-1.0, -.4, .95), s=16.0))
    return s


# ---------------------------------------------------------------------- the film
_made = {}


def _short(v):
    """Its lengths to the millimetre: all of it is written out for the mod."""
    if isinstance(v, float):
        return round(v, 3)
    if isinstance(v, dict):
        return {k: _short(x) for k, x in v.items() if x is not None or k in ('falls', 'cols')}
    return [_short(x) for x in v] if isinstance(v, (list, tuple)) else v


def get(name):
    """A set by its name (made once), or None."""
    if name not in SETS:
        return None
    if name not in _made:
        _made[name] = _short(SETS[name]().d)
    return _made[name]


def cued(s, names):
    """(its people, its cars, its shots by who speaks, its wide ones) after these cues, the last one for each of them."""
    people, cars, by, wides = {p['id']: dict(p) for p in s['people']}, {c['id']: dict(c) for c in s['cars']}, {}, []
    for n, name in enumerate(names):
        for step in s['moves'].get(name, ()):
            who = step.get('who')
            if who in people:
                p = people[who]
                if 'to' in step:                             # (there at once: a cut)
                    p['x'], p['y'] = step['to'][:2]
                    p['z'] = step['to'][2] if len(step['to']) > 2 else p.get('z', 0.0)
                    p.pop('go', None)
                if 'go' in step:
                    x, y, secs = step['go']
                    ax, ay = p.get('go', {}).get('x', p['x']), p.get('go', {}).get('y', p['y'])
                    p['go'] = {'n': n + 1, 'x': x, 'y': y, 's': secs, 'yaw': (step['faces'] + TURN) if 'faces' in step else None,
                               'then': ACT[step['then']] if step.get('then') else None}
                    p['yaw'] = math.degrees(math.atan2(y - ay, x - ax)) + TURN
                    p['anim'] = ACT[step.get('act', 'walk')]
                elif 'act' in step:
                    p['anim'] = ACT[step['act']]
                if 'act' in step or 'go' in step:
                    p['span'] = step.get('span')
                if 'faces' in step and 'go' not in step:
                    p['yaw'] = step['faces'] + TURN
                if 'gone' in step:
                    p['gone'] = bool(step['gone'])
            elif step.get('car') in cars:
                if 'go' in step:
                    fx, fy, x, y, secs = step['go']
                    cars[step['car']]['go'] = {'n': n + 1, 'fx': fx, 'fy': fy, 'x': x, 'y': y, 's': secs}
                if 'gone' in step:
                    cars[step['car']]['gone'] = bool(step['gone'])
            by.update(step.get('by') or {})
            wides = step.get('wides') or wides
    return list(people.values()), list(cars.values()), by, wides


class Film:
    """What the camera does while a scene plays: a cut whenever somebody else speaks, or as the script says."""

    def __init__(self, beats=()):
        # (its first set at once: built behind what comes before it)
        self.name, self.n, self.shot, self.who, self.wide, self.cues = next((b['name'] for b in beats if b['do'] == 'pic' and get(b['name'])), None), 0, None, None, 0, []
        self.turn = {}
        self.on = self.held = False     # (on: the place on the page now is this set)
        if self.name:
            self._wide()

    def to(self, name):
        """Another place: its set, or none (the last one is kept standing: it may be wanted again)."""
        self.on, self.held = get(name) is not None, False
        if self.on:
            if name != self.name:
                self.name, self.wide, self.cues, self.turn = name, 0, [], {}
            self.who = None
            self._wide()

    def _wide(self):
        s = get(self.name)
        self.n += 1
        wides = cued(s, self.cues)[3] or s['wides']
        self.shot = wides[self.wide % len(wides)]
        self.wide += 1

    def says(self, who):
        """Somebody begins to speak: their shot, unless it is on them already; a voice over it all gets a wide one."""
        s = get(self.name)
        if s is not None and self.on and self.held:          # (a cut the script made is for what is said next as well)
            self.held, self.who = False, None
            return
        if s is None or not self.on or who == self.who:
            return
        self.who = who
        got = cued(s, self.cues)[2].get(who) or s['by'].get(who)
        if got is None:
            self._wide()
            return
        if isinstance(got, list):                            # (more than one of them: each in turn)
            self.turn[who] = self.turn.get(who, -1) + 1
            got = got[self.turn[who] % len(got)]
        self.n += 1
        self.shot = got

    def cut(self, name):
        s = get(self.name)
        if s is not None and self.on and name in s['named']:
            self.n, self.shot, self.who, self.held = self.n + 1, s['named'][name], None, True

    def cue(self, name):
        s = get(self.name)
        if s is None or not self.on:
            return
        self.cues.append(name)
        for step in s['moves'].get(name, ()):
            if step.get('shot'):
                self.cut(step['shot'])

    def state(self):
        """For the mod (cine.lua), or None."""
        s = get(self.name)
        if s is None or self.shot is None:
            return None
        people, cars = cued(s, self.cues)[:2]
        return {'key': self.name, 'parts': s['parts'], 'people': people, 'cars': cars, 'lamps': s['lamps'], 'fog': s['fog'], 'falls': s['falls'], 'ev': s['ev'], 'sat': s.get('sat'),
                'cam': dict(self.shot, n=self.n)}
