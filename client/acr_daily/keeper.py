"""Linux: what `protontricks-launch` started stays until all the app started has ended.

protontricks-launch waits for the one program it started, then stops everything else in its container: the installer of the
app's own update was cut off as soon as the app closed for it (seen 29 Dec 2026, 0.2.35 to 0.2.36), and a new language's
restart goes the same way. So there the first ACR-Daily.exe only opens the app and waits, in a job with all that
comes from it. An app the game opened needs none of it: the game's container stays.

Run before anything else of the app is loaded (run.py). On Windows wanted() is False and nothing here does anything."""
import ctypes
import ntpath
import os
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
        """The programs in it besides this one and Windows' own."""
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
    """Wine starts its desktop (explorer.exe, tabtip.exe) from the first program with a window: they are in the job too, and
    stay until all others have ended. Waited for, the keeper never ended, and the game never started."""
    windows = ntpath.normcase(os.environ.get('SystemRoot') or r'C:\windows').rstrip('\\') + '\\'
    return bool(path) and not ntpath.normcase(path).startswith(windows)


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


def make_way(exe):
    """Before the installer runs: the keeper has the app's files open, and Wine lets those be renamed but not replaced or
    deleted. The exe under the name the installer keeps the old one by; what an earlier update left, out of its way."""
    d = os.path.dirname(exe)
    for p in (os.path.join(d, '_internal.old'), exe + '.old'):
        if os.path.exists(p):
            os.replace(p, '%s-%d' % (p, time.time_ns()))
    os.replace(exe, exe + '.old')


def put_back(exe):
    """The installer ended with no new version in: the old exe back in its place."""
    try:
        if not os.path.exists(exe):
            os.replace(exe + '.old', exe)
    except OSError:
        pass
