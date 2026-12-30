"""A stage shared as a .tcacr file built and put into the game on this PC (22 Dec 2026).

A .tcacr is a plain zip: the stage in the open acrxs/stage-ir format (stage/stage.json, its
collision and drawn meshes, textures, pacenotes). It holds nothing the game loads as it is: the stage is made from it and
from the player's own copy of the game. No other program or account is needed. The steps, each a tool of the builder's
(builder_dir: acr-ref, acr-additive, retoc and their config, run as separate programs):
  1. the game's own packages the build starts from read out of it (host(): once a game build),
  2. the .tcacr unpacked and looked at (acr-ref tc-import), the stage built (stage-build), given names of its own
     (relocate) and a level of its own (own-level), its menu pictures made,
  3. packed: one container a stage, and one stage list for all of them (registry()).
Each stage's id is made from its file, the same on every PC. install() puts them in ~mods (the game closed), remove()
takes one out. RECORD in ~mods lists what is there.
"""
import functools
import hashlib
import json
import os
import re
import shutil
import subprocess
import threading
import time
import zipfile

from . import community, cpu, dlfolder, setupprogress, stagelist
from .i18n import _

RECORD = 'ACRDaily-tcacr.json'
PREFIX = 'zz_acrxs_tc_'                  # (stageswitch.GROUPS: a set of their own)
REGISTRY = PREFIX + 'registry_P'
EXTS = ('pak', 'ucas', 'utoc')
VERSION = 1                              # (of these steps: the game's packages read are read again when it changes)
MIN_FREE = 14 << 30                      # while one is made; most of it goes again
MAX_JSON = 256 << 20
KEEP_CELL = '22VG0QIP9ATUQI633K86KWPFP'
CELLS = 'acr/Content/Levels/WalesS4HafrenSouth/_Generated_'
NO_WINDOW = 0x08000000 if os.name == 'nt' else 0
KEPT = ('legacy', 'specs', 'build.log')  # (of the work folder, between builds: the game's packages read, what the list is made from)
_building = threading.RLock()            # (one build at a time: they share the work folder)
# letters other sets' locations have (AcrXs<two letters><two digits>: their Rally Weekend calendars are named by them)
TAKEN = {'Ln', 'Pt', 'Th', 'Uz'}
# the catalogue's own (server community.js): the start of the file's digest -> (its letters, its item, its name and country in
# the game's menu: the files name no country; the game's own spelling of its row). Their ids are named there, so another file
# never gets their letters; one dropped on MY MODS is that item too.
CATALOGUE = {'c1ec94ad': ('Vt', 'acrp-goworow', 'Goworów', 'PolAnd'), 'a7835a88': ('Vp', 'acrp-spalona', 'Spalona', 'PolAnd'),
             '7e508d3a': ('Yf', 'acrp-spalona-1983', 'Spalona 1983', 'PolAnd'),
             'd53532de': ('Lf', 'acrp-goworow-gravel', 'Goworów Gravel', 'PolAnd'),
             '31acf99c': ('Sx', 'acrp-goworow-snow', 'Goworów Snow', 'PolAnd'),
             'ef05c233': ('Zr', 'acrp-jaszkowa', 'Jaszkowa Reverse', 'PolAnd'),
             'f4b9dfaa': ('Rx', 'acrp-czarna-gora', 'Czarna Góra', 'PolAnd')}

# what the builder starts from, of the game's own packages (parts of their paths)
HOST = ('Data/Database/Main/', 'Data/UITextures/Tracks/Tracks/Wales', 'Data/UITextures/Tracks/T_HafrenSouthBackground',
        'Data/UITextures/Tracks/TracksImages/Wales/T_Severne', 'Data/UITextures/Tracks/LobbyImages/SingleStage/Wales/T_Afon_Lobby',
        'Data/UI/Datatable/DT_LoadingScreen', 'Data/UITextures/MenuImages/TrackLoadingBkg/T_HafrenSouthTrackBkgWide',
        'Data/UITextures/Tracks/T_WalesRally', 'Data/UITextures/Tracks/T_RallyWales',
        'Data/Crowd/Particles/NS_CrowdSmoke', 'Data/Crowd/Particles/MI_CrowdNewSmoke', 'Data/Crowd/DataAssets/DA_CrowdAnimations',
        'Data/Crowd/DataAssets/DA_CrowdMassEntityConfigBase', 'Data/Crowd/DataAssets/DA_CrowdMassEntityConfig',
        'Data/Crowd/Blueprints/BC_CrowdSystemManager_Wales', 'Data/Crowd/Blueprints/BC_CrowdSystemParticles',
        'Levels/WalesS4HafrenSouth', 'Environments/WalesS4HafrenSouth/DataAssets/DA_WalesS4HafrenSouthBakedData',
        'Data/Pacenote/Tables/DT_PacenoteHafrenSouthForward', 'Data/Localization/ContentTexts/ST_Track',
        'Materials/PhotoMode/Textures/T_Dirt', 'Effects/Vehicles/Skid/T_SkidDebug_N',
        'Environments/MonteCarloS2Sisteron/TileableMaterials/MI_SisteronConcrete01',
        'MI_MonBolStreetLampB.uasset', 'MI_lightE.uasset', 'NoPublicSign/SM_NoPublicSignB',
        'ChainlinkFenceA/MI_ChainlinkFenceANet', 'AsphaltMaterial/MI_SaverneAsphalt1')


class StageError(Exception):
    """Why a stage couldn't be made, in words for the player. kind: 'running', 'builder' (not on this PC), 'game' (a build of
    the game it isn't checked with), 'file', 'space', 'cancelled', 'busy' (another being made) or 'step' (a step failed: detail)."""

    def __init__(self, words, kind='step', detail=''):
        super().__init__(words)
        self.kind, self.detail = kind, detail


# ---------------------------------------------------------------------- the file

def is_bundle(path):
    """Whether a file is a stage bundle (a zip with a stage in it)."""
    try:
        with zipfile.ZipFile(path) as z:
            return 'stage/stage.json' in z.namelist()
    except (OSError, zipfile.BadZipFile):
        return False


def about(path):
    """{id, name, km, surface, digest, country} of a .tcacr (its surface: known once it is unpacked, surface_of). Raises StageError('file')."""
    bad = _("%s isn't a stage ACR Daily can read.") % os.path.basename(path)
    try:
        with zipfile.ZipFile(path) as z:
            info = z.getinfo('stage/stage.json')
            if info.file_size > MAX_JSON:
                raise StageError(bad, 'file', 'stage.json: %d bytes' % info.file_size)
            raw = z.read(info)
        j = json.loads(raw)
        if j.get('schema') != 'acrxs/stage-ir' or j.get('version') != 2:
            raise StageError(bad, 'file', 'format %s v%s' % (j.get('schema'), j.get('version')))
        name = re.sub(r'[\x00-\x1f<>"|]', ' ', str(j.get('name') or '')).strip()[:60] or \
            os.path.basename(path).rsplit('.', 1)[0][:60]
        ends = {t.get('type'): float(t['distance']) for t in j.get('timing') or [] if isinstance(t, dict) and 'distance' in t}
        km = (ends['finish'] - ends['start']) / 1000 if 'finish' in ends and 'start' in ends else float(j['length_m']) / 1000
    except (OSError, KeyError, ValueError, TypeError, AttributeError, zipfile.BadZipFile) as e:
        raise StageError(bad, 'file', '%s: %s' % (type(e).__name__, e))
    digest = hashlib.sha256(raw).hexdigest()
    known = CATALOGUE.get(digest[:8])
    return {'id': stage_id(digest), 'name': known[2] if known else name, 'km': round(km, 2), 'surface': 'Tarmac', 'digest': digest,
            'country': known[3] if known else 'Other'}


def surface_of(ir):
    """Tarmac, Gravel or Snow (the game's words: the tyres its menu offers), by what most of the route runs on."""
    try:
        with open(os.path.join(ir, 'stage.json'), encoding='utf-8') as f:
            j = json.load(f)
        n = j.get('route_surface') or {}
        # (the game's own surface it stands for says it: "gravel_tarmacsmooth" drives as smooth tarmac)
        real = {s['code']: str(s.get('acr_physical_material') or s['code']) for s in j.get('surfaces') or []}
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return 'Tarmac'
    by = {'Tarmac': 0, 'Gravel': 0, 'Snow': 0}
    for name, m in n.items():
        low = real.get(name, name).lower()
        k = None if name == 'none' else 'Snow' if 'snow' in low or 'ice' in low else \
            'Tarmac' if re.search('tarmac|asphalt|concrete|cobble', low) and 'gravel' not in low else 'Gravel'
        if k:
            by[k] += m
    return max(by, key=by.get)


def stage_id(digest, used=()):
    """AcrXs<two letters><two digits>x<8 of its digest>: from the file alone, with letters no other set's stages have."""
    n = int(digest[:12], 16)
    while True:
        code = chr(65 + n % 26) + chr(97 + n // 26 % 26)
        own = next((d for d, c in CATALOGUE.items() if c[0] == code), None)
        if code not in TAKEN and code not in used and own in (None, digest[:8]):
            return 'AcrXs%s%02dx%s' % (code, n // 676 % 100, digest[:8])
        n += 1


def spec(a, menu):
    """What the builder is told of a stage (about's a; menu: its folder of pictures)."""
    i, wales = a['id'], 'WalesS4HafrenSouth'
    own = '/Game/AcrXs/Stages/%s/' % i
    return {'Id': i, 'Stage': i, 'SkySection': 'wales', 'Level': own + i,
            'Location': {'Row': i[len('AcrXs'):], 'Template': 'Wales', 'Name': a['name'], 'Description': '%s, %.1f km' % (a['name'], a['km']),
                         'Surface': a['surface'], 'Country': a.get('country') or 'Other', 'GenLogo': True, 'TileArt': os.path.join(menu, 'tile.png')},
            'Track': {'Template': wales, 'Name': a['name']},
            'Variants': [{'Row': i + 'FullForward', 'Template': 'WelesS4HafrenSouthFullForward', 'Name': a['name'],
                          'StageName': a['name'], 'Length': a['km']}],
            'Clone': {'Packages': {'/Game/Levels/' + wales: own + i,
                                   '/Game/Environments/%s/DataAssets/DA_%sBakedData' % (wales, wales): own + 'DA_%sBakedData' % i,
                                   '/Game/Data/Pacenote/Tables/DT_PacenoteHafrenSouthForward': own + 'DT_Pacenote%sForward' % i},
                      'Objects': {wales: i, 'DA_%sBakedData' % wales: 'DA_%sBakedData' % i,
                                  'DT_PacenoteHafrenSouthForward': 'DT_Pacenote%sForward' % i}},
            'Menu': {'Images': True, 'Art': os.path.join(menu, 'art.png'), 'ElevationOffset': 0}}


def pictures(ir, a):
    """Its menu pictures in ir/menu: the picture the file brings (else a plain one), a tile of it, a name plate."""
    from PIL import Image, ImageDraw, ImageFont
    d = os.path.join(ir, 'menu')
    os.makedirs(d, exist_ok=True)
    Image.MAX_IMAGE_PIXELS = 64_000_000
    try:
        with Image.open(os.path.join(d, 'preview.png')) as im:
            art = im.convert('RGB')
    except (OSError, ValueError, Image.DecompressionBombError):
        art = Image.new('RGB', (1920, 1080), (38, 46, 40))
    w, h = art.size
    # the sky and the far corner aside, a wide picture is cropped, never stretched
    k = max(1920 / w, 1080 / h)
    art = art.resize((max(1920, round(w * k)), max(1080, round(h * k))), Image.LANCZOS)
    x, y = (art.width - 1920) // 2, (art.height - 1080) // 2
    art = art.crop((x, y, x + 1920, y + 1080))
    art.save(os.path.join(d, 'art.png'))
    art.crop((660, 0, 660 + 595, 1080)).resize((406, 737), Image.LANCZOS).save(os.path.join(d, 'tile.png'))
    plate = Image.new('RGBA', (485 * 2, 218 * 2), (0, 0, 0, 0))
    g = ImageDraw.Draw(plate)
    for grow, col in ((0, (154, 160, 166, 255)), (4, (255, 255, 255, 255)), (16, (22, 26, 30, 255))):
        g.rounded_rectangle((12 + grow, 60 + grow, 958 - grow, 424 - grow), 44 - grow, fill=col)

    def font(size):
        for f in ('bahnschrift.ttf', 'seguisb.ttf', 'arial.ttf'):
            try:
                return ImageFont.truetype(f, size)
            except OSError:
                continue
        return ImageFont.load_default()
    words, lines = a['name'].upper().split(), []
    size = 92
    while size > 26:
        f, lines, cur = font(size), [], ''
        for wd in words:
            t = (cur + ' ' + wd).strip()
            if cur and g.textlength(t, font=f) > 860:
                lines.append(cur)
                cur = wd
            else:
                cur = t
        lines.append(cur)
        if len(lines) * size * 1.15 <= 300 and all(g.textlength(t, font=f) <= 860 for t in lines):
            break
        size -= 6
    top = 242 - len(lines) * size * 1.15 / 2
    for n, t in enumerate(lines):
        g.text((485, top + (n + 0.5) * size * 1.15), t, font=font(size), fill=(255, 255, 255, 255), anchor='mm')
    plate.resize((485, 218), Image.LANCZOS).save(os.path.join(d, 'logo.png'))
    return d


# ---------------------------------------------------------------------- the builder and the game's own packages

def builder_dir(place=None):
    """The builder's folder: ACR_DAILY_STAGE_BUILDER, else where the app downloads it; None: not on this PC."""
    for d in (place, os.environ.get('ACR_DAILY_STAGE_BUILDER'), dlfolder.path('tools', 'stage-builder')):
        if d and all(os.path.isfile(p) for p in _tools(d).values()):
            return os.path.abspath(d)
    return None


# the builder, as the app downloads it once (tools/stagebuilder/build.ps1 makes it): GitHub's release of it
BUILDER = {'id': 'stage-builder', 'version': '1',
           'zipUrl': 'https://github.com/khanhonthetrack/acr-daily/releases/download/stage-builder-v1/ACR-Daily-stage-builder-1.zip',
           'zip': {'size': 45523986, 'sha256': '389b35aef74613804e35bf1cb1d6257880a321f89015e38f1b43e2c533bcb838'}}


def fetch_builder(say=None, cancel=None):
    """The builder downloaded, checked and unpacked where builder_dir finds it. -> its folder. Raises StageError('builder')."""
    if not BUILDER['zipUrl'] or not BUILDER['zip']['sha256']:
        raise StageError(_("The stage builder isn't on this PC."), 'builder')
    to = dlfolder.path('tools', 'stage-builder')
    try:
        z = community.download(BUILDER, lambda done, total: say and say(_('Getting the stage builder…'), 0.0), cancel)
        shutil.rmtree(to, ignore_errors=True)
        os.makedirs(to)
        with zipfile.ZipFile(z) as f:
            f.extractall(to)
    except (community.CommunityError, OSError, zipfile.BadZipFile) as e:
        raise StageError(_("The stage builder couldn't be downloaded: %s") % e, 'builder', str(e))
    if not builder_dir(to):
        raise StageError(_("The stage builder isn't on this PC."), 'builder')
    return to


def _tools(d):
    return {'ref': os.path.join(d, 'bin', 'acr-ref.exe'), 'additive': os.path.join(d, 'bin', 'acr-additive.exe'),
            'retoc': os.path.join(d, 'retoc.exe'), 'visuals': os.path.join(d, 'config', 'visuals.toml')}


def default_work(game):
    return os.path.join(os.path.dirname(stagelist.work_dir(game)), 'tcacr')


def clear(game, work=None):
    """What a build left in the work folder and nothing needs any more: the links to the game's files an app before 0.2.35 kept
    there (Build.done), and whatever one cut short left. Not while one runs."""
    if not game or not _building.acquire(blocking=False):
        return
    try:
        work = work or default_work(game)
        for n in os.listdir(work) if os.path.isdir(work) else ():
            if n not in KEPT:
                shutil.rmtree(os.path.join(work, n), ignore_errors=True)     # (folders only: the builder makes no files there)
    except OSError:
        pass
    finally:
        _building.release()


def reason(said, code):
    """Why a step stopped, of the lines it wrote: the first check that failed ("FAIL ..."; the ones that passed come after it
    too: a player was told "PASS pacenote rows: ...", 28 Dec 2026), else its error, else its last word."""
    fail = next((x[5:].strip() for x in said if x.startswith('FAIL ')), None)
    if fail:
        return fail
    why = next((x for x in said if 'Exception' in x or x.lower().startswith('error')), None)
    return why or next((x for x in reversed(said) if not x.startswith('PASS ')), 'exit %s' % code)


# the builder's check of how much of the file's ground got into the stage: "... <read back> of <in the file> in the IR"
_GROUND = re.compile(r'DR2 triangles (\d+) of (\d+) in the IR')


def own_visuals(src, to):
    """The builder's visuals.toml with that check only noted, not failing: it wants 60 % of the file's ground, and a stage with
    much land far away has less within reach of its road (Czarna Góra, 28 Dec 2026: 49 %, the nearest left out 424 m away).
    ground_kept looks at it instead. A builder whose file reads otherwise: its own, as it is."""
    with open(src, encoding='utf-8') as f:
        s = f.read()
    with open(to, 'w', encoding='utf-8') as f:
        f.write(re.sub(r'(?m)^advisory = \[', lambda m: m.group() + r'"^DR2 triangles \d+ of \d+ in the IR", ', s, count=1))
    return to


def ground_kept(said, report):
    """Whether all of the file's ground is either in the stage, read back from it, or was left out as further than the game's
    physics reach round the route (the road's own ground has checks of its own: every metre of it)."""
    m = next((m for m in map(_GROUND.search, said) if m), None)
    try:
        with open(report, encoding='utf-8') as f:
            b = json.load(f)['baked']
        kept, cut = int(b['dr2_triangles']), int(b['dr2_cropped'])
    except (OSError, ValueError, KeyError, TypeError):
        return False
    # (the file's own count is its maker's word: a little off is no reason to refuse it)
    return bool(m) and 0 < kept == int(m[1]) and kept + cut >= 0.99 * int(m[2])


class Build:
    """One run of the builder. say(words, share done 0..1); cancel() stops it; done() when it is over."""

    def __init__(self, game, builder=None, work=None, say=None):
        self.game, self.say_ = game, say or (lambda _w, _f=None: None)
        self.stopped = threading.Event()
        self.dir = builder_dir(builder) or fetch_builder(self.say, self.stopped.is_set)
        self.usmap = stagelist.mappings(game)
        self.version = community.game_build(game)
        if not self.usmap:
            raise StageError(_("Stages can't be built for this version of the game yet."), 'game', 'build %s' % self.version)
        self.t = _tools(self.dir)
        self.work = work or default_work(game)
        self.log_path = os.path.join(self.work, 'build.log')
        self.proc = None
        self.linked = False
        os.makedirs(self.work, exist_ok=True)

    def done(self):
        """The build over, however it went: the links to the game's containers go. They take no room, but looked like a second
        copy of the game, 24 GB (a player, 28 Dec 2026), and would become one: the game updated, each keeps its old file."""
        self.linked = False
        shutil.rmtree(self.vanilla, ignore_errors=True)

    def say(self, words, share=None):
        if self.stopped.is_set():
            raise StageError(_('Stopped.'), 'cancelled')
        self.say_(words, share)

    def cancel(self):
        self.stopped.set()
        p = self.proc
        if p and p.poll() is None:
            p.kill()

    def run(self, *args):
        """One of the builder's programs -> the lines it wrote."""
        if self.stopped.is_set():
            raise StageError(_('Stopped.'), 'cancelled')
        env = dict(os.environ, ACR_GAME_DIR=self.vanilla, ACR_USMAP=self.usmap, DOTNET_gcServer='0')
        with open(self.log_path, 'ab') as log:
            log.write(('\n> %s\n' % ' '.join(str(a) for a in args)).encode('utf-8', 'replace'))
            log.flush()
            at = log.tell()
            try:
                # (below normal: the PC stays usable, and a game in front of it keeps its frames)
                self.proc = subprocess.Popen([str(a) for a in args], stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT,
                                             env=env, cwd=self.work, creationflags=NO_WINDOW | (0x4000 if os.name == 'nt' else 0))
                quiet = setupprogress.Quiet()
                while self.proc.poll() is None:
                    if quiet.hung(os.fstat(log.fileno()).st_size):
                        setupprogress.end(self.proc)
                        self.proc.wait()
                        raise StageError(_("The stage couldn't be built: %s") % _('%s stopped answering.') % os.path.basename(str(args[0])), 'step')
                    time.sleep(0.1)
                code = self.proc.wait()
            except OSError as e:
                raise StageError(_("The stage couldn't be built: %s") % e, 'step', str(e))
            finally:
                self.proc = None
        if self.stopped.is_set():
            raise StageError(_('Stopped.'), 'cancelled')
        with open(self.log_path, 'rb') as f:
            f.seek(at)
            said = [x.strip() for x in f.read().decode('utf-8', 'replace').splitlines() if x.strip()]
        if code:
            raise StageError(_("The stage couldn't be built: %s") % reason(said, code)[:300], 'step',
                             '\n'.join([x for x in said if x.startswith('FAIL ')][:12] + said[-12:]))
        return said

    @property
    def vanilla(self):
        return os.path.join(self.work, 'vanilla')

    @property
    def legacy(self):
        return os.path.join(self.work, 'legacy')

    def host(self):
        """The game's own containers in a folder with no mods beside them (links, for as long as this build runs: done()), and
        the packages the builder starts from read out of them: once a build of the game."""
        paks = stagelist._paks(self.game)
        stock = sorted(n for n in os.listdir(paks) if n.lower().endswith(EXTS) and stagelist._STOCK.match(n.rsplit('.', 1)[0]))
        mark = {'version': VERSION, 'build': self.version, 'host': HOST,
                'files': [[n, os.path.getsize(os.path.join(paks, n))] for n in stock if n.endswith('.utoc')]}
        mark = json.loads(json.dumps(mark))
        stamp = os.path.join(self.legacy, 'made.json')
        if not self.linked:
            self.link(paks, stock)
        cpu.plain_oodle(os.path.dirname(os.path.dirname(self.t['ref'])), os.path.join(self.vanilla, 'acr', 'Content', 'Paks'))
        try:
            with open(stamp, encoding='utf-8') as f:
                if json.load(f) == mark:
                    return
        except (OSError, ValueError):
            pass
        self.say(_("Reading the game's files…"), 0.02)
        shutil.rmtree(self.legacy, ignore_errors=True)
        to = os.path.join(self.vanilla, 'acr', 'Content', 'Paks')
        filters = [x for f in HOST for x in ('--filter', f)]
        self.run(self.t['retoc'], 'to-legacy', '--version', 'UE5_6', '--no-shaders', *filters, to, self.legacy)
        self.run(self.t['ref'], 'export', 'acr/Content/Data/Gameplay/PhysicalMaterials/DA_PhysMaterialsMappingCommon.uasset',
                 '--game', self.vanilla, '--out', os.path.join(self.legacy, 'DA_PhysMaterialsMappingCommon.json'))
        with open(stamp, 'w', encoding='utf-8') as f:
            json.dump(mark, f)

    def link(self, paks, stock):
        shutil.rmtree(self.vanilla, ignore_errors=True)
        to = os.path.join(self.vanilla, 'acr', 'Content', 'Paks')
        os.makedirs(to)
        for n in stock:
            try:
                os.link(os.path.join(paks, n), os.path.join(to, n))
            except OSError:
                raise StageError(_("The stage couldn't be built: %s") % _("its folder isn't on the game's drive"), 'space')
        self.linked = True

    def stage(self, path, a):
        """The .tcacr's container made -> (the folder its files are in, its spec)."""
        if shutil.disk_usage(self.work).free < MIN_FREE:
            raise StageError(_('Not enough space on the drive of the game: it needs %s.') % community.size_text(MIN_FREE), 'space')
        i, own = a['id'], os.path.join(self.work, a['id'])
        shutil.rmtree(own, ignore_errors=True)
        os.makedirs(own)
        ir, mod, whole, out = (os.path.join(own, n) for n in ('ir', 'mod', 'overlay', 'stage'))
        cfg = lambda n: os.path.join(self.dir, 'config', n)  # noqa: E731
        self.host()
        self.say(_('Unpacking…'), 0.15)
        self.run(self.t['ref'], 'tc-import', '--in', path, '--out', ir)
        a['surface'] = surface_of(ir)
        s = spec(a, pictures(ir, a))
        self.say(_('Building the stage…'), 0.25)
        report = os.path.join(own, 'report.json')
        visuals = own_visuals(self.t['visuals'], os.path.join(own, 'visuals.toml'))
        said = self.run(self.t['ref'], 'stage-build', '--ir', ir, '--legacy', self.legacy, '--out', mod, '--report', report,
                        '--surface-registry', os.path.join(self.legacy, 'DA_PhysMaterialsMappingCommon.json'), '--additive', '1',
                        '--package-root', '/Game/AcrXs/Stages/' + i, '--objects', cfg('object-collision.toml'),
                        '--pacenote-map', cfg('pacenote-map.toml'), '--respawn', 'relay', '--scenery', cfg('scenery.toml'),
                        '--scenery-actor-hidden', '1', '--visuals', visuals, '--visuals-dr2', '1', '--tc-visuals', '1',
                        '--sky', cfg('sky.toml'), '--sky-section', 'wales', '--bounds', '1', '--own-baked', 'fresh', '--game-props', '1',
                        '--game-props-cells', os.path.join(self.legacy, *CELLS.split('/')))
        if not ground_kept(said, report):
            raise StageError(_("The stage couldn't be built: %s") % 'some of its ground is missing', 'step',
                             '\n'.join(x for x in said if _GROUND.search(x)))
        self.say(_('Building the stage…'), 0.75)
        for rel in ('Levels/WalesS4HafrenSouth.umap', 'Levels/WalesS4HafrenSouth.uexp', 'Levels/WalesS4HafrenSouth',
                    'Environments/WalesS4HafrenSouth/DataAssets', 'Data/Pacenote/Tables'):
            src, dst = (os.path.join(b, 'acr', 'Content', *rel.split('/')) for b in (self.legacy, whole))
            if os.path.isdir(src):
                shutil.copytree(src, dst, dirs_exist_ok=True)
            elif os.path.isfile(src):
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                shutil.copy2(src, dst)
        made = os.path.join('acr', 'Content', 'AcrXs', 'Stages', i)
        os.makedirs(os.path.join(out, made))
        for sub in ('Tex', 'Mat', 'Mesh', 'Fx'):             # (named as the stage's own already)
            if os.path.isdir(os.path.join(mod, made, sub)):
                shutil.move(os.path.join(mod, made, sub), os.path.join(out, made, sub))
        shutil.copytree(mod, whole, dirs_exist_ok=True)
        names = [x for k, flag in (('Packages', '--map'), ('Objects', '--object')) for p, q in s['Clone'][k].items()
                 for x in (flag, '%s=%s' % (p, q))]
        self.run(self.t['additive'], 'relocate', '--legacy', whole, '--out', out, *names)
        cells = os.path.join(out, made, i, '_Generated_')
        for n in os.listdir(cells):
            if n.split('.')[0] != KEEP_CELL:
                os.remove(os.path.join(cells, n))
        self.run(self.t['ref'], 'own-level', '--level', os.path.join(out, made, i + '.umap'), '--cell', KEEP_CELL,
                 '--game', self.vanilla, '--report', os.path.join(own, 'own-level.json'))
        self.run(self.t['additive'], 'menu-assets', '--ir', ir, '--id', i, '--legacy', self.legacy, '--out', out,
                 '--preview', os.path.join(own, 'menu-preview'), '--art', s['Menu']['Art'])
        for d in (mod, whole):
            shutil.rmtree(d, ignore_errors=True)
        self.say(_('Packing…'), 0.88)
        dist = os.path.join(own, 'dist')
        os.makedirs(dist)
        self.run(self.t['retoc'], 'to-zen', '--version', 'UE5_6', out, os.path.join(dist, stem(i) + '.utoc'))
        shutil.rmtree(out, ignore_errors=True)
        # (kept for the list, made again as stages come and go: its spec and menu pictures)
        keep = os.path.join(self.work, 'specs', i)
        shutil.rmtree(keep, ignore_errors=True)
        os.makedirs(keep)
        for n in ('tile.png', 'art.png', 'logo.png'):
            shutil.copy2(os.path.join(ir, 'menu', n), keep)
        s = spec(a, keep)
        shutil.copytree(ir, os.path.join(keep, 'ir'), ignore=shutil.ignore_patterns('render', 'textures', '*.glb', 'menu'))
        with open(os.path.join(keep, 'spec.json'), 'w', encoding='utf-8') as f:
            json.dump(s, f, indent=1)
        shutil.rmtree(ir, ignore_errors=True)
        return dist, s

    def registry(self, ids):
        """The stage list of these stages -> the folder its files are in (None: no stages)."""
        own = os.path.join(self.work, 'registry')
        shutil.rmtree(own, ignore_errors=True)
        if not ids:
            return None
        self.host()
        self.say(_('Making the stage list…'), 0.96)
        reg, dist, logos, irs = (os.path.join(own, n) for n in ('mod', 'dist', 'logos', 'ir'))
        for d in (dist, logos, irs):
            os.makedirs(d)
        files = []
        for i in ids:
            keep = os.path.join(self.work, 'specs', i)
            files.append(os.path.join(keep, 'spec.json'))
            shutil.copy2(os.path.join(keep, 'logo.png'), os.path.join(logos, i[len('AcrXs'):] + '.png'))
            shutil.copytree(os.path.join(keep, 'ir'), os.path.join(irs, i))
        self.run(self.t['additive'], 'registry', '--legacy', self.legacy, '--out', reg, '--ir-root', irs, *files)
        self.run(self.t['additive'], 'menu-locations', '--legacy', self.legacy, '--out', reg, '--art-dir', logos, '--logo-dir', logos, *files)
        self.run(self.t['retoc'], 'to-zen', '--version', 'UE5_6', reg, os.path.join(dist, REGISTRY + '.utoc'))
        return dist


def stem(ident):
    return PREFIX + ident[len('AcrXs'):].lower() + '_P'


# ---------------------------------------------------------------------- in the game

def installed(game):
    """{id: {name, km, surface, digest, files, at, build}} of the stages put in here."""
    try:
        with open(os.path.join(community.mods_dir(game), RECORD), encoding='utf-8') as f:
            d = json.load(f)
        return {k: v for k, v in d.items() if isinstance(v, dict) and v.get('files')} if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def item_of(rec):
    """The catalogue's item a stage's record is of, or None."""
    rec = rec or {}
    return rec.get('item') or CATALOGUE.get(str(rec.get('digest'))[:8], (None, None))[1]


def of_item(game, item):
    """The stages put in that are a catalogue item's, whichever way they went in: installed()'s, of it."""
    return {k: r for k, r in installed(game).items() if item_of(r) == item}


def status(game, item, man, build):
    """A catalogue item's (community.status): 'installed', 'update' (an older version of it, or made for another build of the
    game), 'wait' or 'install'."""
    have = of_item(game, item)
    fits = not man.get('acrBuild') or not build or str(man['acrBuild']) == str(build)
    now = have.get(man['tcacr'])
    if now and (not build or str(now.get('build')) == str(build)):
        return 'installed'
    return ('update' if have else 'install') if fits else 'wait'


def _save(game, d):
    p = os.path.join(community.mods_dir(game), RECORD)
    if not d:
        community._rm(p)
        return
    with open(p + '.tmp', 'w', encoding='utf-8') as f:
        json.dump(d, f, indent=1)
    os.replace(p + '.tmp', p)


def _put(game, dists):
    """The containers' files (folders) into ~mods, over older ones of the same name, the .utoc of each last."""
    mods = community.mods_dir(game)
    os.makedirs(mods, exist_ok=True)
    names = []
    for d in dists:
        for x in EXTS:                                       # (.utoc last: without it the game doesn't see the others)
            for n in sorted(os.listdir(d)):
                if n.endswith('.' + x):
                    names.append((os.path.join(d, n), n))
    if community.game_running():
        raise StageError(_('Close Assetto Corsa Rally first, then drop it again.'), 'running')
    try:
        for src, n in names:
            if n.endswith('.utoc'):
                community._rm(os.path.join(mods, n))
        for src, n in names:
            shutil.move(src, os.path.join(mods, n + '.part'))
        for _src, n in names:
            os.replace(os.path.join(mods, n + '.part'), os.path.join(mods, n))
    except OSError as e:
        for _src, n in names:
            community._rm(os.path.join(mods, n + '.part'))
        raise StageError(_("Couldn't put it in the game: %s") % e, 'files', str(e))
    return [n for _s, n in names]


def _alone(wait):
    """One at a time: the next one waits for the one going on, or (REMOVE: the window would stand still for minutes) says so."""
    def of(f):
        @functools.wraps(f)
        def go(*args, **kw):
            if not _building.acquire(blocking=wait):
                raise StageError(_('Wait until the stages being made are done.'), 'busy')
            try:
                return f(*args, **kw)
            finally:
                _building.release()
        return go
    return of


@_alone(wait=True)
def install(game, path, say=None, builder=None, work=None, hold=None, item=None):
    """A .tcacr built and put into the game. -> its record. hold: called with the Build (to cancel it). item: the catalogue
    item it is (an older version of that one goes once this one is in)."""
    if not game:
        raise StageError(_("Assetto Corsa Rally isn't found on this PC."), 'game')
    if community.game_running():
        raise StageError(_('Close Assetto Corsa Rally first, then drop it again.'), 'running')
    a = about(path)
    have = installed(game)
    if a['id'] not in have:
        a['id'] = stage_id(a['digest'], {k[5:7] for k in have})
    b = Build(game, builder, work, say)
    if hold:
        hold(b)
    began = time.time()
    try:
        dist, _s = b.stage(path, a)
        ids = sorted({k for k in have if os.path.isfile(os.path.join(b.work, 'specs', k, 'spec.json'))} | {a['id']})
        reg = b.registry(ids)
        b.say(_('Installing…'), 0.99)
        d = dict(have)
        d[a['id']] = dict(a, files=[stem(a['id']) + '.' + x for x in EXTS], at=int(began), build=b.version, **({'item': item} if item else {}))
        _save(game, d)                                       # (before the files: whatever went in can be taken out)
        try:
            _put(game, [dist, reg])
        except StageError:
            if a['id'] not in have:
                _save(game, have)
            raise
        for k in of_item(game, item) if item else ():
            if k != a['id']:
                remove(game, k, builder, work)
        return dict(d[a['id']], id=a['id'], seconds=round(time.time() - began))
    finally:
        b.done()
        for n in (a['id'], 'registry'):
            shutil.rmtree(os.path.join(b.work, n), ignore_errors=True)


@_alone(wait=False)
def remove(game, ident, builder=None, work=None):
    """One of them out of the game, the stage list made again without it."""
    from . import stageswitch
    if community.game_running():
        raise StageError(_('Close the game first.'), 'running')
    d = installed(game)
    if ident not in d:
        return
    left = sorted(k for k in d if k != ident)
    reg = None
    if left:                                                 # (made first: if it can't be, all stays as it was)
        b = Build(game, builder, work)
        try:
            reg = b.registry(left)
        finally:
            b.done()
    mods = community.mods_dir(game)
    gone = list(d[ident]['files']) + ([] if left else [REGISTRY + '.' + x for x in EXTS])
    for n in gone:
        if os.path.basename(n) == n and n.lower().startswith(PREFIX):
            for p in (n, n + stageswitch.OFF):
                try:
                    os.remove(os.path.join(mods, p))
                except FileNotFoundError:
                    pass
                except OSError:
                    raise StageError(_("Couldn't take out %s.") % n, 'files')
    d.pop(ident)
    _save(game, d)
    if reg:
        _put(game, [reg])
    # (what was kept to make it, and with none left the game's packages read too: never the game's own files, links to them)
    work = work or default_work(game)
    for n in (os.path.join('specs', ident), 'registry') if left else ('',):
        shutil.rmtree(os.path.join(work, n), ignore_errors=True)
