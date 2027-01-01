"""DRIVE inside the game (0.2): with the game running in its menus and the mod in, DRIVE no longer closes and restarts
the game. The set-up (a daily, a time trial, an event's leg) goes to the mod, which makes it in the running game through
the game's own calls and sends the game on to the Service Park (mod/ACRDailyGhosts/Scripts/drive.lua; probed in the game
20 Nov 2026, docs/ingame-app.md). The player presses START STAGE there; everything after is as before (the judge, the
game's own result in its save).

What the game gets is what the save's set-up holds (rallyweekend.apply_event): the calendar's preset, its stages with
their day, service park, weather (as set, not drawn at random), start time standing still, wetness and grip; the rules
(rallyweekend.rule_values); one opponent, a custom running order, the player first on the road; the car.

When it can't be done in the game (the mod not answering, a rally of the player's own in progress, not in the main
menu, anything the game refused) the caller is told why, and offers the old way: close the game, set it up in the save,
start it again.
"""
import time

from . import rallyweekend, saveslot
from .i18n import _

GONE_LOOK_S = 2.0      # no word for this long: is the game still there?
ANSWER_S = 30.0        # the mod's last word on a DRIVE at most this long after the one before


TYRES_FILE = 'ingame-tyres.txt'     # the tyres picked for a rally set up in the save (drive.lua pending_tyres)


def pending_tyres(car_id, first_stage, tyres, path=None):
    """The tyres picked ({row: n}) for the rally set up in the game's save (the game closed at DRIVE), for the mod to
    put on as the game starts it: "ACRTYRES 1 <at> <car> <first stage> <row>=<n> ...". None picked: the file goes (the
    game's own then, as for the rally before)."""
    import os
    from . import settings
    p = path or os.path.join(settings.DIR, TYRES_FILE)
    rows = {str(r): int(n) for r, n in (tyres or {}).items()
            if str(r).replace('_', '').isalnum() and isinstance(n, (int, float)) and int(n) > 0}
    if not rows or not str(car_id).replace('_', '').isalnum() or not str(first_stage).replace('_', '').isalnum():
        try:
            os.remove(p)
        except OSError:
            pass
        return None
    line = 'ACRTYRES 1 %d %s %s %s' % (int(time.time()), car_id, first_stage,
                                       ' '.join('%s=%d' % (r, n) for r, n in sorted(rows.items())))
    with open(p + '.tmp', 'w', encoding='utf-8', errors='replace') as f:
        f.write(line)
    os.replace(p + '.tmp', p)
    return line


START_DAMAGE_FILE = 'ingame-startdamage.txt'   # a car that starts broken (drive.lua pending_damage)


def pending_damage(car_id, first_stage, parts, path=None, park=False):
    """A stage that starts with the car already broken (CAREER > LICENCES: parts {part: life points 0-100}), for the
    mod to put on on its start line each time the game starts that rally (its car, its first stage) from the save or
    its menus: "ACRDAMAGE 1 <at> <car> <first stage> [park] <part>=<life points> ...". park: at SS1's Service Park
    instead, where it can be repaired (a CAREER car's damage from its last rally). None: the file goes (every other
    stage starts with a whole car)."""
    import os
    from . import settings
    p = path or os.path.join(settings.DIR, START_DAMAGE_FILE)
    rows = {str(k): max(0.0, min(100.0, float(v))) for k, v in (parts or {}).items()
            if str(k).replace('_', '').isalnum() and isinstance(v, (int, float)) and not isinstance(v, bool)}
    if not rows or not str(car_id or '').replace('_', '').isalnum() or not str(first_stage or '').replace('_', '').isalnum():
        try:
            os.remove(p)
        except OSError:
            pass
        return None
    line = 'ACRDAMAGE 1 %d %s %s %s%s' % (int(time.time()), car_id, first_stage, 'park ' if park else '',
                                          ' '.join('%s=%g' % (k, v) for k, v in sorted(rows.items())))
    with open(p + '.tmp', 'w', encoding='utf-8', errors='replace') as f:
        f.write(line)
    os.replace(p + '.tmp', p)
    return line


def weather_arrive(length_m):
    """When a stage's dynamic weather should have turned (seconds into the run): 40 % of the way at 72 km/h on average,
    between 1 and 6 minutes; 2 minutes for a stage of no known length."""
    try:
        m = float(length_m or 0)
    except (TypeError, ValueError):
        m = 0
    return 120 if m <= 0 else int(min(360, max(60, round(m / 20.0 * 0.4))))


def setup_of(stages, car_id, rules=None, tail=False, own_setup=False):
    """stages as rallyweekend.check_itinerary takes them ([{stage, weather, start, day, service}]) -> the set-up the mod
    makes (drive.lua). Raises saveslot.SaveError (the same checks as the save's set-up). tail: a leg from a later stage
    on (leagues.recover: its first stage may have no service park). own_setup: the driver's own drive (a daily, a time
    trial, an event's start), where the setup picked in SETUPS goes on the car: not WATCH, a replay, CODRIVER, nor a
    leg that carries the car on (it brings its own setup)."""
    preset = rallyweekend.check_itinerary(stages, tail=tail)
    if not car_id or not str(car_id).replace('_', '').isalnum():
        raise saveslot.SaveError('unexpected car id %r' % (car_id,))
    out = []
    for st in stages:
        s = {'track': st['stage'], 'day': int(st['day']), 'service': bool(st.get('service')),
             'weather': rallyweekend.WEATHERS.index(st['weather']), 'start': float(st['start']),
             'wet': rallyweekend.road_of(st)[0]}
        if rallyweekend.road_of(st)[1]:                 # (an event's road with snow on it as the stage starts)
            s['snow'] = rallyweekend.road_of(st)[1]
        if s['service']:                                # (its service park's kind: the game's Default, Short or Long)
            s['zone'] = rallyweekend.zone_of(st)
        # dynamic weather (an event's turnsTo): the game's own, from the server's seed, its time at 1x and held by the
        # mod until the stage clock starts (drive.lua weather_hold): the same change at the same second of
        # everyone's run
        if st.get('turnsTo') in rallyweekend.WEATHERS and isinstance(st.get('seed'), int):
            s['dynamic'] = {'to': rallyweekend.WEATHERS.index(st['turnsTo']), 'seed': st['seed'],
                            'arrive': weather_arrive(st.get('lengthM'))}
        out.append(s)
    setup = {'preset': preset, 'car': str(car_id), 'stages': out, 'rules': rallyweekend.rule_values(rules),
             'opponents': 1, 'order_type': 1, 'order': 1}
    from . import leagues
    asked = leagues.aids_asked(rules)                   # (no ABS or traction control, the Complete start: aids.lua)
    if asked:
        setup['aids'] = asked
    # the setup the driver picked for this car (and the first stage), COMMUNITY › SETUPS: put on the car once DRIVE has
    # made it (drive.lua setup_preload)
    got = None
    if own_setup and not tail:
        try:
            from . import setups
            got = setups.picked(str(car_id), stages[0]['stage'] if stages else None)
        except Exception:
            got = None
    if got:
        setup['carSetup'] = got['setup']
    return setup


def daily_stages(ch):
    """A daily's (or a time trial's) one stage, as the save's set-up has it (rallyweekend.apply_weekend)."""
    return [{'stage': ch['stageId'], 'weather': ch['weatherGame'], 'start': ch['startSeconds'], 'day': 0,
             'service': True}]


def ready(app, allow_rally=False):
    """Can DRIVE be done in the running game now? The game running, the mod in it (its pulse) and the pages' link up.
    (Whether the game is in its main menu, the mod checks itself: it says so if not.) allow_rally: a rally in progress
    in the save doesn't stop it (a recovery of that same event's rally: leagues.recover)."""
    ig = getattr(app, 'ingame_app', None)
    if ig is None or not saveslot.game_running():
        return False
    try:
        if not app._pulse().alive():
            return False
    except Exception:
        return False
    if packages_changed_since_start():
        return False                    # (the old way: the game started again, with the packages as they are now)
    return allow_rally or not rally_in_progress()


def not_ready_why(app):
    """Why ready(app) says no, for the caller to act on and the logs: 'game' (not running), 'mod' (the game mod not
    answering, or the in-game pages off), 'packages' (a package changed since the game started: it must start again),
    'rally' (a Rally Weekend in progress in the save), or None (ready). A licence test's DRIVE went to "the way there by
    hand" with no word of why (#154, erv_ox, 18 Dec 2026)."""
    if getattr(app, 'ingame_app', None) is None:
        return 'mod'
    if not saveslot.game_running():
        return 'game'
    try:
        if not app._pulse().alive():
            return 'mod'
    except Exception:
        return 'mod'
    if packages_changed_since_start():
        return 'packages'
    return 'rally' if rally_in_progress() else None


def packages_changed_since_start(game=None, started=None):
    """Has a package in the game's ~mods changed (a stage set installed, the one stage list for all the sets made again)
    since the running game started? The game reads them as it starts: DRIVE in that game would set up a stage it has no
    rows for. It CRASHED the game on the tyre allocation (the user, 24 Nov 2026: London installed from the game's own
    COMMUNITY page, the game started again 30 s before the stage list was made, then DRIVE on TT3 London). True: DRIVE
    goes the old way (the game started again). A package dated later than now says nothing: it was made while the PC's
    clock was ahead, and is newer than every game started since (27 Dec 2026: a driver put their clock right, and each
    DRIVE asked to start the game again, for good)."""
    import os
    global _game
    started = saveslot.game_started_at() if started is None else started
    if not started:
        return False
    try:
        if game is None:
            if _game is None:
                from .modinstall import game_dir
                _game = game_dir() or ''
            game = _game
        mods = os.path.join(game, 'acr', 'Content', 'Paks', '~mods') if game else None
        if not mods or not os.path.isdir(mods):
            return False
        for name in os.listdir(mods):
            if name.lower().endswith(('.pak', '.ucas', '.utoc')):
                p = os.path.join(mods, name)
                if any(started + 2 < t <= time.time() + 60 for t in (os.path.getmtime(p), os.path.getctime(p))):
                    return True
    except OSError:
        return False
    return False


_game = None                            # (the game's folder, looked up once: packages_changed_since_start)


def held_by_rally(app):
    """Is the only thing keeping a set-up from the running game a Rally Weekend in progress in the save (the game and
    the mod there)? -> its progress ({'done', 'stages'}) when so, else None. (WATCH asks to go on over it: it only
    watches, the user 22 Nov 2026 met "go to the main menu first" there with a ranked rally left half-driven.)"""
    ig = getattr(app, 'ingame_app', None)
    if ig is None or not saveslot.game_running():
        return None
    try:
        if not app._pulse().alive() or not rally_in_progress():
            return None
        p = rallyweekend.progress(saveslot.read_save())
    except Exception:
        return None
    return p or {'done': 0, 'stages': []}


def can_resume(app):
    """Can a CONTINUE be done in the running game (its own RESUME, from its main menu: drive.lua)? The game running
    with the mod in it, in its menus."""
    if getattr(app, 'ingame_app', None) is None or not saveslot.game_running():
        return False
    try:
        return bool(app._pulse().in_menus())
    except Exception:
        return False


WATCH_RALLY = 'watch-rally.json'     # the stages of the last set-up WATCH made (a set-up of the player's: none)


def note_setup(setup, watching, path=None):
    """A set-up sent to the game: WATCH's (TV's several stages in one rally, the stages retired one by one: left "in
    progress" in the save, it was taken for the player's own rally, WATCH ANYWAY asked each time and DRIVE would have
    set it aside, 1 Dec 2026) remembered by its stages; the player's own forgets it."""
    import json
    import os
    from . import settings
    path = path or os.path.join(settings.DIR, WATCH_RALLY)
    try:
        if watching:
            with open(path, 'w', encoding='utf-8') as f:
                json.dump([s.get('track') for s in setup.get('stages') or ()], f)
        elif os.path.exists(path):
            os.remove(path)
    except (OSError, AttributeError, TypeError):
        pass


def watch_rally(p, path=None):
    """Is the rally in progress (rallyweekend.progress) the one WATCH set up last? Its stages, in order."""
    import json
    import os
    from . import settings
    try:
        with open(path or os.path.join(settings.DIR, WATCH_RALLY), encoding='utf-8') as f:
            mine = json.load(f)
    except (OSError, ValueError):
        return False
    return isinstance(mine, list) and bool(mine) and mine == [s.get('stage') for s in p.get('stages') or ()]


def rally_in_progress():
    """A Rally Weekend of the player's in progress in the game's save with something to keep: some of its stages
    finished, some still to drive (the game writes its state after each stage; the game's own IsRallyInProgress says
    yes to any Rally Weekend set up in its menu). It is the save's to set aside first (the old way: the app parks it
    with the game closed). One with no stage finished, or all of them (a daily's left behind: the user, 21 Nov 2026,
    whose next DRIVE then restarted the game), holds nothing: the set-up made in the game takes its place.
    Unreadable: taken as one to keep."""
    try:
        b = saveslot.read_save()
        # (a new player's save: no Rally Weekend set up in it ever, nothing in progress. Read as unreadable, it kept
        # DRIVE and WATCH from setting up in the game until the player had made a Rally Weekend once: the user, 29 Nov
        # 2026. The set-up in the game needs nothing from the save: drive.lua)
        if not rallyweekend.has_weekend(b) or not rallyweekend.read_weekend(b)['in_progress']:
            return False
        p = rallyweekend.progress(b)
        if p is not None and watch_rally(p):
            return False                    # (WATCH's / TV's own rally: nothing of the player's in it)
        # (every stage done: a one-stage daily's rally left "in progress" when its results screen was left by MAIN
        # MENU, 21 Nov 2026: nothing left in it to drive either)
        return p is None or 0 < p['done'] < len(p['stages'])
    except (OSError, saveslot.SaveError, KeyError):
        return True


DAMAGE_FILE = 'ingame-damage.txt'    # your car's damage now (main.lua write_damage)


def read_damage(path=None):
    """Your car's damage as the game has it now (the mod's ingame-damage.txt) -> {part: life points}, only the parts
    below 100 (an intact car: {}), or None (no car of yours, no file, an older mod, half written). Read at the finish
    line and sent with the stage: after a crash past the line the next stage starts with the car as it finished there
    (leagues.recover, drive.lua)."""
    import os
    from . import settings
    try:
        with open(path or os.path.join(settings.DIR, DAMAGE_FILE), encoding='ascii', errors='replace') as f:
            words = f.read(4000).split()
    except OSError:
        return None
    if len(words) < 4 or words[0] != 'ACRDMG' or words[-2] != 'end' or words[-1] != words[1]:
        return None
    body = words[2:-2]
    if body == ['none']:
        return None
    out = {}
    for w in body:
        k, _sep, v = w.partition('=')
        try:
            lp = float(v)
        except ValueError:
            return None
        if k and 0 <= lp < 100:
            out[k] = round(lp, 1)
    return out


LOOK_FILE = 'ingame-carlook.txt'     # your car's damage as its meshes draw it (main.lua LOOK.write)


def read_look(path=None):
    """Your car's damage as the game draws it now (dents, panels off, scratches: the mod's one line of words, "D ... P
    ... Z ...") -> str, '' for a car as new, or None (no car of yours, no file, half written). Kept with the replay."""
    import os
    from . import settings
    try:
        with open(path or os.path.join(settings.DIR, LOOK_FILE), encoding='ascii', errors='replace') as f:
            text = f.read(4000).strip()
    except OSError:
        return None
    import re
    m = re.match(r'^ACRLOOK (\d+) (.*) end (\d+)$', text.splitlines()[0].strip() if text else '')
    if not m or m.group(1) != m.group(3):
        return None
    body = m.group(2)
    if body == 'none':
        return None
    if not (body.startswith('D ') and ' P ' in body and ' Z' in body):
        return None
    return '' if re.sub(r'[DPZ\s]', '', body) == '' else body


FINISH_CAR_FILE = 'ingame-finishcar.json'   # the whole car as it crossed the last finish line (drive.lua capture)
FINISH_CAR_FRESH_S = 180                     # one older than this isn't the stage just finished


def read_finish_car(path=None, now=None):
    """The whole car as it crossed the finish line just now (the mod writes it at the line: body, panels, scratches,
    lights, wear, tyres, parts) -> {'v', 'at', 'world', 'car', 'tyres', 'lights'}, or None (none, older than
    FINISH_CAR_FRESH_S, an older mod). Kept with the event's stage (leagues.keep_car) and given back to the mod when
    the next stage has to be set up again (setup['whole'])."""
    import json
    import os
    from . import settings
    try:
        with open(path or os.path.join(settings.DIR, FINISH_CAR_FILE), encoding='utf-8') as f:
            whole = json.load(f)
    except (OSError, ValueError):
        return None
    if not isinstance(whole, dict) or not isinstance(whole.get('car'), dict) or \
            not isinstance(whole.get('at'), (int, float)):
        return None
    if abs((time.time() if now is None else now) - whole['at']) > FINISH_CAR_FRESH_S:
        return None
    return whole


STOP_SAVE_FILE = 'ingame-stopsave.json'    # the mod's stopsave.lua: its state, and the last NEXT STAGE save it made


def read_stop_save(path=None):
    """What the mod says of its NEXT STAGE save on the results screen (stopsave.lua): {'v', 'ready', 'why'?} as the
    game started, then {'v', 'ready', 'at', 'world', 'index' (the stage just finished, 0-based in the game's rally),
    'done'} after each save it made. None: no file (an older mod, the game not started with it)."""
    import json
    import os
    from . import settings
    try:
        with open(path or os.path.join(settings.DIR, STOP_SAVE_FILE), encoding='utf-8') as f:
            out = json.load(f)
    except (OSError, ValueError):
        return None
    return out if isinstance(out, dict) else None


SETUP_FILE = 'ingame-setup.txt'      # the stage being driven as the game runs it (main.lua read_setup)


def live_setup(path=None):
    """The Rally Weekend stage being driven, as the game runs it (the mod's ingame-setup.txt) -> {'track', 'weather',
    'start', 'speed', 'wet', 'grip', 'random', 'dynamic', 'index'}, or None (no file, an older mod, not a Rally
    Weekend's stage, half written)."""
    import os
    from . import settings
    try:
        with open(path or os.path.join(settings.DIR, SETUP_FILE), encoding='ascii', errors='replace') as f:
            text = f.read()
    except OSError:
        return None
    lines = text.split('\n')
    head = lines[0].split() if lines else []
    if len(head) < 3 or head[0] != 'ACRSETUP' or len(lines) < 2 or lines[1].strip() != 'end %s' % head[1]:
        return None
    if head[2] == 'none' or len(head) < 11:
        return None
    try:
        n = [int(x) for x in head[3:11]]
    except ValueError:
        return None
    # ours: did ACR DAILY take the game to this stage (appui.lua)? None: can't be told (an older mod, no appui)
    ours = {'1': True, '0': False}.get(head[11]) if len(head) > 11 else None
    # (its snow level, last: only from a mod that says it)
    snow = {'snow': int(head[12]) / 100.0} if len(head) > 12 and head[12].isdigit() else {}
    return {'track': head[2], 'weather': n[0], 'start': n[1], 'speed': n[2], 'wet': n[3] / 100.0, 'grip': n[4],
            'random': bool(n[5]), 'dynamic': bool(n[6]), 'index': n[7], 'ours': ours, **snow}


def setup_changed(stage, live):
    """A stage of the set-up DRIVE made in the running game (setup_of's stages[k]) against the stage driven as the game
    runs it (live_setup) -> [what changed] in the words the save's check uses (leagues.changed_in_game), empty when
    nothing did. (The rules are checked live on the start line already: app.settings_changed.)"""
    out = []
    if live['track'].lower() != stage['track'].lower():
        out.append('stages')
    if live['weather'] != stage['weather']:
        out.append('weather')
    if abs(live['start'] - stage['start']) > 60:
        out.append('start times')
    if live['grip'] != rallyweekend.GRIP or (live['weather'] == stage['weather'] and abs(live['wet'] - stage['wet']) > 0.011) or \
            abs(live.get('snow', stage.get('snow', 0.0)) - stage.get('snow', 0.0)) > 0.011:
        out.append('track conditions')
    dyn = stage.get('dynamic')
    if live['speed'] != (1 if dyn else 0):
        out.append('time speed')
    if live['random'] or live['dynamic'] != bool(dyn):
        out.append('random weather')
    return out


GONE = 'game closed'                       # (it crashed on the way: issue #182, one of the player's other mods)
WHY = {'rally in progress': _('a Rally Weekend of yours is in progress in the game'),
       "not in the game's main menu": _('the game is not in its main menu'),
       'busy': _('the game is still setting up the last one'),
       'no rally in progress': _('the game has no Rally Weekend in progress'),
       'no answer': _('the game did not answer'),
       GONE: _('the game closed while it was being set up'),
       'no drive.lua': _('the game mod is too old'),
       'bad set-up': _('the set-up was refused'),
       'no stage row': _('the stage is missing from the stage list the game loaded')}


def why_words(why):
    """The mod's reason -> words for the player."""
    for k, v in WHY.items():
        if why.startswith(k):
            return v
    return why


class Drives:
    """The DRIVEs sent to the mod and its answers (InGameApp keeps one): send() -> its number; answer(n, rest) with the
    mod's event; check() fails one with no answer in ANSWER_S."""

    def __init__(self):
        self.waiting = {}            # n (the command's number) -> {'ok': fn, 'fail': fn(why), 'at': t, 'step': str}

    said = ''                        # the last DRIVE's tyres / livery that didn't take ('tyres auto <why>'), else ''

    def send(self, n, on_ok, on_fail, now=None):
        self.said = ''
        self.waiting[n] = {'ok': on_ok, 'fail': on_fail, 'at': time.monotonic() if now is None else now, 'step': ''}
        return n

    def answer(self, rest, now=None):
        """The mod's "drive" event: '<n> ok' / '<n> error <why>' / '<n> step <what>'."""
        parts = (rest or '').split(' ', 2)
        if len(parts) < 2 or not parts[0].isdigit():
            return
        if parts[1] == 'damage':                   # (after its "ok": the car's damage put back at the Service Park)
            self.damage_said = parts[2] if len(parts) > 2 else ''
            try:
                from . import waiting
                waiting.note('in-game DRIVE %s: the car\'s damage put back: %s' % (parts[0], self.damage_said))
            except Exception:
                pass
            return
        w = self.waiting.get(int(parts[0]))
        if w is None:
            return
        w['at'] = time.monotonic() if now is None else now
        if parts[1] == 'step':
            w['step'] = parts[2] if len(parts) > 2 else ''
            if w['step'].startswith('tyres auto'):
                self.said = w['step']              # (the tyres picked didn't fit: the caller says so)
            elif w['step'].startswith('rules not set'):
                try:                               # (CONTINUE: the start line's check says what is wrong, if anything)
                    from . import waiting
                    waiting.note('in-game DRIVE %s: %s' % (parts[0], w['step']))
                except Exception:
                    pass
        elif parts[1] == 'ok':
            del self.waiting[int(parts[0])]
            w['ok']()
        elif parts[1] == 'error':
            del self.waiting[int(parts[0])]
            w['fail'](parts[2] if len(parts) > 2 else '')

    def check(self, now=None):
        now = time.monotonic() if now is None else now
        for n, w in list(self.waiting.items()):
            if now - max(w['at'], w.get('looked', 0)) > GONE_LOOK_S and now - w['at'] <= ANSWER_S:
                w['looked'] = now
                if not saveslot.game_running():
                    del self.waiting[n]
                    w['fail']('%s (%s)' % (GONE, w['step'] or 'no step'))
            elif now - w['at'] > ANSWER_S:
                del self.waiting[n]
                w['fail']('no answer')

    def busy(self):
        return bool(self.waiting)
