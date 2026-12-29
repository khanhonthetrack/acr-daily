"""(Remixed stages are gone since 22 Dec 2026: nothing new takes one. This is for the events made with some before, until
the last has ended; the licences make their own stages, licences.py.)

Stages ACR Remixer makes, before DRIVE of anything that has one (the user, 2 Dec 2026: "include stage remixer in events
and championships and cups 1v1 and others. Organizers could just put a seed/random number"): a daily, a time trial
stage, a championship's event, a rally, a 1V1's or a cup's match. Their stage ids say what to make (remix.spec_of); the
server keeps no route for them, the app makes it with the stage (remix.judge_extras).

DRIVE on such a stage not ready here: asked first (how many, about how long), then each is made in the background (the
game may run meanwhile), the game closed if it runs (it reads its mods as it starts), the stages put in, ACR DAILY's
one stage list made again, the judges made anew with the stages' routes, and DRIVE goes on by itself.
"""
import threading

from tkinter import messagebox

from . import setupprogress
from .i18n import _

MINUTES_EACH = 4                 # about how long the remixer takes a stage (2 to 6 minutes, 2 Dec 2026)


class RemixUI:
    _remix_busy = False
    _remix_line = ''

    def remix_ahead(self, key, r):
        """A CUSTOM event I'm registered in, with stages ACR Remixer makes (the server's me.remix: on registration, or
        from the hour before a start when its stages are hidden): made now, not at DRIVE (issue #118, lockekazumaru: made
        at DRIVE, with the game restarting, the driver missed their first start). Asked once a session; the game closed
        for them is started again. DRIVE then only loads them (remix_missing finds them ready)."""
        from . import remix
        me = (r or {}).get('me') or {}
        got = [x for x in me.get('remix') or () if isinstance(x, dict) and x.get('stageId')]
        if not me.get('signedUp') or not got or self._remix_busy:
            return
        asked = self.__dict__.setdefault('_remix_ahead_asked', set())
        if key in asked:
            return
        from .modinstall import game_dir
        game = game_dir()
        ids = [x['stageId'] for x in got]
        remixes = {x['stageId']: x.get('remix') for x in got}
        if not game or not remix.needed(ids, game, remixes):
            return
        asked.add(key)
        from . import saveslot
        was_running = saveslot.game_running()
        what = ((r.get('custom') or {}).get('name') or (r.get('series') or {}).get('name') or _('Your event'))

        def then():
            if was_running and not saveslot.game_running():      # (closed for them: started again)
                try:
                    if hasattr(self, '_launch_game_after_lists'):
                        self._launch_game_after_lists()
                    else:
                        saveslot.launch_game()
                except OSError:
                    pass
        def go():
            self.remix_missing(ids, what, then, remixes, ahead=True)
        # (the game's pages on screen: asked there, under ig.run, so its YES does it; a question asked outside a click
        # only has an OK there: ingameapp.questions)
        ig = getattr(self, 'ingame_app', None)
        if ig is not None and getattr(ig, 'shown', False) and hasattr(ig, 'run'):
            ig.run(go)
        else:
            go()

    def remix_missing(self, stage_ids, what, then, remixes=None, ahead=False):
        """DRIVE of `what` (its stages' ids): remixed stages not ready here are made first, then `then()`. -> True when
        DRIVE stops here (being made, or declined). ahead: not DRIVE, a registration (remix_ahead): said so."""
        from . import remix
        if not any(remix.spec_of(s) for s in stage_ids or ()):
            return False
        if self._remix_busy:
            self.sub_l.configure(text=self._remix_line or _('Making the stages...'))
            return True
        from .modinstall import game_dir
        game = game_dir()
        if not game:
            messagebox.showinfo('ACR Daily', _("%s has a stage ACR Remixer makes from the game's files, and Assetto Corsa "
                                               "Rally wasn't found on this PC.") % what)
            return True
        need = remix.needed(stage_ids, game, remixes)
        if not need:
            self.remix_rejudge()
            return False
        mins = MINUTES_EACH * len(need)
        if not messagebox.askyesno('ACR Daily', (_('%s has %d stages ACR Remixer makes on your PC, from your own game '
                                                    'files.') % (what, len(need)) if len(need) > 1 else
                                                 _('%s has a stage ACR Remixer makes on your PC, from your own game files.')
                                                 % what) + '\n\n' +
                                   (_('About %d minutes, before the start: the game restarts to take them in, and '
                                      'DRIVE then only loads them.\n\nMake them now?') if ahead else
                                    _('About %d minutes. The game restarts to take them in, then DRIVE goes on.\n\nMake '
                                      'them now?')) % mins):
            return True
        keep = [sp['name'] for sp in (remix.spec_of(s, (remixes or {}).get(s)) for s in stage_ids) if sp]
        self._remix_busy = True
        self._remix_say(_('Making %s\'s stages...') % what)

        def build():
            try:
                for i, sp in enumerate(need):
                    def prog(f, phase, i=i):
                        self._remix_say(_('%s: making stage %d of %d · %d%% · %s') % (what, i + 1, len(need), round(f * 100), phase))
                    cmd = remix.fetch(sp['version'], prog)
                    remix.build(sp, game, cmd, prog)
            except remix.RemixError as e:
                self.root.after(0, self._remix_failed, what, e.detail)
                return
            self.root.after(0, put_in_when_closed)

        def put_in_when_closed():
            from . import saveslot
            if saveslot.game_running():              # (minutes later: never while the driver is on a stage, #133)
                self._close_when_off(what, put_in)
            else:
                put_in()

        def put_in():
            self._remix_say(_('Putting %s\'s stages into the game...') % what)

            def go():
                try:
                    # (the list and the menu tables once, after the last stage: made again after each of them, an event
                    # with several took minutes more, 24 Dec 2026)
                    with setupprogress.job(['install'] * len(need) + ['list', 'tables']) as job:
                        try:
                            for i, sp in enumerate(need):
                                job.step(i)
                                if len(need) > 1:
                                    self._remix_say(_('Putting the new stages into the game: %d of %d...') % (i + 1, len(need)))
                                cmd = remix.fetch(sp['version'])
                                if not remix.installed(game, sp['name']):
                                    remix.install(sp['name'], game, cmd, keep=keep, relist_after=False)
                            self._remix_say(_('Adding them to the stage list...'))
                        finally:                                 # (one that failed: the ones before it are listed)
                            remix.relist(game, job.tell)
                    for sp in need:
                        remix.mark_installed(sp['name'])         # (the game closed: it starts with them from now)
                except remix.RemixError as e:
                    self.root.after(0, self._remix_failed, what, e.detail)
                    return
                self.root.after(0, done)
            threading.Thread(target=go, daemon=True).start()

        def done():
            self._remix_busy = False
            self._remix_say(_('%s\'s stages are in the game.') % what)
            self.remix_rejudge()
            then()
        threading.Thread(target=build, daemon=True).start()
        return True

    def _remix_say(self, text):
        self._remix_line = text
        try:
            self.root.after(0, self.sub_l.configure, {'text': text})
        except Exception:
            pass

    def _remix_failed(self, what, detail):
        self._remix_busy = False
        text = _("%s: a stage couldn't be made on this PC: %s") % (what, detail)
        self._remix_say(text)
        messagebox.showwarning('ACR Daily', text)

    def remix_rejudge(self):
        """The dailies' and time trial's remixed stages made here: their judges anew, with the stages' routes."""
        from . import remix
        from .ghosts import GhostSet
        from .judge import Judge
        for held, ghosts in ((getattr(self, 'dailies', None) or {}, True), (getattr(self, 'tt', None) or {}, True)):
            for d in held.values():
                ch = d.get('ch') or {}
                j = d.get('judge')
                if not remix.spec_of(ch.get('stageId')) or (j is not None and j.state == 'running'):
                    continue
                extra = remix.judge_extras(ch.get('stageId'), ch.get('rally'))
                if not extra or (j is not None and ch.get('anchorStart')):
                    continue
                ch.update(extra)
                d['judge'] = Judge(ch)
                if ghosts:
                    d['ghosts'] = GhostSet(d['judge'].route, d['judge'].penalty_ms)
