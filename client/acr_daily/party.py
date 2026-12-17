"""PARTY: hotseat, several people taking turns on this PC (server src/party.js; docs/party-mode.md; the user, 17 Dec 2026).
The page is ig_party.py, MULTIPLAYER's fourth tab.

A PARTY RALLY: the server says whose turn it is and on which stage; START takes the game there as DRIVE does for a time
trial stage (the app's tt under PT_SLOT, judged and timed the same way: ttui.py), and the time goes back to the party.

The next driver on the SAME stage needs no loading: after the finish the host presses the game's own RESTART (pause menu),
and the car is back on the start line in about 6 s instead of a minute (tried in the game, 17 Dec 2026). The app sees the
restart and puts the next driver in: their name, their judge, their car (_swap). Calling the game's restart from the mod
crashed it, so the button stays the host's.

Each driver's car goes on from stage to stage: the whole car at their finish line (the mod's ingame-finishcar.json) is kept for
them here and put on their next start line (DRIVE's setup['whole']), unless the party wants a fresh car or the stage has a
service before it.

AN OFFICIAL EVENT (a daily, CODRIVER, a time trial stage), one after another, each on their own account: api.seat is set to
the driver's seat for their run and nothing else (who.py: the run is stamped as theirs when it ends), and let go again once
it is over. The server takes a seat's requests only for what that driver pressed READY for on their own phone.

SS1 and SS2 change drivers at the SERVICE PARK (the user, 17 Dec 2026: "the driver should finish, stop at the service park and
then swap places with others"): the stage ends as the game ends it, stop control and results, so its own time counts with every
penalty in it; back on this page the game goes on by itself to the Service Park of the next driver who is READY (_hand_tick;
HOLD keeps it here), and a panel there says who gets in (ig_party.park). Nothing of theirs is used until their clock starts."""
import json
import os
import threading
import time

from . import settings
from .i18n import _

PT_SLOT = 94                     # the party rally's stage in the app's tt (ttui.py: never shown, never fetched as a time trial's)
POLL_S = 4.0                     # the party, while one is open and the pages are up
IDLE_S = 20.0                    # ... otherwise (a run on: nobody looks)
RELEASE_S = 8.0                  # a seat is let go this long after its run ended (its last position still goes out as theirs)
HAND_S = 5.0                     # the page up this long, the next driver READY: on to their Service Park
CARS_FILE = 'party-cars.json'


def is_pt(cid):
    return str(cid or '').startswith('pt:')


def seat_of(cid):
    """'pt:7/3/21' -> (party 7, stage 3, seat 21), or None."""
    p = str(cid or '')[3:].split('/') if is_pt(cid) else []
    return tuple(int(x) for x in p) if len(p) == 3 and all(x.isdigit() for x in p) else None


def release(app):
    """The host does something of their own (a DRIVE from DAILIES, a lobby...): nobody's seat any more, unless their run is
    on."""
    p = getattr(app, 'party', None)
    if isinstance(p, Party):
        p.let_go()


def ingamedrive_file():
    from .ingamedrive import START_CAR_FILE
    return START_CAR_FILE


class Party:
    SLOT = PT_SLOT

    def __init__(self, app):
        self.app = app
        self.party = None            # GET /api/party/mine
        self.msg = ''
        self.busy = False
        self.said = ''               # the last turn, for the page: 'ANNA 4:12.3'
        self.turn = None             # {'seat', 'name', 'what', 'ran', 'over_at'}: an official turn under way
        self.hand = None             # {'seat', 'what', 'since'}: a daily's turn is over, the next driver's is to come
        self._at = -1e9
        self._polling = False
        self._gen = 0                # an answer older than the last change is dropped
        self.unsent = []             # party rally times not at the server yet: (path, body)
        self._sending = False
        self.line = {}               # a finished turn's penalties (ms) at the finish line: {challenge id: ms}
        self.did = set()             # (seat, stage) driven in this rally, as this app saw it (the server's word may be a moment late)
        self.cars = self._load_cars()

    # ---- the party
    def open(self):
        return (self.party or {}).get('state') == 'open'

    def url(self):
        """The page the QR on the screen opens."""
        from .api import site_of
        code = (self.party or {}).get('code')
        return '%s/p/%s' % (site_of(self.app.api.base).rstrip('/'), code) if code else ''

    def refresh(self, force=False):
        a = self.app
        if self._polling or not a.api.configured or not a.s.get('token') or \
                (not force and time.monotonic() - self._at < POLL_S):
            return
        self._at, self._polling, gen = time.monotonic(), True, self._gen

        def go():
            try:
                r = a.api.party_mine()
            except Exception as e:
                a.root.after(0, self._polled, None, gen, e)
                return
            a.root.after(0, self._polled, r, gen, None)
        threading.Thread(target=go, daemon=True).start()

    def _polled(self, r, gen, e):
        self._polling = False
        if e is None and gen == self._gen:
            self.party = (r or {}).get('party')

    def act(self, action, body=None, then=None):
        """One of the host's buttons: POST /api/party/<code>/<action> ('' : a new party) -> the party as it is then."""
        a = self.app
        if self.busy or not a.s.get('token'):
            return
        code = (self.party or {}).get('code')
        if action and not code:
            return
        self.busy, self.msg = True, ''
        self._gen += 1

        def go():
            try:
                r = a.api.party_new() if not action else a.api.party_act(code, action, body or {})
                a.root.after(0, done, r, None)
            except Exception as e:
                a.root.after(0, done, None, e)

        def done(r, e):
            self.busy = False
            self._gen += 1
            if e is not None:
                self.msg = str(e)
                return
            p = (r or {}).get('party')
            self.party = p if p and p.get('state') == 'open' else None
            if then:
                then()
        threading.Thread(target=go, daemon=True).start()

    def new(self):
        self.cars, self.said = {}, ''
        self._save_cars()
        self.act('')

    def end(self):
        self.let_go()
        self.act('end')

    def rally(self, body):
        self.cars, self.said, self.did = {}, '', set()  # (a new rally: everyone with a whole car)
        self._save_cars()
        self.act('rally', body)

    def tick(self, now=None):
        """(ingameapp.step) The party asked for now and then; times not sent yet tried again; an official turn let go once
        its run is over."""
        now = time.monotonic() if now is None else now
        self._turn_tick(now)
        self._hand_tick(now)
        shown = bool(getattr(getattr(self.app, 'ingame_app', None), 'shown', False))
        if self.party is not None and now - self._at >= (POLL_S if shown else IDLE_S):
            self.refresh()
            if self.unsent:
                self._send()

    # ---- a party rally's turn
    def start(self):
        """The next driver's stage, in the game."""
        a, t = self.app, (self.party or {}).get('turn') or {}
        ch = t.get('ch')
        if not ch:
            return
        if self._driving():
            self.msg = _('Finish or leave the stage you are on first.')
            return
        if self.unsent:
            self.msg = _('The last time is still on its way: one moment.')
            self._send()
            return
        if not ch.get('route'):
            self.msg = _('The stage has no route: it can\'t be driven from here.')
            return
        self.let_go()
        ch = dict(ch, who=t.get('name') or '?')
        r = (self.party or {}).get('rally') or {}
        seat, stage = t['seat'], next((s for s in r.get('stages') or [] if s.get('no') == t.get('no')), {})
        whole = self.car_for(seat, ch.get('carId'), r, stage)
        a.tt[PT_SLOT] = self._stage(ch, r, whole)
        a.tt[PT_SLOT]['read'] = whole is None          # (a new car: read on the start line, to give one back later)
        self.msg = ''
        a._tt_drive_go(PT_SLOT)

    def _stage(self, ch, r, whole):
        from .judge import Judge
        return {'ch': ch, 'judge': Judge(ch), 'board': self._board(r, ch.get('no')), 'ghost_for': None, 'ghost_name': None, 'ghosts': None,
                'ghost_loading': set(), 'whole': whole}

    # ---- the next driver on the same stage, by the game's RESTART
    def _after(self, ch):
        """Who drives this stage after `ch`'s driver, from what the app knows now (the server may not have the time yet): their
        row, or None (nobody left on it)."""
        ids, r = seat_of(ch.get('id')), (self.party or {}).get('rally') or {}
        if ids is None or r.get('no') != ids[1]:
            return None                                # (the server is past this stage: everyone has driven it)
        done = {t['seat'] for t in r.get('times') or [] if t.get('no') == ids[1]} | {ids[2]} | \
               {seat for seat, no in self.did if no == ids[1]}
        return next((q for q in r.get('queue') or [] if q.get('seat') not in done), None)

    def handing_over(self):
        """(app._render_saving) A finished turn with someone next: what to do is under the timer (next_line); the card that
        says never to restart is for everyone else."""
        t = (getattr(self.app, 'tt', None) or {}).get(PT_SLOT) or {}
        return self._waits((t.get('ch') or {}).get('id')) is not None and self.next_line(t) is not None

    def _waits(self, cid):
        """The run of this turn still waiting for the game's saved time (app._await_official), or None."""
        return next((x for x in getattr(self.app, 'awaiting', None) or [] if (x.get('result') or {}).get('challengeId') == cid), None)

    def _settle(self, cid):
        """RESTART throws the game's result away before it is saved: the time at the finish line counts now (the stage clock
        and the penalties the mod read there), not a DNF half a minute later. The penalties as they stood at the line: the
        game charges 15 s for standing still after it, which is what handing over means (seen in the game, 17 Dec 2026)."""
        a, x = self.app, self._waits(cid)
        if x is None:
            return
        if x.get('live') and self.line.get(cid) is not None:
            x['live']['penaltyMs'] = self.line[cid]
        o = a._live_result(x)
        if o == 'dq':
            a._official_in(x, None, _('disqualified by the game'))
        elif o:
            x['result']['officialSource'] = 'finish'
            a._official_in(x, o)

    def _swap(self, t):
        """The stage started again after a run on it: the next driver's now."""
        self._settle(t['ch'].get('id'))
        a, ch, r = self.app, t['ch'], (self.party or {}).get('rally') or {}
        nxt = self._after(ch)
        if nxt is None or not r.get('car'):            # (nobody left, or each their own car: the game can't change it here)
            t['over'] = _('Everyone has driven this stage: PARTY has the next one.') if nxt is None else \
                _('%s has another car: START their turn in PARTY.') % (nxt.get('name') or '?')
            return
        stage = next((s for s in r.get('stages') or [] if s.get('no') == ch.get('no')), {})
        new = dict(ch, id='pt:%d/%d/%d' % (seat_of(ch['id'])[0], ch['no'], nxt['seat']), who=nxt.get('name') or '?')
        whole = self.car_for(nxt['seat'], ch.get('carId'), r, stage) or self._new_car(ch.get('carId'))
        a.tt[PT_SLOT] = self._stage(new, r, None)
        a.tt[PT_SLOT]['ingame_setup'] = t.get('ingame_setup')     # (still the stage DRIVE set up: the finish is checked against it)
        ig = getattr(a, 'ingame_app', None)
        if whole and ig is not None:
            ig.put_car(whole)
        a.sub_l.configure(text=_('PARTY: %s drives now.') % new['who'])

    def _new_car(self, car_id):
        k = self.cars.get('new') or {}
        return k.get('whole') if k.get('carId') == car_id else None

    def _read_new(self, t):
        """The stage's first driver on the line in a new car: kept, for whoever needs one later (the game's RESTART gives the
        first driver's car back, damage and all)."""
        ig, car_id = getattr(self.app, 'ingame_app', None), t['ch'].get('carId')
        t['read'] = False
        if ig is None or self._new_car(car_id):
            return
        path = os.path.join(settings.DIR, ingamedrive_file())
        try:
            was = os.stat(path).st_mtime_ns
        except OSError:
            was = None
        ig.read_car()

        def take(tries=8):
            try:
                if os.stat(path).st_mtime_ns != was:
                    with open(path, encoding='utf-8') as f:
                        self.cars['new'] = {'carId': car_id, 'whole': json.load(f)}
                    self._save_cars()
                    return
            except (OSError, ValueError):
                pass
            if tries:
                self.app.root.after(500, lambda: take(tries - 1))
        self.app.root.after(500, take)

    def _driving(self):
        a = self.app
        on = getattr(a, '_tt_running', lambda: False)
        return bool(on()) or any(x.get('judge') and x['judge'].state == 'running' for x in (getattr(a, 'dailies', None) or {}).values())

    def _board(self, r, no):
        """The stage's times so far as a board: where this run stands at the line."""
        names = {s['seat']: s.get('name') for s in (self.party or {}).get('seats') or []}
        rows = sorted((t for t in r.get('times') or [] if t.get('no') == no and t.get('totalMs')), key=lambda t: t['totalMs'])
        return {'entries': [{'rank': i + 1, 'status': 'finished', 'totalMs': t['totalMs'], 'steamId': 'seat:%s' % t['seat'],
                             'name': names.get(t['seat']) or '?'} for i, t in enumerate(rows)]}

    def car_for(self, seat, car_id, rally, stage):
        """The whole car this driver goes on with (None: as new): their last finish's, unless the rally wants fresh cars, the
        stage has a service before it, or it was another car."""
        kept = self.cars.get(str(seat)) or {}
        if rally.get('damage') != 'carry' or stage.get('service') or kept.get('carId') != car_id or kept.get('no') != (stage.get('no') or 0) - 1:
            return None
        return kept.get('whole')

    def _at_line(self, cid, car_id):
        """A moment after the finish: this driver's car and penalties as they were at the line."""
        x, ids = self._waits(cid), seat_of(cid)
        if x is not None and x.get('live'):
            self.line = {cid: x['live'].get('penaltyMs') or 0}
        self._keep_car(ids[2], ids[1], car_id)

    def _keep_car(self, seat, no, car_id):
        from . import ingamedrive
        whole = ingamedrive.read_finish_car()
        self.cars[str(seat)] = {'no': no, 'carId': car_id, 'whole': whole}
        self._save_cars()

    # (ttui's hooks for a stage that is nobody's time trial, as COPILOT's and REMIX's)
    def start_alert(self):
        return None

    def armed_line(self):
        from .ttui import _c
        t = self.app.tt.get(PT_SLOT) or {}
        if t.get('over'):
            return t['over'], _c().SLOW
        return _('%s, good luck!') % ((t.get('ch') or {}).get('who') or '?'), _c().SOFT

    def next_line(self, t):
        """(ttui) Under a run that is over: how the next driver gets in. (Before the stop control: past it the game has its
        results screen up, with no RESTART on it, only MAIN MENU, and the next turn starts from PARTY.)"""
        nxt = self._after(t.get('ch') or {})
        if nxt is None or not ((self.party or {}).get('rally') or {}).get('car'):
            return None
        return _('Next: %s. Pause and RESTART before the stop control.') % (nxt.get('name') or '?')

    def watch_run(self, t, j, evs):
        if j is not None and not evs and j.state == 'armed':
            if t.get('ended') and not t.get('over'):
                self._swap(t)
                return []
            if t.get('read'):
                at = t.setdefault('armed_at', time.monotonic())
                if time.monotonic() - at >= 3:         # (the car has stood a moment)
                    self._read_new(t)
        if 'finished' in evs or 'dnf' in evs or 'invalid' in evs:
            t['ended'] = True
        if 'finished' in evs:                          # (the mod writes the car as it crosses the line: a moment for it)
            cid, car = (t.get('ch') or {}).get('id'), (t.get('ch') or {}).get('carId')
            if seat_of(cid):
                self.app.root.after(2500, lambda: self._at_line(cid, car))
        return []

    def on_result(self, result):
        """A party rally stage's end: the game's own time (or a DNF) to the party."""
        ids = seat_of(result.get('challengeId'))
        if ids is None or any(b.get('seat') == ids[2] and b.get('no') == ids[1] for _p, b in self.unsent):
            return
        self.did.add((ids[2], ids[1]))
        done = result.get('status') == 'finished' and result.get('totalMs')
        name = next((s.get('name') for s in (self.party or {}).get('seats') or [] if s.get('seat') == ids[2]), None) or '?'
        from .judge import fmt_ms
        self.said = '%s · %s' % (name, fmt_ms(result['totalMs']) if done else _('DNF'))
        body = {'seat': ids[2], 'no': ids[1], 'status': 'finished' if done else 'dnf'}
        if done:
            body.update(totalMs=int(result['totalMs']), penaltyMs=int((result.get('official') or {}).get('penaltyMs') or 0))
        code = (self.party or {}).get('code')
        if code:
            self.unsent.append((code, body))
            self._send()

        def shown():
            t = (getattr(self.app, 'tt', None) or {}).get(PT_SLOT)
            if t is not None and (t.get('ch') or {}).get('id') == result.get('challengeId'):   # (not the next driver's)
                t['said'] = self.said
            self.app.sub_l.configure(text='PARTY: %s' % self.said)
        self.app.root.after(0, shown)

    def _send(self):
        """The times on their way, in order, until the server has them."""
        a = self.app
        if self._sending or not self.unsent:
            return
        self._sending = True
        self._gen += 1
        code, body = self.unsent[0]

        def go():
            try:
                r, e = a.api.party_act(code, 'time', body), None
            except Exception as x:
                r, e = None, x
            a.root.after(0, done, r, e)

        def done(r, e):
            self._sending = False
            self._gen += 1
            if e is not None and (getattr(e, 'code', None) is None or e.code >= 500 or e.code == 401):
                self.msg = _('Not sent yet (%s) - will retry.') % e
                return
            self.unsent.pop(0)
            if e is not None:
                self.msg = str(e)
            elif r and r.get('party'):
                self.party = r['party']
            if self.unsent:
                self._send()
        threading.Thread(target=go, daemon=True).start()

    # ---- an official event, on someone's own account
    def drive_official(self, seat):
        """This driver's go at the event that is on. seat: their row (official.seats). The host's own: as from DAILIES."""
        a, p = self.app, self.party or {}
        o = p.get('official') or {}
        what = o.get('what')
        if not what or self._driving():
            self.msg = _('Finish or leave the stage you are on first.') if what else ''
            return
        self.let_go()
        if a.api.seat is not None:
            return
        mine = str(seat.get('steamId') or '') == str(a.s.get('steamId') or '')
        if not mine:
            a.api.seat = {'id': str(seat['seat']), 'steamId': str(seat['steamId']), 'name': seat.get('name') or ''}
        self.turn = {'seat': seat['seat'], 'name': seat.get('name') or '?', 'what': what, 'ran': False, 'over_at': None}
        self.msg = ''
        if what in ('ss1', 'ss2'):
            a.drive_click(int(what[2]), confirm=False)
        elif what in ('tt1', 'tt2'):
            a.tt_drive(int(what[2]), confirm=False)
        elif what == 'cp':
            cp = getattr(a, 'copilot', None)
            if cp is not None:
                cp.create('driver', True)              # (private: the notes by QR, from whoever sits beside them)
                ig = getattr(a, 'ingame_app', None)
                if ig is not None:
                    ig.tab = 'copilot'
                    ig.opened()

    def _turn_running(self):
        a, t = self.app, self.turn or {}
        what = t.get('what') or ''
        if what.startswith('ss'):
            j = ((getattr(a, 'dailies', None) or {}).get(int(what[2])) or {}).get('judge')
        else:
            from .copilot import CP_SLOT
            j = ((getattr(a, 'tt', None) or {}).get(CP_SLOT if what == 'cp' else int(what[2])) or {}).get('judge')
        return bool(j is not None and j.state == 'running')

    def _turn_tick(self, now):
        t = self.turn
        if t is None:
            return
        if self._turn_running():
            t.update(ran=True, over_at=None)
        elif t['ran'] and t['over_at'] is None:
            t['over_at'] = now
        elif t['ran'] and now - t['over_at'] >= RELEASE_S:
            self.said = t['name']
            self.turn, self.app.api.seat = None, None
            if t['what'] in ('ss1', 'ss2'):
                self.hand = {'seat': t['seat'], 'what': t['what'], 'since': None}
            self.refresh(force=True)

    def next_seat(self, after):
        """Who drives the daily after seat `after`: the first one READY in the order they sit, else the first who hasn't driven
        it (the host too: at their own PC, but asked: START or READY), or None."""
        o = (self.party or {}).get('official') or {}
        rows = [] if o.get('over') else o.get('seats') or []
        i = next((k for k, s in enumerate(rows) if s.get('seat') == after), -1)
        left = [s for s in rows[i + 1:] + rows[:max(i, 0)] if not s.get('guest') and not s.get('driven')]
        return next((s for s in left if s.get('ready')), left[0] if left else None)

    def _page_up(self):
        """This page on the screen, the game in its main menu behind it, nothing being asked."""
        ig = getattr(self.app, 'ingame_app', None)
        return bool(ig is not None and ig.shown and ig.tab == 'live' and ig.mem('live').get('mode') == 'party' and not ig.dialog
                    and not ig.prep and ig._in_menus())

    def _hand_tick(self, now):
        """Between two drivers of a daily: on to the next one's Service Park."""
        h, p = self.hand, self.party or {}
        if h is None:
            return
        nxt = self.next_seat(h['seat'])
        if self.turn is not None or not self.open() or p.get('mode') != 'official' or nxt is None or \
                (p.get('official') or {}).get('what') != h['what']:
            self.hand = None
            return
        if not nxt.get('ready') or not self._page_up() or self.app._waiting_text():   # (the last time still on its way)
            h['since'] = None
        elif h['since'] is None:
            h['since'] = now
        elif now - h['since'] >= HAND_S:
            self.drive_official(nxt)

    def after_line(self):
        """(app._next_line) Under a daily's finished run: what comes after its results, when someone is next."""
        t = self.turn if self.turn is not None and self.turn['ran'] else self.hand
        if t is None or t['what'] not in ('ss1', 'ss2'):
            return None
        nxt = self.next_seat(t['seat'])
        return None if nxt is None else _('Stop, then MAIN MENU: %s takes over at the Service Park') % (nxt.get('name') or '?')

    def let_go(self):
        """Nobody's seat any more (a turn not started after all). Never during a run."""
        if self.turn is not None and self._turn_running():
            return
        self.turn = self.hand = None
        if getattr(self.app.api, 'seat', None) is not None:
            self.app.api.seat = None

    # ---- the cars, kept on this PC (a restart of the app loses none)
    def _load_cars(self):
        try:
            with open(os.path.join(settings.DIR, CARS_FILE), encoding='utf-8') as f:
                d = json.load(f)
            return d if isinstance(d, dict) else {}
        except (OSError, ValueError):
            return {}

    def _save_cars(self):
        try:
            os.makedirs(settings.DIR, exist_ok=True)
            p = os.path.join(settings.DIR, CARS_FILE)
            with open(p + '.tmp', 'w', encoding='utf-8') as f:
                json.dump(self.cars, f)
            os.replace(p + '.tmp', p)
        except (OSError, TypeError, ValueError):
            pass
