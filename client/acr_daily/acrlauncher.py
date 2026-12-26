"""ACR Launcher (github.com/VictorLab75/AssettoCorsaRally-Launcher), VictorLab75's mod manager, beside this app (26 Dec 2026, the user:
"design a button to open ACR LAUNCHER directly ... everything done in acr launcher can be translated to acr daily").

It is a program of its own and stays one: nothing of it is in here, nothing of it is changed, and its files are only looked at.
Opened from here (open_it), it does what it does: its mod library, mods switched on and off, their folders. What it puts in
the game is a stage or a car like any other, so this app finds it by looking at the game, never by asking ACR Launcher:

  - its library's stages and cars are in the catalogue (server src/poolmods.js, `install` 'launcher'), so DOWNLOADS shows them, DRIVE
    knows them, and a button there opens ACR Launcher, which installs them. This app never downloads one of those;
  - a stage it installed has its Rally Weekend from the one stage list, as every set has (stagelist.is_open);
  - what it switched off is in <game>\\ACR-Disabled-Mods, out of the game: said so, instead of "not installed" (switched_off).

The other way round, it runs this app to have the lists made again before it starts the game (rebuild.py). docs/acr-launcher.md has
who does what."""
import io
import os
import struct
import subprocess
import webbrowser

EXE = 'AcrLauncher.exe'
PAGE = 'https://github.com/VictorLab75/AssettoCorsaRally-Launcher/releases/latest'
UNINSTALL = r'Software\Microsoft\Windows\CurrentVersion\Uninstall\AcrLauncher'      # (its setup's, for this Windows user)
OFF_DIR = 'ACR-Disabled-Mods'            # (in the game's folder: a mod switched off there, in the folder it had in ~mods)
OWN = ('acrlauncher', 'zz_acrlauncher')  # (its own containers, no mod's: merged tables, a mod's fix, the pace notes edited in it)


def own(name):
    """A container of ACR Launcher's own, by its file's name: it can name stages that aren't in the game (their pace notes)."""
    return os.path.basename(str(name)).lower().startswith(OWN)


def _said():
    """Where its setup says it is: [paths] (Windows' list of installed programs, as its uninstaller has it)."""
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, UNINSTALL) as k:
            out = []
            for name, to in (('InstallLocation', lambda v: os.path.join(v.strip('"'), EXE)), ('DisplayIcon', lambda v: v.rsplit(',', 1)[0].strip('"'))):
                try:
                    v = winreg.QueryValueEx(k, name)[0]
                    if v:
                        out.append(to(str(v)))
                except OSError:
                    pass
            return out
    except (ImportError, OSError):
        return []


def path():
    """Its program, or None: not installed on this PC (or not where its setup puts it: only its shortcut knows, then that)."""
    home, menu = os.environ.get('LOCALAPPDATA'), os.environ.get('APPDATA')
    at = _said() + ([os.path.join(home, 'Programs', 'ACR Launcher', EXE)] if home else [])
    for p in at:
        if os.path.basename(p).lower() == EXE.lower() and os.path.isfile(p):
            return p
    lnk = os.path.join(menu, 'Microsoft', 'Windows', 'Start Menu', 'Programs', 'ACR Launcher.lnk') if menu else ''
    return lnk if lnk and os.path.isfile(lnk) else None


_icon = {}                               # its program's (path, time, size) -> its icon as an .ico's bytes, or None


def icon(size):
    """Its own icon, `size` pixels a side (a PIL picture), read out of its program on this PC as Windows does for a shortcut: none
    comes with this app (its licence keeps its pictures to itself). None: not on this PC, or it can't be read."""
    p = path()
    if not p or not p.lower().endswith('.exe'):
        return None
    try:
        st = os.stat(p)
        key = (p, st.st_mtime_ns, st.st_size)
        if key not in _icon:
            _icon.clear()
            _icon[key] = None                            # (one that can't be read isn't tried at each look)
            with open(p, 'rb') as f:
                _icon[key] = _exe_icon(f)
        if not _icon[key]:
            return None
        from PIL import Image
        return Image.open(io.BytesIO(_icon[key])).convert('RGBA').resize((size, size), Image.LANCZOS)
    except (ImportError, OSError, ValueError, LookupError, SyntaxError, struct.error, MemoryError):
        return None


def _exe_icon(f):
    """The largest picture of a Windows program's first icon, as an .ico's bytes; None without one. Only its resources are read: the
    program can be 100 MB."""
    def at(pos, fmt):
        f.seek(pos)
        return struct.unpack('<' + fmt, f.read(struct.calcsize('<' + fmt)))
    if at(0, '2s')[0] != b'MZ':
        return None
    pe = at(0x3c, 'I')[0]
    if at(pe, '4s')[0] != b'PE\0\0':
        return None
    sections, opt = at(pe + 6, 'H')[0], pe + 24
    res = at(opt + (112 if at(opt, 'H')[0] == 0x20b else 96) + 2 * 8, 'I')[0]             # (64-bit or 32; the resources: the third)
    table = [at(opt + at(pe + 20, 'H')[0] + 40 * n + 8, '4I') for n in range(sections)]   # (its size, address, size and place in the file)

    def place(rva):
        for size, va, raw, pos in table:
            if va <= rva < va + max(size, raw):
                return pos + rva - va
        raise ValueError('not in the file')
    if not res:
        return None
    root = place(res)

    def entries(off):
        named, ids = at(root + off + 12, '2H')
        return [at(root + off + 16 + 8 * n, '2I') for n in range(named + ids)]

    def data(off):
        """What is under an entry, in its first language."""
        for _depth in range(3):
            if not off & 0x80000000:
                break
            off = entries(off & 0x7fffffff)[0][1]
        rva, size = at(root + off, '2I')
        if size > 4 << 20:
            raise ValueError('no icon is that big')
        f.seek(place(rva))
        return f.read(size)
    kinds = dict(entries(0))
    if 3 not in kinds or 14 not in kinds:                # (RT_ICON, RT_GROUP_ICON)
        return None
    group = data(entries(kinds[14] & 0x7fffffff)[0][1])
    pics = [struct.unpack_from('<4B2HIH', group, 6 + 14 * n) for n in range(struct.unpack_from('<H', group, 4)[0])]
    best = max(pics, key=lambda p: (p[0] or 256, p[5]))  # (0: 256 pixels)
    pic = data(dict(entries(kinds[3] & 0x7fffffff))[best[7]])
    return struct.pack('<3H4B2H2I', 0, 1, 1, *best[:6], len(pic), 22) + pic


def open_it():
    """ACR Launcher started, or its window brought to the front when it is open already (it runs once: started again, it shows the
    one there is). Not on this PC: its download page in the browser. -> 'open' or 'page'."""
    p = path()
    if p:
        try:
            if p.lower().endswith('.lnk'):
                os.startfile(p)                          # noqa: S606
            else:
                from .community import child_env
                subprocess.Popen([p], cwd=os.path.dirname(p), env=child_env(), close_fds=True)
            _let_front()
            return 'open'
        except (AttributeError, OSError):                # (gone since, or Windows wouldn't: its page, to get it again)
            pass
    webbrowser.open(PAGE)
    return 'page'


def _let_front():
    """Its window may come to the front though this app has it now (Windows lets only the program in front say so)."""
    try:
        import ctypes
        ctypes.windll.user32.AllowSetForegroundWindow(-1)
    except (AttributeError, OSError):
        pass


_kept = {}                               # game -> (when it was looked at: _stamp, {stem: stage ids})


def stamp(game):
    """What says that mods were put in, taken out or switched since: ~mods' and the switched-off ones' folders, as they stand."""
    from .community import mods_dir
    return _stamp(mods_dir(game)) + _stamp(os.path.join(game, OFF_DIR)) if game else ()


def mods(game):
    """The mods' own files in the game, {(path, size)}: not the lists this app and ACR Launcher make from them."""
    from .community import mods_dir
    from . import carlist, stagelist
    ours, out = (stagelist.NAME.lower(), carlist.NAME.lower(), 'pakchunk99-tables_stagegen'), set()
    for d, _dirs, names in os.walk(mods_dir(game)) if game else ():
        for n in names:
            if n.lower().endswith('.utoc') and not own(n) and not n.lower().startswith(ours):
                try:
                    out.add((os.path.join(d, n), os.path.getsize(os.path.join(d, n))))
                except OSError:
                    pass
    return out


def _stamp(root):
    out = []
    for d, _dirs, names in os.walk(root):
        try:
            out.append((d, os.stat(d).st_mtime_ns, len(names)))
        except OSError:
            pass
    return tuple(out)


def off(game):
    """The containers of the mods switched off in ACR Launcher: {name in small letters, no extension: [its stages' ids]}."""
    root = os.path.join(game, OFF_DIR) if game else ''
    if not root or not os.path.isdir(root):
        return {}
    now, kept = _stamp(root), _kept.get(game)
    if kept and kept[0] == now:
        return kept[1]
    from . import community
    out = {}
    for d, _dirs, names in os.walk(root):
        for n in names:
            stem, ext = os.path.splitext(n)
            if ext.lower() == '.utoc' and not own(n):
                out[stem.lower()] = community.pack_stages(os.path.join(d, n))
    _kept[game] = (now, out)
    return out


def switched_off(game, item):
    """Whether this stage or car is on the PC, but switched off in ACR Launcher."""
    from . import community
    away = off(game)
    if not away:
        return False
    if item.get('kind') == 'car':
        car = str(item.get('carId') or '-').lower()
        if any(car in community.blueprints(os.path.join(d, n)) for d, _dirs, names in os.walk(os.path.join(game, OFF_DIR)) for n in names
               if n.lower().endswith('.utoc') and not own(n)):
            return True
        return any(all(n.rsplit('.', 1)[0] in away for n in names) for _v, names in community.car_sets(item))
    have = {k for ids in away.values() for i in ids for k in community._stage_keys(i)}
    return any(community._stage_keys(s.get('stageId')) & have for s in item.get('stages') or [])
