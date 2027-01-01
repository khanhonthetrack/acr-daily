"""The game mod not started with the game: UE4SS (which runs it) sometimes gives up as the game starts, and then nothing
of ACR DAILY is in the game for that session (no timer, no pages, no run judged): its log ends "Fatal Error:
Post-initialization: Was unable to find 'Engine.Default__GameModeBase'..." about 8 s in, and no mod starts.
(14 Dec 2026, in the game: the first start right after Créquy and JAnVi's demo went in, ~10 GB of new packages read
cold; the next start was fine.)

Or it was never loaded: its files taken away (an antivirus), another mod's dwmapi.dll in its place, or the game run from another
folder than the one it was put into (two installations). Then no tile is on MULTIPLAYER and nothing said why (issue #237, 30 Dec
2026): missing(), said on the launcher's own window for as long as it is so.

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
MISSING_S = 90              # the game up this long, its UE4SS.log not begun and nothing heard of the mod: it isn't there
LOOK_S = 10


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


def why_missing(game, running=None):
    """What the player can do about a game mod that isn't in the running game: words. running: the folder that game runs from."""
    from . import modinstall
    same = lambda p: os.path.normcase(os.path.normpath(p))                  # noqa: E731
    if game and running and same(game) != same(running):
        return _('Assetto Corsa Rally is on this PC twice: the game that runs now is in %(run)s, and ACR DAILY\'s game mod is in '
                 '%(mod)s. Start the other one, or remove the copy you don\'t use.') % {'run': running, 'mod': game}
    if game and modinstall.state(game) == 'clash':
        return modinstall.NOTES['clash']
    win64 = os.path.join(game or '', 'acr', 'Binaries', 'Win64')
    need = [*modinstall.UE4SS_FILES.values(), 'ue4ss/Mods/%s/Scripts/main.lua' % modinstall.MOD]
    if game and modinstall.state(game) != 'theirs' and not all(os.path.isfile(os.path.join(win64, n)) for n in need):
        return _('Files of ACR DAILY\'s game mod are gone from the game\'s folder, maybe taken away by an antivirus. Allow them there, '
                 'close the game and start it again.')
    return _('ACR DAILY\'s game mod isn\'t running in the game. Close Assetto Corsa Rally and start it again with PLAY. If that '
             'doesn\'t help: LEGACY MENU › SETTINGS › Send diagnostics.')


def _at(p):
    st = os.stat(p)
    return '%d bytes, %s UTC' % (st.st_size, time.strftime('%Y-%m-%d %H:%M', time.gmtime(st.st_mtime)))


def loaded(pids=None):
    """What of the game mod the running game has loaded: a line a game."""
    from . import modinstall
    if pids is None:
        pids = modinstall._game_pids(modinstall._kernel32()) if os.name == 'nt' else []
    out = []
    for pid in pids[:2]:
        mods = modinstall.loaded_modules(pid)
        ls = [m for m in mods or [] if os.path.basename(m).lower() in ('dwmapi.dll', 'ue4ss.dll', 'acrnative.dll')]
        out.append('loaded in it: ' + ('Windows doesn\'t say (is the game run as administrator?)' if mods is None else
                                       '; '.join(ls) or 'none of dwmapi.dll, UE4SS.dll, acrnative.dll'))
    return out


IMAGE = r'SOFTWARE\Microsoft\Windows NT\CurrentVersion\Image File Execution Options\acr.exe'
LAYERS = r'SOFTWARE\Microsoft\Windows NT\CurrentVersion\AppCompatFlags\Layers'


def windows_rules():
    """What Windows is set to do for acr.exe alone: its exploit protection ("prefer System32 images" would have the game take Windows'
    dwmapi.dll, not the loader beside it) and its compatibility settings. Read only. [] on another system, or with none."""
    try:
        import winreg
    except ImportError:
        return []
    out = []
    for root, key, all_of_it in ((winreg.HKEY_LOCAL_MACHINE, IMAGE, True), (winreg.HKEY_CURRENT_USER, LAYERS, False),
                                 (winreg.HKEY_LOCAL_MACHINE, LAYERS, False)):
        try:
            with winreg.OpenKey(root, key) as k:
                for i in range(winreg.QueryInfoKey(k)[1]):
                    name, value, _kind = winreg.EnumValue(k, i)
                    if all_of_it or name.lower().endswith('\\acr.exe'):
                        out.append('%s = %s' % (name if all_of_it else 'compatibility', value.hex() if isinstance(value, bytes) else value))
        except OSError:                                  # (no such key: nothing set)
            pass
    return out


def describe(game=None, running=None, pids=None):
    """The diagnostics' lines about the game mod: is it in the game's folder, is it ours, did UE4SS start it, and what has the running
    game loaded ("(none)" said none of it: reports #837 and #838, issue #237). For us, so in English. Never raises."""
    from . import modinstall
    out = []
    try:
        game = game or modinstall.game_dir(running=False)
        running = running or modinstall._running_game_dir()
        out.append('Game folder (from Steam): %s' % (game or 'not found'))
        if running and (not game or os.path.normcase(os.path.normpath(running)) != os.path.normcase(os.path.normpath(game))):
            out.append('THE RUNNING GAME IS IN ANOTHER FOLDER: %s' % running)
        folder = game or running
        if not folder:
            return out
        win64 = os.path.join(folder, 'acr', 'Binaries', 'Win64')
        out.append('Game mod: %s (none: not there; ours: put in by the app; theirs: the player\'s own UE4SS; clash: another dwmapi.dll)'
                   % modinstall.state(folder))
        put = (modinstall._manifest(win64) or {}).get('files') or {}
        ours = 'ue4ss/Mods/%s/' % modinstall.MOD
        for n in [*modinstall.UE4SS_FILES.values(), *sorted(k for k in put if k.startswith(ours))] or [ours + 'Scripts/main.lua']:
            p = os.path.join(win64, n)
            if not os.path.isfile(p):
                out.append('  %s: MISSING' % n)
            elif put.get(n) and modinstall._sha(modinstall._read(p) or b'') != put[n]:
                out.append('  %s: CHANGED since the app put it there (%s)' % (n, _at(p)))
            elif n.endswith('.dll') or n.endswith('main.lua'):
                out.append('  %s: %s' % (n, _at(p)))
        lists = modinstall._list_text(modinstall._read(os.path.join(win64, 'ue4ss', 'Mods', 'mods.txt')))
        line = next((x.strip() for x in lists.splitlines() if x.split(':')[0].strip() == modinstall.MOD), None)
        out.append('mods.txt: %s; other mods: %s' % (line or 'OUR LINE IS NOT IN IT', ', '.join(modinstall._other_mods(win64)) or 'none'))
        try:
            out.append('UE4SS.log: ' + _at(log_path(folder)))
            with open(log_path(folder), 'rb') as f:
                head = f.read(TAIL)
                f.seek(max(0, os.path.getsize(log_path(folder)) - TAIL))
                text = head + f.read()
            out.append('  %s; %s' % ('a mod was started' if STARTED in text else 'NO MOD WAS STARTED', 'UE4SS GAVE UP (post-initialization)'
                                     if FATAL in text else 'no fatal error'))
        except OSError:
            out.append('UE4SS.log: NOT THERE (UE4SS never ran in this folder, or its log was cleared)')
        try:
            loose = sorted(n for n in os.listdir(win64) if n.lower().endswith(('.dll', '.asi', '.exe')))
            out.append('Programs beside the game: ' + ', '.join(loose[:30]))
        except OSError as e:
            out.append('The folder can\'t be read: %s' % e.__class__.__name__)
        if pids is None:
            pids = modinstall._game_pids(modinstall._kernel32()) if os.name == 'nt' else []
        started = saveslot.game_started_at() if pids else None
        out.append('The game runs now: %s' % ('yes%s' % (', for %d s' % (time.time() - started) if started else '') if pids else 'no'))
        out += ['  ' + x for x in loaded(pids)]
        out.append('Windows\' own rules for the game: %s' % ('; '.join(windows_rules()) or 'none'))
        if running or pids:
            out.append('What the window would say if it were missing: ' + why_missing(game, running))
    except Exception as e:                               # (the rest of the diagnostics still goes)
        out.append('(stopped: %s)' % e.__class__.__name__)
    return out


class Watch:
    def __init__(self, app, game_dir=None):
        self.app = app
        self.game_dir = game_dir
        self.seen = None                             # the game start already looked at
        self.again_at = -1e9                         # when the app last started it again for this
        self.words = ''                              # the mod isn't in the running game: why (launcher.py shows it)
        self._looked = -1e9

    def _game(self):
        if self.game_dir:
            return self.game_dir
        from .modinstall import game_dir
        return game_dir(running=True) or game_dir(running=False)

    def missing(self, started, now):
        """Looked at every LOOK_S: the mod never loaded in this game (words), or nothing wrong ('')."""
        if not started:
            self.words = ''
            return
        if now - self._looked < LOOK_S and now >= self._looked:
            return
        self._looked = now
        if now - started < MISSING_S or self.app._pulse().alive():
            self.words = ''
            return
        try:
            begun = os.stat(log_path(self._game())).st_mtime >= started - 2
        except OSError:
            begun = False
        if begun:
            self.words = ''
        elif not self.words:
            from . import modinstall, waiting
            self.words = why_missing(self.game_dir or modinstall.game_dir(running=False), self.game_dir or modinstall._running_game_dir())
            waiting.note('the game mod is not in the running game: %s' % self.words)
            # (kept for the diagnostics, sent once the game is closed more often than not: reports #837 and #841, issue #237)
            try:
                for x in loaded() + ['Windows\' own rules for the game: ' + r for r in windows_rules()]:
                    waiting.note(x)
            except Exception:
                pass

    def tick(self, now=None):
        """-> 'again' (started again), 'said' (the player told), or None."""
        now = time.time() if now is None else now
        started = saveslot.game_started_at()
        self.missing(started, now)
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
