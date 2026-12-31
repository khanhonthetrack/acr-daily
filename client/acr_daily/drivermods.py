"""A driver's mod (24 Dec 2026, the user: "set up a way for people to add their own mods so that it can be integrated in game
and for others"): a stage or a car (nothing else) one sent in on the site's MODS page, put into the game from DOWNLOADS or by
a rally that needs it.

Its author keeps the file at a link of their own, or uploads it to the site, as they choose (server src/modhost.js: then the package has an
address of ours and no page). The site holds what the mod is, and the
size and SHA-256 of the very file its author picked in the form and the admin looked at. The app downloads from the link (or
finds what the player's browser downloaded from its page: community.find_page_download) and puts in that file and no other:
one that differs by a byte is "changed since", said so, and reported to the admin (community.download, 'changed').

In the catalogue it is an item like any other (server src/mods.js itemOf: id 'mod-12', package {mod: true}), but its
manifest names no files: they are looked for in the archive, as for a mod dropped on MY MODS (addmod.py), with its checks:
only .pak / .ucas / .utoc files are taken out, never a name of the game's own or of another mod's, never a broken container,
and nothing in it is ever run. A .tcacr in it is a stage to be built here (tcstage.py).

Its sender can drive it before anyone else has it (it has to be no more since 28 Dec 2026: the first clean run on it,
anybody's once it is up, opens it for events. Before: "The stages have to be run at least once by the submitter", the user, 24 Dec
2026): the site gives it to their app alone, marked mod.test {total, done, left}, and every clean run on it is sent there by
itself (tests, driven; app.App._contribute) until each stage has one, or the car one: that is what puts them in the pool,
for community time trials and what organizers make.

Its containers are a set of their own whatever their names (stageswitch.learn), and its stages get their Rally Weekend from
the one stage list (stagelist.is_open), which is what makes them drivable in leagues, rallies and cups."""
import os
import re
import shutil
import threading
import time

from . import addmod, carlist, community, gear, stageswitch, tcstage
from .i18n import _, n_

WORK = 'ACRDaily-mod'                    # (on the game's drive, beside Paks: moved into ~mods from there)


def fill(item, m):
    """What the item says that its package doesn't, kept with the installed one (its card may be gone from the site one
    day): m, the manifest, with it."""
    m['files'] = []
    m['about'] = {'name': str(item.get('name') or item['id'])[:80], 'author': str(item.get('author') or '')[:80],
                  'kind': item.get('kind') or 'track', 'stages': [str(s['stageId']) for s in item.get('stages') or () if s.get('stageId')],
                  'location': str(item.get('location') or '')[:60]}
    # (what the game's telemetry calls them, once somebody has driven them: an entry made here says the same, stageentry.py)
    tracks = {str(s['stageId']): str(s['track'])[:80] for s in item.get('stages') or () if s.get('stageId') and s.get('track')}
    if tracks:
        m['about']['tracks'] = tracks
    if (item.get('mod') or {}).get('test'):                 # (mine, put in to be driven first)
        m['about']['test'] = True
    return m


def renew(game, mans):
    """What the site has learnt of the installed ones' stages since they went in (their names in the telemetry): into their record.
    -> whether anything changed (our stage list may name them otherwise: stagelist.stale says)."""
    d = community.installed(game) if game else {}
    new = {k: ((mans.get(k) or {}).get('about') or {}).get('tracks') for k, r in d.items() if r.get('mod')}
    new = {k: t for k, t in new.items() if t and t != (d[k].get('about') or {}).get('tracks')}
    for k, t in new.items():
        d[k]['about'] = dict(d[k].get('about') or {}, tracks=t)
    if new:
        try:
            community._save_installed(game, d)
        except OSError:
            return False
    return bool(new)


def test(it):
    """What is left to drive of a mod of mine that isn't up yet: {total, done, left: [names], ready (all driven: the admin's
    turn)}, or None (anyone's that is up)."""
    return (it.get('mod') or {}).get('test') or None


def tests(data):
    """The ones of mine in the catalogue ({categories: [...]}) that still have runs to be done."""
    return [it for c in (data or {}).get('categories') or () for it in c.get('items') or () if (test(it) or {}).get('left')]


def marked(game):
    """Whether one put in as mine to drive is in this game (the catalogue may not be here yet: the app just started)."""
    have, made = _records(game)
    return any((r.get('about') or {}).get('test') for r in have.values()) or any(r.get('test') for r in made.values())


_CARS = {c.lower() for c in gear.GAME_CARS}


def _its_ids(game, rec):
    """The stages' ids its containers name themselves (their pace notes), whatever its card says."""
    mine = {str(n).lower() for n in rec.get('files') or ()}
    return [i for p, ids in community.stage_packs(game).items() if os.path.basename(p).lower() in mine for i in ids]


def here(game, it):
    """Whether this one is in the game (in any version)."""
    return it['id'] in _records(game)[0] or bool(_made(game, it['id']))


def of_pak(game, pak):
    """The driver's mod ('mod-12') whose container this is, as the app put it in, or None."""
    want = str(pak or '').lower() + '.utoc'
    return next((i for i, rec in _records(game)[0].items()
                 if re.fullmatch(r'mod-\d+', i) and want in {str(n).lower() for n in rec.get('files') or ()}), None)


def driven(game, items, stage_id, car_id):
    """Which of my mods still to be driven (tests()) a clean run was on, by the stage and the car the game's save has:
    [(item, None, or why the run can't count)]. It has to be the file I sent in that is in the game: the one everybody gets."""
    out = []
    for it in items:
        rec = _records(game)[0].get(it['id']) or next(iter(_made(game, it['id'])), None)
        if it.get('kind') == 'track':
            want = community._stage_keys(stage_id)
            ids = [s.get('stageId') for s in it.get('stages') or ()]
            on = any(want & community._stage_keys(i) for i in ids)
            bare = re.sub(r'(full)?(forward|reverse)$', '', str(stage_id or '').lower())
            if not on and rec and want:                      # (its card has another id for it: the site says which it is)
                # (its pace notes named without the direction, as well: AcrbLaCadiereSumene, 27 Dec 2026)
                on = any(want & community._stage_keys(i) or i.lower() == bare for i in _its_ids(game, rec))
        else:
            on = it.get('kind') == 'car' and bool(rec and car_id) and str(car_id).lower() not in _CARS
        if not on:
            continue
        why = None
        if not rec or not _same(rec, it.get('package') or {}):
            why = _("this run doesn't count, because the file you sent isn't the one in your game. Install it from DOWNLOADS, then drive it.")
        elif it.get('kind') == 'car':
            mine = {str(n).lower() for n in rec.get('files') or ()}
            others = [os.path.basename(s) for s in carlist.carriers(game) if os.path.basename(s).lower() + '.utoc' not in mine]
            if others:
                why = _('there are other car mods in your game (%s), so it is not certain which car this was. Take them out for this one run.') \
                    % ', '.join(others[:3])
        out.append((it, why))
    return out


def progress(t):
    """How far my driving of it is, in words: '3 of 24 stages driven. Still to drive: ...'"""
    left = [str(x) for x in t.get('left') or ()]
    some = ', '.join(left[:3]) + (' +%d' % (len(left) - 3) if len(left) > 3 else '')
    return n_('%d of %d stage driven.', '%d of %d stages driven.', t['total']) % (t['done'], t['total']) + (
        ' ' + _('Still to drive: %s.') % some if left else '')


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
    """An installed one's record is of this very version, and this very file (its author may put another file under the same
    number while it isn't up yet)."""
    sha = str((man.get('zip') or {}).get('sha256') or '').lower()
    return str(rec.get('version')) == str(man.get('version')) and str(rec.get('sha256') or sha) == sha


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


def older(game, man, stems, ids):
    """The driver's mods in the game that the site has no more (ids: the site's; None: not known, so none) and this package is
    the new one of: the same file in both, and nothing in the old one that isn't in this (its stages; without any, its files).
    A maker took PS Sassorosso 0.1 off the site and sent 1.0 as a new mod: it said a file was in the way, of a mod no page
    showed (issue #243). -> {id: record}."""
    if ids is None:
        return {}
    names, new, out = {s.lower() for s in stems}, set((man.get('about') or {}).get('stages') or ()), {}
    for k, r in orphans(game, ids).items():
        its = {str(n).rsplit('.', 1)[0].lower() for n in r.get('files') or ()}
        about = r.get('about') or {}
        had = set(about.get('stages') or ())
        if k != man['id'] and not about.get('test') and its & names and (had <= new if had else its <= names):
            out[k] = r
    return out


_one = threading.Lock()                  # (one at a time: they share the work folder)
UNPACKED = 0.95                          # (how far along it is once unpacked: the rest is a moment)


def install(game, man, path, say=None, tell=None, cancel=None, ids=None):
    """The mod's download put into the game, an older version of it out. The game is closed and the file is the approved one
    (community.install, community.download). cancel() -> True stops it while it is being unpacked: nothing is in the game yet.
    ids: the mods the site has now (older). -> the files put in. Raises CommunityError."""
    say, tell, cancel = say or (lambda _w: None), tell or (lambda _s, _f: None), cancel or (lambda: False)
    with _one:                                           # (INSTALL again right after CANCEL: once that one has stopped)
        return _install(game, man, path, say, tell, cancel, ids)


def _install(game, man, path, say, tell, cancel, ids):
    work = os.path.join(game, 'acr', 'Content', WORK)
    shutil.rmtree(work, ignore_errors=True)
    try:
        os.makedirs(work)
        if tcstage.is_bundle(path):                      # (the download is the .tcacr itself)
            sets, stages = {}, [path]
        else:
            say(_('Unpacking…'))
            tell('install', 0.0)
            addmod._unpack(path, work, lambda f: tell('install', UNPACKED * f), cancel)
            sets, stages = addmod._collect(work), addmod._stages(work)
        if stages and (sets or len(stages) > 1):
            raise addmod.AddError(_('It holds a stage to build and other mods: its author needs to share them one by one.'))
        if stages:
            out = _build(game, man, stages[0], say, tell)
        elif sets:
            out = _put(game, man, sets, say, tell, ids)
        else:
            raise addmod.AddError(_('The file contains no mod for the game (no .pak, .ucas or .utoc files and no '
                                    '.tcacr stage).'))
    except addmod.Stopped:
        raise community.CommunityError('download', 'cancelled')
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


def _sha(man):
    return str(man['zip'].get('sha256') or '').lower()


def _put(game, man, sets, say, tell, ids=None):
    """Its containers into ~mods (sets: addmod._collect's), listed as ours before the last step, so whatever went in can be
    taken out."""
    mods = community.mods_dir(game)
    os.makedirs(mods, exist_ok=True)
    old = community.installed(game).get(man['id']) or {}
    gone = older(game, man, sets, ids)
    mine = {str(n).lower() for r in (old, *gone.values()) for n in r.get('files') or ()}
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
        for k in gone:
            community.uninstall(game, k)
        d = community.installed(game)
        d[man['id']] = {'version': str(man['version']), 'acrBuild': str(man.get('acrBuild') or ''), 'files': [n for _p, n in parts],
                        'at': int(time.time()), 'mod': True, 'sha256': _sha(man), 'about': man.get('about') or {}}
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
    d[got['id']].update(version=str(man['version']), mod=True, sha256=_sha(man))
    if (man.get('about') or {}).get('test'):
        d[got['id']]['test'] = True
    tcstage._save(game, d)
    tell('install', 1.0)
    return got['files']


def shown_stages(game):
    """The ids of the stages of the drivers' mods that the game shows now (containers' ones: a .tcacr's are tcstage's)."""
    on = stageswitch.state(game)
    return [s for k, r in community.installed(game).items() if r.get('mod') and on.get(k) == 'on'
            for s in (r.get('about') or {}).get('stages') or ()]
