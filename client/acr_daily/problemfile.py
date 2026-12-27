"""PROBLEM REPORT (MY MODS, 22 Dec 2026): one .zip on this PC with what helps to find what is wrong with the mods: the mods and
how each is (modhealth.report), the app's and the game's logs. Never sent by the app: the player gives it to whom they want.
What says who they are is taken out of every text first (clean): the Windows user, the PC's name, the driver's name, Steam
id, sign-in token, addresses on the network. Of the settings only KEEP goes in."""
import glob
import json
import os
import platform
import re
import time
import zipfile

from . import __version__, community, gamelog, modhealth, proton, settings

KEEP = ('lang', 'overlay', 'autoDrive', 'replays', 'liveCars', 'ghostCars', 'window', 'stageList', 'carList', 'listNotes', 'listLocations',
        'palahiCalendars', 'wrcgCalendars')
SECRET = ('token', 'steamId', 'name', 'adminKey', 'appId')
APP_LOGS = ('crash.txt', 'stagelist.log', 'watch.log', 'school-install.log', 'update.log', 'kit-*.log', 'stage-export-*.log')
TAIL = 256 * 1024


def clean(text, s=None, env=None):
    """gamelog.scrub, and the settings' own: the driver's name, Steam id, token; any Steam id or network address."""
    text = gamelog.scrub(text, env)
    for k in SECRET:
        v = str((s or {}).get(k) or '')
        if len(v) >= 3:
            pat = re.escape(v) if len(v) > 16 else r'(?<!\w)%s(?!\w)' % re.escape(v)
            text = re.sub(pat, '<%s>' % k, text, flags=re.I)
    text = re.sub(r'(?i)([a-z]:[\\/]+users[\\/]+)[^\\/\r\n"\'<>|]+', r'\1<user>', text)
    text = re.sub(r'(?<!\d)7656119\d{10}(?!\d)', '<steam id>', text)
    octet = r'(?:25[0-5]|2[0-4]\d|1?\d?\d)'
    return re.sub(r'(?<![\w.])(?!127\.)%s(?:\.%s){3}(?![\w.])' % (octet, octet), '<address>', text)


def _tail(path):
    try:
        return gamelog.read_part(path, 0, TAIL)[0]
    except OSError:
        return None


def make(game, items=(), folder=None, now=None, exe=None):
    """The report -> its path. A part that can't be read is said in it, never stops it."""
    s = settings.load()
    stamp = time.strftime('%Y-%m-%d %H%M%S', time.localtime(now))
    folder = folder or os.path.join(settings.DIR, 'reports')
    os.makedirs(folder, exist_ok=True)
    lines = ['ACR Daily problem report', 'App %s on %s' % (__version__, platform.platform() + proton.system()), 'Game build %s' % (
        community.game_build(game) or 'not found'), '', '== Mods ==']
    try:
        lines += modhealth.report(game, items) if game else ['(the game is not found)']
    except Exception as e:
        lines.append('(not read: %r)' % e)
    lines += ['', "== The files in the game's mod folders =="]
    if game:
        for d in (community.mods_dir(game), os.path.dirname(community.mods_dir(game))):
            try:
                with os.scandir(d) as it:
                    lines += ['%12d  %s  %s' % (e.stat().st_size, time.strftime('%Y-%m-%d %H:%M', time.localtime(e.stat().st_mtime)), e.name)
                              for e in sorted(it, key=lambda e: e.name.lower()) if e.is_file()]
            except OSError as e:
                lines.append('(%s)' % e)
    lines += ['', '== Settings ==', json.dumps({k: s[k] for k in KEEP if k in s}, indent=1, ensure_ascii=False)]
    parts = {'report.txt': '\n'.join(lines)}
    for pat in APP_LOGS:
        for p in sorted(glob.glob(os.path.join(glob.escape(os.path.join(settings.DIR, 'logs')), pat)), key=os.path.getmtime)[-2:]:
            parts['app/' + os.path.basename(p)] = _tail(p)
    parts['app/official.log'] = gamelog.log_tail(TAIL)
    try:
        log = gamelog.session_log(time.time())
        if log:
            parts['game/acr.log'] = gamelog.read_part(log)[0]
    except OSError:
        pass
    if exe is None and game:
        exe = os.path.join(game, 'acr', 'Binaries', 'Win64', 'acr.exe')
    parts['game/UE4SS.log'] = gamelog.ue4ss_log(exe)
    path = os.path.join(folder, 'ACR Daily report %s.zip' % stamp)
    with zipfile.ZipFile(path + '.tmp', 'w', zipfile.ZIP_DEFLATED) as z:
        for n, text in parts.items():
            if text:
                z.writestr(n, clean(text, s))
    os.replace(path + '.tmp', path)
    return path
