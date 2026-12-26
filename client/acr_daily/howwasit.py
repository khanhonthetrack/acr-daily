"""HOW WAS IT?: five stars to click right after a community track was driven to the finish (26 Dec 2026): that is when a driver has
an opinion of it, not in DOWNLOADS, where they come to look for the next one. The stars are the track's own (stars.py, server
src/ratings.js).

Asked once a track: not again once it has stars of theirs, or was put away with NO THANKS. Never while driving, nor between the stages
of an event: once it is over, all its tracks in one window. A mod of one's own isn't asked about (nobody rates their own).

Where: in the place of the post-race interview (questionnaire.py), over the stage after the finish and on the menu's pages; as a line
in it when it asks for a comment alone, after it when it has its three steps. Its switch is SETTINGS › Post-race interview, and one
of its own under it. Its buttons are "quiz:..." ones: the only ones the game's mod passes on over a stage (appui.lua)."""
import math
import os
import threading
import time

from . import settings
from .i18n import _
from .judge import FINISH_FREEZE_S, teleported

SETTING, ASKED = 'askStars', 'starsAsked'     # settings.json: asked at all; the tracks put away with NO THANKS
KEEP = 300                                    # (of those, the newest)
SURE_S = 3.0                                  # the clock stopped this long, the car rolling on: a finish
ROLLED_M = 2.0
SAVE_S = 11                                   # the game's save waited for, which says the stage (app._save_says): MOD_SAVE_S less SURE_S,
                                              # or it could be the next stage's by then
THANKS_S = 2.5                                # a line with its stars given stays this long
SHOWN = 4                                     # lines at a time


class Finish:
    """A stage driven from its start to its finish, whatever it was started from, and with resets too (recorder.py wants a clean run).
    At the finish the stage clock stops and the car rolls on; in the pause menu the car stands still, and put back on the road by a
    reset it jumps."""

    def __init__(self):
        self.state = 'idle'                   # idle | running | over (finished: until the next start line)
        self._last = self._run = None
        self._stop = None                     # the clock standing still: [since when, where the car was, has it rolled on]

    def feed(self, f, now):
        """A frame (None: no stage, or one missed) -> {'track', 'car'} once, at a finish, else None."""
        if f is None or not f.track:
            return self._over() if self._done(now, FINISH_FREEZE_S) else None      # (its results left at once)
        prev, self._last = self._last, f
        if f.clock_ms <= 0 or self._run and f.track != self._run['track']:         # (a start line, another stage)
            got = self._over() if self._done(now, FINISH_FREEZE_S) else None
            self.state, self._run, self._stop = 'idle', None, None
            return got
        if self.state == 'idle' and prev is not None and prev.clock_ms <= 0:
            self.state, self._run, self._stop = 'running', {'track': f.track, 'car': f.car}, None
        if self.state != 'running':
            return None
        if f.clock_ms != prev.clock_ms:
            self._stop = None
        elif self._stop is None or teleported(math.dist((prev.x, prev.z), (f.x, f.z)), f.t - prev.t, max(prev.speed, f.speed)):
            self._stop = [now, (f.x, f.z), False]
        elif math.dist(self._stop[1], (f.x, f.z)) > ROLLED_M:
            self._stop[2] = True
        return self._over() if self._done(now, SURE_S) else None

    def _done(self, now, for_s):
        s = self._stop
        return self.state == 'running' and s is not None and s[2] and now - s[0] >= for_s

    def _over(self):
        got, self._run, self._stop, self.state = self._run, None, None, 'over'
        return got


# ---------------------------------------------------------------------- which track, and whether to ask
def wanted(app):
    from . import questionnaire
    return questionnaire.wanted(app) and (getattr(app, 's', None) or {}).get(SETTING, True) is not False


def track_of(app, data, stage_id):
    """The community track this stage is of, the one in the game first (two of them may have a stage of the same id), or None."""
    from .community import _stage_keys
    want = _stage_keys(stage_id)
    hits = [it for c in (data or {}).get('categories') or () if c.get('id') == 'tracks' for it in c.get('items') or ()
            if any(want & _stage_keys(s.get('stageId')) for s in it.get('stages') or ())]

    def here(it):
        try:
            return app._community_status(it) in ('installed', 'update')
        except Exception:
            return False
    return next((it for it in hits if here(it)), hits[0] if hits else None)


def asks(app, data, it):
    """Is this driver to be asked about it?"""
    ratings, mod = (data or {}).get('ratings'), it.get('mod') or {}
    if ratings is None or (ratings.get(str(it['id'])) or {}).get('mine'):      # (a server without them; or rated)
        return False
    me = str((app.s or {}).get('steamId') or '')
    if mod.get('test') or me and str(mod.get('by') or '') == me:
        return False
    return str(it['id']) not in ((app.s or {}).get(ASKED) or ())


def finished(app, run):
    """A stage driven to the finish: is it a community track's, and is it to be asked about? (The stage's id is the game's save's: a thread.)"""
    if not run or not wanted(app) or not (app.s or {}).get('token') or not app.api.configured:
        return
    w = getattr(app, 'watch', None)
    if w is not None and getattr(w, 'on', False):
        return
    from .questionnaire import _app_ui
    ui = _app_ui(app)

    def go():
        try:
            stage_id, _car = app._save_says(run, SAVE_S)
            if not stage_id:
                return
            data = app.community_data
            if data is None:                              # (the app just started)
                from . import community
                data = community.catalog(app.api)
            it = track_of(app, data, stage_id)
            if it is not None and asks(app, data, it):
                ui(ask, app, it, stage_id)
        except Exception as e:                            # (no internet: another time)
            from . import waiting
            waiting.note('how was it: %r' % (e,))
    threading.Thread(target=go, daemon=True, name='how-was-it').start()


def ask(app, it, stage_id=None):
    q = _list(app)
    if any(x['id'] == str(it['id']) for x in q):
        return
    q.append({'id': str(it['id']), 'name': it.get('name') or str(it['id']), 'n': 0, 'err': None, 'at': None, 'event': _event_of(app, stage_id, it['id'])})


def _list(app):
    q = getattr(app, 'stars_ask', None)
    if not isinstance(q, list):
        q = app.stars_ask = []
    return q


def _event_of(app, stage_id, ident):
    """The event being driven, if this stage is one of its: its id."""
    from .community import _stage_keys
    run = getattr(app, 'league_run', None)
    ev = (run or {}).get('ev') or {}
    want = _stage_keys(stage_id)
    return ev.get('id') if any(
        want & _stage_keys(s.get('stageId')) or s.get('requires') == ident for s in ev.get('stages') or ()) else None


def _held(app, x):
    """An event's stage while the event goes on: its break is short, and the same track may come again."""
    run = getattr(app, 'league_run', None)
    return x['event'] is not None and bool(run) and not run.get('over') and (run.get('ev') or {}).get('id') == x['event']


def _due(app):
    q = _list(app)
    now = time.monotonic()
    q[:] = [x for x in q if x['at'] is None or now - x['at'] < THANKS_S]
    return [x for x in q if not _held(app, x)]


def up(app):
    """The tracks to be asked about now, as many as are shown."""
    return _due(app)[:SHOWN]


# ---------------------------------------------------------------------- answered
def give(app, n, ident):
    """A star clicked."""
    x = next((x for x in _list(app) if x['id'] == ident), None)
    if x is None or x['n'] or not 1 <= n <= 5:
        return
    x['n'], x['err'] = n, None

    def why(words):
        x['n'], x['err'] = 0, words

    def thanks():
        x['at'] = time.monotonic()
    app.item_rate(ident, n, why, thanks)


def click(app, what):
    """'<n>:<item>': a star; 'no': NO THANKS."""
    if what == 'no':
        no_thanks(app)
        return
    n, _sep, ident = what.partition(':')
    if n.isdigit():
        give(app, int(n), ident)


def no_thanks(app):
    """NO THANKS: put away, and not asked about these again (their stars are in DOWNLOADS)."""
    gone = [x for x in _due(app) if not x['n']]              # (the ones after those on the screen too)
    app.s[ASKED] = (list(app.s.get(ASKED) or ()) + [x['id'] for x in gone])[-KEEP:]
    app.save_settings()
    put_away(app)


def put_away(app):
    """Gone from sight (the interview's LATER: both at once), nothing kept of it: the next finish asks."""
    seen = {x['id'] for x in _due(app)}
    app.stars_ask = [x for x in _list(app) if x['id'] not in seen]


# ---------------------------------------------------------------------- drawn
def star_png(full):
    """A star for the game's pages (its font has none), full or its outline -> the PNG's path, made once, or None (no Pillow)."""
    from . import photos, stars
    from .ingamekit import PICS_DIR
    if photos.Image is None:
        return None
    out = os.path.join(settings.DIR, PICS_DIR, 'star-%s.png' % ('full' if full else 'line'))
    if not os.path.exists(out):
        try:
            im = stars.one(72, stars.GIVEN, None if full else 0.13)
            os.makedirs(os.path.dirname(out), exist_ok=True)
            im.save(out + '.tmp', 'PNG')
            os.replace(out + '.tmp', out)
        except (OSError, ValueError):
            return None
    return out


def lines(app, kit):
    """A line a track: its name, its five stars, and how that went."""
    tracks, out = up(app), []
    if not tracks:
        return out
    row, sp, txt, size, btn, img, c = (kit[k] for k in ('row', 'sp', 'txt', 'size', 'btn', 'img', 'c'))
    full, line = star_png(True), star_png(False)
    for x in tracks:
        five = []
        for n in range(1, 6):
            on = n <= x['n']
            face = img(full if on else line, 34, 34) if full and line else txt(str(n), 20, 'bold', c['ACC'] if on else c['WHITE'])
            five.append(btn('quiz:star:%d:%s' % (n, x['id']), c=face, bg=c['PANEL'], hov=c['LINE2'], foc=c['ACC'], p=[8, 5, 8, 5], r=2))
        said = _('Thanks!') if x['at'] is not None else _('Not sent: %s') % x['err'] if x['err'] else None
        out.append(row(size(txt(x['name'], 18, 'semi', c['WHITE'], wrap=True), w=300, va='c'), sp(12), *five, sp(14),
                       txt(said, 16, 'medium', c['BAD'] if x['err'] else c['SOFT'], wrap=True, va='c') if said else None, va='c',
                       pad=[0, 8 if out else 0, 0, 0]))
    return out


def beside(app, kit):
    """The lines under the interview's comment, or None."""
    got = lines(app, kit)
    if not got:
        return None
    col, txt, c = kit['col'], kit['txt'], kit['c']
    return col(txt(_('And how was the track?'), 17, 'semi', c['WHITE'], pad=[0, 14, 0, 6]), *got)


def panel(app, kit):
    """The window of its own, on the menu's pages -> node, or None."""
    from . import questionnaire
    if questionnaire.pending(app) is not None:            # (as a line in it, or once it is answered)
        return None
    got = lines(app, kit)
    if not got:
        return None
    box, col, row, sp, txt, quiet, c = (kit[k] for k in ('box', 'col', 'row', 'sp', 'txt', 'quiet', 'c'))
    head = col(txt(_('HOW WAS IT?'), 20, 'bold', c['WHITE']),
               txt(_('Your stars help others find the good tracks.'), 16, 'medium', c['SOFT'], pad=[0, 2, 0, 0]))
    left = any(not x['n'] for x in up(app))
    return box(col(row(head, sp(fill=1), quiet('quiz:star:no', _('NO THANKS')) if left else None, va='c'), sp(h=10), *got),
               bg=c['PANEL'], p=[18, 12, 18, 14], r=3, ol=c['ACC'], pad=[0, 0 if kit.get('stage') else 12, 0, 0])


def on_stage(app):
    """Over the stage now? Only at the finish it is about: from the next start line on it waits for the menu's pages."""
    from . import questionnaire
    f, w = getattr(app, 'finish_watch', None), getattr(app, 'watch', None)
    if f is None or f.state != 'over' or w is not None and getattr(w, 'on', False) or questionnaire.running(app):
        return False
    return bool(app._on_stage())


def stage_panel(app, kit):
    return panel(app, dict(kit, stage=True)) if on_stage(app) else None


def stage_state(app):
    """What the mod needs to pass its clicks on (appui.lua data.quiz): no box to type in, no key."""
    from . import questionnaire
    if questionnaire.pending(app) is not None or not on_stage(app) or not up(app):
        return None
    return {'text': '', 'hint': '', 'key': '', 'act': 'none'}
