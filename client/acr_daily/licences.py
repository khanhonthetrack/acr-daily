"""CAREER > LICENCES (server src/licences.js; the user, 7 Dec 2026): five licences, Rookie to World, each a set of short
tests, every test one thing to learn with its own car, conditions and a short stage made for it: a road written as pace
notes, which ACR Remixer (remix.py, from 0.4.5: build --pacenotes) makes on this PC between the start and the finish of
one of the game's stages. The same notes make the same stage on every PC.

DRIVE on a test (the in-game CAREER tab, ig_career.py):
  1. ACR Remixer (fetched once, remix.fetch) makes the test's stage in the app's folder (a minute or two; the game may
     run), the first time only;
  2. its centre line, length and timed section go to the server (the first app's stays). Each test is short (15 to 30
     seconds, the user 7 Dec 2026: "one turn, one U turn"): only the road written as notes is timed, the section
     between the level's own start piece (an untimed run-up) and its finish piece (the run-out); medal times are fixed;
  3. the game is closed, the stage put into it (the game reads its mods as it starts), and started again on a Single
     Rally Stage on it with the test's car and conditions (its save set up); with the stage already in the running game,
     DRIVE holds the test and says where it is in the game's menu (Single Rally Stage), no restart;
  4. the run is judged as a time trial stage's (the app's tt under LC_SLOT, never shown as a time trial) and sent to
     /api/licences/runs at the finish (the time is the section's, from the trace: no result of the game's to wait for).
     RESTART in the game for another go, as often as you like: the best stays.
"""
import threading
import time

from . import setupprogress
from .i18n import _

LC_SLOT = 93                     # a licence test's stage in the app's tt (ttui.py: never shown as a time trial's)
NAME = 'LICENCE'
REFRESH_S = 60.0
MADE_S = 20.0                    # a stage that took longer than this to make: DRIVE was not pressed just now
MEDAL_NAMES = {'gold': 'GOLD', 'silver': 'SILVER', 'bronze': 'BRONZE'}


def stage_timed(ch):
    """A test timed from the start line to the finish line by the game's own clock (the server's timing 'stage', from
    remixer acrd.13: its lines at the ends of its section; the user, 13 Dec 2026: "the time on the whole stage
    matters"), not by its section from the trace."""
    return (ch or {}).get('timing') == 'stage'


def stretch(ch, progress):
    """Where on a test's stage the car is: 'run-up' (before the timed section), 'timed' or 'run-out' (after it); None
    without a section. Timed start to finish: 'stage' all the way (the game's clock is the test's)."""
    if stage_timed(ch):
        return 'stage'
    sec, length = (ch or {}).get('section'), (ch or {}).get('lengthM')
    if not sec or not length:
        return None
    at = (progress or 0) * length
    return 'run-up' if at < sec[0] else 'timed' if at <= sec[1] else 'run-out'


RANK = {'bronze': 1, 'silver': 2, 'gold': 3}


def medal_of(medals, ms):
    """The medal a section time earns ('gold' / 'silver' / 'bronze' / None), as the server's licences.js medalOf."""
    if not medals or ms is None:
        return None
    return next((k for k in ('gold', 'silver', 'bronze') if medals.get(k) and ms <= medals[k]), None)


def verdict(ch, ms, resets=0):
    """A run's section time against the test's medals and my best (as the server knows them):
    (headline for the standings card, line for the timer, good?): a new medal, a new best, or what's missing."""
    ch = ch or {}
    if resets:
        return _('RESPAWN · NOT COUNTED'), _('A respawn: not counted'), False
    medals = ch.get('medals') or {}
    me = ch.get('me') or {}
    best, had = me.get('bestMs'), me.get('medal')
    med = medal_of(medals, ms)
    pb = best is None or ms < best
    up = RANK.get(med or '', 0) > RANK.get(had or '', 0)
    if med and up:
        head = _('%s MEDAL!') % medal_name(med)
    elif med:
        head = medal_name(med)
    else:
        head = _('NO MEDAL')
    if pb and best is not None:
        head += ' · ' + _('NEW BEST')
    line = _fmt(ms) + ' · ' + head
    if med != 'gold' and medals.get('gold'):
        line += ' · ' + (_('gold %s') % _fmt(medals['gold']))
    return head, line, bool(up or (pb and med))


def LC_REMIXER(tests):
    """The remixer version the tests are made with (the server's LC.build, in each test's remix)."""
    from . import remix
    return next((t['remix']['version'] for t in tests if t.get('remix')), remix.INSTALLER)


def is_lc(cid):
    return str(cid or '').startswith('lc:')


def damage_words(damage):
    """A test whose car starts broken: its damage in words, "ENGINE 55 % · GEARBOX 50 %" ('' for a whole car)."""
    names = {'engine': _('Engine'), 'gearbox': _('Gearbox'), 'radiator': _('Radiator')}
    out = []
    for k, v in sorted((damage or {}).items(), key=lambda kv: kv[0].lower()):
        if isinstance(v, (int, float)) and not isinstance(v, bool):
            out.append('%s %d %%' % (names.get(str(k).lower(), str(k)).upper(), round(v)))
    return ' · '.join(out)


def medal_name(m):
    return {'gold': _('GOLD'), 'silver': _('SILVER'), 'bronze': _('BRONZE')}.get(m, '')


class Licences:
    SLOT = LC_SLOT

    def __init__(self, app):
        self.app = app
        self.data = None             # GET /api/licences (None: not in yet)
        self.boards = {}             # test id -> its board
        self.ch = None               # the test being driven (its stage made here: route, length)
        self.test = None
        self.phase = 'idle'          # idle | fetching | building | installing | driving | failed
        self.progress = (0.0, '')
        self._stood = setupprogress.Stood()
        self.msg = ''
        self.last = {}               # test id -> my last run's words ('GOLD · P3 OF 12', 'NEW BEST'...)
        self._at = -1e9
        self._busy = False
        self.batch = None            # BUILD ALL: {'lic', 'tests', 'i', 'n', 'code', 'f', 'failed', 'stop', 'done'}

    # ---- the licences
    def refresh(self, force=False):
        a = self.app
        if self._busy or (not force and time.monotonic() - self._at < REFRESH_S) or not a.api.configured:
            return
        self._at, self._busy = time.monotonic(), True

        def go():
            try:
                d = a.api.licences()
            except Exception:
                d = None
            finally:
                self._busy = False
            if d is not None:
                a.root.after(0, self._take, d)
        threading.Thread(target=go, daemon=True).start()

    def _take(self, d):
        self.data = d

    def board(self, test, force=False):
        """A test's board (fetched in a thread; None until it is in)."""
        b = self.boards.get(test)
        if b is not None and not force and time.monotonic() - b.get('_at', 0) < REFRESH_S:
            return b
        if not self.boards.get('_busy_' + test):
            self.boards['_busy_' + test] = True

            def go():
                try:
                    r = self.app.api.licences_board(test)
                    r['_at'] = time.monotonic()
                    self.boards[test] = r
                except Exception:
                    pass
                finally:
                    self.boards.pop('_busy_' + test, None)
            threading.Thread(target=go, daemon=True).start()
        return b

    def current(self):
        """The highest licence I hold (a medal on every test): {'id', 'name', 'gold'}, or None (none yet, or not in yet)."""
        held = [x for x in (self.data or {}).get('licences') or [] if x.get('earned')]
        if not held:
            return None
        x = held[-1]
        return {'id': x['id'], 'name': x.get('name') or x['id'], 'gold': bool(x.get('gold'))}

    def tests(self):
        return [t for lic in (self.data or {}).get('licences') or [] for t in lic.get('tests') or []]

    def test_of(self, test):
        return next((t for t in self.tests() if t.get('test') == test), None)

    def busy(self):
        return self.phase in ('fetching', 'building', 'installing') or self.batching()

    def batching(self):
        return bool(self.batch) and not self.batch.get('done')

    def built(self, test):
        """Is the test's stage made on this PC already?"""
        from . import remix
        t = self.test_of(test)
        return bool(t and remix.built(t['remix']['name'], t['remix'].get('version')))

    def built_count(self, lic):
        from . import remix
        tests = next((x.get('tests') or [] for x in (self.data or {}).get('licences') or [] if x['id'] == lic), [])
        return sum(1 for t in tests if remix.built(t['remix']['name'], t['remix'].get('version'))), len(tests)

    # ---- BUILD ALL (the user, 7 Dec 2026: "add a button to build all stages ... just press a button and go afk")
    def build_all(self, lic, drive=True):
        """Every test's stage of a licence made on this PC, a few at a time (remix.at_once; the game may run meanwhile), then all of
        them put into the game in one go (closed for it once) and the game started on the first test without gold:
        after that, every test of the licence is driven with no restart in between. drive False (the launcher's
        LICENCES, the game not running): the stages made and put in, the game left closed."""
        if self.busy():
            return
        tests = next((x.get('tests') or [] for x in (self.data or {}).get('licences') or [] if x['id'] == lic), [])
        if not tests:
            return
        game = _game()
        if not game:
            self.msg, self.phase = _("Assetto Corsa Rally wasn't found on this PC."), 'failed'
            return
        self.batch = {'lic': lic, 'tests': [dict(t) for t in tests], 'i': 0, 'n': len(tests), 'code': '', 'f': 0.0,
                      'failed': [], 'stop': False, 'done': False, 'installing': False, 'drive': drive}
        self.phase, self.msg = 'idle', ''
        from . import remix
        short = remix.short_of_space(sum(1 for t in tests if not remix.built(t['remix']['name'], t['remix'].get('version'))), game)
        if short:
            said = _('Not enough free disk space: about %d GB needed on %s.') % short
            self.batch.update(done=True, said=said, error=said)
            return
        threading.Thread(target=self._batch, args=(game,), daemon=True).start()

    def stop_all(self):
        if self.batching():
            self.batch['stop'] = True

    def batch_fraction(self):
        """How far BUILD ALL is, 0 to 1 (the stages being made, then all of them going into the game), None when none is on."""
        b = self.batch
        return min(1.0, max(0.0, b.get('all') or 0.0)) if self.batching() else None

    def remove(self, lic):
        """Every stage of a licence out of the game and off this PC (the launcher; the game closed)."""
        from . import remix
        game = _game()
        tests = next((x.get('tests') or [] for x in (self.data or {}).get('licences') or [] if x['id'] == lic), [])
        if self.busy() or not game or not tests:
            return
        self.batch, self.phase, self.msg = None, 'installing', _('Taking the stages out...')
        self.removing = lic

        def go():
            try:
                remix.take_out([t['remix']['name'] for t in tests], game)
                said = ''
            except remix.RemixError as e:
                said = _("The stages couldn't be taken out: %s") % e.detail
            self.phase, self.msg, self.removing = 'idle', said, None
        threading.Thread(target=go, daemon=True).start()

    def batch_status(self):
        """BUILD ALL's line: where it is, or how it ended ('' when there's none)."""
        b = self.batch
        if not b:
            return ''
        if b.get('done'):
            return b.get('said') or ''
        if b.get('installing'):                      # (a whole licence is 15 to 20 GB: minutes on a hard drive)
            return b.get('putting') or _('Putting %d stages into the game...') % b['n']
        if b.get('stop'):
            return _('Stopping after this stage...')
        said = _('Building %d of %d · %s · %d%%') % (b['i'] + 1, b['n'], b['code'], round(b['f'] * 100))
        return ' · '.join(x for x in (said, self._stood.on('batch', said)) if x)

    def _batch(self, game):
        """(a thread) The licence's stages made, a few at a time (remix.at_once); their routes sent; then into the game."""
        from concurrent.futures import ThreadPoolExecutor
        from . import remix
        a, b = self.app, self.batch
        try:
            cmd = remix.fetch(LC_REMIXER(b['tests']), lambda f, w: b.update(f=f * 0.1, code=_('ACR Remixer')))
        except remix.RemixError as e:
            a.root.after(0, self._batch_end, _("ACR Remixer couldn't be fetched: %s") % e.detail)
            return
        on, lock = {}, threading.Lock()              # the ones being made: code -> how far
        ended = [0]
        names = {t['remix']['name']: threading.Lock() for t in b['tests']}
        # (the levels in turn: three tests of one big level at once would need the most memory)
        seen, order = {}, []
        for k, t in enumerate(b['tests']):
            lv = t['remix'].get('level')
            seen[lv] = seen.get(lv, 0) + 1
            order.append((seen[lv], k, t))
        order = [x[2] for x in sorted(order, key=lambda x: x[:2])]

        def say():
            if on:
                b.update(code=', '.join(on), f=sum(on.values()) / len(on))
            b['all'] = (ended[0] + sum(on.values())) / b['n']

        def make(t):
            # (the game started meanwhile, or another program: the ones on their way first, then the next)
            while on and not b['stop'] and remix.free_gb() < remix.BUILD_GB:
                time.sleep(3)
            if b['stop']:
                return
            code, rx = t.get('code') or '', t['remix']

            def at(f, _w=None):
                with lock:
                    on[code] = f
                    say()
            at(0.0)
            try:
                one(t, rx, at)
            finally:
                with lock:
                    on.pop(code, None)
                    ended[0] += 1
                    b['i'] = min(b['i'] + 1, b['n'] - 1)      # (batch_status: "Building <i + 1> of <n>")
                    say()

        def one(t, rx, at):
            try:
                with names[rx['name']]:              # (one name, one build)
                    remix.build(rx, game, cmd, at)
                pts, length = remix.route(rx['name'])
                sec = remix.section(rx['name'])
            except remix.RemixError as e:
                b['failed'].append('%s (%s)' % (t.get('code'), e.detail))
                return
            try:
                a.api.licences_route(t['test'], pts, round(length), sec)
            except Exception:
                pass
        n = remix.at_once()
        if n == 1:
            for t in b['tests']:
                make(t)
        else:
            with ThreadPoolExecutor(max_workers=n) as ex:
                list(ex.map(make, order))
        self._at = -1e9
        made = [t for t in b['tests'] if remix.built(t['remix']['name'], t['remix'].get('version'))]
        if not made and b['stop']:                   # (STOP before the first one: nothing to say)
            b.update(done=True, said='')
            return
        if not made:
            a.root.after(0, self._batch_end, _('No stage could be made: %s') % '; '.join(b['failed']))
            return
        a.root.after(0, self._batch_install, game, cmd, made)

    def _batch_install(self, game, cmd, made):
        """All the made stages into the game at once (closed for it, if it runs), then the game on the first test
        without gold."""
        from . import remix, saveslot
        a, b = self.app, self.batch
        b.update(installing=True, all=0.0)           # (the bar from its start again: another step)
        names = list(dict.fromkeys(t['remix']['name'] for t in made))

        def put_in():
            try:                                     # (the words for the window up while the game is closed)
                self.app.sub_l.configure(text=_('Putting the new stages into the game...'))
            except Exception:
                pass

            def say(text):
                b['putting'] = text                  # (batch_status: the launcher's page, the game's once it is back)
                try:
                    a.root.after(0, lambda: a.sub_l.configure(text=text))
                except Exception:
                    pass

            def go():
                try:
                    # (each stage a minute or so: the window up while the game is closed says how far, 13 Dec 2026)
                    shown = [None]

                    def far(i, of, f):
                        b['all'] = f
                        t = _('Putting the new stages into the game: %d of %d...') % (i, of) + ' %d%%' % int(f * 100)
                        if t != shown[0]:
                            shown[0] = t
                            say(t)
                    with setupprogress.job(['copy'] * len(names) + ['tables', 'list', 'tables']) as job:
                        remix.install_all(names, game, cmd, lambda i, of, f: (job.share(f, len(names)), far(i, of, f)))
                        say(_('Adding them to the stage list...'))
                        remix.relist(game, job.tell)
                except remix.RemixError as e:
                    a.root.after(0, self._batch_end, _("The stages couldn't be put into the game: %s") % e.detail)
                    return
                a.root.after(0, self._batch_end, None)
            threading.Thread(target=go, daemon=True).start()
        def when_closed():
            # (from the launcher: the game is the player's to close, they may be on a stage; in the game, asked before)
            if b.get('stop'):
                b.update(done=True, installing=False, waiting=False, said='')
            elif saveslot.game_running():
                b.update(waiting=True, putting=_('Waiting for the game to close'))
                a.root.after(3000, when_closed)
            else:
                b.update(waiting=False, putting='')
                put_in()
        if saveslot.game_running() and not b.get('drive', True):
            when_closed()
        elif saveslot.game_running():
            a._close_when_off(NAME, put_in)          # (minutes later: never while the driver is on a stage, #133)
        else:
            put_in()

    def _batch_end(self, error):
        b = self.batch
        b['done'], b['installing'], b['error'] = True, False, error or None
        from . import remix
        n = sum(1 for t in b['tests'] if remix.built(t['remix']['name'], t['remix'].get('version')))
        if error:
            b['said'] = error
        else:
            b['said'] = _('%d of %d stages ready in the game: no more restarts for this licence.') % (n, b['n'])
            if b['failed']:
                b['said'] += ' ' + _('Not made: %s.') % ', '.join(b['failed'])
        try:
            self.app.sub_l.configure(text=b['said'])
        except Exception:
            pass
        self.refresh(force=True)
        if error or not b.get('drive', True):
            return
        # (the game on the first test without gold of the licence: as DRIVE on it)
        mine = {t['test']: t for t in self.tests()}
        nxt = next((t for t in b['tests'] if (mine.get(t['test'], t).get('me') or {}).get('medal') != 'gold'
                    and self.built(t['test'])), None)
        if nxt is not None:
            self.drive(nxt['test'])

    def status(self):
        if self.phase in ('fetching', 'building'):
            f, what = self.progress
            said = _('Making the stage · %d%%') % round(f * 100) + (' · ' + what if what else '')
            return ' · '.join(x for x in (said, self._stood.on('one', said)) if x)
        if self.phase == 'installing':
            return _('Putting the stage into the game...')
        return self.msg if self.phase in ('driving', 'failed') else ''

    # ---- DRIVE
    def at_once(self, test):
        """DRIVE on this test needs no question first (issue #228): the game isn't running, or runs with its stage in and
        needn't start again. (A rally in progress is asked about as it is set up: _to_game.)"""
        from . import ingamedrive, remix, saveslot
        ch, game = self.test_of(test), _game()
        try:
            if not ch or not game:
                return False
            if not saveslot.game_running():
                return True
            name, started = ch['remix']['name'], saveslot.game_started_at()
            put = remix.installed_at(name)
            return bool(remix.installed(game, name) and started is not None and put is not None and started > put and
                        ingamedrive.not_ready_why(self.app) in (None, 'rally') and
                        remix.table_without(game, ch.get('stageId')) is None)
        except Exception:                            # (not known: asked, as before)
            return False

    def drive(self, test):
        """A test: its stage made (the first time) and put into the game, the game on it."""
        a = self.app
        if self.busy():
            return
        ch = self.test_of(test)
        if not ch:
            return
        game = _game()
        if not game:
            self.msg, self.phase = _("Assetto Corsa Rally wasn't found on this PC."), 'failed'
            return
        self.ch, self.test = dict(ch), test
        self.board(test, force=True)                 # (its board: where the run stands as the section is left)
        self.phase, self.msg, self._asked_at = 'fetching', '', time.monotonic()
        threading.Thread(target=self._make, args=(game,), daemon=True).start()

    def _make(self, game):
        """(a thread) The remixer fetched and the stage made; then on to the game."""
        from . import remix
        a, ch = self.app, self.ch
        rx = ch['remix']

        def prog(f, what):
            self.progress = (f, what)
        try:
            self.phase = 'fetching'
            cmd = remix.fetch(rx['version'], prog)
            self.phase = 'building'
            remix.build(rx, game, cmd, prog)
            pts, length = remix.route(rx['name'])
            sec = remix.section(rx['name'])
        except remix.RemixError as e:
            a.root.after(0, self._failed, _("The stage couldn't be made on this PC: %s") % e.detail)
            return
        try:                                         # (its length and timed section; the first app's stays)
            r = a.api.licences_route(self.test, pts, round(length), sec)
            if r and r.get('section'):
                sec = r['section']
            self._at = -1e9
        except Exception:
            pass
        shown = remix.display(rx['name']) or ch.get('stageName')
        ch.update(route=pts, lengthM=round(length), section=sec, anchorStart=True, menuName=shown,
                  track=('%s %s' % (ch.get('rally') or '', shown)).strip())
        a.root.after(0, self._to_game, game, cmd)

    def _to_game(self, game, cmd):
        """The stage made: a Single Rally Stage (the user, 11 Dec 2026: RESTART after the finish for another go, another
        test picked in the game's menu, no restart of the game). The game already running with the stage in it: the test
        held and the way there said (the game's menu, no restart: the app can't set a Single Rally Stage up in the
        running game); else into the game (closed for it), the save set up on the test, the game started on it."""
        from . import remix, saveslot
        a, rx = self.app, self.ch['remix']
        self._hold()
        started = saveslot.game_started_at()
        put = remix.installed_at(rx['name'])
        mounted = remix.installed(game, rx['name']) and started is not None and put is not None and started > put
        from . import ingamedrive, waiting
        why = ingamedrive.not_ready_why(a) if mounted else None
        if mounted and why == 'packages':
            # (a package changed since the game started: it must start again to read it, the stage set up in the save)
            waiting.note('licence %s: a package changed since the game started: the game started again' % self.ch.get('code'))
            mounted = False
        if mounted:
            bad = remix.table_without(game, self.ch.get('stageId'))
            if bad is not None:
                # (its files in the game, its row not: the game crashed setting it up, #765; closed, the tables written again)
                waiting.note('licence %s: %s is not in the stage table the game loads (%s): the game started again' % (
                    self.ch.get('code'), self.ch.get('stageId'), bad or 'none'))
                mounted = False
        if mounted:
            # (the game runs with it: set up in the running game and on to its Service Park, as a daily's DRIVE
            # (ttui._tt_drive_in_game, ingamedrive.py); the user, 13 Dec 2026: "When clicking drive: it should
            # automatically move to the stage, just like dailies". Only if the mod can't: the way there in the menus)
            self._held_on()
            self.phase, self.msg = 'driving', '%s · %s' % (self.ch.get('code'), self.ch.get('objective') or '')
            if why == 'rally':
                # (a Rally Weekend of the player's in progress in the save, a ranked session's left half-driven: asked,
                # as WATCH asks, then set up over it; before, the way there by hand and no word of why, #154)
                self._ask_over_rally()
                return
            self._drive_here(why)
            return

        def put_in():
            self.phase = 'installing'
            try:                                     # (the words for the window up while the game is closed)
                self.app.sub_l.configure(text=_('Putting the new stage into the game...'))
            except Exception:
                pass

            def go():
                try:
                    new = not remix.installed(game, rx['name'])
                    with setupprogress.job((['install'] if new else []) + ['list', 'tables']) as job:
                        if new:
                            remix.install(rx['name'], game, cmd, keep=self._lc_installed(game), relist_after=False)
                        remix.relist(game, job.tell)
                        remix.tables_with(game, self.ch.get('stageId'))
                        if not new:
                            remix.mark_installed(rx['name'])
                except remix.RemixError as e:
                    a.root.after(0, self._failed, _("The stage couldn't be put into the game: %s") % e.detail)
                    return
                a.root.after(0, self._launch)
            threading.Thread(target=go, daemon=True).start()
        if saveslot.game_running():
            self.msg = _('Closing the game: it takes in the new stage as it starts again.')
            # (made for minutes: the driver may be on a stage by now, #133; pressed just now: closed at once)
            slow = time.monotonic() - getattr(self, '_asked_at', time.monotonic()) > MADE_S
            (a._close_when_off if slow else a._close_game_then)(NAME, put_in)
        else:
            put_in()

    def _drive_here(self, why=None, allow_rally=False):
        """The test set up in the running game (_to_game); if it can't be, the way there in the game's menus, and why
        in the logs."""
        from . import waiting
        a = self.app
        try:
            moved = bool(a._tt_drive_in_game(self.SLOT, allow_rally=allow_rally))
        except Exception as e:
            moved, why = False, why or repr(e)
        if moved:
            return
        waiting.note('licence %s: not set up in the running game (%s): the way there by hand' % (
            self.ch.get('code'), why or 'the time trial slot not ready'))
        self.msg = self.menu_path()
        try:
            a.sub_l.configure(text=self.msg)
        except Exception:
            pass

    def _ask_over_rally(self):
        """A Rally Weekend in progress in the save: asked whether the test goes over it (in the game when its pages are
        up, else in the window); no: the way there by hand."""
        from . import ingamedrive
        a = self.app
        held = ingamedrive.held_by_rally(a) or {}
        n = len(held.get('stages') or [])
        line = (_('Your rally in progress in the game (%d of %d stages driven) will be closed: the test sets up its own '
                  'stage. The stages you drove stay counted.') % (held.get('done') or 0, n)) if n else \
            _('Your rally in progress in the game will be closed: the test sets up its own stage.')
        go = lambda: self._drive_here('rally', allow_rally=True)                              # noqa: E731
        ig = getattr(a, 'ingame_app', None)
        if ig is not None and getattr(ig, 'shown', False):
            ig.ask(NAME, [line], _('DRIVE ANYWAY'), go)
            ig.ask_open = True
            return
        try:
            from tkinter import messagebox
            yes = messagebox.askyesno('ACR Daily', line + '\n\n' + _('Drive the test anyway?'))
        except Exception:
            yes = False
        if yes:
            go()
        else:
            self._drive_here('rally')

    def menu_path(self):
        """Where the test is in the game's menu, said to the player (a Single Rally Stage: its stage, car, weather)."""
        ch = self.ch or {}
        what = ' · '.join(x for x in (ch.get('menuName') or ch.get('stageName'), ch.get('car'),
                                      ch.get('weatherLabel'), ch.get('timeLabel')) if x)
        return (_('%s: in the game, Racing › Rally › Single Rally Stage: %s, then START RACE. After the finish, RESTART '
                  'for another go.') % (ch.get('code') or NAME, what))

    def _held_on(self):
        """The test is the one the game's frames are judged for (and its car's damage, if it starts broken)."""
        a = self.app
        try:
            a._tt_start_damage(self.ch)
        except Exception:
            pass
        a.drive_target = 'tt'
        a.tt_active = self.SLOT

    def start_again(self):
        """The game closed after the running one couldn't set the test up: _launch. When the stage wasn't in the table that
        game had loaded (drive.lua without_row; the files said it was: remix.table_without), the menu tables are written
        again first, whatever the files say."""
        from . import remix
        a = self.app
        if not str(getattr(a, 'drive_why', '') or '').startswith('no stage row'):
            self._launch()
            return
        game = _game()
        self.phase = 'installing'

        def go():
            if not remix.refresh_tables(game, force=True):
                a.root.after(0, self._failed, _("The stage couldn't be put into the game: %s") %
                             "the game's stage list couldn't be written")
                return
            a.root.after(0, self._launch)
        threading.Thread(target=go, daemon=True).start()

    def _launch(self):
        """The game closed: its save set up on the test as a Single Rally Stage, the game started on it."""
        from . import saveslot
        a = self.app
        try:
            saveslot.write_daily(self.ch)
        except saveslot.SaveError as e:
            self._failed('%s' % e)
            return
        self._held_on()
        self.phase, self.msg = 'driving', '%s · %s' % (self.ch.get('code'), self.ch.get('objective') or '')
        path = _('In the game: Racing › Rally › Single Rally Stage › START RACE. After the finish, RESTART for another go.')
        try:
            a.sub_l.configure(text=(_('Starting the game...') + ' ') + path)
            saveslot.launch_game(set_up=True)
        except OSError:
            try:
                a.sub_l.configure(text=(_('Test set up. Start the game from Steam.') + ' ') + path)
            except Exception:
                pass
        except Exception:
            pass
        if a.s.get('autoDrive'):
            try:
                from . import autodrive
                if getattr(a, 'auto', None):
                    a.auto.cancel()
                a.auto = autodrive.AutoDrive(lambda x: a.root.after(0, a.sub_l.configure, {'text': x}), 'single').start()
            except Exception:
                pass

    def _lc_installed(self, game):
        """This licence's other stages in the game already (kept when one more goes in: no restart between them)."""
        from . import remix
        lic = (self.ch or {}).get('licence')
        names = [t['remix']['name'] for l in (self.data or {}).get('licences') or [] if l['id'] == lic
                 for t in l.get('tests') or []]
        return [n for n in names if remix.installed(game, n)]

    def _hold(self):
        """The test's stage in the app's tt, under LC_SLOT, judged as a time trial stage's."""
        from .judge import Judge
        a = self.app
        a.tt[self.SLOT] = {'ch': self.ch, 'judge': Judge(self.ch), 'board': self.boards.get(self.test), 'ghost_for': None,
                           'ghost_name': None, 'ghosts': None, 'ghost_loading': set(), 'licence': True}

    def _failed(self, text):
        self.phase, self.msg = 'failed', text
        try:
            self.app.sub_l.configure(text=text)
        except Exception:
            pass

    # ---- on the stage (ttui's hooks for a stage of its own)
    def start_alert(self):
        ch = self.ch or {}
        rule = (_('Timed from the start line to the finish line. Keep it clean: a respawn does not count.')
                if stage_timed(ch) else
                _('Only the section after the run-up is timed. Keep it clean: a respawn does not count.'))
        return ('%s · %s' % (ch.get('code') or NAME, (ch.get('title') or '').upper()),
                (ch.get('objective') or '', rule, self._medal_line()), 'info')

    def _medal_line(self):
        m = (self.ch or {}).get('medals')
        if not m:
            return ''
        return _('Gold %s · Silver %s · Bronze %s') % (_fmt(m['gold']), _fmt(m['silver']), _fmt(m['bronze']))

    def armed_line(self):
        from .ttui import _c
        m = (self.ch or {}).get('medals')
        return (_('Gold: %s') % _fmt(m['gold']) if m else (self.ch or {}).get('focus') or _('Good luck!')), _c().SOFT

    def watch_run(self, t, j, evs):
        """Every frame on the test's stage: the section's clock (from where the run crosses into the section to where it
        leaves it), and as it is left, the run's result there and then (the user, 7 Dec 2026: "after timed section
        should show sending result stuff if a personal record is broken or if a new medal is achieved"): its time,
        its medal, a new best or a new medal, and where it would stand on the board (the standings card under the
        timer). The run is sent once the game's official result is in, at the finish (on_result)."""
        if 'start' in evs:
            t['lc'] = {}
        st = t.setdefault('lc', {})
        if stage_timed(t.get('ch')):              # (timed start to finish: the game's clock, judged at its finish)
            return []
        if j.state != 'running' or st.get('out') is not None:
            return []
        where = stretch(t.get('ch'), j.progress)
        if where in ('timed', 'run-out') and st.get('in') is None:
            st['in'] = j.total_ms
        if where == 'run-out' and st.get('in') is not None:
            st['out'] = j.total_ms
            st['ms'] = max(0, st['out'] - st['in'])
            st['resets'] = j.resets
            st['verdict'] = verdict(t.get('ch'), st['ms'], j.resets)
            try:
                t['board'] = self.boards.get((t.get('ch') or {}).get('test')) or t.get('board')
                head = st['verdict'][0]
                self.app._tt_standing(self.SLOT, head, st['ms'], None, hold=10.0)
            except Exception:
                pass
        return []

    def live_view(self, t, j):
        """(ms, line, colour) for the timer while the test is driven: the run-up (not timed: 0), the section (its own
        clock, the gold to beat), the run-out (the section's time, its medal, new best, to be sent at the finish)."""
        from .ttui import _c
        c = _c()
        st = t.get('lc') or {}
        ch = t.get('ch') or {}
        m = ch.get('medals') or {}
        if stage_timed(ch):                        # (the game's own clock, start line to finish line, and the gold)
            line = _('LICENCE TEST · %d%%') % round(j.progress * 100)
            if m.get('gold'):
                line += ' · ' + _('Gold: %s') % _fmt(m['gold'])
            ahead = m.get('gold') is None or j.total_ms <= m['gold']
            return j.total_ms, line, c.GOOD if ahead else c.SOFT
        if st.get('out') is not None:
            head, line, good = st['verdict']
            return st['ms'], '%s · %s' % (line, _('sent at the finish')), c.GOOD if good else c.SOFT
        if st.get('in') is not None:
            return max(0, j.total_ms - st['in']), (_('TIMED SECTION · gold %s') % _fmt(m['gold']) if m.get('gold')
                                                    else _('TIMED SECTION')), c.GOOD
        return 0, _('RUN-UP · NOT TIMED'), c.SOFT

    def finished_view(self, t, said, signed):
        """(ms, line) at the finish: the section's time, and the server's word (or SENDING...)."""
        st = t.get('lc') or {}
        if stage_timed(t.get('ch')):              # (the run's own clock at the finish line, its medal and best)
            j = t.get('judge')
            r = (getattr(j, 'result', None) or {}) if j is not None else {}
            if r.get('clockMs') is None:
                return None
            st['ms'] = r['clockMs']
            st['verdict'] = verdict(t.get('ch'), r['clockMs'], r.get('resets') or 0)
        if st.get('ms') is None:
            return None
        if said:
            return st['ms'], said
        return st['ms'], ('%s · %s' % (st['verdict'][1], _('SENDING...')) if signed else _('Sign in to submit'))

    def on_result(self, result):
        """A run with the game's official result: to the server (finished only). Drive it again any time."""
        a = self.app
        test = (self.ch or {}).get('test')
        if result.get('status') != 'finished':
            text = _('%s: not sent (%s). RESTART for another go.') % ((self.ch or {}).get('code') or NAME,
                                                                         result.get('reason') or _('DNF'))
            self._said(text, _('DNF'))
            return
        if not a.api.configured or not a.s.get('token'):
            self._said(_('Sign in with Steam to put your time on the board.'), _('NOT SENT'))
            return

        def go():
            try:
                r = a.api.licences_run(result)
                med = r.get('medal')
                code = (self.ch or {}).get('code') or NAME
                if r.get('counted') is False:
                    a.root.after(0, self._said, _('%s: a respawn: not counted. RESTART for a clean run.') % code,
                                 _('NOT COUNTED'))
                    return
                ch = self.ch or {}
                head = verdict(ch, r.get('totalMs'))[0]       # (against my best before this run: a new medal, a new best)
                said = _('SENT') + ' · ' + _fmt(r.get('totalMs')) + ' · ' + head + ' · ' + \
                    (_('P%s OF %s') % (r.get('rank'), r.get('drivers')))
                ch['me'] = dict(ch.get('me') or {}, bestMs=r.get('bestMs'), medal=r.get('bestMedal'))
                text = '%s: %s' % (code, (_('%s medal!') % medal_name(med) if med else _('No medal this time.')))
                if r.get('bestMedal') == 'gold':
                    text += ' ' + _('Gold: this test is passed.')
                text += ' ' + (_('New best: %s.') % _fmt(r.get('totalMs')) if r.get('best') else
                               _('Your best stays %s.') % _fmt(r.get('bestMs')))
                if not med and r.get('medals'):
                    text += ' ' + _('Bronze is %s.') % _fmt(r['medals']['bronze'])
            except Exception as e:
                text, said = _('Not sent: %s') % e, _('NOT SENT')
            a.root.after(0, self._said, text, said)
        threading.Thread(target=go, daemon=True).start()

    def _said(self, text, said):
        a = self.app
        t = (getattr(a, 'tt', None) or {}).get(self.SLOT)
        if t is not None:
            t['said'] = said
        if self.test:
            self.last[self.test] = said
            self.boards.pop(self.test, None)
        self.msg, self.phase = text, 'idle'
        try:
            a.sub_l.configure(text=text)
        except Exception:
            pass
        self.refresh(force=True)


def _game():
    try:
        from .modinstall import game_dir
        return game_dir()
    except Exception:
        return None


def _fmt(ms):
    if not ms:
        return '–'
    m, s = divmod(ms / 1000.0, 60)
    return '%d:%04.1f' % (m, s)
