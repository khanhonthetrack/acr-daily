"""What ran on the PC beside the game while a run's clock ran, in one line of official.log, which Send diagnostics sends
(app.py _measure, next to telemetry.PacketRate's line).

Drivers have short freezes that are not in the game mod's own frames (its log says so) and that went away for one with
Discord closed, for another with SimHub closed (issue #130); nothing in a report said what was running. So: how busy the
PC was, how much memory was left (a PC short of it stops for the disk, and closing any big program cures that), and the
processor time the game, this app and the programs on KNOWN took, each in per cent of one core.

Only programs on KNOWN are ever named: what else a driver has open is theirs, and is not looked at.

It costs two looks at Windows' list of processes a run (its start and its end, a few ms each, on a thread of their own)."""
import os
import threading

KNOWN = {                      # the program's file -> its name; several files of one program are added up
    'discord.exe': 'Discord', 'discordptb.exe': 'Discord', 'discordcanary.exe': 'Discord',
    'simhubwpf.exe': 'SimHub', 'crewchiefv4.exe': 'Crew Chief', 'secondmonitor.exe': 'Second Monitor',
    'obs64.exe': 'OBS', 'obs32.exe': 'OBS', 'streamlabs obs.exe': 'Streamlabs', 'streamlabs desktop.exe': 'Streamlabs',
    'medal.exe': 'Medal', 'overwolf.exe': 'Overwolf', 'gamebar.exe': 'Game Bar', 'gamebarftserver.exe': 'Game Bar',
    'rtss.exe': 'RivaTuner', 'msiafterburner.exe': 'MSI Afterburner', 'hwinfo64.exe': 'HWiNFO', 'hwinfo32.exe': 'HWiNFO',
    'nvidia overlay.exe': 'NVIDIA overlay', 'nvidia share.exe': 'NVIDIA overlay',
    'radeonsoftware.exe': 'AMD Software', 'amdrsserv.exe': 'AMD Software',
    'icue.exe': 'iCUE', 'lghub.exe': 'G HUB', 'lcore.exe': 'Logitech Gaming Software', 'razer synapse 3.exe': 'Razer Synapse',
    'steelseriesgg.exe': 'SteelSeries GG', 'signalrgb.exe': 'SignalRGB', 'openrgb.exe': 'OpenRGB',
    'wallpaper32.exe': 'Wallpaper Engine', 'wallpaper64.exe': 'Wallpaper Engine', 'lively.exe': 'Lively Wallpaper',
    'vrserver.exe': 'SteamVR', 'virtualdesktop.streamer.exe': 'Virtual Desktop', 'ovrserver_x64.exe': 'Meta Quest Link',
    'parsecd.exe': 'Parsec', 'teamviewer.exe': 'TeamViewer', 'anydesk.exe': 'AnyDesk',
    'chrome.exe': 'Chrome', 'msedge.exe': 'Edge', 'firefox.exe': 'Firefox', 'brave.exe': 'Brave', 'opera.exe': 'Opera',
    'spotify.exe': 'Spotify', 'steamwebhelper.exe': 'Steam', 'msmpeng.exe': 'Windows Defender',
}
MIN_S = 20.0                   # a shorter run: no line (the shares of a few seconds say little)


def look():
    """-> {'t': seconds, 'busy': seconds, 'cores': n, 'procs': {name: (count, processor seconds)}} now, or None where it
    can't be read (not Windows). The game is 'game', this app 'ACR Daily'. A program whose times Windows keeps to itself
    (one started as administrator) is counted with None."""
    if os.name != 'nt':
        return None
    try:
        import ctypes
        import time
        from ctypes import wintypes
        from .modinstall import _kernel32, _processes
        from .saveslot import GAME_EXE, QUERY_LIMITED
        k = _kernel32()
        times = (wintypes.FILETIME * 4)()
        k.GetProcessTimes.argtypes = (wintypes.HANDLE,) + (ctypes.c_void_p,) * 4
        k.GetSystemTimes.argtypes = (ctypes.c_void_p,) * 3

        def sec(f):
            return ((f.dwHighDateTime << 32) | f.dwLowDateTime) / 1e7
        if not k.GetSystemTimes(*(ctypes.byref(times, i * ctypes.sizeof(wintypes.FILETIME)) for i in range(3))):
            return None
        out = {'t': time.monotonic(), 'free': free_memory(k), 'busy': sec(times[1]) + sec(times[2]) - sec(times[0]),    # (kernel time holds idle)
               'cores': os.cpu_count() or 1, 'procs': {}}
        for pid, exe in _processes(k):
            exe = exe.lower()
            name = 'game' if exe == GAME_EXE.lower() else 'ACR Daily' if pid == os.getpid() else KNOWN.get(exe)
            if name is None:
                continue
            used = None
            h = k.OpenProcess(QUERY_LIMITED, False, pid)
            if h:
                try:
                    if k.GetProcessTimes(h, *(ctypes.byref(times, i * ctypes.sizeof(wintypes.FILETIME)) for i in range(4))):
                        used = sec(times[2]) + sec(times[3])
                finally:
                    k.CloseHandle(h)
            n, had = out['procs'].get(name, (0, 0.0))
            out['procs'][name] = (n + 1, None if used is None or had is None else had + used)
        return out
    except Exception:
        return None


def free_memory(k):
    """-> (GB free, GB there) of the PC's memory, or None."""
    import ctypes
    from ctypes import wintypes

    class Status(ctypes.Structure):                    # MEMORYSTATUSEX
        _fields_ = [('size', wintypes.DWORD), ('load', wintypes.DWORD)] + [
            (n, ctypes.c_ulonglong) for n in ('phys', 'free', 'page', 'page_free', 'virt', 'virt_free', 'ext')]
    st = Status(size=ctypes.sizeof(Status))
    return (st.free / 2 ** 30, st.phys / 2 ** 30) if k.GlobalMemoryStatusEx(ctypes.byref(st)) else None


def words(a, b):
    """The line for the two looks, or None (one missing, or too short a time between them)."""
    if not a or not b or b['t'] - a['t'] < MIN_S:
        return None
    s = b['t'] - a['t']

    def share(name):
        now, was = b['procs'].get(name), a['procs'].get(name)
        if now is None:
            return 'closed during it'
        new = '' if was is not None else ', started during it'
        if now[1] is None or (was is not None and was[1] is None):
            return 'running' + new
        return '%.0f %%%s' % (100.0 * max(0.0, now[1] - (was[1] if was else 0.0)) / s, new)    # (a part of it closed: 0)
    busy = 100.0 * max(0.0, b['busy'] - a['busy']) / s / b['cores']
    others = sorted((set(a['procs']) | set(b['procs'])) - {'game', 'ACR Daily'})
    parts = ['%s %s' % (n, share(n)) for n in ['game', 'ACR Daily'] if n in b['procs'] or n in a['procs']]
    left = [x['free'] for x in (a, b) if x.get('free')]
    memory = '%.1f of %.0f GB of memory free' % min(left) if left else 'its memory not read'
    return 'beside the game while the clock ran (%d:%02d): the PC %.0f %% busy (%d threads), %s; of one core: %s; %s' % (
        s // 60, s % 60, min(100.0, busy), b['cores'], memory, ', '.join(parts) or 'the game not seen',
        ', '.join('%s %s' % (n, share(n)) for n in others) or 'none of the programs it knows was running')


class Beside:
    """tick(running, over) on every tick of the app: the first look as the clock starts, the second as the run is over
    (over: no run going, paused neither); -> nothing: note(line) is called on its thread."""

    def __init__(self, note, look=look, spawn=None):
        self.note, self.look = note, look
        self.spawn = spawn or (lambda fn: threading.Thread(target=fn, daemon=True).start())
        self.run = None                                # {'a': its first look} while a run goes

    def tick(self, running, over):
        if running and self.run is None:
            run = self.run = {}
            self.spawn(lambda: run.update(a=self.look()))
        elif over and self.run is not None:
            run, self.run = self.run, None

            def end():
                line = words(run.get('a'), self.look())
                if line:
                    self.note(line)
            self.spawn(end)
