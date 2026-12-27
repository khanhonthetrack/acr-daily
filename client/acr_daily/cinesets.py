"""DON'T STOP's sets: the scenes played in the game's own engine (the mod's cine.lua), behind the STORY page. A set is built
of the game's own pieces and people; here is where everything stands, who does what, how it is lit and what the camera does.

A scene's picture (storyscript.pic) names its set; what is said picks the shot: a shot named after who speaks, else the
set's next wide one. Where a set can't be made (an older game, a mod not there yet), the page shows the picture as before.

Metres from the set's middle: x away from the camera's usual place, y to its right, z up; yaw 0 looks along x, 90 along y.
"""
CROWD, MARSHAL = 'Characters/Crowd/Animation/', 'Characters/Common/Marshal/Animation/'
SHARED, CC = 'Characters/Common/Shared/', 'Characters/Common/Marshal/CC/'
PARK, CARS, RALLY = 'Props/ServicePark/', 'Props/NonDrivableVehicles/', 'Props/RallyProps/'
SNOW = 'Props/Nature/SnowPiles/MI_SmoothTiledSnow'
HOTEL, PINE = 'Props/MonteCarloBuildings/', 'Foliage/Trees/BlackpineMonteCarlo/SM_BlackpineMonteCarlo'
TURN = -90.0                    # the game's people look along their y: turned by this, a yaw is the way they face

ACT = {'talk1': CROWD + 'Talk/AS_Crowd_Tent_Talk_A', 'talk2': CROWD + 'Talk/AS_Crowd_Tent_Talk_D', 'talk3': CROWD + 'Talk/AS_Crowd_Tent_Talk_F',
       'listen': CROWD + 'Talk/AS_Crowd_Tent_Talk_B', 'pockets': CROWD + 'HandsPocket/01/Idle/AS_Idle_01',
       'pockets2': CROWD + 'HandsPocket/01/Idle/AS_Idle_03', 'crossed': CROWD + 'Standing/Idle/AS_ArmCrossed_01',
       'phone': CROWD + 'Phone/Idle/AS_Idle_01', 'smoke': CROWD + 'Smoke/Idle/AS_Idle_01', 'walk': CROWD + 'Locomotion/AS_Walk_01_BS',
       'walkpocket': CROWD + 'Locomotion/AS_Walk_01_Pocket', 'stand': SHARED + 'Animation/AS_idle_standing_male_A',
       'notes': MARSHAL + 'Notepad/Idle/AS_Marshal_Idle_01'}

# who wears what: a body, a head, its hair; the crews' suits have their hands and shoes apart
_SUIT, WARM = SHARED + 'Suit/SK_Suit_', 'Characters/Crowd_HiRes/Clothes/SK_CrowdHiRes_'
_ENDS = (SHARED + 'Gloves/SK_Hands_MH', SHARED + 'Shoes/SK_Shoes_MH')
LOOKS = {
    'dan': (_SUIT + 'Driver_Male', 'Characters/Common/Cooper/SK_Cooper', CC + 'SK_Marshal_Hair_004') + _ENDS,
    'signe': (WARM + 'WinterFemale_01', CC + 'SK_Marshal_Head_001', CC + 'SK_Marshal_Hair_001'),     # (another team's: not in Daniel's suit)
    'mikko': (_SUIT + 'Driver_Male', CC + 'SK_Marshal_Head_012', CC + 'SK_Marshal_Hair_012') + _ENDS,
    'gareth': (_SUIT + 'CoDriver_Male', 'Characters/Common/Ettore/SK_Ettore') + _ENDS,
    'ava': (WARM + 'WinterFemale_01', CC + 'SK_Marshal_Head_011', CC + 'SK_Marshal_Hair_011'),
    'mechanic': (WARM + 'WinterMale_02', CC + 'SK_Marshal_Head_006', CC + 'SK_Marshal_Hair_006'),
    'chief': (WARM + 'WinterMale_03', CC + 'SK_Marshal_Head_014', CC + 'SK_Marshal_Hair_014'),
}

COLS = {'signe': ['24406B', '15181E'], 'ava': ['8E1B22', '141416'], 'mechanic': ['3A3E45', '1C1D20'], 'chief': ['5A1518', '1C1D20']}


# ---------------------------------------------------------------------- the pieces of a set
def part(m, x, y, z=0.0, yaw=0.0, **o):
    return dict({'m': m, 'x': x, 'y': y, 'z': z, 'yaw': yaw}, **o)


def block(x, y, z, sx, sy, sz, col, **o):
    """A plain block, its middle at (x, y, z), sx by sy by sz metres."""
    return part('block', x, y, z, s=[sx, sy, sz], col=col, **o)


def light_far(x, y, z, col='FFD9A0', glow=30.0, r=0.09):
    """A lamp a long way off: nothing it lights, only a bright spot (out of focus, a soft disc)."""
    return part('ball', x, y, z, s=[r, r, r], col=col, glow=glow, noshadow=True)


def person(who, x, y, faces, act, at=0.0, look=None, **o):
    return dict({'id': who, 'wear': list(LOOKS[look or who]), 'cols': COLS.get(look or who), 'x': x, 'y': y, 'z': 0.0, 'yaw': faces + TURN, 'anim': ACT[act], 'at': at}, **o)


def lamp(x, y, z, cd, col='FFFFFF', r=14.0, **o):
    return dict({'k': 'point', 'x': x, 'y': y, 'z': z, 'cd': cd, 'col': col, 'r': r}, **o)


def spot(x, y, z, pitch, yaw, cd, col='FFFFFF', cone=38.0, r=24.0, **o):
    return dict(lamp(x, y, z, cd, col, r), k='spot', pitch=pitch, yaw=yaw, cone=cone, **o)


def shot(frm, look, fov=40.0, to=None, look2=None, s=0.0, **o):
    return dict({'from': list(frm), 'look': list(look), 'fov': fov, 'to': list(to or frm), 'look2': list(look2 or look), 's': s}, **o)


def night(ground=SNOW, size=70.0, tile=5.0):
    """The dark round a set: nothing of the menu's level is seen past it. Its ground, in tiles, has its top at z 0."""
    h, wall, n = size / 2, '020204', int(size // tile)
    near = [(i, k) for i in range(n) for k in range(n) if abs((i + .5) * tile - h) < 22 and abs((k + .5) * tile - h) < 22]
    return [part('block', (i + .5) * tile - h, (k + .5) * tile - h, -0.5, s=[tile, tile, 1.0], mat=ground, yaw=90.0 * ((i * 7 + k * 3) % 4)) for i, k in near] + [
        block(0, 0, -0.56, size, size, 1.0, '50535A'), block(h, 0, 14, 0.5, size, 30, wall), block(-h, 0, 14, 0.5, size, 30, wall),
        block(0, h, 14, size, 0.5, 30, wall), block(0, -h, 14, size, 0.5, 30, wall), block(0, 0, 29, size, size, 0.5, wall)]


def fabia(x, y, yaw, z=0.0):
    """The crew's Skoda in service: its doors, bonnet and wheels off."""
    d = 'Vehicles/Rally2/SkodaFabiaRS/'
    return {'id': 'car', 'wear': [d + 'Deformable/SK_Body', d + 'Animated/SK_Interior'], 'x': x, 'y': y, 'z': z, 'yaw': yaw}


# ---------------------------------------------------------------------- the service park, Monte Carlo, at night
def service(people, extra=()):
    """The team's tent open to the snow, the car inside, a floodlight behind it; the talking is done outside, in its light."""
    return {
        'parts': night() + [
            part(PARK + 'ServiceParkTentInflatable/SM_TentInflatableBig', 6.5, 0.0), part(PARK + 'ServiceParkTarpFloor/SM_ServiceParkTarpFloor', 6.5, 0.0, 0.01),
            part(PARK + 'ToolCabinetA/SM_ToolCabinetA', 9.3, -2.6, 0.02, 180.0), part(PARK + 'DeskA/SM_DeskA', 9.2, 2.5, 0.02, 90.0),
            part(PARK + 'JobsiteRadio/SM_JobsiteRadio', 9.2, 2.2, 0.76, 200.0), part(PARK + 'TyreRackA/SM_TyreRackAShort', 4.0, 3.5, 0.02, 0.0),
            part(PARK + 'SeatA/SM_SeatA', 5.0, -3.3, 0.02, 30.0),
            # what the car stands on, its wheels off
            *[block(7.2 + a, 0.1 + b, 0.15, 0.13, 0.13, 0.28, '3A3C40') for a, b in ((1.05, 0.5), (0.85, -0.85), (-0.85, 1.05), (-1.05, -0.3))],
            part(CARS + 'MotorhomeA/SM_MotorhomeA', 5.5, -9.5, 0.0, 12.0), part(CARS + 'ServiceTruckA/SM_ServiceTruckA', 15.5, 7.5, 0.0, 84.0),
            part(CARS + 'VanA/SM_VanCrew', 3.0, 10.2, 0.0, -8.0),
            part(PARK + 'CrowdBarrier1/SM_CrowdBarrier', -4.4, 5.6, 0.0, 78.0), part(PARK + 'CrowdBarrier1/SM_CrowdBarrier', -4.0, 7.8, 0.0, 82.0),
            part(RALLY + 'PortableLightA/SM_PortableLightA', 14.0, -4.6, 0.0, 200.0),
            part(PINE + '01', 19.0, -13.0, 0.0, 20.0), part(PINE + '01', 23.0, 1.0, 0.0, 130.0), part(PINE + '01', 20.0, 17.0, 0.0, 250.0),
            part(PINE + '04', 14.0, -15.0, 0.0, 70.0),
            # behind the camera's back, what is seen past Signe: the hotel across the road, windows and lamps
            part(HOTEL + 'MonBolHotelA/SM_MonBolHotelA', -24.0, -3.0, 0.0, 90.0),
            light_far(-15.5, -9.0, 3.4), light_far(-15.0, -5.2, 3.5, 'FFC27A'), light_far(-16.0, -1.0, 3.3), light_far(-15.0, 3.6, 3.6, 'FFC27A'),
            light_far(-14.0, -7.4, 0.7, 'FF2A1A', 14.0, 0.07), light_far(-14.0, -6.2, 0.7, 'FF2A1A', 14.0, 0.07), light_far(-17.0, -3.4, 6.4, 'FFE7C0', 16.0),
            light_far(-17.0, 1.6, 6.4, 'FFE7C0', 16.0),
            part('Props/Nature/SnowPiles/SM_SnowEmbankmentE', 12.0, 13.0, -0.1, 90.0), part('Props/Nature/SnowPiles/SM_SnowEmbankmentF', 11.0, -13.5, -0.1, 90.0),
            part('Props/Nature/SnowPiles/SM_SnowPileScatterA', 1.8, -5.4, 0.0, 40.0), part('Props/Nature/SnowPiles/SM_SnowPileScatterC', -0.5, 6.0, 0.0, 120.0)]
        + list(extra),
        'people': people + [fabia(7.2, 0.1, 188.0, 0.02)],
        'lamps': [
            lamp(6.5, 0.0, 3.6, 330, 'EAF1FF', 13.0, k='rect', pitch=-90.0, yaw=0.0, w=3.0, h=0.4),           # the tent's own tube
            spot(14.0, -4.6, 7.2, -30.0, 162.0, 1000, 'F2EEE6', 46.0, 45.0),                                 # the floodlight behind
            spot(-6.5, 5.0, 4.6, -26.0, -40.0, 1500, 'FFC27A', 50.0, 26.0),                                  # a street lamp, warm, from the side
            lamp(-5.0, -4.5, 2.6, 26, 'A9C4FF', 14.0, soft=0.6, shadow=False),                              # the sky's own, faint and blue
            lamp(3.6, -8.2, 2.2, 22, 'FFD9A0', 9.0),                                                        # the motorhome's window
            lamp(-13.0, -4.0, 5.0, 160, 'FFC890', 18.0, shadow=False)],                                     # the hotel's front
        'fog': [{'x': 4.0, 'y': 0.0, 'z': 0.0, 'r': 24.0, 'd': 0.018}],
        'ev': -2.4,
    }


# ---------------------------------------------------------------------- the sets, by the script's pictures
def _c1_service():
    s = service([
        person('dan', -0.25, 0.3, 200.0, 'pockets'), person('signe', -1.25, -0.35, 40.0, 'talk1'), person('gareth', 1.3, 1.9, 215.0, 'crossed'),
        person('mechanic', 5.0, 1.7, 20.0, 'stand', 2.0), person('chief', 8.6, 2.0, 200.0, 'notes', 1.0)])
    s['wides'] = [shot((-7.4, -2.2, 1.75), (2.2, 0.5, 1.45), 40, to=(-6.2, -1.7, 1.7), s=11.0),
                  shot((-3.9, 3.1, 1.6), (0.4, -0.2, 1.5), 38, to=(-3.6, 2.5, 1.6), s=9.0),
                  shot((-5.2, -0.9, 1.5), (1.0, 1.0, 1.42), 27, to=(-4.8, -0.8, 1.5), s=9.0, focus=6.6)]
    s['by'] = {'signe': shot((0.52, -0.05, 1.6), (-1.25, -0.35, 1.47), 30, to=(0.42, -0.06, 1.6), s=7.0, focus=1.95, eye=34.0),
               'dan': shot((-2.12, -0.33, 1.6), (-0.25, 0.3, 1.49), 30, to=(-2.04, -0.3, 1.6), s=7.0, focus=2.0, eye=18.0),
               'gareth': shot((-1.2, 0.35, 1.58), (1.3, 1.9, 1.47), 27, to=(-1.05, 0.44, 1.58), s=7.0, focus=2.9, eye=30.0)}
    return s


SETS = {'c1_service': _c1_service}
_made = {}


def get(name):
    """A set by its name (made once), or None."""
    if name not in SETS:
        return None
    if name not in _made:
        _made[name] = SETS[name]()
    return _made[name]


class Film:
    """What the camera does while a scene plays: a cut whenever somebody else speaks."""

    def __init__(self, beats=()):
        # (its first set at once: built behind what comes before it)
        self.name, self.n, self.shot, self.who, self.wide = next((b['set'] for b in beats if get(b.get('set'))), None), 0, None, None, 0
        self.on = False                 # (the picture on the page now is this set's)
        if self.name:
            self._wide()

    def to(self, name):
        """Another picture: its set, or none (the last one is kept standing: it may be wanted again)."""
        self.on = get(name) is not None
        if self.on and name != self.name:
            self.name, self.wide = name, 0
        if self.on:
            self.who = None
            self._wide()

    def _wide(self):
        s = get(self.name)
        self.n += 1
        self.shot = s['wides'][self.wide % len(s['wides'])]
        self.wide += 1

    def says(self, who):
        """Somebody begins to speak: their shot, unless it is on them already; a voice over it all gets a wide one."""
        s = get(self.name)
        if s is None or not self.on or who == self.who:
            return
        self.who = who
        if who in s['by']:
            self.n += 1
            self.shot = s['by'][who]
        else:
            self._wide()

    def state(self):
        """For the mod (cine.lua), or None."""
        s = get(self.name)
        if s is None or self.shot is None:
            return None
        return {'key': self.name, 'parts': s['parts'], 'people': s['people'], 'lamps': s['lamps'], 'fog': s['fog'], 'ev': s['ev'],
                'cam': dict(self.shot, n=self.n)}
