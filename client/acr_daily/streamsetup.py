"""Phone streaming, set up on this PC by ACR Daily (the user, 19 Dec 2026: "I understand the acr daily will come up with
some sunshine-adapter (specified for acr daily) right?" ... "Yes, build it"): what the ACR Daily app for Android needs here
to stream the game (phonelink.py), checked, and what is missing set up from its makers' own downloads, with one Windows
permission prompt.

    TAILSCALE  the phone reaches this PC anywhere: Tailscale Inc.'s MSI (its Windows code signature checked); signed in
    SUNSHINE   streams the game: LizardByte's MSI from GitHub (its SHA-256 as GitHub lists it); its service running
    GAMEPAD    the phone's pad reaches the game: ViGEmBus, Nefarius' installer (its code signature checked), installed
               without its window. Without it Sunshine says "No gamepad input is available" (seen 19 Dec 2026)
    SCREEN     a screen the phone's shape: the Virtual Display Driver's driver zip from GitHub (SHA-256), its sizes the
               phone's (it says its size: phonelink, X-ACR-Screen) and the usual phones'
    APP        Sunshine's "ACR Daily" app (this exe --phone), the stream on the virtual screen alone, at the phone's size;
               and "ACR Daily SS1" / "SS2" (this exe --phone --drive 1): the phone's daily DRIVE comes with its stream,
               straight to the stage, no click on the PC (the user, 20 Dec 2026: "it should directly go to the stage
               ... DIRECTLY!"; phonelink.local_drive). The virtual screen is set to the phone's own size whatever size
               the phone's Moonlight asks for (dd_resolution_option manual: on 19 Dec 2026 it asked for 1280x720, which
               the virtual screen did not have, and Sunshine streamed the PC's own 3440x1440 desktop instead)
    LOGIN      Sunshine's own login: made by ACR Daily, a long random one nobody types (the user, 19 Dec 2026: "set up
               all necessary sunshine settings, without looking at sunshine"), set with `sunshine --creds` (the paired
               devices stay), kept here encrypted (DPAPI) so that the phone's PIN goes in by itself (phonelink.pair).
               SETTINGS > PHONE in the window shows it, for Sunshine's own page
    LINK       SETTINGS > PHONE on, Tailscale passing port 8834 to this app

state(app) says where each stands (a thread: it asks tailscale.exe); Setup(app).start() does the rest in a thread: the
downloads (settings.DIR/phone-setup), their checks, the login made, then one elevated PowerShell script
(phone-setup.ps1) for everything that needs the administrator (installs, the driver, Program Files\\Sunshine\\config),
its steps written to result.json as it goes; then Tailscale's sign-in (its own window) and the link."""
import base64
import ctypes
import hashlib
import json
import os
import re
import secrets
import subprocess
import sys
import threading
import time
import urllib.request
import zipfile

from . import USER_AGENT, settings
from .i18n import _

STEPS = ('tailscale', 'sunshine', 'gamepad', 'screen', 'app', 'login', 'link')
PROGRAMS = os.environ.get('ProgramFiles') or r'C:\Program Files'
TAILSCALE = os.path.join(PROGRAMS, 'Tailscale', 'tailscale.exe')
TAILSCALE_GUI = os.path.join(PROGRAMS, 'Tailscale', 'tailscale-ipn.exe')
SUNSHINE = os.path.join(PROGRAMS, 'Sunshine', 'sunshine.exe')
SUNSHINE_CONF = os.path.join(PROGRAMS, 'Sunshine', 'config')
APP_NAME = 'ACR Daily'
DRIVE_APPS = ((1, 'ACR Daily SS1'), (2, 'ACR Daily SS2'))    # (the dailies' slots: app.py, phonelink.drive_arg)
TAILSCALE_MSI = 'https://pkgs.tailscale.com/stable/tailscale-setup-latest-amd64.msi'
REPOS = {'sunshine': ('LizardByte/Sunshine', r'^Sunshine-Windows-AMD64-installer\.msi$'),
         'gamepad': ('nefarius/ViGEmBus', r'^ViGEmBus_.*x64.*\.exe$'),
         'screen': ('VirtualDrivers/Virtual-Display-Driver', r'^VirtualDisplayDriver-x64\.Driver\.Only\.zip$')}
SIGNERS = {'tailscale': 'Tailscale Inc', 'gamepad': 'Nefarius'}
# the usual phones' screens (landscape), for the virtual screen: Sunshine asks it for the phone's own (dd_resolution auto)
SIZES = ((2340, 1080), (2400, 1080), (2408, 1080), (2412, 1080), (2316, 1080), (2460, 1080), (2520, 1080), (2640, 1080),
         (2772, 1240), (2800, 1260), (3088, 1440), (3120, 1440), (3200, 1440), (2556, 1179), (2796, 1290), (2532, 1170),
         (2778, 1284), (1920, 1080), (2560, 1440), (1280, 720))
SETUP_DIR = 'phone-setup'
ELEVATED_WAIT_S = 1800
CREATE_NO_WINDOW = 0x08000000


def _run(args, timeout=20):
    kw = {'capture_output': True, 'text': True, 'timeout': timeout, 'creationflags': CREATE_NO_WINDOW if os.name == 'nt' else 0}
    return subprocess.run(args, **kw)


# ---------------------------------------------------------------------- where each stands
def tailscale_state(exe=TAILSCALE, run=_run):
    """-> (ok, words, (name, ip) or None)."""
    if not os.path.exists(exe):
        return False, _('Not installed.'), None
    try:
        r = run([exe, 'status', '--json'], timeout=10)
        st = json.loads(r.stdout or '{}')
    except (OSError, ValueError, subprocess.SubprocessError):
        return False, _('Installed, not answering: is it running?'), None
    if st.get('BackendState') != 'Running':
        return False, _('Installed, not signed in.'), None
    me = st.get('Self') or {}
    name = (me.get('DNSName') or '').split('.')[0] or me.get('HostName') or ''
    ip = next((x for x in me.get('TailscaleIPs') or [] if '.' in x), '')
    return True, _('Signed in. This PC: %s (%s)') % (name, ip), (name, ip)


def _service_running(name, run=_run):
    try:
        r = run(['sc', 'query', name], timeout=8)
    except (OSError, subprocess.SubprocessError):
        return None
    out = r.stdout or ''
    if 'RUNNING' in out:
        return True
    return False if 'STATE' in out else None           # (None: no such service)


def _reg_key(path):
    try:
        import winreg
        winreg.CloseKey(winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, path))
        return True
    except OSError:
        return False


def vdd_device():
    """The Virtual Display Driver's device ('ROOT\\DISPLAY\\0000'), or None."""
    try:
        import winreg
        base = r'SYSTEM\CurrentControlSet\Enum\ROOT\DISPLAY'
        k = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, base)
    except OSError:
        return None
    try:
        i = 0
        while True:
            try:
                sub = winreg.EnumKey(k, i)
            except OSError:
                return None
            i += 1
            try:
                with winreg.OpenKey(k, sub) as d:
                    ids, _t = winreg.QueryValueEx(d, 'HardwareID')
            except OSError:
                continue
            if any(str(x).lower() == 'root\\mttvdd' for x in (ids or [])):
                return 'ROOT\\DISPLAY\\' + sub
    finally:
        winreg.CloseKey(k)


def exe_path():
    """This app's exe, for Sunshine's "ACR Daily" app (only the installed app has one)."""
    return sys.executable if getattr(sys, 'frozen', False) else ''


def read_conf(path):
    """sunshine.conf as {key: value} (its own 'key = value' lines)."""
    out = {}
    try:
        with open(path, encoding='utf-8-sig') as f:
            for line in f:
                k, sep, v = line.partition('=')
                if sep and k.strip() and not k.strip().startswith('#'):
                    out[k.strip()] = v.strip()
    except OSError:
        pass
    return out


def app_state(conf_dir=SUNSHINE_CONF, exe=None, phone=''):
    """Sunshine's "ACR Daily" apps (the stream; a daily's DRIVE with it) and the stream on the virtual screen at the
    phone's size ('2340x1080', when the phone said it) -> (ok, words)."""
    exe = exe_path() if exe is None else exe
    try:
        with open(os.path.join(conf_dir, 'apps.json'), encoding='utf-8-sig') as f:
            apps = (json.load(f) or {}).get('apps') or []
    except (OSError, ValueError):
        return False, _('Not there yet.')

    def cmd_of(name):
        x = next((x for x in apps if (x.get('name') or '').strip().lower() == name.lower()), None)
        return None if x is None else str(x.get('cmd') or '')
    cmd = cmd_of(APP_NAME)
    if cmd is None:
        return False, _('Not there yet.')
    if '--phone' not in cmd or (exe and os.path.normcase(exe) not in os.path.normcase(cmd)):
        return False, _('There, but not starting this ACR Daily.')
    for slot, name in DRIVE_APPS:
        c = cmd_of(name)
        if c is None or '--phone' not in c or '--drive %d' % slot not in c or (exe and os.path.normcase(exe) not in
                                                                              os.path.normcase(c)):
            return False, _("There; a daily's DRIVE from the phone doesn't go straight to the stage yet.")
    conf = read_conf(os.path.join(conf_dir, 'sunshine.conf'))
    if not conf.get('output_name') or conf.get('dd_configuration_option') != 'ensure_only_display':
        return False, _("There; the stream isn't on the phone's screen yet.")
    if phone and (conf.get('dd_resolution_option') != 'manual' or conf.get('dd_manual_resolution') != phone):
        return False, _("There; the stream isn't at your phone's size yet (%s).") % phone
    return True, _('Ready: the stream on a screen the phone\'s size.')


def screen_words(phone):
    return _('Ready, at your phone\'s size (%s).') % phone if phone else _('Ready.')


def vdd_has(size, path=r'C:\VirtualDisplayDriver\vdd_settings.xml'):
    """Does the virtual screen offer this size ('2340x1080')?"""
    try:
        with open(path, encoding='utf-8') as f:
            text = f.read()
    except OSError:
        return False
    w, _x, h = size.partition('x')
    return bool(re.search(r'<width>\s*%s\s*</width>\s*<height>\s*%s\s*</height>' % (re.escape(w), re.escape(h)), text))


def state(app):
    """{step: {'ok', 'words'}} for this PC now (asks tailscale.exe and sc.exe: not on the Tk thread)."""
    from . import phonelink
    out = {}
    ok, words, _who = tailscale_state()
    out['tailscale'] = {'ok': ok, 'words': words}
    if not os.path.exists(SUNSHINE):
        out['sunshine'] = {'ok': False, 'words': _('Not installed.')}
    else:
        run = _service_running('SunshineService')
        out['sunshine'] = {'ok': bool(run), 'words': _('Running.') if run else _('Installed, not running.')}
    has_vigem = _reg_key(r'SYSTEM\CurrentControlSet\Services\ViGEmBus')
    out['gamepad'] = {'ok': has_vigem, 'words': _('Ready.') if has_vigem else
                      _('Missing: your phone\'s pad would not reach the game.')}
    phone = (app.s.get('phoneScreen') or '').strip()
    dev = vdd_device()
    if not dev:
        out['screen'] = {'ok': False, 'words': _('Not installed.')}
    elif phone and not vdd_has(phone):
        out['screen'] = {'ok': False, 'words': _("Installed, without your phone's size (%s).") % phone}
    else:
        out['screen'] = {'ok': True, 'words': screen_words(phone)}
    ok, words = app_state(phone=phone if re.fullmatch(r'\d{3,5}x\d{3,5}', phone) else '')
    out['app'] = {'ok': ok, 'words': words}
    out['login'] = login_state(phonelink.sunshine_login(app.s), out['sunshine']['ok'])
    on = phonelink.on(app.s) and phonelink.running()
    out['link'] = {'ok': on and phonelink.serve_ok(), 'words': phonelink.serve_words() if on else _('Off.')}
    return out


def login_state(kept, sunshine_up, check=None):
    """Sunshine's login kept here, and whether Sunshine still takes it (asked only while it runs) -> {'ok', 'words'}."""
    if not kept:
        return {'ok': False, 'words': _('Not made yet: ACR Daily makes one and keeps it.')}
    if sunshine_up:
        from . import phonelink
        if (check or phonelink.check_sunshine_login)(*kept) == 'wrong':
            return {'ok': False, 'words': _("Sunshine no longer takes the one kept here: ACR Daily makes a new one.")}
    return {'ok': True, 'words': _('Made by ACR Daily, kept on this PC (encrypted).')}


def new_login():
    """A login for Sunshine nobody types: (user, a long random password; letters, digits, - and _ only)."""
    return 'acrdaily', secrets.token_urlsafe(24)


def plan_notes(st):
    """Said before SET UP starts, after what it downloads: Sunshine's login, when ACR Daily makes one."""
    if 'login' not in missing(st):
        return []
    if os.path.exists(SUNSHINE):
        return [_("ACR Daily makes Sunshine's login and keeps it: the phone pairs without Sunshine's page. A login you "
                  "had for that page stops working (SETTINGS › PHONE in ACR Daily's window shows the new one).")]
    return [_("ACR Daily makes Sunshine's login and keeps it: the phone pairs without Sunshine's page.")]


def missing(st):
    return [k for k in STEPS if not (st.get(k) or {}).get('ok')]


NAMES = {'tailscale': _('Tailscale'), 'sunshine': _('Sunshine'), 'gamepad': _('Gamepad driver'),
         'screen': _('Phone-sized screen'), 'app': _('ACR Daily in Sunshine'), 'login': _('Sunshine login'),
         'link': _('Phone link')}
ABOUT = {'tailscale': _('Your phone reaches this PC anywhere.'), 'sunshine': _('Streams the game to the phone.'),
         'gamepad': _("ViGEmBus: your phone's pad in the game."), 'screen': _('Virtual Display Driver.'),
         'app': _('The stream on the phone-sized screen.'), 'login': _('So the phone pairs without Sunshine\'s page.'),
         'link': _('DRIVE and the menus from the phone.')}


# ---------------------------------------------------------------------- downloads
class SetupError(Exception):
    pass


def _get_json(url, opener=urllib.request.urlopen):
    req = urllib.request.Request(url, headers={'User-Agent': USER_AGENT, 'Accept': 'application/vnd.github+json'})
    with opener(req, timeout=20) as r:
        return json.loads(r.read().decode('utf-8'))


def release_asset(key, opener=urllib.request.urlopen):
    """The makers' latest release file for `key` -> {name, url, size, sha256 (GitHub's) or ''}."""
    repo, pattern = REPOS[key]
    rel = _get_json('https://api.github.com/repos/%s/releases/latest' % repo, opener)
    for a in rel.get('assets') or []:
        if re.match(pattern, a.get('name') or ''):
            dig = str(a.get('digest') or '')
            return {'name': a['name'], 'url': a['browser_download_url'], 'size': int(a.get('size') or 0),
                    'sha256': dig[7:] if dig.startswith('sha256:') else '', 'version': rel.get('tag_name') or ''}
    raise SetupError(_('%s: no download for Windows in its latest release.') % NAMES[key])


def tailscale_asset(opener=urllib.request.urlopen):
    """Tailscale's latest MSI (its 'latest' link names the version) -> as release_asset's, no sha256 (its signature)."""
    req = urllib.request.Request(TAILSCALE_MSI, method='HEAD', headers={'User-Agent': USER_AGENT})
    with opener(req, timeout=20) as r:
        url = r.geturl()
        size = int(r.headers.get('Content-Length') or 0)
    return {'name': url.rsplit('/', 1)[-1] or 'tailscale-setup.msi', 'url': url, 'size': size, 'sha256': '', 'version': ''}


def download(asset, folder, progress=None, opener=urllib.request.urlopen):
    """-> the file's path (its SHA-256 checked when GitHub gives one)."""
    os.makedirs(folder, exist_ok=True)
    name = re.sub(r'[^\w.\-]', '_', asset['name'])
    path = os.path.join(folder, name)
    req = urllib.request.Request(asset['url'], headers={'User-Agent': USER_AGENT})
    h = hashlib.sha256()
    got = 0
    with opener(req, timeout=60) as r, open(path + '.part', 'wb') as f:
        total = int(r.headers.get('Content-Length') or asset.get('size') or 0)
        while True:
            chunk = r.read(1 << 16)
            if not chunk:
                break
            f.write(chunk)
            h.update(chunk)
            got += len(chunk)
            if progress:
                progress(got, total)
    if asset.get('sha256') and h.hexdigest().lower() != asset['sha256'].lower():
        os.remove(path + '.part')
        raise SetupError(_('%s: the download is not the file its maker published. Nothing was installed.') % asset['name'])
    os.replace(path + '.part', path)
    return path


def ps_env():
    """The environment for Windows PowerShell, its module path its own: PowerShell 7's folders in it (an app started from
    a pwsh window, or PowerShell 7 installed for the user: in their own environment) and Windows PowerShell loads 7's
    Microsoft.PowerShell.Security, which fails ("could not be loaded", seen on the user's PC 19 Dec 2026)."""
    env = {k: v for k, v in os.environ.items() if k.upper() != 'PSMODULEPATH'}
    root = os.environ.get('SystemRoot') or r'C:\WINDOWS'
    env['PSModulePath'] = ';'.join((os.path.join(PROGRAMS, 'WindowsPowerShell', 'Modules'),
                                    os.path.join(root, 'system32', 'WindowsPowerShell', 'v1.0', 'Modules')))
    return env


def signer(path, run=None):
    """Windows' word on a file's code signature -> (valid, the signer's name); SetupError when it couldn't be asked."""
    ps = ("$ErrorActionPreference = 'Stop'; $s = Get-AuthenticodeSignature -LiteralPath '%s'; "
          "@{ok = ($s.Status -eq 'Valid'); who = [string]$s.SignerCertificate.Subject} | ConvertTo-Json -Compress") % path.replace("'", "''")
    try:
        if run is None:
            r = subprocess.run(['powershell', '-NoProfile', '-NonInteractive', '-Command', ps], capture_output=True,
                               timeout=60, env=ps_env(), creationflags=CREATE_NO_WINDOW if os.name == 'nt' else 0)
            out = (r.stdout or b'').decode('utf-8', 'replace')
            err = (r.stderr or b'').decode('utf-8', 'replace')
        else:
            r = run(['powershell', '-NoProfile', '-NonInteractive', '-Command', ps], timeout=60)
            out, err = r.stdout or '', r.stderr or ''
        d = json.loads(out.strip() or 'null')
    except (OSError, ValueError, subprocess.SubprocessError):
        d, err = None, 'no answer'
    if not isinstance(d, dict):
        line = next((x.strip() for x in (err or '').splitlines() if x.strip()), '') or 'no answer'
        raise SetupError(_("Windows could not check the installer's signature: %s") % line[:160])
    return bool(d.get('ok')), str(d.get('who') or '')


def check_signed(key, path, run=None):
    ok, who = signer(path, run)
    want = SIGNERS.get(key)
    if want and (not ok or want.lower() not in who.lower()):
        raise SetupError(_('%s: the installer is not signed by its maker. Nothing was installed.') % NAMES[key])


def unzip_driver(path, folder):
    """The Virtual Display Driver's zip -> the folder with its .inf (only its own files, no paths out of it)."""
    out = os.path.join(folder, 'vdd')
    os.makedirs(out, exist_ok=True)
    with zipfile.ZipFile(path) as z:
        for m in z.infolist():
            name = m.filename.replace('\\', '/')
            if m.is_dir() or name.startswith('/') or '..' in name.split('/'):
                continue
            base = os.path.basename(name)
            if not re.match(r'^[\w.\-]+$', base):
                continue
            with z.open(m) as src, open(os.path.join(out, base), 'wb') as dst:
                dst.write(src.read())
    if not os.path.exists(os.path.join(out, 'MttVDD.inf')):
        raise SetupError(_('The Virtual Display Driver download has no driver in it.'))
    return out


def vdd_xml(template, phone=''):
    """The virtual screen's settings: the driver's own file, its sizes the phone's first, then the usual phones'."""
    sizes = []
    if re.fullmatch(r'\d{3,5}x\d{3,5}', phone or ''):
        w, h = (int(x) for x in phone.split('x'))
        sizes.append((max(w, h), min(w, h)))
    for s in SIZES:
        if s not in sizes:
            sizes.append(s)
    block = '<resolutions>\n' + ''.join(
        '        <resolution>\n            <width>%d</width>\n            <height>%d</height>\n'
        '            <refresh_rate>60</refresh_rate>\n        </resolution>\n' % s for s in sizes) + '    </resolutions>'
    if '<resolutions>' in template:
        return re.sub(r'<resolutions>.*?</resolutions>', lambda _m: block, template, count=1, flags=re.S)
    return template.replace('</vdd_settings>', '    %s\n</vdd_settings>' % block)


# ---------------------------------------------------------------------- the part that needs the administrator
ELEVATED = r'''param([string]$Params)
$ErrorActionPreference = 'Stop'
# Windows PowerShell's own modules (Get-PnpDevice...), never PowerShell 7's, whatever the environment it was given
$env:PSModulePath = (Join-Path $env:ProgramFiles 'WindowsPowerShell\Modules') + ';' + (Join-Path $PSHOME 'Modules')
$p = Get-Content -LiteralPath $Params -Raw | ConvertFrom-Json
$res = [ordered]@{}
function Save { $res | ConvertTo-Json -Depth 4 | Set-Content -LiteralPath $p.result -Encoding utf8 }
function Step([string]$name, [scriptblock]$do) {
    $res[$name] = 'running'; Save
    try { & $do; $res[$name] = 'ok' } catch { $res[$name] = 'failed: ' + $_.Exception.Message }
    Save
}
function Msi([string]$file) {
    $x = Start-Process msiexec.exe -ArgumentList @('/i', ('"' + $file + '"'), '/qn', '/norestart') -Wait -PassThru
    if ($x.ExitCode -ne 0 -and $x.ExitCode -ne 3010) { throw ('the installer stopped (' + $x.ExitCode + ')') }
}
$conf = Join-Path $env:ProgramFiles 'Sunshine\config'

if ($p.tailscale) { Step 'tailscale' { Msi $p.tailscale } }
if ($p.sunshine) { Step 'sunshine' { Msi $p.sunshine } }
if ($p.gamepad) { Step 'gamepad' {
    # (an Advanced Installer package: /exenoui /qn installs it without its window)
    $x = Start-Process -FilePath $p.gamepad -ArgumentList @('/exenoui', '/qn', '/norestart') -Wait -PassThru
    if ($x.ExitCode -ne 0 -and $x.ExitCode -ne 3010 -and $x.ExitCode -ne 1641) { throw ('the installer stopped (' + $x.ExitCode + ')') }
    if (-not (Get-Service ViGEmBus -ErrorAction SilentlyContinue)) { throw 'the driver is not there after its installer' }
    # (Sunshine looks for it when it starts)
    if ((Get-Service SunshineService -ErrorAction SilentlyContinue).Status -eq 'Running') { Restart-Service SunshineService }
} }
if ($p.vddXml) { Step 'screen' {
    New-Item -ItemType Directory -Force 'C:\VirtualDisplayDriver' | Out-Null
    Set-Content -LiteralPath 'C:\VirtualDisplayDriver\vdd_settings.xml' -Value $p.vddXml -Encoding utf8
    if ($p.vddDir) {
        pnputil /add-driver (Join-Path $p.vddDir 'MttVDD.inf') /install | Out-Null
        $has = Get-PnpDevice -ErrorAction SilentlyContinue | Where-Object { $_.HardwareID -contains 'Root\MttVDD' }
        if (-not $has) {
            Add-Type @"
using System; using System.Runtime.InteropServices;
public static class AcrRootDev {
  [StructLayout(LayoutKind.Sequential)] public struct SP_DEVINFO_DATA { public int cbSize; public Guid ClassGuid; public int DevInst; public IntPtr Reserved; }
  [DllImport("setupapi.dll", SetLastError=true)] static extern IntPtr SetupDiCreateDeviceInfoList(ref Guid g, IntPtr hwnd);
  [DllImport("setupapi.dll", SetLastError=true, CharSet=CharSet.Unicode)] static extern bool SetupDiCreateDeviceInfoW(IntPtr set, string name, ref Guid g, string desc, IntPtr hwnd, int flags, ref SP_DEVINFO_DATA d);
  [DllImport("setupapi.dll", SetLastError=true, CharSet=CharSet.Unicode)] static extern bool SetupDiSetDeviceRegistryPropertyW(IntPtr set, ref SP_DEVINFO_DATA d, int prop, byte[] buf, int size);
  [DllImport("setupapi.dll", SetLastError=true)] static extern bool SetupDiCallClassInstaller(int fn, IntPtr set, ref SP_DEVINFO_DATA d);
  [DllImport("setupapi.dll", SetLastError=true)] static extern bool SetupDiDestroyDeviceInfoList(IntPtr set);
  [DllImport("newdev.dll", SetLastError=true, CharSet=CharSet.Unicode)] static extern bool UpdateDriverForPlugAndPlayDevicesW(IntPtr hwnd, string hwid, string inf, int flags, out bool reboot);
  public static string Make(string inf) {
    Guid g = new Guid("4D36E968-E325-11CE-BFC1-08002BE10318");
    IntPtr set = SetupDiCreateDeviceInfoList(ref g, IntPtr.Zero);
    SP_DEVINFO_DATA d = new SP_DEVINFO_DATA(); d.cbSize = Marshal.SizeOf(d);
    if (!SetupDiCreateDeviceInfoW(set, "Display", ref g, null, IntPtr.Zero, 1, ref d)) return "create failed " + Marshal.GetLastWin32Error();
    byte[] id = System.Text.Encoding.Unicode.GetBytes("Root\\MttVDD\0\0");
    if (!SetupDiSetDeviceRegistryPropertyW(set, ref d, 1, id, id.Length)) return "hwid failed " + Marshal.GetLastWin32Error();
    if (!SetupDiCallClassInstaller(0x19, set, ref d)) return "register failed " + Marshal.GetLastWin32Error();
    SetupDiDestroyDeviceInfoList(set);
    bool reboot;
    if (!UpdateDriverForPlugAndPlayDevicesW(IntPtr.Zero, "Root\\MttVDD", inf, 1, out reboot)) return "driver failed " + Marshal.GetLastWin32Error();
    return "ok";
  }
}
"@
            $made = [AcrRootDev]::Make((Join-Path $p.vddDir 'MttVDD.inf'))
            if (-not $made.StartsWith('ok')) { throw $made }
        }
    } elseif ($p.vddDevice) {
        pnputil /restart-device $p.vddDevice | Out-Null
    }
} }
if ($p.creds) { Step 'login' {
    $c = Get-Content -LiteralPath $p.creds -Raw | ConvertFrom-Json
    Remove-Item -LiteralPath $p.creds -Force
    $u = [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String($c.u))
    $w = [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String($c.p))
    # (the paired devices live in the same file: --creds keeps them; a copy first all the same)
    $state = Join-Path $conf 'sunshine_state.json'
    if (Test-Path $state) { Copy-Item $state ($state + '.acr-daily.bak') -Force }
    $sun = Join-Path $env:ProgramFiles 'Sunshine'
    $x = Start-Process -FilePath (Join-Path $sun 'sunshine.exe') -WorkingDirectory $sun -ArgumentList @('--creds', ('"' + $u + '"'), ('"' + $w + '"')) -Wait -PassThru -WindowStyle Hidden
    if ($x.ExitCode -ne 0) { throw ('sunshine --creds stopped (' + $x.ExitCode + ')') }
    # (it ends with 0 even when it could not write: the file says; seen 19 Dec 2026)
    $now = Get-Content -LiteralPath $state -Raw | ConvertFrom-Json
    if ($now.username -ne $u) { throw 'Sunshine did not take the new login' }
    # (a running Sunshine reads its login when it starts; the app step below restarts it anyway)
    if (-not $p.exe -and (Get-Service SunshineService -ErrorAction SilentlyContinue).Status -eq 'Running') { Restart-Service SunshineService }
} }
if ($p.exe) { Step 'app' {
    New-Item -ItemType Directory -Force $conf | Out-Null
    $appsFile = Join-Path $conf 'apps.json'
    if (Test-Path $appsFile) { Copy-Item $appsFile ($appsFile + '.acr-daily.bak') -Force; $doc = Get-Content -LiteralPath $appsFile -Raw | ConvertFrom-Json }
    else { $doc = [pscustomobject]@{ apps = @(); env = [pscustomobject]@{} } }
    $image = ''
    if ($p.icon -and (Test-Path -LiteralPath $p.icon)) { $image = Join-Path $conf 'acr-daily.png'; Copy-Item -LiteralPath $p.icon $image -Force }
    $dir = Split-Path -Parent $p.exe
    function App([string]$name, [string]$cmd) {
        [pscustomobject][ordered]@{ name = $name; cmd = $cmd; 'working-dir' = $dir; 'image-path' = $image;
                                    'auto-detach' = $true; 'wait-all' = $true; elevated = $false; 'exit-timeout' = 5 }
    }
    # "ACR Daily": the stream; "ACR Daily SS1"...: a daily's DRIVE that comes with it (phonelink.local_drive)
    $mine = @(App 'ACR Daily' ('"' + $p.exe + '" --phone'))
    foreach ($d in @($p.drives)) { if ($d) { $mine += App $d.name ('"' + $p.exe + '" --phone --drive ' + [int]$d.slot) } }
    $names = @($mine | ForEach-Object { $_.name })
    $doc.apps = @($mine) + @($doc.apps | Where-Object { $names -notcontains $_.name })
    $doc | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath $appsFile -Encoding utf8

    # the virtual screen's id: the one sunshine.conf has (the same screen), else as Sunshine lists the screens after a start
    $log = Join-Path $conf 'sunshine.log'
    $id = $p.outputName
    if (-not $id) { $since = Get-Date; Restart-Service SunshineService }
    for ($t = 0; $t -lt 40 -and -not $id; $t++) {
        Start-Sleep 1
        if (-not (Test-Path $log) -or (Get-Item $log).LastWriteTime -lt $since) { continue }
        $text = Get-Content -LiteralPath $log -Raw
        $s = $text.LastIndexOf('Currently available display devices:')
        if ($s -lt 0) { continue }
        $a = $text.IndexOf('[', $s); $depth = 0; $e = -1
        for ($i = $a; $i -lt $text.Length; $i++) {
            if ($text[$i] -eq '[') { $depth++ } elseif ($text[$i] -eq ']') { $depth--; if ($depth -eq 0) { $e = $i; break } }
        }
        if ($e -lt 0) { continue }
        $list = $text.Substring($a, $e - $a + 1) | ConvertFrom-Json
        $v = $list | Where-Object { $_.friendly_name -match 'VDD|Virtual' -or $_.edid.manufacturer_id -eq 'MTT' } | Select-Object -First 1
        if ($v) { $id = $v.device_id }
    }
    if (-not $id) { throw "Sunshine does not list the phone-sized screen" }

    $confFile = Join-Path $conf 'sunshine.conf'
    $want = [ordered]@{ output_name = $id; dd_configuration_option = 'ensure_only_display'; dd_resolution_option = 'auto';
                        dd_refresh_rate_option = 'auto' }
    # (the phone's own size, whatever size its Moonlight asks for: one the virtual screen has)
    if ($p.phone) { $want['dd_resolution_option'] = 'manual'; $want['dd_manual_resolution'] = $p.phone }
    $lines = @()
    if (Test-Path $confFile) { Copy-Item $confFile ($confFile + '.acr-daily.bak') -Force; $lines = @(Get-Content -LiteralPath $confFile) }
    $out = @()
    foreach ($l in $lines) {
        $k = ($l -split '=', 2)[0].Trim()
        if ($want.Contains($k)) { continue }
        if ($k -eq 'gamepad' -and ($l -split '=', 2)[1].Trim() -eq 'xone') { $out += 'gamepad = x360'; continue }
        $out += $l
    }
    foreach ($k in $want.Keys) { $out += ($k + ' = ' + $want[$k]) }
    Set-Content -LiteralPath $confFile -Value $out -Encoding ascii
    Restart-Service SunshineService
} }
$res['done'] = 'ok'; Save
'''


def run_elevated(script, params, wait_s=ELEVATED_WAIT_S):
    """The script as the administrator (Windows asks once). -> True when it ran to its end; False when the permission
    was refused (nothing done)."""
    if os.name != 'nt':
        raise SetupError('Windows only')

    class SEI(ctypes.Structure):
        _fields_ = [('cbSize', ctypes.c_uint32), ('fMask', ctypes.c_ulong), ('hwnd', ctypes.c_void_p),
                    ('lpVerb', ctypes.c_wchar_p), ('lpFile', ctypes.c_wchar_p), ('lpParameters', ctypes.c_wchar_p),
                    ('lpDirectory', ctypes.c_wchar_p), ('nShow', ctypes.c_int), ('hInstApp', ctypes.c_void_p),
                    ('lpIDList', ctypes.c_void_p), ('lpClass', ctypes.c_wchar_p), ('hkeyClass', ctypes.c_void_p),
                    ('dwHotKey', ctypes.c_uint32), ('hIcon', ctypes.c_void_p), ('hProcess', ctypes.c_void_p)]
    sei = SEI()
    sei.cbSize = ctypes.sizeof(SEI)
    sei.fMask = 0x00000040                       # SEE_MASK_NOCLOSEPROCESS
    sei.lpVerb = 'runas'
    sei.lpFile = 'powershell.exe'
    sei.lpParameters = '-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File "%s" -Params "%s"' % (script, params)
    sei.nShow = 0
    shell32 = ctypes.WinDLL('shell32', use_last_error=True)
    kernel32 = ctypes.WinDLL('kernel32', use_last_error=True)
    shell32.ShellExecuteExW.argtypes = (ctypes.POINTER(SEI),)
    if not shell32.ShellExecuteExW(ctypes.byref(sei)):
        if ctypes.get_last_error() == 1223:      # ERROR_CANCELLED: "No" to Windows' question
            return False
        raise SetupError(_("Windows could not start the set-up (%d).") % ctypes.get_last_error())
    kernel32.WaitForSingleObject.argtypes = (ctypes.c_void_p, ctypes.c_uint32)
    kernel32.WaitForSingleObject(sei.hProcess, int(wait_s * 1000))
    kernel32.CloseHandle.argtypes = (ctypes.c_void_p,)
    kernel32.CloseHandle(sei.hProcess)
    return True


# ---------------------------------------------------------------------- the set-up
class Setup:
    """What is missing, set up (a thread). words: where it is now; frac: a download's share done (or None); over:
    finished (result: {step: 'ok' | 'failed: ...' | 'skipped'}), error: why it stopped (words)."""

    def __init__(self, app, st, make_login=new_login):
        self.app = app
        self.st = st
        self.make_login = make_login
        self.words, self.frac = _('Getting ready…'), None
        self.over, self.error = False, ''
        self.result = {}
        self.dir = os.path.join(settings.DIR, SETUP_DIR)

    def start(self):
        threading.Thread(target=self._go, daemon=True).start()
        return self

    def _say(self, words, frac=None):
        self.words, self.frac = words, frac

    def _go(self):
        try:
            self._steps()
        except SetupError as e:
            self.error = str(e)
        except Exception as e:                   # noqa: BLE001  (said, never the app's end)
            self.error = _('The set-up stopped: %s') % e
        finally:
            self.over = True

    def _steps(self):
        need = missing(self.st)
        params = {'result': os.path.join(self.dir, 'result.json')}
        os.makedirs(self.dir, exist_ok=True)
        try:
            os.remove(params['result'])
        except OSError:
            pass
        phone = (self.app.s.get('phoneScreen') or '').strip()
        # 1. the downloads, each checked before anything runs
        for key in ('tailscale', 'sunshine', 'gamepad', 'screen'):
            if key not in need:
                continue
            if key == 'tailscale' and os.path.exists(TAILSCALE):
                continue                         # (installed, only not signed in: its sign-in below)
            if key == 'sunshine' and os.path.exists(SUNSHINE):
                continue                         # (installed, not running: the app step restarts its service)
            if key == 'screen' and vdd_device():
                params['vddDevice'] = vdd_device()
                params['vddXml'] = vdd_xml(self._vdd_template(), phone)
                continue
            self._say(_('Looking for %s…') % NAMES[key])
            asset = tailscale_asset() if key == 'tailscale' else release_asset(key)
            mb = asset['size'] / 1e6

            def prog(got, total, key=key, mb=mb):
                self._say(_('Downloading %s (%.0f MB)…') % (NAMES[key], mb), got / total if total else None)
            path = download(asset, self.dir, prog)
            self._say(_('Checking %s…') % NAMES[key])
            if key in SIGNERS:
                check_signed(key, path)
            if key == 'screen':
                params['vddDir'] = unzip_driver(path, self.dir)
                params['vddXml'] = vdd_xml(self._vdd_template(params['vddDir']), phone)
            else:
                params[key] = path
        # 2. Sunshine's login (a new Sunshine, none kept here, or one Sunshine no longer takes): ACR Daily makes it
        from . import phonelink
        if 'login' in need:
            user, password = self.make_login()
            creds = os.path.join(self.dir, 'creds.json')
            with open(creds, 'w', encoding='utf-8') as f:
                json.dump({'u': base64.b64encode(user.encode()).decode(), 'p': base64.b64encode(password.encode()).decode()}, f)
            params['creds'] = creds
            self._pending_login = (user, password)
        # 3. Sunshine's "ACR Daily" app and its screen (whenever something changed there, or it isn't right)
        exe = exe_path()
        if exe and ('app' in need or any(k in params for k in ('sunshine', 'vddDir'))):
            params['exe'] = exe
            icon = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'icon-256.png')
            params['icon'] = icon if os.path.exists(icon) else ''
            params['drives'] = [{'slot': slot, 'name': name} for slot, name in DRIVE_APPS]
            if re.fullmatch(r'\d{3,5}x\d{3,5}', phone):
                params['phone'] = phone
            if not any(k in params for k in ('sunshine', 'vddDir')):    # (the same screen: its id as Sunshine has it)
                params['outputName'] = read_conf(os.path.join(SUNSHINE_CONF, 'sunshine.conf')).get('output_name') or ''
        # 4. all that needs the administrator, at once
        if any(k in params for k in ('tailscale', 'sunshine', 'gamepad', 'vddXml', 'creds', 'exe')):
            script = os.path.join(self.dir, 'phone-setup.ps1')
            with open(script, 'w', encoding='utf-8-sig') as f:
                f.write(ELEVATED)
            pfile = os.path.join(self.dir, 'params.json')
            with open(pfile, 'w', encoding='utf-8') as f:
                json.dump(params, f)
            self._say(_('Windows asks for permission on this PC: press Yes.'))
            try:
                ran = run_elevated(script, pfile)
            finally:
                try:
                    os.remove(params.get('creds') or '')
                except OSError:
                    pass
            if not ran:
                raise SetupError(_("Windows' permission was refused: nothing was changed."))
            try:
                with open(params['result'], encoding='utf-8-sig') as f:
                    self.result = json.load(f)
            except (OSError, ValueError):
                self.result = {}
            if getattr(self, '_pending_login', None) and self.result.get('login') == 'ok':
                phonelink.set_sunshine_login(self.app.s, *self._pending_login)
                self.app.root.after(0, self.app.save_settings)
        # 5. Tailscale: signed in (its page in the browser: the same account as on the phone)
        if not tailscale_state()[0] and os.path.exists(TAILSCALE):
            self._say(_('Sign in to Tailscale in your browser, with the same account as on your phone…'))
            tailscale_login()
            for _i in range(300):
                if tailscale_state()[0]:
                    break
                time.sleep(1)
        # 6. the phone link on
        if not phonelink.on(self.app.s):
            self.app.s['phoneLink'] = True
            self.app.root.after(0, self.app.save_settings)
        self.app.root.after(0, lambda: phonelink.start(self.app))
        failed = [NAMES.get(k, k) for k, v in self.result.items() if str(v).startswith('failed')]
        self._say(_('Done.') if not failed else _('Done, but not: %s.') % ', '.join(failed))

    def _vdd_template(self, folder=None):
        for p in ((os.path.join(folder, 'vdd_settings.xml') if folder else ''), r'C:\VirtualDisplayDriver\vdd_settings.xml'):
            if p and os.path.exists(p):
                try:
                    with open(p, encoding='utf-8-sig') as f:
                        return f.read()
                except OSError:
                    pass
        return "<?xml version='1.0' encoding='utf-8'?>\n<vdd_settings>\n    <monitors>\n        <count>1</count>\n    </monitors>\n</vdd_settings>\n"


def tailscale_login(exe=TAILSCALE, popen=subprocess.Popen, opener=None):
    """Tailscale's sign-in: its tray app started, and `tailscale up`'s sign-in page opened in the browser (the first
    https://login.tailscale.com/... line it prints; it then waits for the player and ends on its own)."""
    if os.path.exists(TAILSCALE_GUI):
        try:
            popen([TAILSCALE_GUI], creationflags=CREATE_NO_WINDOW if os.name == 'nt' else 0)
        except OSError:
            pass
    try:
        p = popen([exe, 'up'], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                  creationflags=CREATE_NO_WINDOW if os.name == 'nt' else 0)
    except OSError:
        return False

    def read():
        for line in p.stdout:
            m = re.search(r'https://login\.tailscale\.com/\S+', line)
            if m:
                (opener or _open_page)(m.group(0))
                return
    threading.Thread(target=read, daemon=True).start()
    return True


def _open_page(url):
    import webbrowser
    webbrowser.open(url)


# ---------------------------------------------------------------------- shared by SETTINGS (the window's, the game's)
_last = {'at': 0.0, 'state': None, 'busy': False}
_job = {'setup': None}


def cached():
    """The last state(app) seen (None: not yet), for the pages (they never wait for tailscale.exe)."""
    return _last['state']


def refresh(app, then=None):
    """state(app) again, in a thread; then() on the Tk thread after."""
    if _last['busy']:
        return
    _last['busy'] = True

    def go():
        try:
            _last['state'] = state(app)
            _last['at'] = time.time()
        except Exception:                        # noqa: BLE001
            pass
        finally:
            _last['busy'] = False
        if then is not None:
            app.root.after(0, then)
    threading.Thread(target=go, daemon=True).start()


def running():
    """The set-up under way (a Setup), or None."""
    s = _job['setup']
    return s if s is not None and not s.over else None


def last_setup():
    return _job['setup']


def start(app, done=None):
    """SET UP: what is missing, from the state last seen. done() on the Tk thread once it is over."""
    if running() is not None:
        return running()
    st = cached() or state(app)
    s = _job['setup'] = Setup(app, st).start()

    def watch():
        if not s.over:
            app.root.after(500, watch)
            return
        refresh(app, done)
    app.root.after(500, watch)
    return s


def plan_words(st):
    """What SET UP will do, said before it starts (the downloads by name and maker)."""
    need = missing(st)
    out = []
    if 'tailscale' in need and not os.path.exists(TAILSCALE):
        out.append(_('Tailscale (Tailscale Inc., about 30 MB)'))
    if 'sunshine' in need and not os.path.exists(SUNSHINE):
        out.append(_('Sunshine (LizardByte, about 32 MB, from GitHub)'))
    if 'gamepad' in need:
        out.append(_('ViGEmBus gamepad driver (Nefarius, 6 MB, from GitHub)'))
    if 'screen' in need and not vdd_device():
        out.append(_('Virtual Display Driver (VirtualDrivers, under 1 MB, from GitHub)'))
    return out
