"""Linux: what `protontricks-launch` started stays until the app has ended, and an update or a restart of it.

protontricks-launch waits for the one program it started, then stops everything else in its container: the installer of the
app's own update was cut off as soon as the app closed for it (seen 29 Dec 2026, 0.2.35 to 0.2.36), and a new language's
restart goes the same way. So there the first ACR-Daily.exe only opens the app and waits: a job says what
came from it. An app the game opened needs none of it: the game's container stays.

Run before anything else of the app is loaded (run.py). On Windows wanted() is False and nothing here does anything."""
import ctypes
import ntpath
import os
import shutil
import subprocess
import sys
import time

from . import gamewatch

KEPT = 'ACR_DAILY_KEPT'              # in the environment of all a keeper waits for
# (opened by the game's mod, or by an update or a new language of such an app; for ACR Launcher: its exit code)
NOT_FOR = {'--with-game', '--updated', '--restarted', '--rebuild-lists'}
POLL_S = 0.5
PROCESS_LIST = 3                     # JobObjectBasicProcessIdList


class _Pids(ctypes.Structure):
    _fields_ = [('assigned', ctypes.c_uint32), ('n', ctypes.c_uint32), ('pids', ctypes.c_size_t * 256)]


def wine():
    # (not proton.is_wine: proton.py loads much of the app, and this runs first at every start, on Windows too)
    try:
        return sys.platform == 'win32' and hasattr(ctypes.CDLL('ntdll'), 'wine_get_version')
    except OSError:
        return False


def kept():
    return KEPT in os.environ and wine()


def wanted():
    return bool(getattr(sys, 'frozen', False)) and KEPT not in os.environ and not NOT_FOR & set(sys.argv[1:]) and wine()


class Job:
    """A Windows job this process is in: all it starts, and all that those start, is in it too."""

    def __init__(self):
        k = self.k = ctypes.WinDLL('kernel32', use_last_error=True)
        k.CreateJobObjectW.restype = k.GetCurrentProcess.restype = ctypes.c_void_p
        k.CreateJobObjectW.argtypes = (ctypes.c_void_p, ctypes.c_wchar_p)
        k.AssignProcessToJobObject.argtypes = (ctypes.c_void_p, ctypes.c_void_p)
        k.QueryInformationJobObject.argtypes = (ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p, ctypes.c_uint32, ctypes.c_void_p)
        self.win = gamewatch._Win()
        self.h = k.CreateJobObjectW(None, None)
        if not self.h or not k.AssignProcessToJobObject(self.h, k.GetCurrentProcess()):
            raise OSError('no job')

    def others(self):
        """ACR Daily's own programs in it, besides this one."""
        got = _Pids()
        if not self.k.QueryInformationJobObject(self.h, PROCESS_LIST, ctypes.byref(got), ctypes.sizeof(got), None):
            return []
        return [p for p in map(self.path, got.pids[:got.n]) if counts(p)]

    def path(self, pid):
        h = pid != os.getpid() and self.win.open(pid)
        if not h:                        # (this one, or ended meanwhile)
            return None
        try:
            return self.win.image(h)
        finally:
            self.win.close(h)


def counts(path):
    """Is it ACR Daily's own: the app, its installer (ACR-Daily-Setup-update.exe, then .tmp)? Nothing else is waited for, or the
    game would never start: Wine's desktop (explorer.exe, tabtip.exe) ends last of all, a stage's tool when the player closes it."""
    return ntpath.basename(path or '').lower().startswith('acr-daily')


def run(job=None, popen=subprocess.Popen, sleep=time.sleep):
    """The app opened and waited for. -> True, or False when that can't be done: this process is the app then."""
    exe = os.path.abspath(sys.executable)
    env = dict(os.environ, PYINSTALLER_RESET_ENVIRONMENT='1', **{KEPT: '1'})
    try:
        job = job or Job()
        app = popen([exe] + sys.argv[1:], env=env, close_fds=True)
    except (OSError, AttributeError):
        return False
    app.wait()
    while job.others():                  # (what outlives it: an installer, the new version)
        sleep(POLL_S)
    put_back(exe)
    return True


def aside(p):
    """What an earlier update left, out of the way under a name of its own: the keeper may have it open still."""
    if os.path.exists(p):
        os.replace(p, '%s-%d' % (p, time.time_ns()))


def make_way(exe):
    """Before the installer runs: the keeper has the app's files open, and Wine lets those be renamed but not replaced or
    deleted. The exe under the name the installer keeps the old one by, and a copy in its place that nothing has open: an
    app to start should the installer give up."""
    aside(os.path.join(os.path.dirname(exe), '_internal.old'))
    aside(exe + '.old')
    shutil.copy2(exe, exe + '.new')
    os.replace(exe, exe + '.old')
    os.replace(exe + '.new', exe)


def put_back(exe):
    """No exe there (the installer ended half way): the old one back in its place."""
    try:
        if not os.path.exists(exe):
            os.replace(exe + '.old', exe)
    except OSError:
        pass
