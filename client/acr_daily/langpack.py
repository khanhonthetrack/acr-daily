"""Uzu Rally Lab's Japanese Language Pack for the game (the user, 22 Dec 2026): Japanese as one more text language of the
game's menus, and two Japanese co-drivers for its pace notes. A row of DOWNLOADS > COMMENTARY (downloads.py).

Not a track or car of the catalogue (community.py): its three files go into ~mods. Nothing of the game's is overwritten.
Up to 0.10.0 a fourth, the co-drivers' voices, went beside the game's own sound banks, and the pack brought the game's list
of sound banks with them in it: so does every car mod, only one copy loads, and beside X7R1's Puma the voices were silent.
From 0.10.1 they are in the pak and it leaves that list alone (RETIRED: the fourth file, taken out by an update).

It holds changed copies of a few of the game's own tables (its options, its names and texts, its interface fonts), so it is
right for one build of the game only: an old one can hide new texts and options. RECORD says for which build it was put
in, and once the game is updated it is taken out as the app starts (guard), as the catalogue's items are."""
import hashlib
import json
import os
import threading
import time
import zipfile

from . import carlist, community, settings, stagelist
from .i18n import _

NAME = 'Japanese Language Pack'
AUTHOR = 'Uzu Rally Lab'
RECORD = 'ACRDaily-japanese.json'                    # (in ~mods: what was put in, for which build)
_MODS = 'acr/Content/Paks/~mods/'
STEM = 'zz_URLJaLangPak_P'
LICENCE = 'LICENSE_IBM-Plex-Sans-JP.txt'             # (the font's, which goes with it: kept in the app's folder)
# as its author sent it (24 Dec 2026), hosted on ACR Daily's GitHub releases like the school
PACK = {'id': 'japanese', 'version': '0.10.1', 'acrBuild': '26756580',
        'zip': {'size': 14088899, 'sha256': 'f5d1a25be45e9faa75377a6d24981ee2cae96ff4c118aab31cc615d3d2463f2e'},
        'zipUrl': 'https://github.com/khanhonthetrack/acr-daily/releases/download/japanese-0.10.1/'
                  'ACR-Japanese-Language-Pack-v0.10.1.zip',
        'files': [
            {'path': _MODS + STEM + '.pak', 'size': 59089211,
             'sha256': 'c9e846a1a98232749b7a83860f9214d01d0aeb890d00341d8871a526de601506'},
            {'path': _MODS + STEM + '.ucas', 'size': 74951,
             'sha256': '7941f74be62824e09426d7fb176bc530eb901e75413aafed32e0ef60fa2d625c'},
            {'path': _MODS + STEM + '.utoc', 'size': 2329,
             'sha256': '97120b501428e6933e946ad2ed30edcb83602c13c35f27df43f31ba54d487a0d'}]}
# files of its versions before that it has no more (its own, not the game's: taken out by an update and by REMOVE)
RETIRED = ('acr/Content/FMod/Desktop/Dialogue/General/FMB_PacenotesJA.bank',)
# a version before copied in by hand, as its README says: its files' sizes ({path: size})
BEFORE = ({_MODS + STEM + '.pak': 12565036, _MODS + STEM + '.ucas': 105042, _MODS + STEM + '.utoc': 2485},)   # (0.10.0)


class PackError(Exception):
    """Its words are the player's."""


def _at(game, path):
    return os.path.join(game, *path.split('/'))


def record(game):
    """What the app put in: {version, acrBuild, files: [paths], at}, or None."""
    try:
        with open(os.path.join(community.mods_dir(game), RECORD), encoding='utf-8') as f:
            r = json.load(f)
    except (OSError, ValueError, TypeError):
        return None
    return r if isinstance(r, dict) and isinstance(r.get('files'), list) else None


def _sizes(game, files):
    try:
        return all(os.path.getsize(_at(game, p)) == n for p, n in files.items())
    except OSError:
        return False


def _by_hand(game):
    """Copied in by the player, as its README says: 'ready' this very pack, 'update' one before it, None not there."""
    if _sizes(game, {f['path']: f['size'] for f in PACK['files']}):
        return 'ready'
    return 'update' if any(_sizes(game, b) for b in BEFORE) else None


def fits(game):
    build = community.game_build(game)
    return not build or build == PACK['acrBuild']


def state(game):
    """'none', 'ready', 'update' (a newer pack), 'broken' (files of it gone, or the game was updated since)."""
    if not game:
        return 'none'
    r = record(game)
    if r is None:
        hand = _by_hand(game)
        return (hand if fits(game) else 'broken') if hand else 'none'
    build = community.game_build(game)
    if build and str(r.get('acrBuild')) != build or not all(os.path.isfile(_at(game, p)) for p in r['files']):
        return 'broken'
    return 'ready' if r.get('version') == PACK['version'] else 'update'


def clash(game):
    """Another mod in the game that changes a game file this pack changes too (its name), or None: only one of them would
    work. Not the tables the app puts together from every mod's copy (carlist.SHARED), on a build it can."""
    from . import modhealth
    mods = community.mods_dir(game)
    mine = modhealth.chunks(os.path.join(mods, STEM + '.utoc.part')) or set()
    if stagelist.supported(game):
        mine = mine - carlist.SHARED_IDS
    for n in sorted(os.listdir(mods)):
        stem, dot, ext = n.rpartition('.')
        if dot and ext.lower() == 'utoc' and stem.lower() != STEM.lower() and \
                mine & (modhealth.chunks(os.path.join(mods, n)) or set()):
            return stem
    return None


def install(game, tell=None, stop=None):
    """Downloaded, each file checked beside its place, then all of them put in. tell(words, fraction)."""
    tell = tell or (lambda _w, _f: None)
    if not game:
        raise PackError(_("Can't find the game."))
    if community.game_running():
        raise PackError(_('Close the game first.'))
    if not fits(game):
        raise PackError(_('Made for another version of the game: wait for a newer one.'))
    z = community.download(PACK, lambda done, size: tell(_('Downloading…'), 0.9 * done / max(1, size)),
                           lambda: stop is not None and stop.is_set())
    tell(_('Installing…'), 0.9)
    parts = []
    try:
        with zipfile.ZipFile(z) as f:
            for x in PACK['files']:
                p = _at(game, x['path'])
                os.makedirs(os.path.dirname(p), exist_ok=True)
                parts.append(p)
                h = hashlib.sha256()
                with f.open(x['path']) as src, open(p + '.part', 'wb') as out:
                    for b in iter(lambda: src.read(community.CHUNK), b''):
                        h.update(b)
                        out.write(b)
                if h.hexdigest() != x['sha256']:
                    raise PackError(_("Couldn't: %s") % os.path.basename(p))
            other = clash(game)
            if other:
                raise PackError(_('%s changes the same files of the game: take it out first.') % other)
            if community.game_running():
                raise PackError(_('Close the game first.'))
            kept = os.path.join(settings.DIR, 'japanese')
            os.makedirs(kept, exist_ok=True)
            with open(os.path.join(kept, LICENCE), 'wb') as out:
                out.write(f.read(LICENCE))
        # (the record first: whatever goes in is then known as ours, and REMOVE takes it out)
        with open(os.path.join(community.mods_dir(game), RECORD), 'w', encoding='utf-8') as f:
            json.dump({'version': PACK['version'], 'acrBuild': PACK['acrBuild'], 'files': [x['path'] for x in PACK['files']],
                       'at': int(time.time())}, f, indent=1)
        for p in parts:
            os.replace(p + '.part', p)
        for p in RETIRED:                                # (nothing uses it now: one held open goes with REMOVE)
            community._rm(_at(game, p))
    except (OSError, KeyError, zipfile.BadZipFile) as e:
        raise PackError(_("Couldn't: %s") % e)
    finally:
        for p in parts:
            community._rm(p + '.part')
    if os.path.abspath(z) == os.path.abspath(community.cache_path(PACK)):
        community._rm(z)
    tell(_('Installing…'), 1.0)


def uninstall(game):
    """Its files out of the game (one copied in by hand too). -> whether there was one."""
    if community.game_running():
        raise PackError(_('Close the game first.'))
    r = record(game)
    if r is None and not _by_hand(game):
        return False
    known = {x['path'] for x in PACK['files']}
    # (what an older version put in too: its record names them)
    for p in [*(known if r is None else [p for p in r['files'] if p in known]), *RETIRED]:
        try:
            os.remove(_at(game, p))
        except FileNotFoundError:
            pass
        except OSError as e:                             # (held open: its record stays, REMOVE again later)
            raise PackError(_("Couldn't: %s") % e)
    community._rm(os.path.join(community.mods_dir(game), RECORD))
    return True


def guard(game):
    """The game updated since the app put it in: taken out (not with the game running: the next time). -> whether it was."""
    r = record(game) if game else None
    build = community.game_build(game) if r else None
    if not build or str(r.get('acrBuild')) == build or community.game_running():
        return False
    try:
        return uninstall(game)
    except PackError:
        return False


class LangPack:
    """The app's: its row in DOWNLOADS."""

    def __init__(self, app):
        self.app = app
        self.busy, self.frac, self.error = None, None, None   # (its words while it goes; why it failed)
        self._stop = threading.Event()
        self._st = (None, -1e9)

    def game(self):
        return getattr(self.app, '_community_game', None)

    def state(self):
        """state(), looked at every 5 s at most (the page asks twice a second)."""
        if time.monotonic() - self._st[1] > 5.0:
            self._st = (state(self.game()), time.monotonic())
        return self._st[0]

    def _do(self, words, fn):
        if self.busy:
            return
        self.busy, self.frac, self.error = words, None, None
        self._stop.clear()

        def go():
            try:
                fn()
            except Exception as e:                            # (never the app's end)
                if not self._stop.is_set():
                    self.error = str(e) if isinstance(e, PackError) else _("Couldn't: %s") % e
            finally:
                self._st = (None, -1e9)
                self.busy, self.frac = None, None
                lists = getattr(self.app, '_lists_update', None)
                if lists is not None:                         # (its names among the other mods': carlist.py)
                    from .app import ui
                    ui(self.app.root, lambda: lists(force=True))
        threading.Thread(target=go, daemon=True, name='langpack').start()

    def install(self):
        def tell(words, frac):
            self.busy, self.frac = words, frac
        self._do(_('Downloading…'), lambda: install(self.game(), tell, self._stop))

    def uninstall(self):
        self._do(_('Uninstalling…'), lambda: uninstall(self.game()))

    def can_stop(self):
        return bool(self.busy) and self.frac is not None and self.frac < 0.9

    def stop(self):
        self._stop.set()


def of(app):
    """The app's LangPack (made once)."""
    p = getattr(app, 'langpack', None)
    if p is None:
        p = app.langpack = LangPack(app)
    return p
