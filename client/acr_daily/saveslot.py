"""Sets a daily up in Assetto Corsa Rally's own save (PlayerDataSaveSlot.sav), so the game opens on it.

The save is an Unreal GVAS file whose game data is one block ("PlayerSaveGameData" + its byte size).
Inside, after the game's per-mode settings (a map: int32 count, then per mode its FString name, "DefaultRally",
"DefaultOnlineSingleStage"..., and its contexts: see _modes_end), comes the player's current selection, as plain
length-prefixed strings:
    stage id   e.g. AlsaceS4SaverneFullForward
    car id     e.g. Peugeot208Rally4      (the car Rally Weekend and Single Rally Stage are driven in)
    int32 n, n x (key, value):            (n = 0 until the player has driven a Single Rally Stage)
        /Script/acr.WeatherOptions/StartingTime  (TimeSeconds=57600.000000)
        /Script/acr.WeatherOptions/Preset        (WeatherType=WT_LIGHT_RAIN,RandomUniform=0.5,bRandom=False)
        /Script/acr.WeatherOptions/TimeSpeed     WT_SPEEDFIX     (time of day stands still: same light for everyone)
The map only holds the modes the player has used; a new player's save has just "DefaultRally" (seen in the game
2026-10-09), so the selection is found by walking the map, not by a mode's name.
Only those strings are replaced and the block size is corrected; anything not exactly as expected = nothing
is written. Every write keeps a backup first, and only while the game is closed (it rewrites the save on exit).

Reading it while the game runs (read_save, SaveWatch): the game writes its save as the driver leaves a stage's results
screen, and Unreal's file writer opens the file to itself (no sharing): if ACR Daily has the save open at that moment,
the game's write can fail. So the save is read in one go and closed at once, and while a finished stage waits for its
result it is only read once it has changed and the game has left it alone for a moment (SaveWatch).
"""
import os
import re
import shutil
import struct
import threading
import time
from . import opener, settings
from .i18n import _

# (never the player's own in the unit tests: settings.TESTING)
SAVE = os.path.join(os.path.dirname(settings.DIR) if settings.TESTING else os.environ.get('LOCALAPPDATA') or '', 'acr', 'Saved', 'SaveGames', 'PlayerDataSaveSlot.sav')
GAME_EXE = 'acr.exe'          # acr\Binaries\Win64\acr.exe
STEAM_APP = 3917090
LAUNCHED_AT = None             # when the app last started the game (launch_game)
SECTION = b'DefaultOnlineSingleStage\x00'
# (AcrXs: a community stage, built into the game by acr-extrastages: AcrXsLn02r0FullForward, its location after AcrXs)
STAGE_RE = re.compile(rb'^(Alsace|Weles|Wales|Greece|MonteCarlo|Livigno|Sweden|AcrXs)(?:S\d|[A-Z][a-z]\d\d)[A-Za-z0-9]*'
                      rb'(Forward|Reverse)$')
KEY_TIME = b'/Script/acr.WeatherOptions/StartingTime'
KEY_PRESET = b'/Script/acr.WeatherOptions/Preset'
KEY_SPEED = b'/Script/acr.WeatherOptions/TimeSpeed'


class SaveError(Exception):
    pass


def _fstring_at(b, o):
    """Unreal FString at offset o: int32 length (incl. the NUL) + ASCII. -> (bytes, end) or None."""
    if o + 4 > len(b):
        return None
    n = struct.unpack_from('<i', b, o)[0]
    if not 1 <= n <= 300 or o + 4 + n > len(b) or b[o + 4 + n - 1] != 0:
        return None
    s = b[o + 4:o + 4 + n - 1]
    if any(c < 32 or c > 126 for c in s):
        return None
    return s, o + 4 + n


def _fstring(s):
    s = s.encode('ascii') if isinstance(s, str) else s
    return struct.pack('<i', len(s) + 1) + s + b'\x00'


def _payload(b):
    """-> offset of the PlayerSaveGameData size field; checks the block runs exactly to the end of the file."""
    if b[:4] != b'GVAS':
        raise SaveError('not a GVAS save')
    i = b.find(b'PlayerSaveGameData\x00')
    if i < 0:
        raise SaveError('no PlayerSaveGameData')
    so = i + len(b'PlayerSaveGameData\x00')
    size = struct.unpack_from('<i', b, so)[0]
    if so + 4 + size != len(b):
        raise SaveError('unexpected save layout (size %d at %d, file %d)' % (size, so, len(b)))
    return so


MODE_RE = re.compile(rb'^Default[A-Za-z]+$')
# Any entry's name in the per-mode map. Up to 0.6 every one was a Default... mode; the game's 0.7 (19 Nov 2026) added
# Challenges, events of their own with their own race-event configurations, which a player who drove one may have in
# the map as well, under names the app doesn't know. The walk takes any name; the map is found by its first context
# (CONTEXT: every entry's contexts are the game's serializable contexts) as well as by a Default... name.
ENTRY_RE = re.compile(rb'^[A-Za-z][A-Za-z0-9_.:-]{1,95}$')
CONTEXT = b'ERaceEventSerializableContext::'
START_ONE = _('In the game: Racing › Rally › Rally Weekend › START RALLY, then CONFIRM AND START RALLY. Then click DRIVE again.')
NO_OPTIONS = (_('The game has no Single Rally Stage weather settings yet: it makes them the first time you drive one.\n\n'
              'Once: in the game, Racing › Rally › Single Rally Stage › START RACE, with any stage and car, and let it '
              'load. Then click DRIVE again.'))


def _i(b, o):
    return struct.unpack_from('<i', b, o)[0]


def _modes(b, o, count):
    """Walk the per-mode settings map from its first entry at o: per mode an FString name, int32 contexts, per context
    an FString name, int32 n x (16-byte GUID, int32 version), int32 m x (FString component, int32 size, `size` bytes).
    -> [(name, offset of the name, offset of the value (its contexts count), end)], or None if it isn't one."""
    out = []
    try:
        for _k in range(count):
            at = o
            name = _fstring_at(b, o)
            if not name or not ENTRY_RE.match(name[0]):
                return None
            o = name[1]
            contexts = _i(b, o)
            o += 4
            if not 0 <= contexts <= 8:
                return None
            for _c in range(contexts):
                ctx = _fstring_at(b, o)
                if not ctx:
                    return None
                o = ctx[1]
                versions = _i(b, o)
                if not 0 <= versions <= 32:
                    return None
                o += 4 + 20 * versions
                parts = _i(b, o)
                o += 4
                if not 0 <= parts <= 32:
                    return None
                for _p in range(parts):
                    part = _fstring_at(b, o)
                    if not part:
                        return None
                    size = _i(b, part[1])
                    o = part[1] + 4 + size
                    if not 0 <= size or o > len(b):
                        return None
            out.append((name[0].decode(), at, name[1], o))
    except struct.error:
        return None
    return out


def modes(b):
    """The game's per-mode settings ("DefaultRally", "DefaultOnlineSingleStage"... only the modes the player has used),
    in the save's order: [(name, offset of the name, offset of the value, end)]. The current selection (stage, car,
    weather options) follows the last one. (Since the game's 0.7 it may hold entries of other names too: ENTRY_RE.)
    Raises SaveError."""
    for start in sorted(_entry_starts(b)):                 # the map's first name (an FString), after its entry count
        count = _i(b, start - 4) if start >= 4 else 0
        if 1 <= count <= 64:
            out = _modes(b, start, count)
            stage = out and _fstring_at(b, out[-1][3])
            car = stage and _fstring_at(b, stage[1])           # (any of the game's ids: not only the dailies')
            if car and 0 <= _i(b, car[1]) <= 16:
                return out
    raise SaveError((_("The game's save has no stage and car selection yet (or it does not look as expected).") + '\n\n') + START_ONE)


def _entry_starts(b):
    """Where an entry of the per-mode map may start: a Default... name, or a name followed by its contexts' count and a
    serializable context (what any entry's value starts with)."""
    found = set()
    o = b.find(b'Default')
    while o >= 0:
        name = _fstring_at(b, o - 4)
        if name and MODE_RE.match(name[0]):
            found.add(o - 4)
        o = b.find(b'Default', o + 1)
    o = b.find(CONTEXT)
    while o >= 0:
        end = o - 8                                        # the name ends where its contexts' count starts
        for n in range(2, 97):                             # (the name's length, with its NUL)
            name = _fstring_at(b, end - 4 - n) if end - 4 - n >= 4 else None
            if name and name[1] == end and ENTRY_RE.match(name[0]):
                found.add(end - 4 - n)
                break
        o = b.find(CONTEXT, o + 1)
    return found


def entry(b, name):
    """The per-mode map's entry `name` ("DefaultRally"): (offset of its value, end), or None when the save has none."""
    got = [m for m in modes(b) if m[0] == name]
    if len(got) > 1:
        raise SaveError('the save does not look as expected (%d %s entries)' % (len(got), name))
    return (got[0][2], got[0][3]) if got else None


def components(b, start, end):
    """The contexts of a map entry's value (start: its contexts' count, end: its end) ->
    [(context name, [(component name, offset of the component's name, offset of its size field, end)])]."""
    out = []
    o = start + 4
    for _c in range(_i(b, start)):
        ctx = _fstring_at(b, o)
        o = ctx[1]
        o += 4 + 20 * _i(b, o)                             # the versions (GUID, int32 each)
        count, o = _i(b, o), o + 4
        parts = []
        for _p in range(count):
            part = _fstring_at(b, o)
            size = _i(b, part[1])
            parts.append((part[0].decode(), o, part[1], part[1] + 4 + size))
            o = part[1] + 4 + size
        out.append((ctx[0].decode(), parts))
    if o != end:
        raise SaveError('the save does not look as expected (an entry\'s contexts)')
    return out


def _selection_at(b):
    """-> offset of the current selection (stage, car, weather options), just after the per-mode settings."""
    return modes(b)[-1][3]


def read_setup(b):
    """The game's current selection: {'stage', 'car'} and, once the player has driven a Single Rally Stage, its
    weather options {'time', 'preset', 'speed'}; each (offset, value, end)."""
    _payload(b)
    o = _selection_at(b)
    stage = _fstring_at(b, o)
    car = _fstring_at(b, stage[1])
    found = {'stage': (o, stage[0], stage[1]), 'car': (stage[1], car[0], car[1])}
    o = car[1] + 4
    for _k in range(_i(b, car[1])):
        key = _fstring_at(b, o)
        val = key and _fstring_at(b, key[1])
        if not val:
            raise SaveError('the save does not look as expected (weather options)')
        for k, name in ((KEY_TIME, 'time'), (KEY_PRESET, 'preset'), (KEY_SPEED, 'speed')):
            if key[0] == k:
                found[name] = (key[1], val[0], val[1])
        o = val[1]
    return found


def apply_daily(b, stage_id, car_id, start_seconds, weather_game, time_speed='WT_SPEEDFIX', options=True):
    """-> new save bytes with the daily set up: the selection's stage and car, and its weather options (time of day,
    weather, time standing still). options=False (a Rally Weekend, whose stages carry their own weather): those
    are set only if the save has them. Raises SaveError if anything is unexpected."""
    found = read_setup(b)
    new_values = {'stage': stage_id, 'car': car_id}
    has = all(n in found for n in ('time', 'preset', 'speed'))
    if options and not has:
        raise SaveError(NO_OPTIONS)
    if has:
        m = re.search(r'RandomUniform=([0-9.]+)', found['preset'][1].decode('ascii'))
        new_values.update(time='(TimeSeconds=%.6f)' % float(start_seconds), speed=time_speed,
                          preset='(WeatherType=%s,RandomUniform=%s,bRandom=False)' % (weather_game, m.group(1) if m else '0.500000'))
    # replace from the end of the file backwards, so earlier offsets stay valid
    out = bytearray(b)
    for name in sorted(new_values, key=lambda n: -found[n][0]):
        o, _old, e = found[name]
        out[o:e] = _fstring(new_values[name])
    so = _payload(b)
    struct.pack_into('<i', out, so, len(out) - so - 4)
    # check: the result reads back with exactly the new values
    back = read_setup(bytes(out))
    for name, v in new_values.items():
        if back[name][1].decode('ascii') != v:
            raise SaveError('verification failed for %s' % name)
    return bytes(out)


_GUID = re.compile(rb'^[0-9A-F]{32}$')


def _text_at(b, o):
    """An FString at o as text: ASCII (_fstring_at), or UTF-16 (a negative length, in characters with the NUL), which
    is how Unreal writes a string holding any other letter (a driver called Łukasz or Zoë). -> (str, end) or None."""
    f = _fstring_at(b, o)
    if f:
        return f[0].decode('ascii'), f[1]
    if o + 4 > len(b):
        return None
    n = _i(b, o)
    end = o + 4 - 2 * n
    if not -300 <= n <= -2 or end > len(b) or b[end - 2:end] != b'\0\0':
        return None
    try:
        s = b[o + 4:end - 2].decode('utf-16-le')
    except UnicodeDecodeError:
        return None
    return (s, end) if s.isprintable() else None


def _guid_at(b, o):
    g = _fstring_at(b, o)
    return g if g and _GUID.match(g[0]) else None


# The game's own driver for a new player (tests/fixtures/saves/new-player.sav): a profile nobody set up says nothing of
# its player's country.
STOCK_DRIVER = ('Irvin', 'Zonca', 'Italy')


def driver_country(b=None):
    """The nationality in the player's in-game driver profile (e.g. 'Vietnam'), or None.
    The save ends with driver then co-driver, each as: first name, last name (each a text: int32 flags, u8 kind,
    FString namespace (empty), FString key (a GUID), FString the name), then the country (FString). Read in that order
    from a key, so a name of any length or letters (_text_at) is stepped over. The game's stock driver (STOCK_DRIVER,
    a profile never set up) -> None."""
    try:
        if b is None:
            b = read_save()
        for o in range(max(0, len(b) - 3000), len(b) - 36):
            g1 = _guid_at(b, o)
            first = g1 and _text_at(b, g1[1])
            if not first:
                continue
            g2 = next((g for g in (_guid_at(b, first[1] + k) for k in range(17)) if g), None)
            last = g2 and _text_at(b, g2[1])
            country = last and _text_at(b, last[1])
            if country:
                c = country[0].strip()
                if (first[0], last[0], c) == STOCK_DRIVER:
                    return None
                return c if 2 <= len(c) <= 40 and not _GUID.match(c.encode('utf-8')) else None
    except (OSError, ValueError, struct.error):
        pass
    return None


# Is the game running? Asked every 2 s while a finished run waits for its official time (twice for a league stage),
# and at each look at the save the app takes on its own (read_save_idle). Up to 0.1.5.1 each answer ran tasklist: a
# cmd.exe, a console host and a tasklist.exe started (and virus-checked) every time, a burst of CPU taken from the game
# right after a finish, with the app's window standing still until tasklist had answered (a few hundred ms on a busy
# PC). Now the answer comes from Windows' list of processes (modinstall._game_pids, as the liveries' check does), and
# once the game is found its process is held by a handle: each later look is one call, until it ends.
SYNCHRONIZE, QUERY_LIMITED = 0x00100000, 0x1000
WAIT_TIMEOUT = 0x102
_k32 = None                    # kernel32 typed for these look-ups (_procs); False: none (not Windows)
_held = None                   # (pid, handle) of the game's process, once found (game_running)
_held_lock = threading.Lock()


def _procs():
    """kernel32 with the types the process look-ups need (modinstall's copy, plus WaitForSingleObject), made once; None
    where there is none."""
    global _k32
    if _k32 is None:
        _k32 = False
        if os.name == 'nt':
            try:
                from ctypes import wintypes
                from .modinstall import _kernel32
                k = _kernel32()
                k.WaitForSingleObject.argtypes = (wintypes.HANDLE, wintypes.DWORD)
                k.WaitForSingleObject.restype = wintypes.DWORD
                _k32 = k
            except Exception:
                pass
    return _k32 or None


def game_pids():
    """Process ids of the running game (empty when it is closed), from Windows' list of processes: no program started
    to ask (up to 0.1.5.1, tasklist was)."""
    k = _procs()
    if k is None:
        return []
    try:
        from .modinstall import _game_pids
        return _game_pids(k)
    except Exception:
        return []


def game_running():
    """Is the game running? The game's process, once found, is held by a handle (SYNCHRONIZE): while it runs, the answer
    is one call, with no list of processes taken; once it has ended (or the handle is no good), the list is looked at
    again."""
    global _held
    k = _procs()
    if k is None:
        return False
    with _held_lock:
        if _held is not None:
            try:
                if k.WaitForSingleObject(_held[1], 0) == WAIT_TIMEOUT:
                    return True
                k.CloseHandle(_held[1])
            except Exception:
                pass
            _held = None
        pids = game_pids()
        for pid in pids:
            try:
                h = k.OpenProcess(SYNCHRONIZE | QUERY_LIMITED, False, pid)
            except Exception:
                h = None
            if h:
                _held = (pid, h)
                break
        return bool(pids)


def game_started_at():
    """When the running game started (unix seconds), or None (not running, can't be told). The game reads its packages
    (the stage lists among them) as it starts: one changed after that is not the one it runs with."""
    if not game_running() or _held is None:
        return None
    try:
        import ctypes
        from ctypes import wintypes
        k = ctypes.WinDLL('kernel32')
        k.GetProcessTimes.argtypes = (wintypes.HANDLE,) + (ctypes.POINTER(wintypes.FILETIME),) * 4
        k.GetProcessTimes.restype = wintypes.BOOL
        times = [wintypes.FILETIME() for _ in range(4)]
        if not k.GetProcessTimes(_held[1], *[ctypes.byref(t) for t in times]):
            return None
        ft = (times[0].dwHighDateTime << 32) | times[0].dwLowDateTime     # 100 ns since 1601
        return ft / 1e7 - 11644473600
    except Exception:
        return None


def ask_game_to_quit():
    """Ask the game to close the normal way (like clicking the window's X), so it saves as it always does on exit.
    -> True if a game window got the request. The game may still ask the player to confirm."""
    import ctypes
    from ctypes import wintypes
    pids = set(game_pids())
    if not pids:
        return False
    user32 = ctypes.windll.user32
    found = []
    proc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

    def each(hwnd, _lp):
        pid = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        if pid.value in pids and user32.IsWindowVisible(hwnd):
            found.append(hwnd)
        return True
    user32.EnumWindows(proc(each), 0)
    for hwnd in found:
        user32.PostMessageW(hwnd, 0x0010, 0, 0)   # WM_CLOSE
    return bool(found)


def backup_dir():
    from . import settings
    return os.path.join(settings.DIR, 'save-backups')


# SaveWatch reads the save once the game has left it alone this long. The game writes it in bursts a few seconds apart
# (a result, then the next zone loading): 1.5 s, and a read as soon as one look saw no change, could open it between
# two (12 Nov 2026: four finished runs whose game ran on for 2 to 13 minutes after the finish without saving their
# result, then was closed). The same as QUIET_S (read_save_idle): the official time comes about 10 s later.
SETTLE_S = 10.0


_kernel32 = None


def _read_shared(path):
    """Windows: the file read with CreateFileW sharing read, write and delete (Python's open() shares read and write
    only, which blocks a writer that replaces the file), closed at once. -> bytes. Raises OSError."""
    global _kernel32
    import ctypes
    from ctypes import wintypes
    k = _kernel32
    if k is None:
        k = ctypes.WinDLL('kernel32', use_last_error=True)     # (its own copy: the argtypes stay here)
        k.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD,
                                  wintypes.DWORD, wintypes.HANDLE]
        k.CreateFileW.restype = wintypes.HANDLE
        k.ReadFile.argtypes = [wintypes.HANDLE, ctypes.c_void_p, wintypes.DWORD, ctypes.POINTER(wintypes.DWORD),
                               ctypes.c_void_p]
        k.ReadFile.restype = wintypes.BOOL
        k.CloseHandle.argtypes = [wintypes.HANDLE]
        k.CloseHandle.restype = wintypes.BOOL
        _kernel32 = k
    # GENERIC_READ; FILE_SHARE_READ | FILE_SHARE_WRITE | FILE_SHARE_DELETE; OPEN_EXISTING; FILE_ATTRIBUTE_NORMAL
    h = k.CreateFileW(path, 0x80000000, 0x7, None, 3, 0x80, None)
    if not h or h == wintypes.HANDLE(-1).value:
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        chunks, buf, got = [], ctypes.create_string_buffer(1 << 16), wintypes.DWORD()
        while True:
            if not k.ReadFile(h, ctypes.addressof(buf), len(buf), ctypes.byref(got), None):
                raise ctypes.WinError(ctypes.get_last_error())
            if not got.value:
                return b''.join(chunks)
            chunks.append(buf.raw[:got.value])
    finally:
        k.CloseHandle(h)


def read_save(path=None):
    """The game's save (or path), read in one go and closed at once. -> bytes. Raises OSError (e.g. while the game
    writes it: it opens it to itself)."""
    path = path or SAVE
    if os.name == 'nt':
        try:
            return _read_shared(path)
        except OSError:
            raise
        except Exception:                                      # (ctypes not as expected: Python's own way)
            pass
    with open(path, 'rb') as f:
        return f.read()


def lately(t, s):
    """Is t less than s seconds ago? Not one still to come: a file written before the PC's clock was put back by hours
    would be "just written" until then, and never read (report #807, 27 Dec 2026)."""
    return -60.0 < time.time() - t < s


QUIET_S = 10.0          # read_save_idle: the save left alone this long while the game runs


def read_save_idle(path=None):
    """read_save() for a look the app takes on its own while the game may be running (the rally in progress, the
    game's own stage id), not in answer to the game. The game opens its save to write it with no sharing at all, so
    any handle the app has open at that moment, however it shares, makes the game's write fail (a stuck loading screen,
    a result never saved). While the game runs the save is read only once the game has left it alone for QUIET_S: it
    writes it in bursts (a result, then the next zone loading a few seconds later), so a quiet save is unlikely to be
    written in the few milliseconds a read takes. Raises OSError meanwhile."""
    path = path or SAVE
    if game_running() and lately(os.stat(path).st_mtime, QUIET_S):
        raise OSError('the game wrote its save just now: not read yet')
    return read_save(path)


class SaveWatch:
    """The game's save while finished stages wait for their result (app.py, leagueui.py). The game writes its result
    when the driver leaves its results screen, just when these waits look for it, and its file writer wants the file
    to itself: a read at that moment can make the game's save fail. So each look only asks for the file's time and size
    (that opens nothing the game could trip over), and the save is read only when it has changed since it was last
    read and has been left alone for SETTLE_S (by its time, however many looks saw it unchanged): about once per burst
    of saves the game writes, never while it writes, nor between two writes of one burst."""

    def __init__(self, path=None):
        self.path = path
        self.seen = None        # (time, size, file id) at the last look
        self.done = None        # ... when the save was last read
        self.last = ''          # what the last look did (for official.log): unchanged, settling, read, or the error

    def pending(self):
        """Has the game written something the app has not read yet (settling, or a read that failed)?"""
        return self.seen is not None and self.seen != self.done

    def look(self):
        """-> the save's bytes when it holds something not read yet and has settled, else None (also when it can't be
        read: the next look tries again)."""
        path = self.path or SAVE
        try:
            st = os.stat(path)
        except OSError as e:
            self.last = 'stat failed: %s' % e
            return None
        sig = (st.st_mtime_ns, st.st_size, st.st_ino)
        self.seen = sig
        if sig == self.done:
            self.last = 'unchanged'
            return None                                        # read already, unchanged since
        if lately(st.st_mtime, SETTLE_S):
            self.last = 'settling'
            return None                                        # written lately (more may follow): a later look
        try:
            b = read_save(path)
        except OSError as e:
            self.last = 'read failed: %s' % e
            return None
        self.done = sig
        self.last = 'read (%d bytes, written %s)' % (len(b), time.strftime('%H:%M:%S', time.localtime(st.st_mtime)))
        return b


def read_save_now():
    """The save as it is now, for a last look before a waiting run is given up (the game closed, or the wait over):
    -> bytes, or None if it can't be read (read_save_idle: not while the game is writing it)."""
    try:
        return read_save_idle()
    except OSError:
        return None


def read_for_daily(ch):
    """The save as it is, once it may be rewritten for the daily `ch` (needs stageId, carId, weatherGame,
    startSeconds). Raises SaveError."""
    if game_running():
        raise SaveError(_('Close Assetto Corsa Rally first: it rewrites its save when it exits.'))
    if not os.path.exists(SAVE):
        # (starting the game is not enough: it writes its save only once something is started in it)
        raise SaveError((_('The game has no save yet: it writes one once you start something in it.') + '\n\n') + START_ONE)
    for k in ('stageId', 'carId', 'weatherGame', 'startSeconds'):
        if ch.get(k) in (None, ''):
            raise SaveError(_('This daily has no %s yet, set it up in the game by hand.') % k)
    return read_save()


def write_daily(ch):
    """Set the game's save to the daily `ch` (its Single Rally Stage). -> message."""
    b = read_for_daily(ch)
    replace(apply_daily(b, ch['stageId'], ch['carId'], ch['startSeconds'], ch['weatherGame']))
    return _('Set up: %s · %s · %s') % (ch['stageId'], ch['carId'], ch.get('weatherLabel') or ch['weatherGame'])


def _copy_durable(src, dst):
    """src copied to dst and flushed to the disk (a PC that goes down right after must not find an empty copy)."""
    shutil.copy2(src, dst)
    with open(dst, 'r+b') as f:
        os.fsync(f.fileno())


def replace(new):
    """Write `new` as the game's save, keeping a backup of the old one first. Both are flushed to the disk before the
    new save is swapped in: a PC that goes down meanwhile finds the old save or the new one, never an empty one, and
    the backup whole (#146: a crash that took the PC down right after DRIVE)."""
    os.makedirs(backup_dir(), exist_ok=True)
    stamp = time.strftime('%Y%m%d-%H%M%S')
    _copy_durable(SAVE, os.path.join(backup_dir(), 'PlayerDataSaveSlot-%s.sav' % stamp))
    olds = sorted(n for n in os.listdir(backup_dir()) if n.endswith('.sav'))
    for n in olds[:-15]:   # keep the last 15
        os.remove(os.path.join(backup_dir(), n))
    tmp = SAVE + '.acrdaily.tmp'
    with open(tmp, 'wb') as f:
        f.write(new)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, SAVE)


def _backups():
    try:
        return sorted(n for n in os.listdir(backup_dir()) if re.fullmatch(r'PlayerDataSaveSlot-\d{8}-\d{6}\.sav', n))
    except OSError:
        return []


def _when(name):
    d = name[len('PlayerDataSaveSlot-'):-4]
    return '%s-%s-%s %s:%s' % (d[:4], d[4:6], d[6:8], d[9:11], d[11:13])


def latest_backup():
    """When the save restore_latest() would put back is from ('2026-12-27 21:05', this PC's time), or None. Since DRIVE is done in the
    running game that can be weeks ago: said before it is put back."""
    olds = _backups()
    return _when(olds[-1]) if olds else None


def restore_latest():
    """Put back the save from before the last set-up; the one there now is kept as the newest backup, so doing it again brings that one
    back (a driver got a save from weeks before, and the one they had was gone: Discord, 27 Dec 2026). -> message."""
    if game_running():
        raise SaveError(_('Close Assetto Corsa Rally first.'))
    olds = _backups()
    if not olds:
        raise SaveError(_('No backup yet.'))
    with open(os.path.join(backup_dir(), olds[-1]), 'rb') as f:
        old = f.read()
    if os.path.exists(SAVE):
        replace(old)                                   # (which keeps the one there now first)
    else:
        _copy_durable(os.path.join(backup_dir(), olds[-1]), SAVE)
    return _('Restored the save from %s') % _when(olds[-1])


SET_UP_AT = None      # when the app last started the game with a set-up of its own in the save (launch_game(set_up=True))


def launch_game(set_up=False):
    """Start the game through Steam. set_up: the app has just put a set-up in the save (DRIVE / CONTINUE the old way):
    the stages the game is then taken to count (the mod takes it from ingame-app.txt's 'own': appui.lua)."""
    global SET_UP_AT, LAUNCHED_AT
    import time
    LAUNCHED_AT = time.time()                     # (restartwin.py: the game started again by the app)
    if set_up:
        SET_UP_AT = time.time()
    from . import proton
    if proton.is_wine():                          # (Linux: the app closes for it, and comes back with it)
        proton.play(set_up)
        return
    opener.start('steam://rungameid/%d' % STEAM_APP)
