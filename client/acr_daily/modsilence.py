"""The game mod gone silent while the game runs on (issue #253, report #847, 1 Jan 2027): in a World Rally Series session everything ACR Daily
shows in the game was gone for a whole stage, the time left to the next start with it. The app judged the run all the same, but said nothing,
and the mod's log of it was gone with the next start of the game. So: said once, by Windows' own notification with its sound (the game's
displays are what is missing), and the log as it was then is kept for the diagnostics."""
import glob
import os
import shutil
import time

from . import gamelog, saveslot, settings, waiting
from .i18n import _

LOOK_MS = 5000
SILENT_S = 45            # (a loading screen stops the mod too: 30 s on a slow PC)
NEW_GAME_S = 150         # the game started this lately: still on its way to its menu, the mod not in yet
KEPT = 3
NAME = 'ue4ss-silent-%s.log'


def keep_log(exe=None, now=None):
    """UE4SS.log as it is, into logs (the newest KEPT). -> its path, or None."""
    d = gamelog.ue4ss_dir(exe)
    if not d:
        return None
    folder = os.path.join(settings.DIR, 'logs')
    to = os.path.join(folder, NAME % time.strftime('%Y%m%d-%H%M%S', time.localtime(now)))
    try:
        os.makedirs(folder, exist_ok=True)
        shutil.copyfile(os.path.join(d, 'UE4SS.log'), to)
        for old in sorted(glob.glob(os.path.join(folder, NAME % '*')))[:-KEPT]:
            os.remove(old)
    except OSError:
        return None
    return to


def kept_lines(limit=60):
    """For the diagnostics: the last lines of each log kept, the newest last."""
    out = []
    for p in sorted(glob.glob(os.path.join(settings.DIR, 'logs', NAME % '*')))[-KEPT:]:
        try:
            with open(p, encoding='utf-8', errors='replace') as f:
                out += ['-- ' + os.path.basename(p)] + [x.rstrip() for x in f.read()[-200000:].splitlines()[-limit:]]
        except OSError:
            pass
    return out


class Watch:
    def __init__(self, app, clock=time.monotonic):
        self.app, self.clock = app, clock
        self.since, self.told = None, False

    def look(self):
        """One look. -> 'silent' when it is said now, 'back' when the mod answers again after that, else None."""
        try:
            on = self.app.want_game_mod() and saveslot.game_running()
            started = saveslot.game_started_at() if on else None
        except Exception:
            return None
        if not on or not started or time.time() - started < NEW_GAME_S:
            self.since, self.told = None, False
            return None
        if self.app._pulse().alive():
            back, self.since, self.told = self.told, None, False
            if back:
                waiting.note('the game mod answers again')
            return 'back' if back else None
        now = self.clock()
        self.since = now if self.since is None else self.since
        if self.told or now - self.since < SILENT_S:
            return None
        self.told = True
        try:
            kept = keep_log(gamelog.game_exe())
        except Exception:
            kept = None
        waiting.note('the game mod silent for %d s, the game running for %d min: said; its log %s' % (
            now - self.since, (time.time() - started) / 60, 'kept' if kept else 'not there'))
        self.app._notify(False, _("The game mod isn't answering"),
                         _('The displays in the game are missing. Restart the game after this stage.'), over_game=True)
        return 'silent'

    def tick(self):
        try:
            self.look()
        finally:
            self.app.root.after(LOOK_MS, self.tick)
