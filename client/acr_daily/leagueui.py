"""The app's LEAGUES view and its part of the loop, mixed into App (app.py). The logic is in leagues.py.

The view lists the events of the driver's leagues (open or coming soon) with their progress; DRIVE sets an event's rally
up in the game (or puts it back, or resumes it) and the app then follows the driver through it: the frames are judged
for the event's next stage instead of the dailies (drive_target), each finished stage is sent with the game's own
result, and the next stage is armed. No timing sheet under the view (from 0.1.6): its list of events takes the room,
and each event's standings are on its page on the website (Standings ›).
The dailies and the events share the game's one Rally Weekend: over the dailies, a strip shows a league rally in
progress, and DRIVE on a daily sets it aside (said first; refused while a league stage is being driven). A Rally
Weekend of the player's own is set aside the same way, and the strip offers it back (PUT BACK).
1V1s (head-to-heads) and cup matches (made on the website) come as events too, of a hidden league of their own (kind
'h2h' / 'cup', open to their two drivers only): driven the same way, tagged as such with the other driver's name.
Championships and rallies as on the website (server 0043): every championship is in the list, a public one to JOIN, a
private one to ASK TO JOIN (its admins accept drivers; the answer comes in the inbox); one the driver runs shows the
requests waiting (ACCEPT / DECLINE) and ADD A DRIVER. A private rally is listed with its DRIVE asking for its code.
"""
import math
import os
import threading
import time
import tkinter as tk
import webbrowser
from tkinter import messagebox, simpledialog, ttk

from . import (autodrive, gamelog, gear, ingamedrive, leagues, names, photos, rallyweekend, saveslot, settings, tiles, tmtext,
               waiting)
from .api import TOO_OLD, ApiError, paced
from .judge import START_NEAR_M, Judge, fmt_ms
from .i18n import N_, _, local, n_, said
from . import i18n, who

# the game keeps a Rally Weekend under way only when it is left from a service park; quit anywhere else (or a crash) it
# takes the rally back, and the counted stages are driven again (leagues.plan): said after each stage, from 0.1.5
LEG_AGAIN = _("SS%d is done and its time is saved, but the game loaded it again. This run doesn't count. Press CONTINUE in ACR DAILY "
              'for SS%d.')
STOP_HINT = _('To stop between stages, quit the game from a service park: the game keeps its rally only then.')

OFFICIAL_CHECK_MS = 2000
OFFICIAL_WAIT_S = 30 * 60
OFFICIAL_CLOCK_MS = 5000
OFFICIAL_SAME_MS = 50          # (app.py)
# The game's own NEXT STAGE save the mod makes on the results screen (stopsave.lua), a moment after the game's results
# save: waited for this long after the official result is found, so the stage goes to the server with the rally as the
# game saved it (car and all)
STOP_WAIT_S = 6.0
LEAGUES_EVERY_MIN = 5
SEND_AGAIN_S = (3, 6, 12)      # a start or a result the server could not take: sent again after this long (_send_later)
SHOWN = 4                      # events listed as full cards: the one picked, the others under it (1V1)
LISTED = 7                     # with more than that, the others as slim cards, at most this many (the rest: a drop-down)
# the game's modes (the game mod says it: app.game_mode) that are never an event's Rally Weekend. Not 'other': a race the
# mod has no name for
OTHER_MODES = ('single', 'practice', 'timeattack', 'championship')
KINDS = {'h2h': '1V1', 'cup': _('CUP')}   # an event's kind other than 'league': its tag
# each tab of events (tabsui.py): what it lists, and where the website has more
# (signed out, none open, the link, its page)
EMPTY = {'league': (_('Sign in with Steam (on the left) to see the rallies.'), _('No rallies open right now.'),
                    _('Create a rally on the website  ›'), '/rallies/new'),
         'h2h': (_('Sign in with Steam (on the left) to see your 1V1 matches.'), _('No 1V1 matches open right now.'),
                 _('Challenge a driver on the website  ›'), '/1v1'),
         'cup': (_('Sign in with Steam (on the left) to see your cup matches.'), _('No cup matches open right now.'),
                 _('Cups on the website  ›'), '/cups')}


def _jsonable(x, depth=0):
    """x as JSON can carry it (tuples as lists, anything else as its text), for a report to the server."""
    if depth > 4:
        return None
    if x is None or isinstance(x, (bool, int, float, str)):
        return x
    if isinstance(x, dict):
        return {str(k): _jsonable(v, depth + 1) for k, v in x.items()}
    if isinstance(x, (list, tuple, set)):
        return [_jsonable(v, depth + 1) for v in x]
    return str(x)


def _c():
    """The palette and helpers of app.py (imported late: app.py imports this module)."""
    from . import app
    return app


def team_score(board):
    """A team match's teams as they stand, for the timing sheet's title: 'BLU 20:55.000 – RED 22:00.000' (best first;
    server src/teammatch.js matchOut), or None (not a team match, or its results hidden)."""
    m = (board or {}).get('match') or {}
    teams, by = m.get('teams') or [], (m.get('scoring') or {}).get('by')
    if len(teams) != 2 or any('score' not in t for t in teams):
        return None

    def one(t):
        s = t.get('score')
        v = '–' if s is None else fmt_ms(s) if by in ('time', 'avg') else n_('%d pt', '%d pts', s) % s if by == 'points' \
            else n_('%d place', '%d places', s) % s
        return '%s %s' % (t.get('tag') or t.get('name') or '', v)
    return ' – '.join(one(t) for t in sorted(teams, key=lambda t: t.get('rank') or 9))


def opponent(ev, me):
    """The other driver of a 1V1 or a cup match: the server's `opponent` (their name now, their team's tag first:
    '[GFX] Ann'), else as the match's name says ('Ann vs Bob', 'Quarter-final: Ann vs Bob'; a 1V1's league:
    '1V1: Ann vs Bob'), or None."""
    if (ev.get('opponent') or {}).get('name'):
        return tmtext.tagged(ev['opponent'])
    me = (me or '').strip().casefold()
    for text in (ev.get('name'), ev.get('league')):
        sides = [x.strip() for x in (text or '').split(': ', 1)[-1].split(' vs ')]
        if me and len(sides) == 2 and me in (sides[0].casefold(), sides[1].casefold()):
            return sides[1] if sides[0].casefold() == me else sides[0]
    return None


def tab_of(ev):
    """The tab an event is listed on: 'league' (RALLIES: a championship's round, or a rally: kind 'event', from 0.1.6),
    'h2h' (1V1) or 'cup' (CUPS)."""
    kind = ev.get('kind') or 'league'
    return 'league' if kind == 'event' else kind


def budget_refusal(ev):
    """A league season's team budget (server src/teambudget.js budgetForApp: ev['budget']): why this car can't enter
    (no team, or the team can't pay its entry), or None (no budget, already entered, or it can)."""
    b = ev.get('budget')
    if not isinstance(b, dict) or b.get('canEnter', True):
        return None
    if ev.get('entry') and not (b.get('kind') == 'career' and leagues.shakedown_of(ev)
                                and ev['entry'].get('done', 0) <= leagues.shakedown_of(ev)):
        return None                              # (a career rally's start is SS1's: its shakedown starts nothing)
    return _('%s: %s.') % (ev.get('name') or '', local(b.get('why') or 'your team has no credits left'))


def career_damage(ev, car):
    """A CAREER event's car damage to put on at SS1's Service Park (server careerhooks.js: the career car as its last
    rally left it): {part: life points}, or None (not a career event, another car, a car not damaged)."""
    cc = ev.get('career') if isinstance(ev.get('career'), dict) else None
    if not cc or not car or cc.get('carId') != car.get('id'):
        return None
    cond = {str(k): float(v) for k, v in (cc.get('condition') or {}).items()
            if isinstance(v, (int, float)) and not isinstance(v, bool) and v < 100}
    return cond or None


def ss1_damage(ev, car):
    """The career car's damage (career_damage) when SS1 is what CONTINUE or DRIVE sets up: never the shakedown's car, which
    is a fresh one and leaves the career car alone (the user, 26 Dec 2026: "no damage carries")."""
    return career_damage(ev, car) if (ev.get('entry') or {}).get('done', 0) == leagues.shakedown_of(ev) else None


def budget_line(ev):
    """'Team Red: 4,200 credits · entry 1,000 · repairs 50/min' for an event of a season with a team budget, or ''.
    A CAREER event: '€12,400 to spend · start €500 · service €50/min'."""
    b = ev.get('budget')
    if not isinstance(b, dict):
        return ''
    if b.get('kind') == 'rating':                # (a season's rating limits keep this driver out: server classlock.js)
        return local(b.get('why') or '')
    if b.get('kind') == 'career':
        eur = lambda n: '€{:,}'.format(int(n or 0))
        parts = [_('%s to spend') % eur(b.get('balance'))]
        if b.get('fee') and not b.get('paid') and not ev.get('entry'):
            parts.append(_('start %s') % eur(b['fee']))
        parts.append(_('service %s/min') % eur(b.get('perMin')))
        if b.get('freeMin'):                     # (ROAD TO PRO's STORE: free minutes from a pack)
            parts.append(_('first %d min free') % int(b['freeMin']))
        if (b.get('team') or {}).get('name'):
            parts.append(_('%s pays first') % b['team']['name'])
        return ' · '.join(parts)
    team = (b.get('team') or {}).get('name')
    parts = [(_('Team %s') % team if team else _('No team')) + ': ' + _('%s credits') % '{:,}'.format(int(b.get('balance') or 0))]
    if b.get('fee') and not b.get('paid'):
        parts.append(_('entry %s') % '{:,}'.format(int(b['fee'])))
    parts.append(_('repairs %s/min') % '{:,}'.format(int(b['perMin'])) if b.get('perMin') else _('repairs free'))
    return ' · '.join(parts)


def service_minutes(ev):
    """The minutes of repairs the team's credits buy at the next service park: None when repairs cost nothing (the
    park's own time), else whole minutes (the entry's fee taken first while it isn't paid yet)."""
    b = ev.get('budget')
    if not isinstance(b, dict) or not b.get('perMin'):
        return None
    left = int(b.get('balance') or 0) - (0 if b.get('paid') or ev.get('entry') else int(b.get('fee') or 0))
    n = max(0, left // int(b['perMin'])) + int(b.get('freeMin') or 0)
    return min(n, 60) if b.get('kind') == 'career' else n     # (a CAREER park: an hour at most)


def service_state(run, ev=None):
    """(ingameapp.state 'service': the game mod's drive.lua service_tick) The service park before the stage the league
    run is on: {'key': '<event>:<stage>', 'min': minutes or None}; None outside a budgeted season's event. ev: the event
    as the last refresh has it (its budget newer than the run's copy)."""
    if not run or run.get('over'):
        return None
    ev = ev or run['ev']
    if not isinstance(ev.get('budget'), dict):
        return None
    return {'key': '%d:%d' % (ev['id'], run.get('no', 0)), 'min': service_minutes(ev)}


def listed_order(ev):
    """Where an event is listed: a rally in progress first, then what can be driven now (1V1s and cup matches
    before league events: a driver waits on the other side), then the rest; each by closing time (the server's order)."""
    status = (ev.get('entry') or {}).get('status')
    can = ev['status'] == 'open' and status in (None, 'running') and not ev.get('locked')   # (a private rally: its code first)
    return status != 'running', not can, tab_of(ev) == 'league'


HIDDEN_WHAT = {('stages',): N_('stage names'), ('weather',): N_('weather'), ('times',): N_('times'),
               ('stages', 'weather'): N_('stage names and weather'), ('stages', 'times'): N_('stage names and times'),
               ('weather', 'times'): N_('weather and times'),
               ('stages', 'weather', 'times'): N_('stage names, weather and times')}


def hidden_what(h):
    """What a hidden event keeps (server src/hidden.js): 'stage names, weather and times'."""
    w = tuple(k for k in ('stages', 'weather', 'times') if (h or {}).get(k))
    return _(HIDDEN_WHAT[w]) if w else ''


def hidden_text(ev):
    """The line under a hidden event the driver hasn't seen yet, or ''."""
    if not ev.get('hidden') or ev.get('revealed') or not hidden_what(ev['hidden']):
        return ''
    return _('%s hidden until it ends: DRIVE shows them') % i18n.cap(hidden_what(ev['hidden']))


def event_figures(ev, now):
    """The figures beside an event's card (RaceRoom's DAYS LEFT / ENTRIES): the time left to drive it (or until it
    opens), its stages."""
    out = []
    ms = (ev.get('opens') if ev.get('status') == 'upcoming' else ev.get('closes') if ev.get('status') == 'open' else 0) or 0
    left = ms - now
    if left > 0:
        days, hours = int(left // 86400000), int(left // 3600000)
        if ev.get('status') == 'upcoming':
            out.append(('%d' % days, n_('DAY TO GO', 'DAYS TO GO', days)) if days >= 1 else
                       ('%d' % hours, n_('HOUR TO GO', 'HOURS TO GO', hours)) if hours >= 1 else ('<1', _('HOUR TO GO')))
        else:
            out.append(('%d' % days, n_('DAY LEFT', 'DAYS LEFT', days)) if days >= 1 else
                       ('%d' % hours, n_('HOUR LEFT', 'HOURS LEFT', hours)) if hours >= 1 else ('<1', _('HOUR LEFT')))
    n = len(ev.get('stages') or ()) - leagues.shakedown_of(ev)
    out.append(('%d' % n, n_('STAGE', 'STAGES', n)))
    return out


def _left(ms_left):
    s = int(ms_left / 1000)
    if s <= 0:
        return _('now')
    d, h, m = s // 86400, s % 86400 // 3600, s % 3600 // 60
    return _('%d d %d h') % (d, h) if d else _('%d h %02d min') % (h, m) if h else _('%d min') % m


def class_line(ev, me, k):
    """My place in my class on stage k and after it, from an event's standings: 'Rally4: P2 on SS3 · P1 in the
    class after it', or None (not there yet, one class, or a stage not counted)."""
    row = next((r for r in (ev or {}).get('standings') or () if r.get('steamId') == me), None)
    cells = (row or {}).get('stages') or ()
    cell = cells[k] if k < len(cells) else None
    if not row or not cell or not cell.get('clsPos') or not row.get('cls'):
        return None
    return _('%s: P%d on SS%d · P%d in the class after it') % (row['cls'], cell['clsPos'], leagues.ss_no(ev, k),
                                                              cell.get('clsCumPos') or cell['clsPos'])


def _send_later(app):
    """(Tk thread) What waits could not be sent (no answer, or the server busy): again after 3, 6 and 12 s, then with the
    app's own minute (app.periodic). That minute alone was three turns of a ranked queue, 20 s each (1 Jan 2027). One
    timer, however many senders failed; counted from the first again once something got there or came in."""
    n = app.__dict__.get('_league_tries', 0)
    if n >= len(SEND_AGAIN_S) or app.__dict__.get('_league_timer'):
        return

    def go():
        app._league_timer = False
        threading.Thread(target=app.flush_leagues, daemon=True).start()
    app._league_tries, app._league_timer = n + 1, True
    app.root.after(SEND_AGAIN_S[n] * 1000, go)


class LeaguesUI:
    # what an App has before _league_init gives it its own (the tests build bare ones: App.__new__)
    league_events = ()
    league_view = False
    league_run = None
    drive_target = 'daily'
    awaiting = ()
    _league_restored = ()

    def _league_init(self):
        self.league_events = []        # /api/me/events: the events of my leagues, open or coming soon
        self.league_view = False       # the window shows the LEAGUES view (instead of the dailies)
        self.league_run = None         # the event being driven: {'ev', 'car', 'no', 'judge', 'known', 'ignore', 'wait'}
        self.league_sel = None         # its id
        self.drive_target = 'daily'    # what the game's frames are judged for: 'daily' or 'league'
        self.league_msg = ''
        self._league_lock = threading.Lock()       # the file of what waits: held only to read or write it (Tk takes it too)
        self._league_sending = threading.Lock()    # one sender at a time, through its requests: never taken on the Tk thread
        self._league_at = 0.0
        self._route_cache = {}         # track -> route of the league stages fetched so far
        # league stages left waiting for the game's official result when the app last closed (_league_check_restored)
        self._league_restored = [dict(x, known=leagues.known_from_json(x['known']) if x.get('known') is not None else None,
                                      closed=0, other=None) for x in waiting.load('league')]

    # -------------------------------------------------------------- layout
    def _build_league_box(self):
        c = _c()
        self.league_box = tk.Frame(getattr(self, '_main', self.root), bg=c.BG)   # (in the view, on the right)
        self._build_comp_tabs(self.league_box)
        self.league_rows = tk.Frame(self.league_box, bg=c.BG)
        self.league_rows.pack(fill='x')
        self._build_browser(self.league_box)       # RALLIES: every one in a list under the one picked (browserui.py)
        self._build_cup_browser(self.league_box)   # CUPS: every cup in a list under the match to drive (cupbrowser.py)
        self.league_strip = tk.Frame(getattr(self, '_main', self.root), bg=c.BG)   # over the dailies: a league rally in progress

    def _build_comp_tabs(self, box):
        """COMPETITIONS' own tabs over its events (RaceRoom's RUNNING / ENTERED / FINISHED): LEAGUES, 1V1, CUPS as
        words on a hairline, the one shown white and underlined in its colour, as COMMUNITY's (tabsui._mark_comp); a
        click shows that kind."""
        c = _c()
        from .tabsui import COMP
        bar = tk.Frame(box, bg=c.BG)
        bar.pack(fill='x', padx=20, pady=(2, 8))
        row = tk.Frame(bar, bg=c.BG)
        row.pack(fill='x')
        self._comp_parts = {}
        for kind, text in COMP:
            f = tk.Frame(row, bg=c.BG, cursor='hand2')
            f.pack(side='left', padx=(0, 22))
            l = tk.Label(f, text=text, bg=c.BG, fg=c.FG2, font=(c.FONT_C, 14), pady=4, cursor='hand2')
            l.pack()
            u = tk.Frame(f, bg=c.BG, height=3)
            u.pack(fill='x')
            for w in (f, l):
                w.bind('<Button-1>', lambda _e, k=kind: self.show_tab(k))
            l.bind('<Enter>', lambda _e, w=l: w.configure(fg=c.WHITE))
            l.bind('<Leave>', lambda _e: self._mark_comp())
            self._comp_parts[kind] = (l, u)
        tk.Frame(bar, bg=c.LINE2, height=1).pack(fill='x')

    def toggle_league_view(self, on=None, kind=None):
        """The events view on (showing one kind: 'league', 'h2h' or 'cup'; the tabs, tabsui.py) or the dailies."""
        on = (not self.league_view) if on is None else on
        if kind and kind != self.league_kind:
            self.league_kind = kind
            self.league_sel = None               # (the first of that kind is picked)
            if on and self.league_view and not self._page_on():
                self._mark_tabs()
                self._render_leagues()
                return
        if on == self.league_view and not self._page_on():
            return
        self._pages_leave()                        # (a page open: HOME, the inbox, the settings, the driver page make way: app.py)
        self.league_view = on
        self._mark_tabs()
        if on:
            self.daily_box.pack_forget()
            self._pack_view(self.league_box)
            self.refresh_leagues()
        else:
            self.league_box.pack_forget()
            self.daily_box.pack(fill='x', before=self._view_end)
        self._render_strip()

    def _league_in_progress(self):
        """My events with a rally under way (my entry still running, the event open), the soonest to close first."""
        return sorted((e for e in self.league_events
                       if e['status'] == 'open' and (e.get('entry') or {}).get('status') == 'running'), key=lambda e: e['closes'])

    def _progress_text(self, ev, now):
        e = ev.get('entry') or {}
        done, sd = e.get('done', 0), leagues.shakedown_of(ev)
        if done < sd:
            return _('Shakedown next · closes in %s') % _left(ev['closes'] - now)
        done -= sd
        return _('SS%d of %d next%s · closes in %s') % (done + 1, len(ev['stages']) - sd,
                                                     ((' ' + _('· %s so far')) % fmt_ms(e.get('totalMs') or 0)) if done else '',
                                                     _left(ev['closes'] - now))

    @staticmethod
    def _held_hint(ev):
        """Where a rally in progress waits, and what not to do with it."""
        if leagues.is_parked(ev['id']):
            return _('Set aside for a daily. CONTINUE puts it back.')
        return _('Resume it in the game: Rally Weekend › RESUME.')

    def _render_strip(self):
        """In the DAILIES view, on top: the league rally in progress (CONTINUE takes it up again) and the player's own
        rally set aside (PUT BACK), as the dailies, the league events and the player's own rallies share the game's
        one Rally Weekend."""
        s = getattr(self, 'league_strip', None)
        if s is None:
            return
        for w in s.winfo_children():
            w.destroy()
        evs = self._league_in_progress() if self.s.get('token') else []
        own = leagues.own_parked()
        if self.league_view or self.tt_view or self._page_on() or not (evs or own):
            s.pack_forget()
            return
        if evs:
            self._strip_league(s, evs)
        if own:
            self._strip_own(s, own)
        s.pack(fill='x', before=self.daily_box)

    def _strip_card(self, s, kicker, title, lines, label, cmd):
        """A card over the dailies (tiles.py): what is set aside or in progress, and its button."""
        tile = tiles.Tile(s, restyle=self._btn_style)
        tile.button = b = self._btn(tile.cv, label, cmd or (lambda: None), primary=bool(cmd))
        if not cmd:
            b.configure(cursor='arrow')
        tile.frame.pack(fill='x', padx=20, pady=(6, 0))
        tile.render({'kicker': [kicker], 'title': title, 'sizes': (17, 15, 14), 'lines': lines})

    def _strip_own(self, s, own):
        c = _c()
        x = own[0]
        more = ((' ' + _('%d more set aside.')) % (len(own) - 1)) if len(own) > 1 else ''
        self._strip_card(s, (_('YOUR RALLY WEEKEND · SET ASIDE'), c.SOFT), _('Rally %s') % i18n.data(x['location']),
                         [('%d of %d stages done · set aside %s' % (x['done'], x['stages'], i18n.strftime(
                             _('%a %d %b %H:%M'), time.localtime(x['at']))), 'info'),
                          (_('Saved separately. PUT BACK restores it in the game.') + more, 'muted')],
                         _('PUT BACK  ›'), lambda p=x['path']: self.put_back_own(p))

    def _strip_league(self, s, evs):
        c = _c()
        ev = evs[0]
        run = self.league_run
        # (a run of it that didn't count: CONTINUE sets it up again, rather than FOLLOWING as if all were well)
        following = bool(run and run['ev']['id'] == ev['id'] and self.drive_target == 'league' and not run.get('missed'))
        more = ((' ' + _('%d more in RALLIES.')) % (len(evs) - 1)) if len(evs) > 1 else ''
        self._strip_card(s, (_('%s IN PROGRESS · %s') % (_('MATCH') if ev.get('kind') in KINDS else _('RALLY'), self._event_of(ev)), c.GOOD),
                         ev['name'], [(self._progress_text(ev, time.time() * 1000), 'info'), (self._held_hint(ev) + more, 'muted')],
                         _('FOLLOWING') if following else _('CONTINUE  ›'), None if following else (lambda i=ev['id']: self.league_drive(i)))

    def _league_event(self, eid):
        return next((e for e in self.league_events if e['id'] == eid), None)

    def _event_of(self, ev):
        """What an event is part of, over its name: its league ('WRC MASTERS'), or a 1V1's or a cup's tag with the
        other driver ('1V1 · VS BOB', 'CUP · AUTUMN CUP · VS BOB')."""
        kind = ev.get('kind')
        if kind == 'event':                       # a rally (anyone's, from 0.1.6): who made it (a private one: said)
            by = _('Rally by %s') % (ev.get('organizer') or '?')
            return (_('%s · private') % by if ev.get('public') is False else by).upper()
        if kind not in KINDS:
            return (ev.get('league') or _('League')).upper()
        opp = opponent(ev, self.s.get('name'))
        return ' · '.join([KINDS[kind]] + ([ev['league']] if kind == 'cup' and ev.get('league') else []) +
                          ([_('vs %s') % opp] if opp else [])).upper()

    def _league_car(self, ev):
        """The event's car, or the class car picked for it (remembered per event). A CAREER round or side event: the
        career car (server careerhooks.js: no other is taken)."""
        if ev.get('car'):
            return leagues.car_of(ev, ev['car'])
        cc = ev.get('career') if isinstance(ev.get('career'), dict) else {}
        if cc.get('car'):
            return leagues.car_of(ev, cc['car'])
        picked = (self.s.get('leagueCars') or {}).get(str(ev['id'])) or cc.get('car')
        return leagues.car_of(ev, picked) if picked else None

    def _pick_car(self, ev, name):
        self.s.setdefault('leagueCars', {})[str(ev['id'])] = name
        settings.save(self.s)

    def _render_leagues(self):
        c = _c()
        self._render_strip()                     # (over the dailies)
        for w in self.league_rows.winfo_children():
            w.destroy()
        box = self.league_rows
        kind = self.league_kind                  # the tab on screen: one kind of events (tabsui.py)
        signed_out, none, site, path = EMPTY[kind]
        # every tab in one column (from 0.1.6), as a game's server browser: the one picked in full, and under it the rest
        # in a list that scrolls. RALLIES: its events and the public championships to join (browserui.py); CUPS: every
        # cup (cupbrowser.py: one of mine picked shows its match); 1V1: the others one under another, then the challenges.
        # (Before, the others were cards beside the one picked.)
        browser = getattr(self, 'browse_box', None) if kind == 'league' else None
        for lst in (getattr(self, 'browse_box', None), getattr(self, 'cup_box', None)):
            if lst is not None:
                lst.pack_forget()
        if not self.s.get('token'):
            self._lbl(box, signed_out, fg=c.SOFT, font=(c.FONT, 10),
                      wraplength=c.px(box, 400)).pack(anchor='w', padx=20, pady=(16, 6))
            self._link(box, site, lambda: self.open_page(path)).pack(anchor='w', padx=20, pady=(0, 14))
            self._rule(box, padx=20)
            return
        evs = [e for e in self.league_events if tab_of(e) == kind and
               (e['status'] != 'closed' or (e.get('entry') or {}).get('status') == 'running')]
        evs.sort(key=listed_order)                # a rally in progress first, then what can be driven
        champs = list(self.champ_rows or ()) if kind == 'league' else []
        if not evs and not champs:
            self._lbl(box, self.league_msg or none, fg=c.SOFT, font=(c.FONT, 10),
                      wraplength=c.px(box, 400)).pack(anchor='w', padx=20, pady=(16, 4))
            if kind == 'league':
                self._link(box, site, lambda: self.open_page(path)).pack(anchor='w', padx=20, pady=(0, 14))
            self._rule(box, padx=20)
            self._render_tab_extras(box)
            return
        now = time.time() * 1000
        picked, rest = None, []
        if evs:
            if self.league_sel not in [e['id'] for e in evs]:
                run = self.league_run
                self.league_sel = run['ev']['id'] if run else evs[0]['id']
            picked = next((e for e in evs if e['id'] == self.league_sel), evs[0])
            rest = [e for e in evs if e is not picked]
        champ = self._champ(self.champ_sel) if champs and self.champ_sel else None
        if picked is None and champ is None:      # (no events yet: the first championship to join, over the list)
            champ = champs[0]
            self.champ_sel = champ['id']
        for col in (0, 1):
            box.columnconfigure(col, weight=1, uniform='events')
        top = tk.Frame(box, bg=c.BG)
        top.padx_ = 20
        top.grid(row=0, column=0, columnspan=2, sticky='new')
        asking = [x for x in champs if x.get('_requests')]   # (championships I run: drivers asking to join, server 0043)
        if asking and (champ is None or champ['id'] not in [x['id'] for x in asking]):
            row = tk.Frame(top, bg=c.BG)
            row.pack(fill='x', padx=top.padx_, pady=(6, 0))
            for x in asking[:3]:
                k = len(x['_requests'])
                self._link(row, (n_('%d request to join %s  ›', '%d requests to join %s  ›', k) % (k, x.get('name') or '')),
                           lambda i=x['id']: self.select_champ(i), fg=c.GOOD).pack(side='left', padx=(0, 18))
        if champ is not None:
            self._champ_card(top, champ)
        else:
            self._event_card(top, picked, now)
        if kind == 'league':
            foot = tk.Frame(top, bg=c.BG)
            foot.pack(fill='x', padx=top.padx_, pady=(8, 10))
            self._link(foot, _('Rallies on the website  ›'), self.open_leagues).pack(side='left')
            self._link(foot, _('Join with a code  ›'), self.join_code).pack(side='left', padx=(18, 0))
        if browser is not None:
            browser.pack(fill='both', expand=True)
            self._render_browser(evs, now)
        elif kind == 'h2h':                       # the others under it (a click picks one), more in a drop-down
            slim = len(rest) > SHOWN - 1
            for ev in rest[:LISTED]:
                self._event_card(top, ev, now, slim=slim)
            more = rest[LISTED:]
            if more:                                     # (its drop-down opens under the row's left edge)
                row = tk.Frame(top, bg=c.BG)
                row.pack(fill='x', padx=self._padx(top), pady=(8, 0))
                self._link(row, n_('%d more event  ▾', '%d more events  ▾', len(more)) % len(more),
                           lambda r=row, evs=more: self._more_events(r, evs)).pack(side='left')
            self._render_tab_extras(top)
        else:
            self._render_tab_extras(top)

    def _more_events(self, anchor, evs):
        """The events past the ones listed: a drop-down under anchor, each as 'name · its league · where I am in it';
        one picked shows in full on the left, to DRIVE. -> the menu."""
        c = _c()
        now = time.time() * 1000
        m = tk.Menu(anchor, tearoff=0, bg=c.PANEL, fg=c.SOFT, activebackground=c.ACC, activeforeground=c.WHITE,
                    font=(c.FONT, 10))
        for ev in evs:
            m.add_command(label='%s  ·  %s  ·  %s' % (ev['name'], self._event_of(ev), self._status_line(ev, now)[0]),
                          command=lambda i=ev['id']: self.select_league_event(i))
        m.tk_popup(anchor.winfo_rootx(), anchor.winfo_rooty() + anchor.winfo_height())
        return m

    def banner_key(self, rel, then):
        """A league's or a cup's banner (its address on the website, as the server gives it: /l/<id>/banner?v=) for
        photos.py: its key once downloaded, else None (fetched; then() on the Tk thread once it is here)."""
        if not rel or not self.api.configured:
            return None
        return photos.fetch(self.api.base + rel, lambda: _c().ui(self.root, then))

    def _event_photo(self, ev):
        """An event card's picture: {'banner': its league's banner (its cup's), as its admins put it on the website} once
        it is here, else {'photo': the rally's photo} (until then, or if there is none)."""
        b = self.banner_key(ev.get('leagueBanner'), lambda: self.league_view and self._render_leagues())
        if b:
            return {'banner': b}
        first = next((s for s in ev.get('stages') or [] if isinstance(s, dict) and s.get('stageId')), {})   # (not hidden)
        return {'photo': photos.for_stage(first.get('stageId'), ev.get('rally') or first.get('rally'))}

    def _status_line(self, ev, now):
        """Where I am in an event, in a line: -> (text, colour)."""
        c = _c()
        entry = ev.get('entry') or {}
        status = entry.get('status')
        if status == 'running':
            return self._progress_text(ev, now), c.GOOD
        if status == 'finished':
            return _('Finished · %s') % fmt_ms(entry.get('totalMs') or 0), c.WHITE
        if status in ('dnf', 'dsq'):
            return '%s · %s' % (_('DNF') if status == 'dnf' else _('DSQ'), local(entry.get('reason') or '')), c.BAD
        if ev['status'] == 'upcoming':
            return _('Opens %s') % i18n.strftime(_('%a %d %b %H:%M'), time.localtime(ev['opens'] / 1000)), c.FG2
        return _('Not started · closes in %s') % _left(ev['closes'] - now), c.FG2

    def _event_card(self, box, ev, now, slim=False):
        """An event of my leagues: the one picked in full (itinerary, car, progress; its standings in the timing
        sheet), the others in two lines (a click picks one); slim: closer together, for a long list of them."""
        c = _c()
        sel = ev['id'] == self.league_sel
        entry = ev.get('entry') or {}
        status = entry.get('status')
        run = self.league_run
        following = bool(run and run['ev']['id'] == ev['id'] and self.drive_target == 'league')
        if ev['status'] == 'upcoming':
            label, primary, cmd = _('OPENS IN %s') % _left(ev['opens'] - now).upper(), False, None
        elif status == 'finished':
            label, primary, cmd = _('FINISHED'), False, None
        elif status == 'dnf' and entry.get('superrallyOffer') and ev['status'] == 'open':
            # (a retirement that may rejoin at the next Service Park: the event's superrally, CAREER's)
            label, primary, cmd = _('SUPERRALLY  ›'), sel, (lambda e=ev['id']: self.league_superrally(e))
        elif status in ('dnf', 'dsq'):
            label, primary, cmd = _('DNF') if status == 'dnf' else _('DSQ'), False, None
        elif ev['status'] == 'closed':
            label, primary, cmd = _('CLOSED'), False, None
        elif ev.get('locked'):                            # a private rally: its code first (server 0043), then DRIVE
            label, primary, cmd = _('ENTER CODE  ›'), sel, (lambda e=ev['id']: self.rally_code(e))
        else:                                             # solid: the event picked (its card red, as the daily on screen)
            # a run that didn't count (the event's set-up changed in the game, or not its rally): DRIVE AGAIN sets it
            # up afresh, as the message asks; FOLLOWING would say all is well
            missed = following and bool(run.get('missed'))
            label = _('DRIVE AGAIN  ›') if missed else _('FOLLOWING') if following else _('CONTINUE  ›') if status == 'running' else _('DRIVE  ›')
            primary, cmd = sel and (missed or not following), (lambda e=ev['id']: self.league_drive(e))
        txt, fg = self._status_line(ev, now)
        from .tabsui import COLOUR                      # (each kind in its colour, as its tab)
        tile = tiles.Tile(box, on_click=None if sel else (lambda i=ev['id']: self.select_league_event(i)), restyle=self._btn_style)
        tile.button = b = self._btn(tile.cv, label, cmd or (lambda: None), primary=primary)
        if not cmd:
            b.configure(cursor='arrow')
        tile.frame.pack(fill='x', padx=self._padx(box), pady=(6, 0))
        kind = {c.GOOD: 'good', c.WHITE: 'sub', c.BAD: 'bad'}.get(fg, 'info')
        if not sel:                                       # listed under the one picked: two lines (a click picks it)
            if slim and not status and ev['status'] == 'open':   # (one line: its DRIVE says it is not started)
                txt = _('Closes in %s') % _left(ev['closes'] - now)
            tile.render({'title': ev['name'], 'sizes': tiles.SLIM_SIZES if slim else tiles.COMPACT_SIZES, 'slim': slim,
                         **self._event_photo(ev), 'banner_side': True,
                         'lines': [('%s · %s%s' % (self._event_of(ev), (_('In progress ·') + ' ') if status == 'running' else '', txt),
                                    'good' if status == 'running' else 'muted')]})
            return
        km = sum(s.get('lengthM') or 0 for s in ev['stages'] if not s.get('shakedown')) / 1000
        secret = hidden_text(ev)                          # (a hidden event not driven yet: server src/hidden.js)
        if ev.get('locked'):
            secret = _('Private: enter the code to take part. The organizer provides it.')
        picker = None
        if not ev.get('car') and not status and not ev.get('locked'):   # a class: pick a car of it before the start
            names = [x['name'] for x in ev['cars']]
            cur = (self._league_car(ev) or {}).get('name') or ''
            picker = ttk.Combobox(tile.cv, values=names, state='readonly', width=34)
            picker.set(cur or _('Pick your %s car') % ev.get('carClass', ''))
            picker.bind('<<ComboboxSelected>>', lambda _e, e=ev, p=picker: self._pick_car(e, p.get()))
        links = [self._link(tile.cv, _('Standings ›'), lambda i=ev['id']: self.open_event_page(i))]
        if leagues.can_skip(ev):
            links.insert(0, self._link(tile.cv, _('Skip shakedown ›'), lambda i=ev['id']: self.league_skip(i)))
        if leagues.can_repeat(ev):
            links.insert(0, self._link(tile.cv, _('Shakedown again ›'), lambda i=ev['id']: self.league_repeat(i)))
        team = ev.get('teamMatch')                       # (a team 1V1's or a team cup's match: server src/teammatch.js)
        if ev.get('kind') == 'cup' and ev.get('leagueId'):        # (a cup's league is the cup: its id)
            links.append(self._link(tile.cv, _('Team cup ›') if team else _('Cup ›'),
                                    lambda i=ev['leagueId'], t=team: self.open_page(('/tcup/%s' if t else '/cup/%s') % i)))
        elif ev.get('kind') == 'h2h':
            links.append(self._link(tile.cv, _('Team 1V1s ›') if team else '1V1s ›',
                                    lambda t=team: self.open_page('/team1v1' if t else '/1v1')))
        tile.min_h = round(220 * tile.k)                  # (RaceRoom's competition banner: its photo, the figures beside it)
        legs = leagues.legs(ev)                           # (a long event: driven in legs in the game, leagues.py)
        if len(legs) > 1 and not secret and status != 'running':
            secret = _('In the game: %d legs (%s), each set up by CONTINUE when the one before is done.') % (
                len(legs), leagues.legs_text(ev, legs))
        tile.render({'active': True, 'lock': ('%d SS' % (len(ev['stages']) - leagues.shakedown_of(ev)), i18n.data(ev.get('rally') or '').upper()),
                     **self._event_photo(ev), 'bottom': True, 'figures': event_figures(ev, now),
                     'chips': [_('STAGES HIDDEN') if ev.get('lengthM') is None else '%.1f KM' % km,
                               n_('%d DAY', '%d DAYS', ev['days']) % ev['days']] +
                              ([n_('%d LEG', '%d LEGS', len(legs)) % len(legs)] if len(legs) > 1 else []),
                     'kicker': [(self._event_of(ev), COLOUR.get(ev.get('kind') or 'league') or c.ACC_TEXT)] +
                               ([(_('●  IN PROGRESS'), c.GOOD)] if status == 'running' else []),
                     'title': ev['name'],
                     'lines': [(ev.get('car') or entry.get('car') or '', 'sub'), (txt, kind)] +
                              ([(budget_line(ev), 'bad' if budget_refusal(ev) else 'info')] if budget_line(ev) else []) +
                              [(self._held_hint(ev) if status == 'running' else secret, 'muted')],
                     'below': [[picker], links]})

    # -------------------------------------------------------------- data
    def refresh_leagues(self):
        if not self.api.configured or not self.s.get('token'):
            self.league_events = []
            self._render_leagues()
            return
        self._league_at = time.monotonic()

        def go():
            try:
                r = self.api.my_events()
                _c().ui(self.root, self._set_league_events, r.get('events') or [], '')
            except ApiError as e:
                _c().ui(self.root, self._set_league_events, None, _('Leagues: %s') % e)
            try:                                 # RALLIES: the championships I'm not in, and mine to run (browserui.py)
                lg = self.api.leagues() or {}
                self.my_champs = leagues.my_champs(lg)     # (the ones I'm in: over the list in the game, ig_comp.py)
                _c().ui(self.root, self._set_champ_rows, leagues.champ_rows(lg, time.time() * 1000))
            except (ApiError, AttributeError, TypeError):
                pass                             # (the ones known stay)
        threading.Thread(target=go, daemon=True).start()

    def _set_champ_rows(self, champs):
        self.champ_rows = champs
        if self.champ_sel and self.champ_sel not in [x['id'] for x in champs]:
            self.champ_sel = None                # (joined, or gone: its rounds, or the first event, over the list)
        if getattr(self, 'league_view', False):
            self._render_leagues()

    def _set_league_events(self, evs, msg):
        self.league_msg = msg
        if evs is not None:
            with self._league_lock:              # what is still on its way to the server counts already
                leagues.with_pending(evs, [x for x in leagues.pending() if who.sendable(x, self.s)])
            run = self.league_run
            if run:                              # keep the routes already fetched, and what the app knows of the run
                fresh = next((e for e in evs if e['id'] == run['ev']['id']), None)
                if fresh:
                    for a, b in zip(fresh['stages'], run['ev']['stages']):
                        a['route'] = b.get('route')
                    if run['ev'].get('entry') and (fresh.get('entry') or {}).get('done', 0) < run['ev']['entry'].get('done', 0):
                        fresh['entry'] = run['ev']['entry']
                    run['ev'] = fresh
                    fe = fresh.get('entry') or {}
                    if fe.get('status') in ('dsq', 'dnf') and not run.get('over') and not run.get('wait'):
                        # ended on the server (the stewards, or removed from the league): stop following it
                        run['over'] = True
                        self.drive_target = 'daily'
                        self.sub_l.configure(text='%s: %s (%s).' % (fresh['name'], fe['status'].upper(), fe.get('reason') or ''))
                    elif fe.get('status') == 'finished' and not run.get('over') and not run.get('wait') and \
                            run['judge'].state != 'running':
                        # only stages the stewards cancelled were left: the server says it is over (issue #126)
                        run['over'] = True
                        self.drive_target = 'daily'
                        self.sub_l.configure(text=_('%s finished: %s') % (fresh['name'], fmt_ms(fe.get('totalMs') or 0)))
            self.league_events = evs
            self._league_autofollow()
        if self.league_view:
            self._render_leagues()
        else:
            self._render_strip()

    def _league_autofollow(self):
        """The game's save holds the rally of an event the driver is in the middle of (the app was restarted, or the
        game resumed it): follow it, so its next stage is judged without a click on CONTINUE first."""
        if self.league_run and not self.league_run.get('over') or getattr(self, '_restarting', False) or \
                any(d.get('judge') and d['judge'].state == 'running' for d in self.dailies.values()) or self._tt_running():
            return
        if self._waiting_text():                  # a result on its way: the game is about to write its save (SaveWatch)
            return
        try:
            b = saveslot.read_save_idle()          # (the game may be running: not just after it wrote its save)
            ev = leagues.owner_of(b, self.league_events)
            if not ev or (ev.get('entry') or {}).get('status') != 'running' or leagues.is_parked(ev['id']) or \
                    any(x['eventId'] == ev['id'] for x in self._league_restored):   # (its last stage: not sent yet)
                return
            state, p = leagues.rally_state(b, ev)
        except (OSError, saveslot.SaveError):
            return
        car = leagues.car_of(ev, ev['entry'].get('car')) or self._league_car(ev)
        if state != 'this' or p['done'] != ev['entry'].get('done', 0) or not car:
            return                                # (stages driven without the app: DRIVE says so)
        self._league_routes(ev, lambda: self._league_autofollow_go(ev['id'], car))

    def _league_autofollow_go(self, eid, car):
        ev = self._league_event(eid)
        if ev and not (self.league_run and not self.league_run.get('over')):
            self._follow(ev, car)
            if getattr(self, 'ingame_app', None) is not None:     # (its CONTINUE takes the game there itself)
                self._league_say(_('Following %s: SS%d next.') % (ev['name'], leagues.ss_no(ev, ev['entry'].get('done', 0))))
                return
            self._league_say(_('Following %s: SS%d next. In the game: Racing › Rally › Rally Weekend › RESUME.')
                             % (ev['name'], leagues.ss_no(ev, ev['entry'].get('done', 0))))

    def _fill_routes(self, ev):
        """The routes already fetched into the event's stages. -> True when every stage has one."""
        for s in ev['stages']:
            s['route'] = s.get('route') or self._route_cache.get(s['track'])
        return all(s['route'] for s in ev['stages'])

    def _league_routes(self, ev, then):
        """Fetch the routes of the event's stages (to judge them like dailies), then call then() on the Tk thread."""
        if self._fill_routes(ev):
            then()
            return

        def go():
            try:
                for s in ev['stages']:
                    if s['track'] not in self._route_cache:
                        self._route_cache[s['track']] = self.api.route(s['track'])
                _c().ui(self.root, then)
            except ApiError as e:
                _c().ui(self.root, self.sub_l.configure, {'text': _('Could not get the stages of %s (%s). Try again.')
                                                                  % (ev['name'], e)})
        threading.Thread(target=go, daemon=True).start()

    def select_league_event(self, eid):
        self.league_sel = eid
        self.champ_sel = None                    # (an event over the list, not a championship)
        self._render_leagues()

    # -------------------------------------------------------------- championships: join, ask to join, run (RALLIES)
    def _champ(self, cid):
        return next((x for x in self.champ_rows or () if x.get('id') == cid), None)

    def select_champ(self, cid):
        """A championship over the list (one I run: its requests to join)."""
        self.champ_sel = cid
        self._render_leagues()

    def _champ_card(self, box, x):
        """The championship picked in the list, over it: who runs it, its drivers and rounds; JOIN (a public one), ASK
        TO JOIN (a private one: its admins accept drivers, server 0043) or where my request is; one I run: the requests
        to join (ACCEPT / DECLINE) and ADD A DRIVER."""
        from .browserui import CHAMP
        rounds = x.get('events') or 0
        state = x.get('_state') or 'join'
        sub = ['%s' % (_('Official championship') if x.get('official') else _('Championship by %s') % (x.get('owner') or '?')),
               n_('%d driver', '%d drivers', x.get('members') or 0) % (x.get('members') or 0),
               n_('%d round', '%d rounds', rounds) % rounds, self._champ_state(x)]
        about = ' '.join((x.get('about') or '').split())
        if len(about) > 300:
            about = about[:297].rstrip() + '…'
        day = lambda ms: i18n.strftime(_('%a %d %b'), time.localtime((ms or 0) / 1000))
        note = {'ask': _('Private: the admins accept drivers.'),
                'asked': _('You requested to join on %s. You will receive the decision in your inbox.') % day(x.get('_asked')),
                'declined': _('Your request was declined. You can submit a new request from %s.') % day(x.get('_again'))}.get(state)
        c = _c()
        P = c.PANEL
        k = self.root.winfo_fpixels('1i') / 96
        card = tk.Frame(box, bg=P, highlightthickness=1, highlightbackground=c.LINE)
        card.pack(fill='x', padx=self._padx(box), pady=(6, 0))
        img = photos.thumb(card, x.get('banner'), round(150 * k), round(50 * k)) if x.get('banner') else None
        if img is not None:                              # (its banner, 3:1, as the website's)
            pic = tk.Label(card, image=img, bg=P, bd=0)
            pic._img = img
            pic.pack(side='left', padx=(12, 0), pady=12, anchor='n')
        inner = tk.Frame(card, bg=P)
        inner.pack(fill='x', padx=14, pady=12)
        act = {'join': (_('JOIN  ›'), lambda: self.champ_join(x['id']), True),
               'ask': (_('ASK TO JOIN  ›'), lambda: self.champ_ask(x['id']), True),
               'asked': (_('WITHDRAW THE REQUEST'), lambda: self.champ_withdraw(x['id']), False),
               'run': (_('ADD A DRIVER  ›'), lambda: self.champ_add(x['id']), False)}.get(state)
        for label, cmd, primary in [(_('CHAMPIONSHIP ›'), lambda: self.open_page('/l/%s' % x['id']), False)] + ([act] if act else []):
            self._btn(inner, label, cmd, primary=primary, surface=P).pack(side='right', padx=(6, 0), anchor='n')
        body = tk.Frame(inner, bg=P)
        body.pack(side='left', fill='x', expand=True)
        labels = [self._lbl(body, x.get('name') or '', font=(c.FONT_C, 18), fg=CHAMP, bg=P),
                  self._lbl(body, '   ·   '.join(sub), font=(c.FONT, 9), fg=c.SOFT, bg=P)]
        if about:
            labels.append(self._lbl(body, about, font=(c.FONT, 9), fg=c.MUTED, bg=P))
        if note:
            labels.append(self._lbl(body, note, font=(c.FONT, 9), fg=c.FG2, bg=P))
        for lab in labels:
            lab.pack(anchor='w', pady=(0, 2))
        for r in x.get('_requests') or ():               # one I run: each driver asking to join, with their word
            row = tk.Frame(body, bg=P)
            row.pack(fill='x', pady=(6, 0))
            for label, accept in ((_('DECLINE'), False), (_('ACCEPT'), True)):
                self._btn(row, label, lambda r=r, a=accept: self.champ_answer(x['id'], r, a), primary=accept,
                          surface=P).pack(side='right', padx=(6, 0))
            who = self._lbl(row, r.get('name') or _('Driver'), font=(c.FONT_C, 14), fg=c.WHITE, bg=P)
            who.pack(side='left')
            if r.get('message'):
                said_l = self._lbl(row, '“%s”' % r['message'], font=(c.FONT, 9), fg=c.SOFT, bg=P)
                said_l.pack(side='left', padx=(10, 0))
                labels.append(said_l)
        body.bind('<Configure>', lambda e: [lab.configure(wraplength=max(200, e.width)) for lab in labels[1:]])

    def _bg(self, call, done):
        """call() off the Tk thread (the server), then done(result, error) on it (error: an ApiError, or None)."""
        def go():
            try:
                r = call()
                _c().ui(self.root, done, r, None)
            except ApiError as e:
                _c().ui(self.root, done, None, e)
        threading.Thread(target=go, daemon=True).start()

    def champ_join(self, cid):
        """JOIN a public championship: then its rounds are in the list, to DRIVE."""
        x = self._champ(cid)
        if x is None or not self.s.get('token'):
            return
        self._bg(lambda: self.api.league_join(cid), lambda _r, e: self._champ_joined(x, e))

    def _champ_joined(self, x, e):
        if e is not None:
            messagebox.showwarning('ACR Daily', _("Couldn't join %s: %s") % (x.get('name', ''), e))
            return
        self.champ_rows = [y for y in self.champ_rows or () if y.get('id') != x['id']]
        self.champ_sel = None
        self.sub_l.configure(text=_('You have joined %s. Its rounds are listed in RALLIES.') % x.get('name', ''))
        self.refresh_leagues()

    def champ_ask(self, cid):
        """ASK TO JOIN a private championship, with a word to its admins if the driver likes (they answer in the inbox)."""
        x = self._champ(cid)
        if x is None or not self.s.get('token'):
            return
        word = simpledialog.askstring('ACR Daily', _('Request to join %s. Message to the admins (optional):') % x.get('name', ''),
                                      parent=self.root)
        if word is None:                                  # (cancelled)
            return

        def done(_r, e):
            if e is not None:
                messagebox.showwarning('ACR Daily', _('The request to join %s could not be sent: %s') % (x.get('name', ''), e))
                return
            x.update(_state='asked', _asked=time.time() * 1000)
            self.sub_l.configure(text=_('You requested to join %s. You will receive the decision in your inbox.') % x.get('name', ''))
            self.refresh_leagues()
        self._bg(lambda: self.api.league_apply(cid, word.strip()[:200]), done)

    def champ_withdraw(self, cid):
        """My request to join taken back."""
        x = self._champ(cid)
        if x is None:
            return

        def done(_r, e):
            if e is not None:
                messagebox.showwarning('ACR Daily', str(e))
                return
            x.update(_state='ask')
            self.refresh_leagues()
        self._bg(lambda: self.api.league_withdraw(cid), done)

    def champ_answer(self, cid, req, accept):
        """A request to join a championship I run: ACCEPT (the driver is in) or DECLINE (asked first); they are told."""
        x = self._champ(cid) or {}
        name = req.get('name') or _('Driver')
        if not accept and not messagebox.askyesno('ACR Daily', _('Decline %s?') % name):
            return

        def done(_r, e):
            if e is not None:
                messagebox.showwarning('ACR Daily', str(e))
                return
            x['_requests'] = [r for r in x.get('_requests') or () if r.get('steamId') != req.get('steamId')]
            told = _('%s has been added to %s and notified.') % (name, x.get('name', '')) if accept else \
                _('The request of %s was declined. The driver has been notified.') % name
            self.sub_l.configure(text=told)
            self.refresh_leagues()
        self._bg(lambda: self.api.league_answer(cid, req.get('steamId'), accept), done)

    def champ_add(self, cid):
        """ADD A DRIVER to a championship I run, found by name (they are told in their inbox)."""
        x = self._champ(cid)
        if x is None:
            return
        q = simpledialog.askstring('ACR Daily', _('Add a driver to %s. Their name:') % x.get('name', ''), parent=self.root)
        if not q or len(q.strip()) < 2:
            return
        q = q.strip()

        def found(ps, e):
            if e is not None:
                messagebox.showwarning('ACR Daily', str(e))
                return
            same = [p for p in ps or () if (p.get('name') or '').casefold() == q.casefold()]
            pick = same if len(same) == 1 else ps if len(ps or ()) == 1 else None
            if not pick:
                messagebox.showinfo('ACR Daily', _('No driver found with this name.') if not ps else
                                    _('Several drivers found: %s. Please enter the full name.') % ', '.join(p.get('name') or '?' for p in ps[:8]))
                return
            p = pick[0]
            if not messagebox.askyesno('ACR Daily', _('Add %s to %s?') % (p.get('name'), x.get('name', ''))):
                return

            def done(_r, e2):
                if e2 is not None:
                    messagebox.showwarning('ACR Daily', str(e2))
                    return
                self.sub_l.configure(text=_('%s has been added to %s and notified.') % (p.get('name'), x.get('name', '')))
                self.refresh_leagues()
            self._bg(lambda: self.api.league_add(cid, p.get('steamId')), done)
        self._bg(lambda: self.api.players(q), found)

    def rally_code(self, eid):
        """A private rally's code, asked for (server 0043): right, it is the driver's to DRIVE."""
        ev = self._league_event(eid)
        if ev is None or not self.s.get('token'):
            return
        code = simpledialog.askstring('ACR Daily', _('The code of %s:') % ev['name'], parent=self.root)
        if not code or not code.strip():
            return

        def done(_r, e):
            if e is not None:
                messagebox.showwarning('ACR Daily', _("Couldn't enter %s: %s") % (ev['name'], e))
                return
            ev.pop('locked', None)
            self.sub_l.configure(text=_('You have entered %s. Use DRIVE to start.') % ev['name'])
            self.refresh_leagues()
        self._bg(lambda: self.api.rally_code(eid, code.strip()), done)

    def join_code(self, code=None, then=None):
        """JOIN WITH A CODE (server 0057): a hidden rally or championship is on no list, its code lets a driver in.
        code: asked for when not given. then(answer) once in (the in-game page picks it)."""
        if not self.s.get('token'):
            return
        if code is None:
            code = simpledialog.askstring('ACR Daily', _('The rally\'s or championship\'s code:'), parent=self.root)
        code = ''.join((code or '').split())
        if not code:
            return

        def done(r, e):
            if e is not None:
                msg = (_('No rally or championship has that code.') if getattr(e, 'code', None) == 404 else
                       _('That championship is open to all: join it from its page.') if getattr(e, 'code', None) == 410
                       else _("Couldn't join: %s") % e)
                self.sub_l.configure(text=msg)
                if then is None:
                    messagebox.showwarning('ACR Daily', msg)
                else:
                    then({'error': msg})
                return
            r = r or {}
            self.sub_l.configure(text=_('You are entered. Use DRIVE once the event is open.') if r.get('eventId') else
                                 _('You have joined the championship. Its rounds are listed in RALLIES.'))
            self.refresh_leagues()
            if then is not None:
                then(r)
        self._bg(lambda: self.api.join_code(code), done)

    def open_leagues(self):
        if self.api.configured:
            webbrowser.open(self.api.site + '/rallies')

    def open_event_page(self, eid):
        if self.api.configured:
            webbrowser.open(self.api.site + '/e/%d' % eid)

    # -------------------------------------------------------------- DRIVE on an event
    def league_drive(self, eid):
        ev = self._league_event(eid)
        if not ev or getattr(self, '_restarting', False):
            return
        if self._drive_wait:                       # a stake on its way (app.py, credits): the daily's DRIVE goes on then
            self.sub_l.configure(text=self._drive_wait)
            return
        if ev.get('locked'):                       # a private rally: its code first (server 0043)
            self.rally_code(eid)
            return
        entry = ev.get('entry') or {}
        car = (leagues.car_of(ev, entry.get('car')) if entry.get('car') else None) or self._league_car(ev)
        if not car:
            messagebox.showinfo('ACR Daily', _('Pick your car for %s first (a %s car).') % (ev['name'], ev.get('carClass') or ''))
            return
        why = budget_refusal(ev)
        if why:                                           # a season's team budget: the team can't pay this car's entry
            messagebox.showinfo('ACR Daily', why)
            return
        if ev.get('hidden') and not ev.get('revealed'):   # its set-up comes from the server now (server src/hidden.js)
            self._league_reveal(ev)
            return
        if not self._fill_routes(ev):                     # to judge the stages like dailies
            self.sub_l.configure(text=_('Getting the stages of %s...') % ev['name'])
            self._league_routes(ev, lambda: self.league_drive(eid))
            return
        # a stage on a COMMUNITY track not in the game yet (server leagues.js COMMUNITY_EVENT_GROUPS: its `requires`):
        # asked to install it first, one track at a time, DRIVE again once it is in (communityui.py)
        needs = {}
        for st in ev['stages']:
            if st.get('requires'):
                needs.setdefault(st['requires'], st)
        for st in needs.values():
            if self.community_missing(st, ev['name']):
                return
        if car.get('requires') and self.community_missing(car, ev['name']):
            return                                         # (its car is a driver's mod: drivermods.py)
        self.mod_files_read(ev['stages'], car)             # (which version of them: sent with each time, modprint.py)
        run = self.league_run
        if any(d.get('judge') and d['judge'].state == 'running' for d in self.dailies.values()) or self._tt_running() or \
                (run and not run.get('over') and run['judge'].state == 'running'):
            messagebox.showinfo('ACR Daily', _('Finish or leave the stage you are on first.'))
            return
        if self._waiting_text():                  # (DRIVE may close the game before it saves that run's time)
            messagebox.showinfo('ACR Daily', self._waiting_text())
            return
        k = leagues.begun(ev)                     # (its first start counted: a driver whose PC crashed on it wasn't told, #202)
        if k is not None and not messagebox.askyesno('ACR Daily', _(
                'You started SS%d of %s and did not finish it.\n\nStarting it again ends your rally (DNF). If the '
                'game or your PC crashed, please contact the organizer first. The organizer can cancel the DNF.\n\n'
                'Continue anyway?') % (leagues.ss_no(ev, k), ev['name']), default='no'):
            return
        # a superrally not driven on yet: the rally set up in the running game from its Service Park (leagues.recover),
        # never from the start of the leg (the stages missed are counted already)
        sr = entry.get('superrally')
        rejoin = sr is not None and entry.get('status') == 'running' and entry.get('done') == sr
        if rejoin and not saveslot.game_running():
            messagebox.showinfo('ACR Daily', _('Superrally: open Assetto Corsa Rally (to its main menu, with the ACR Daily mod), '
                                               'then CONTINUE: %s goes on from SS%d\'s Service Park.') % (ev['name'], leagues.ss_no(ev, sr)))
            return
        if saveslot.game_running():
            # the game is open: if its rally is already this event's, follow it from here without a restart
            try:
                b = saveslot.read_save()
                state, p = leagues.rally_state(b, ev)
                changed = leagues.changed_in_game(rallyweekend.read_weekend(b), ev) if state == 'this' else []
            except (OSError, saveslot.SaveError):
                state, p, changed = None, None, []
            done = (ev.get('entry') or {}).get('done', 0)
            # the game lost a stage the entry counted (crashed or hung past the finish line): on from the next stage, the
            # car as it finished that one (leagues.recover)
            rec = leagues.recover(ev, state, p) if state in ('this', 'none') else None
            if rec and self._league_recover_in_game(ev, car, rec):
                return
            if rejoin:                             # (a superrally only goes on from its park: leagues.recover)
                messagebox.showinfo('ACR Daily', _('Superrally: go to the game\'s main menu (the ACR Daily mod running), then '
                                                   'CONTINUE: %s goes on from SS%d\'s Service Park.') % (ev['name'], leagues.ss_no(ev, sr)))
                return
            # (a leg of the event in the game, all of it driven: not resumed, the next leg set up below: legs())
            if state == 'this' and p['done'] == done and not changed and not leagues.is_parked(ev['id']) and \
                    p['leg'] == leagues.leg_of(ev, done):
                if self._league_resume_in_game(ev, car, done, p):
                    return
                self._follow(ev, car)
                if getattr(self, 'ingame_app', None) is not None:     # (0.2: back to it by CONTINUE, never by hand)
                    self._league_say(_('Following %s: SS%d next. Go to the game\'s main menu, then CONTINUE.')
                                     % (ev['name'], leagues.ss_no(ev, done)))
                else:
                    self._league_say(_('Following %s: SS%d next. In the game: Racing › Rally › Rally Weekend › '
                                       'RESUME.') % (ev['name'], leagues.ss_no(ev, done)))
                return
            if self._league_drive_in_game(ev, car, b if state is not None else None):
                return
            if not self._ends_stage():
                return
            self._restart_into_league(ev, car)
            return
        self._league_setup_and_launch(ev, car)

    def league_superrally(self, eid):
        """SUPERRALLY on a retired entry (its superrallyOffer: the event's rules.superrally, CAREER's): asked, then the
        server puts it back in at the next Service Park (the stages missed at their slowest time + the rule's minutes),
        and DRIVE goes on from there with the car as the retirement left it (leagues.recover: entry.damage {no, parts})."""
        ev = self._league_event(eid)
        offer = ((ev or {}).get('entry') or {}).get('superrallyOffer') or {}
        if not ev or offer.get('at') is None:
            return
        at = int(offer['at'])
        # (what a stage missed counts as: the organizer's choice, server leagues.js BACK_IN_AS)
        words = _('Superrally: rejoin %s at the Service Park before SS%d. This is possible once per rally.\n\nEach '
                  'missed stage counts as its slowest time + %d minutes, and you are ranked with the finishers. '
                  'The damage from your retirement remains, and repairs are paid by the minute.\n\nContinue?') if offer.get('slowest') else \
            _('Superrally: rejoin %s at the Service Park before SS%d. This is possible once per rally.\n\nEach '
              'missed stage counts as %d minutes, and you are ranked with the finishers. The damage from your '
              'retirement remains, and repairs are paid by the minute.\n\nContinue?')
        if not messagebox.askyesno('ACR Daily', words % (ev['name'], leagues.ss_no(ev, at), int(offer.get('minutes') or 0))):
            return
        self.sub_l.configure(text=_('Superrally: back into %s...') % ev['name'])

        def go():
            try:
                r = self.api.superrally(ev['id'])
                _c().ui(self.root, self._league_superrallied, eid, r)
            except ApiError as e:
                _c().ui(self.root, self.sub_l.configure, {'text': _('No superrally in %s: %s') % (ev['name'], local(str(e)))})
        threading.Thread(target=go, daemon=True).start()

    def _league_superrallied(self, eid, r):
        ev = self._league_event(eid)
        if not ev:
            return
        e = dict(ev.get('entry') or {})
        e.pop('superrallyOffer', None)
        e.update(status='running', reason='', done=r.get('done'), superrally=r.get('superrally'), damage=r.get('damage'))
        ev['entry'] = e
        leagues.forget_parked(ev['id'])
        self._render_leagues()
        self.league_drive(eid)

    def league_skip(self, eid):
        """SKIP SHAKEDOWN (the user, 26 Dec 2026: "you can skip or take part and retire"): asked, then the server moves
        the entry on to SS1, which CONTINUE sets up. Nothing else happens: no DNF, nothing paid, no result of it."""
        ev = self._league_event(eid)
        if not ev or not leagues.can_skip(ev) or getattr(self, '_restarting', False):
            return
        run = self.league_run
        if run and run['ev']['id'] == eid and not run.get('over') and (run['judge'].state == 'running' or run.get('wait')):
            messagebox.showinfo('ACR Daily', _('Finish or leave the stage you are on first.'))
            return
        entry = ev.get('entry') or {}
        car = (leagues.car_of(ev, entry.get('car')) if entry.get('car') else None) or self._league_car(ev)
        if not car:
            messagebox.showinfo('ACR Daily', _('Pick your car for %s first (a %s car).') % (ev['name'], ev.get('carClass') or ''))
            return
        why = budget_refusal(ev)
        if why:
            messagebox.showinfo('ACR Daily', why)
            return
        if not messagebox.askyesno('ACR Daily', _('Skip the shakedown of %s?\n\nYou continue with SS1. You cannot '
                                                  'return to the shakedown.') % ev['name']):
            return
        self.sub_l.configure(text=_('Skipping the shakedown of %s...') % ev['name'])

        def go():
            try:
                r = self.api.skip_shakedown(ev['id'], car['name'])
                _c().ui(self.root, self._league_skipped, eid, car, r)
            except ApiError as e:
                _c().ui(self.root, self.sub_l.configure, {'text': _('Shakedown of %s not skipped: %s') % (ev['name'], local(str(e)))})
        threading.Thread(target=go, daemon=True).start()

    def _league_skipped(self, eid, car, r):
        ev = self._league_event(eid)
        if not ev:
            return
        text = _('%s: shakedown skipped. Next: SS1. Click CONTINUE on the event.') % ev['name']
        e = ev['entry'] = dict(ev.get('entry') or {'totalMs': 0, 'reason': '', 'car': car['name']}, status='running')
        e['done'] = max(r.get('done') or 0, e.get('done') or 0)
        run = self.league_run
        if run and run['ev']['id'] == eid and not run.get('over') and run['no'] < leagues.shakedown_of(ev):
            run['ev'] = ev
            self._league_shaken(run, 0, {}, text)      # (it was set up in the game: SS1 judged from now on)
        else:
            self.sub_l.configure(text=text)
            self._render_leagues()
        self.refresh_leagues()                         # (a hidden event's stages: known to whoever is in it)
        self._career_after(eid)

    def league_repeat(self, eid):
        """SHAKEDOWN AGAIN (issue #199): the server puts the entry back before the shakedown, then DRIVE sets it up as the first
        time, with a fresh car."""
        ev = self._league_event(eid)
        if not ev or not leagues.can_repeat(ev) or getattr(self, '_restarting', False):
            return
        run = self.league_run
        if run and run['ev']['id'] == eid and not run.get('over') and (run['judge'].state == 'running' or run.get('wait')):
            messagebox.showinfo('ACR Daily', _('Finish or leave the stage you are on first.'))
            return
        self.sub_l.configure(text=_('%s: the shakedown again...') % ev['name'])

        def go():
            try:
                self.api.shakedown_again(eid)
                _c().ui(self.root, self._league_repeated, eid)
            except ApiError as e:
                _c().ui(self.root, self.sub_l.configure, {'text': _("%s: the shakedown can't be driven again: %s") % (ev['name'], local(str(e)))})
        threading.Thread(target=go, daemon=True).start()

    def _league_repeated(self, eid):
        ev = self._league_event(eid)
        if not ev:
            return
        ev['entry'] = dict(ev.get('entry') or {}, status='running', done=0, damage=None, carState=None)
        run = self.league_run
        if run and run['ev']['id'] == eid:             # (it waits for SS1: DRIVE follows the shakedown afresh)
            self.league_run = None
            self.drive_target = 'daily'
        self._render_leagues()
        self.league_drive(eid)

    def _league_recover_in_game(self, ev, car, rec):
        """leagues.recover: the event's rally set up in the running game from the stage after the one the game lost, with
        its service park as the event has it (none: none; an extra one would let the driver repair), and the mod puts the
        car's damage on as it was at that finish, at the Service Park or on the start line (drive.lua). -> False when it
        can't be tried (the rally in the game goes on as before)."""
        if not ingamedrive.ready(self, allow_rally=True):
            return False
        try:
            setup = ingamedrive.setup_of(leagues.calendar(ev, rec['leg'], start=rec['start']), car['id'], ev.get('rules'),
                                         tail=True)
            setup.update(gear.for_setup(self.s, ev, car['id'], rec['leg'], rec['start']))   # (the tyres and livery picked: gear.py)
            setup['damage'] = rec['damage']
            if rec.get('whole'):                   # (the whole car at that line, kept on this PC: body, tyres and all)
                setup['whole'], own = leagues.carried_car(ev, rec['start'], rec['whole'], car['id'])
                if own:                            # (another surface: its own setup)
                    setup['carSetup'] = own
        except (saveslot.SaveError, KeyError, ValueError, IndexError):
            return False
        waiting.note('%s: SS%d lost by the game; on from SS%d with the car as it finished (%s%s)' % (
            ev['name'], rec['start'], rec['start'] + 1, ', '.join('%s %g' % x for x in sorted(rec['damage'].items())) or 'intact',
            '; the whole car' if rec.get('whole') else '; parts only'))

        def ok():
            leagues.forget_parked(ev['id'])
            self._follow(ev, car)
            run = self.league_run
            if run is not None and run.get('ev') is ev:   # (its stages judged on the stage as the game runs it)
                run['ingame'] = {'setup': setup, 'first': rec['start']}
            self.sub_l.configure(text=_('%s: on from SS%d with your car as it finished SS%d.') % (
                ev['name'], leagues.ss_no(ev, rec['start']), leagues.ss_no(ev, rec['start'] - 1)))
        self.sub_l.configure(text=_('Setting up %s in the game...') % ev['name'])
        self.ingame_drive(setup, ok, ev['name'], lambda: self._restart_into_league(ev, car))
        return True

    def _league_resume_in_game(self, ev, car, done, p=None):
        """CONTINUE with the event's rally in the game at the stage the entry is on: the game's own RESUME, done by the
        mod from the game's main menu (drive.lua), straight to the next stage. -> False when it can't be (not in the
        game's menus, no mod): the old words then (the game's own Rally Weekend › RESUME). p: rally_state's (a rally
        set up from a later stage of its leg, a recovery: its own first stage)."""
        if not ingamedrive.can_resume(self):
            return False
        try:
            leg = leagues.leg_of(ev, done)
            first = min(i for i in range(len(ev['stages'])) if leagues.leg_of(ev, i) == leg)
            tail = (p or {}).get('tail')
            if tail is not None:
                first = tail
            setup = ingamedrive.setup_of(leagues.calendar(ev, leg, start=tail), car['id'], ev.get('rules'),
                                         tail=leagues.starts_mid_day(ev, leg, tail))
        except (saveslot.SaveError, KeyError, ValueError):
            return False

        def ok():
            self._follow(ev, car)
            run = self.league_run
            if run is not None and run.get('ev') is ev:   # (its stages judged on the stage as the game runs it)
                run['ingame'] = {'setup': setup, 'first': first}
            self._league_say(_('%s: SS%d next.') % (ev['name'], leagues.ss_no(ev, done)))

        def old_way():                               # (why it couldn't be done kept in front: ingame_drive's fail)
            # (no "RESUME it in the game's menus": a stage got to by hand doesn't count, set_up_here)
            why = self.sub_l.cget('text')
            self.sub_l.configure(text=(why + ' ' if why else '') + _('Click CONTINUE again from the game\'s main menu.'))
        self.sub_l.configure(text=_('Taking you back to %s...') % ev['name'])
        back = {'resume': True}
        try:                                         # (the event's rules set again on its rally before RESUME: drive.lua)
            back['rules'] = rallyweekend.rule_values(ev.get('rules'))
        except saveslot.SaveError:
            pass
        asked = leagues.aids_asked(ev.get('rules'))  # (and what it asks of the driving aids: aids.lua)
        if asked:
            back['aids'] = asked
        lv = gear.for_setup(self.s, ev, car['id']).get('livery')
        if lv:                                       # (the livery picked: put on the car again for the stages to come)
            back['livery'] = lv
        self.ingame_drive(back, ok, ev['name'], old_way, offer_restart=False)
        return True

    def _league_drive_in_game(self, ev, car, b):
        """An event's rally not started yet ('setup': its first leg, or the leg the entry is on), or its next leg once the
        one before is all driven ('next-leg'), set up in the running game, the game on to its Service Park (0.2,
        ingamedrive.py). A leg in a new place on the same day (leagues.carried) starts with the car as it crossed the
        last finish line (the server keeps it: entry.damage; drive.lua puts it on). Anything else (a rally in the game
        to set aside, resume or throw away) is the save's to do, as before. -> False when it isn't tried."""
        if b is None or not ingamedrive.ready(self):
            return False
        try:
            action, _details = leagues.plan(ev, b, self.league_events)
            if action == 'missed' and (ev.get('entry') or {}).get('done', 0) < leagues.shakedown_of(ev):
                self._league_missed(ev, 1)             # (the shakedown driven without the app: on to SS1)
                action, _details = leagues.plan(ev, b, self.league_events)
            if action not in ('setup', 'next-leg'):
                return False
            entry = ev.get('entry') or {}
            done = entry.get('done', 0)
            leg = leagues.leg_of(ev, done)
            goes_on = leagues.car_goes_on(ev, done, entry)
            setup = ingamedrive.setup_of(leagues.calendar(ev, leg), car['id'], ev.get('rules'),
                                         tail=leagues.starts_mid_day(ev, leg), own_setup=not goes_on)
            setup.update(gear.for_setup(self.s, ev, car['id'], leg))   # (the tyres and livery picked: gear.py)
            d = entry.get('damage')
            # (a later leg, the car as it finished the stage before: at the leg's Service Park when it opens with one,
            # where it is repaired, else at the start line; issue #150, the World Rally Series' SS4 and SS6)
            if goes_on and isinstance(d, dict) and d.get('no') == done - 1 and isinstance(d.get('parts'), dict):
                setup['damage'] = dict(d['parts'])
                whole = leagues.kept_car(ev['id'], done - 1, entry)
                if whole is not None:
                    setup['whole'], own = leagues.carried_car(ev, done, whole, car['id'])
                    if own:                        # (another surface: its own setup)
                        setup['carSetup'] = own
                waiting.note('%s: SS%d starts a new leg, the car as it finished SS%d (%s)' % (
                    ev['name'], done + 1, done, ', '.join('%s %g' % x for x in sorted(d['parts'].items())) or 'intact'))
            wear = ss1_damage(ev, car)
            if wear:                                   # (a CAREER car: its last rally's damage, at SS1's Service Park)
                setup['damage'] = wear
                waiting.note('%s: the career car as its last rally left it (%s)' % (
                    ev['name'], ', '.join('%s %g' % x for x in sorted(wear.items()))))
        except (leagues.Gone, saveslot.SaveError, KeyError, ValueError):
            return False

        def ok():
            leagues.forget_parked(ev['id'])            # (a rally set aside before the start, or an older copy)
            self._follow(ev, car)
            run = self.league_run
            if run is not None and run.get('ev') is ev:   # (its stages judged on the stage as the game runs it:
                leg = leagues.leg_of(ev, done)             # the save holds the rally only once a stage's results are left)
                first = min(i for i in range(len(ev['stages'])) if leagues.leg_of(ev, i) == leg)
                run['ingame'] = {'setup': setup, 'first': first}
            said = getattr(getattr(self.ingame_app, 'drives', None), 'said', '')
            extra = (' ' + _("Your tyres didn't fit this rally: the game's own.")) if said.startswith('tyres auto') else ''
            self.sub_l.configure(text=(_('%s set up in the game.') % ev['name']) + ' ' + _('At the Service Park: START STAGE.')
                                 + extra)
        self.sub_l.configure(text=_('Setting up %s in the game...') % ev['name'])
        self.ingame_drive(setup, ok, ev['name'], lambda: self._restart_into_league(ev, car))
        return True

    def _league_reveal(self, ev):
        """DRIVE on a hidden event: ask, then get its stages, weather and start times from the server (which keeps that
        they were given), and go on with DRIVE."""
        if not messagebox.askyesno('ACR Daily', _('%s hides its %s until it ends.\n\nDRIVE reveals them and sets '
                                                  'up the rally. Please start as soon as possible afterwards.\n\n'
                                                  'Continue?')
                                   % (ev['name'], hidden_what(ev['hidden']))):
            return
        self.sub_l.configure(text=_('Getting the stages of %s...') % ev['name'])

        def go():
            try:
                full = self.api.reveal(ev['id'])
                _c().ui(self.root, self._league_revealed, ev['id'], full)
            except ApiError as e:
                _c().ui(self.root, self.sub_l.configure, {'text': _('Could not get the stages of %s (%s). Try again.') % (ev['name'], e)})
        threading.Thread(target=go, daemon=True).start()

    def _league_revealed(self, eid, full):
        ev = self._league_event(eid)
        if not ev:
            return
        for k in ('stages', 'lengthM', 'hidden', 'revealed', 'cars', 'days'):   # (its entry, league and opponent stay)
            if k in full:
                ev[k] = full[k]
        ev['revealed'] = True
        self._render_leagues()
        self.league_drive(eid)

    def _league_pending_tyres(self, ev, car, b):
        """The tyres picked for the event (gear.py), its rally set up in the save with the game closed: the mod puts
        them on as the game starts that rally (drive.lua pending_tyres; reports 29 Nov 2026: the picked snow tyres
        weren't the ones on the car). None picked: the game's own, and an older pick left is taken away."""
        try:
            w = rallyweekend.read_weekend(b)
            leg = leagues.find_leg(w['stages'], ev)
            leg = leg[1] if leg else None
            tyres = gear.for_setup(self.s, ev, car['id'], leg).get('tyres')
            ingamedrive.pending_tyres(car['id'], w['stages'][0]['stage'] if w['stages'] else '', tyres)
        except Exception as e:                       # (the rally goes on with the game's own tyres)
            waiting.note('%s: tyres for the game not kept: %r' % (ev.get('name'), e))

    def _restart_into_league(self, ev, car):
        self._close_game_then(ev['name'], lambda: self._league_setup_and_launch(ev, car))

    def _league_setup_and_launch(self, ev, car):
        first = ev['stages'][0]
        try:
            b = saveslot.read_for_daily({'stageId': first['stageId'], 'carId': car['id'], 'weatherGame': first['weatherGame'],
                                         'startSeconds': first['startSeconds']})
            changed = False
            for _i in range(len(self.league_events) + 2):
                action, details = leagues.plan(ev, b, self.league_events)
                if action not in ('park-other', 'park-own'):
                    break
                self._aside_said(None if action == 'park-own' else details['name'])
                b = leagues.apply_plan(ev, car, action, details, b)   # (it waits in its own file; the save is written once)
                changed = True
                self._render_strip()
            new = leagues.apply_plan(ev, car, action, details, b)
            if action in ('resume', 'missed', 'unpark', 'unpark-own', 'restore'):
                # its rally goes on as it is in the game: with the event's rules, whatever was changed in the game's
                # menus since (DRIVE / CONTINUE always sets them: the user, 25 Nov 2026)
                fixed = leagues.rules_back(new if new is not None else b, ev)
                if fixed is not None:
                    waiting.note('%s: the event\'s rules put back on its rally in the game' % ev['name'])
                    new = fixed
            if new is not None or changed:
                saveslot.replace(new if new is not None else b)
            if action in ('setup', 'reset', 'next-leg') and new is not None:
                self._league_pending_tyres(ev, car, new)
            # (a CAREER car's damage: at SS1's park; SS1 is a next leg after a shakedown)
            if action in ('setup', 'reset', 'next-leg') and ss1_damage(ev, car):
                ingamedrive.pending_damage(car['id'], ev['stages'][leagues.shakedown_of(ev)].get('stageId'), ss1_damage(ev, car), park=True)
            if action in ('setup', 'reset', 'unpark') or leagues.is_parked(ev['id']) and action == 'resume':
                leagues.forget_parked(ev['id'])        # (a rally set aside before the start, or an older copy)
            if action == 'unpark-own':                 # (it was in PUT BACK's list: it is the event's again)
                leagues.forget_own(details)
                self._render_strip()
            if action == 'missed':
                shaken = (ev.get('entry') or {}).get('done', 0) < leagues.shakedown_of(ev)
                if not self._league_missed(ev, details):
                    return
                if shaken:                             # (the shakedown: over, SS1 set up in its place)
                    self._league_setup_and_launch(ev, car)
                    return
        except leagues.Gone as g:
            why = g.args[0] if g.args else str(g)
            self._league_dnf_entry(ev, why)
            messagebox.showwarning('ACR Daily', _('Your entry in %s ends here (DNF): %s.') % (ev['name'], local(why)))
            return
        except saveslot.SaveError as e:
            messagebox.showwarning('ACR Daily', str(e))
            return
        self._follow(ev, car)
        if action in ('setup', 'reset'):
            path = (_('In the game: any key › E (Racing) › Rally › Rally Weekend › START RALLY › J (automatic tyres) › '
                    'CONFIRM AND START RALLY › Start Stage. Everything is set up.'))
        else:
            path = leagues.named(_('In the game: Racing › Rally › Rally Weekend › RESUME, then Start Stage (SS%d).') % leagues.ss_no(
                ev, (details or 0) if action == 'resume' else (ev.get('entry') or {}).get('done', 0)))
        done = (ev.get('entry') or {}).get('done', 0)
        back = leagues.rally_from(ev, action, details, done)
        if (ev.get('entry') or {}).get('status') == 'running' and back < done:
            # the game took its rally back (quit away from a service park, a crash): the counted stages again
            sd = leagues.shakedown_of(ev)
            path += ' ' + self._again_text(back - sd, done - sd)
            messagebox.showinfo('ACR Daily', self._again_text(back - sd, done - sd) + '\n\n' + STOP_HINT)
        self.sub_l.configure(text=(_('Starting the game...') + ' ') + path)
        try:
            saveslot.launch_game(set_up=True)
        except OSError:
            self.sub_l.configure(text=(_('Set up. Start the game from Steam.') + ' ') + path)
        if self.s.get('autoDrive') and action in ('setup', 'reset'):
            if getattr(self, 'auto', None):
                self.auto.cancel()
            self.auto = autodrive.AutoDrive(lambda t: _c().ui(self.root, self.sub_l.configure, {'text': t}), 'weekend').start()

    def _league_missed(self, ev, upto):
        """The game's rally has `upto` stages done, more than the entry: those were driven without the app watching.
        Under the event's retirement rule each counts as retired (its slowest time + the rule's minutes; server
        leaguesapi.js missed) and the entry goes on from there. -> True when there is a stage left to follow."""
        e = ev['entry']
        done, n = e.get('done', 0), len(ev['stages'])
        for k in range(done, upto):
            self._league_send({'kind': 'missed', 'eventId': ev['id'], 'no': k,
                               'reason': said('SS%d was driven without ACR Daily running', leagues.ss_no(ev, k))
                               if leagues.ss_no(ev, k) else said('the shakedown was driven without ACR Daily running')})
        e['done'] = upto
        if upto >= n:
            e['status'] = 'finished'
        self._render_leagues()
        sd = leagues.shakedown_of(ev)
        if done < sd:
            self._league_say(_('The shakedown was driven without ACR Daily running. It does not count. Next: SS1.'))
            return True
        done, upto, n = done - sd, upto - sd, n - sd
        minutes = (ev.get('rules') or {}).get('retire') or 0
        which = 'SS%d' % upto if upto - done == 1 else 'SS%d–SS%d' % (done + 1, upto)
        messagebox.showinfo('ACR Daily', _('%s was driven without ACR Daily running and counts as retired: the '
                                           'slowest time on it + %d min.') % (which, minutes) + '\n\n' + (
            _('Go on with SS%d.') % (upto + 1) if upto < n else _('Last stage completed. Your rally is finished.')))
        return upto < n

    @staticmethod
    def _again_text(back, done):
        """The game took the rally back to SS(back + 1) while the entry has `done` stages counted."""
        return (_('The game reset your rally to SS%d. Drive SS%d to SS%d again to reach SS%d. The repeated '
                  'stages do not count, and your existing times are kept.') % (back + 1, back + 1, done, done + 1) if done - back > 1 else
                _('The game reset your rally to SS%d. Drive it again to reach SS%d. The repeated stage does not '
                  'count, and your existing time is kept.') % (back + 1, done + 1))

    def _follow(self, ev, car):
        """From now on the frames are judged for the event's next stage (its routes fetched: _league_routes)."""
        if not self._fill_routes(ev):
            self._league_routes(ev, lambda: self._follow(ev, car))
            return
        done = (ev.get('entry') or {}).get('done', 0)
        self.league_run = {'ev': ev, 'car': car, 'no': done, 'judge': Judge(leagues.stage_ch(ev, done, car)),
                           'known': None, 'ignore': None, 'wait': None}
        self.drive_target = 'league'
        key = self._lr_key(ev) if ev.get('kind') == 'live' else None
        if ev.get('kind') == 'live':                  # a ranked rally's session: its page (liverallyui.py), no tab of events
            self.open_live_rallies(key)
            return
        self.toggle_league_view(True, tab_of(ev))     # (its tab: RALLIES, 1V1 or CUPS)
        self.league_sel = ev['id']
        self._render_leagues()

    def _held(self, b=None):
        """The rally in progress in the game's save: ('league', the event) for one of my events (my entry running, or
        not started with no stage driven), ('own', describe()) for any other, or None."""
        try:
            if b is None:                          # (asked on DRIVE, once: not one of the app's own looks)
                b = saveslot.read_save()
            p = rallyweekend.progress(b)
            if p is None:
                return None
            ev = leagues.owner_of(b, self.league_events)
            return ('league', ev) if ev else ('own', leagues.describe(p, rallyweekend.read_weekend(b)['preset']))
        except (OSError, saveslot.SaveError):
            return None

    def _league_say(self, text):
        """A line under the app's status about a stage of an event (the shakedown by its name: leagues.named)."""
        self.sub_l.configure(text=leagues.named(text))

    def _aside_said(self, name=None):
        """A rally in progress was set aside for what DRIVE sets up (name: the event's; None: the player's own). Nothing of it is
        lost, so it is said, not asked (issue #241); the strip has it from then on, with its button."""
        self.sub_l.configure(text=_('%s is set aside: CONTINUE on it puts it back.') % name if name else
                             _('Your own rally is set aside: PUT BACK returns it.'))

    def _league_before_daily(self):
        """DRIVE on a daily, before anything changes: a league stage being driven comes first, as the daily's set-up closes the
        game, and that stage would be a DNF. -> whether to go on."""
        run = self.league_run
        if run and not run.get('over') and (run['judge'].state == 'running' or run.get('wait')):
            messagebox.showinfo('ACR Daily', _('Finish your stage of %s first, or it will be a DNF.') % run['ev']['name'])
            return False
        return True

    def _league_park_for_daily(self):
        """Before a daily is set up as a Rally Weekend: a rally in progress is set aside, a league event's or the
        player's own (said: _aside_said). -> False to stop the daily's set-up."""
        try:
            b = saveslot.read_save()
        except OSError:
            return True
        h = self._held(b)
        if not h:
            return True
        kind, x = h
        try:
            saveslot.replace(leagues.park_own(b) if kind == 'own' else leagues.park(b, x['id']))
        except saveslot.SaveError as e:
            messagebox.showwarning('ACR Daily', str(e))
            return False
        if kind == 'own' or (x.get('entry') or {}).get('status') == 'running':
            self._aside_said(None if kind == 'own' else x['name'])
        self._render_strip()
        return True

    # -------------------------------------------------------------- PUT BACK: the player's own rally set aside
    def put_back_own(self, path):
        """Return the player's own rally set aside (leagues.own_parked) to the game, closing the game first if it is
        running; the rally in its place, if any, is set aside in turn."""
        if getattr(self, '_restarting', False):
            return
        run = self.league_run
        if any(d.get('judge') and d['judge'].state == 'running' for d in self.dailies.values()) or self._tt_running() or \
                (run and not run.get('over') and run['judge'].state == 'running'):
            messagebox.showinfo('ACR Daily', _('Finish or leave the stage you are on first.'))
            return
        if self._waiting_text():
            messagebox.showinfo('ACR Daily', self._waiting_text())
            return
        if saveslot.game_running():
            if not self._ends_stage():
                return
            self._close_game_then(_('your rally'), lambda: self._put_back_now(path))
            return
        self._put_back_now(path)

    def _put_back_now(self, path):
        try:
            if not os.path.exists(saveslot.SAVE):
                raise saveslot.SaveError(_('No game save found.'))
            b = saveslot.read_save()
            new, _moved = leagues.put_back(b, path, self.league_events)
            saveslot.replace(new)
            leagues.forget_own(path)
        except saveslot.SaveError as e:
            messagebox.showwarning('ACR Daily', _('Your rally could not be put back: %s') % e)
            return
        self.drive_target = 'daily'
        self._render_strip()
        if self.league_view:
            self._render_leagues()
        path_txt = _('In the game: Racing › Rally › Rally Weekend › RESUME.')
        self.sub_l.configure(text=(_('Your rally has been restored. Starting the game...') + ' ') + path_txt)
        try:
            saveslot.launch_game(set_up=True)
        except OSError:
            self.sub_l.configure(text=(_('Your rally has been restored. Start the game from Steam.') + ' ') + path_txt)

    CLEAR_S, CLEAR_AFTER_S = 4.0, 30.0           # the game in its menus this long before it is closed (after a stage: a next
    MOD_GONE_S = 90.0                            # one loading looks like the menus too); the mod not heard for this long

    def _close_when_off(self, what, then):
        """_close_game_then for stages that took minutes to make: the driver may be on a stage by now, and closing the game
        there is a DNF (issue #133). Closed once it is in its main menu: not on a stage, on its results screen or in the
        Service Park. The game closed by the driver meanwhile: then() at once."""
        clear, seen, said = [None], [False], [False]

        def look():
            if not saveslot.game_running():
                then()
                return
            now, pulse = time.monotonic(), self._pulse()
            busy = self._on_stage() or self._driving() or (pulse.alive() and not pulse.in_menus())
            if busy:
                clear[0], seen[0] = None, True
                if not said[0]:
                    said[0] = True
                    waiting.note('%s: made while the game is on a stage: closed once it is in its main menu' % what)
                self.sub_l.configure(text=_('%s: the new stages are ready. The game restarts once you are back in its '
                                            'main menu.') % what)
            else:
                clear[0] = now if clear[0] is None else clear[0]
                need = self.MOD_GONE_S if not pulse.alive() and seen[0] else self.CLEAR_AFTER_S if seen[0] else self.CLEAR_S
                if now - clear[0] >= need:
                    self._close_game_then(what, then)
                    return
            self.root.after(1000, look)
        look()

    def _close_game_then(self, what, then):
        """Close the game the normal way (it saves on exit), wait for it, then call then()."""
        self._restarting = 'league'
        from . import restartwin                # (a window on top saying what happens: the game closes, the set-up,
        restartwin.open_for(self, what)         # the game started again; the user, 11 Dec 2026)
        from .communityui import quit_game
        quit_game(self)                       # (the mod asked to quit too: the close message alone opened the
        t0 = time.monotonic()                 # game's own "quit?" question, 24 Nov 2026)

        def wait():
            if not saveslot.game_running():
                self.sub_l.configure(text=_('Game closed. Setting up %s...') % what)
                self._restart_job = self.root.after(4000, lambda: (setattr(self, '_restarting', False), then()))
                return
            waited = time.monotonic() - t0
            if waited > 120:
                self._restarting = False
                self.sub_l.configure(text=_('The game did not close. Quit it from its menu, then try again.'))
                return
            if 8 < waited < 9 or 30 < waited < 31:
                quit_game(self, hard=waited > 30)
            self.sub_l.configure(text=_('Closing Assetto Corsa Rally... (%d s) If the game asks, confirm quitting.') % waited)
            self._restart_job = self.root.after(1000, wait)
        self._restart_job = self.root.after(1000, wait)

    # -------------------------------------------------------------- the loop: the event's next stage
    def _league_tick(self, f, unloaded):
        run = self.league_run
        if not run or run.get('wait') or run.get('over'):
            return
        j = run['judge']
        if self._league_restarted(run, f):
            return
        if run.get('leg_again') and f is not None and f.track:
            from .names import same_track
            if not same_track(f.track, {'track': run['leg_again'][0]}):
                run['leg_again'] = None            # (another stage: they went on)
        evs = j.feed(f, unloaded)
        evs = evs + self._watch_run(run, j, evs, run['ev'].get('rules'), f)   # (not allowed, during it: DNF, app.py)
        for e in evs:
            if e == 'start':
                run['sent'] = run['leg_again'] = None    # (the next stage under way: the last one's results left behind)
                self._league_started(run)
                self._league_live(run, f, 'live', force=True)
                self._league_field_fetch(run)      # (live splits on: the others' times on this stage)
            elif e == 'split' and j.splits:
                n = len(j.splits)
                from .app import split_title
                self._league_standing(run, split_title(j.split_at[n - 1]), j.splits[-1], n - 1, 'split')
                if hasattr(self, '_replay_tag'):   # (its replay, followed by the server: a proof of its finish)
                    st = (run['ev'].get('stages') or [{}] * (run['no'] + 1))[run['no']] or {}
                    self._replay_tag('event', 'event:%d:%d' % (run['ev']['id'], run['no']),
                                     '%s · %s' % (run['ev'].get('name') or '', leagues.ss_name(run['ev'], run['no'])), not run.get('ignore'),
                                     stageId=st.get('stageId'), carId=(run.get('car') or {}).get('id'),
                                     weather=st.get('weatherGame'), startSeconds=st.get('startSeconds'))
            elif e == 'finished':
                if hasattr(self, '_replay_end'):
                    self._replay_end('finished', j.result)
                self._league_standing(run, _('FINISH (provisional)'), (j.result or {}).get('totalMs'), None, 'finish')
                self._league_live(run, f, 'finished', force=True)
                self._league_finished(run)
            elif e in ('dnf', 'invalid'):
                if hasattr(self, '_replay_end'):
                    self._replay_end(e, j.result)
                run['wreck_at'] = 0                    # (a CAREER car: a last look as it stops; the lowest stands)
                self._league_track_wreck(run)
                self._league_live(run, f, 'dnf', force=True)
                self._league_failed(run, (j.result or {}).get('reason') or e)
        if j.state == 'running':
            self._league_track_wreck(run)
            self._league_live(run, f, 'live')

    def _league_restarted(self, run, f):
        """The stage whose time was just sent (the game's save, or its finish line: app.finish_due) started again from its results
        screen, before the next one: in a rally of several stages that throws its damage away, a cheat the game itself
        punished by saving no time (the user, 24 Nov 2026: "if someone wants to cheat - i.e. restart the stage after
        crossing the line ... in order to avoid heavy damage, then the time turns into a DNF"). -> True: the entry ended."""
        s = run.get('sent')
        if not s or f is None or not f.track or not s.get('track'):
            return False
        from .names import same_track
        if not same_track(f.track, {'track': s['track']}):
            if f.clock_ms > 0:
                run['sent'] = None                 # (another stage driven: the results were left)
            return False
        if s.get('next') and same_track(f.track, {'track': s['next']}):
            return False                           # (the next stage is the same road: a start of it is the next one)
        if s.get('legEnd') and f.clock_ms == 0:    # (back on its start line: said before a minute of it is driven, below)
            run['leg_again'] = (s['track'], leagues.ss_no(run['ev'], s['k']), leagues.ss_no(run['ev'], s['k'] + 1))
        if not (0 < f.clock_ms < s['clock'] - 2000):
            return False                           # (still on its results screen: the clock stopped at the finish)
        run['sent'] = None
        if run['ev'].get('kind') != 'live' and self._league_other_mode() is not None:
            return False                           # (the same road in Free Practice, say: the results were left, no restart)
        if not self._at_start_of(s, f):
            # another stage the game calls the same: "Alsace Forêt" is Forêt de Munster too, so ten drivers of a ranked
            # session who set off on SS3 were out for restarting SS2 (event 1040, report #778, 25 Dec 2026)
            waiting.note('%s: %s started away from SS%d\'s start line: another stage of that name, no restart' % (
                run['ev'].get('name'), f.track, leagues.ss_no(run['ev'], s['k'])))
            return False
        if s.get('legEnd'):
            # the last stage of the game's rally (a leg of a long or several-place event, leagues.legs): the game's own
            # button on its results screen loads that stage again (MicheleDalDosso, event 315, 5 Dec 2026: NEXT STAGE
            # after SS5, the end of a one-stage leg, then a DNF for a restart he never made). Nothing to leave behind
            # there: the next leg's car is the one at that counted finish (entry.damage, kept_car) or a fresh one on a
            # new day. Not counted, the entry goes on: CONTINUE on the event sets the next leg up.
            waiting.note('%s: SS%d, the end of its leg, started again in the game: not counted, no DNF' % (
                run['ev'].get('name'), leagues.ss_no(run['ev'], s['k'])))
            # (said on the timer and here while they are on it, _league_rules_alert: a driver of a ranked session drove SS5 again until
            # the turns for SS6 were gone and they were out, issue #101, 27 Dec 2026)
            run['leg_again'] = (s['track'], leagues.ss_no(run['ev'], s['k']), leagues.ss_no(run['ev'], s['k'] + 1))
            self.sub_l.configure(text=LEG_AGAIN % run['leg_again'][1:])
            return False
        run['no'] = s['k']                         # (the DNF on the stage restarted)
        run['wreck'] = None                        # (after its finish: the car as the line had it stands, not the reset one)
        waiting.note('%s: SS%d started again after its time was sent: DNF' % (run['ev'].get('name'), leagues.ss_no(run['ev'], s['k'])))
        self._league_failed(run, said("SS%d restarted after its finish: a restart doesn't count, the entry ends", leagues.ss_no(run['ev'], s['k'])))
        return True

    @staticmethod
    def _at_start_of(s, f):
        """Whether the car is where the sent stage starts (s: run['sent']) as its clock is first seen running: within
        START_NEAR_M, and what it can have driven since, 300 m at most. Its start not known: no, nobody is out on a name."""
        start = s.get('start')
        if not start:
            return False
        return math.dist((f.x, f.z), start) <= START_NEAR_M + min(300.0, f.clock_ms * 0.07)

    # -------------------------------------------------------------- live splits (the event's rules.splits)
    def _league_field_fetch(self, run):
        """At a stage's start, an event with live splits on: the others' runs on it (their live splits and stage times,
        leagues.stage_field), asked once in a thread; kept as run['field'] = (stage no, runs)."""
        run['field'] = None
        if not leagues.splits_on(run['ev']) or run.get('ignore') or not getattr(self.api, 'configured', False):
            return
        ev_id, k = run['ev']['id'], run['no']

        def go():
            try:
                r = self.api.event(ev_id) or {}
            except Exception as e:
                waiting.note('live splits of %s: %r' % (ev_id, e))
                return
            if run.get('no') == k:
                run['field'] = (k, leagues.stage_field(r.get('standings') or [], k))
        threading.Thread(target=go, daemon=True).start()

    def _league_standing(self, run, title, my_ms, split, kind):
        """Where this run stands on the stage among the event's drivers (a split, the finish), under the timer as a
        daily's: only with live splits on and the others' runs in (_league_field_fetch)."""
        field = run.get('field')
        if my_ms is None or not leagues.splits_on(run['ev']) or not field or field[0] != run['no'] \
                or not hasattr(self, 'overlay'):
            return
        from .app import FINISH_SHOW_S, SPLIT_SHOW_S
        from .standings import standing
        st = standing(field[1], self.s.get('steamId'), my_ms, split)
        if st is None or st['of'] < 2:            # (nobody else on it yet: nothing to stand against)
            return
        st['pbGap'] = None                        # (one run a stage: no "best of mine" before it)
        if kind == 'split' and not (self.s.get('overlay') or {}).get('splitWindow', True):    # (app.split_window_on)
            return
        self.overlay.show_standing(title, st)
        self.panel_until = time.monotonic() + (FINISH_SHOW_S if kind == 'finish' else SPLIT_SHOW_S)
        self.panel_slot = ('league', run['ev']['id'])

    def _league_live(self, run, f, state, force=False):
        """Where we are on the event's stage, for the website (a cup match followed live on its map): every liveSendS
        while on it, and at the start, the finish or a DNF. Not for a run that doesn't count, nor signed out."""
        if run.get('ignore') or not self.s.get('token') or not self.api.configured:
            return
        now = time.monotonic()
        if not force and now - run.get('live_at', 0) < paced(self, '/api/events/%d/live' % run['ev']['id'], self.timing('liveSendS')):
            return
        run['live_at'] = now
        j = run['judge']
        body = {'no': run['no'], 'progress': round(j.progress or 0.0, 4), 'totalMs': j.total_ms, 'state': state}
        if f is not None:
            body.update(x=round(f.x, 1), z=round(f.z, 1))
        wreck = run.get('wreck')                    # (a CAREER car: its worst on this stage, when it changed)
        if wreck is not None and wreck != run.get('wreck_sent'):
            body['wreck'] = dict(wreck)
            run['wreck_sent'] = dict(wreck)
        ev_id = run['ev']['id']
        threading.Thread(target=self.api.event_live, args=(ev_id, body), daemon=True).start()

    WRECK_LOOK_S = 1.0

    def _league_track_wreck(self, run):
        """A CAREER car on the stage: its worst so far (each part's lowest life, from the mod's ingame-damage.txt, every
        WRECK_LOOK_S), sent with the live position and with a DNF (server careerhooks.js careerDnf). A part's life only
        drops on a stage; a restart puts the car back in the game, so what was read before it stands. The first look
        is the car as the Service Park left it."""
        if run.get('ignore') or not isinstance(run['ev'].get('career'), dict):
            return
        now = time.monotonic()
        if now - run.get('wreck_at', 0) < self.WRECK_LOOK_S:
            return
        run['wreck_at'] = now
        d = ingamedrive.read_damage()
        if d is None:
            return
        w = run.get('wreck')
        w = {} if w is None else w
        for k, v in d.items():
            if k not in w or v < w[k]:
                w[k] = v
        run['wreck'] = w

    def _league_started(self, run):
        """A league stage's clock started: judged (_league_judge_start), and a run that won't count told to the server
        with why and what the app read (_league_report_ignored)."""
        run['wreck'] = run['wreck_sent'] = None      # (a CAREER car's worst: this stage's, from its start)
        run['wreck_at'] = 0
        run['ignore_code'] = run['ignore_diag'] = None
        self._league_judge_start(run)
        self.mod_files(run['ev']['stages'][run['no']], run.get('car'))      # (an event gone on with since the app started: read now)
        if run.get('ignore') and not run.get('again') and run.get('ignore_code'):
            self._league_report_ignored(run)

    def _league_report_ignored(self, run):
        """Why this stage doesn't count, with what was read (the game's settings and aids as the mod reads them, the
        save's rally), to the server (event_ignored, 0061): a driver's "my drives don't count" answered from there (the
        user, 2 Dec 2026: a driver's runs never reached the server, and why was only on their screen). Sent once, not
        queued: nothing in the event hangs on it."""
        if not self.s.get('token') or not getattr(self, 'api', None):
            return
        ev = run['ev']
        detail = dict(run.get('ignore_diag') or {})
        pulse = getattr(self, '_pulse', None)
        try:
            detail['settings'] = self.game_settings()
            if pulse is not None:
                detail['aids'], detail['dash'] = pulse().aids(), pulse().dash()
        except Exception:                          # (a reading that failed: the rest still says why)
            pass
        detail['rules'] = ev.get('rules')
        detail['car'] = (run.get('car') or {}).get('name')
        detail['inGameApp'] = getattr(self, 'ingame_app', None) is not None
        body = {'no': run['no'], 'code': run['ignore_code'], 'reason': run['ignore'],
                'detail': _jsonable(detail)}
        threading.Thread(target=self.api.league_ignored, args=(ev['id'], body), daemon=True).start()

    def _league_other_mode(self):
        """The game on another mode than a Rally Weekend, as the game mod says it (Free Practice, a Single Rally Stage,
        Time Attack: app.game_mode) -> its name, or None (a Rally Weekend, one the mod has no name for, or it can't be
        told). An event is only ever driven in its own Rally Weekend, so a run there is the driver's own: nothing of the
        event starts, changes or ends by it. Report #744 (and #714): the event's next stage practised in Free Practice
        while the app followed the event, the save still holding the event's rally at that very stage. Judged as the
        event's run, its settings (Hardcore Mode off there) ended the entry."""
        m = self.game_mode()
        return m if m in OTHER_MODES else None

    def _league_not_here(self):
        """The stage loaded isn't one ACR DAILY took the game to for the event: its rally resumed or set up by hand in
        the game's menus (app.set_up_here), or another mode of the game (_league_other_mode). Nothing there counts."""
        return self.set_up_here() is False or self._league_other_mode() is not None

    def _league_ignore_not_here(self, run):
        """The run just started isn't the event's (_league_not_here): it doesn't count, and nothing ends."""
        run['ignore'] = _("not started from ACR DAILY: this run does not count. Quit to the game's menu and click "
                          'CONTINUE on the event in ACR DAILY')
        run['ignore_short'] = _('not started from ACR DAILY')
        run['ignore_kind'] = run['ignore_code'] = 'here'       # (its button then reads CONTINUE, not DRIVE AGAIN: ig_comp)
        run['watch'] = False                       # (nor is it watched for the event's rules: app._watch_rules)
        self._league_say(_('SS%d: %s.') % (leagues.ss_no(run['ev'], run['no']), run['ignore']))

    def _league_judge_start(self, run):
        ev, k = run['ev'], run['no']
        run['known'] = None
        run['ignore'] = None
        run['missed'] = None
        run['again'] = False
        mode = self._league_other_mode() if ev.get('kind') != 'live' else None   # (ranked: any start on its stages counts)
        if mode is not None:                       # (before the save is looked at: it holds the event's rally all the same)
            run['ignore_diag'] = {'mode': mode, 'setUpHere': self.set_up_here(), 'entry': bool(ev.get('entry'))}
            waiting.note('%s: SS%d driven in another mode of the game (%s): not the event\'s run, not counted' % (
                ev.get('name'), leagues.ss_no(ev, k), mode))
            self._league_ignore_not_here(run)
            return
        changed, again = [], False
        first = leagues.opens_rally(ev, k) or not ev.get('entry')   # (nothing that counts driven yet: a run can be made again)
        p = state = err = None                     # (the save's rally, as read: for _league_report_ignored too)
        ig = run.get('ingame')                     # (its leg set up in the running game: ingamedrive.py)
        live = setup_live = ingamedrive.live_setup() if ig else None
        i = k - ig['first'] if ig else -1
        if ig and live is not None and 0 <= i < len(ig['setup']['stages']):
            # the stage as the game runs it, not the save (its first write after the DRIVE in the game still holds the
            # rally before: 20 Nov 2026): its place in the calendar and its track, weather, start, conditions
            st = ig['setup']['stages'][i]
            ok = live['index'] == i and live['track'].lower() == st['track'].lower()
            again = live['index'] < i
            p = {'done': ig['first'] + live['index']}
            changed = [x for x in ingamedrive.setup_changed(st, live) if x != 'stages'] if ok else []
            try:
                run['known'] = leagues.known(saveslot.read_save())
            except (OSError, saveslot.SaveError):
                pass
            read = True
        elif ig and live is None and ev.get('kind') == 'live':
            # a ranked session set up in the running game, its stage file not read: the save still holds the rally
            # before (its first write after a stage), so it can't tell: counted, its official time decides (an audit,
            # 21 Nov 2026: it was taken for a run outside the session's rally, a DNF)
            ok, read = False, False
        else:
            try:                                   # this stage must be driven in the event's own rally
                b = saveslot.read_save()
                run['known'] = leagues.known(b)    # the game's result of this stage will be a new one
                w = rallyweekend.read_weekend(b)
                if leagues.leg_starts(ev, k):      # (a leg's first stage: its Rally Weekend from the start, legs())
                    ok = leagues.same_calendar(w['stages'], ev, leagues.leg_of(ev, k))
                else:
                    state, p = leagues.rally_state(b, ev)
                    ok = state == 'this' and p['done'] == k
                    again = state == 'this' and p['done'] < k
                changed = leagues.changed_in_game(w, ev) if ok else []
                read = True
            except (OSError, saveslot.SaveError) as e:
                ok, read, err = False, False, str(e)[:200]
        # what the race runs now, as the game mod reads it: settings changed in the game's menu, driving aids the event
        # forbids (before SS1: the run doesn't count; later, the rally ran with them: the entry ends, as below)
        live_said = self.settings_judged(ev.get('rules')) or []
        changed = changed + [x for x in live_said if x not in changed]
        live = ev.get('kind') == 'live'
        if live and not again and read and (not ok or changed and first):
            # a ranked rally: every start on its stages counts (nobody prepares them): outside its Rally Weekend, or with
            # its settings changed in the game, a DNF, not a run that just doesn't count (liverallyui.py)
            self._lr_out(ev, k, said('SS%d driven outside the session\'s Rally Weekend', k + 1) if not ok else
                         said('the session\'s %s changed in the game', ', '.join(changed)))
            return
        if live and not read:                      # (the save not read now: counted; its official time tells later)
            ok = True
        # what this judgement went on, for a run that won't count (_league_report_ignored)
        run['ignore_diag'] = {'ok': ok, 'read': read, 'readError': err, 'changed': list(changed), 'liveSaid': live_said,
                              'inGameSetup': bool(ig), 'liveSetup': setup_live, 'setUpHere': self.set_up_here(),
                              'saveDone': p.get('done') if isinstance(p, dict) else None, 'saveState': state,
                              'entry': bool(ev.get('entry'))}
        if again:                                 # the game took its rally back: a counted stage driven again
            run['again'] = True
            run['ignore'] = _('SS%d has already been counted. Continue to SS%d') % (
                leagues.ss_no(ev, p['done']), leagues.ss_no(ev, k))
            run['ignore_short'] = _('SS%d counted already') % leagues.ss_no(ev, p['done'])
            self._league_say(_('SS%d: %s.') % (leagues.ss_no(ev, k), run['ignore']))
            return
        if not live and self.set_up_here() is False:
            # the game not taken here by ACR DAILY (its rally resumed or set up by hand in the game's menus): nothing
            # counts (21 Nov 2026)
            self._league_ignore_not_here(run)
            return
        if not ok and k and leagues.leg_starts(ev, k):
            # a long event's next leg not set up in the game yet (its rally: the leg before, or none)
            leg = leagues.leg_of(ev, k) + 1
            run['ignore'] = _('SS%d starts leg %d of the rally: this run does not count. Click CONTINUE on the event: ACR '
                              'Daily sets leg %d up in the game') % (leagues.ss_no(ev, k), leg, leg)
            run['ignore_short'] = _('leg %d not set up yet') % leg
            run['ignore_code'] = 'leg'
            self._league_say(_('SS%d: %s') % (leagues.ss_no(ev, k), run['ignore']))
            return
        if not ok:
            run['ignore'] = (_('not in the event\'s rally: this run does not count. Click DRIVE AGAIN on the event')
                             if getattr(self, 'ingame_app', None) is not None else
                             _('not in the event\'s rally: this run does not count (click DRIVE AGAIN on the event, then '
                               'Rally Weekend › Resume)'))
            run['ignore_short'] = _('not the event\'s rally')
            run['ignore_code'] = 'rally'
            self._league_say(_('SS%d: %s') % (leagues.ss_no(ev, k), run['ignore']))
            return
        if changed and first and all(x in leagues.AID_NAMES.values() for x in changed):
            # driving aids on that the event forbids (the player's own settings: DRIVE can't set them)
            run['ignore'] = (_("driving aids not allowed in this event (%s): this run does not count. Switch them off in "
                               "the game's Driving Assists") % ', '.join(_(x) for x in changed))
            run['ignore_short'] = _('driving aids not allowed')
            run['ignore_code'] = 'aids'
            self._league_say(_('SS%d: %s.') % (leagues.ss_no(ev, k), run['ignore']))
            return
        if changed and first:
            # changed in the game's menus before the rally started: nothing counts yet, set it up again
            run['ignore'] = (_('the event\'s %s changed in the game\'s menus: this run does not count. Click DRIVE AGAIN on '
                             'the event: ACR Daily sets it up afresh') % ', '.join(_(x) for x in changed))
            run['ignore_short'] = _('%s changed in the game') % ', '.join(_(x) for x in changed)
            run['ignore_code'] = 'settings'
            self._league_say(_('SS%d: %s.') % (leagues.ss_no(ev, k), run['ignore']))
            return
        if changed:                                # the rally ran with other settings: the entry ends
            self._league_failed(run, said('the event\'s %s changed in the game', ', '.join(changed)))
            return
        # the server keeps each stage's first start: a stage started again (after the app was closed during it, say)
        # ends the entry, as a restart does. `at` (when this start was) tells it this same start sent again (a send
        # retried after the server had it) from a second one
        at = run['judge'].started_ms
        # a ranked rally's session: the start on the server's clock too, for its turn to judge (liverallyui.py)
        server_at = self._lr_server_ms(at) if ev.get('kind') == 'live' and at is not None else None
        live = {'serverAt': server_at} if server_at is not None else {}
        if not ev.get('entry'):
            ev['entry'] = {'status': 'running', 'done': 0, 'totalMs': 0, 'car': run['car']['name'], 'reason': ''}
            self._league_send(dict({'kind': 'start', 'eventId': ev['id'], 'car': run['car']['name'], 'at': at}, **live))
            if run.get('repairs'):                   # (SS1's service park, paid once the entry is there)
                self._league_send(run.pop('repairs'))
        else:
            # (SS1 of a career rally after its shakedown: the career starts there, in this car)
            mine = {'car': run['car']['name']} if ev.get('career') and k == leagues.shakedown_of(ev) else {}
            self._league_send(dict({'kind': 'begin', 'eventId': ev['id'], 'no': k, 'at': at}, **live, **mine))
            run['begun'] = k
            if k == leagues.shakedown_of(ev) and run.get('repairs'):
                self._league_send(run.pop('repairs'))
        if leagues.ss_no(ev, k):
            self.sub_l.configure(text=_('%s · SS%d of %d LIVE') % (ev['name'], leagues.ss_no(ev, k),
                                                                  len(ev['stages']) - leagues.shakedown_of(ev)))
        else:
            self.sub_l.configure(text=_('%s · Shakedown LIVE') % ev['name'])

    def _league_finished(self, run):
        if run['ignore']:
            self._league_rearm(run)
            return
        ev, k = run['ev'], run['no']
        self._lr_finished(ev, k)                   # a ranked rally's session: the next stage's queue, now (liverallyui.py)
        r = dict(run['judge'].result)
        if run.get('camera_checked'):
            r['cameraChecked'] = True
        files = self.mod_files(ev['stages'][k], run.get('car'))
        if files:                                  # (a mod's stage or car: which files they were, modprint.py)
            r['modFiles'] = files
        # the car as it crossed the line (the game mod keeps it from the line on: drive.lua, and puts it on the next
        # stage's car itself at NEXT STAGE, tyres and all): sent with the stage, so after a crash of the game past the
        # line the event goes on with this car (leagues.recover)
        dmg = ingamedrive.read_damage()
        if dmg is not None:
            r['damage'] = dmg
            if dmg:
                waiting.note('league:%d:%d: the car at the finish: %s' % (ev['id'], k, ', '.join(
                    '%s %g' % (p, v) for p, v in sorted(dmg.items()))))
        # the whole car at the line too (body, panels, scratches, lights, wear, tyres), kept on this PC: the next stage
        # set up again from here gets it all, not only the parts' life points (leagues.keep_car)
        whole = ingamedrive.read_finish_car()
        try:                                       # (its setup at the line, for SETUPS' SHARE MY SETUP: setups.py)
            from . import setups
            setups.remember(run['car']['id'], ev['stages'][k].get('stageId'))
        except Exception:
            pass
        if whole is not None:
            if leagues.keep_car(ev['id'], k, whole):
                waiting.note('league:%d:%d: the whole car at the finish kept' % (ev['id'], k))
            z = leagues.pack_car(whole)                 # (and to the server with the stage: any PC can go on with it)
            if z:
                r['carState'] = z
        w = run['wait'] = {'id': 'league:%d:%d:%s' % (ev['id'], k, r.get('startedAt')), 'result': r, 'no': k,
                           'until': time.time() + OFFICIAL_WAIT_S, 'closed': 0, 'other': None,
                           'watch': saveslot.SaveWatch()}
        # (the post-race interview: not from the finish line any more, a penalty can still come after it, the user,
        # 2 Dec 2026; offered once the stage's result is on the server: _league_stage_done)
        ig = run.get('ingame')                     # (set up in the running game: judged on the stage as it ran)
        live = ingamedrive.live_setup() if ig else None
        i = k - ig['first'] if ig else -1
        if ig and live is not None and 0 <= i < len(ig['setup']['stages']) and live['index'] == i:
            w['ingameChanged'] = ingamedrive.setup_changed(ig['setup']['stages'][i], live)
            waiting.note('%s: set up in the game; the stage as the game runs it: %r; changed: %s' % (
                w['id'], live, ', '.join(w['ingameChanged']) or 'nothing'))
        elif not ig and self._league_as_set_up(run):
            w['asSetUp'] = True
        pen = self._live_penalty() if hasattr(self, '_live_penalty') else None
        if pen is not None:                        # the game's penalties at the finish line (app._await_official)
            w['live'] = {'penaltyMs': pen[0], 'dq': pen[1], 'at': time.time()}
            w['track'] = ev['stages'][k].get('track')
            waiting.note('%s: the game\'s penalties at the finish: %d ms%s' % (w['id'], pen[0], ', disqualified' if pen[1] else ''))
        try:                                       # on disk too: closing the app loses nothing (waiting.py)
            waiting.add({'id': w['id'], 'kind': 'league', 'eventId': ev['id'], 'no': k, 'stageId': ev['stages'][k]['stageId'],
                         'carId': run['car']['id'], 'result': r, 'until': w['until'],
                         # (the time at the finish line, for a result the game never saves: lost with the app till 0.2.36,
                         # a finished SS2 a DNF after the app had crashed meanwhile, issue #219)
                         **{x: w[x] for x in ('live', 'track', 'ingameChanged', 'asSetUp') if x in w},
                         'known': leagues.known_to_json(run['known']) if run['known'] is not None else None,
                         'event': {'name': ev['name'], 'rules': ev.get('rules'),
                                   'stages': [{x: s.get(x) for x in ('stageId', 'weatherGame', 'startSeconds', 'day', 'service',
                                                               'leg', 'shakedown', 'road')
                                               if x in s or x not in ('leg', 'shakedown', 'road')}
                                              for s in ev['stages']]}})
        except (OSError, TypeError, ValueError):
            pass
        self._league_say(_('SS%d finished. %s') % (leagues.ss_no(ev, k), waiting.HINT))
        self.root.after(OFFICIAL_CHECK_MS, self._league_check_official)

    def _league_as_set_up(self, run):
        """A stage just finished whose rally DRIVE set up through the game's save (the game closed then): was it the event's, as the game
        ran it? Judged so at its start on the save (_league_judge_start), and its weather, time and road now on the stage itself (the
        mod's: ingamedrive.live_setup). Its time at the finish line can then stand in for a result the game never saves, as one set up
        in the running game does (the same freeze was a DNF until a replay took it back, tried in the game 1 Jan 2027, issue #101)."""
        d, ev, k = run.get('ignore_diag') or {}, run['ev'], run['no']
        if not (d.get('ok') and d.get('read')) or d.get('changed'):
            return False
        live = ingamedrive.live_setup()
        if live is None:
            return False
        try:
            leg = leagues.leg_of(ev, k)
            st = ingamedrive.setup_of(leagues.calendar(ev, leg, start=k), run['car']['id'], ev.get('rules'), tail=True)['stages'][0]
        except (saveslot.SaveError, KeyError, ValueError, IndexError, TypeError):
            return False
        # (its place in the game's rally: that leg's, set up from its start or from a later stage)
        changed = ingamedrive.setup_changed(st, live) if 0 <= live['index'] <= k - leagues.legs(ev)[leg][0] else ['stages']
        waiting.note('league:%d:%d: set up through the save; the stage as the game runs it: %r; changed: %s' % (
            ev['id'], k, live, ', '.join(changed) or 'nothing'))
        return not changed

    def _league_wait_step(self, b, w, ev, stage_id, car_id, known):
        """One look at the game's save (b) for a league stage waiting for its official result. w: {'result', 'until',
        'closed', 'other'}, updated; ev: the event (its rules and stages). -> ('stage', the game's result), ('dnf', why)
        or None: still waiting."""
        tag = w.get('id') or 'league'
        if b is not None:
            waiting.note('%s: save read; %s' % (tag, rallyweekend.describe(b, stage_id, car_id)))
        out = w.get('found')                       # (found in an earlier save: waiting for the mod's save after it)
        if out is None:
            out = self._league_match(b, w, ev, stage_id, car_id, known)
            if out and out[0] == 'stage':
                w['found'], w['foundAt'] = out, time.time()
        if out:
            if out[0] == 'stage' and self._league_stop_wait(b, w, ev):
                return None
            return out
        out = self._league_at_finish(w)
        if out:
            return out
        gw = self._game_watch_on()
        if gw is not None:
            gw.process(saveslot.game_pids)           # (gamewatch.py: for the report if the game loses this result)
        w['closed'] = 0 if saveslot.game_running() else w['closed'] + 1
        if not w['closed']:
            self._league_unsaved(w, ev)
        menus = self.back_in_menus(w) if hasattr(self, 'back_in_menus') else False
        if w['closed'] >= 3 or menus or time.time() > w['until']:
            last = saveslot.read_save_now()        # a last look at the save as it is now (app.py: _check_official)
            waiting.note('%s: last look: %s' % (tag, rallyweekend.describe(last, stage_id, car_id)))
            out = self._league_match(last, w, ev, stage_id, car_id, known)
            if out:
                return out
            why = (said('the game saved %s, not this stage\'s time', fmt_ms(round(w['other']['time'] * 1000)))
                   if w['other'] else said('the game closed before saving its official result') if w['closed'] >= 3
                   else said('left from the results screen: the game didn\'t save it') if menus
                   else said('no official result from the game'))
            live = None if w['other'] or not hasattr(self, '_live_result') else self._live_result(w)
            if live and live != 'dq':           # (the time the game gave it at the finish line, as app._check_official)
                waiting.note('%s: %s; the time at the finish line counts: %.3f +%g' % (tag, why, live['time'], live['penalty']))
                w['result']['officialSource'] = 'finish'
                return 'stage', live
            waiting.note('%s: DNF: %s' % (tag, why))
            w['lost'] = not w['other']             # the game saved nothing of it: its log goes to the admin (gamelog.py)
            return 'dnf', why
        return None

    UNSAVED_S = (60.0, 180.0, 600.0)     # after the finish, the game's result still not saved: said this long after it

    def _league_unsaved(self, w, ev):
        """A finished stage the game hasn't saved yet, the game still open: said over the results screen and in the app
        before the driver closes it (issue #219: closed ten minutes after the finish, nothing saved, a DNF). Not when the
        time at the finish line can stand in for it (app._live_result)."""
        if w.get('live') is not None and (w.get('ingameChanged') == [] or w.get('asSetUp')):
            return
        r = w.get('result') or {}
        done = (r.get('startedAt') or 0) + (r.get('clockMs') or 0) / 1000.0
        n = w.get('unsaid', 0)
        if not r.get('startedAt') or n >= len(self.UNSAVED_S) or time.time() - done < self.UNSAVED_S[n]:
            return
        w['unsaid'] = max(k + 1 for k, s in enumerate(self.UNSAVED_S) if time.time() - done >= s)   # (one word for those gone by)
        text = _("SS%d isn't saved yet. Leave the results screen with its own button before you close the game.") % leagues.ss_no(
            ev, w['no'])
        waiting.note('%s: not saved by the game %.0f s after the finish: said' % (w.get('id'), time.time() - done))
        self._league_say(text)
        ig = getattr(self, 'ingame_app', None)
        if ig is not None:
            ig.flash(text, 12.0, low=True)

    def _league_stop_wait(self, b, w, ev):
        """The stage's official result is in: is the game's own NEXT STAGE save of it still to come (the mod makes it on
        the results screen, stopsave.lua)? Once it is in the save b, the rally as the game saved it goes with the
        stage's car (_league_keep_game). -> True: wait a moment more; False: send now."""
        k, eid = w.get('no'), ev.get('id', w.get('eventId'))   # (a wait the app kept on disk: its eventId)
        if k is None or eid is None or w.get('stopDone') or not ev.get('stages'):
            return False
        a, end = leagues.legs(ev)[leagues.leg_of(ev, k)]
        if k + 1 >= end:                           # (the last stage of the game's rally: the game ends it, no save)
            return False
        if b is not None:
            try:
                state, p = leagues.rally_state(b, ev)
                got = rallyweekend.rally_entry(b) if state == 'this' and p['done'] == k + 1 else None
            except saveslot.SaveError:
                got = None
            if got:
                w['stopDone'] = True
                self._league_keep_game(w, eid, k, got[1])
                return False
        st = ingamedrive.read_stop_save()
        if not (st and st.get('ready')):           # (an older mod, or a game update turned it off)
            return False
        if time.time() - w.get('foundAt', 0) < STOP_WAIT_S:
            return True
        waiting.note('%s: the game\'s save on the results screen did not come: sent without it' % w.get('id'))
        w['stopDone'] = True
        return False

    def _league_keep_game(self, w, event_id, k, entry):
        """The rally as the game saved it on SS k+1's results screen (its whole entry: progress, times, the car as the
        game serializes it, windscreen cracks and all) kept with the stage's car on this PC and sent with it: DRIVE on
        another PC, or after the game lost its rally, puts it back as it was (leagues.plan 'restore')."""
        import base64
        whole = leagues.kept_car(event_id, k)
        if whole is None:
            waiting.note('%s: the game\'s save on the results screen found, no car at the finish to keep it with' % w.get('id'))
            return
        whole = dict(whole, game={'done': k + 1, 'entry': base64.b64encode(entry).decode('ascii')})
        leagues.keep_car(event_id, k, whole)
        z = leagues.pack_car(whole)
        if z and len(z) <= leagues.CAR_STATE_MAX:
            w['result']['carState'] = z
        waiting.note('%s: the game\'s own save of SS%d on its results screen kept (%d bytes)%s' % (
            w.get('id'), k + 1, len(entry), ', sent with the stage' if z and len(z) <= leagues.CAR_STATE_MAX else ''))

    def _league_at_finish(self, w):
        """The stage's time at the finish line (its clock + the game's penalties, as the mod read them: app._live_result),
        for a stage the game saved no result of (its save is read first: app.finish_due says when). Penalties given
        after the line are read until then. -> ('stage', result), ('dnf', why) or None (not yet / can't)."""
        if w.get('live') is None or w.get('other') or not hasattr(self, '_left_stage'):
            return None
        from .app import finish_due
        if self._still_there(w):
            more = self._live_penalty()
            if more is not None and (more[0] > w['live']['penaltyMs'] or more[1] and not w['live']['dq']):
                w['live'].update(penaltyMs=max(more[0], w['live']['penaltyMs']), dq=bool(w['live']['dq'] or more[1]))
                waiting.update(w.get('id'), live=w['live'])
                waiting.note('%s: the game\'s penalties after the finish: %d ms' % (w.get('id'), w['live']['penaltyMs']))
        # (only where the game saved none: its save, read first, has the penalties after the line in it; the user,
        # 29 Nov 2026. The stage left a moment, or the game still on it FINISH_FALLBACK_S: frozen, issue #101; a game
        # left on its results screen 21 minutes lost a championship's SS2, report #559)
        # (its own watch, or the one for the runs that waited when the app closed: _league_restored)
        if not finish_due(w, self._left_stage(w, w.get('track')), w.get('watch') or getattr(self, '_restored_watch', None)):
            return None
        live = self._live_result(w)
        if live == 'dq':
            waiting.note('%s: DNF: disqualified by the game (at the finish line)' % w.get('id'))
            return 'dnf', said('disqualified by the game')
        if not live:
            return None
        waiting.note('%s: the stage left; the time at the finish line counts: %.3f +%g' % (
            w.get('id'), live['time'], live['penalty']))
        w['result']['officialSource'] = 'finish'
        self._saved_at = time.monotonic()
        return 'stage', live

    def _league_match(self, b, w, ev, stage_id, car_id, known):
        """The stage's result in the save b -> ('stage', o), ('dnf', why) if the event's settings changed in the game,
        or None (w['other']: a new result with another time). A result that was in the save at the start still counts
        when its time is the app's to OFFICIAL_SAME_MS (app.py: _official_match)."""
        if not b:
            return None
        r = w['result']
        o = leagues.official(b, stage_id, car_id, known or set())
        if not (o and abs(o['time'] * 1000 - r['clockMs']) <= OFFICIAL_CLOCK_MS):
            same = rallyweekend.official(b, stage_id, car_id, clock_ms=r['clockMs'], tol_ms=OFFICIAL_SAME_MS)
            if not same:
                w['other'] = o or w['other']
                return None
            o = same
        if w.get('ingameChanged') is not None:     # (set up in the running game: the stage as the game ran it)
            changed = list(w['ingameChanged'])
        else:
            try:                                   # the save written with the result: still the event's settings?
                changed = leagues.changed_in_game(rallyweekend.read_weekend(b), ev)
            except saveslot.SaveError:
                changed = []
            if 'stages' in changed:
                # its calendar not the event's: the game's doing after the line, not its menus (none mid-rally: the
                # stage's start was judged on the event's calendar, _league_judge_start). The game moved on past a
                # rally's last stage and loaded it again (issue #109; tomi.adam, event 596, SS4 of 4, 10 Dec 2026: a
                # DNF "stages changed", its finish real). That save holds another rally: nothing judged from it
                waiting.note('%s: the result found in a save whose calendar isn\'t the event\'s (the game moved on): '
                             'counted' % (w.get('id') or 'league'))
                changed = []
        waiting.note('%s: the game\'s result found: %.3f +%g%s' % (w.get('id') or 'league', o['time'], o['penalty'],
                                                                   ' (settings changed)' if changed else ''))
        if not changed:
            self._saved_at = time.monotonic()     # (the timer window: saved, in green, for a moment: app._render_saving)
        return ('dnf', said('the event\'s %s changed in the game', ', '.join(changed))) if changed else ('stage', o)

    def _league_check_official(self):
        """Every OFFICIAL_CHECK_MS while the stage just driven waits: its result in the game's save yet? (Read only
        once the game has written it: saveslot.SaveWatch.)"""
        run = self.league_run
        if not run or not run.get('wait'):
            return
        w, ev, k = run['wait'], run['ev'], run['no']
        watch = w.setdefault('watch', saveslot.SaveWatch())
        out = self._league_wait_step(watch.look(), w, ev, ev['stages'][k]['stageId'], run['car']['id'], run['known'])
        if out is None:
            self.root.after(OFFICIAL_CHECK_MS, self._league_check_official)
            return
        waiting.remove(w.get('id'))
        if out[0] == 'stage':
            self._league_stage_done(run, out[1])
        else:
            run['wait'] = None
            self._league_failed(run, out[1])
            if w.get('lost'):
                self._league_game_log(ev['id'], ev['name'], k, ev['stages'][k]['stageId'], run['car']['id'], w, out[1])

    def _league_send_stage(self, event_id, k, r, o):
        """Send stage k of an event with the game's own result o (and keep it in results.jsonl). -> (time, penalty) ms."""
        time_ms, pen_ms = int(round(o['time'] * 1000)), int(round(o['penalty'] * 1000))
        item = {'kind': 'stage', 'eventId': event_id, 'no': k, 'timeMs': time_ms, 'penaltyMs': pen_ms,
                'splitsMs': [int(round(t * 1000)) for t in o['splits']], 'startedAt': r.get('startedAt'),
                # (the app's own splits, at the route's fractions: the others' live splits on this stage)
                'liveSplitsMs': [int(x) for x in (r.get('splits') or []) if isinstance(x, (int, float))],
                'clockMs': r.get('clockMs'), 'resets': r.get('resets')}
        if isinstance(r.get('damage'), dict):      # (the car at the finish line: the server keeps it for the next stage)
            item['damage'] = r['damage']
        if isinstance(r.get('carState'), str):     # (all of it: the server keeps the last one with the entry)
            item['carState'] = r['carState']
        if r.get('cameraChecked'):
            item['cameraChecked'] = True
        if r.get('modFiles'):
            item['modFiles'] = r['modFiles']
        self._league_send(item)
        kept = {x: y for x, y in r.items() if x != 'carState'}   # (results.jsonl: not 4 KB more each stage)
        settings.append_result(dict(kept, challengeId='league:%d:%d' % (event_id, k), official={'timeMs': time_ms, 'penaltyMs': pen_ms},
                                    totalMs=time_ms + pen_ms))
        return time_ms, pen_ms

    def _league_resume_waiting(self):
        """League stages left waiting for the game's official result when the app last closed: looked for again."""
        if self._league_restored:
            x = self._league_restored[0]
            self._league_say(_('%s: SS%d is still waiting for the game\'s official time: looking for it in the '
                               'game\'s save. %s') % (x['event'].get('name') or _('League event'),
                                                     leagues.ss_no(x['event'], x['no']), waiting.HINT))
            self._restored_watch = saveslot.SaveWatch()
            self.root.after(OFFICIAL_CHECK_MS, self._league_check_restored)

    def _league_check_restored(self):
        """Every OFFICIAL_CHECK_MS while such stages wait: sent with the game's result as if the app had stayed open
        (or a DNF, saying why); following the event goes on from there (CONTINUE, or the autofollow)."""
        if getattr(self, '_restored_watch', None) is None:
            self._restored_watch = saveslot.SaveWatch()
        b = self._restored_watch.look()
        for x in list(self._league_restored):
            out = self._league_wait_step(b, x, x['event'], x['stageId'], x['carId'], x['known'])
            if out is None:
                continue
            self._league_restored.remove(x)
            waiting.remove(x['id'])
            name, k = x['event'].get('name') or _('League event'), x['no']
            if out[0] == 'stage':
                t, p = self._league_send_stage(x['eventId'], k, x['result'], out[1])
                self._league_say(_('%s · SS%d: %s + %d s (official), sent. CONTINUE on the event goes on from '
                                   'there.') % (name, leagues.ss_no(x['event'], k), fmt_ms(t), round(p / 1000)))
                if leagues.ss_no(x['event'], k):         # (its comment, as with the app open all along; not the shakedown's)
                    no = leagues.ss_no(x['event'], k)
                    self.offer_comment('event:%d/%d' % (x['eventId'], k), '%s · SS%d · %s' % (name, no, fmt_ms(t + p)),
                                       x['event'].get('kind') or 'league', 'SS%d' % no, title=_('SS%d FINISHED') % no,
                                       mode=x['event'].get('commentsMode'))
            else:
                dnf = {'kind': 'dnf', 'eventId': x['eventId'], 'no': k, 'reason': out[1]}
                if isinstance((x.get('result') or {}).get('startedAt'), (int, float)):
                    dnf['startedAt'] = x['result']['startedAt']   # (a run from before the stewards took its DNF back: #229)
                if isinstance((x.get('result') or {}).get('damage'), dict):
                    dnf['damage'] = x['result']['damage']   # (kept for a DNF the stewards take back)
                if isinstance((x.get('result') or {}).get('carState'), str):
                    dnf['carState'] = x['result']['carState']
                self._league_send(dnf)
                if leagues.ss_no(x['event'], k):
                    self.sub_l.configure(text=_('%s: DNF on SS%d (%s).') % (name, leagues.ss_no(x['event'], k), local(out[1])))
                else:                                    # (the shakedown: on to SS1, no DNF of the rally)
                    self.sub_l.configure(text=self._shaken_text(name, local(out[1])))
                if x.get('lost'):
                    self._league_game_log(x['eventId'], name, k, x['stageId'], x['carId'], x, out[1])
        if self._league_restored:
            self.root.after(OFFICIAL_CHECK_MS, self._league_check_restored)

    def _league_game_log(self, event_id, name, k, stage_id, car_id, w, why):
        """A league, 1V1 or cup stage the game didn't save the result of: the game's log goes to the admin (app.py
        _send_game_log, gamelog.py). w: its wait ({'id', 'result'})."""
        api = getattr(self, 'api', None)
        if api is None:
            return
        try:
            kind = next((e.get('kind') for e in (getattr(self, 'league_events', None) or [])
                         if e.get('id') == event_id), None)
            r = w.get('result') or {}
            gamelog.send(api, [{'id': w.get('id') or 'league', 'what': '%s · SS%d' % (name, k + 1), 'stage': stage_id,
                                'car': car_id, 'startedAt': r.get('startedAt'), 'clockMs': r.get('clockMs'),
                                'why': str(why)}],
                         {'h2h': '1v1', 'cup': 'cup'}.get(kind, 'league'), '%s/e/%d' % (api.site, event_id),
                         self._game_log_context(), on_sent=self._game_log_sent, watch=self._game_watch_seen())
        except Exception:                          # (a report never holds up the waits)
            import traceback
            traceback.print_exc()

    def _league_stage_done(self, run, o):
        ev, k, r = run['ev'], run['no'], run['wait']['result']
        run['wait'] = None
        if not r.get('modFiles'):                  # (still being read at the finish)
            r['modFiles'] = self.mod_files(ev['stages'][k], run.get('car'))
        time_ms, pen_ms = self._league_send_stage(ev['id'], k, r, o)
        name = leagues.ss_name(ev, k)
        done = '%s · %s' % (name, fmt_ms(time_ms + pen_ms))
        if k < leagues.shakedown_of(ev):
            self._notify(True, _('Official time saved'), '%s · %s' % (ev['name'], done))
            self._league_shaken(run, k, r, _('%s: shakedown completed in %s. Its time and damage do not count. '
                                             'Next: SS1 %s. Click CONTINUE on the event.') % (
                ev['name'], fmt_ms(time_ms + pen_ms), ev['stages'][k + 1]['name']))
            return
        no = leagues.ss_no(ev, k)
        if k + 1 < len(ev['stages']) and leagues.leg_starts(ev, k + 1):
            # (the game goes to its main menu here, as at a rally's end: say that this one goes on, issue #125)
            done += ' · ' + _('Next: leg %d · CONTINUE on the event') % (leagues.leg_of(ev, k + 1) + 1)
        self._notify(True, _('Official time saved'), '%s · %s' % (ev['name'], done))
        # a comment on the stage, for whoever runs the event: its card pops up (commentui.py; sent after the stage's result)
        self.offer_comment('event:%d/%d' % (ev['id'], k), '%s · %s' % (ev['name'], done),
                           ev.get('kind') or 'league', 'SS%d' % no, title=_('SS%d FINISHED') % no,
                           mode=ev.get('commentsMode'))
        # (several classes, split by class: my place in mine, on the stage and after it; not when one table, #119)
        if len(ev.get('carClasses') or ()) > 1 and ev.get('byClass') is not False:
            self._league_class_after(ev, k, '%s · %s' % (ev['name'], done))
        e = ev['entry'] = ev.get('entry') or {'status': 'running', 'done': 0, 'totalMs': 0}
        e['done'], e['totalMs'] = k + 1, (e.get('totalMs') or 0) + time_ms + pen_ms
        n = len(ev['stages'])
        if k + 1 >= n:
            e['status'] = 'finished'
            run['over'] = True
            self.drive_target = 'daily'
            self.sub_l.configure(text=_('%s finished: %s (SS%d: %s + %d s).') % (
                ev['name'], fmt_ms(e['totalMs']), no, fmt_ms(time_ms), round(pen_ms / 1000)))
        else:
            run['no'] = k + 1
            start = tuple(run['judge'].route.points[0][:2])        # (where the stage just driven starts)
            run['judge'] = Judge(leagues.stage_ch(ev, k + 1, run['car']))
            # (its time sent at the finish line: the stage started again from its results screen before the next is a
            # restart to leave its damage behind, a DNF: _league_restarted)
            run['sent'] = {'k': k, 'track': ev['stages'][k].get('track'), 'clock': r.get('clockMs') or 0, 'start': start,
                           'next': ev['stages'][k + 1].get('track'), 'legEnd': leagues.leg_starts(ev, k + 1)}
            if leagues.leg_starts(ev, k + 1):      # a long event: its leg over in the game, the next one set up by CONTINUE
                leg = leagues.leg_of(ev, k + 1) + 1
                run['new_leg'] = leg
                self.sub_l.configure(text=_('SS%d: %s + %d s (official). Leg %d of the rally is done. Next: SS%d %s, in leg '
                                            '%d: click CONTINUE on the event, ACR Daily sets it up in the game.')
                                     % (no, fmt_ms(time_ms), round(pen_ms / 1000), leg - 1, no + 1,
                                        ev['stages'][k + 1]['name'], leg))
            elif getattr(self, 'ingame_app', None) is not None:   # (0.2: back to it by CONTINUE here, never by hand)
                self.sub_l.configure(text=_('SS%d: %s + %d s (official). Next: SS%d %s. NEXT STAGE in the game, or stop '
                                            'and come back before the event closes: CONTINUE on the event.') % (
                                                no, fmt_ms(time_ms), round(pen_ms / 1000), no + 1, ev['stages'][k + 1]['name']))
            else:
                self.sub_l.configure(text=_('SS%d: %s + %d s (official). Next: SS%d %s. Go on in the game, or stop and come '
                                            'back before the event closes (Rally Weekend › Resume).') % (
                                                no, fmt_ms(time_ms), round(pen_ms / 1000), no + 1, ev['stages'][k + 1]['name'])
                                     + ' ' + STOP_HINT)
        self._render_leagues()

    CLASS_WAITS_S = (3, 6, 12, 24)               # (the stage's result on its way to the server: asked again)

    def _league_class_after(self, ev, k, what):
        """A multi-class event's stage k just sent: my place in my class on it and after it (the server's standings,
        leagues.js clsPos / clsCumPos; issue #119, giogas_02: "class standings at each stage's end"), said on the
        stage's card in the game (the interview's line, questionnaire.offer) and under the app's status."""
        me = self.s.get('steamId')
        api = getattr(self, 'api', None)
        if not me or api is None:
            return

        def go():
            for wait in self.CLASS_WAITS_S:
                time.sleep(wait)
                try:
                    d = api.event(ev['id']) or {}
                except Exception:
                    continue
                line = class_line(d.get('event') or d, me, k)
                if line:
                    _c().ui(self.root, said_it, line)
                    return

        def said_it(line):
            self.offer_comment('event:%d/%d' % (ev['id'], k), '%s · %s' % (what, line), ev.get('kind') or 'league',
                               'SS%d' % leagues.ss_no(ev, k), title=_('SS%d FINISHED') % leagues.ss_no(ev, k), mode=ev.get('commentsMode'))
            cur = self.sub_l.cget('text') if hasattr(self, 'sub_l') else ''
            if line not in cur:
                self.sub_l.configure(text=('%s  ·  %s' % (cur, line)) if cur else line)
        threading.Thread(target=go, daemon=True, name='class-place').start()

    def _league_rearm(self, run):
        """A run that didn't count (outside the event's rally, or its set-up changed in the game): the same stage again.
        Why it didn't count stays on the timer window and the event's button reads DRIVE AGAIN (missed) until the next
        start, so it isn't taken for a run that counted."""
        if run.get('ignore') and not run.get('again'):   # (a counted stage driven again: nothing missed)
            run['missed'], run['missed_short'] = run['ignore'], run.get('ignore_short') or _('did not count')
            run['missed_kind'] = run.get('ignore_kind')
            self._render_leagues()
        run['judge'] = Judge(leagues.stage_ch(run['ev'], run['no'], run['car']))
        run['ignore'] = run['ignore_kind'] = None

    def _league_failed(self, run, reason):
        if run.get('ignore'):
            self._league_rearm(run)
            return
        if not (run['ev'].get('entry')):            # never started (e.g. invalid before the start): nothing to end
            self._league_rearm(run)
            self.sub_l.configure(text=_('Not started: %s') % local(reason))
            return
        if run['no'] < leagues.shakedown_of(run['ev']):   # (the shakedown: nothing ends, SS1 is next)
            self._league_send({'kind': 'dnf', 'eventId': run['ev']['id'], 'no': run['no'], 'reason': reason})
            text = self._shaken_text(run['ev']['name'], local(reason))
            self._notify(False, _('Shakedown over'), text)
            self._league_shaken(run, run['no'], (run.get('wait') or {}).get('result') or run['judge'].result or {}, text)
            return
        res = (run.get('wait') or {}).get('result') or {}
        if (run.get('wait') or {}).get('id'):       # (its DNF is sent here: not once more at the app's next start, #229)
            waiting.remove(run['wait']['id'])
        self._league_dnf_entry(run['ev'], reason, run['no'], damage=res.get('damage'), car_state=res.get('carState'),
                               wreck=run.get('wreck'))
        no = leagues.ss_no(run['ev'], run['no'])
        self._notify(False, _('DNF'), '%s · SS%d: %s' % (run['ev']['name'], no, local(reason)))
        ev = run['ev']                              # a comment on the stage it ended on (commentui.py)
        self.offer_comment('event:%d/%d' % (ev['id'], run['no']), '%s · SS%d · %s' % (ev['name'], no, _('DNF')),
                           ev.get('kind') or 'league', 'SS%d' % (no), title='SS%d %s' % (no, _('DNF')),
                           mode=ev.get('commentsMode'))
        run['over'] = True
        self.drive_target = 'daily'
        self.sub_l.configure(text=_('%s: DNF on SS%d (%s).') % (run['ev']['name'], no, local(reason)))

    @staticmethod
    def _shaken_text(name, why):
        return _('%s: shakedown completed (%s). Its time and damage do not count. Next: SS1. Click CONTINUE on '
                 'the event.') % (
            name, why)

    def _league_shaken(self, run, k, r, text):
        """The shakedown behind the driver, finished or not (the server has been told): the entry goes on to SS1, which
        CONTINUE sets up in the game as a rally of its own (leagues.legs)."""
        ev = run['ev']
        e = ev['entry'] = ev.get('entry') or {'status': 'running', 'done': 0, 'totalMs': 0}
        e['done'] = max(k + 1, e.get('done', 0))
        run['wait'] = run['wreck'] = None
        run['no'] = k + 1
        run['judge'] = Judge(leagues.stage_ch(ev, k + 1, run['car']))
        run['sent'] = {'k': k, 'track': ev['stages'][k].get('track'), 'clock': r.get('clockMs') or 0,
                       'next': ev['stages'][k + 1].get('track'), 'legEnd': True}
        run['new_leg'] = leagues.leg_of(ev, k + 1) + 1
        self.sub_l.configure(text=text)
        self._render_leagues()

    def _league_server_dnf(self, eid, reason):
        """The server ended the entry (a stage started a second time): stop following the event."""
        run = self.league_run
        if run and run['ev']['id'] == eid and not run.get('over'):
            run['over'] = True
            if run.get('wait'):
                waiting.remove(run['wait'].get('id'))
            run['wait'] = None
            self.drive_target = 'daily'
            self.sub_l.configure(text=_('%s: DNF (%s). The first start of each stage is the one that counts.')
                                 % (run['ev']['name'], local(reason)))
        ev = self._league_event(eid)
        if ev:
            ev['entry'] = dict(ev.get('entry') or {'done': 0, 'totalMs': 0}, status='dnf', reason=reason)
        self._render_leagues()

    def _budget_refused(self, eid, reason):
        """The server took no entry: the team couldn't pay this car's (a team-mate took the last credits meanwhile)."""
        run = self.league_run
        if run and run['ev']['id'] == eid and not run.get('over'):
            run['over'] = True
            self.drive_target = 'daily'
        ev = self._league_event(eid)
        name = ev['name'] if ev else ''
        if ev and leagues.shakedown_of(ev) and (ev.get('entry') or {}).get('done', 0):
            ev['entry']['done'] = leagues.shakedown_of(ev)   # (a career rally refused at SS1: still before it)
        elif ev and (ev.get('entry') or {}).get('done', 0) == 0:
            ev['entry'] = None                         # (none was made: the refresh says the same)
        msg = _("%s: no entry, this stage doesn't count: %s.") % (name, local(reason))
        self.sub_l.configure(text=msg)
        self._notify(False, _('No entry'), msg)
        self._render_leagues()

    def _budget_now(self, eid, budget, charged):
        """A service park's repairs paid: the team's credits as the server has them now."""
        ev = self._league_event(eid)
        if ev:
            ev['budget'] = budget
            self._render_leagues()
        if charged:
            waiting.note('%s: repairs %d credits, the team has %s left' % (ev['name'] if ev else eid, charged,
                                                                          budget.get('balance')))

    PARK_WARN_BELOW = 70.0               # a part's life points (of 100) under this: the park's own "Heavy damage" is near

    def league_park_damage(self):
        """At a leg's service park, the car set up with the damage it had: said there, with the next park (issue #216: START
        STAGE is what an Enter presses; three of three drivers left the Warm-Up's SS5 park with nothing repaired, free as
        it was, parts at 2 % and rain ahead)."""
        run = self.league_run or {}
        ig, ev = run.get('ingame') or {}, run.get('ev')
        parts = (ig.get('setup') or {}).get('damage') or {}
        if not ev or not parts or min(parts.values()) >= self.PARK_WARN_BELOW:
            return
        first = ig.get('first', 0)
        nxt = next((k for k in range(first + 1, len(ev['stages'])) if ev['stages'][k].get('service')), None)
        text = _('Your car is damaged. Repair it in CAR SERVICE before you press START STAGE.') + ' ' + (
            _('This is the last service park.') if nxt is None else _('Next service park: before SS%d.') % leagues.ss_no(ev, nxt))
        self._league_say(text)
        app = getattr(self, 'ingame_app', None)
        if app is not None:
            app.flash(text, 25.0, low=True)

    def league_service(self, rest):
        """(ingameapp.event 'service', the game mod's drive.lua service_tick) '<event>:<stage> set <s> <own s>': the
        team's repair time put on the park; '<event>:<stage> used <s> <penalty s> <how>': the park left, its repairs
        paid from the team's credits (sent after the entry's start when the park was SS1's: the entry is made then)."""
        parts = (rest or '').split()
        if parts[:1] == ['park']:                    # 'park <s in it> <repairs s> <penalty s>': any park left (issue #216)
            waiting.note('service park left after %s s, repairs taken %s s, over its time %s s' % tuple((parts[1:] + ['?'] * 3)[:3]))
            return
        if len(parts) < 3:
            return
        try:
            eid, no = (int(x) for x in parts[0].split(':', 1))
            seconds = int(parts[2]) + (int(parts[3]) if parts[1] == 'used' and len(parts) > 3 else 0)
        except ValueError:
            return
        ev = self._league_event(eid)
        if not ev or not isinstance(ev.get('budget'), dict):
            return
        if parts[1] == 'set':
            waiting.note('%s: service park before SS%d, the team\'s repair time %d s (the park\'s own %s s)'
                         % (ev['name'], no + 1, seconds, parts[3] if len(parts) > 3 else '?'))
            return
        if parts[1] != 'used' or seconds <= 0:
            return
        sd = leagues.shakedown_of(ev)
        if no < sd:                                  # (the shakedown's park: free)
            return
        item = {'kind': 'repairs', 'eventId': eid, 'no': no, 'seconds': seconds}
        run = self.league_run
        # (SS1's park: paid as SS1 starts, _league_started: the entry is made then, or a career rally's after its shakedown)
        if not ev.get('entry') or (sd and no == sd and ev['entry'].get('done', 0) <= sd and (run or {}).get('begun') != sd):
            if run and run['ev']['id'] == eid:
                run['repairs'] = item
            return
        self._league_send(item)

    def _league_dnf_entry(self, ev, reason, no=None, damage=None, car_state=None, wreck=None):
        e = ev['entry'] = ev.get('entry') or {'done': 0, 'totalMs': 0}
        e['status'], e['reason'] = 'dnf', reason
        item = {'kind': 'dnf', 'eventId': ev['id'], 'no': e.get('done', 0) if no is None else no, 'reason': reason}
        if isinstance(damage, dict):               # (the car where the stage ended: kept for a DNF taken back)
            item['damage'] = damage
        if isinstance(car_state, str):             # (all of it)
            item['carState'] = car_state
        if isinstance(wreck, dict):                # (a CAREER car: its worst on the stage it ended on)
            item['wreck'] = dict(wreck)
        self._league_send(item)
        self._render_leagues()

    # -------------------------------------------------------------- sending, in order (kept until the server has it)
    def _league_send(self, item):
        who.stamp(self, item)                      # (whose it is: sent with their sign-in only, who.py)
        with self._league_lock:
            q = leagues.pending()
            q.append(item)
            leagues.save_pending(q)
        self._league_tries = 0
        threading.Thread(target=self.flush_leagues, daemon=True).start()

    def _career_after(self, eid):
        """A stage (or a DNF) of a career rally is with the server: CAREER's pages asked again (its stages done, the money)."""
        ev = next((e for e in getattr(self, 'league_events', None) or [] if e.get('id') == eid), None)
        cr = getattr(self, 'career', None)
        if cr is not None and ev and ev.get('career'):
            cr.refresh(force=True)

    def flush_leagues(self):
        """Send what waits, oldest first; stop at the first network failure (the order matters)."""
        if not self.s.get('token'):
            return
        sent_any = later = False
        with self._league_sending:                   # (not _league_lock: held here, the window stood still for as long as the
            while True:                              # server took, and for good once ui() waited for it: #246)
                with self._league_lock:
                    it = next((x for x in leagues.pending() if who.sendable(x, self.s)), None)   # (another driver's: kept)
                if it is None:
                    break
                try:
                    live = {'server_at': it['serverAt']} if it.get('serverAt') is not None else {}   # (a ranked rally's)
                    if it['kind'] == 'start':
                        r = self.api.league_start(it['eventId'], it['car'], it.get('at'), **live)
                    elif it['kind'] == 'begin':
                        r = self.api.league_begin(it['eventId'], it['no'], it.get('at'), **live,
                                                  **({'car': it['car']} if it.get('car') else {}))
                    elif it['kind'] == 'stage':
                        r = self.api.league_stage(it['eventId'], {k: v for k, v in it.items() if k not in ('kind', 'eventId', 'driver', 'seat', 'host')})
                    elif it['kind'] == 'missed':
                        r = self.api.league_missed(it['eventId'], it['no'], it['reason'])
                    elif it['kind'] == 'repairs':
                        r = self.api.league_repairs(it['eventId'], it['no'], it['seconds'])
                        if isinstance((r or {}).get('budget'), dict):
                            _c().ui(self.root, self._budget_now, it['eventId'], r['budget'], r.get('charged') or 0)
                    else:
                        r = self.api.league_dnf(it['eventId'], it['no'], it['reason'], damage=it.get('damage'),
                                                car_state=it.get('carState'), wreck=it.get('wreck'),
                                                started_at=it.get('startedAt'))
                    if it['kind'] in ('stage', 'dnf'):
                        _c().ui(self.root, self._career_after, it['eventId'])
                    # the team can't pay the entry, or a career rally's SS1 can't be started
                    if it['kind'] in ('start', 'begin') and (r or {}).get('budget') is True:
                        _c().ui(self.root, self._budget_refused, it['eventId'], r.get('reason') or '')
                    elif it['kind'] in ('start', 'begin', 'missed') and (r or {}).get('status') == 'dnf':   # a stage started again
                        _c().ui(self.root, self._league_server_dnf, it['eventId'], r.get('reason') or _('DNF'))
                    elif it['kind'] in ('start', 'begin') and isinstance((r or {}).get('slot'), dict):   # a ranked rally's start
                        _c().ui(self.root, self._lr_started, it['eventId'], r['slot'])
                except ApiError as e:
                    if e.code is None or e.code >= 500 or e.code == 401:
                        later = e.code != 401        # offline or signed out: later
                        break
                    if e.code == TOO_OLD:
                        _c().ui(self.root, self.check_update)
                    _c().ui(self.root, self.sub_l.configure, {'text': _('League: %s') % e})
                with self._league_lock:              # (read again: a stage may have ended meanwhile)
                    q = leagues.pending()
                    if it in q:
                        q.remove(it)
                        leagues.save_pending(q)
                    elif not q:                      # (it couldn't be read just now: the same one again and again else)
                        break
                sent_any = True
                self._league_tries = 0
        if later:
            _c().ui(self.root, _send_later, self)
        if sent_any:
            _c().ui(self.root, self.refresh_leagues)
            if hasattr(self, '_replay_poll'):        # (a DNF among them its replay may take back: replayui.py)
                _c().ui(self.root, self._replay_poll)

    # -------------------------------------------------------------- what the window and the timer show
    def _league_rules_alert(self):
        """(app._rules_alert) On a league stage's start line (or driving up to it): what's wrong in the game for the
        event (its settings changed in the game's menu, driving aids it forbids: the game mod reads them) in red, the run
        won't count; else that a change during the stage is a DNF (not on a ranked session: its start board says its
        rules). None off its start line."""
        run = self.league_run
        if not run or run.get('wait') or run.get('over'):
            return None
        j = run['judge']
        if run.get('leg_again'):                   # (the stage just finished, loaded again by the game: _league_restarted)
            done, then = run['leg_again'][1:]
            return _('SS%d IS DONE') % done, (_('Its time is saved. This run doesn\'t count'), _('Press CONTINUE in ACR DAILY for SS%d') % then), 'stop'
        if not (j.state == 'armed' or getattr(j, 'approaching', False)):
            return None
        c = _c()
        if run['ev'].get('kind') != 'live' and self._league_not_here():          # (not started from ACR DAILY)
            return c.START_HEAD_NORALLY, (_("This run won't count"), _('CONTINUE on the event in ACR DAILY')), 'stop'
        ev = run['ev']
        other = c.App.other_road_alert(j, ev.get('kind') == 'live' or (not leagues.opens_rally(ev, run.get('no', 0)) and bool(ev.get('entry'))))
        if other:
            return other
        problems = self.settings_changed(ev.get('rules'))
        if problems:
            # (a ranked session: any start counts; a later stage of a started entry: the rally ran with them, the entry
            # ends; else the run just doesn't count: _league_started)
            dnf = ev.get('kind') == 'live' or (not leagues.opens_rally(ev, run.get('no', 0)) and bool(ev.get('entry')))
            return self.problems_alert(problems, self.check_rows(ev.get('rules')), dnf=dnf)
        if ev.get('kind') == 'live':
            return None
        ok = (self.check_ok_line(ev.get('rules')),) if problems == [] else ()   # (the conditions named, all as they must be)
        return c.STAGE_HEAD, ok + c.STAGE_RULES, 'warn'

    def _league_overlay_state(self, f):
        """While following an event: (status, sub-line, overlay args) for its stage, else None."""
        c = _c()
        run = self.league_run
        if not run:
            return None
        ev, k, j = run['ev'], run['no'], run['judge']
        n = len(ev['stages'])
        st = ev['stages'][min(k, n - 1)]
        sd = leagues.shakedown_of(ev)
        no = min(k, n - 1) + 1 - sd                # (its number: 0 the shakedown)
        stage = ('SS%d/%d · %s' % (no, n - sd, st['name'].upper()) if no else
                 '%s · %s' % (_('SHAKEDOWN'), st['name'].upper()))
        if self.drive_target != 'league':
            # an event just over (a DNF, or finished): its result stays on screen while the game is still on its stage
            if not (run.get('over') and f is not None and f.track and j._right(f)):
                return None
            # ... and only till the game leaves it: back in its menus once, or another mode on the same stage (FREE
            # PRACTICE right after, 21 Nov 2026: the event's FINISHED line stayed on)
            try:
                if self._pulse().in_menus():
                    run['left'] = True
                other_mode = self.mode_rw() is False
            except Exception:
                other_mode = False
            if run.get('left') or other_mode:
                return None
            e = ev.get('entry') or {}
            if e.get('status') == 'finished':
                return (_('%s finished: %s') % (ev['name'], fmt_ms(e.get('totalMs') or 0)), '',
                        ('finished', stage, e.get('totalMs') or 0, 0, _('Event finished'), c.SOFT))
            reason = local(e.get('reason') or (j.result or {}).get('reason') or '')
            return (_('%s: DNF (%s)') % (ev['name'], reason), '', ('dnf', stage, (j.result or {}).get('clockMs', 0),
                                                                 (j.result or {}).get('resets', 0), _('DNF: %s') % reason, c.BAD))
        if run.get('wait'):
            return (j.message, '', ('finished', stage, j.total_ms, j.resets, self._lr_next_line(run) or self._next_line(),
                                    c.SOFT))
        if j.state == 'running':
            if run['ignore']:
                return ((_('NOT COUNTING ·') + ' ') + j.message, '', ('live', stage, j.total_ms, j.resets,
                                                            (_('NOT COUNTING:') + ' ') + run.get('ignore_short', 'not the event\'s rally'), c.BAD))
            line, lc = _('On stage · %d%%') % round(j.progress * 100), c.SOFT
            if j.paused:
                line = _('PAUSED · the run carries on with the clock')
            elif 0 <= j.total_ms < c.COUNTS_LIVE_MS:   # (its first seconds: no restart now)
                line, lc = c.COUNTS_LINE, c.SLOW
            return (j.message, '', ('live', stage, j.total_ms, j.resets, line, lc))
        live = self._lr_overlay(run, stage)        # a ranked rally's session: my turn, or the wait for it (liverallyui.py)
        if live:
            return live
        if j.state == 'armed':
            if ev.get('kind') != 'live' and self._league_not_here():        # (not started from ACR DAILY)
                return (j.message, '', ('ready_off', stage, 0, 0, _("Doesn't count · CONTINUE in ACR DAILY"), c.BAD))
            problems = self.settings_changed(ev.get('rules'))   # (the game mod: what the race runs now)
            if problems:
                return (j.message, '', ('ready_off', stage, 0, 0) + self.problems_line(problems))
            return (j.message, '', ('ready', stage, 0, 0, c.COUNTS_LINE, c.SLOW))
        if run.get('new_leg') and sd and leagues.opens_rally(ev, k):   # (the shakedown over: SS1 to set up)
            return (_('%s: SS%d %s next · CONTINUE on the event') % (ev['name'], no, st['name']), '',
                    ('standby', stage, 0, 0, _('Next: SS%d · CONTINUE on the event') % no, c.SOFT))
        if run.get('new_leg'):                     # a long event's next leg, not set up in the game yet
            return (_('%s: SS%d starts leg %d · CONTINUE on the event sets it up') % (ev['name'], no, run['new_leg']), '',
                    ('standby', stage, 0, 0, _('Next: leg %d · CONTINUE on the event') % run['new_leg'], c.SOFT))
        if f is None:
            return (_('Waiting for Assetto Corsa Rally'), '', ('standby', (_('LEAGUE ·') + ' ') + ev['name'].upper(), 0, 0, _('Waiting for the game'), c.MUTED))
        if j.approaching:
            return (j.message, '', ('standby', stage, 0, 0, _('Drive up to the start line'), c.SOFT))
        back = self._counted_again(run, f)
        if back is not None and back < sd:         # (still on the shakedown: SS1 is set up by CONTINUE)
            back = None
        if back is not None:                       # the game took its rally back: a counted stage, driven again
            return (_('SS%d has already been counted. Drive it again to reach SS%d. The result does not change.') % (leagues.ss_no(ev, back), no), '',
                    ('standby', stage, 0, 0, _('SS%d counted already · on to SS%d') % (leagues.ss_no(ev, back), no), c.SOFT))
        ingame = getattr(self, 'ingame_app', None) is not None
        if run.get('missed'):                      # the last run didn't count: say why until the next start
            again = (_('NOT COUNTED: %s · CONTINUE on the event') if run.get('missed_kind') == 'here' else
                     _('NOT COUNTED: %s · DRIVE AGAIN on the event'))
            return (leagues.named(_('SS%d did not count: %s.') % (no, run['missed'])), '',
                    ('standby', stage, 0, 0, again % run['missed_short'], c.BAD))
        if ingame and ev.get('kind') != 'live':    # (0.2: CONTINUE in ACR DAILY, never the game's own RESUME)
            return (leagues.named(_('%s: SS%d %s next · CONTINUE on the event') % (ev['name'], no, st['name'])), '',
                    ('standby', stage, 0, 0, leagues.named(_('Next: SS%d · CONTINUE on the event') % no), c.MUTED))
        return (leagues.named(_('%s: load SS%d %s · %s (Rally Weekend › Resume)') % (ev['name'], no, st['name'], run['car']['name'])), '',
                ('standby', stage, 0, 0, leagues.named(_('Next: SS%d in the event\'s rally') % no), c.MUTED))

    @staticmethod
    def _counted_again(run, f):
        """The game is on one of the event's counted stages (before run['no']), not the next one: -> its index, else
        None. (The game took its rally back: those stages are driven again to get to the next.)"""
        j = run['judge']
        if f is None or not f.track or names.same_track(f.track, j.ch) or f.track == j._track_alias:
            return None
        for i in range(run['no']):
            if names.same_track(f.track, leagues.stage_ch(run['ev'], i, run['car'])):
                return i
        return None

    def _league_allowed(self, f):
        """The in-game displays while following an event (see app._overlays_allowed)."""
        run = self.league_run
        if not run:
            return False
        j = run['judge']
        if self.drive_target != 'league':          # (an event just over: its result while still on its stage)
            return bool(run.get('over') and f is not None and f.track and j._right(f))
        return bool(run.get('wait') or j.state == 'running' or j.approaching or (f is not None and f.track and j._right(f)))
