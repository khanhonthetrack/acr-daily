"""REMIX (server src/hardcore.js): the community's hardcore daily, a third one beside the two official dailies (the
user, 2 Dec 2026). Every day a stage nobody has driven, made on this PC by ACR Remixer (remix.py) from the game's own
roads; Hardcore Mode, no ABS or traction control (starting handbrake, gearbox and clutch assist allowed: rules
startAssist, the user 4 Dec 2026), no manual respawn, one go. A finish pays 50 credits.

DRIVE (the in-game DAILIES page's third card, ig_daily.py):
  1. the go is asked for (POST /api/hardcore/start): it is mine from then on, and only then does the server say which
     stage (the remixer's three numbers), so nobody makes it to practise first;
  2. ACR Remixer (fetched once, remix.fetch) makes the stage in the app's folder (a minute or two; the game may run);
  3. the game is closed, the stage put into it and ACR DAILY's one stage list made again (the game reads its mods as
     it starts), the save set to a one-stage Rally Weekend on it with the day's rules, and the game started again;
  4. the run is judged as a time trial stage's (the app's tt under HC_SLOT, ttui.py, never shown as a time trial), and
     sent to /api/hardcore/runs, finished or not: there is no second go.
A stage the remixer couldn't make gives the go back (POST /release).
"""
import threading
import time

from .i18n import _

HC_SLOT = 91                     # REMIX's stage in the app's tt (ttui.py: never shown, never fetched as a time trial's)
NAME = 'REMIX'
DAY_S = 60.0                     # the day and its board, this often while a page shows them


def is_hc(cid):
    return str(cid or '').startswith('hc:')


class Hardcore:
    SLOT = HC_SLOT

    def __init__(self, app):
        self.app = app
        self.day = None              # GET /api/hardcore (None: not in yet)
        self.board = None
        self.ch = None               # my go's stage (POST /start)
        self.phase = 'idle'          # idle | starting | fetching | building | installing | driving | sent | failed
        self.progress = (0.0, '')    # the remixer's (fraction, what) while it works
        self.msg = ''
        self.final = ''
        self._at = -1e9
        self._busy = False

    # ---- the day
    @property
    def on(self):
        return bool((self.day or {}).get('on'))

    def refresh(self, force=False):
        a = self.app
        if self._busy or (not force and time.monotonic() - self._at < DAY_S) or not a.api.configured:
            return
        self._at, self._busy = time.monotonic(), True

        def go():
            try:
                day, board = a.api.hardcore(), None
                if day and day.get('on'):
                    board = a.api.hardcore_board()
            except Exception:
                day = board = None
            finally:
                self._busy = False
            if day is not None:
                a.root.after(0, self._take, day, board)
        threading.Thread(target=go, daemon=True).start()

    def _take(self, day, board):
        self.day, self.board = day, board          # (the in-game page is drawn anew every tick: it shows)
        slot = getattr(self.app, 'tt', {}).get(self.SLOT) if board else None
        if slot is not None and (slot.get('ch') or {}).get('date') == board.get('date'):
            slot['board'] = board

    def driven(self):
        """My go today is over (finished or DNF)."""
        return ((self.day or {}).get('go') or {}).get('state') in ('finished', 'dnf')

    def status(self):
        """One line for the card: what my go is doing, or what it was."""
        if self.phase in ('fetching', 'building'):
            f, what = self.progress
            return _('Making the stage · %d%%') % round(f * 100) + (' · ' + what if what else '')
        if self.phase == 'installing':
            return _('Putting the stage into the game...')
        if self.phase in ('starting', 'driving', 'failed', 'sent') and self.msg:
            return self.msg
        go = (self.day or {}).get('go') or {}
        if go.get('state') == 'finished':
            return _('Survived: %s') % _fmt(go.get('totalMs'))
        if go.get('state') == 'dnf':
            return _("DNF. It's over until tomorrow.")
        if go.get('state') == 'started':
            return _('Your go is on: DRIVE takes you back to the stage.')
        return ''

    # ---- DRIVE
    def drive(self):
        """My one go: asked for, the stage made and put into the game, the game on it."""
        a = self.app
        if self.phase in ('starting', 'fetching', 'building', 'installing'):
            return
        if not a.s.get('token'):
            self.msg = _('Sign in with Steam first: REMIX is one go, on the board.')
            self.phase = 'failed'
            return
        game = _game()
        if not game:
            self.msg, self.phase = _("Assetto Corsa Rally wasn't found on this PC."), 'failed'
            return
        self.phase, self.msg = 'starting', _('Asking for your go...')

        def go():
            try:
                r = a.api.hardcore_start()
            except Exception as e:
                a.root.after(0, self._failed, _('No go: %s') % e, False)
                return
            self.ch = r.get('ch')
            try:                                     # (the field to compare with at the splits, fresh)
                self.board = a.api.hardcore_board() or self.board
            except Exception:
                pass
            self._make(game)
        threading.Thread(target=go, daemon=True).start()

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
        except remix.RemixError as e:
            a.root.after(0, self._failed, _("The stage couldn't be made on this PC: %s") % e.detail, True)
            return
        try:                                         # (the website's map: the first app's route stays, server hardcore.js)
            a.api.hardcore_route(ch.get('date'), pts)
        except Exception:
            pass
        shown = remix.display(rx['name']) or ch.get('stageName')
        ch.update(route=pts, lengthM=round(length), anchorStart=True, menuName=shown,
                  track=('%s %s' % (ch.get('rally') or '', shown)).strip())
        a.root.after(0, self._to_game, game, cmd)

    def _to_game(self, game, cmd):
        """The stage made: into the game (closed for it, unless it already runs with it), then the game on it."""
        from . import remix, saveslot
        a, rx = self.app, self.ch['remix']
        self._hold()
        started = saveslot.game_started_at()
        put = remix.installed_at(rx['name'])
        mounted = remix.installed(game, rx['name']) and started is not None and put is not None and started > put
        if mounted:                                  # (the game runs with it: straight there, as a time trial stage)
            self.phase, self.msg = 'driving', _('REMIX: setting up your stage...')
            a._tt_drive_go(self.SLOT)
            return

        def put_in():
            self.phase = 'installing'
            try:                                     # (the words for the window up while the game is closed)
                self.app.sub_l.configure(text=_('Putting the new stage into the game...'))
            except Exception:
                pass

            def go():
                try:
                    if not remix.installed(game, rx['name']):
                        remix.install(rx['name'], game, cmd)
                    else:
                        # (in the game already, but when it went in unknown: the game is closed now, so it starts with
                        # it. Without this every DRIVE closed the game for it again, 3 Dec 2026)
                        remix.relist(game)
                        remix.mark_installed(rx['name'])
                except remix.RemixError as e:
                    a.root.after(0, self._failed, _("The stage couldn't be put into the game: %s") % e.detail, True)
                    return
                a.root.after(0, launch)
            threading.Thread(target=go, daemon=True).start()

        def launch():
            self.phase, self.msg = 'driving', _('REMIX: one go. Hardcore, no ABS or traction control, no respawns. Good luck.')
            a._tt_setup_and_launch(self.SLOT)
        if saveslot.game_running():
            self.msg = _('Closing the game: it takes in the new stage as it starts again.')
            a._close_game_then(NAME, put_in)
        else:
            put_in()

    def _hold(self):
        """My go's stage in the app's tt, under HC_SLOT, judged as a time trial stage's."""
        from .judge import Judge
        a = self.app
        # (the day's board: the live standings at each split compare with it. None left only "You" there, 4 Dec 2026)
        a.tt[self.SLOT] = {'ch': self.ch, 'judge': Judge(self.ch), 'board': self.board, 'ghost_for': None, 'ghost_name': None,
                           'ghosts': None, 'ghost_loading': set(), 'hardcore': True}

    def _failed(self, text, give_back):
        self.phase, self.msg = 'failed', text
        a = self.app
        try:
            a.sub_l.configure(text=text)
        except Exception:
            pass
        if give_back:                                # (the stage never got made: the go comes back)
            def go():
                try:
                    a.api.hardcore_release(text)
                except Exception:
                    pass
                self.refresh(force=True)
            threading.Thread(target=go, daemon=True).start()

    # ---- on the stage (ttui's hooks for a one-go stage)
    def start_alert(self):
        return (_('REMIX · ONE GO'),
                (_('Hardcore Mode, no ABS or traction control, no respawns. A stage nobody has seen.'),
                 _('Restart, retire or change a setting and it is a DNF.')), 'warn')

    def armed_line(self):
        from .ttui import _c
        return _('One go · no ABS or TC · no respawns'), _c().SLOW

    def watch_run(self, t, j, evs):
        return []

    def on_result(self, result):
        """My run with the game's official result (or a DNF): to the server. There is no second go."""
        a = self.app
        if not a.api.configured or not a.s.get('token'):
            self.final = _('REMIX: not sent: sign in with Steam.')
            return

        cid = (self.ch or {}).get('id') or result.get('challengeId')

        def go():
            sent = False
            try:
                r = a.api.hardcore_run(result)
                sent = True
                if r.get('status') == 'finished':
                    text = _('REMIX: you made it. P%s of %s.') % (r.get('rank'), r.get('drivers'))
                    if r.get('credits'):
                        text += ' ' + _('+%d credits.') % r['credits']
                    said = _('P%s OF %s') % (r.get('rank'), r.get('drivers'))
                else:
                    text, said = _("REMIX: DNF. It's over until tomorrow."), _('DNF')
            except Exception as e:
                text, said = _('REMIX: not sent: %s') % e, _('NOT SENT')

            def shown():
                if sent and is_hc(cid):
                    # its score, 1 to 10, as after any run (the user, 3 Dec 2026: "how would you vote this stage from
                    # 1 to 10"): REMIX's interview is that alone (questionnaire.RATE_ONLY); the ranking on /remixer
                    try:
                        a.offer_comment(cid, 'REMIX · %s' % said, 'hc', 'REMIX')
                    except Exception:
                        pass
                t = (getattr(a, 'tt', None) or {}).get(self.SLOT)
                if t is not None:
                    t['said'] = said
                self.phase, self.msg = 'sent', text
                self.final = text
                a.sub_l.configure(text=text)
                self.refresh(force=True)
            a.root.after(0, shown)
        threading.Thread(target=go, daemon=True).start()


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
    return '%d:%06.3f' % (m, s)
