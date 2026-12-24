"""A driver's mod (24 Dec 2026, the user: "set up a way for people to add their own mods so that it can be integrated in game
and for others"): one a player sent in on the site's MODS page, put into the game from DOWNLOADS or by a rally that needs it.

ACR DAILY never has the file: its author keeps it at a link of their own. The site holds what the mod is, that link, and the
size and SHA-256 of the very file its author picked in the form and the admin looked at. The app downloads from the link (or
finds what the player's browser downloaded from its page: community.find_page_download) and puts in that file and no other:
one that differs by a byte is "changed since", said so, and reported to the admin (community.download, 'changed').

In the catalogue it is an item like any other (server src/mods.js itemOf: id 'mod-12', package {mod: true}), but its
manifest names no files: they are looked for in the archive, as for a mod dropped on MY MODS (addmod.py), with its checks:
only .pak / .ucas / .utoc files are taken out, never a name of the game's own or of another mod's, never a broken container,
and nothing in it is ever run. A .tcacr in it is a stage to be built here (tcstage.py).

Its containers are a set of their own whatever their names (stageswitch.learn), and its stages get their Rally Weekend from
the one stage list (stagelist.is_open), which is what makes them drivable in leagues, rallies and cups."""
import os
import shutil
import time

from . import addmod, community, stageswitch, tcstage
from .i18n import _

WORK = 'ACRDaily-mod'                    # (on the game's drive, beside Paks: moved into ~mods from there)


def fill(item, m):
    """What the item says that its package doesn't, kept with the installed one (its card may be gone from the site one
    day): m, the manifest, with it."""
    m['files'] = []
    m['about'] = {'name': str(item.get('name') or item['id'])[:80], 'author': str(item.get('author') or '')[:80],
                  'kind': item.get('kind') or 'other', 'stages': [str(s['stageId']) for s in item.get('stages') or () if s.get('stageId')]}
    return m


_kept = {}                               # game -> [the two records' files as they were, community.installed(), tcstage.installed()]


def _records(game):
    """What the app put into the game, (community.installed(), tcstage.installed()), read again only when either file changed:
    DOWNLOADS asks for every mod on its page twice a second. Only to be looked at."""
    key = []
    for n in (community.INSTALLED, tcstage.RECORD):
        try:
            st = os.stat(os.path.join(community.mods_dir(game), n))
            key.append((st.st_mtime_ns, st.st_size, st.st_ino))
        except OSError:
            key.append(None)
    k = _kept.get(game)
    if k is None or k[0] != key:
        k = _kept[game] = [key, community.installed(game), tcstage.installed(game)]
    return k[1], k[2]


def _made(game, ident):
    """Its stage built here from its .tcacr: [its record] or []."""
    return [r for r in _records(game)[1].values() if r.get('item') == ident]


def group(game, it):
    """The set of stages a catalogue item is part of in this game (stageswitch): a driver's .tcacr stage goes with the others
    built here."""
    return 'tcacr' if it.get('mod') and game and _made(game, it['id']) else it.get('group')


def _same(rec, man):
    """An installed one's record is of this very version."""
    return str(rec.get('version')) == str(man.get('version'))


def status(game, item, man, build):
    """community.status of one: 'installed', 'update', 'wait' (made for another build of the game) or 'install'; no longer
    on the site: 'installed' while it is in the game."""
    have, made = _records(game)[0].get(item['id']), _made(game, item['id'])
    if not man:
        return 'installed' if have or made else 'unavailable'
    if not (not man.get('acrBuild') or not build or str(man['acrBuild']) == str(build)):
        return 'wait'
    if have and _same(have, man):
        return 'installed'
    # (a stage built here is of the game it was built from)
    if any(_same(r, man) and (not build or str(r.get('build')) == str(build)) for r in made):
        return 'installed'
    return 'update' if have or made else 'install'


def orphans(game, ids):
    """The ones in the game that the catalogue has no more (taken off the site, or the site not reached): {id: record}, for
    a row in MY MODS: nothing the app put in is ever left without a way out."""
    return {k: dict(r, name=(r.get('about') or {}).get('name') or k) for k, r in community.installed(game).items()
            if r.get('mod') and k not in ids}


def in_the_way(game, man):
    """A driver's mod in the game with a file of the same name as one of this package's -> its name, or None. (The catalogue's
    own packages take the place of files of the same name that aren't ours: never of one the app put in for the player.)"""
    names = {f['name'].lower() for f in man.get('files') or ()}
    for k, r in community.installed(game).items():
        if r.get('mod') and k != man['id'] and names & {str(n).lower() for n in r.get('files') or ()}:
            return (r.get('about') or {}).get('name') or k
    return None


def install(game, man, path, say=None, tell=None):
    """The mod's download put into the game, an older version of it out. The game is closed and the file is the approved one
    (community.install, community.download). -> the files put in. Raises CommunityError."""
    say, tell = say or (lambda _w: None), tell or (lambda _s, _f: None)
    work = os.path.join(game, 'acr', 'Content', WORK)
    shutil.rmtree(work, ignore_errors=True)
    try:
        os.makedirs(work)
        if tcstage.is_bundle(path):                      # (the download is the .tcacr itself)
            sets, stages = {}, [path]
        else:
            say(_('Unpacking…'))
            tell('install', 0.0)
            addmod._unpack(path, work)
            sets, stages = addmod._collect(work), addmod._stages(work)
        if stages and (sets or len(stages) > 1):
            raise addmod.AddError(_('It holds a stage to build and other mods: its author needs to share them one by one.'))
        if stages:
            out = _build(game, man, stages[0], say, tell)
        elif sets:
            out = _put(game, man, sets, say, tell)
        else:
            raise addmod.AddError(_('No mod for the game in it: it holds no .pak, .ucas or .utoc files, and no .tcacr stage.'))
    except addmod.AddError as e:
        raise community.CommunityError(e.kind or 'files', str(e))
    except tcstage.StageError as e:
        raise community.CommunityError('running' if e.kind == 'running' else 'files', str(e))
    except OSError as e:
        raise community.CommunityError('files', str(e))
    finally:
        shutil.rmtree(work, ignore_errors=True)
    if os.path.abspath(path) == os.path.abspath(community.cache_path(man)):
        community._rm(path)                              # (in the game now: the download goes)
    return out


def _put(game, man, sets, say, tell):
    """Its containers into ~mods (sets: addmod._collect's), listed as ours before the last step, so whatever went in can be
    taken out."""
    mods = community.mods_dir(game)
    os.makedirs(mods, exist_ok=True)
    old = community.installed(game).get(man['id']) or {}
    mine = {str(n).lower() for n in old.get('files') or ()}
    addmod.check(sets, {n.lower() for d in (mods, os.path.dirname(mods)) for n in os.listdir(d)}, mine)
    say(_('Installing…'))
    parts = []
    try:
        for v in sets.values():
            for x in addmod.EXTS:
                if x in v:
                    n = '%s.%s' % (v['stem'], x)
                    parts.append((os.path.join(mods, n + '.part'), n))
                    shutil.move(v[x], parts[-1][0])
        if community.game_running():                     # (started while it was being unpacked)
            raise community.CommunityError('running', 'close the game first: it keeps its packages open')
        if old or tcstage.of_item(game, man['id']):      # (all of the new one is here: its older version out)
            community.uninstall(game, man['id'])
        d = community.installed(game)
        d[man['id']] = {'version': str(man['version']), 'acrBuild': str(man.get('acrBuild') or ''), 'files': [n for _p, n in parts],
                        'at': int(time.time()), 'mod': True, 'about': man.get('about') or {}}
        community._save_installed(game, d)
    except (OSError, community.CommunityError):
        for p, _n in parts:
            community._rm(p)
        raise
    try:
        for p, n in parts:
            os.replace(p, os.path.join(mods, n))
    except OSError:
        for p, _n in parts:
            community._rm(p)
        community.uninstall(game, man['id'])
        raise
    tell('install', 1.0)
    return [n for _p, n in parts]


def _build(game, man, path, say, tell):
    """Its .tcacr made into a stage on this PC and put in (tcstage.install). Its id is made from the file, as the site made it
    for the rallies on it, unless the stage of another file has its two letters already: then this one would get another id
    here and no rally would find it, so it is said instead."""
    a = tcstage.about(path)
    there = tcstage.installed(game)
    other = next((r for k, r in there.items() if k != a['id'] and k[5:7] == a['id'][5:7] and tcstage.item_of(r) != man['id']), None)
    if other and a['id'] not in there:
        raise addmod.AddError(_("It can't be in the game together with %s: both would get the same letters there. Take that one out first.")
                              % other.get('name', '?'))
    mine = [k for k in there if k != a['id'] and tcstage.item_of(there[k]) == man['id'] and k[5:7] == a['id'][5:7]]
    if man['id'] in community.installed(game) or mine:   # (its older version, in containers, or with these letters: out first)
        community.uninstall(game, man['id'])
    tell('build', 0.0)

    def on(words, frac=None):
        say(words)
        if frac is not None:                             # (its own share of putting it in is a moment: the last step)
            tell(*(('install', 0.5) if frac >= 0.99 else ('build', frac)))
    got = tcstage.install(game, path, say=on, item=man['id'])
    d = tcstage.installed(game)
    d[got['id']].update(version=str(man['version']), mod=True)
    tcstage._save(game, d)
    tell('install', 1.0)
    return got['files']


def shown_stages(game):
    """The ids of the stages of the drivers' mods that the game shows now (containers' ones: a .tcacr's are tcstage's)."""
    on = stageswitch.state(game)
    return [s for k, r in community.installed(game).items() if r.get('mod') and on.get(k) == 'on'
            for s in (r.get('about') or {}).get('stages') or ()]
