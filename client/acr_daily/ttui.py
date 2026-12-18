"""The app's TIME TRIAL tab and its part of the loop, mixed into App (app.py) like the LEAGUES view (leagueui.py).

The weekly time trial (server src/timetrial.js) is a hotlap mode: two stages a week, Monday 00:00 UTC to the next
Monday, each with its own car, conditions and board, driven as often as one likes; each driver's best time is the one
on the board. TT1 is free; with credits on, TT2 has an entry fee (each stage says its own), paid before the first run
on it (DRIVE asks), and once the week is over the top half of its drivers with a time share the pot, more the higher
they placed.

The tab shows the week's two stages as cards (the one picked has its board in the timing sheet): the entry, the pot,
my best and place, the time left. DRIVE sets the stage up in the game as a one-stage Rally Weekend, as for a daily, and
the frames are judged for it: each finished run waits for the game's official result in its save (app.py
_await_official, kind 'tt') and is sent with it; DNFs and restarts are not sent. The game keeps the set-up, so after a
run Rally Weekend › START RALLY drives the stage again, without DRIVE. While on the stage the app sends where it is (the
/tt page's live map, as the dailies'), and the stage strip display shows the other drivers on it.

The time trial's judges see every frame, unless the app follows a league event, or a daily has today the same stage and
car as a time trial stage (the server avoids it): then only the one DRIVE was last clicked for, so one run never counts
for both. The timer window, the split standings and the displays are the time trial's while one of its stages is
driven, waiting for its official time, on its start line, or just finished.

Private time trials (the server's tt_private) come with the week as `private`, to the apps from their version on: TT3,
TT4... each with its own dates (endsAt), its own page on the website (page) and no entry fee, cards beside TT1 and TT2.
"""
import re
import threading
import time
import tkinter as tk
from tkinter import messagebox

from . import autodrive, nextcard, photos, rallyweekend, saveslot, settings, tiles, waiting, who, widgets
from .api import TOO_OLD, ApiError, refused
from .ghosts import GhostSet
from .judge import Judge, fmt_ms
from .leagueui import _left
from .standings import standing
from .i18n import _, local, n_
from . import i18n

TT_COLOUR = '#BF5AF2'          # the time trial's colour, as on the website (purple: the fastest sector)
TT_EVERY_MIN = 30              # the week's stages and pots, now and then (the boards: while the tab is open or driving)
SPLIT_SHOW_S = 5              # (as a daily's: app.SPLIT_SHOW_S)
# DRIVE on a stage the game hasn't (rallyweekend.NotInGame): what to do, in place of "set it up by hand"
NOT_IN_GAME_HINT = _('If it is a community track, DOWNLOADS installs it and adds it to the game. Then click DRIVE again.')


def _c():
    """The palette and helpers of app.py (imported late: app.py imports this module)."""
    from . import app
    return app


from .copilot import CP_SLOT, is_cp  # noqa: E402  (COPILOT's crew stage: in tt under CP_SLOT, never a time trial's)
from .hardcore import HC_SLOT, is_hc  # noqa: E402  (REMIX's stage: in tt under HC_SLOT, never a time trial's)
from .party import PT_SLOT, is_pt  # noqa: E402  (a party rally's stage: in tt under PT_SLOT, never a time trial's)
from .licences import LC_SLOT, is_lc, stretch  # noqa: E402  (a licence test's stage: in tt under LC_SLOT, never a time trial's)

# The stages kept in tt that are no time trial's: one go each, sent to their own board by their owner (crew_for):
# COPILOT's crew stage, REMIX's.
ONE_GO = (CP_SLOT, HC_SLOT, LC_SLOT, PT_SLOT)     # (a licence test: as many goes as you like, but its own board: licences.py)


def listed(tt):
    """The time trial's own stages (tt without a COPILOT crew's stage or REMIX's: kept there to be driven)."""
    return {s: t for s, t in (tt or {}).items() if s not in ONE_GO}


def label(slot):
    return 'PARTY' if slot == PT_SLOT else 'CODRIVER' if slot == CP_SLOT else 'REMIX' if slot == HC_SLOT else 'LICENCE' if slot == LC_SLOT else 'TT%d' % slot


def parse_id(cid):
    """'tt:2026-11-09/2' -> 2 (the stage's slot); a private time trial's 'tt:p-<code>/3' -> 3; a COPILOT crew's
    ('cp:...') -> CP_SLOT; REMIX's ('hc:...') -> HC_SLOT; else None."""
    if is_cp(cid):
        return CP_SLOT
    if is_hc(cid):
        return HC_SLOT
    if is_lc(cid):
        return LC_SLOT
    if is_pt(cid):
        return PT_SLOT
    s = str(cid or '')
    if not s.startswith('tt:') or '/' not in s:
        return None
    tail = s.rsplit('/', 1)[1]
    return int(tail) if re.fullmatch(r'[1-9][0-9]{0,3}', tail) else None


def week_text(info, now_ms):
    """'WEEK 46  ·  CLOSES IN 3 d 4 h' (or CLOSED), '' without a week."""
    if not info or not info.get('on'):
        return ''
    no = (info.get('isoWeek') or {}).get('no')
    left = (info.get('endsAt') or 0) - now_ms
    return '  ·  '.join(x for x in (_('WEEK %s') % no if no else _('THIS WEEK'),
                                    _('CLOSES IN %s') % _left(left).upper() if left > 0 else _('CLOSED')) if x)


def stage_status(ch, board, me):
    """A stage's line on its card: (text, coin by its last number, colour key: 'good' / 'acc' / 'soft').
    My best and place once I have a time; else what entering costs and the pot, or that I'm in."""
    ch = ch or {}
    fee, mine_ch = ch.get('fee') or 0, ch.get('me') or {}
    entries = (board or {}).get('entries') or []
    mine = next((e for e in entries if me and e.get('steamId') == me), None)
    if mine:
        runs = mine.get('runs') or 1
        text = n_('BEST %s  ·  P%d OF %d  ·  %d RUN', 'BEST %s  ·  P%d OF %d  ·  %d RUNS', runs) % (
            fmt_ms(mine['totalMs']), mine['rank'], len(entries), runs)
        if mine.get('prize'):
            return text + ('  ' + _('·  PRIZE %d')) % mine['prize'], True, 'good'
        return text, False, 'good'
    if mine_ch.get('bestMs') is not None:                     # (the board not in yet)
        runs = mine_ch.get('runs') or 1
        return n_('BEST %s  ·  %d RUN', 'BEST %s  ·  %d RUNS', runs) % (fmt_ms(mine_ch['bestMs']), runs), False, 'good'
    if not fee:
        return _('FREE ENTRY  ·  NO TIME YET'), False, 'soft'
    if mine_ch.get('entered'):
        return _('ENTERED  ·  NO TIME YET  ·  POT %d') % (ch.get('pot') or 0), True, 'good'
    return _('ENTRY %d  ·  %d IN  ·  POT %d') % (fee, ch.get('entrants') or 0, ch.get('pot') or 0), True, 'acc'


def entry_rule(stages):
    """The week's line on what entering costs, from each stage's fee: '' when every stage is free (no prizes)."""
    paid = [s for s in stages or [] if s.get('fee')]
    if not paid:
        return ''
    if len(paid) == len(stages):
        return (' ' + _('Entry %d a stage; the top half share the pot.')) % paid[0]['fee']
    free = [s for s in stages if not s.get('fee')]
    both = ' %s ' % _('and')
    return ' ' + n_('%s is free. %s: entry %d, the top half share the pot.',
                    '%s are free. %s: entry %d, the top half share the pot.', len(free)) % (
        both.join('TT%d' % s['slot'] for s in free), both.join('TT%d' % s['slot'] for s in paid), paid[0]['fee'])


def result_text(slot, r):
    """What the server said of a run sent: a new best (by how much), its place, or that the best stands."""
    if not isinstance(r, dict):
        return _('TT%d: sent.') % slot
    place = (' ' + _('P%s of %s.')) % (r['rank'], r.get('drivers') or r['rank']) if r.get('rank') else ''
    prize = (' ' + _('Prize now: %d credits.')) % r['prize'] if r.get('prize') else ''
    app = r.get('appTime') or {}
    if app.get('counted'):                     # (the game lost its time: the app's stands in)
        prize += ' ' + _("The app's time: the game lost its own.")
    if r.get('best') and r.get('improvedMs'):
        return _('TT%d: new best %s (−%.3f).%s%s') % (slot, fmt_ms(r['totalMs']), r['improvedMs'] / 1000, place, prize)
    if r.get('best'):
        return _('TT%d: %s, your first time.%s%s') % (slot, fmt_ms(r['totalMs']), place, prize)
    return _('TT%d: %s. Your best stays %s.%s') % (slot, fmt_ms(r.get('totalMs') or 0), fmt_ms(r.get('bestMs') or 0), place)


AGAIN = _('Go again: leave the results screen, then Rally Weekend › START RALLY.')


class TimeTrialUI:
    # what an App has before _tt_init gives it its own (the tests build bare ones: App.__new__)
    tt_view = False
    tt_info = None
    tt_sel = 1
    tt_active = None
    tt_msg = ''
    tt_box = None

    @property
    def tt(self):
        """slot -> {'ch', 'judge', 'board', 'ghosts', 'ghost_loading', 'ghost_for', 'ghost_name', 'known', 'counts',
        'entered', 'said'}: the week's stages."""
        return self.__dict__.setdefault('_tt', {})

    def _tt_init(self):
        self._tt = {}
        self.tt_view = False           # the window shows the TIME TRIAL tab (in the cards' place)
        self.tt_info = None            # /api/tt: the week (None: not in yet; on False: no time trial)
        self.tt_sel = 1                # the stage picked in the tab (its board in the timing sheet)
        self.tt_active = None          # the stage driven last (the timer window's while DRIVE was for the time trial)
        self.tt_msg = ''

    # -------------------------------------------------------------- which judges see the frames
    def _tt_clash(self):
        """A time trial stage with the same stage and car as one of today's dailies (one run would fit both)."""
        return any(t['ch'].get('track') == d['ch'].get('track') and t['ch'].get('car') == d['ch'].get('car')
                   for t in self.tt.values() for d in self.dailies.values() if d.get('ch'))

    def _dailies_judged(self):
        return self.drive_target == 'daily' or (self.drive_target == 'tt' and not self._tt_clash())

    def crew_owner(self):
        """The mode that has my lobby now: CASUAL's (app.casual) when it has one, else the daily crew's (app.copilot); None."""
        from . import customcrew
        cu = customcrew.owner(self)          # (a CUSTOM crew's co-driver watching the driver's car: its notes)
        if cu is not None:
            return cu
        c = getattr(self, 'casual', None)
        if c is not None and (c.lobby or {}).get('state') in ('open', 'started'):
            return c
        return getattr(self, 'copilot', None)

    def crew_for(self, cid):
        """The mode a crew stage ('cx:...' CASUAL's, 'cp:...' the daily crew's) belongs to, even when its lobby is over already
        (the result arrives after: a CASUAL result must never go to the daily crew's board); else the lobby's owner."""
        if str(cid or '').startswith('cx:'):
            return getattr(self, 'casual', None) or self.crew_owner()
        if str(cid or '').startswith('cp:'):
            return getattr(self, 'copilot', None) or self.crew_owner()
        if is_hc(cid):                                # (REMIX: one go, its own board: hardcore.py)
            return getattr(self, 'hardcore', None)
        if is_lc(cid):                                # (a licence test: its own board: licences.py)
            return getattr(self, 'licences', None)
        if is_pt(cid):                                # (a party rally: its own standings: party.py)
            return getattr(self, 'party', None)
        return self.crew_owner()

    def _tt_judged(self):
        return self.drive_target == 'tt' or (self.drive_target == 'daily' and not self._tt_clash())

    def _tt_running(self):
        return any(t.get('judge') and t['judge'].state == 'running' for t in self.tt.values())

    def _tt_waiting(self, slot, started=None):
        """Is a run of this stage waiting for the game's official time (that run's, with `started`)?"""
        return any(a.get('kind') == 'tt' and a['slot'] == slot and (started is None or a['result'].get('startedAt') == started)
                   for a in self.awaiting)

    def _tt_entered(self, slot):
        t = self.tt.get(slot) or {}
        ch = t.get('ch') or {}
        if who.seated(self):   # (a party's seat: paid on the driver's own phone before READY)
            return True
        return not ch.get('fee') or bool((ch.get('me') or {}).get('entered')) or bool(t.get('entered'))

    # -------------------------------------------------------------- the tab
    def _build_tt_box(self):
        c = _c()
        self.tt_box = tk.Frame(getattr(self, '_main', self.root), bg=c.BG)   # (in the view, on the right)
        from .tabsui import EVENT_SUBS
        self._sub_row(self.tt_box, EVENT_SUBS, self._events_sub)      # (EVENTS: DAILIES, TIME TRIAL, as in the game)

    def toggle_tt_view(self, on):
        """The TIME TRIAL tab on (in the place of the dailies or the events), or back to the dailies."""
        if on == self.tt_view and not self._page_on() and not (on and self.league_view):
            return
        self._pages_leave()                        # (a page open: HOME, the inbox, the settings, the driver page make way: app.py)
        if self.league_view:                       # (the events view gives way: tabsui.py)
            self.league_view = False
            self.league_box.pack_forget()
        self.tt_view = on
        self._mark_tabs()
        if on:
            self.daily_box.pack_forget()
            self.tt_box.pack(fill='x', before=self._view_end)
            self._render_tt()
            self.refresh_tt()
        else:
            self.tt_box.pack_forget()
            self.daily_box.pack(fill='x', before=self._view_end)
        self._render_strip()

    def _tt_leave(self):
        """Another view takes the tab's place (it packs its own cards)."""
        if self.tt_view:
            self.tt_view = False
            if self.tt_box is not None:
                self.tt_box.pack_forget()

    def tt_select(self, slot):
        if slot in self.tt and slot != self.tt_sel:
            self.tt_sel = slot
            self._render_tt()

    def _render_tt(self):
        if self.tt_box is None or not self.tt_view:
            return
        c = _c()
        box = self.tt_box
        for w in box.winfo_children():
            w.destroy()
        info = self.tt_info
        if info is None or not info.get('on'):
            if info is None:
                text = self.tt_msg or _('Loading the time trial…')
            elif info.get('startsAt'):
                text = _('The time trial starts %s.') % i18n.strftime(_('%A %d %B'), time.gmtime(info['startsAt'] / 1000))
            else:
                text = _('There is no time trial on this server.')
            said = self._lbl(box, text, fg=c.SOFT, font=(c.FONT, 10), wraplength=c.px(box, 800))
            said.pack(anchor='w', padx=20, pady=(16, 14))
            c.follow_wrap(box, [said], 40)
            self._rule(box, padx=20)
            return
        head = tk.Frame(box, bg=c.BG)
        head.pack(fill='x', padx=20, pady=(0, 0))
        self._lbl(head, week_text(info, time.time() * 1000), font=(c.FONT, 8, 'bold'), fg=TT_COLOUR).pack(side='left')
        self._link(head, _('On the website  ›'), lambda: self.open_page('/tt')).pack(side='right')
        rule = _('Drive as often as you like this week: your best time counts.')
        rule += entry_rule(info.get('stages'))
        if not self.s.get('token'):
            rule += (' ' + _('Sign in with Steam (on the left) to put your times on the board.'))
        rule_l = self._lbl(box, rule, fg=c.MUTED, font=(c.FONT, 8), wraplength=c.px(box, 800))
        rule_l.pack(anchor='w', padx=20, pady=(2, 6))
        c.follow_wrap(box, [rule_l], 40)            # (the box's width: 800 px ran off a narrow window)
        shown = listed(self.tt)
        if not shown:
            self._lbl(box, _('No stages this week.'), fg=c.SOFT, font=(c.FONT, 10)).pack(anchor='w', padx=20, pady=(10, 12))
        row = tk.Frame(box, bg=c.BG)                  # the week's stages side by side, as tall as each other
        row.pack(fill='x')
        self._tt_row = tiles.TileRow(row, max(2, len(shown)), base=self._card_base(), wide=2,    # (more: rows of 2)
                                     cols=1 if getattr(self, 'layout_stack', False) else None)   # (a narrow window)
        for slot in sorted(shown):
            self._tt_card(row, slot)
        self._tt_row.even()

    def _tt_card(self, box, slot):
        """A stage of the week, a card as the dailies' (tiles.py): red while it is the one picked (a click picks it), its
        standing in the strip under it (the entry, the pot, my best and place), its best times on the website."""
        c = _c()
        t = self.tt[slot]
        ch = t['ch']
        j = t.get('judge')
        tile = self._tt_row.add(tiles.Tile(box, on_click=lambda s=slot: self.tt_select(s), restyle=self._btn_style))
        tile.button = self._btn(tile.cv, _('DRIVE  ›'), lambda s=slot: self.tt_drive(s), primary=True)
        km = '%.1f KM' % (ch['lengthM'] / 1000) if ch.get('lengthM') else ''
        left = (ch.get('endsAt') or 0) - time.time() * 1000
        private = (_('Private time trial · closes in %s') % _left(left) if left > 0 else _('Private time trial · closed')) \
            if ch.get('private') else ''
        tile.render({'active': slot == self.tt_sel, 'lock': ('TT%d' % slot, (ch.get('rally') or '').upper()),
                     'photo': photos.for_rally(ch.get('rally')), 'bottom': True,
                     'chips': [x for x in (km, (ch.get('surface') or '').upper()) if x], 'title': c.stage_name(ch).upper(),
                     'lines': [(ch.get('car', '') + ('  ·  %s' % ch['carClass'] if ch.get('carClass') else ''), 'sub'),
                               (c.conditions(ch), 'info'),
                               (private, 'muted'),
                               ('' if j else _('No route for this stage yet: check back later.'), 'muted'),
                               ('' if self.community_ready(ch.get('requires'), stage_id=ch.get('stageId')) else
                                _('A community track: install it from COMMUNITY (one click), then DRIVE.'), 'good')],
                     'road': j.route.points if j else ch.get('route'),
                     # its board on the website (no timing sheet in the window from 0.1.6): a private one's on its page
                     'below': [[self._link(tile.cv, _('Best times ›'), lambda p=ch.get('page') or '/tt': self.open_page(p))]]})
        text, coin, colour = stage_status(ch, t.get('board'), self.s.get('steamId'))
        tile.strip().configure(text=text, fg={'good': c.GOOD, 'acc': c.ACC_TEXT}.get(colour, c.SOFT),
                               image=(self.coin_img or '') if coin else '')
        tile.strip().pack(fill='x')

    def refresh_tt(self, full=False):
        """(any thread) The week's stages, the pots and my entries; the routes only when a stage is new."""
        if not self.api.configured:
            return
        lite = bool(listed(self.tt)) and not full and all(t.get('judge') for t in listed(self.tt).values())

        def go():
            try:
                r = self.api.time_trial(lite=lite)
                _c().ui(self.root, self._set_tt, r, '', lite)
            except ApiError as e:
                _c().ui(self.root, self._set_tt, None, _('Time trial: %s') % e)
        threading.Thread(target=go, daemon=True).start()

    def _set_tt(self, info, msg, lite=False):
        self.tt_msg = msg
        if info is not None:
            # the week's two, and the private ones this app is given (their own slots: TT3, TT4...)
            stages = ((info.get('stages') or []) if info.get('on') else []) + \
                [ch for ch in info.get('private') or [] if parse_id(ch.get('id')) == ch.get('slot')]
            if lite and any(not ch.get('route') and (self.tt.get(ch.get('slot')) or {}).get('ch', {}).get('id') != ch.get('id')
                            for ch in stages):
                self.refresh_tt(full=True)          # a new week: its routes (the lite answer has none)
                return
            for ch in stages:
                slot = ch.get('slot')
                t = self.tt.get(slot)
                if t and t['ch'].get('id') == ch.get('id'):
                    t['ch'].update({k: v for k, v in ch.items() if k != 'route'})
                    continue
                if t and t.get('judge') and t['judge'].state == 'running':
                    self.root.after(5000, lambda: self._set_tt(info, msg, lite))   # never swap a stage mid-run
                    return
                from . import remix               # (a stage ACR Remixer made on this PC: its own route, remixui.py)
                ch.update(remix.judge_extras(ch.get('stageId'), ch.get('rally')))
                judge = Judge(ch) if ch.get('route') else None
                self.tt[slot] = {'ch': ch, 'judge': judge, 'board': None, 'ghost_for': None, 'ghost_name': None,
                                 'ghosts': GhostSet(judge.route, 0) if judge else None, 'ghost_loading': set()}
            for slot in list(self.tt):
                j = self.tt[slot].get('judge')
                if slot not in {ch.get('slot') for ch in stages} and not (j and j.state == 'running') and slot not in ONE_GO:
                    del self.tt[slot]
            if self.tt_sel not in listed(self.tt) and listed(self.tt):
                self.tt_sel = min(listed(self.tt))
            self.tt_info = info
            if self.tt_view or self.drive_target == 'tt' or any(t.get('board') is None for t in listed(self.tt).values()):
                self.refresh_tt_board()
        if self.tt_view:
            self._render_tt()

    def _tt_week_over(self):
        """The week shown has closed (Monday 00:00 UTC): time for the new one."""
        info = self.tt_info or {}
        return bool(info.get('on') and info.get('endsAt') and info['endsAt'] <= time.time() * 1000)

    def refresh_tt_board(self):
        if not self.api.configured:
            return
        for slot, t in list(listed(self.tt).items()):
            def go(slot=slot, week=t['ch'].get('week')):
                try:
                    b = self.api.tt_board(week, slot)
                    _c().ui(self.root, self._set_tt_board, slot, week, b)
                except ApiError:
                    pass
            threading.Thread(target=go, daemon=True).start()

    def _set_tt_board(self, slot, week, b):
        t = self.tt.get(slot)
        if not t or t['ch'].get('week') != week:
            return
        t['board'] = b
        if self.tt_view:
            self._render_tt()
        entries = [e for e in (b or {}).get('entries', []) if e.get('totalMs') is not None]
        me = self.s.get('steamId')
        gs = t.get('ghosts')
        if gs is not None:                        # the displays' ghosts: the top runs and my best
            for e in entries[:6] + [e for e in entries if e.get('steamId') == me]:
                rid = e['runId']
                if rid in gs.runs or rid in t['ghost_loading']:
                    continue
                t['ghost_loading'].add(rid)

                def load(rid=rid, name=e['name']):
                    try:
                        tr = self.api.tt_trace(rid)
                        _c().ui(self.root, gs.add, rid, name, tr.get('trace'))
                    except ApiError:
                        pass
                    finally:
                        t['ghost_loading'].discard(rid)
                threading.Thread(target=load, daemon=True).start()
        target = entries[0] if entries else None      # the live gap: against the leader (my own best when it's me)
        if target and t.get('judge') and target['runId'] != t['ghost_for']:
            t['ghost_for'] = target['runId']

            def go():
                try:
                    tr = self.api.tt_trace(target['runId'])
                    _c().ui(self.root, self._set_tt_ghost, slot, tr, target)
                except ApiError:
                    t['ghost_for'] = None
            threading.Thread(target=go, daemon=True).start()

    def _set_tt_ghost(self, slot, tr, target):
        t = self.tt.get(slot)
        if t and t.get('judge') and tr and tr.get('trace'):
            t['judge'].set_ghost(tr['trace'])
            t['ghost_name'] = _('your best') if target.get('steamId') == self.s.get('steamId') else _c().shown_name(target)

    # -------------------------------------------------------------- DRIVE
    def tt_drive(self, slot, confirm=True):
        """Enter (asked, credits on) and set the stage up in the game's save, then start the game on it."""
        t = self.tt.get(slot)
        if not t or getattr(self, '_restarting', False):
            return
        ch = t['ch']
        if self._drive_wait:
            self.sub_l.configure(text=self._drive_wait)
            return
        run = self.league_run
        if self._tt_running() or any(d.get('judge') and d['judge'].state == 'running' for d in self.dailies.values()) or \
                (run and not run.get('over') and run['judge'].state == 'running'):
            messagebox.showinfo('ACR Daily', _('Finish or leave the stage you are on first.'))
            return
        if self._waiting_text():
            messagebox.showinfo('ACR Daily', self._waiting_text())
            return
        if self.remix_missing([ch.get('stageId')], 'TT%d' % slot, lambda: self.tt_drive(slot, confirm=False),
                              {ch.get('stageId'): ch.get('remix')}):
            return                                 # (a stage ACR Remixer makes: made first, remixui.py)
        if not t.get('judge'):
            messagebox.showinfo('ACR Daily', _('TT%d has no route yet: check back later.') % slot)
            return
        if self.community_missing(ch, 'TT%d' % slot):   # a community track not installed yet (communityui.py)
            return
        ends = ch.get('endsAt') or (self.tt_info or {}).get('endsAt')       # (a private stage: its own close)
        if ends and ends <= time.time() * 1000:
            messagebox.showinfo('ACR Daily', _('TT%d is over.') % slot if ch.get('private') else
                                _('This week\'s time trial is over. The new one is on its way.'))
            self.refresh_tt(full=True)
            return
        told = self._league_before_daily(True)     # a league stage or rally in progress (leagueui.py)
        if told is None:
            return
        c = _c()
        if saveslot.game_running() and confirm and not told and not messagebox.askyesno(
                'ACR Daily', _('The game is running. ACR Daily will restart it with TT%d (%s · %s · %s).\n\nGo?')
                             % (slot, c.stage_name(ch), ch.get('car'), c.conditions(ch))):
            return
        if self._tt_entry_first(slot, lambda: self._tt_drive_go(slot)):
            self._tt_drive_go(slot)

    def _tt_drive_go(self, slot):
        if saveslot.game_running():
            if self._tt_drive_in_game(slot):           # (0.2: set up in the running game, ingamedrive.py)
                return
            self._close_game_then('TT%d' % slot, lambda: self._tt_setup_and_launch(slot))
        else:
            self._tt_setup_and_launch(slot)

    def _tt_drive_in_game(self, slot, allow_rally=False):
        """The time trial's stage set up in the running game, the game on to the Service Park (ingamedrive.py).
        allow_rally: over a Rally Weekend in progress in the save (the player asked: a licence test, #154). -> False
        when it can't be tried."""
        from . import ingamedrive
        t = self.tt.get(slot)
        if not t or not ingamedrive.ready(self, allow_rally=allow_rally):
            return False
        ch = t['ch']
        try:
            setup = ingamedrive.setup_of(ingamedrive.daily_stages(ch), ch['carId'], ch.get('weekend'), own_setup=True)
            from . import gear
            setup.update(gear.for_daily(self.s, ch['carId']))     # (the livery picked: gear.py; the tyres the game's)
            if ch.get('damage'):                       # (a licence test that starts broken: on its start line only)
                setup.update(damage=dict(ch['damage']), damageOnLine=True)
            if t.get('whole'):                         # (a party rally: this driver's car as it finished their last stage)
                setup['whole'] = t['whole']
        except saveslot.SaveError:
            return False
        self._tt_start_damage(ch)

        def ok():
            t['ingame_setup'] = setup                 # (the finish checks the stage driven against it)
            self.drive_target = 'tt'                   # the game's frames are judged for the time trial
            self.tt_active = slot
            if self.tt_sel != slot and slot not in ONE_GO:
                self.tt_select(slot)
            if slot == CP_SLOT:                        # (COPILOT: one go, your co-driver waiting on the stage)
                self.sub_l.configure(text=_('CODRIVER: your stage is set up. At the Service Park: START STAGE. Your '
                                            'co-driver watches your car from the start line.'))
                return
            if slot == PT_SLOT:
                self.sub_l.configure(text=_('PARTY: %s\'s stage is set up. At the Service Park: START STAGE.') % (ch.get('who') or '?'))
                return
            if slot == HC_SLOT:
                self.sub_l.configure(text=_('REMIX: your stage is set up. At the Service Park: START STAGE. One go.'))
                return
            if slot == LC_SLOT:
                self.sub_l.configure(text=_('Your test is set up. At the Service Park: START STAGE. After each run, '
                                            'DRIVE again in CAREER for another go.'))
                return
            self.sub_l.configure(text=(_('TT%d set up in the game.') % slot) + ' ' + _(
                'At the Service Park: START STAGE. After each run, leave the results screen (the game saves its time) '
                'and DRIVE again for another go.'))
        self.sub_l.configure(text=_('Setting up %s in the game...') % label(slot))
        lc = getattr(self, 'licences', None)
        # (the old way for a licence test: its own, a Single Rally Stage in the save (licences.py _launch))
        then = lc._launch if slot == LC_SLOT and lc is not None else (lambda: self._tt_setup_and_launch(slot))
        self.ingame_drive(setup, ok, label(slot), lambda: self._close_game_then(label(slot), then))
        return True

    def _tt_start_damage(self, ch):
        """A stage whose car starts broken (a licence test's damage): kept for the mod, for every start of its rally
        (START RALLY again for another go too); any other stage: none (ingamedrive.pending_damage)."""
        from . import ingamedrive
        try:
            ingamedrive.pending_damage(ch.get('carId'), ch.get('stageId'), ch.get('damage'))
        except (OSError, TypeError, ValueError):
            pass

    def _tt_setup_and_launch(self, slot):
        t = self.tt.get(slot)
        if not t:
            return
        ch = t['ch']
        if not self._league_park_for_daily():    # a league rally (or the player's own) in the game: set aside first
            return
        c = _c()
        t['ingame_setup'] = None                   # (set up in the save: the save's check)
        try:
            rallyweekend.write_daily(ch)
        except rallyweekend.NotInGame as e:          # (not "set it up by hand": the game hasn't it either)
            messagebox.showwarning('ACR Daily', '%s\n\n%s' % (e, NOT_IN_GAME_HINT))
            if hasattr(self, 'lists_retry'):
                self.lists_retry()
            return
        except saveslot.SaveError as e:
            messagebox.showwarning('ACR Daily', _('%s\n\nSet it up by hand as a one-stage Rally Weekend: %s · %s · %s')
                                   % (e, ch.get('track'), ch.get('car'), c.conditions(ch)))
            return
        self._tt_start_damage(ch)
        self.drive_target = 'tt'                   # the game's frames are judged for the time trial
        self.tt_active = slot
        if self.tt_sel != slot and slot not in ONE_GO:
            self.tt_select(slot)
        path = (_('In the game: Racing › Rally › Rally Weekend › START RALLY › J › CONFIRM › Start Stage. After each run, '
                'leave the results screen (the game saves its time) and START RALLY again for another go.'))
        self.sub_l.configure(text=(_('Starting the game...') + ' ') + path)
        try:
            saveslot.launch_game(set_up=True)
        except OSError:
            self.sub_l.configure(text=(_('TT%d set up. Start the game from Steam.') + ' ') % slot + path)
        if self.s.get('autoDrive'):
            if getattr(self, 'auto', None):
                self.auto.cancel()
            self.auto = autodrive.AutoDrive(lambda x: c.ui(self.root, self.sub_l.configure, {'text': x}), 'weekend').start()

    def _tt_entry_first(self, slot, then):
        """DRIVE on a stage with an entry fee not entered yet: the entry asked for first (it is paid before the first
        run). -> True to go on with DRIVE now; else DRIVE stops here, or then() once the entry is in."""
        t = self.tt.get(slot) or {}
        ch = t.get('ch') or {}
        fee = ch.get('fee') or 0
        if not fee or self._tt_entered(slot) or not self.api.configured:
            return True
        if not self.s.get('token'):
            messagebox.showinfo('ACR Daily', _('TT%d has an entry fee of %d credits. Sign in with Steam first.') % (slot, fee))
            return False
        cr = self.credits or {}
        if cr.get('signedIn') and cr.get('balance') is not None and cr['balance'] < fee:
            messagebox.showinfo('ACR Daily', _('TT%d\'s entry fee is %d credits and you have %d.\n\nYou get more each day, '
                                             'and for finishing SS1.') % (slot, fee, cr['balance']))
            return False
        ends = (self.tt_info or {}).get('endsAt')
        until = i18n.strftime(_('%a %d %b, %H:%M UTC'), time.gmtime(ends / 1000)) if ends else _('the end of the week')
        bal = (' ' + _('You have %d.')) % cr['balance'] if cr.get('balance') is not None else ''
        if not messagebox.askyesno(_('ACR Daily'), _('Enter TT%d (%s) for %d credits?%s\n\nDrive it as often as you like until '
                                                '%s: your best time counts. The top half of the drivers with a time share '
                                                'the pot, more the higher they place. Set no time and the fee comes back.')
                                   % (slot, _c().stage_name(ch), fee, bal, until)):
            return False
        self._drive_wait = _('Entering TT%d... DRIVE goes on once the entry is in.') % slot
        self.sub_l.configure(text=self._drive_wait)
        week = ch.get('week')

        def go():
            try:
                r = self.api.tt_enter(slot, week)
            except Exception as e:                 # (an ApiError; anything else must not leave DRIVE waiting either)
                _c().ui(self.root, self._tt_entry_failed, slot, e)
                return
            _c().ui(self.root, self._tt_entered_now, slot, r, then)
        threading.Thread(target=go, daemon=True).start()
        return False

    def _tt_entered_now(self, slot, r, then):
        self._drive_wait = None
        t = self.tt.get(slot)
        if t:
            t['entered'] = True
            t['ch'].setdefault('me', {})['entered'] = True
        self.refresh_credits()
        self.refresh_tt()
        self._render_tt()
        left = (' ' + _('(%s credits left)')) % r['balance'] if isinstance(r, dict) and r.get('balance') is not None else ''
        self._drive_resume(then, _('You are in TT%d%s.') % (slot, left))

    def _tt_entry_failed(self, slot, e):
        self._drive_wait = None
        self.refresh_credits()
        code = getattr(e, 'code', None)
        if code is None or code >= 500:
            text = (_('No answer from the server (%s). The entry may have gone through: TT%d will say ENTERED if it did.'
                    '\n\nClick DRIVE again.') % (e, slot))
            self.refresh_tt()
        else:
            text = _('Not entered: %s') % e
        messagebox.showwarning('ACR Daily', text)

    # -------------------------------------------------------------- the loop
    def _tt_tick(self, f, unloaded):
        """Every frame: the time trial's judges (unless the frames are another's: _tt_judged)."""
        if not self.tt or not self._tt_judged():
            return
        c = _c()
        for slot, t in list(self.tt.items()):
            j = t.get('judge')
            if not j:
                continue
            evs = j.feed(f, unloaded)
            if slot != LC_SLOT:                      # (a licence test: a Single Rally Stage, the player's own settings
                evs = evs + self._watch_run(t, j, evs, (t.get('ch') or {}).get('weekend'))   # there; not allowed: DNF)
            cp = self.crew_for((t.get('ch') or {}).get('id')) if slot in ONE_GO else None
            if cp is not None:                       # (COPILOT: the game's own co-driver on during the stage: a DNF)
                evs = evs + cp.watch_run(t, j, evs)
            for ev in evs:
                if hasattr(self, '_replay_tag'):    # (its replay: kept on this PC, not followed by the server)
                    if ev == 'start':
                        tch = t.get('ch') or {}
                        self._replay_tag('tt', 'tt:%s' % (tch.get('id') or slot), 'TT%d' % slot, False,
                                         stageId=tch.get('stageId'), carId=tch.get('carId'))
                    elif ev in ('finished', 'dnf', 'invalid'):
                        self._replay_end(ev, j.result)
                if ev == 'start':
                    b = self._game_save()
                    t['known'] = self._game_results(b)  # the game's result of this run will be a new one
                    self._started_again('tt', slot, b)  # an earlier finished run still waiting: now or never
                    seen = c.in_rally(t.get('ch'), b)   # only a run in the stage's Rally Weekend counts (app.in_rally)
                    told = self.mode_rw()               # (the game mod says the mode: app.game_mode)
                    # (else the save's look, off: it can't be told at the start, the run counts)
                    t['norally'] = told is False if told is not None else (seen is False and c.PRACTICE_CHECK)
                    # not taken there by ACR DAILY (set up or resumed by hand in the game's menus): never counts, not
                    # even with the game's result in its save at the finish (21 Nov 2026)
                    t['here'] = self.set_up_here()
                    if getattr(getattr(self, 'watch', None), 'on', False):
                        t['here'] = False                 # (WATCH: nothing of yours counts)
                    if t['here'] is False:
                        t['norally'] = True
                    # its settings as the game runs them, changed in the game's menu (the game mod): doesn't count
                    changed = None if t['norally'] else self.settings_judged(t['ch'].get('weekend'))
                    t['changed'] = changed or None
                    if changed:
                        t['norally'] = True
                        waiting.note('tt:%d: started; the race\'s settings in the game are not the stage\'s: %s (not '
                                     'counted)' % (slot, ', '.join(changed)))
                    waiting.note('tt:%d: started; the game mod says the mode is %s; the stage\'s Rally Weekend in '
                                 'progress: %s%s' % (slot, self.game_mode() or 'unknown',
                                                     {True: 'yes', False: 'no (practice)', None: 'unknown'}[seen],
                                                     '' if c.PRACTICE_CHECK else ' (not used: it counts)'))
                    if slot == LC_SLOT:                 # (a licence test: a Single Rally Stage, picked in the game's
                        m = self.game_mode()            # menu and restarted there: any start of it counts; its time
                        t['here'] = t['changed'] = None  # the section's, from the trace, on the server: licences.js)
                        t['norally'] = m is not None and m not in ('single', 'weekend')
                    t['counts'] = self._tt_entered(slot)
                    t['said'] = None
                    t['accounts'] = {c.steam_account()}
                    self.tt_active = slot
                    if self.tt_view and self.tt_sel != slot:
                        self.tt_select(slot)
                    self._clear_standing()
                    self._tt_send_live(slot, j, f, 'live')
                elif ev == 'split':
                    n = len(j.splits)
                    self._tt_standing(slot, c.split_title(j.split_at[n - 1]), j.splits[-1], n - 1, hold=SPLIT_SHOW_S)
                elif ev == 'finished' and cp is not None and (t.get('changed') or t.get('here') is False or
                                                               t.get('codriver_said') is False):
                    # (COPILOT: one go, and it didn't count: the crew's DNF, said why)
                    why = (self.problems_hint('CODRIVER', t['changed']) if t.get('changed') else
                           _("it wasn't started from ACR DAILY") if t.get('here') is False else
                           _("the game's own co-driver was on at the start"))
                    self.sub_l.configure(text=_('CODRIVER: not counted: %s') % why if slot != PT_SLOT else 'PARTY: %s' % why)
                    cp.on_result(dict(j.result, status='dnf', reason=str(why), totalMs=None))
                elif ev == 'finished':
                    if not t.get('counts', True):
                        self.sub_l.configure(text=_('TT%d: not counted. %s') % (slot, _('Click its DRIVE to enter first.') if self.s.get('token')
                                                                              else _('Sign in with Steam, then click its DRIVE to enter.')))
                        continue
                    if t.get('changed'):          # (its settings not the stage's, read in the game: not counted)
                        self.sub_l.configure(text=self.problems_hint('TT%d' % slot, t['changed']))
                        continue
                    if t.get('here') is False:    # (not started from ACR DAILY: not counted, whatever the save says)
                        self.sub_l.configure(text=_("TT%d: not counted, it wasn't started from ACR DAILY. Click its "
                                                    'DRIVE in ACR DAILY.') % slot)
                        continue
                    accounts = (t.get('accounts') or set()) | {c.steam_account()}
                    result = who.stamp(self, dict(j.result, gameSteamIds=sorted(a for a in accounts if a), country=self.country))
                    if slot == LC_SLOT:                 # (a licence test, a Single Rally Stage: sent at once, no
                        if t.get('norally'):            # result of the game's to wait for; RESTART for another go)
                            self.sub_l.configure(text=_('LICENCE: not counted: drive it as a Single Rally Stage.'))
                        else:
                            self.on_tt_result(result)
                        continue
                    self._await_official(slot, result, t.get('known'), kind='tt', practice=t.get('norally'))
                    if t.get('norally'):          # (found after all, it counts: app._drop_practice otherwise)
                        self.sub_l.configure(text='TT%d: %s' % (slot, c.PRACTICE_HINT))
                        continue
                    self._tt_standing(slot, _('FINISH (provisional)'), j.result['totalMs'], None, hold=c.FINISH_SHOW_S)
                    self._tt_send_live(slot, j, f, 'finished')
                elif ev in ('dnf', 'invalid') and t.get('norally'):    # practice: no DNF said for it, as for a daily
                    self._clear_standing()
                    self.sub_l.configure(text=self.problems_hint('TT%d' % slot, t['changed']) if t.get('changed')
                                         else 'TT%d: %s' % (slot, c.PRACTICE_HINT))
                elif ev in ('dnf', 'invalid') and cp is not None:   # (COPILOT: the crew's DNF goes on its board)
                    self._clear_standing()
                    self.sub_l.configure(text=('PARTY: %s (%s).' if slot == PT_SLOT else _('CODRIVER: %s (%s).')) % (_('DNF') if ev == 'dnf' else _('INVALID'),
                                                                         local((j.result or {}).get('reason') or '')))
                    cp.on_result(dict(j.result or {}, status='dnf', totalMs=None))
                elif ev in ('dnf', 'invalid'):
                    self._clear_standing()
                    self._tt_send_live(slot, j, f, 'dnf')
                    self.sub_l.configure(text=_('TT%d: %s (%s). Not sent: only finished runs count. %s')
                                         % (slot, _('DNF') if ev == 'dnf' else _('INVALID'),
                                            local((j.result or {}).get('reason') or ''), AGAIN))
            if j.state == 'running' and time.monotonic() - t.get('live_at', -1e9) >= self.timing('liveSendS'):
                self._tt_send_live(slot, j, f, 'live')

    def _tt_send_live(self, slot, j, f, state):
        """Our position on a time trial stage for its live map (every liveSendS while on it, and at the start, finish or
        DNF), as for a daily (app._send_live). Not for a run that doesn't count (not entered), nor signed out. With the
        stage strip display on, the answer brings the other drivers on the stage too."""
        t = self.tt.get(slot) or {}
        t['live_at'] = time.monotonic()
        if slot == HC_SLOT:                     # (REMIX's stage: on the website's REMIX map, server hardcore.js)
            cid = str((j.ch or {}).get('id') or '')
            if cid.startswith('hc:') and f is not None and self.s.get('token') and self.api.configured:
                body = {'challengeId': cid, 'x': round(f.x, 1), 'z': round(f.z, 1), 'progress': round(j.progress, 4),
                        'totalMs': j.total_ms, 'resets': j.resets, 'state': state}

                def hc_go():
                    try:
                        self.api.hardcore_live(body)
                    except Exception:
                        pass
                threading.Thread(target=hc_go, daemon=True).start()
            return
        if slot in (LC_SLOT, PT_SLOT):          # (a licence test, a party rally: no live map)
            return
        if slot == CP_SLOT:                     # (a COPILOT crew's stage: on no time trial's map; the relay has the car)
            # the daily crew's driver: on the website's CODRIVER DAILY map (only those who have driven it see it: the
            # server; CASUAL's, cx:, on none)
            cid = str((j.ch or {}).get('id') or '')
            if cid.startswith('cp:') and f is not None and self.s.get('token') and self.api.configured:
                body = {'challengeId': cid, 'x': round(f.x, 1), 'z': round(f.z, 1), 'progress': round(j.progress, 4),
                        'totalMs': j.total_ms, 'resets': j.resets, 'state': state}

                def crew_go():
                    try:
                        self.api.copilot_live(body)
                    except Exception:
                        pass
                threading.Thread(target=crew_go, daemon=True).start()
            return
        if not self.s.get('token') or not self.api.configured or f is None or not t.get('counts', True) or t.get('norally'):
            return
        others = self._others_shown()
        body = {'challengeId': j.ch.get('id'), 'x': round(f.x, 1), 'z': round(f.z, 1), 'progress': round(j.progress, 4),
                'totalMs': j.total_ms, 'state': state, 'others': others}

        def go():
            r = self.api.tt_live(body)
            if others and r and isinstance(r.get('drivers'), list):
                self._tt_take_live(t, r['drivers'])
        threading.Thread(target=go, daemon=True).start()

    def _tt_take_live(self, t, drivers):
        """Who is on a time trial stage now (our own position's answer, or _tt_poll_live): for the displays."""
        chosen = {str(x.get('steamId')): x['look']['color'] for x in drivers if (x.get('look') or {}).get('color')}
        t['live_colours'] = widgets.colours([x.get('steamId') for x in drivers], chosen)
        t['live'] = [x for x in drivers if x.get('steamId') != self.s.get('steamId')]

    def _tt_poll_live(self):
        """(app.poll_live, every second) While the timer window is a time trial stage's: who else is on it, for the
        stage strip (as often as for a daily: livePollS on the stage, liveIdleS elsewhere; while driving signed in they
        come back with our own position). -> True when the time trial took the turn (the dailies' are not asked)."""
        slot = self._tt_focus(getattr(self, 'last_frame', None)) if self.tt else None
        if slot is None:
            return False
        t = self.tt[slot]
        j = t.get('judge')
        if not self._others_shown() or not self.api.configured or t.get('live_busy') or \
                (j and j.state == 'running' and self.s.get('token') and t.get('counts', True)):
            return True
        every = self.timing('livePollS') if j and j.state != 'waiting' else self.timing('liveIdleS')
        if time.monotonic() - t.get('live_polled', -1e9) < every:
            return True
        t['live_polled'], t['live_busy'] = time.monotonic(), True
        week = t['ch'].get('week')

        def go():
            try:
                self._tt_take_live(t, (self.api.tt_live_now(week, slot) or {}).get('drivers') or [])
            except ApiError:
                pass
            finally:
                t['live_busy'] = False
        threading.Thread(target=go, daemon=True).start()
        return True

    def _tt_standing(self, slot, title, my_ms, split, hold):
        """Where this run stands on the time trial's board, under the timer (a split, the finish)."""
        entries = ((self.tt.get(slot) or {}).get('board') or {}).get('entries', [])
        self.overlay.show_standing(title, standing(entries, self.s.get('steamId'), my_ms, split), pb_label=_('vs your best'))
        self.panel_until = time.monotonic() + hold if hold else 0
        self.panel_slot = ('tt', slot)

    def on_tt_result(self, result):
        """A time trial run with the game's official time (or a DNF without it): sent, or queued for later."""
        settings.append_result(result)
        if (is_cp(result.get('challengeId')) or is_hc(result.get('challengeId')) or is_lc(result.get('challengeId')) or is_pt(result.get('challengeId'))) and \
                self.crew_for(result.get('challengeId')) is not None:
            # (a COPILOT crew's run, REMIX's: its own board, finished or not)
            self.crew_for(result.get('challengeId')).on_result(result)
            return
        slot = parse_id(result.get('challengeId')) or 1
        if result.get('status') != 'finished':     # (no official time from the game after all: nothing to send)
            self.sub_l.configure(text=_('TT%d: not sent (%s). %s') % (slot, local(result.get('reason')) or _('DNF'), AGAIN))
            return
        if not self.api.configured:
            return
        if not self.s.get('token'):
            from . import __version__
            self.api._queue(dict(result, appVersion=__version__))
            self.sub_l.configure(text=_('Sign in with Steam to put this run on the time trial board.'))
            return
        c = _c()

        def go():
            said = None
            try:
                r = self.api.submit(result)
                msg = result_text(slot, r)
                if isinstance(r, dict) and r.get('rank'):
                    said = ((_('NEW BEST ·') + ' ') if r.get('best') else (_('BEST STAYS ·') + ' ')) + _('P%s OF %s') % (r['rank'], r.get('drivers') or r['rank'])
                msg += ' ' + AGAIN
                if result.get('noRallyWeekend'):      # (lost: a Single Rally Stage, most likely; app.py _lost_save)
                    msg += ' ' + waiting.SINGLE_STAGE_HINT
                c.ui(self.root, self._tt_offer_next, slot, said)
            except ApiError as e:
                if e.code == TOO_OLD:
                    msg = _('Not on the board: %s') % e
                    self.check_update()
                elif refused(e):
                    msg = _('Not counted: %s') % e
                    said = _('NOT COUNTED')
                else:
                    msg = _('Not sent yet (%s) - will retry.') % e
            c.ui(self.root, self._tt_said, slot, result.get('startedAt'), said, msg)
        threading.Thread(target=go, daemon=True).start()

    def _tt_offer_next(self, slot, said=None):
        """A run on the board: the next time trial stage offered, as the dailies' (app.py _offer_next): a card under
        the timer, DRIVE TTn (it restarts the game; F8 while the game draws it), NOT NOW. Once a week for each stage
        after each other one; only a stage entered (or free), never while a stage's clock runs."""
        if getattr(self, 'in_game_app', lambda: False)():   # (0.2: back in the game's menu, ACR DAILY opens: no card)
            return
        if slot in ONE_GO:
            return
        others = [s for s in sorted(listed(self.tt)) if s != slot and (self.tt.get(s) or {}).get('judge') and self._tt_entered(s)]
        if not others:
            return
        other = next((s for s in others if s > slot), others[0])
        week = ((self.tt.get(slot) or {}).get('ch') or {}).get('week')
        offered = self.__dict__.setdefault('_tt_offered', set())
        if (week, slot, other) in offered:
            return
        if self._tt_running() or any(d.get('judge') and d['judge'].state == 'running' for d in self.dailies.values()):
            return
        offered.add((week, slot, other))
        c = _c()
        ch = self.tt[other]['ch']
        card = getattr(self, 'tt_next_card', None)
        if card is not None and card.alive:
            card.close()
        try:
            self.tt_next_card = nextcard.NextCard(
                self.root, self._card_at(), said or (_('%s · YOUR RUN') % ('TT%d' % slot)),
                _('Next: TT%d · %s') % (other, c.stage_name(ch)), ' · '.join(x for x in (ch.get('car'), c.conditions(ch)) if x),
                _('DRIVE TT%d ›  restarts the game') % other, lambda: self.tt_drive(other, confirm=False))
        except (tk.TclError, AttributeError, TypeError):
            self.tt_next_card = None                 # (no window to put it on: the tests' bare apps)

    def _tt_said(self, slot, started, said, msg):
        t = self.tt.get(slot)
        if t and said and t.get('judge') and (t['judge'].result or {}).get('startedAt') == started:
            t['said'] = said
        self.sub_l.configure(text=msg)
        self.refresh_tt_board()

    # -------------------------------------------------------------- what the timer window and the displays show
    def _tt_focus(self, f):
        """The time trial stage the timer window is for now, or None (the dailies'): one driven, waiting for its
        official time, ready on its start line, or just finished with the game still on it; after DRIVE on the time
        trial, the one driven last, unless a daily's stage is loaded."""
        if not self.tt or not self._tt_judged():
            return None
        for slot, t in self.tt.items():
            j = t.get('judge')
            if j and (j.state == 'running' or (j.state == 'finished' and self._tt_waiting(slot, (j.result or {}).get('startedAt')))):
                return slot
        for slot, t in self.tt.items():
            j = t.get('judge')
            if j and (j.state == 'armed' or j.approaching):
                return slot
            if j and f is not None and f.track and j.state in ('finished', 'dnf', 'invalid') and j._right(f):
                return slot
        if self.drive_target == 'tt':
            for d in self.dailies.values():
                dj = d.get('judge')
                if dj and (dj.state in ('running', 'armed') or dj.approaching):
                    return None
            slot = self.tt_active if self.tt_active in self.tt else self.tt_sel
            return slot if slot in self.tt else None
        return None

    def _tt_allowed(self, f):
        """The in-game displays with 'only on the daily' on: a time trial stage being driven, waiting, or loaded."""
        if not self.tt or not self._tt_judged():
            return False
        for slot, t in self.tt.items():
            j = t.get('judge')
            if j and (j.state == 'running' or j.approaching or self._tt_waiting(slot) or (f is not None and f.track and j._right(f))):
                return True
        return False

    def _tt_rules_alert(self):
        """(app._rules_alert) A time trial stage's start line with what's wrong in the game (settings changed in its
        menu, driving aids the stage forbids): the note saying the run won't count, else None."""
        for slot, t in sorted((getattr(self, 'tt', None) or {}).items()):
            j = t.get('judge')
            if j is None or not (j.state == 'armed' or getattr(j, 'approaching', False)):
                continue
            if self.mode_rw() is False:
                if self.set_up_here() is False and self._tt_entered(slot):     # (set up by hand in the game's menus)
                    return _c().START_HEAD_NORALLY, _c().START_NORALLY, 'stop'
                continue
            problems = self.settings_changed((t.get('ch') or {}).get('weekend'))
            if problems:
                return self.problems_alert(problems, self.check_rows((t.get('ch') or {}).get('weekend')))
            cp = self.crew_for((t.get('ch') or {}).get('id')) if slot in ONE_GO else None
            if cp is not None:                     # (COPILOT, REMIX: one go; COPILOT: the game's co-driver off)
                return cp.start_alert()
        return None

    def _tt_overlay_state(self, f):
        """(status, sub-line, overlay args) while the timer window is the time trial's, else None."""
        slot = self._tt_focus(f)
        if slot is None:
            return None
        c = _c()
        t = self.tt[slot]
        j, ch = t.get('judge'), t['ch']
        stage = (('%s · %s' % (ch.get('code') or 'LICENCE', (ch.get('title') or '').upper())) if slot == LC_SLOT else
                 '%s · SS%s' % ((ch.get('who') or '?').upper(), ch.get('no') or '?') if slot == PT_SLOT else
                 label(slot) if slot in ONE_GO else 'TT%d · %s' % (slot, c.stage_name(ch, short=True).upper()))
        if not j:
            return _('TT%d has no route yet') % slot, '', ('offline', stage, 0, 0, _('No route for this stage yet'), c.MUTED)
        signed = bool(self.s.get('token'))
        if j.state == 'running':
            gap = j.gap_ms
            if j.paused:
                line, lc = _('PAUSED · the run carries on with the clock'), c.SOFT
            elif gap is not None:
                line = _('vs %s  %s%.2f') % (t.get('ghost_name') or 'P1', '+' if gap >= 0 else '−', abs(gap) / 1000)
                lc = c.SLOW if gap > 0 else c.GOOD
            else:
                line, lc = (_('CODRIVER · %d%%') if slot == CP_SLOT else _('REMIX · %d%%') if slot == HC_SLOT
                            else 'PARTY · %d%%' if slot == PT_SLOT else _('LICENCE TEST · %d%%') if slot == LC_SLOT
                            else _('Time trial · %d%%')) % round(j.progress * 100), c.SOFT
            shown = j.total_ms
            lic = getattr(self, 'licences', None) if slot == LC_SLOT else None
            if lic is not None and not j.paused and stretch(t.get('ch'), j.progress):
                # (a licence test: the section's own clock, then its result as the section is left: licences.py)
                shown, line, lc = lic.live_view(t, j)
            if not t.get('counts', True):
                line, lc = _('NOT ENTERED · this run does not count'), c.BAD
            elif t.get('changed'):
                line, lc = self.problems_line(t['changed'])
            elif t.get('norally'):
                line, lc = c.PRACTICE_LINE, c.MUTED
            elif not signed:
                line += ('   ' + _('· not signed in'))
            return j.message, '', ('live', stage, shown, j.resets, line, lc)
        if j.state in ('finished', 'dnf', 'invalid') and t.get('norally'):    # practice: not in the Rally Weekend
            line, lc = self.problems_line(t['changed']) if t.get('changed') else (c.PRACTICE_LINE, c.MUTED)
            return j.message, '', ('standby', stage, (j.result or {}).get('clockMs', j.total_ms), j.resets, line, lc)
        if j.state == 'finished':
            if not t.get('counts', True):
                return j.message, '', ('finished', stage, j.total_ms, j.resets, _('Not counted: enter TT%d first (DRIVE)') % slot, c.BAD)
            after = self.party.rally_line(t) if slot == PT_SLOT else None     # (a party rally: who takes over at the Service Park)
            if after:
                return j.message, '', ('finished', stage, j.total_ms, j.resets, after, c.SOFT)
            if self._tt_waiting(slot, (j.result or {}).get('startedAt')):
                return j.message, '', ('finished', stage, j.total_ms, j.resets, self._next_line(), c.SOFT)
            lic = getattr(self, 'licences', None) if slot == LC_SLOT else None
            seen = lic.finished_view(t, t.get('said'), signed) if lic is not None else None
            if seen:                               # (a licence test: the section's time, its result being sent)
                return j.message, '', ('finished', stage, seen[0], j.resets, seen[1], c.ACC_TEXT)
            return j.message, '', ('finished', stage, j.total_ms, j.resets,
                                   t.get('said') or (_('Sending...') if signed else _('Sign in to submit')), c.ACC_TEXT)
        if j.state in ('dnf', 'invalid'):
            r = j.result or {}
            return j.message, '', (j.state, stage, r.get('clockMs', 0), r.get('resets', 0),
                                   (('%s' if str((t.get('ch') or {}).get('id', '')).startswith('cx:') else _('%s · the crew\'s DNF'))
                                    if slot == CP_SLOT else '%s' if slot == PT_SLOT else _('%s · over until tomorrow') if slot == HC_SLOT
                                    else _('%s · not sent'))
                                   % i18n.cap(local(r.get('reason') or j.state)), c.BAD)
        if j.state == 'armed':
            if not self._tt_entered(slot):
                return j.message, '', ('ready', stage, 0, 0, _('NOT ENTERED · click DRIVE on TT%d to enter') % slot, c.BAD)
            if self.mode_rw() is False and self.set_up_here() is False:    # (set up by hand in the game's menus)
                return j.message, '', ('ready_off', stage, 0, 0, c.PRACTICE_LINE, c.MUTED)
            problems = self.settings_changed(ch.get('weekend')) if self.mode_rw() is not False else None
            if problems:                           # (changed in the game's menu, or aids it doesn't allow)
                return j.message, '', ('ready_off', stage, 0, 0) + self.problems_line(problems)
            if slot in ONE_GO:                     # (COPILOT / CASUAL / REMIX: good luck, and what ends it)
                cp = self.crew_for(ch.get('id'))
                line, lc = cp.armed_line() if cp is not None else (_('Good luck!'), c.SOFT)
                return j.message, '', ('ready', stage, 0, 0, line, lc)
            best = (ch.get('me') or {}).get('bestMs')
            mine = next((e for e in (t.get('board') or {}).get('entries', []) if e.get('steamId') == self.s.get('steamId')), None)
            best = mine['totalMs'] if mine else best
            # (short: the start card's box is narrow, 19 Nov 2026 "text is too long it goes over rectangle")
            line = _('Your best %s') % fmt_ms(best) if best else _('Good luck!')
            return j.message, '', ('ready', stage, 0, 0, line, c.SOFT)
        if f is None:
            return _('Waiting for Assetto Corsa Rally'), '', ('standby', _('TIME TRIAL · TT%d') % slot, 0, 0, _('Waiting for the game'), c.MUTED)
        if j.approaching:
            return j.message, '', ('standby', stage, 0, 0, _('Drive up to the start line'), c.SOFT)
        if slot in ONE_GO:
            return j.message, '', ('standby', stage, 0, 0, _('At the Service Park: START STAGE'), c.MUTED)
        return (j.message, '', ('standby', stage, 0, 0, _('TT%d: Rally Weekend › START RALLY') % slot, c.MUTED))

    def _tt_footer(self):
        """The footer's closing time while the tab is open: '   ·   time trial closes in 3 d 4 h', else ''."""
        info = self.tt_info or {}
        if not self.tt_view or not info.get('on') or not info.get('endsAt'):
            return ''
        left = info['endsAt'] - time.time() * 1000
        return ('   ' + _('·   time trial closes in %s')) % _left(left) if left > 0 else ('   ' + _('·   time trial closed'))

