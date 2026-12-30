"""Linux: the app run in the game's own Proton prefix (Wine), as `protontricks-launch --appid 3917090 ACR-Daily-Setup.exe`
puts it there (report #748, 23 Dec 2026: "the app doesn't find the game"; docs/linux.md). In that prefix the app and the
game share their memory, files and windows as on Windows; four things are different, all here (and the app's
updates, in keeper.py):

- where the game is: Steam is a Linux program, the prefix's registry doesn't know its folders. The prefix itself says it:
  <library>/steamapps/compatdata/3917090/pfx is beside <library>/steamapps/common (steam_dirs);
- the game mod: Wine is told to load the game folder's own dwmapi.dll before its own (let_mod_load), what Linux players
  otherwise write in the game's launch options (WINEDLLOVERRIDES="dwmapi=n,b" %command%);
- PLAY: Proton starts a game only once nothing runs in its prefix any more. With the app open, the game would wait for
  good: the app asks Steam for the game, then closes (play). ACR Launcher in the prefix holds the game up the same way: the
  player is told to close it, and the app closes after it;
- so the game's mod opens the app with the game (START_FILE, appui.lua), and an app opened so closes with the game (Steam
  shows the game as running until then): with_game.

On Windows is_wine() is False and nothing here does anything."""
import json
import ntpath
import os
import re
import subprocess
import sys
import time

from . import acrlauncher, settings
from .i18n import _

FLAG = '--with-game'                 # the app opened by the game's mod
START_FILE = 'proton-start.txt'      # the app's exe, for the mod to open (only ever written on Linux)
LAUNCH_FILE = 'proton-launch.json'   # when the app asked for the game, and with a set-up of its own in the save or not
LAUNCH_KEEP_S = 600
GAME_GONE_S = 15                     # the game closed this long: the app it opened closes too
GAME_WAIT_S = 180                    # ... or never seen at all
QUIT_MS = 2500                       # the words read before the app closes for the game
AGAIN_MS = 10000                     # ... when the game had opened the app: Steam may want PLAY pressed (play)
MOD_WAIT_S = 60                      # PLAY while the game's mod is still being put in: waited for this long
GAME_EXE = 'acr.exe'
_wine = None


def version():
    """Wine's version ('11.0'), or '' on Windows."""
    global _wine
    if _wine is None:
        _wine = ''
        if sys.platform == 'win32':
            try:
                import ctypes
                f = ctypes.CDLL('ntdll').wine_get_version
                f.restype = ctypes.c_char_p
                _wine = (f() or b'?').decode('ascii', 'replace')
            except (AttributeError, OSError):
                pass
    return _wine


def is_wine():
    return bool(version())


def system():
    """For the reports: ' (Linux, Wine 11.0)', '' on Windows."""
    return ' (Linux, Wine %s)' % version() if is_wine() else ''


def dos_path(path):
    """'/home/me/Games' -> 'Z:\\home\\me\\Games' (Z: is the whole of Linux in every Proton prefix); others as they are."""
    p = str(path or '')
    return ntpath.normpath('Z:' + p) if p.startswith('/') else ntpath.normpath(p) if p else ''


def _prefix():
    """The prefix as Linux has it, '/.../steamapps/compatdata/3917090/pfx', or ''."""
    try:
        import ctypes
        f = ctypes.CDLL('kernel32').wine_get_unix_file_name
        f.argtypes, f.restype = [ctypes.c_wchar_p], ctypes.c_char_p
        p = (f('C:\\') or b'').decode('utf-8', 'surrogateescape')
        if p:
            return re.sub(r'/(drive_c|dosdevices/c:)/*$', '', p)
    except (AttributeError, OSError):
        pass
    p = os.environ.get('WINECONFIGDIR') or ''              # ('\\??\\Z:\\home\\...\\pfx')
    p = p[4:] if p.startswith('\\??\\') else p
    return p[2:].replace('\\', '/') if p[:2].upper() == 'Z:' else ''


def steam_dirs(prefix=None, environ=None):
    """The Steam libraries to look for the game in: the one the prefix is in first, then Steam's own (what Proton says,
    its drive T:, where Steam for Linux and its Flatpak live). Folders that aren't there do no harm: modinstall looks."""
    env = os.environ if environ is None else environ
    p = _prefix() if prefix is None else prefix
    out = []

    def add(path):
        d = dos_path(path)
        if d and d not in out:
            out.append(d)
    m = re.match(r'^(.*)/steamapps/compatdata/[^/]+(/|$)', p)
    if m:
        add(m.group(1) or '/')
    for one in (env.get('STEAM_COMPAT_LIBRARY_PATHS') or '').split(':'):    # (.../steamapps each)
        if one:
            add(re.sub(r'/steamapps/*$', '', one))
    add(env.get('STEAM_COMPAT_CLIENT_INSTALL_PATH'))
    add('T:\\')
    home = env.get('WINE_HOST_HOME') or ''
    h = env.get('WINEHOMEDIR') or ''                        # ('\\??\\unix\\home\\me', '\\??\\Z:\\home\\me')
    if not home and h:
        home = '/' + re.sub(r'^\\\?\?\\(unix|[A-Za-z]:)\\', '', h).replace('\\', '/')
    m = re.match(r'^(/home/[^/]+|/var/home/[^/]+|/root)(/|$)', p)
    for one in (home, m.group(1) if m else ''):
        if one:
            for sub in ('/.local/share/Steam', '/.steam/steam', '/.var/app/com.valvesoftware.Steam/.local/share/Steam',
                        '/snap/steam/common/.local/share/Steam'):
                add(one + sub)
    return out


def let_mod_load():
    """The game's own process, and no other program, loads the mod's dwmapi.dll first. -> done?"""
    if not is_wine():
        return False
    try:
        import winreg
        with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, r'Software\Wine\AppDefaults\%s\DllOverrides' % GAME_EXE, 0,
                                winreg.KEY_SET_VALUE) as k:
            winreg.SetValueEx(k, 'dwmapi', 0, winreg.REG_SZ, 'native,builtin')
        return True
    except OSError:
        return False


# ---------------------------------------------------------------------- the game opens the app

def with_game():
    return FLAG in sys.argv and is_wine()


def write_start(exe=None):
    """The app's exe for the game's mod to open (the built app only)."""
    if not is_wine() or exe is None and not getattr(sys, 'frozen', False):
        return False
    try:
        os.makedirs(settings.DIR, exist_ok=True)
        with open(os.path.join(settings.DIR, START_FILE), 'w', encoding='utf-8', newline='\n') as f:
            f.write(os.path.abspath(exe or sys.executable) + '\n')
        return True
    except OSError:
        return False


def _launch_path():
    return os.path.join(settings.DIR, LAUNCH_FILE)


def said_launch(set_up, now=None):
    """Kept for the app the game opens (last_launch): the game asked for, with a set-up in the save or not."""
    try:
        with open(_launch_path(), 'w', encoding='utf-8') as f:
            json.dump({'at': time.time() if now is None else now, 'setUp': bool(set_up)}, f)
    except OSError:
        pass


def last_launch(now=None):
    """-> (when, with a set-up) of the last PLAY / DRIVE if it was just now, else None. Told once."""
    now = time.time() if now is None else now
    try:
        with open(_launch_path(), encoding='utf-8') as f:
            d = json.load(f)
        os.remove(_launch_path())
        at = float(d['at'])
        return (at, bool(d.get('setUp'))) if 0 <= now - at <= LAUNCH_KEEP_S else None
    except (OSError, ValueError, KeyError, TypeError):
        return None


def open_url(url):
    """A steam:// address handed to Linux (Wine's winebrowser asks xdg-open; the prefix knows no steam:// of its own)."""
    exe = os.path.join(os.environ.get('SystemRoot') or r'C:\windows', 'System32', 'winebrowser.exe')
    subprocess.Popen([exe, url], close_fds=True, creationflags=0x08000000 if os.name == 'nt' else 0)


class Session:
    """The app's side of it, made by app.main() on Linux only."""

    def __init__(self, app):
        self.app = app
        self.seen = None                 # when the game was last seen running
        self.since = time.monotonic()
        self.leaving = False
        self.told = False                # ... to close ACR Launcher

    def start(self):
        let_mod_load()
        write_start()
        if with_game():
            from . import saveslot
            last = last_launch()
            if last:
                saveslot.LAUNCHED_AT = last[0]
                if last[1]:
                    saveslot.SET_UP_AT = last[0]
            if self.app.s.get('token'):
                self.app.root.after(400, self.app.root.iconify)       # (not over the game that is just coming up)
            self.app.root.after(3000, self.tick)

    def gone(self, running, now):
        """Has the game that opened the app closed (or never come)?"""
        if running:
            self.seen = now
            return False
        return now - self.seen > GAME_GONE_S if self.seen is not None else now - self.since > GAME_WAIT_S

    def tick(self):
        from . import saveslot
        try:
            over = self.gone(saveslot.game_running(), time.monotonic())
        except Exception:
            over = False
        if over and not self.leaving and not self.busy():
            self.leave(0)
            return
        self.app.root.after(3000, self.tick)

    def busy(self):
        """Something the app is still doing (a download, a build, an update; the game closed by it to set a stage up and
        start it again): it stays until that is done."""
        a = self.app
        try:
            # (report #782, 26 Dec 2026: DRIVE closed the game to set a rally up, that took longer than GAME_GONE_S, and the
            # app closed as if the player had left, before it had asked Steam for the game. The window stays after a
            # set-up that failed, with why: so does the app, till the player closes it)
            from . import restartwin, setupprogress
            w = restartwin.RestartWindow.current
            if getattr(a, '_restarting', False) or setupprogress.current() is not None or w is not None and w.alive:
                return True
            lc = getattr(a, 'licences', None)
            return bool(a.downloads.current() or getattr(a, 'update_busy', '') or getattr(a, '_community_busy', None) or
                        lc is not None and lc.batching())
        except Exception:
            return False

    def leave(self, ms=QUIT_MS):
        """The app closes, so that Proton can start the game."""
        self.leaving = True
        if ms > QUIT_MS:
            self.say()
        left = [MOD_WAIT_S]

        def go():
            mod = getattr(getattr(self.app, 'gamemod', None), 'status', 'ready')
            if left[0] > 0 and mod in ('off', 'downloading'):     # (the first start: its mod still going in; the game waits)
                left[0] -= 1
                self.app.root.after(1000, go)
                return
            if ms and acrlauncher.running():                       # (PLAY: Steam's start waits for it too)
                if not self.told:
                    self.told = True
                    from tkinter import messagebox
                    messagebox.showinfo('ACR Daily', _('Close ACR Launcher too: on Linux the game starts only once it is closed.'))
                self.app.root.after(1000, go)
                return
            self.told = False
            try:
                self.app.quit(ask=False)
            except Exception:
                os._exit(0)
        self.app.root.after(ms, go)


    def say(self):
        """PLAY's words (launcher.LINUX_PLAY: "... press PLAY in Steam") on the app's status line, which the restart
        window shows too; the app's window up when that one isn't."""
        try:
            from . import restartwin
            from .launcher import LINUX_PLAY
            self.app.sub_l.configure(text=LINUX_PLAY)
            if restartwin.RestartWindow.current is None:
                self.app.root.deiconify()
        except Exception:
            pass


SESSION = None


def play(set_up=False):
    """saveslot.launch_game on Linux: Steam asked for the game, then the app closes (the game's mod opens it again). An app
    the game had opened: Steam counts the game as running until it has closed, and can let that ask go by. So the words
    to press PLAY in Steam stay up for a while first; the set-up is in the save either way."""
    from .saveslot import STEAM_APP
    said_launch(set_up)
    open_url('steam://rungameid/%d' % STEAM_APP)
    if SESSION is not None:
        s, ms = SESSION, AGAIN_MS if with_game() else QUIT_MS
        s.app.root.after(0, lambda: s.leave(ms))


def start(app):
    global SESSION
    if is_wine():
        SESSION = Session(app)
        SESSION.start()
    return SESSION
