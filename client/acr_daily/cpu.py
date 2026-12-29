"""This PC's processor, for the tools that build a stage on it (issue #218: acr-ref.exe stopped with "illegal instruction" in
its Oodle library, an instruction the driver's processor doesn't have; the app only said to press Send diagnostics)."""
import ctypes
import re

from .i18n import _

ILLEGAL = re.compile(r'(?i)(?<!\d)(-1073741795|3221225501)(?!\d)|0xC000001D|illegal instruction')
CANT_RUN = _("This PC's processor can't run one of the building tools. Press Send diagnostics in SETTINGS, so we can look for a way.")
FEATURES = ((40, 'AVX2'), (39, 'AVX'), (38, 'SSE4.2'))         # (IsProcessorFeaturePresent)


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
