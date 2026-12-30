"""This PC's processor, for the tools that build a stage on it (issue #218: acr-ref.exe stopped with "illegal instruction" in
its Oodle library, an instruction the driver's processor doesn't have; the app only said to press Send diagnostics)."""
import ctypes
import os
import re
import shutil
import subprocess
import tempfile

from .i18n import _

ILLEGAL = re.compile(r'(?i)(?<!\d)(-1073741795|3221225501)(?!\d)|0xC000001D|illegal instruction')
CANT_RUN = _("This PC's processor can't run one of the building tools. Press Send diagnostics in SETTINGS, so we can look for a way.")
FEATURES = ((40, 'AVX2'), (39, 'AVX'), (38, 'SSE4.2'))         # (IsProcessorFeaturePresent)


# acr-ref and acr-additive read the game with the library of this name beside them, and fetch the newest one when there is none:
# 2.9.16, which needs AVX2 (reports #817, #820 and #822: a Core i5-2400). retoc, beside them, has 2.9.10, which doesn't: the same
# functions, and the same files read with it (tried on the game's tables, 30 Dec 2026).
OODLE, PLAIN_OODLE = 'oodle-data-shared.dll', 'oo2core_9_win64.dll'
READERS = ('acr-ref.exe', 'acr-additive.exe')


def has(feature):
    """Whether this processor has it ('AVX2'). Can't be told: True."""
    try:
        return bool(ctypes.windll.kernel32.IsProcessorFeaturePresent({n: i for i, n in FEATURES}[feature]))
    except (AttributeError, OSError):
        return True


def plain_oodle(root, paks, more=(), run=subprocess.run):
    """On a processor without AVX2: the library that runs on it, put beside each reader under root, before one is started.
    paks: the game's own containers (retoc fetches its library as it first reads one). more: other places it may be in.
    -> how many got it. Never raises: without it the build says that this PC can't run a tool, as before."""
    if has('AVX2'):
        return 0
    try:
        found = [(d, {n.lower() for n in names}) for d, _dirs, names in os.walk(root)]
        readers = [d for d, names in found if names & set(READERS)]
        retocs = [d for d, names in found if 'retoc.exe' in names]

        def have():
            return next((p for p in (os.path.join(d, PLAIN_OODLE) for d in (*retocs, *more)) if os.path.isfile(p)), None)
        src = have() if readers else None
        if readers and not src and retocs:
            with tempfile.TemporaryDirectory() as t:
                run([os.path.join(retocs[0], 'retoc.exe'), 'to-legacy', '--version', 'UE5_6', '--no-shaders', '--filter',
                     'DT_RallyWeekendCalendarPreset', paks, os.path.join(t, 'out')], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL, cwd=retocs[0], timeout=180, creationflags=0x08000000 if os.name == 'nt' else 0)
            src = have()
        for d in readers if src else ():
            shutil.copyfile(src, os.path.join(d, OODLE))
        return len(readers) if src else 0
    except (OSError, subprocess.SubprocessError):
        return 0


def cant_run(detail):
    """Did a tool stop on an instruction this processor doesn't have? detail: its last words, or its exit code."""
    return bool(ILLEGAL.search(str(detail or '')))


def describe():
    """'<the processor's name>, AVX2 yes, AVX yes, SSE4.2 yes' for the diagnostics. Never raises."""
    name = '?'
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r'HARDWARE\DESCRIPTION\System\CentralProcessor\0') as k:
            name = ' '.join(str(winreg.QueryValueEx(k, 'ProcessorNameString')[0]).split())
    except (ImportError, OSError):
        pass
    try:
        has = ctypes.windll.kernel32.IsProcessorFeaturePresent
        return ', '.join([name] + ['%s %s' % (n, 'yes' if has(i) else 'no') for i, n in FEATURES])
    except (AttributeError, OSError):
        return name
