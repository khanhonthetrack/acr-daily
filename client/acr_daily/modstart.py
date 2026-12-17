"""The game mod not started with the game: UE4SS (which runs it) sometimes gives up as the game starts, and then nothing
of ACR DAILY is in the game for that session (no timer, no pages, no run judged): its log ends "Fatal Error:
Post-initialization: Was unable to find 'Engine.Default__GameModeBase'..." about 8 s in, and no mod starts.
(14 Dec 2026, in the game: the first start right after Créquy and JAnVi's demo went in, ~10 GB of new packages read
cold; the next start was fine.)

Watch.tick(), from the app's in-game tick: once a game has run CHECK_AFTER_S, its UE4SS.log is looked at once. A game
the app started itself shortly before (an install, a set-up, PLAY: saveslot.LAUNCHED_AT) is started again, once; any
other is said, so the player starts it again."""
import os
import subprocess
import time

from . import saveslot
from .i18n import _

FATAL = b'Fatal Error: Post-initialization'
STARTED = b'Starting Lua mod'
CHECK_AFTER_S = 25          # the game up this long: UE4SS has started the mods or given up (~8 s in)
CHECK_UNTIL_S = 300         # ...and no later: an older game's start isn't looked at
OURS_WITHIN_S = 90          # the app started it this shortly before its process began: started again by itself
AGAIN_GAP_S = 600           # at most one start again this often (never a loop)
TAIL = 128 * 1024


def log_path(game):
    return os.path.join(game, 'acr', 'Binaries', 'Win64', 'ue4ss', 'UE4SS.log') if game else ''


def failed(game, started_at):
    """Did UE4SS give up at this game's start (its log written since, the fatal error in it, no mod started)?"""
    p = log_path(game)
    try:
        st = os.stat(p)
        if st.st_mtime < started_at - 2:             # (an older game's log: this one hasn't written yet)
            return False
        with open(p, 'rb') as f:
            f.seek(max(0, st.st_size - TAIL))
            tail = f.read()
    except OSError:
        return False
    return FATAL in tail and STARTED not in tail


class Watch:
    def __init__(self, app, game_dir=None):
        self.app = app
        self.game_dir = game_dir
        self.seen = None                             # the game start already looked at
        self.again_at = -1e9                         # when the app last started it again for this

    def _game(self):
        if self.game_dir:
            return self.game_dir
        from .modinstall import game_dir
        return game_dir(running=True) or game_dir(running=False)

    def tick(self, now=None):
        """-> 'again' (started again), 'said' (the player told), or None."""
        now = time.time() if now is None else now
        started = saveslot.game_started_at()
        if not started or self.seen == started:
            return None
        age = now - started
        if age < CHECK_AFTER_S:
            return None
        self.seen = started
        if age > CHECK_UNTIL_S or not failed(self._game(), started):
            return None
        launched = getattr(saveslot, 'LAUNCHED_AT', None)
        ours = launched is not None and -5 <= started - launched <= OURS_WITHIN_S
        if ours and now - self.again_at > AGAIN_GAP_S:
            self.again_at = now
            self.restart(set_up=bool(saveslot.SET_UP_AT and saveslot.SET_UP_AT >= launched - 1))
            return 'again'
        self.say()
        return 'said'

    def restart(self, set_up=False):
        self._status(_("ACR DAILY's game mod didn't start with the game this time: starting the game again…"))
        import threading
        threading.Thread(target=self._again, args=(set_up,), daemon=True).start()   # (not on the app's own thread)

    def _again(self, set_up):
        for p in saveslot.game_pids():
            subprocess.run(['taskkill', '/F', '/PID', str(p)], capture_output=True,
                           creationflags=0x08000000 if os.name == 'nt' else 0)
        for _i in range(40):
            if not saveslot.game_running():
                break
            time.sleep(0.25)
        time.sleep(2.0)
        saveslot.launch_game(set_up=set_up)

    def say(self):
        words = _("ACR DAILY's game mod didn't start with the game this time, so nothing you drive now counts. Close "
                  "Assetto Corsa Rally and start it again.")
        self._status(words)
        try:
            from tkinter import messagebox
            root = self.app.root
            root.attributes('-topmost', True)       # (over the game: its window would sit behind it, unseen)
            messagebox.showwarning('ACR Daily', words, parent=root)
            root.attributes('-topmost', False)
        except Exception:
            pass

    def _status(self, words):
        try:
            self.app.sub_l.configure(text=words)
        except Exception:
            pass
