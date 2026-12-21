"""Where the downloads are kept (the user, 17 Dec 2026: "allow the user to pick where to choose downloads (not just disk
c)"): the app's own folder (%APPDATA%\\ACR Daily, on the Windows drive) until the player picks another in DOWNLOADS.

Only what is big goes there (FOLDERS): the commentary's voices, the tracks' and cars' downloads while they are put in the
game, the licences' stages as they are made, the tools that make them. The settings, the runs and the small lists of what
this app put in the game (KEEP) stay in the app's folder: a drive that isn't plugged in must not make the app forget them.
What is installed in the game is in the game's own folder, wherever Steam has it.

The choice is a file of its own (FILE), not settings.json's: the app's own copy of the settings, saved whole on any change,
would write it over (as it did remix's state, 3 Dec 2026).

Picking another folder takes what is here along: every file copied (on the same drive: linked, at once), then the choice
written, then the old ones deleted. Stopped or failed before that, nothing has changed. Old files still in use then are
deleted the next time DOWNLOADS opens ('left')."""
import json
import os
import shutil
import threading

from . import settings
from .i18n import _

FILE = 'downloads-folder.json'             # in settings.DIR: {'folder': path, 'left': an old one with files still to delete}
NAME = 'ACR Daily'                         # the folder made in the one picked: never the player's own files among ours
FOLDERS = ('community', 'commentary', 'remix', 'tools', 'liveries')
SPARE = 1 << 30                            # (free space left over on the new drive)
CHUNK = 4 << 20
_lock = threading.Lock()
_known = {}                                # settings.DIR -> what FILE says (asked many times a second by DOWNLOADS' rows)


class FolderError(Exception):
    """Why a folder can't be used, in words for the player. stopped: they pressed STOP themselves."""

    def __init__(self, words, stopped=False):
        super().__init__(words)
        self.stopped = stopped


def _read():
    with _lock:
        got = _known.get(settings.DIR)
        if got is None:
            try:
                with open(os.path.join(settings.DIR, FILE), encoding='utf-8') as f:
                    got = json.load(f)
            except (OSError, ValueError):
                got = {}
            _known[settings.DIR] = got = got if isinstance(got, dict) else {}
        return dict(got)


def _write(d):
    with _lock:
        os.makedirs(settings.DIR, exist_ok=True)
        path = os.path.join(settings.DIR, FILE)
        with open(path + '.tmp', 'w', encoding='utf-8') as f:
            json.dump(d, f)
        os.replace(path + '.tmp', path)
        _known[settings.DIR] = dict(d)


def _same(a, b):
    return os.path.normcase(os.path.abspath(a)) == os.path.normcase(os.path.abspath(b))


def _inside(path, folder):
    """Is path in folder, or the folder itself?"""
    p, f = (os.path.normcase(os.path.abspath(x)).rstrip(os.sep) + os.sep for x in (path, folder))
    return p.startswith(f)


def root():
    """The downloads' folder."""
    got = _read().get('folder')
    return got if isinstance(got, str) and os.path.isabs(got) else settings.DIR


def path(*parts):
    return os.path.join(root(), *parts)


def ready():
    """None, or why nothing can be downloaded now: its drive isn't there (an external one, not plugged in)."""
    r = root()
    if _same(r, settings.DIR) or os.path.isdir(r):
        return None
    return _("Your downloads folder isn't there: %s. Connect its drive, or pick another folder.") % r


def _kept(top, rel):
    """The small files that stay in the app's folder (remix.state_dir, community.registry_dir)."""
    first = rel.replace('\\', '/').split('/')[0]
    return (top == 'remix' and first.split('.json')[0] in ('state', 'versions')) or \
        (top == 'community' and first.startswith('registry-'))


def files(folder):
    """The downloads in folder: [(path from there, size, time)]."""
    out = []
    for top in FOLDERS:
        base = os.path.join(folder, top)
        for d, _dirs, names in os.walk(base):
            for n in names:
                p = os.path.join(d, n)
                if _kept(top, os.path.relpath(p, base)):
                    continue
                st = os.stat(p)
                out.append((os.path.relpath(p, folder), st.st_size, st.st_mtime))
    return out


def size():
    """Bytes kept in the downloads' folder now."""
    try:
        return sum(n for _p, n, _t in files(root()))
    except OSError:
        return 0


def target(picked, game=None):
    """The folder to use for the one the player picked: 'ACR Daily' in it (or itself, when it is named so). Raises
    FolderError when it can't be."""
    picked = os.path.abspath(os.path.normpath(picked))
    new = picked if os.path.basename(picked).lower() == NAME.lower() else os.path.join(picked, NAME)
    if game and _inside(new, game):
        raise FolderError(_("That is the game's own folder. Pick another one."))
    if any(_inside(new, os.path.join(r, top)) for r in (root(), settings.DIR) for top in FOLDERS):
        raise FolderError(_('That folder is inside the downloads themselves. Pick another one.'))
    made = not os.path.isdir(new)
    probe = os.path.join(new, '.acr-daily-test')
    try:
        os.makedirs(new, exist_ok=True)
        with open(probe, 'wb') as f:
            f.write(b'x')
        os.remove(probe)
        if made:
            os.rmdir(new)                  # (nothing left behind when the player says no)
    except OSError as e:
        raise FolderError(_("Can't write in that folder: %s") % (e.strerror or e)) from None
    return new


def _device(p):
    while not os.path.exists(p) and os.path.dirname(p) != p:
        p = os.path.dirname(p)
    return os.stat(p).st_dev


def _there(dst, n, t):
    """Is this file at its new place already, whole? (a move stopped by the PC going off goes on from there; a USB
    drive's times are to 2 seconds)"""
    try:
        st = os.stat(dst)
    except OSError:
        return False
    return st.st_size == n and abs(st.st_mtime - t) <= 2


def _copy(src, dst, link, told, stop):
    tmp = dst + '.moving'
    if os.path.exists(tmp):
        os.remove(tmp)
    try:
        if link:
            try:
                os.link(src, tmp)
                told(os.path.getsize(tmp))
                os.replace(tmp, dst)
                return
            except OSError:                # (a drive without links: copied)
                if os.path.exists(tmp):
                    os.remove(tmp)
        with open(src, 'rb') as f, open(tmp, 'wb') as out:
            for b in iter(lambda: f.read(CHUNK), b''):
                if stop():
                    raise FolderError(_('Stopped: your downloads are where they were.'), stopped=True)
                out.write(b)
                told(len(b))
        shutil.copystat(src, tmp)
        os.replace(tmp, dst)
    except BaseException:
        try:
            os.remove(tmp)
        except OSError:
            pass
        raise


def _empty(folder):
    """The empty folders of ours in it deleted, then itself when nothing else is in it (never the app's own)."""
    for top in FOLDERS:
        for d, _dirs, _names in os.walk(os.path.join(folder, top), topdown=False):
            try:
                os.rmdir(d)
            except OSError:
                pass
    if not _same(folder, settings.DIR):
        try:
            os.rmdir(folder)
        except OSError:
            pass


def _delete(folder):
    """The downloads in an old folder deleted -> True when all are gone."""
    if _same(folder, root()):
        return True
    gone = True
    try:
        for rel, _n, _t in files(folder):
            try:
                os.chmod(os.path.join(folder, rel), 0o666)      # (a read-only one can't be deleted on Windows)
                os.remove(os.path.join(folder, rel))
            except OSError:
                gone = False               # (in use)
    except OSError:
        gone = False
    _empty(folder)
    return gone


def tidy():
    """What an earlier move couldn't delete (a file in use), deleted now."""
    d = _read()
    if d.get('left') and os.path.isdir(d['left']) and _delete(d['left']):
        d = _read()
        d.pop('left', None)
        _write(d)


def move(new, tell=None, stop=None, let_go=None):
    """The downloads to the folder `new` (target()'s), used from then on. tell(bytes done, of); stop() -> True stops it;
    let_go(): what has files there open is told, before the old ones go. -> True, or False when some old files are still
    there (tidy). Raises FolderError: nothing has changed."""
    tell, stop = tell or (lambda _a, _b: None), stop or (lambda: False)
    old, made = root(), []
    if _same(old, new):
        return True
    missing = ready()
    try:
        if not missing:                    # (its drive gone for good: from nothing, in the new folder)
            tidy()
            link = _device(old) == _device(new)
            for _turn in range(3):         # (again: what came in while it was copied)
                todo = [x for x in files(old) if not _there(os.path.join(new, x[0]), x[1], x[2])]
                if not todo:
                    break
                total, done = sum(n for _p, n, _t in todo), [0]
                at = new
                while not os.path.isdir(at) and os.path.dirname(at) != at:
                    at = os.path.dirname(at)
                free = shutil.disk_usage(at).free
                if not link and free < total + SPARE:
                    from .community import size_text
                    raise FolderError(_('Not enough free space: %s more is needed in %s.') % (size_text(total + SPARE - free), new))

                def told(n):
                    done[0] += n
                    tell(done[0], total)
                for rel, _n, _t in todo:
                    if stop():
                        raise FolderError(_('Stopped: your downloads are where they were.'), stopped=True)
                    dst = os.path.join(new, rel)
                    os.makedirs(os.path.dirname(dst), exist_ok=True)
                    fresh = not os.path.exists(dst)
                    _copy(os.path.join(old, rel), dst, link, told, stop)
                    if fresh:
                        made.append(dst)
            else:
                if any(not _there(os.path.join(new, p), n, t) for p, n, t in files(old)):
                    raise FolderError(_('The downloads changed while they were moved: try again.'))
        os.makedirs(new, exist_ok=True)
        d = {} if _same(new, settings.DIR) else {'folder': new}
        _write(dict(d, left=old) if not missing else d)
    except (FolderError, OSError) as e:
        for p in made:
            try:
                os.remove(p)
            except OSError:
                pass
        _empty(new)
        raise e if isinstance(e, FolderError) else FolderError(
            _("Couldn't move your downloads: %s. They are where they were.") % (e.strerror or e)) from None
    if missing:
        return True
    if let_go:
        let_go()
    if not _delete(old):
        return False
    _write(d)
    return True
