"""Community content (the COMMUNITY page, communityui.py): tracks and cars made by the community, installed into
the game in one click and taken out again.

The server lists them (GET /api/community, server src/community.js): three categories, each item with a manifest on
GitHub (its release) that says what its package is:

    {"id": "acrdaily-london", "version": "1", "acrBuild": "25170642",
     "zip": {"name": "ACRDaily-London-1.zip", "size": 812345678, "sha256": "..."},
     "files": [{"name": "zz_acrxs_....pak", "size": ..., "sha256": "..."}, ...]}

The zip sits next to the manifest. Its files go into <game>\\acr\\Content\\Paks\\~mods (the folder the game loads mods
from), flat, each checked against its SHA-256; ~mods\\ACRDaily-community.json lists what was put there, so taking an
item out removes exactly that. A package can also be built on the PC: from deltas against the game's own files
(manifest 'assemble': ACR DAILY London, assemble()) or by its author's kit (manifest 'kit': Hattori Rally's Lousã,
build_kit()), or from a stage file, a .tcacr (manifest 'tcacr': the stage's id; build_stage(), tcstage.py).

The ACR build: a track converted with acr-extrastages brings a menu registry built against one build of the game, and
after a game update a stale registry hides the game's own rows (acr-extrastages docs/additive-plan.md). So an item
is installed only on the build it was made for, and guard() takes it out again when the game has been updated (a
package for the new build then comes as an update). The build is the one Steam installed
(steamapps\\appmanifest_3917090.acf, "buildid").

The game holds its .pak files open while it runs: installing and removing wait until it is closed.

Stages from other tools (the test builds: an item's `install`):
  'manager'  Sando Rally's original stages (sandorally.com): their licence lets them be downloaded only from there and
             never repacked, and only Sando's own Stage Manager may install them (it builds the game's stage list from
             the player's own game files). So INSTALL downloads the official zip (the item's `download`: its address,
             size and SHA-256), checks it, unpacks it in the app's folder and opens the manager, where the player
             installs it; the unpacked download stays for the manager (updates, pace notes, removing) until the player
             lets it go.
             A car (kind 'car': JJ SimLab's Mitsubishi Evo VIII) comes the same way, from its maker's own release, and
             its maker's installer puts it in (it backs up the player's saves and settings first); the app only opens
             it, and finds the car in the game by its files (the item's `carSets`, `carFiles`, in Paks: car_version).
  'link'     stages a tool makes on the player's PC: only a link to the tool (its `page`, or its `tools`).
  'export'   a stage made on the player's PC from their own copy of another game (WRC Generations', by Stage Exporter,
             the catalogue's `tools`): INSTALL runs the tool for it, REMOVE takes it out (stageexport.py).
Either way, what is in the game is read from the game's packages themselves (stage_packs): a stage's package lists
its pace notes as DT_Pacenote<stage id> (Sando's Chile BioBio: DT_PacenoteSandoChlBioFull), so the stages each
package carries are known whatever its file is called. The game has one stage list: each tool that adds stages
(acr-extrastages for ACR DAILY London, Sando's Stage Manager, Stage Exporter) writes its own, so only one tool's stages
show at a time (Sando's and Stage Exporter's notes say so); pack_groups() names the tools whose stages are in
the game, and the page warns when there are more than one. Nothing here moves another tool's files.
"""
import contextlib
import functools
import glob
import hashlib
import json
import os
import re
import shutil
import subprocess
import threading
import time
import unicodedata
import urllib.error
import urllib.request
import zipfile

from . import USER_AGENT, acrlauncher, dlfolder, settings, setupprogress
from .i18n import _
from .saveslot import STEAM_APP

INSTALLED = 'ACRDaily-community.json'
CHUNK = 1 << 20


def support_of(it):
    """An item's support link as {name, url}: the catalogue sent JJ SimLab's car's as a bare address (11 Dec 2026),
    which broke the CARS page ('str' object has no attribute 'get'); a string is taken as its address."""
    sup = it.get('support')
    if isinstance(sup, str):
        return {'name': 'YouTube' if 'youtube.' in sup else 'web', 'url': sup}
    return sup if isinstance(sup, dict) else {}


class CommunityError(Exception):
    """kind: 'nogame', 'running', 'build', 'download', 'checksum', 'clash', 'files', 'manifest', 'page' (only a
    browser downloads it: detail, its page), 'changed' (a driver's mod: the file at its link isn't the approved one any
    more; detail, its page)."""

    def __init__(self, kind, detail=''):
        super().__init__(detail or kind)
        self.kind = kind
        self.detail = detail


# ---------------------------------------------------------------------- the game


# A package built on the PC from the game's own files (its manifest's 'assemble': the package holds only the stage's
# own files and deltas against the game's, put together with its tool): assemble() below (status 'newer' when off).
ASSEMBLES = True


def mods_dir(game):
    """The folder the game loads mod packages from."""
    return os.path.join(game, 'acr', 'Content', 'Paks', '~mods')


def game_build(game):
    """The game's build id as Steam installed it ('25170642'), or None. The game's folder is
    <library>\\steamapps\\common\\<name>: its app manifest is <library>\\steamapps\\appmanifest_<app>.acf."""
    if not game:
        return None
    steamapps = os.path.dirname(os.path.dirname(os.path.normpath(game)))
    try:
        with open(os.path.join(steamapps, 'appmanifest_%d.acf' % STEAM_APP), encoding='utf-8', errors='replace') as f:
            m = re.search(r'"buildid"\s+"(\d+)"', f.read())
    except OSError:
        return None
    return m.group(1) if m else None


def game_running():
    """Whether the game is running (always False away from Windows)."""
    try:
        from .modinstall import _game_pids, _kernel32
        return bool(_game_pids(_kernel32()))
    except Exception:
        return False


# ---------------------------------------------------------------------- what is installed

def installed(game):
    """{item id: {version, acrBuild, files: [names], at}} from ~mods\\ACRDaily-community.json ({} if none)."""
    try:
        with open(os.path.join(mods_dir(game), INSTALLED), encoding='utf-8') as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


_kept = {}                       # game -> [the record's (time, size), what it says] (record); its ~mods -> [folders' times, when, sizes]
SIZES_S = 2.0


def record(game):
    """installed(), read again only when its file changed. Only to be looked at: DOWNLOADS asks for every row twice a second."""
    try:
        st = os.stat(os.path.join(mods_dir(game), INSTALLED))
        key = (st.st_mtime_ns, st.st_size, st.st_ino)
    except OSError:
        key = None
    k = _kept.get(game)
    if k is None or k[0] != key:
        k = _kept[game] = [key, installed(game)]
    return k[1]


def _sizes(game, fresh=True):
    """{a container's name in small letters: the sizes it has under ~mods}. fresh False: as looked at up to SIZES_S ago, unless a
    folder changed since (the window looked through ~mods for every track of the list, each time it drew it: 0.3 s, 30 Dec 2026)."""
    top, now = mods_dir(game), time.monotonic()

    def times(folders):
        try:
            return [os.stat(d).st_mtime_ns for d in folders]
        except OSError:
            return None
    k = _kept.get(top)
    if not fresh and k and now - k[2] < SIZES_S and times(k[0]) == k[1]:
        return k[3]
    folders, out = [], {}
    for d, _dirs, files in os.walk(top):
        folders.append(d)
        for n in files:
            if n.lower().endswith('.ucas'):
                try:
                    out.setdefault(n.lower(), set()).add(os.path.getsize(os.path.join(d, n)))
                except OSError:
                    pass
    _kept[top] = (folders, times(folders), now, out)
    return out


def changes_mods(fn):
    """A function(game, ...) that puts files into ~mods or takes them out: what was looked at before it is forgotten. By the folder's time alone a
    file that came and went within one tick of the clock was still there for SIZES_S (the build of 31 Dec 2026)."""
    @functools.wraps(fn)
    def done(game, *a, **k):
        try:
            return fn(game, *a, **k)
        finally:
            _kept.pop(game, None)
            if game:
                _kept.pop(mods_dir(game), None)
    return done


@changes_mods
def _save_installed(game, d):
    path = os.path.join(mods_dir(game), INSTALLED)
    if not d:
        try:
            os.remove(path)
        except OSError:
            pass
        return
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path + '.tmp', 'w', encoding='utf-8') as f:
        json.dump(d, f, indent=1)
    os.replace(path + '.tmp', path)


def status(item, man, game, build=None, packs=None, env=None):
    """What the item's card says and offers (packs: stage_packs(), for an item of another tool's: what is in the game;
    None, not looked at yet, reads as not installed; env: stageexport.environment(), for a stage made on this PC: None,
    not looked at yet, reads as all there):
      'nogame'      the game isn't found
      'unavailable' no package yet (no manifest)
      'install'     not installed, its package fits this game
      'installed'   installed and up to date
      'update'      installed, a newer package fits this game; or items it takes the place of are in (manifest
                    'replaces': replaced())
      'wait'        its package is for another build of the game (an update of it is coming)
      'newer'       its package is built on this PC from the game's own files (manifest 'assemble': deltas against
                    them and retoc), which this app doesn't do yet: nothing is downloaded (ACR DAILY London from its
                    version 8, 13 Nov 2026)
      an item of another tool's (`install` 'manager' or 'link'):
      'installed'   some of its stages are in the game's packages (a car, kind 'car': its files: car_in_game)
      'update'      (manager) in the game at a version its manager says is older than the catalogue's download
                    (manager_version; a car: the version its files are of, car_version): UPDATE downloads that and its
                    manager installs it
      'ready'       (manager) downloaded and unpacked here: its manager installs it
      'install'     (manager) not downloaded yet
      'link'        (link) not in the game: the tool makes it on the player's PC
      a stage made on the player's PC (`install` 'export': WRC Generations' by Stage Exporter, stageexport.py):
      'installed'   in the game's packages
      'update'      in the game, made by another Stage Exporter than the catalogue's (env 'made' / 'payload'): UPDATE
                    makes it again
      'nowrcg'      WRC Generations isn't found on this PC (it is made from the player's own copy)
      'notool'      Sando's Stage Export Tool isn't found on this PC, nor its zip, and the catalogue has no copy of it to
                    download (env 'toolUrl'; Sando no longer offers it: the player shows it, if they have it)
      'cantmake'    the tool couldn't convert something in it (env 'failed': stageexport.cant_make_in): left out of
                    INSTALL ALL; its own INSTALL tries again
      'install'     ready to be made
      one the app doesn't install (`install` 'launcher', server src/poolmods.js):
      'installed'   in the game, whoever put it there
      'launcheroff' on this PC, switched off in ACR Launcher (acrlauncher.py)
      'launcher'    in ACR Launcher's mod library: that installs it
      'maker'       only its maker has it (their page, when it is known)
    """
    if not game:
        return 'nogame'
    if item.get('install') == 'export':
        if stages_in_game(item, packs):
            want, by = (env or {}).get('payload'), ((env or {}).get('made') or {}).get(item.get('slug'))
            return 'update' if want and by and by != want else 'installed'
        if env is not None and not env.get('wrcg'):
            return 'nowrcg'
        if env is not None and not env.get('tool') and not env.get('toolZip') and not env.get('toolUrl'):
            return 'notool'
        if env is not None and item.get('slug') in (env.get('failed') or {}):
            return 'cantmake'
        return 'install'
    if item.get('install') == 'manager' and item.get('kind') == 'car':
        have = car_version(item, game)
        if have is not None:
            return 'update' if man and have and older(have, man['version']) else 'installed'
        return 'ready' if man and manager_exe(man) else 'install'
    if item.get('install') == 'launcher':
        if (car_in_game(item, game) if item.get('kind') == 'car' else stages_in_game(item, packs)) and not was_ours(item, game):
            return 'installed'
        if acrlauncher.switched_off(game, item):
            return 'launcheroff'
        return 'launcher' if item.get('library') else 'maker'
    if item.get('install') in ('manager', 'link'):
        if stages_in_game(item, packs):
            have = manager_version(man) if item['install'] == 'manager' else None
            return 'update' if have and older(have, man['version']) else 'installed'
        if item['install'] == 'link':
            return 'link'
        return 'ready' if man and manager_exe(man) else 'install'
    build = build or game_build(game)
    if item.get('mod'):
        from . import drivermods
        return drivermods.status(game, item, man, build)
    if man and man.get('tcacr'):
        from . import tcstage
        return tcstage.status(game, item['id'], man, build)
    have = record(game).get(item['id'])
    if not man:
        return 'installed' if have else 'unavailable'
    if man.get('assemble') and not ASSEMBLES:
        return 'installed' if have else 'newer'
    fits = not man.get('acrBuild') or not build or str(man['acrBuild']) == str(build)
    if have and str(have.get('version')) == str(man.get('version')) and fits:
        return 'installed' if extras_there(game, man) else 'update'
    # (another version of the same car in the game, the player's choice of the two (`swap`): INSTALL changes to this one)
    old = replaced(game, man) and not (man.get('replaces') or {}).get('swap')
    if fits and not have and not old and copy_in(game, man, fresh=False):     # (the very same files, put in by another tool or by hand)
        return 'installed'
    if fits and not have and not old and item.get('kind') == 'car' and car_sets(item):     # (an older one, by its maker's own installer)
        old = car_in_game(item, game)
    return ('update' if have or old else 'install') if fits else 'wait'


def was_ours(item, game):
    """The items of ours in the game that ACR Launcher has now instead (the server's `was`: Semetín, from 7 Jan 2027, with another
    road). They count as not installed, and go when ACR Launcher is opened for the new one."""
    ids = item.get('was') or ()
    have = installed(game) if ids and game else {}
    return [i for i in ids if i in have]


def replaced(game, man):
    """The items installed that this package takes the place of (manifest 'replaces': {items: [ids], files: [the names
    of their files]}): Neyte's Rallye du Touquet pack has new versions of the three stages he put out one by one, under
    the same names in the game, so both can't be in it (22 Dec 2026)."""
    ids = ((man or {}).get('replaces') or {}).get('items') or ()
    have = installed(game) if ids else {}
    return [i for i in ids if i in have]


def copy_in(game, man, fresh=True):
    """Whether the package is in the game without us: its very containers (name and size) in a folder of ~mods, as ACR
    Launcher keeps its mods (Semetín 0.9.0, its "Barum Rally Zlín", 30 Dec 2026). Put in by us too, the game would have it twice."""
    want = {str(f['name']).lower(): int(f.get('size') or 0) for f in (man or {}).get('files') or () if str(f.get('name')).lower().endswith('.ucas')}
    if not game or not want or not all(want.values()):
        return False
    there = _sizes(game, fresh)
    return all(size in there.get(n, ()) for n, size in want.items())


def older_files(game, man):
    """Files of the items it takes the place of, and other copies of its own, that the player or another tool put in: anywhere
    under ~mods, as the zips and ACR Launcher have them in a folder of their own. [path from ~mods]"""
    from .stageswitch import OFF
    names = {n.lower() for n in ((man or {}).get('replaces') or {}).get('files') or ()}
    names |= {str(f['name']).lower() for f in (man or {}).get('files') or ()}
    if not names:
        return []
    ours = {n.lower() for it in installed(game).values() for n in it.get('files', [])}
    top, out = mods_dir(game), []
    for d, _dirs, files in os.walk(top):
        for n in files:
            low = (n[:-len(OFF)] if n.endswith(OFF) else n).lower()
            if low in names and not (d == top and low in ours):
                out.append(os.path.relpath(os.path.join(d, n), top))
    paks = os.path.dirname(top)                          # (Paks itself: where Albert Palahí's own installer puts his demo)
    try:
        out += [os.path.relpath(os.path.join(paks, n), top) for n in os.listdir(paks)
                if (n[:-len(OFF)] if n.endswith(OFF) else n).lower() in names]
    except OSError:
        pass
    return sorted(out)


def requires_ok(item_id, game=None, stage_id=None, packs=None):
    """Whether an item a stage needs (its `requires`) is installed (and for this game's build): this app's own record
    of it (London, Lousã), else, for a stage another tool puts in the game (Stage Exporter's WRC Generations stages,
    Sando Rally's: never in that record), the stage itself in the game's packages (packs: stage_packs(), looked at
    when not given)."""
    game = game or _game()
    if not game:
        return False
    have = installed(game).get(item_id)
    if have:
        build = game_build(game)
        return not have.get('acrBuild') or not build or str(have['acrBuild']) == str(build)
    if not stage_id:
        return False
    if packs is None:
        packs = stage_packs(game, [stage_id])
    # (a package may call its stage <id>Forward where the server says <id>FullForward: read as stages_in_game does. Before,
    # DRIVE asked to install Goworów and Spalona again, already in the game: 22 Dec 2026)
    want = _stage_keys(stage_id)
    return any(want & _stage_keys(s) for ids in packs.values() for s in ids)


def old_road(game, man):
    """Whether the copy in the game is from before its road was changed (the package's `roadSince`: the first version with
    the road as it is now): a run on it would be on another road than everyone else's (SKNN's Olecko moved up to 14 m in
    its version 4, within what judge.py allows, 25 Dec 2026). One put in by hand has no version: read by the sizes of the
    package's containers, anywhere under ~mods."""
    since = (man or {}).get('roadSince')
    if not game or not since:
        return False
    have = installed(game).get(man['id'])
    if have:
        return older(have.get('version') or '0', since)
    from .stageswitch import OFF
    want = {f['name'].lower(): int(f.get('size') or 0) for f in man.get('files') or () if f['name'].lower().endswith('.ucas')}
    for d, _dirs, files in os.walk(mods_dir(game)):
        for n in files:
            low = (n[:-len(OFF)] if n.endswith(OFF) else n).lower()
            try:
                if low in want and os.path.getsize(os.path.join(d, n)) == want[low]:
                    del want[low]
            except OSError:
                pass
    return bool(want)


def _game():
    from .modinstall import game_dir
    return game_dir()


# ---------------------------------------------------------------------- the server and GitHub

def _get(url, timeout=30):
    with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': USER_AGENT}), timeout=timeout) as r:
        return r.read()


def catalog(api):
    """The server's list: {categories: [{id, name, items}]}."""
    return api.community()


def manifest(item, timeout=30):
    """An item's package (its manifest on GitHub), or None when there is none yet. Raises CommunityError('manifest')
    for one that doesn't read as one. An item installed by its own manager: its official download (manager_package);
    a link: None."""
    if item.get('install') == 'manager':
        return manager_package(item)
    if item.get('install') in ('link', 'export'):
        return None
    url = item.get('manifest')
    # (a package the catalogue describes itself, its zip from its author's own page: Oxmod's, from his Patreon)
    if isinstance(item.get('package'), dict):
        url, data = 'catalogue:%s' % item['id'], json.dumps(dict(item['package'], id=item['id'])).encode('utf-8')
    elif not url:
        return None
    else:
        try:
            if url.startswith(('http://', 'https://')):
                data = _get(url, timeout)
            else:                                            # (a file: tests, or a copy at hand)
                with open(url, 'rb') as f:
                    data = f.read()
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None
            raise CommunityError('download', str(e))
        except (OSError, ValueError) as e:
            raise CommunityError('download', str(e))
    try:
        m = json.loads(data.decode('utf-8'))
        assert m.get('id') == item['id'] and m.get('version') and m.get('zip', {}).get('sha256') and (m.get('files') or m.get('tcacr') or m.get('mod'))
        # (the version and id name the download's file in the app's folder: plain words only, no path in them)
        assert re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._-]{0,39}', str(m['version'])) and re.fullmatch(r'[a-z0-9-]{1,60}', m['id'])
        if m.get('tcacr'):                                   # (made on the PC whole: no files of its own named ahead)
            assert re.fullmatch(r'AcrXs[A-Z][a-z]\d\dx[0-9a-f]{8}', str(m['tcacr'])) and not m.get('files')
            m['files'] = []
        for f in m['files']:
            # (a file's name in ~mods: no folder, nor '.' / '..', which name the folders around it; a package its
            # author's kit builds on the PC (m['kit']): what it builds can't be known ahead, so no SHA-256)
            assert re.fullmatch(r'[A-Za-z0-9_][A-Za-z0-9_.\-]*', f['name'])
            assert m.get('kit') or len(f.get('sha256', '')) == 64
            assert 'from' not in f or (isinstance(f['from'], str) and _path_parts(f['from']))
        for f in m.get('extras') or ():
            assert _extra_ok(f['to']) and len(f['sha256']) == 64 and _path_parts(f['from']) and int(f['size']) >= 0
        assert all(_extra_ok(to) for to in m.get('makes') or ())
        assert all(_extra_ok('ue4ss/Mods/%s/enabled.txt' % n) for n in m.get('off') or ())
        if m.get('replaces'):                                # (older items and their files, taken out: names in ~mods only)
            assert all(re.fullmatch(r'[a-z0-9-]{1,60}', i) and i != m['id'] for i in m['replaces']['items'])
            assert all(re.fullmatch(r'[A-Za-z0-9_][A-Za-z0-9_.\-]*', n) for n in m['replaces']['files'])
            assert not {n.lower() for n in m['replaces']['files']} & {f['name'].lower() for f in m['files']}
        if m.get('registry'):
            r = m['registry']
            assert re.fullmatch(r'zz_[a-z0-9_]+_P', r['name']) and re.fullmatch(r'[a-z0-9-]{1,40}', r['group'])
            for key, stem in r['variants'].items():
                assert all(re.fullmatch(r'[a-z0-9-]{1,60}', k) for k in key.split('+')) and _path_parts(stem)
            assert all(len(str(s)) == 64 for s in r['sha256'].values())
    except (ValueError, AssertionError, KeyError, TypeError, AttributeError):
        raise CommunityError('manifest', 'not a package manifest: %s' % url)
    if m.get('mod'):                                         # (a driver's: whose, its stages, kept with what is put in)
        from . import drivermods
        drivermods.fill(item, m)
    page = m['zip'].get('page')
    if page and not re.fullmatch(r'https://[^\s]+', str(page)):
        raise CommunityError('manifest', 'not a download page: %s' % page)
    zurl = m['zip'].get('url')
    if zurl and not re.fullmatch(r'https://[^\s]+', str(zurl)):
        raise CommunityError('manifest', 'not a download: %s' % zurl)
    m['zipUrl'] = zurl or page or _beside(url, m['zip']['name'])
    return m


# A package's files outside ~mods (manifest 'extras': [{to, from, size, sha256}]; JJ SimLab's Evo VIII 1.3.4, 2 Jan 2027: its maker asked for the
# car without his installer): a UE4SS mod of its own, switched on by its enabled.txt, and sound banks in a folder of their own. Nowhere else, and
# never ours or the game's: our mod, UE4SS's own folders, the folders the game's sounds are in. 'makes': what its script writes there as the game
# starts (the Evo's exhaust, from the player's own game files): taken out with it. 'off': older UE4SS mods of the same maker it takes the place
# of: switched off (their enabled.txt goes), their files stay.
_EXTRA = re.compile(r'ue4ss/Mods/(?P<mod>[A-Za-z0-9_-]{2,40})/(?:Scripts/[A-Za-z0-9_-]{1,40}\.lua|enabled\.txt)|FMod/Desktop/(?P<bank>[A-Za-z0-9_-]{2,40})/[A-Za-z0-9_-]{1,60}\.bank')
_NOT_THEIRS = {'acrdailyghosts', 'shared', 'keybinds', 'bpmodloadermod', 'bpml_genericfunctions', 'consolecommandsmod', 'consoleenablermod',
               'cheatmanagerenablermod', 'linetracemod', 'splitscreenmod'}
_GAME_SOUNDS = {'destruction', 'dialogue', 'drivetrainai', 'drivetrainmain', 'engexh', 'environment', 'master', 'misc', 'miscai', 'musicui', 'powertrainmain'}


def _extra_ok(to):
    m = _EXTRA.fullmatch(to) if isinstance(to, str) else None
    return bool(m) and (m['mod'] or '').lower() not in _NOT_THEIRS and (m['bank'] or '').lower() not in _GAME_SOUNDS


def extra_path(game, to):
    return os.path.join(game, 'acr', *(('Content',) if to.startswith('FMod/') else ('Binaries', 'Win64')), *to.split('/'))


def extras_there(game, man):
    """Whether everything of the package outside ~mods is in its place (an antivirus or Steam's check may have taken a part)."""
    def there(f):
        try:
            return os.path.getsize(extra_path(game, f['to'])) == int(f['size'])
        except OSError:
            return False
    return all(there(f) for f in (man or {}).get('extras') or ())


def _drop_extras(game, rec):
    """A package's files outside ~mods out of the game, with what its script made, and their folders once empty. -> those that stayed."""
    left = []
    for to in [*(rec.get('extras') or ()), *(rec.get('makes') or ())]:
        if not _extra_ok(to):
            continue
        p = extra_path(game, to)
        try:
            os.remove(p)
        except FileNotFoundError:
            pass
        except OSError:
            left.append(to)
            continue
        for d in (os.path.dirname(p), os.path.dirname(os.path.dirname(p))):
            if os.path.basename(d).lower() in ('mods', 'desktop'):
                break
            try:
                os.rmdir(d)
            except OSError:
                break
    return left


_SHELL_FOLDERS = ('{374DE290-123F-4565-9164-39C4925E467B}', 'Desktop', 'Personal')   # Downloads, Desktop, Documents


def _shell_folders():
    """Where Windows keeps this player's Downloads, Desktop and Documents: moved to another drive or into OneDrive,
    they are no longer under the home folder."""
    out = []
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                            r'Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders') as k:
            for name in _SHELL_FOLDERS:
                try:
                    out.append(os.path.expandvars(winreg.QueryValueEx(k, name)[0]))
                except OSError:
                    pass
    except (ImportError, OSError):
        pass
    return out


def _browser_folders():
    """The download folders set in the browsers (Chrome, Edge, Brave, Opera, Vivaldi, Firefox): a player may send
    downloads anywhere."""
    out = []
    local, roaming = os.environ.get('LOCALAPPDATA') or '', os.environ.get('APPDATA') or ''
    prefs = []
    for p in (r'Google\Chrome', r'Microsoft\Edge', r'BraveSoftware\Brave-Browser', 'Vivaldi'):
        data = os.path.join(local, p, 'User Data')           # (every profile's: a second one is 'Profile 1')
        prefs += sorted(glob.glob(os.path.join(glob.escape(data), 'Default', 'Preferences')) +
                        glob.glob(os.path.join(glob.escape(data), 'Profile *', 'Preferences')))
    prefs += [os.path.join(roaming, r'Opera Software\Opera Stable', 'Preferences'),
              os.path.join(roaming, r'Opera Software\Opera GX Stable', 'Preferences')]
    for p in prefs:
        try:
            with open(p, encoding='utf-8') as f:
                d = (json.load(f).get('download') or {}).get('default_directory')
            if isinstance(d, str) and d:
                out.append(d)
        except (OSError, ValueError, AttributeError):
            pass
    try:
        ff = os.path.join(roaming, r'Mozilla\Firefox\Profiles')
        for prof in os.listdir(ff):
            try:
                with open(os.path.join(ff, prof, 'prefs.js'), encoding='utf-8', errors='replace') as f:
                    m = re.search(r'user_pref\("browser\.download\.dir",\s*"((?:[^"\\]|\\.)*)"\)', f.read())
                if m:
                    out.append(json.loads('"%s"' % m.group(1)))
            except (OSError, ValueError):
                pass
    except OSError:
        pass
    return out


def download_places(depth=2):
    """Where a browser leaves a download: the home folder's Downloads, Desktop and Documents, the same folders where
    Windows says they are (moved, OneDrive), and each browser's own download folder; each once. -> [(folder, depth)]"""
    home = os.path.expanduser('~')
    seen, out = set(), []
    for d in [os.path.join(home, n) for n in ('Downloads', 'Desktop', 'Documents')] + _shell_folders() + _browser_folders():
        key = os.path.normcase(os.path.normpath(d))
        if key not in seen and os.path.isdir(d):
            seen.add(key)
            out.append((d, depth))
    return out


GIVEN = {}                               # a zip the player dropped on DOWNLOADS (modsui.py): {its SHA-256: its path}


def find_page_download(man, places=None):
    """A zip downloaded by the player from its page (manifest zip 'page': a host only a browser downloads from, as
    file.kiwi): where downloads go (download_places: Downloads, Desktop, Documents, the browsers' download folders and
    the folders right in them), a file of exactly its size and SHA-256, whatever the browser named it (also a download
    Chrome or Edge keeps as 'Unconfirmed 123.crdownload' until the player says Keep). -> its path, or None."""
    size, want = int(man['zip'].get('size') or 0), man['zip']['sha256'].lower()
    given = GIVEN.get(want)
    if given and os.path.isfile(given):                      # (dropped: its size and sum checked then, and here again)
        try:
            if _file_sha(given) == want:
                return given
        except OSError:
            pass
    roots = places if places is not None else download_places()
    for root, depth in roots:
        stack = [(root, 0)]
        while stack:
            d, n = stack.pop()
            try:
                with os.scandir(d) as it:
                    for e in it:
                        if e.is_file() and (e.stat().st_size == size if size else e.name.lower().endswith('.zip')):
                            try:
                                if _file_sha(e.path) == want:
                                    return e.path
                            except OSError:                 # (still held: the browser, or a virus check)
                                pass
                        elif e.is_dir(follow_symlinks=False) and n < depth - 1 and not e.name.startswith('.'):
                            stack.append((e.path, n + 1))
            except OSError:
                continue
    return None


ARCHIVES = ('.zip', '.7z', '.rar')
SETTLED_S = 15                           # a file not written for this long: the browser is done with it


ANY_NAME = {'assetto', 'corsa', 'rally', 'rallye', 'stage', 'stages', 'demo', 'installer'}      # (says nothing of which one)


def _name_words(name):
    """A name in words, without accents, versions and the browser's "(1)": 'Rallye-du-Touquet_v0.3.8_Neyte.zip' ->
    {'rallye', 'touquet', 'neyte'}."""
    plain = unicodedata.normalize('NFKD', name).encode('ascii', 'ignore').decode().lower()
    return {w for w in re.findall(r'[a-z]+', plain) if len(w) >= 4}


def other_download(man, author='', places=None, now=time.time):
    """A download that looks like the item's but isn't the file its install takes (find_page_download found none): another
    version of it, or one that didn't arrive whole. The app waited for its exact zip without a word (Rallye du Touquet and
    Créquy on Discord, Dec 2026). Told by its name: every word of the item's, its author's left out (their other stages have
    it too). -> (its path, 'damaged' (the right size, another SHA-256) or 'other', when it came), the newest one, or None. One
    still being written is left alone."""
    words, size = _name_words((man['zip'].get('name') or '').rsplit('.', 1)[0]), int(man['zip'].get('size') or 0)
    want = words - ANY_NAME - _name_words(author) or words
    best = None
    for root, depth in places if places is not None else download_places():
        stack = [(root, 0)]
        while stack:
            d, n = stack.pop()
            try:
                with os.scandir(d) as it:
                    for e in it:
                        if e.is_dir(follow_symlinks=False):
                            if n < depth - 1 and not e.name.startswith('.'):
                                stack.append((e.path, n + 1))
                            continue
                        if not e.name.lower().endswith(ARCHIVES) or not want or not want <= _name_words(e.name.rsplit('.', 1)[0]):
                            continue
                        st = e.stat()
                        if st.st_size < 1024 or now() - st.st_mtime < SETTLED_S or os.path.exists(e.path + '.part'):
                            continue                     # (Firefox: an empty file and its .part until it is done)
                        if best is None or st.st_mtime > best[0]:
                            best = st.st_mtime, e.path, 'damaged' if st.st_size == size else 'other', st.st_mtime
            except OSError:
                continue
    return best and best[1:]


def find_changed(man, since, places=None):
    """A driver's mod's page gave the player another file than the approved one: a download of its name, come since then
    (time.time()) and all there, that find_page_download doesn't take. -> its path, or None."""
    name, size, want = str(man['zip'].get('name') or ''), int(man['zip'].get('size') or 0), man['zip']['sha256'].lower()
    stem, _dot, ext = name.lower().rpartition('.')
    if not man.get('mod') or not stem:
        return None
    # (a browser numbers a second one of the name: "Hill Climb (1).zip"; while it comes it has another name, or no bytes)
    like = re.compile(re.escape(stem) + r'(?: ?\(\d+\))?\.' + re.escape(ext))
    for root, _depth in places if places is not None else download_places():
        try:
            with os.scandir(root) as it:
                for e in it:
                    if like.fullmatch(e.name.lower()) and e.is_file():
                        st = e.stat()
                        if st.st_mtime >= since and st.st_size > 0 and (st.st_size != size or _file_sha(e.path) != want):
                            return e.path
        except OSError:
            continue
    return None


def _beside(where, name):
    """The file `name` next to `where`: an address (its folder on the web) or a path on this PC (tests, a copy at hand:
    C:\\...\\manifest.json on Windows, which has no / to split at)."""
    if where.startswith(('http://', 'https://')):
        return where.rsplit('/', 1)[0] + '/' + name
    return os.path.join(os.path.dirname(where), name)


def builds(man):
    """Its install builds something on this PC first (its 'build' step): a driver's mod when the file its author sent in is a
    stage to be made here (one inside an archive is only known once it is open)."""
    return bool(man.get('assemble') or man.get('kit') or man.get('tcacr')
                or man.get('mod') and str(man['zip'].get('name') or '').lower().endswith('.tcacr'))


def cache_path(man):
    # (a driver's mod by its file too: its author may send in another one under the same number while it isn't up yet)
    own = '-' + str(man['zip']['sha256'])[:8] if man.get('mod') else ''
    return dlfolder.path('community', '%s-%s%s.zip' % (man['id'], man['version'], own))


def _parts(man):
    """The zip's downloads: [(url, size, sha256 or None)]. A zip over GitHub's 2 GB a file comes in parts (zip.parts:
    [{name, size, sha256}], next to the manifest), one after the other making the zip."""
    z = man['zip']
    if z.get('parts'):
        return [(_beside(man['zipUrl'], p['name']), int(p['size']), p['sha256'].lower()) for p in z['parts']]
    return [(man['zipUrl'], int(z.get('size') or 0), None)]


def download(man, progress=None, cancel=None, timeout=60):
    """The item's zip, downloaded (or the one already here; in parts, joined) and checked against its SHA-256 -> its
    path. progress(done_bytes, total_bytes); cancel() -> True stops it. Raises CommunityError('download' / 'checksum').
    A download in one piece that was cut off (a big one: Sando's stages are over 4 GB) goes on from where it stopped,
    when the server sends the rest (a range); else it starts again."""
    path = cache_path(man)
    want, size = man['zip']['sha256'].lower(), int(man['zip'].get('size') or 0)
    if os.path.isfile(path) and _file_sha(path) == want:
        return path
    if want in GIVEN and not man['zip'].get('page'):
        found = find_page_download(man, places=[])
        if found:
            return found
    if man['zip'].get('page') and not man['zip'].get('url'):    # (only a browser downloads it: the player does)
        found = find_page_download(man)
        if found:
            return found
        raise CommunityError('page', man['zip']['page'])
    if man['zip'].get('page'):                      # (its author's link, and their page: the zip the player has already)
        found = find_page_download(man)
        if found:
            return found
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
    except OSError as e:                            # (the downloads' drive isn't there)
        raise CommunityError('download', dlfolder.ready() or str(e))
    tmp = path + '.part'
    h, done = hashlib.sha256(), 0
    parts = _parts(man)
    have = os.path.getsize(tmp) if len(parts) == 1 and os.path.isfile(tmp) else 0
    if have and size and have >= size:
        have = 0                                         # (all of it there, yet not the file: from the start)
    try:
        with open(tmp, 'ab' if have else 'wb') as out:
            for url, part_size, part_sha in parts:
                ph, whole = hashlib.sha256(), 0
                if url.startswith(('http://', 'https://')):
                    headers = {'User-Agent': USER_AGENT}
                    if have:
                        headers['Range'] = 'bytes=%d-' % have
                    src = urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=timeout)
                    # (a page in place of the file: Google Drive's "too many downloads today". Its own page has it)
                    if man['zip'].get('page') and (src.headers.get('Content-Type') or '').startswith('text/html'):
                        src.close()
                        raise CommunityError('page', man['zip']['page'])
                    if have and getattr(src, 'status', 200) != 206:   # (no range: the whole file again)
                        have = 0
                        out.seek(0)
                        out.truncate()
                    whole = int(src.headers.get('Content-Length') or 0) + have if src.headers.get('Content-Length') else 0
                    if len(parts) == 1:
                        size = whole or size
                else:                                    # (a file: tests, or a copy at hand)
                    src = open(url, 'rb')
                    if have:
                        src.seek(have)
                if have:                                 # (what came before, all of the file: in the checksum)
                    with open(tmp, 'rb') as before:
                        for b in iter(lambda: before.read(CHUNK), b''):
                            h.update(b)
                            ph.update(b)
                    done = have
                with src:
                    while True:
                        if cancel and cancel():
                            raise CommunityError('download', 'cancelled')
                        b = src.read(CHUNK)
                        if not b:
                            break
                        out.write(b)
                        h.update(b)
                        ph.update(b)
                        done += len(b)
                        if progress:
                            progress(done, size)
                # (the connection closed in the middle of it: read() just ends, and half of it was taken for another file and thrown away)
                if len(parts) == 1 and done < whole:
                    raise OSError('cut off after %d of %d bytes' % (done, whole))
                if part_sha and ph.hexdigest() != part_sha:
                    raise CommunityError('checksum', 'a part of the download is not the expected file (try again)')
    except CommunityError as e:
        if not (e.detail == 'cancelled' and len(parts) == 1):   # (cancelled: kept, to go on from there next time)
            _rm(tmp)
        raise
    except (OSError, ValueError) as e:
        # (in one piece: kept, to go on from there next time; unless the server can't send its rest, 416)
        if len(parts) != 1 or (isinstance(e, urllib.error.HTTPError) and e.code == 416):
            _rm(tmp)
        # (its author's link no longer gives it to anyone, and they have a page: the player downloads it there)
        if isinstance(e, urllib.error.HTTPError) and e.code in (401, 403, 404, 410) and man['zip'].get('page'):
            _rm(tmp)
            raise CommunityError('page', man['zip']['page'])
        raise CommunityError('download', str(e))
    if h.hexdigest() != want:
        kind = _not_it(tmp, done, size) if man.get('mod') and man['zip'].get('page') else 'checksum'
        if kind != 'checksum':
            _rm(tmp)
            raise CommunityError(kind, man['zip']['page'])
        _rm(tmp)
        raise CommunityError('checksum', 'the download is not the expected file (try again)')
    os.replace(tmp, path)
    return path


def _not_it(path, done, size):
    """What a driver's mod's link gave in place of the approved file: 'changed' (a mod, whole, but another: its author has
    put a new one there), 'page' (a web page: Google Drive shows one before a big file, so the player's browser gets it)
    or 'checksum' (cut short, or anything else: try again)."""
    from . import liveries
    with open(path, 'rb') as f:
        head = f.read(512).lstrip(b'\xef\xbb\xbf \t\r\n')
    if head.startswith(b'<'):
        return 'page'
    kind = liveries.archive_kind(path)                   # (a zip cut short doesn't read as one; a .rar and a .7z do)
    return 'changed' if kind == 'zip' or kind and done >= size else 'checksum'


def _file_sha(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for b in iter(lambda: f.read(CHUNK), b''):
            h.update(b)
    return h.hexdigest()


def _rm(path):
    try:
        os.remove(path)
    except OSError:
        pass


# ---------------------------------------------------------------------- 7-Zip archives, containers under a new name

SEVEN_MAGIC = b"7z\xbc\xaf'\x1c"


def is_7z(path):
    """A 7-Zip archive (Seby31's Créquy comes as one), not a zip."""
    try:
        with open(path, 'rb') as f:
            return f.read(6) == SEVEN_MAGIC
    except OSError:
        return False


def unpack_dir(game):
    """Where a 7-Zip archive's files are unpacked: on the game's drive (moved into ~mods from there), not in ~mods."""
    return os.path.join(game, 'acr', 'Content', 'ACRDaily-unpack')


def _tar():
    """Windows' own tar (bsdtar, from Windows 10 1803): it reads 7-Zip archives."""
    sysroot = os.environ.get('SystemRoot') or r'C:\Windows'
    p = os.path.join(sysroot, 'System32', 'tar.exe')
    return p if os.path.isfile(p) else 'tar'


def _unpack_command(archive, d, want):
    """Windows' tar, or the app's own 7-Zip where there is none (Wine on Linux, an older Windows 10)."""
    tar = _tar()
    if tar == 'tar':
        from .liveries import seven_zip
        if seven_zip():
            return [seven_zip(), 'x', '-y', '-bd', '-bso0', '-bsp0', '-o' + d, archive] + want
    return [tar, '-xf', archive, '-C', d] + want


def unpack_7z(game, man, archive):
    """The manifest's files (their `from`) out of a 7-Zip archive into unpack_dir, all in one go (a solid archive
    read once, not once a file). -> the folder. Raises CommunityError('files')."""
    d = unpack_dir(game)
    shutil.rmtree(d, ignore_errors=True)
    os.makedirs(d, exist_ok=True)
    want = sorted({f.get('from') or f['name'] for f in man['files']})
    try:
        r = subprocess.run(_unpack_command(archive, d, want), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                           stderr=subprocess.STDOUT, creationflags=0x08000000 if os.name == 'nt' else 0, timeout=7200)
    except (OSError, subprocess.TimeoutExpired) as e:
        shutil.rmtree(d, ignore_errors=True)
        raise CommunityError('files', 'could not unpack %s: %s' % (os.path.basename(archive), e))
    if r.returncode != 0:
        shutil.rmtree(d, ignore_errors=True)
        tail = r.stdout.decode('utf-8', 'replace').strip().splitlines()[-1:]
        raise CommunityError('files', 'could not unpack %s: %s' % (os.path.basename(archive), ' '.join(tail)))
    return d


UTOC_MAGIC = b'-==--==--==--==-'
CONTAINER_ID_AT = 56                         # (FIoStoreTocHeader: the container's id, after the counts and sizes)


def container_id(name):
    """A container's id for a name of its own: 8 bytes of the SHA-256 of its name (never 0 or all ones)."""
    stem = re.sub(r'\.(utoc|ucas|pak)$', '', name, flags=re.I).lower()
    v = int.from_bytes(hashlib.sha256(stem.encode('utf-16-le')).digest()[:8], 'little')
    return v if v not in (0, (1 << 64) - 1) else 1


def rename_container(path, name):
    """A container put in under another name than its own (a file entry's `renamed`): its .utoc says the id of the
    name it was made with, and two containers with one id don't both load (Neyte's Frencq - Widehem and Bernieulles -
    Rollez both bring a CoteOpaleMenu_20_P with their own pictures). Its .utoc gets the id of its new name; its .ucas
    and .pak are as they were. Only where it can't be made again under its name (repack_container: no Sando's tools on
    the PC): its header is then not found, and none of its own packages load (its pictures white in the game's menus)."""
    if not name.lower().endswith('.utoc'):
        return
    with open(path, 'r+b') as f:
        head = f.read(CONTAINER_ID_AT + 8)
        if len(head) < CONTAINER_ID_AT + 8 or not head.startswith(UTOC_MAGIC):
            raise CommunityError('files', '%s is not a container index' % name)
        f.seek(CONTAINER_ID_AT)
        f.write(container_id(name).to_bytes(8, 'little'))


HEADER_SIZE_AT, ENTRIES_AT = 20, 24              # (FIoStoreTocHeader: its own size, then how many chunks)
CHUNK_ID_SIZE = 12                               # (FIoChunkId: 8 bytes of id, 2 of index, 1 spare, 1 of type)
CONTAINER_HEADER = 6                             # (EIoChunkType ContainerHeader)


def header_mismatch(utoc_path):
    """A container whose index says another id than its header chunk's (an older app's rename_container): the game
    finds no header for it and loads none of its own packages. -> True / False (not a container index: False)."""
    try:
        with open(utoc_path, 'rb') as f:
            head = f.read(64)
            if len(head) < 64 or not head.startswith(UTOC_MAGIC):
                return False
            size = int.from_bytes(head[HEADER_SIZE_AT:HEADER_SIZE_AT + 4], 'little')
            n = int.from_bytes(head[ENTRIES_AT:ENTRIES_AT + 4], 'little')
            if not (64 <= size <= 4096 and 0 < n < 1_000_000):
                return False
            f.seek(size)
            ids = f.read(n * CHUNK_ID_SIZE)
    except OSError:
        return False
    for i in range(0, len(ids) - CHUNK_ID_SIZE + 1, CHUNK_ID_SIZE):
        if ids[i + 11] == CONTAINER_HEADER:
            return ids[i:i + 8] != head[CONTAINER_ID_AT:CONTAINER_ID_AT + 8]
    return False


def repack_dir(game):
    """Where repack_container works: on the game's drive (its files linked there, not copied), as stagelist.work_dir."""
    return os.path.join(os.path.splitdrive(os.path.abspath(mods_dir(game)))[0] + os.sep, 'ACRDaily-build', 'repack')


def repack_container(game, parts, old_stem, new_stem, tools=None, run=None):
    """A container put in under another name than its own (a file entry's `renamed`: Neyte's Bernieulles - Rollez's
    CoteOpaleMenu_20_P as CoteOpaleMenu_21_P) made again under that name with retoc (Sando's tools, as stagelist.py
    makes the one stage list: to-legacy, then to-zen), so its index, its header and its id all say the new name.
    parts: {extension: the file holding it}, each replaced by the one made. -> True, or False when it couldn't be made
    (no tools, retoc failed: the files as they were). (14 Dec 2026, in the game: with only its index's id changed,
    rename_container, the game found no header for it, none of its own packages loaded and Bernieulles - Rollez's
    pictures were white boxes in the stage picker; its Côte d'Opale background, a package Frencq - Widehem's container
    lists too, was the only one of its pictures that showed.)"""
    from . import stagelist
    t = tools or stagelist.tools(None, game)
    if not t or not t.get('retoc') or not parts.get('utoc') or not parts.get('ucas'):
        return False
    run = run or stagelist._run
    work = os.path.join(repack_dir(game), new_stem.lower())
    shutil.rmtree(work, ignore_errors=True)
    src, legacy, out = (os.path.join(work, x) for x in ('src', 'legacy', 'out'))
    try:
        os.makedirs(src)
        os.makedirs(out)
        for n in os.listdir(stagelist._paks(game)):
            if n.lower().startswith('global.'):
                shutil.copy2(os.path.join(stagelist._paks(game), n), os.path.join(src, n))
        for ext, p in parts.items():
            stagelist._link(p, os.path.join(src, old_stem + '.' + ext))
        utoc = os.path.join(src, old_stem + '.utoc')
        if header_mismatch(utoc):                        # (an older app's: its index's own id put back first)
            os.remove(utoc)
            shutil.copy2(parts['utoc'], utoc)
            with open(utoc, 'r+b') as f:
                head = f.read(64)
                size = int.from_bytes(head[HEADER_SIZE_AT:HEADER_SIZE_AT + 4], 'little')
                n = int.from_bytes(head[ENTRIES_AT:ENTRIES_AT + 4], 'little')
                f.seek(size)
                ids = f.read(n * CHUNK_ID_SIZE)
                at = next(i for i in range(0, len(ids), CHUNK_ID_SIZE) if ids[i + 11] == CONTAINER_HEADER)
                f.seek(CONTAINER_ID_AT)
                f.write(ids[at:at + 8])
        run([t['retoc'], 'to-legacy', '--version', 'UE5_6', '--no-shaders', src, legacy], 'unpacking %s' % old_stem)
        run([t['retoc'], 'to-zen', '--no-parallel', '--version', 'UE5_6', legacy, os.path.join(out, new_stem + '.utoc')],
            'packing %s' % new_stem)
        made = {ext: os.path.join(out, new_stem + '.' + ext) for ext in parts}
        if not (os.path.isfile(made['utoc']) and os.path.isfile(made['ucas'])) or header_mismatch(made['utoc']):
            return False
        for ext, p in parts.items():
            if os.path.isfile(made[ext]):
                os.replace(made[ext], p)
        return True
    except (stagelist.ListError, OSError, StopIteration):
        return False
    finally:
        shutil.rmtree(work, ignore_errors=True)
        try:
            os.rmdir(os.path.dirname(work))
        except OSError:
            pass


def renamed_broken(game):
    """Containers of ours in ~mods put in by an older app's rename_container (their index's id not their header's):
    [path without extension]."""
    out = []
    files = [n for it in installed(game).values() for n in (it.get('files') or ())] if game else []
    for n in files:
        if n.lower().endswith('.utoc') and header_mismatch(os.path.join(mods_dir(game), n)):
            out.append(os.path.join(mods_dir(game), n[:-len('.utoc')]))
    return out


def repair_renamed(game, broken=None):
    """renamed_broken()'s made again under their names (repack_container), the game closed. -> how many were."""
    done = 0
    for stem in (renamed_broken(game) if broken is None else broken):
        if game_running():
            break
        parts = {x: stem + '.' + x for x in ('utoc', 'ucas', 'pak') if os.path.isfile(stem + '.' + x)}
        if repack_container(game, parts, os.path.basename(stem), os.path.basename(stem)):
            done += 1
    return done


# ---------------------------------------------------------------------- in and out

def clashes(game, man):
    """Packages in ~mods that aren't ours and would be replaced or would replace ours: files of the same name, and
    other acr-extrastages packages (zz_acrxs_*: only one menu registry works at a time), and older versions of its
    stages put in by hand (older_files)."""
    from .stageswitch import OFF
    ours = {n for it in installed(game).values() for n in it.get('files', [])}
    # (a set's stage list we packed under its own name: ours too, place_registry)
    ours |= {'%s.%s' % (it['registry']['name'], x) for it in installed(game).values() if (it.get('registry') or {}).get('name')
             for x in ('pak', 'ucas', 'utoc')}
    # (SAPPORO TEINE RALLY SCHOOL's, put in by its own script with the app, school.py: a stage list of its own name, in
    # nobody's way. Taken for another tool's, installing London or Thierache took half of it out)
    from . import school
    ours |= {re.split(r'[\\/]', str(f.get('path') or ''))[-1] for f in (school.record(game) or {}).get('files') or ()}
    # (the stages made here from .tcacr files: one stage list of their own name for all of them, in nobody's way)
    from .tcstage import PREFIX
    names = {f['name'] for f in man['files']}
    try:
        present = os.listdir(mods_dir(game))
    except OSError:
        present = []                                     # (no ~mods yet: an older copy may still be in Paks itself)
    acrxs = any(n.lower().startswith('zz_acrxs_') for n in names)
    # (ours hidden by the stage switch, <name>.acrdaily-off: still ours, never in the way)
    return sorted({n for n in present if (n[:-len(OFF)] if n.endswith(OFF) else n) not in ours and n != INSTALLED and
                   not n.lower().startswith(PREFIX) and
                   (n in names or (acrxs and n.lower().startswith('zz_acrxs_')))} | set(older_files(game, man)))


# ---------------------------------------------------------------------- built on this PC
# A package can hold nothing of the game's (ACR DAILY London from its version 8): its manifest's 'assemble' names the
# game's own packages the item is made from (read from the player's game with the package's tool, each checked against
# its SHA-256), our own files, and deltas that turn the game's packages into the item's. The containers are packed here
# and must match the manifest's files byte for byte before anything goes into ~mods.
ASSEMBLE_FORMAT = 1
DELTA_MAGIC = b'ACRD1\n'
# How long each part of building a package takes, as shares of the whole (London on a PC, 2026-11-13: unpacking,
# reading the game's files, building, packing): the progress bar moves evenly through them.
SHARE = {'unpack': 0.20, 'read': 0.08, 'build': 0.38, 'pack': 0.34}


def _run(args, what, tick=None):
    """The package's tool, waited for; tick() every quarter second while it runs (how far it is: what it has written)."""
    import tempfile
    with tempfile.TemporaryFile() as log:
        try:
            p = subprocess.Popen(args, stdout=log, stderr=subprocess.STDOUT, env=child_env(),
                                 creationflags=0x08000000 if os.name == 'nt' else 0)     # (no console window)
        except OSError as e:
            raise CommunityError('assemble', '%s: %s' % (what, e))
        quiet = setupprogress.Quiet()
        while p.poll() is None:
            if quiet.hung(os.fstat(log.fileno()).st_size):   # (it hung: the bar stood where it was for good)
                setupprogress.end(p)
                p.wait()
                raise CommunityError('assemble', _('%s stopped answering.') % what)
            if tick:
                try:
                    tick()
                except OSError:
                    pass
            time.sleep(0.25)
        if p.returncode != 0:
            log.seek(0)
            tail = log.read().decode('utf-8', 'replace').strip().splitlines()[-3:]
            raise CommunityError('assemble', '%s failed: %s' % (what, ' / '.join(tail) or 'exit %d' % p.returncode))


def _size_of(path):
    try:
        return os.path.getsize(path)
    except OSError:
        return 0


def _bytes_in(path):
    """The bytes of every file under a folder (or of one file); 0 if it isn't there yet."""
    if os.path.isfile(path):
        return os.path.getsize(path)
    n = 0
    for d, _dirs, files in os.walk(path):
        for f in files:
            try:
                n += os.path.getsize(os.path.join(d, f))
            except OSError:
                pass
    return n


def _path_parts(rel):
    """A relative path from the package as path parts; refuses anything that could leave the folder."""
    parts = str(rel).replace('\\', '/').split('/')
    if not rel or ':' in rel or any(x in ('', '.', '..') for x in parts):
        raise CommunityError('manifest', 'bad path in the package: %s' % rel)
    return parts


def _varint(f):
    n = shift = 0
    while True:
        b = f.read(1)
        if not b:
            raise CommunityError('files', 'a delta is cut short')
        n |= (b[0] & 0x7F) << shift
        shift += 7
        if not b[0] & 0x80:
            return n


def apply_delta(base_path, delta_path, out_path):
    """A file from a game file and a delta (ACRD1: b'C' offset length copies the base, b'I' length bytes inserts,
    b'E' ends), streamed."""
    with open(base_path, 'rb') as base, open(delta_path, 'rb') as d, open(out_path, 'wb') as out:
        if d.read(len(DELTA_MAGIC)) != DELTA_MAGIC:
            raise CommunityError('files', 'not a delta: %s' % os.path.basename(delta_path))
        while True:
            op = d.read(1)
            if op == b'E':
                return
            if op == b'C':
                off, n = _varint(d), _varint(d)
                base.seek(off)
                src = base
            elif op == b'I':
                n = _varint(d)
                src = d
            else:
                raise CommunityError('files', 'a delta is damaged')
            while n:
                b = src.read(min(n, CHUNK))
                if not b:
                    raise CommunityError('files', 'a delta does not fit the game file')
                out.write(b)
                n -= len(b)


def build_dir():
    """Where a package is built (the downloads' folder, community/build): emptied before and after."""
    return dlfolder.path('community', 'build')


_OWN = re.compile(r'^(global|pakchunk\d+(optional)?-windows)\.(utoc|ucas|pak)$', re.I)
OWN_PAKS = 'ACRDaily-paks'


@contextlib.contextmanager
def own_paks(game):
    """The game's own containers only, for its tool to read the game's files from: never a mod's, whatever folder it
    is in (Sando Rally's manager puts his stage list in Paks itself, and a stage list's tables are the ones read
    here). Linked into <game>\\ACRDaily-paks (beside its acr folder, which the game doesn't read: the same drive, so
    links, not copies) and taken away after; on a drive without links, Paks itself."""
    paks = os.path.join(game, 'acr', 'Content', 'Paks')
    where = os.path.join(game, OWN_PAKS)
    shutil.rmtree(where, ignore_errors=True)
    try:
        os.makedirs(where)
        for n in os.listdir(paks):
            if _OWN.match(n):
                os.link(os.path.join(paks, n), os.path.join(where, n))
        use = where
    except OSError:
        shutil.rmtree(where, ignore_errors=True)
        use = paks
    try:
        yield use
    finally:
        shutil.rmtree(where, ignore_errors=True)


def assemble(game, man, zip_path, say=None, progress=None):
    """Builds the item's containers on this PC (manifest 'assemble') -> the folder holding man['files'] (under
    build_dir()). progress(0..1): how far it is, all along (SHARE: unpacking, reading the game's files, building,
    packing). Raises CommunityError: 'assemble' (the tool failed), 'gamefiles' (the game's files are not the ones the
    package was made from), 'files' / 'manifest' (the package is damaged)."""
    a = man['assemble']
    if a.get('format') != ASSEMBLE_FORMAT:
        raise CommunityError('manifest', 'this package needs a newer ACR DAILY app')
    say = say or (lambda _t: None)
    tell = progress or (lambda _f: None)
    work = build_dir()
    shutil.rmtree(work, ignore_errors=True)
    pkg, legacy, out = (os.path.join(work, n) for n in ('package', 'game', 'out'))
    root = man['id'] + '/'
    say(_('Unpacking…'))
    try:
        with zipfile.ZipFile(zip_path) as z:
            infos = [i for i in z.infolist() if not i.is_dir() and i.filename.startswith(root)]
            total, done = max(1, sum(i.file_size for i in infos)), 0
            for info in infos:
                dst = os.path.join(pkg, *_path_parts(info.filename[len(root):]))
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                with z.open(info) as s, open(dst, 'wb') as o:
                    for b in iter(lambda: s.read(CHUNK), b''):
                        o.write(b)
                        done += len(b)
                        tell(SHARE['unpack'] * done / total)
    except (zipfile.BadZipFile, OSError) as e:
        raise CommunityError('files', str(e))
    tool = os.path.join(pkg, *_path_parts(a['tool']))
    if not os.path.isfile(tool):
        raise CommunityError('files', 'the package has no %s' % a['tool'])
    say(_("Reading your game's files…"))
    at = SHARE['unpack']
    # (how far: what it has written of what the package says it reads; a package without that number: its time)
    want = int(a.get('extractBytes') or 0)
    t1 = time.time()
    read = (lambda: min(1.0, _bytes_in(legacy) / want)) if want else \
        (lambda: 1 - 0.5 ** ((time.time() - t1) / 6))
    args = [tool, 'to-legacy', '--version', 'UE5_6', '--no-shaders']
    for f in a['extract']:
        args += ['--filter', f]
    with own_paks(game) as paks:
        _run(args + [paks, legacy], "reading the game's files", tick=lambda: tell(at + SHARE['read'] * read()))
    for rel, sha in a['bases'].items():
        p = os.path.join(legacy, *_path_parts(rel))
        if not os.path.isfile(p) or _file_sha(p) != str(sha).lower():
            raise CommunityError('gamefiles', "your game's files are not the ones this package was made from (%s)"
                                 % rel.rsplit('/', 1)[-1])
    at += SHARE['read']
    tell(at)
    os.makedirs(out, exist_ok=True)
    # each container's share of building and packing: as big as it is (its .ucas, the manifest's files)
    sizes = {f['name']: int(f.get('size') or 0) for f in man['files']}
    weight = [max(1, sizes.get(c['name'] + '.ucas', 0)) for c in a['containers']]
    for c, w in zip(a['containers'], weight):
        w /= sum(weight)
        say(_('Building it on your PC…'))
        cdir = os.path.join(work, 'c', *_path_parts(c['root']))
        for k, e in enumerate(c['files'], 1):
            dst = os.path.join(cdir, *_path_parts(e['path']))
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            if e.get('own'):
                os.replace(os.path.join(pkg, *_path_parts(e['own'])), dst)
            else:
                d = os.path.join(pkg, *_path_parts(e['delta']))
                apply_delta(os.path.join(legacy, *_path_parts(e['base'])), d, dst)
                _rm(d)
            if _file_sha(dst) != str(e['sha256']).lower():
                raise CommunityError('files', '%s did not come out right' % e['path'].rsplit('/', 1)[-1])
            tell(at + SHARE['build'] * w * k / len(c['files']))
        at += SHARE['build'] * w
        say(_('Packing it…'))
        ucas = os.path.join(out, c['name'] + '.ucas')
        full = max(1, sizes.get(c['name'] + '.ucas', 0))
        _run([tool, 'to-zen', '--no-parallel', '--version', 'UE5_6', cdir, os.path.join(out, c['name'] + '.utoc')],
             'packing', tick=lambda at=at, w=w: tell(at + SHARE['pack'] * w * min(1.0, _bytes_in(ucas) / full)))
        at += SHARE['pack'] * w
        tell(at)
        shutil.rmtree(cdir, ignore_errors=True)
    shutil.rmtree(legacy, ignore_errors=True)
    tell(1.0)
    return out


# A package its author's kit builds on the PC (manifest 'kit': Hattori Rally's Lousã): the kit (its stage's own data and
# its open tools, nothing of the game's) unpacked on the game's drive (the kit reads the game through hard links), its
# own script run to build only (it reads the player's own game; its offline checks must pass), the stage list it
# made packed again under the package's own name (kit 'registry': so it never takes the name of London's, and the
# stage switch tells the two apart), the files then put in like any package's. Its work folder goes afterwards.
KIT_FORMAT = 1
KIT_DIR = 'ACRDaily-build'
# the script's steps (its "=== " lines) and where each starts on the bar, the rest of each step by its usual time
KIT_STEPS = (('finding', 0.06, 5), ('mappings', 0.08, 30), ('host extraction', 0.12, 150), ('stage build', 0.40, 420))
KIT_PACK = 0.94


def _kit_command(script, game):
    """How a kit's script is run: Windows' own PowerShell, build only, no questions (tests: a script of their own)."""
    return ['powershell.exe', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', script, '-Game', game, '-BuildOnly', '-Yes']


def kit_dir(game, man):
    """Where a kit is unpacked and built: a folder at the top of the game's drive (<drive>\\ACRDaily-build\\<id>)."""
    drive = os.path.splitdrive(os.path.abspath(game))[0] or os.path.abspath(os.sep)
    return os.path.join(drive + os.sep, KIT_DIR, man['id'])


def build_kit(game, man, zip_path, say=None, progress=None):
    """Builds the item with its author's kit (manifest 'kit': {format, script, dist, registry: {from, name, tool}})
    -> the folder holding man['files']. progress(0..1). Raises CommunityError: 'assemble' (the kit's build or its
    checks failed: its last lines), 'files' / 'manifest' (the package is damaged)."""
    k = man['kit']
    if k.get('format') != KIT_FORMAT:
        raise CommunityError('manifest', 'this package needs a newer ACR DAILY app')
    say = say or (lambda _t: None)
    tell = progress or (lambda _f: None)
    work = kit_dir(game, man)
    shutil.rmtree(work, ignore_errors=True)
    say(_('Unpacking…'))
    try:
        with zipfile.ZipFile(zip_path) as z:
            infos = [i for i in z.infolist() if not i.is_dir()]
            total, done = max(1, sum(i.file_size for i in infos)), 0
            for info in infos:
                dst = os.path.join(work, *_path_parts(info.filename))
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                with z.open(info) as s, open(dst, 'wb') as o:
                    for b in iter(lambda: s.read(CHUNK), b''):
                        o.write(b)
                        done += len(b)
                        tell(KIT_STEPS[0][1] * done / total)
    except (zipfile.BadZipFile, OSError) as e:
        raise CommunityError('files', str(e))
    script = os.path.join(work, *_path_parts(k['script']))
    if not os.path.isfile(script):
        raise CommunityError('files', 'the package has no %s' % k['script'])
    pkg = os.path.dirname(script)
    for stale in ('installed.json', 'build.log'):            # (a kit made on its author's PC can carry their own)
        _rm(os.path.join(pkg, stale))
    say(_('Building it on your PC…'))
    import tempfile
    # (a console of its own, hidden: a kit's tools may ask the console for its size, and with none at all
    # (CREATE_NO_WINDOW) the build stops: Lousã's, 18 Nov 2026)
    hidden = {}
    if os.name == 'nt':
        si = subprocess.STARTUPINFO()
        si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
        si.wShowWindow = 0                                   # SW_HIDE
        hidden = {'startupinfo': si, 'creationflags': subprocess.CREATE_NEW_CONSOLE}
    # (no PSModulePath: an app started from PowerShell 7 hands down 7's modules, where Windows PowerShell 5.1, which
    # runs the kit, can't find its own Get-FileHash: left out, 5.1 makes its own. Lousã's checks, 18 Nov 2026)
    env = {k: v for k, v in child_env().items() if k.upper() != 'PSMODULEPATH'}
    with tempfile.TemporaryFile() as log:
        try:
            p = subprocess.Popen(_kit_command(script, game), cwd=pkg, stdout=log, stderr=subprocess.STDOUT,
                                 stdin=subprocess.DEVNULL, env=env, **hidden)
        except OSError as e:
            raise CommunityError('assemble', 'its build: %s' % e)
        step, t_step, quiet = None, time.time(), setupprogress.Quiet()
        while p.poll() is None:
            log.seek(0)
            text = log.read().decode('utf-8', 'replace')
            if quiet.hung((len(text), _size_of(os.path.join(pkg, 'build.log')))):
                setupprogress.end(p)
                p.wait()
                raise CommunityError('assemble', _('%s stopped answering.') % k['script'])
            for i, (key, _at, _secs) in enumerate(KIT_STEPS):
                if '=== ' + key in text and (step is None or i > step):
                    step, t_step = i, time.time()
            if step is not None:
                at, secs = KIT_STEPS[step][1], KIT_STEPS[step][2]
                nxt = KIT_STEPS[step + 1][1] if step + 1 < len(KIT_STEPS) else KIT_PACK
                tell(at + (nxt - at) * (1 - 0.5 ** ((time.time() - t_step) / max(1.0, secs / 2))))
            time.sleep(0.5)
        log.seek(0)
        text = log.read().decode('utf-8', 'replace')
        lines = [l.strip() for l in text.splitlines() if l.strip()]
    try:                                                     # (all it printed, kept: what happened, for its author)
        os.makedirs(os.path.join(settings.DIR, 'logs'), exist_ok=True)
        with open(os.path.join(settings.DIR, 'logs', 'kit-%s.log' % man['id']), 'w', encoding='utf-8') as f:
            f.write(text)
    except OSError:
        pass
    if p.returncode != 0:
        # (what its build said went wrong: its own log's FAIL / error lines, else the last lines it printed)
        said = []
        try:
            with open(os.path.join(pkg, 'build.log'), encoding='utf-8', errors='replace') as f:
                said = [l.strip() for l in f if re.search(r'^\s*FAIL|(?i:error|exception)', l)][-3:]
        except OSError:
            pass
        raise CommunityError('assemble', 'its build failed: %s' % ' / '.join(said or lines[-3:] or ['exit %d' % p.returncode]))
    dist = os.path.join(pkg, *_path_parts(k['dist']))
    out = os.path.join(work, 'out')
    os.makedirs(out, exist_ok=True)
    reg = k.get('registry') or {}
    try:
        for f in man['files']:
            n = f['name']
            if reg and n.startswith(reg['name'] + '.'):
                continue
            os.replace(os.path.join(dist, n), os.path.join(out, n))
    except OSError as e:
        raise CommunityError('files', '%s was not built (%s)' % (f['name'], e))
    if reg and k.get('calendars'):
        kit_calendars(game, pkg, reg, k['calendars'], work)
    if reg:
        say(_('Packing it…'))
        tool = os.path.join(pkg, *_path_parts(reg['tool']))
        _run([tool, 'to-zen', '--no-parallel', '--version', 'UE5_6', os.path.join(pkg, *_path_parts(reg['from'])),
              os.path.join(out, reg['name'] + '.utoc')], 'packing its stage list')
    tell(1.0)
    return out


def kit_calendars(game, pkg, reg, cal, work):
    """Rally Weekend calendars into a kit's stage list (manifest kit 'calendars': {format, tool, files: [{path, base,
    sha256, delta}]}): a kit whose stage list has none (Lousã) gets the game's calendar table with its own added, as
    deltas against the player's own (read with the kit's tool, each file checked against `base`). -> whether they went
    in: a game whose table isn't that one (another build) gets none, the stage is installed without. Raises
    CommunityError('files') when a delta doesn't give the expected file."""
    if cal.get('format') != 1:
        return False
    tool = os.path.join(pkg, *_path_parts(cal['tool']))
    out = os.path.join(work, 'game-calendars')
    shutil.rmtree(out, ignore_errors=True)
    with own_paks(game) as paks:
        _run([tool, 'to-legacy', '--version', 'UE5_6', '--no-shaders', '--filter', 'DT_RallyWeekendCalendarPreset',
              paks, out], "reading the game's calendars")
    for f in cal['files']:
        base = os.path.join(out, *_path_parts(f['path']))
        if not os.path.isfile(base) or _file_sha(base) != str(f['base']).lower():
            return False
    import base64
    for f in cal['files']:
        d = os.path.join(out, 'delta')
        with open(d, 'wb') as o:
            o.write(base64.b64decode(f['delta']))
        dst = os.path.join(pkg, *_path_parts(reg['from']), *_path_parts(f['path']))
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        apply_delta(os.path.join(out, *_path_parts(f['path'])), d, dst)
        if _file_sha(dst) != str(f['sha256']).lower():
            raise CommunityError('files', '%s did not come out right' % f['path'].rsplit('/', 1)[-1])
    shutil.rmtree(out, ignore_errors=True)
    return True


@changes_mods
def install(game, man, zip_path, force=False, say=None, progress=None, cancel=None, ids=None):
    """The item's files from its zip into ~mods (each checked), and listed as ours. Every file is taken out and
    checked first (as .part files beside them); only then do an older version of it and the packages in the way go and
    the new files take their place, so a zip that fails (damaged, the disk full) leaves the game as it was.
    A package built on this PC (manifest 'assemble') is built first (assemble()), its files then taken from there.
    progress(step, 0..1): how far it is, step 'build' (building it here) then 'install' (into ~mods). cancel() -> True stops
    a driver's mod's while it is being unpacked ('download', 'cancelled'). ids: what the catalogue has now (drivermods.older).
    Raises CommunityError: 'running' (close the game), 'build' (made for another build), 'clash' (other packages
    in the way: force=True replaces them), 'files' (the zip doesn't hold what the manifest says), and assemble()'s."""
    tell = progress or (lambda _s, _f: None)
    if not game:
        raise CommunityError('nogame')
    if game_running():
        raise CommunityError('running', 'close the game first: it keeps its packages open')
    build = game_build(game)
    if man.get('acrBuild') and build and str(man['acrBuild']) != str(build):
        raise CommunityError('build', 'made for ACR build %s; yours is %s' % (man['acrBuild'], build))
    from . import drivermods
    if man.get('mod'):
        return drivermods.install(game, man, zip_path, say, tell, cancel, ids)
    if man.get('tcacr'):
        return build_stage(game, man, zip_path, say, tell)
    theirs = drivermods.in_the_way(game, man)
    if theirs:
        raise CommunityError('files', _('%s has files of the same names in the game: take that one out first.') % theirs)
    clash = clashes(game, man)
    if clash and not force:
        raise CommunityError('clash', ', '.join(clash))
    try:
        return _install(game, man, zip_path, clash, say, tell)
    finally:
        shutil.rmtree(build_dir(), ignore_errors=True)      # (a package built here: its work folder goes, whatever)
        if man.get('kit'):                                  # (a kit's: on the game's drive, ~15 GB while it builds)
            shutil.rmtree(kit_dir(game, man), ignore_errors=True)
            try:
                os.rmdir(os.path.dirname(kit_dir(game, man)))
            except OSError:
                pass


def _install(game, man, zip_path, clash, say, tell):
    reg = man.get('registry')
    tools = registry_tools(game, reg, say) if reg else None       # (before anything changes: the tools to pack it)
    if not reg and man.get('tools'):
        # (a pack that gets Rally Weekend calendars of ours on the PC, stagecalendars.PACKS: Albert Palahí's Tossa.
        # Sando's tools for them, unless on the PC already; without them it installs all the same, Free Practice only)
        try:
            registry_tools(game, {'tools': man['tools']}, say)
        except CommunityError:
            pass
    if reg:
        keep_registry(reg, zip_path)                            # (its stage lists, kept on this PC: checked first)
    if man.get('assemble'):
        built = assemble(game, man, zip_path, say, progress=lambda f: tell('build', f))
    elif man.get('kit'):
        built = build_kit(game, man, zip_path, say, progress=lambda f: tell('build', f))
    else:
        built = None
    # (the game build it was made for: a kit's is built for this one, so guard() takes it out after a game update)
    made_for = str(man.get('acrBuild') or (game_build(game) if man.get('kit') else '') or '')
    if say:
        say(_('Installing…'))
    tell('install', 0.0)
    total, copied = max(1, sum(int(f.get('size') or 0) for f in man['files'])), 0
    dest = mods_dir(game)
    os.makedirs(dest, exist_ok=True)
    parts = []                                           # [(.part file, its name)]: taken out and checked
    renamed = []                                         # (the file entries put in under a name of their own)
    extras = []                                          # [(.part file, its place, as the manifest names it)]: those outside ~mods
    seven = None
    try:
        # (a 7-Zip archive, Seby31's Créquy: its files unpacked first, all at once, on the game's drive)
        seven = None if built else (unpack_7z(game, man, zip_path) if is_7z(zip_path) else None)
        z = None if (built or seven) else zipfile.ZipFile(zip_path)
        try:
            members = {} if z is None else {os.path.basename(i.filename): i for i in z.infolist() if not i.is_dir()}
            paths = {} if z is None else {i.filename.replace('\\', '/'): i for i in z.infolist() if not i.is_dir()}
            for f in man['files']:
                if seven:
                    p = os.path.join(seven, *_path_parts(f.get('from') or f['name']))
                    if not os.path.isfile(p):
                        raise CommunityError('files', '%s is not in the package' % f['name'])
                    opener = lambda p=p: open(p, 'rb')   # noqa: E731
                elif z is None:
                    p = os.path.join(built, f['name'])
                    if not os.path.isfile(p):
                        raise CommunityError('files', '%s was not built' % f['name'])
                    opener = lambda p=p: open(p, 'rb')   # noqa: E731
                else:
                    # (a file at its own place in the zip: Oxmod's ~mods\..., beside menus of the same names)
                    info = paths.get(f['from']) if f.get('from') else members.get(f['name'])
                    if info is None:
                        raise CommunityError('files', '%s is not in the package' % f['name'])
                    opener = lambda info=info: z.open(info)   # noqa: E731
                h = hashlib.sha256()
                tmp = os.path.join(dest, f['name'] + '.part')
                parts.append((tmp, f['name']))
                if seven:                                # (unpacked on the game's drive: checked there, then moved)
                    with opener() as src:
                        for b in iter(lambda: src.read(CHUNK), b''):
                            h.update(b)
                            copied += len(b)
                            tell('install', min(1.0, copied / total))
                    os.replace(p, tmp)
                else:
                    with opener() as src, open(tmp, 'wb') as out:
                        for b in iter(lambda: src.read(CHUNK), b''):
                            out.write(b)
                            h.update(b)
                            copied += len(b)
                            tell('install', min(1.0, copied / total))
                if f.get('sha256') and h.hexdigest() != f['sha256'].lower():     # (a kit's: built here, no sum)
                    raise CommunityError('files', '%s is damaged in the package' % f['name'] if not built
                                         else '%s did not come out right' % f['name'])
                if f.get('renamed'):
                    renamed.append(f)
            for f in man.get('extras') or ():            # (outside ~mods: taken out and checked beside their places too)
                if z is None or f['from'] not in paths:
                    raise CommunityError('files', '%s is not in the package' % f['from'])
                data = z.read(paths[f['from']])
                if hashlib.sha256(data).hexdigest() != f['sha256'].lower():
                    raise CommunityError('files', '%s is damaged in the package' % f['from'])
                p = extra_path(game, f['to'])
                os.makedirs(os.path.dirname(p), exist_ok=True)
                extras.append((p + '.part', p, f['to']))
                with open(p + '.part', 'wb') as out:
                    out.write(data)
        finally:
            if z is not None:
                z.close()
        # (a container under a name of its own: made again under it, its .utoc / .ucas / .pak together, once all are
        # checked; without Sando's tools, its index's id only, as before)
        for f in renamed:
            new = f['name'][:-len('.utoc')] if f['name'].lower().endswith('.utoc') else None
            old = os.path.basename((f.get('from') or f['name']).replace('\\', '/'))
            old = old[:-len('.utoc')] if old.lower().endswith('.utoc') else old.rsplit('.', 1)[0]
            mine = {n.rsplit('.', 1)[1].lower(): tmp for tmp, n in parts
                    if new and n.rsplit('.', 1)[0] == new and n.rsplit('.', 1)[1].lower() in ('utoc', 'ucas', 'pak')}
            if not (new and repack_container(game, mine, old, new)):
                rename_container(next(tmp for tmp, n in parts if n == f['name']), f['name'])
    except (CommunityError, zipfile.BadZipFile, OSError) as e:
        for tmp, *_n in parts + extras:                  # (nothing else was touched)
            _rm(tmp)
        if isinstance(e, CommunityError):
            raise
        raise CommunityError('files', str(e))
    finally:
        if seven:
            shutil.rmtree(seven, ignore_errors=True)
    # every file is here and checked: the older version and what is in the way go, the new files in their place
    written, out_there = [], []
    try:
        if extras:
            _loader(game)
        if game_running():                               # (started while the package was being unpacked)
            raise CommunityError('running', 'close the game first: it keeps its packages open')
        if man['id'] in installed(game):
            uninstall(game, man['id'])
        for i in replaced(game, man):                    # (the items it takes the place of: the same names in the game)
            uninstall(game, i)
        for n in clash:
            _rm(os.path.join(dest, n))
            if os.path.dirname(n):                       # (put in by hand in a folder of its own: that goes when empty)
                try:
                    os.rmdir(os.path.join(dest, os.path.dirname(n)))
                except OSError:
                    pass
        for tmp, n in parts:
            os.replace(tmp, os.path.join(dest, n))
            written.append(n)
        for tmp, p, to in extras:
            os.makedirs(os.path.dirname(p), exist_ok=True)    # (gone with the older version, when it was the last in it)
            os.replace(tmp, p)
            out_there.append(to)
        for n in man.get('off') or ():
            _rm(extra_path(game, 'ue4ss/Mods/%s/enabled.txt' % n))
    except (CommunityError, OSError) as e:
        for tmp, n in parts:                             # (no .part left in ~mods, taken for another mod's file later)
            if n not in written:
                _rm(tmp)
        for tmp, _p, _to in extras:
            _rm(tmp)
        if written:                                      # (what did go in is ours: REMOVE takes it out)
            d = installed(game)
            d[man['id']] = {'version': str(man['version']), 'acrBuild': made_for,
                            'files': written, 'at': int(time.time()), 'partial': True, **({'extras': out_there} if out_there else {})}
            _save_installed(game, d)
        if isinstance(e, CommunityError):
            raise
        raise CommunityError('files', str(e))
    d = installed(game)
    d[man['id']] = {'version': str(man['version']), 'acrBuild': made_for, 'files': written, 'at': int(time.time())}
    if extras:
        d[man['id']].update(extras=out_there, makes=list(man.get('makes') or ()))
    if man.get('kit') or renamed:                        # (made or packed again on this PC: its files are like nobody else's, modprint.py)
        d[man['id']]['built'] = True
    if reg:
        d[man['id']]['registry'] = reg
    _save_installed(game, d)
    if reg:
        if say:
            say(_('Adding it to the stage list…'))
        place_registry(game, reg, tools)
    if os.path.abspath(zip_path) == os.path.abspath(cache_path(man)):
        _rm(zip_path)                                    # (in the game now: the download goes, not one kept a version)
    return written


def _loader(game):
    """UE4SS in the game for a package with a mod of its own (the app puts it there for its own; not yet, or taken out since)."""
    from . import modinstall
    try:
        if modinstall.state(game) in ('none', 'clash'):
            modinstall.install(game)
    except modinstall.InstallError as e:
        raise CommunityError('files', _('The mod loader (UE4SS) this car needs could not be put in the game: %s') % e)


@changes_mods
def remove(game, item):
    """REMOVE on an item: its files, and those of the older items it takes the place of (no longer listed themselves)."""
    man = item.get('package') if isinstance(item.get('package'), dict) else None
    ours = item['id'] in installed(game)
    gone = uninstall(game, item['id'])
    if not ours and copy_in(game, man):                  # (not put in by us: the copy the page shows as INSTALLED)
        for n in older_files(game, man):
            _rm(os.path.join(mods_dir(game), n))
            gone.append(n)
            try:
                os.rmdir(os.path.join(mods_dir(game), os.path.dirname(n)) if os.path.dirname(n) else '')
            except OSError:
                pass
    for i in replaced(game, man):
        gone += uninstall(game, i)
    return gone


def build_stage(game, man, zip_path, say=None, tell=None):
    """An item that is a stage file (manifest 'tcacr': the id its stage gets): unpacked from its archive on the game's drive,
    made on this PC and put in the game (tcstage.install, which lists it). Raises CommunityError."""
    from . import addmod, tcstage
    tell = tell or (lambda _s, _f: None)
    work = os.path.join(game, 'acr', 'Content', 'ACRDaily-adding')
    shutil.rmtree(work, ignore_errors=True)
    try:
        os.makedirs(work)
        tell('build', 0.0)
        at = 0.0                                             # (where the building starts: after the unpacking, if there is any)
        if tcstage.is_bundle(zip_path):                      # (the download is the .tcacr itself: Goworów Gravel, 22 Dec 2026)
            found = [zip_path]
        else:
            at = 0.1
            addmod._unpack(zip_path, work, lambda f: tell('build', at * f))
            found = addmod._stages(work)
        if len(found) != 1 or tcstage.about(found[0])['id'] != man['tcacr']:
            raise CommunityError('files', _("%s isn't a stage ACR Daily can read.") % os.path.basename(zip_path))

        def on(words, frac=None):
            if say:
                say(words)
            if frac is not None:                             # (its own share of putting it in is a moment: the last step)
                tell(*(('install', 0.5) if frac >= 0.99 else ('build', at + (1 - at) * frac)))
        tcstage.install(game, found[0], say=on, item=man['id'])
        tell('install', 1.0)
    except addmod.AddError as e:
        raise CommunityError(e.kind or 'files', str(e))
    except tcstage.StageError as e:
        raise CommunityError('running' if e.kind == 'running' else 'files', str(e))
    except OSError as e:
        raise CommunityError('files', str(e))
    finally:
        shutil.rmtree(work, ignore_errors=True)


@changes_mods
def uninstall(game, item_id):
    """The item's files out of ~mods (only what we put there). Raises CommunityError('running')."""
    if game_running():
        raise CommunityError('running', 'close the game first: it keeps its packages open')
    from . import tcstage
    stages = tcstage.of_item(game, item_id)
    if stages:
        try:
            gone = [n for r in stages.values() for n in r['files']]
            for k in stages:
                tcstage.remove(game, k)
            return gone
        except tcstage.StageError as e:
            raise CommunityError('running' if e.kind == 'running' else 'files', str(e))
    d = installed(game)
    it = d.pop(item_id, None)
    if not it:
        return []
    gone, left = [], []
    for n in it.get('files', []):
        try:
            os.remove(os.path.join(mods_dir(game), n))
        except FileNotFoundError:                        # (gone already)
            pass
        except OSError:                                  # (held open: still ours, still listed, so not lost track of)
            left.append(n)
            continue
        gone.append(n)
    extras = _drop_extras(game, it)
    if left or extras:
        d[item_id] = dict(it, files=left, extras=extras)
        left = left + extras
    _save_installed(game, d)
    if it.get('registry') and not left:                    # (a set's stage list: now for the items of it left)
        try:
            place_registry(game, it['registry'], registry_tools(game, it['registry']))
        except CommunityError:
            if not _registry_members(game, it['registry']):
                _drop_registry(game, it['registry'])
    from . import stageswitch, stagecalendars
    stageswitch.forget(game, 'acrdaily', gone)            # (taken out while hidden: its parked copies go too)
    stagecalendars.drop_orphans(game)                     # (Tossa's Rally Weekend calendars of ours: with it)
    drop_orphan_registries(game)                          # (a set's stage list with none of its stages left)
    if left:
        raise CommunityError('files', "couldn't take out %s" % ', '.join(left))
    return gone


# ---------------------------------------------------------------------- a set's stage list, under a name of ours
# Oxmod's stages (Thierache S1, Chemin des Erables) each come with the set's stage list in three versions (menu\S1_seule,
# menu\Chemin_seul, menu\S1_et_Chemin: the set's location lists the stages that are in the game), every one named
# zz_acrxs_registry_P, as ACR DAILY London's is: a container's id is its name's, so put in as it is it would take
# London's place (and London's would hide it). So the app keeps the three (checked against the catalogue's SHA-256: they
# are the author's files, never shared) and puts in the one for the set's items installed, packed again under the set's
# own name (manifest registry: {name, group, variants: {'<item>[+<item>]': '<path in the zip, no extension>'}, sha256:
# {'<path>.<ext>': sha}, tools: Sando's tool's download}), with retoc (Sando's, as the stage list's: stagelist.tools).

def registry_dir(reg):           # (small, and needed whatever drive is there: never moved, dlfolder._kept)
    return os.path.join(settings.DIR, 'community', 'registry-%s' % reg['group'])


def keep_registry(reg, zip_path):
    """The set's stage lists from the item's zip into the app's folder (each file checked). Raises CommunityError."""
    try:
        with zipfile.ZipFile(zip_path) as z:
            names = {i.filename.replace('\\', '/'): i for i in z.infolist() if not i.is_dir()}
            for stem in reg['variants'].values():
                for x in ('pak', 'ucas', 'utoc'):
                    rel = '%s.%s' % (stem, x)
                    info = names.get(rel)
                    if info is None:
                        raise CommunityError('files', '%s is not in the package' % rel)
                    data = z.read(info)
                    want = str(reg['sha256'].get(rel) or '').lower()
                    if hashlib.sha256(data).hexdigest() != want:
                        raise CommunityError('files', '%s is damaged in the package' % rel)
                    dst = os.path.join(registry_dir(reg), *_path_parts(rel))
                    os.makedirs(os.path.dirname(dst), exist_ok=True)
                    with open(dst + '.tmp', 'wb') as f:
                        f.write(data)
                    os.replace(dst + '.tmp', dst)
    except (zipfile.BadZipFile, OSError) as e:
        raise CommunityError('files', str(e))


def _registry_members(game, reg):
    """The set's items installed: their ids, sorted."""
    return sorted(k for k, v in installed(game).items() if (v.get('registry') or {}).get('name') == reg['name'])


def _drop_registry(game, reg):
    """The set's stage list out of ~mods, a parked copy too (the stage switch's <name>.acrdaily-off). Left parked, the
    next unpark brought it back with none of the set's stages: Thiérache in the game's menu, the game crashing on it
    (Pedrofff86, 5 Dec 2026: Thiérache taken out, Tossa put in, Thiérache still listed)."""
    from .stageswitch import OFF
    for x in ('pak', 'ucas', 'utoc'):
        for o in ('', OFF):
            _rm(os.path.join(mods_dir(game), '%s.%s%s' % (reg['name'], x, o)))


# The stage lists place_registry makes, under a set's own name: Oxmod's. One in ~mods (shown or parked) with none of its
# set's items installed is left over (taken out before _drop_registry took its parked copy too): drop_orphan_registries.
REGISTRY_NAMES = ('zz_acrxs_oxmod_registry_P',)


def drop_orphan_registries(game):
    """A set's stage list of ours with none of the set's items installed (shown or parked) taken out, the game
    closed. -> the names taken out."""
    if not game or game_running():
        return []
    mine = {(v.get('registry') or {}).get('name') for v in installed(game).values()}
    gone = []
    for name in REGISTRY_NAMES:
        if name in mine:
            continue
        from .stageswitch import OFF
        if any(os.path.exists(os.path.join(mods_dir(game), '%s.%s%s' % (name, x, o)))
               for x in ('pak', 'ucas', 'utoc') for o in ('', OFF)):
            _drop_registry(game, {'name': name})
            gone.append(name)
    return gone


_tools_going = threading.Lock()              # (one at a time: a second set waits for the first one's, and has it)


def registry_tools(game, reg, say=None, progress=None):
    """retoc (Sando's tools, as the stage list's: stagelist.tools): on this PC, else his tool downloaded and unpacked
    in the app's folder (the registry's `tools`: the catalogue's copy of it, checked) -> stagelist.tools()'s dict.
    progress(done, total) of the download. Raises CommunityError('tools')."""
    from . import stagelist
    t = stagelist.tools(None, game)                 # (a stage download of his, or his tool unpacked in the app's folder)
    if t:
        return t
    dl = (reg or {}).get('tools')
    if not dl:
        raise CommunityError('tools', "the tools to add it to the game's stage list aren't on this PC")
    from . import stageexport
    if say:
        say(_('Getting the tools…'))
    with _tools_going:
        t = stagelist.tools(None, game)             # (another set's install got them meanwhile)
        if t:
            return t
        for attempt in range(3):                    # (the Internet Archive answers a 404 now and then: 25 Nov 2026)
            try:
                tool = stageexport.unpack_tool(stageexport.fetch_tool(dl, progress))
                break
            except stageexport.ExportError as e:
                if e.kind != 'download' or attempt == 2:
                    raise CommunityError('tools', str(e))
                time.sleep(3)
        t = stagelist.tools(tool, game)
    if not t:
        raise CommunityError('tools', "the tools to add it to the game's stage list aren't on this PC")
    return t


# The set's Rally Weekend (its list has none: Oxmod's stages showed in Free Practice only, and the app's DRIVE for a time
# trial or a daily sets up a Rally Weekend; the user, 25 Nov 2026: "to be run in rally weekend, i need them to work in the
# app for time trial"): the game's calendar table with three of the set's location (1, 2 and 3 days, copies of Wales',
# each day on its stages: stagecalendars.add_calendars, as for WRC Generations'), keyed <key>Weekend<length> as
# rallyweekend.location_preset names an AcrXs stage's (AcrXsThi04FullForward -> AcrXsThiWeekendShort). Read from the
# player's own game (its own containers only: own_paks), edited with UaTool, packed into the set's list.
def add_registry_calendars(game, tools, legacy, cal, work):
    from . import stagecalendars as sc
    with own_paks(game) as paks:
        _run([tools['retoc'], 'to-legacy', '--version', 'UE5_6', '--no-shaders', '--filter', 'DT_RallyWeekendCalendarPreset',
              paks, legacy], "reading the game's calendars")
    for root, _d, files in os.walk(legacy):                     # (only the calendars: not the game's filters beside them)
        for f in files:
            if f.startswith('DT_RallyWeekendCalendarPresetFilters.'):
                _rm(os.path.join(root, f))
    js = {}
    for k in ('calendars', 'tracks'):
        src = os.path.join(legacy, *sc.TABLES[k].split('/')) + '.uasset'
        if not os.path.isfile(src):
            raise CommunityError('assemble', '%s is not where it should be' % sc.TABLES[k].rsplit('/', 1)[-1])
        out = os.path.join(work, k + '.json')
        _run([tools['uatool'], 'dumpjson', src, tools['usmap'], out], 'reading %s' % sc.TABLES[k].rsplit('/', 1)[-1])
        with open(out, encoding='utf-8') as f:
            js[k] = json.load(f)
    variants = []
    for row in sc._rows(js['tracks']):
        loc = sc._prop(row, 'Location')
        if loc is not None and sc._ref(loc)[1] == cal['location']:
            variants += [sc._ref(v)[1] for v in (sc._prop(row, 'Variants') or {}).get('Value') or []]
    if not variants:
        raise CommunityError('assemble', 'no stages of %s in its list' % cal['location'])
    keys = [r['Name'] for r in sc._rows(js['calendars'])]
    if not any(k.startswith(cal['key'] + 'Weekend') for k in keys):     # (its own list had them: as they are)
        try:
            sc.add_calendars(js['calendars'], {cal['location']: variants}, {cal['location']: cal['name']},
                             {cal['location']: cal['key']}, text=cal.get('text') or sc.TEXT)
        except sc.CalendarError as e:
            raise CommunityError('assemble', str(e))
    jp = os.path.join(work, 'calendars.edited.json')
    with open(jp, 'w', encoding='utf-8') as f:
        json.dump(js['calendars'], f)
    dst = os.path.join(legacy, *sc.TABLES['calendars'].split('/')) + '.uasset'
    for x in ('.uasset', '.uexp'):
        _rm(dst[:-len('.uasset')] + x)
    _run([tools['uatool'], 'fromjson', jp, tools['usmap'], dst], 'writing the calendars')
    return variants


def place_registry(game, reg, tools):
    """The set's stage list for its items installed now, packed again under its own name into ~mods (none installed:
    taken out). Raises CommunityError ('tools', 'assemble')."""
    have = _registry_members(game, reg)
    stem = reg['variants'].get('+'.join(have)) if have else None
    if not stem:
        _drop_registry(game, reg)
        return None
    src = os.path.join(registry_dir(reg), *_path_parts(stem))
    if not all(os.path.isfile('%s.%s' % (src, x)) for x in ('pak', 'ucas', 'utoc')):
        raise CommunityError('files', "the set's stage list isn't kept on this PC: install it again")
    from . import stagelist
    work = os.path.join(build_dir(), 'registry')
    shutil.rmtree(work, ignore_errors=True)
    try:
        # (all of it: its tables and the location's logo and tile, T_<location>_Logo / _Tile, beside them: the stage
        # list's reader takes only the tables, and the menu then drew a white box for the logo, 25 Nov 2026)
        legacy, paks = os.path.join(work, 'legacy'), os.path.join(work, 'paks')
        os.makedirs(paks)
        for n in os.listdir(stagelist._paks(game)):
            if n.lower().startswith('global.'):
                shutil.copy2(os.path.join(stagelist._paks(game), n), os.path.join(paks, n))
        for x in ('pak', 'ucas', 'utoc'):
            shutil.copy2('%s.%s' % (src, x), os.path.join(paks, '%s.%s' % (os.path.basename(src), x)))
        _run([tools['retoc'], 'to-legacy', '--version', 'UE5_6', '--no-shaders', paks, legacy], 'reading its stage list')
        if reg.get('calendars'):
            add_registry_calendars(game, tools, legacy, reg['calendars'], work)
        out = os.path.join(work, 'out')
        os.makedirs(out)
        _run([tools['retoc'], 'to-zen', '--no-parallel', '--version', 'UE5_6', legacy, os.path.join(out, reg['name'] + '.utoc')],
             'packing its stage list')
        for x in ('pak', 'ucas', 'utoc'):
            # (the app's folder and the game's drive may differ: moved, not renamed)
            shutil.move(os.path.join(out, '%s.%s' % (reg['name'], x)), os.path.join(mods_dir(game), '%s.%s' % (reg['name'], x)))
    except OSError as e:
        raise CommunityError('assemble', str(e))
    finally:
        shutil.rmtree(work, ignore_errors=True)
    return stem


def guard(game, build=None):
    """Items installed for another build of the game (it has been updated): taken out, so their stale menu registry
    can't hide the game's own rows. -> the ids taken out (the game running: none yet, tried again later)."""
    if not game:
        return []
    build = build or game_build(game)
    if not build:
        return []
    stale = [k for k, v in installed(game).items() if v.get('acrBuild') and str(v['acrBuild']) != str(build)]
    if not stale or game_running():
        return []
    out = []
    for k in stale:
        try:
            uninstall(game, k)
        except CommunityError:                           # (a file held: the rest go, it is tried again later)
            continue
        out.append(k)
    return out


def size_text(n):
    n = float(n or 0)
    for unit in ('B', 'KB', 'MB', 'GB'):
        if n < 1024 or unit == 'GB':
            return ('%.0f %s' if unit in ('B', 'KB') else '%.1f %s') % (n, unit)
        n /= 1024


# ---------------------------------------------------------------------- other tools' stages (the test builds)

_VERSION = r'[A-Za-z0-9][A-Za-z0-9._-]{0,39}'
_FILE = r'[A-Za-z0-9][A-Za-z0-9 ._()-]{0,99}'
# (a manager in one folder of its download: JJ SimLab's "JJSimLab Evo8 Installer 2.0/JJSimLab_Evo8_Installer_2.0.exe")
_MANAGER = r'(?:%s/)?%s' % (_FILE, _FILE)


def manager_package(item):
    """An item installed by its own manager (`install` 'manager': Sando Rally's original stages): its official
    download (the item's `download`: url, name, size, sha256, version, the manager's file, the ACR build it was made
    for) as a package for download(). Raises CommunityError('manifest') for one that doesn't read as one."""
    d = item.get('download') or {}
    try:
        assert re.fullmatch(r'https://[^\s]+', d['url']) and re.fullmatch(_FILE, d['name']) and d['name'].endswith('.zip')
        assert re.fullmatch(_VERSION, str(d['version'])) and re.fullmatch(r'[a-z0-9-]{1,60}', item['id'])
        assert re.fullmatch(r'[0-9a-f]{64}', d['sha256'].lower()) and int(d['size']) > 0
        assert re.fullmatch(_MANAGER, d['manager']) and d['manager'].lower().endswith('.exe')
        assert not any(p in ('.', '..') or p.endswith('.') for p in d['manager'].split('/'))
    except (KeyError, TypeError, ValueError, AttributeError, AssertionError):
        raise CommunityError('manifest', 'not a download: %s' % item.get('id'))
    pack = d.get('pack') if isinstance(d.get('pack'), str) and re.fullmatch(r'[A-Za-z0-9_-]{1,60}', d['pack']) else None
    return {'id': item['id'], 'version': str(d['version']), 'acrBuild': str(d.get('acrBuild') or ''),
            'zip': {'name': d['name'], 'size': int(d['size']), 'sha256': d['sha256'].lower(), 'url': d['url']},
            'zipUrl': d['url'], 'manager': d['manager'], 'files': [], 'page': item.get('page'), 'pack': pack,
            'gameSize': max(0, int(d.get('gameSize') or 0))}


def manager_version(man, state=None):
    """The version of its stage his manager says is installed (his state, found by the download's pack: the
    catalogue's download.pack, e.g. ChileBioBio), or None (no pack named, not listed, no state)."""
    pack = (man or {}).get('pack')
    if not pack:
        return None
    from . import managerdrive
    try:
        with open(state or managerdrive.STATE, encoding='utf-8') as f:
            stages = json.load(f).get('stages') or {}
    except (OSError, ValueError, AttributeError):
        return None
    for st in stages.values() if isinstance(stages, dict) else []:
        if isinstance(st, dict) and str(st.get('pack') or '').lower() == pack.lower() and st.get('version'):
            return str(st['version'])
    return None


def older(a, b):
    """Is version a older than b? ('0.4.2' < '0.4.10' < '0.5'; letters after a number count after it: 0.4.2 < 0.4.2b)"""
    def parts(v):
        return [(int(m.group(1)), m.group(2)) for m in re.finditer(r'(\d+)([A-Za-z]*)', str(v))]
    return parts(a) < parts(b)


def unpacked_dir(man):
    """Where its download is unpacked for its manager: the downloads' folder, community/<id>-<version>."""
    return dlfolder.path('community', '%s-%s' % (man['id'], man['version']))


def manager_exe(man):
    """Its manager, at the top of its unpacked download, or None (not downloaded, or let go)."""
    if not man or not man.get('manager'):
        return None
    p = os.path.join(unpacked_dir(man), *man['manager'].split('/'))
    return p if os.path.isfile(p) else None


def space_needed(man, game):
    """What its download needs that isn't free: [(the folder, bytes short)]: the zip and its unpacked files in the
    app's folder (the zip goes once unpacked), and the stage again in the game's (its manager puts it there)."""
    size = int(man['zip']['size'])
    want = [(dlfolder.root(), 2 * size + (256 << 20)), (game, max(size, int(man.get('gameSize') or 0)) + (256 << 20))]
    try:
        if os.path.isfile(cache_path(man)):
            want[0] = (dlfolder.root(), want[0][1] - size)       # (downloaded already)
    except OSError:
        pass
    short = []
    for folder, need in want:
        probe = folder
        while probe and not os.path.isdir(probe):
            probe = os.path.dirname(probe) if os.path.dirname(probe) != probe else ''
        try:
            free = shutil.disk_usage(probe or folder).free
        except OSError:
            continue
        if free < need:
            short.append((folder, need - free))
    return short


def unpack(man, zip_path, progress=None):
    """Its download unpacked as it comes, for its manager (its own folder, unpacked_dir), then the zip goes. Every
    name in the zip must stay inside that folder. -> the manager's path. Raises CommunityError('files')."""
    dest = unpacked_dir(man)
    tmp = dest + '.part'
    shutil.rmtree(tmp, ignore_errors=True)
    try:
        with zipfile.ZipFile(zip_path) as z:
            infos = z.infolist()
            total, done = sum(i.file_size for i in infos), 0
            root = os.path.realpath(tmp)
            for i in infos:
                name = i.filename.replace('\\', '/')
                target = os.path.realpath(os.path.join(tmp, *[p for p in name.split('/') if p]))
                if os.path.isabs(name) or not (target == root or target.startswith(root + os.sep)):
                    raise CommunityError('files', '%s would land outside its folder' % i.filename)
                if i.is_dir():
                    os.makedirs(target, exist_ok=True)
                    continue
                os.makedirs(os.path.dirname(target), exist_ok=True)
                with z.open(i) as src, open(target, 'wb') as out:
                    for b in iter(lambda: src.read(CHUNK), b''):
                        out.write(b)
                        done += len(b)
                        if progress:
                            progress(done, total)
    except CommunityError:
        shutil.rmtree(tmp, ignore_errors=True)
        raise
    except (zipfile.BadZipFile, OSError) as e:
        shutil.rmtree(tmp, ignore_errors=True)
        raise CommunityError('files', str(e))
    if not os.path.isfile(os.path.join(tmp, *man['manager'].split('/'))):
        shutil.rmtree(tmp, ignore_errors=True)
        raise CommunityError('files', '%s is not in the download' % man['manager'])
    shutil.rmtree(dest, ignore_errors=True)
    os.replace(tmp, dest)
    _rm(zip_path)                                        # (unpacked: the zip goes, 4 GB back)
    return os.path.join(dest, *man['manager'].split('/'))


def child_env(extra=None):
    """The environment for another tool's program started from here: without what this app's own packaging
    (PyInstaller, onefile) sets for itself, which another PyInstaller program (Sando's manager, Stage Exporter's
    worker) would take for its own and then look for its files in this app's folder."""
    env = {k: v for k, v in os.environ.items()
           if not k.startswith(('_PYI_', '_MEIPASS')) and k not in ('PYTHONHOME', 'PYTHONPATH', 'TCL_LIBRARY', 'TK_LIBRARY')}
    env['PYINSTALLER_RESET_ENVIRONMENT'] = '1'
    env.update(extra or {})
    return env


def open_manager(man):
    """Its manager started (Windows), from its own folder. -> the process (wait() on it: the manager closed).
    Raises CommunityError('files') when it isn't there."""
    exe = manager_exe(man)
    if not exe:
        raise CommunityError('files', 'its manager is not downloaded')
    try:
        return subprocess.Popen([exe], cwd=os.path.dirname(exe), env=child_env())
    except OSError as e:
        raise CommunityError('files', str(e))


def manager_install(man, game, item=None, timeout=1800):
    """The stage of its download installed by its own manager, run for the player (managerdrive.py: started from the
    download, its Install pressed, its notes answered, closed once its state lists the stage). Raises CommunityError:
    'running' (the game is open), 'files' (no download), 'manager' (it didn't go: its words; when it asks something
    only the player can answer it is left open)."""
    from . import managerdrive
    exe = manager_exe(man)
    if not exe:
        raise CommunityError('files', 'its manager is not downloaded')
    if game_running():
        raise CommunityError('running')
    try:
        with open(os.path.join(unpacked_dir(man), 'files', 'stage', 'registration.json'), encoding='utf-8') as f:
            pack = json.load(f)['pack']
    except (OSError, ValueError, KeyError, TypeError) as e:
        raise CommunityError('files', 'its download names no stage pack (%s)' % e)
    try:
        managerdrive.install(exe, pack, man['version'], timeout=timeout, env=child_env())
    except managerdrive.ManagerError as e:
        raise CommunityError('manager', e.detail or e.kind)


def delete_download(man):
    """Its unpacked download (and any zip left) let go: its manager can't be opened from here until downloaded again."""
    shutil.rmtree(unpacked_dir(man), ignore_errors=True)
    _rm(cache_path(man))
    _rm(cache_path(man) + '.part')


def download_size(man):
    """The space its unpacked download takes here (0: none)."""
    total = 0
    for dirpath, _dirs, names in os.walk(unpacked_dir(man)):
        for n in names:
            try:
                total += os.path.getsize(os.path.join(dirpath, n))
            except OSError:
                pass
    return total


# the game's own containers (never a stage pack of a tool's): global.utoc, pakchunk12optional-Windows.utoc...
_STOCK = re.compile(r'^(global|pakchunk\d+(optional)?-windows)\.utoc$', re.I)
_PACENOTE = re.compile(rb'DT_Pacenote([A-Za-z0-9_]{3,60})')
PACK_MAX = 256 << 20          # (a stage pack's index is a few MB; a bigger .utoc isn't read)


def stage_packs(game, ids=()):
    """The stage packages in the game (any tool's: the game's own containers left out): {path relative to Paks:
    sorted stage ids}. A package's index (its .utoc) names a stage's pace notes DT_Pacenote<stage id>; the ids given
    (the catalogue's) are looked for by name too, for a tool that names its notes otherwise. {} without the game."""
    paks = os.path.join(game, 'acr', 'Content', 'Paks') if game else ''
    if not paks or not os.path.isdir(paks):
        return {}
    # (a Contour stage's index names its level, ContourLidar<12 hex>, never the stage in the list, ...FullForward)
    want = [(i, re.sub(r'^(ContourLidar[0-9a-f]{12})Full(?:Forward|Reverse)$', r'\1', i).encode()) for i in ids if i]
    out = {}
    for dirpath, dirs, names in os.walk(paks):
        if dirpath[len(paks):].count(os.sep) >= 3:
            dirs[:] = []                                 # (a pack sits in Paks, ~mods or a folder in them)
        for n in names:
            # (ACR Launcher's own: the pace notes edited there name stages that may not be in the game any more)
            if not n.lower().endswith('.utoc') or _STOCK.match(n) or acrlauncher.own(n):
                continue
            p = os.path.join(dirpath, n)
            found = pack_stages(p, want)
            if found:
                out[os.path.relpath(p, paks)] = found
    return out


def pack_of(game, stage_id=None, car_id=None):
    """The container in the game that a stage or a car of a mod is in: (its name, [the stages' ids in it]), or None. A car's own
    blueprint is BC_<its id>."""
    if stage_id:
        want = _stage_keys(stage_id)
        for path, ids in stage_packs(game, [stage_id]).items():
            if any(want & _stage_keys(i) for i in ids):
                return os.path.splitext(os.path.basename(path))[0], ids
        return None
    want = str(car_id or '-').lower()
    for d, _dirs, names in os.walk(os.path.dirname(mods_dir(game)) if game else ''):
        for n in names:
            if n.lower().endswith('.utoc') and not _STOCK.match(n) and not acrlauncher.own(n) and want in blueprints(os.path.join(d, n)):
                return os.path.splitext(n)[0], []
    return None


def mod_cars(game):
    """The names of the mods' cars in the game, and of their parts, as their files write them (blueprints')."""
    out = {}
    for d, _dirs, names in os.walk(mods_dir(game)) if game else ():
        for n in names:
            p = os.path.join(d, n)
            if n.lower().endswith('.utoc') and not _STOCK.match(n) and not acrlauncher.own(n) and blueprints(p):
                try:
                    with open(p, 'rb') as f:
                        out.update((m.decode().lower(), m.decode()) for m in _BLUEPRINT.findall(f.read()))
                except OSError:
                    pass
    return sorted(out.values())


_BLUEPRINT = re.compile(rb'BC_([A-Za-z0-9]{3,60})\.uasset')
_blueprints = {}                 # path -> ((size, time), the names in it): a car is asked for as its row is drawn


def blueprints(utoc):
    """The cars (and their parts) a container has, by its index: their names in small letters. Read again only when it changes."""
    try:
        st = os.stat(utoc)
        key = (st.st_size, st.st_mtime_ns)
        if _blueprints.get(utoc, (None,))[0] != key:
            found = frozenset()
            if st.st_size <= PACK_MAX:
                with open(utoc, 'rb') as f:
                    found = frozenset(m.decode().lower() for m in _BLUEPRINT.findall(f.read()))
            _blueprints[utoc] = (key, found)
        return _blueprints[utoc][1]
    except OSError:
        return frozenset()


def pack_stages(utoc, want=()):
    """The stages a container has, by its index: sorted ids. want: [(id, its bytes)] looked for by name too."""
    try:
        if os.path.getsize(utoc) > PACK_MAX:
            return []
        with open(utoc, 'rb') as f:
            data = f.read()
    except OSError:
        return []
    found = {m.group(1).decode() for m in _PACENOTE.finditer(data)}
    found.update(i for i, b in want if b in data)
    return sorted(found)


# Stages whose package names them otherwise than the game's stage list (read from the packages, 22 Dec 2026): put in by hand,
# with no record of ours, DRIVE and their cards asked to install them again. {the list's id: the package's}
PACK_NAMES = {'rsfafefadefullforward': 'fafefadefullforward', 'rsouninpohjafadefullforward': 'ouninpohjafadefullforward',
              'rsglaukaa01r2forward': 'rsglaukaa01forward'}


def _stage_keys(stage_id):
    k = str(stage_id or '').lower()
    if not k:
        return set()
    return {x.replace('fullforward', 'forward').replace('fullreverse', 'reverse') for x in (k, PACK_NAMES.get(k, k))} | {k}


def car_sets(item):
    """The packages a car (kind 'car') may be in the game as: [(version, [file names, lower case])], the first found
    counts. Its item's `carSets` ([{version, files}]: JJ SimLab's Evo 3.1 names its package by what was there before it,
    and 2.0's is an older version), then its `carFiles` ('' = no version said)."""
    sets = [(str(s.get('version') or ''), s.get('files')) for s in item.get('carSets') or [] if isinstance(s, dict)]
    out = []
    for version, files in sets + [('', item.get('carFiles'))]:
        names = [str(n).lower() for n in files or [] if re.fullmatch(_FILE, str(n))]
        if names:
            out.append((version, names))
    return out


def car_version(item, game):
    """The version of a car its maker's installer puts in (kind 'car') that is in the game: that of the first of its
    car_sets with every file in the game's Paks, in Paks\\~mods or in one folder of ~mods ('' = in, its version not said), or None:
    not in. Its installer can take the car out again (and put it back), so this is looked at each time. One of the pool's
    (`carId`: ACR Launcher's, a maker's own): by its id, whatever its files are called in this game."""
    if game and item.get('carId') and pack_of(game, car_id=item['carId']):
        return ''
    sets = car_sets(item)
    if not game or not sets:
        return None
    have, folders = set(), []
    for folder in (os.path.dirname(mods_dir(game)), mods_dir(game)):
        try:
            have.update(n.lower() for n in os.listdir(folder))
        except OSError:
            pass
    # (ACR Launcher keeps each mod in a folder of its own: ~mods\\Cars\\<mod>)
    for d, _dirs, names in os.walk(mods_dir(game)):
        folders.append({n.lower() for n in names})
    return next((version for version, names in sets if any(all(n in f for n in names) for f in [have] + folders)), None)


def car_in_game(item, game):
    """Whether the car (kind 'car') is in the game, in any version (car_version)."""
    return car_version(item, game) is not None


def stages_in_game(item, packs):
    """The item's stage ids that are in the game's packages (packs: stage_packs())."""
    have_l = {k for ids in (packs or {}).values() for s in ids for k in _stage_keys(s)}
    return [s['stageId'] for s in item.get('stages') or []
            if any(k in have_l for k in _stage_keys(s.get('stageId')))]


def pack_groups(items, packs, game=None, switch=None):
    """The tools whose stages are in the game: {group: [its tool's name, else its items']}. An item's `group` ('sando', 'wrcg',
    'acrdaily'...): its stages in a package, or (this app's own) installed here; a package with no catalogue item's
    stages: its file's name, a group of its own. The game shows only one tool's stages at a time (its one stage
    list): more than one group is a clash. switch: stageswitch.state() (a parked set isn't in the game; looked at
    here when not given)."""
    groups = {}
    known = set()
    ours = set()
    if game:
        if switch is None:
            from . import stageswitch
            switch = stageswitch.state(game)
        ours = {f.lower() for v in installed(game).values() for f in v.get('files') or []}
    for it in items or []:
        g = it.get('group') or it['id']
        mine = game and it['id'] in installed(game) and (switch or {}).get(g) != 'off'
        if stages_in_game(it, packs) or mine:
            label = it.get('tool') or it.get('name') or it['id']     # (the tool that put them in: it takes them out)
            if label not in groups.get(g, []):
                groups.setdefault(g, []).append(label)
        for s in it.get('stages') or []:
            known.update(_stage_keys(s.get('stageId')))
    for path, ids in sorted((packs or {}).items()):
        base = os.path.basename(path).lower()
        if base.endswith('.acrdaily-off'):
            base = base[:-len('.acrdaily-off')]
        if base in ours:
            continue
        if not any(k in known for i in ids for k in _stage_keys(i)):
            groups.setdefault('other:' + path, []).append(os.path.basename(path))
    return groups
