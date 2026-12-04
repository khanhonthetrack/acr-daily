"""ACR Daily Server: a community server for the events that pick it (server/src/relays.js, acrdaily.com/servers).

The live relay (relay.py, in this folder) in a small window: paste the SERVER CODE the /servers page gives, pick the
port, START. It shows whether ACR Daily hears from it (the heartbeat), the drivers connected and on which stage, how
many reached it since it started. The code and port are kept in %APPDATA%/ACR Daily Server/server.json (on Linux
~/.config/acr-daily-server/server.json) and it starts by itself the next time.

    python acrserver.py                                  the window
    python acrserver.py --nogui [--server-code CODE] [--port 8765]   no window (a server without a screen); the code
                                                         saved by the window is used when none is given

Built as ACR-Daily-Server.exe by .github/workflows/release.yml (client/build_server.bat). The relay's own protocol
and options: relay.py; on Linux or a Raspberry Pi run relay.py itself (live/README.md).
"""
import argparse
import asyncio
import json
import os
import socket
import sys
import threading
import time
import webbrowser

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import relay  # noqa: E402

TITLE = 'ACR Daily Server'
DEFAULT_PORT = 8765
SERVERS_PAGE = relay.SITE + '/servers'


def config_path():
    base = os.environ.get('APPDATA')
    folder = os.path.join(base, 'ACR Daily Server') if base else os.path.join(os.path.expanduser('~'), '.config', 'acr-daily-server')
    return os.path.join(folder, 'server.json')


def load_config(path=None):
    try:
        with open(path or config_path(), encoding='utf-8') as f:
            c = json.load(f)
        return c if isinstance(c, dict) else {}
    except (OSError, ValueError):
        return {}


def save_config(cfg, path=None):
    path = path or config_path()
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(cfg, f, indent=1)
    os.replace(tmp, path)


def local_ip():
    """This PC's address on its own network (the one to forward the port to), or '' if there is none."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(('192.0.2.1', 9))          # (no packet is sent: it only picks the way out)
        return s.getsockname()[0]
    except OSError:
        return ''
    finally:
        s.close()


def good_port(v):
    try:
        p = int(str(v).strip())
    except ValueError:
        return None
    return p if 1024 <= p <= 65535 else None


class Runner:
    """The relay on its own thread and event loop: start(code, port), stop(), snapshot(); state 'stopped' | 'starting'
    | 'running' | 'error' (error: why)."""

    def __init__(self, site=relay.SITE):
        self.site = site
        self.state, self.error = 'stopped', ''
        self.relay = self.loop = self.thread = None
        self.relay_id = None
        self.port = None
        self.started_at = None

    def start(self, code, port):
        if self.state in ('starting', 'running'):
            return
        relay_id, key = relay.parse_server_code(code)      # (ValueError: the window says so)
        self.relay_id, self.port = relay_id, port
        self.state, self.error = 'starting', ''

        def on_start(r, loop):
            self.relay, self.loop = r, loop
            self.state, self.started_at = 'running', time.time()

        def run():
            try:
                asyncio.run(relay.main('0.0.0.0', port, key, relay_id=relay_id, site=self.site, on_start=on_start))
                if self.state != 'error':
                    self.state = 'stopped'
            except OSError as e:                         # (the port taken by something else, no right to it)
                self.state, self.error = 'error', ('port %d is in use or not allowed: %s' % (port, e.strerror or e))
            except Exception as e:                       # pragma: no cover (shown, never a crash)
                self.state, self.error = 'error', str(e)
            finally:
                self.relay = self.loop = None

        self.thread = threading.Thread(target=run, name='relay', daemon=True)
        self.thread.start()

    def stop(self, wait=5.0):
        r, loop = self.relay, self.loop
        if r is not None and loop is not None:
            try:
                loop.call_soon_threadsafe(r.drain_done.set)
            except RuntimeError:
                pass
        if self.thread is not None:
            self.thread.join(wait)
        self.state = 'stopped' if self.state != 'error' else self.state

    def snapshot(self):
        r = self.relay
        return r.snapshot() if r is not None else None


def ago(t):
    if not t:
        return 'not yet'
    s = int(time.time() - t)
    return 'just now' if s < 5 else '%d s ago' % s if s < 120 else '%d min ago' % (s // 60)


class Window:
    def __init__(self, cfg, runner):
        import tkinter as tk
        from tkinter import ttk
        self.tk, self.cfg, self.runner = tk, cfg, runner
        self.root = tk.Tk()
        self.root.title(TITLE)
        self.root.geometry('640x520')
        self.root.minsize(520, 420)
        pad = dict(padx=12, pady=4)
        tk.Label(self.root, text=TITLE, font=('Segoe UI', 16, 'bold')).pack(anchor='w', padx=12, pady=(12, 0))
        tk.Label(self.root, text='The ghost cars, WATCH and crew voice of the events that pick this server.',
                 fg='#555').pack(anchor='w', **pad)
        f = tk.Frame(self.root)
        f.pack(fill='x', **pad)
        tk.Label(f, text='Server code').grid(row=0, column=0, sticky='w')
        self.code = tk.Entry(f, show='•', width=52)
        self.code.insert(0, cfg.get('code', ''))
        self.code.grid(row=0, column=1, sticky='we', padx=6)
        self.shown = tk.BooleanVar(value=False)
        tk.Checkbutton(f, text='show', variable=self.shown,
                       command=lambda: self.code.config(show='' if self.shown.get() else '•')).grid(row=0, column=2)
        tk.Label(f, text='Port (TCP)').grid(row=1, column=0, sticky='w', pady=(6, 0))
        self.port = tk.Entry(f, width=8)
        self.port.insert(0, str(cfg.get('port', DEFAULT_PORT)))
        self.port.grid(row=1, column=1, sticky='w', padx=6, pady=(6, 0))
        f.columnconfigure(1, weight=1)
        b = tk.Frame(self.root)
        b.pack(fill='x', **pad)
        self.go = tk.Button(b, text='START', width=12, command=self.toggle)
        self.go.pack(side='left')
        self.auto = tk.BooleanVar(value=cfg.get('autostart', True))
        tk.Checkbutton(b, text='Start the server when this app opens', variable=self.auto, command=self.keep).pack(side='left', padx=10)
        tk.Button(b, text='acrdaily.com/servers', command=lambda: webbrowser.open(SERVERS_PAGE)).pack(side='right')
        self.status = tk.Label(self.root, text='', justify='left', anchor='w', font=('Segoe UI', 10))
        self.status.pack(fill='x', **pad)
        self.hint = tk.Label(self.root, text='', justify='left', anchor='w', fg='#555', wraplength=600)
        self.hint.pack(fill='x', **pad)
        cols = ('name', 'stage', 'room')
        self.table = ttk.Treeview(self.root, columns=cols, show='headings', height=8)
        for c, w in zip(cols, (180, 260, 140)):
            self.table.heading(c, text=c.title())
            self.table.column(c, width=w, anchor='w')
        self.table.pack(fill='both', expand=True, padx=12, pady=(4, 12))
        self.root.protocol('WM_DELETE_WINDOW', self.close)
        if self.auto.get() and cfg.get('code'):
            self.root.after(300, self.toggle)
        self.tick()

    def keep(self):
        self.cfg.update(code=self.code.get().strip(), port=good_port(self.port.get()) or DEFAULT_PORT, autostart=bool(self.auto.get()))
        try:
            save_config(self.cfg)
        except OSError:
            pass

    def toggle(self):
        from tkinter import messagebox
        if self.runner.state in ('starting', 'running'):
            self.runner.stop()
            return
        port = good_port(self.port.get())
        if port is None:
            messagebox.showerror(TITLE, 'The port: a number from 1024 to 65535 (8765 if you are not sure).')
            return
        try:
            self.runner.start(self.code.get(), port)
        except ValueError as e:
            messagebox.showerror(TITLE, str(e))
            return
        self.keep()

    def tick(self):
        r = self.runner
        snap = r.snapshot()
        self.go.config(text='STOP' if r.state in ('starting', 'running') else 'START')
        if r.state == 'running' and snap is not None:
            hb = snap['heartbeat']
            heard = ('ACR Daily hears from it (%s)' % ago(hb['at'])) if hb['ok'] else \
                ('ACR Daily does not hear from it yet' if hb['ok'] is None else 'ACR Daily does not hear from it: %s' % hb['msg'])
            self.status.config(text='Server %s running on port %d · %s\nDrivers now: %d · stages: %d · drivers reached it since it started: %d'
                               % (r.relay_id, r.port, heard, len(snap['drivers']), snap['stages'], snap['reached']),
                               fg='#1a7f37' if hb['ok'] else '#9a6700')
            ip = local_ip()
            self.hint.config(text=('Other drivers reach it at the address registered on acrdaily.com/servers. At home: forward '
                                   'TCP port %d on your router to this PC%s, and let Windows Firewall allow it. Nobody yet? '
                                   'Check the forward, or that the registered address is your public one.')
                             % (r.port, ' (%s)' % ip if ip else '') if not snap['reached'] else
                             'Drivers reach it. Keep this window open while your events run.')
            rows = [(d['name'], d['track'] or '(menus)', d['room'] or '') for d in snap['drivers']]
        else:
            self.status.config(text={'stopped': 'Stopped.', 'starting': 'Starting…', 'error': 'Not running: %s' % r.error}.get(r.state, r.state),
                               fg='#b42318' if r.state == 'error' else '#333')
            self.hint.config(text='Paste the SERVER CODE from acrdaily.com/servers (Host a server) and press START.'
                             if not self.code.get().strip() else '')
            rows = []
        self.table.delete(*self.table.get_children())
        for row in rows:
            self.table.insert('', 'end', values=row)
        self.root.after(1000, self.tick)

    def close(self):
        self.keep()
        self.runner.stop(wait=2.0)
        self.root.destroy()

    def run(self):
        self.root.mainloop()


def main(argv=None):
    ap = argparse.ArgumentParser(prog='ACR-Daily-Server')
    ap.add_argument('--nogui', action='store_true', help='no window: run the relay here (Ctrl+C stops it)')
    ap.add_argument('--server-code', default=os.environ.get('RELAY_SERVER_CODE', ''))
    ap.add_argument('--port', type=int, default=None)
    ap.add_argument('--site', default=os.environ.get('RELAY_SITE', relay.SITE))
    a = ap.parse_args(argv)
    cfg = load_config()
    runner = Runner(site=a.site)
    if a.nogui:
        code = a.server_code or cfg.get('code', '')
        port = a.port or good_port(cfg.get('port')) or DEFAULT_PORT
        try:
            relay_id, key = relay.parse_server_code(code)
        except ValueError as e:
            raise SystemExit(str(e))
        asyncio.run(relay.main('0.0.0.0', port, key, relay_id=relay_id, site=a.site))
        return
    if a.server_code:
        cfg['code'] = a.server_code
    if a.port:
        cfg['port'] = a.port
    Window(cfg, runner).run()


if __name__ == '__main__':
    main()
