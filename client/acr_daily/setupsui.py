"""SETUPS, a tab of the app's DOWNLOADS (the user, 17 Dec 2026: "move setups to the outside app"; before: COMMUNITY › SETUPS
in the game, 29 Nov 2026; setups.py says what a setup is). Car setups the drivers share, for a car and a stage: the list for
the car and stage picked (the stage's own and the any-stage ones), the one picked opened (its notes) with LOAD ON MY CAR
(DRIVE puts it on the car: on this stage, or on any), SAVE FILE (to send to someone), COPY LINK, EDIT IN ACR LAUNCHER (when it is on the PC), its stars (stars.py); over the list SHARE
MY SETUP (the setup at one of the last finish lines, a name, notes, public or private), OPEN A CODE (a private one) and
MY FILES (the .acrsetup files in the folder, a friend's to open). The first part says and does (tk-free), SetupsPane draws."""
import os
import re
import threading
import time
import tkinter as tk

from . import acrlauncher, gear, opener, setups
from .i18n import _, n_
from .ingamekit import stage_name
from .stars import Stars

TAB = 'setups'
REFRESH_S = 30.0                          # the list asked for again at most this often (or on a change of filter)
SURFACE_OF = {'wales': 'Gravel', 'weles': 'Gravel', 'greece': 'Gravel', 'alsace': 'Tarmac', 'monte': 'Tarmac', 'london': 'Tarmac',
              'sweden': 'Snow', 'portugal': 'Gravel', 'livigno': 'Snow', 'finland': 'Gravel',
              # (Fafe, Ouninpohja and Laukaa: the game's names of their places, and their stage ids)
              'world: portugal': 'Gravel', 'world: finland': 'Gravel', 'rsfafe': 'Gravel', 'rsouninpohja': 'Gravel',
              'rsglaukaa': 'Gravel',
              # (Albert Palahí's Tossa and Semetín)
              'costa brava': 'Tarmac', 'wrcgtossa': 'Tarmac', 'barum czech rally': 'Tarmac', 'semetin': 'Tarmac',
              # (generaljudas' Contour stages: their one place, and their stage ids)
              'contour stages': 'Gravel', 'contourlidar': 'Gravel', 'acrxspt': 'Gravel',   # (Lousã, PEC de Fafe)
              'giraglia 2006': 'Tarmac', 'acrmggiraglia': 'Tarmac', 'polska': 'Tarmac', 'acrxspldobka': 'Tarmac',
              # (Marcin Steblej's: the longer name first)
              'goworów gravel': 'Gravel', 'acrxslf27': 'Gravel', 'goworów snow': 'Snow', 'acrxssx31': 'Snow',
              'goworów': 'Tarmac', 'spalona 1983': 'Tarmac', 'spalona': 'Gravel', 'acrxsvt99': 'Tarmac', 'acrxsvp53': 'Gravel',
              'acrxsyf39': 'Tarmac', 'rp24 szuter': 'Gravel', 'acrxslb00': 'Gravel',     # (SKNN's, and its version 5)
              'rally poland 24': 'Gravel', 'acrxsol01': 'Gravel',
              # (Rallye du Touquet: Neyte's stages, old and new, and Seby31's Créquy)
              'rallye du touquet': 'Tarmac', 'frencqwidehem': 'Tarmac', 'camierslongvilliers': 'Tarmac', 'bernieullesrollez': 'Tarmac',
              'verlincthunhalinghen': 'Tarmac', 'verchocqergny': 'Tarmac', 'lebiezcrequy': 'Tarmac', 'crequy': 'Tarmac'}


def _mem(ig):
    return ig.mem(TAB).setdefault('setups', {'car': None, 'stage': None, 'sort': 'top', 'list': None, 'at': -1e9, 'key': None,
                                   'pick': None, 'detail': {}, 'msg': '', 'mode': 'list', 'form': {}, 'files': None})


# ---------------------------------------------------------------------- what the filters offer
# The server's catalog (its cars' and stages' names, as the event builder has them), asked for once in a thread
_NAMES = {'cars': {}, 'stages': {}, 'asked': False}


def _names(a):
    if not _NAMES['asked'] and getattr(a, 'api', None) is not None and a.api.configured:
        _NAMES['asked'] = True

        def go():
            try:
                cat = a.api.catalog() or {}
                cars = {c['id']: c['name'] for c in cat.get('cars') or () if c.get('id') and c.get('name')}
                stages = {s['stageId']: '%s · %s' % (r.get('name') or '', s.get('name') or s['stageId'])
                          for r in cat.get('rallies') or () for s in r.get('stages') or () if s.get('stageId')}
            except Exception:
                _NAMES['asked'] = False            # (asked again the next time the page is drawn)
                return
            _NAMES['cars'], _NAMES['stages'] = cars, stages
        threading.Thread(target=go, daemon=True).start()
    return _NAMES


def car_name(a, car_id):
    """A car's name: as a daily or a time trial names it, else the catalog's, else its id in words (HyundaiI20NRally2
    -> Hyundai I20 N Rally2)."""
    for x in list((a.dailies or {}).values()) + list((getattr(a, 'tt', None) or {}).values()):
        ch = x.get('ch') or {}
        if ch.get('carId') == car_id and ch.get('car'):
            return ch['car']
    known = _names(a)['cars'].get(car_id)
    return known or re.sub(r'(?<=[a-z0-9])(?=[A-Z])', ' ', car_id or '?')


def stage_options(a):
    """[(stage id or None, its name)]: any stage, then today's dailies' and the week's time trials' stages."""
    out, seen = [(None, _('Any stage'))], set()
    for x in list((a.dailies or {}).values()) + list((getattr(a, 'tt', None) or {}).values()):
        ch = x.get('ch') or {}
        sid = ch.get('stageId')
        if sid and sid not in seen:
            seen.add(sid)
            out.append((sid, stage_name(ch)))
    return out


def stage_label(a, stage_id):
    """A stage's name: as today's events name it, else its id in words (GreeceS4LoutrakiFullForward -> Greece ·
    Loutraki · Full · Forward); None: any stage."""
    if not stage_id:
        return _('Any stage')
    named = dict(stage_options(a)).get(stage_id) or _names(a)['stages'].get(stage_id)
    if named:
        return named
    words = re.sub(r'(?<=[a-z0-9])(?=[A-Z])', ' ', re.sub(r'S\d+', ' ', stage_id)).split()
    return ' · '.join(words) or stage_id


def car_options(a):
    """The game's cars, the dailies' first."""
    first = [((x.get('ch') or {}).get('carId')) for x in (a.dailies or {}).values()]
    return list(dict.fromkeys([c for c in first if c] + sorted(gear.GAME_CARS)))


def surface_of(stage_id):
    low = (stage_id or '').lower()
    return next((v for k, v in SURFACE_OF.items() if low.startswith(k)), None)


def _filters(ig):
    a, s = ig.app, _mem(ig)
    cars = car_options(a)
    cars += [c for c in dict.fromkeys(d['car'] for d in s.get('opened') or ()) if c not in cars]   # (a code's car)
    if s['car'] not in cars:
        s['car'] = cars[0] if cars else None
    stages = stage_options(a)
    if s['stage'] not in [k for k, _n in stages]:
        s['stage'] = None
    return cars, stages


# ---------------------------------------------------------------------- data
def refresh(ig, force=False):
    a, s = ig.app, _mem(ig)
    key = (s['car'], s['stage'], s['sort'])
    if not force and key == s['key'] and time.monotonic() - s['at'] < REFRESH_S:
        return
    if not a.api.configured or s.get('busy'):
        return
    s['busy'], s['key'], s['at'] = True, key, time.monotonic()

    def go():
        try:
            got, msg = a.api.setups(car=key[0], track=key[1], surface=surface_of(key[1]), sort=key[2]), ''
        except Exception as e:
            got, msg = None, str(e)
        s['busy'] = False
        if (s['car'], s['stage'], s['sort']) != key:
            return
        if got is not None:                      # (setups opened by their code stay listed for their car: private ones)
            have = {x['code'] for x in got}
            got = [d for d in s.get('opened') or () if d['car'] == key[0] and d['code'] not in have] + got
        s['list'] = got
        if msg:                                  # (a message of its own only: not over what a click just said)
            s['msg'] = msg
        if got and s['pick'] not in [x['code'] for x in got]:
            s['pick'] = got[0]['code']
    threading.Thread(target=go, daemon=True).start()


def _detail(ig, code):
    """One setup with its settings (fetched once, in a thread) -> it, or None while it comes."""
    a, s = ig.app, _mem(ig)
    d = s['detail'].get(code)
    if d is None and code not in s.setdefault('asking', set()):
        s['asking'].add(code)

        def go():
            try:
                s['detail'][code] = a.api.setup(code)
            except Exception as e:
                s['detail'][code] = False        # (not asked again every frame: a click asks again)
                s['msg'] = str(e)
            s['asking'].discard(code)
        threading.Thread(target=go, daemon=True).start()
    return d if isinstance(d, dict) else None


# ---------------------------------------------------------------------- what is clicked, typed
def click(ig, action, arg):
    a, s = ig.app, _mem(ig)
    s['msg'] = ''
    cars, stages = _filters(ig)
    if action in ('setcar', 'setstage'):
        opts = cars if action == 'setcar' else [k for k, _n in stages]
        key = 'car' if action == 'setcar' else 'stage'
        if arg == 'open':                        # (the name: its list opened, or closed again)
            s['open'] = None if s.get('open') == action else action
            return
        s['open'] = None
        i = opts.index(s[key]) if s[key] in opts else 0
        if arg and arg.startswith('p') and arg[1:].isdigit():
            if int(arg[1:]) >= len(opts):
                return
            s[key] = opts[int(arg[1:])]
        else:
            s[key] = opts[(i + (1 if arg == '1' else -1)) % len(opts)] if opts else None
        s['list'], s['pick'] = None, None
        refresh(ig, force=True)
    elif action == 'setsort':
        s['sort'] = 'new' if arg == 'new' else 'top'
        s['list'] = None
        refresh(ig, force=True)
    elif action == 'setmode':
        s['mode'] = arg if arg in ('list', 'share', 'code', 'files') else 'list'
        if s['mode'] == 'files':
            s['files'] = None
        if s['mode'] == 'share':
            s['form'] = {'public': True}
    elif action == 'setpick':
        s['pick'] = arg
    elif action in ('setuse', 'setunuse', 'setfile', 'setedit', 'setcopy', 'setdel'):
        _on_setup(ig, action, arg)
    elif action == 'setlast':                    # (a finish's setup: its car and stage come with it)
        try:
            x = setups.recent()[int(arg)]
        except (IndexError, ValueError, TypeError):
            return
        s['form'].update(setup=x['setup'], car=x['car'], stage=x.get('stage'), stage0=x.get('stage'))
    elif action == 'setwhere':
        s['form']['stage'] = s['form'].get('stage0') if arg == 'stage' else None
    elif action == 'setpub':
        s['form']['public'] = arg == '1'
    elif action in ('setsend', 'setsave'):
        _share(ig, action == 'setsave')
    elif action == 'setopen':
        _open_code(ig, (s.get('code') or '').strip().lower())
    elif action == 'setfolder':
        os.makedirs(setups.DIR, exist_ok=True)
        opener.start(setups.DIR)          # noqa (Windows: the folder in Explorer, in front)
    elif action == 'setfileuse':
        try:
            _p, x = s['files'][int(arg)]
            setups.pick(x, x.get('track'))
            s['msg'] = _('%s: DRIVE puts it on the %s.') % (x['title'], car_name(a, x['car']))
        except (IndexError, ValueError, TypeError, setups.SetupError) as e:
            s['msg'] = str(e)


def text(ig, field, words):
    s = _mem(ig)
    if field == 'settitle':
        s['form']['title'] = words
    elif field == 'setnotes':
        s['form']['notes'] = words
    elif field == 'setcode':
        s['code'] = words


def _on_setup(ig, action, code):
    a, s = ig.app, _mem(ig)
    x = next((y for y in s['list'] or () if y['code'] == code), None) or s['detail'].get(code)
    if not x:
        return
    if action == 'setcopy':
        try:
            a.root.clipboard_clear()
            a.root.clipboard_append('%s/setups/%s' % (a.api.site, code))
            s['msg'] = _('Link copied.')
        except Exception:
            pass
        return
    if action == 'setunuse':                     # (the pick that shows, the stage's or the any-stage one)
        got = setups.picked(x['car'], x.get('track') or s['stage'])
        if got and got.get('code') == code:
            setups.unpick(x['car'], got.get('stage'))
        s['msg'] = _('Setup removed. DRIVE uses your own setup.')
        return

    def go():
        try:
            if action == 'setdel':
                a.api.setup_delete(code)
                s['list'] = [y for y in s['list'] or () if y['code'] != code]
                s['msg'] = _('Deleted.')
                return
            d = s['detail'].get(code) or a.api.setup(code)
            s['detail'][code] = d
            full = dict(x, setup=d['data'], author=(d.get('author') or {}).get('name'))
            if action == 'setuse':
                setups.pick(full, x.get('track'))    # (a stage's setup: on its stage; else on any)
                s['msg'] = _('%s: DRIVE puts it on the %s.') % (x['title'], car_name(a, x['car']))
                _put_now(ig, d['data'])
            elif action == 'setedit':            # (the editor is ACR Launcher's: 26 Dec 2026, docs/acr-launcher.md "Setups")
                path = setups.write_file(full, launcher=True)
                s['msg'] = _('In ACR Launcher, with the game closed: Setups, Import, then this file: %s') % path
                acrlauncher.open_it()
            else:
                path = setups.write_file(full)
                s['msg'] = _('Saved: %s') % path
        except Exception as e:
            s['msg'] = str(e)
    threading.Thread(target=go, daemon=True).start()


def _put_now(ig, data):
    """Already in that car on a start line or at a Service Park: on it now too (the game mod answers if it can)."""
    def put():                                   # (on the app's own thread: the command's number isn't raced)
        try:
            ig.cmd = {'n': ig.cmd['n'] + 1, 'do': 'putsetup', 'setup': data}
        except Exception:
            pass
    try:
        ig.app.root.after(0, put)
    except Exception:
        pass


def _share(ig, file_only):
    a, s = ig.app, _mem(ig)
    f = s['form']
    title = (f.get('title') or '').strip()
    if len(title) < 2:
        s['msg'] = _('Please enter a name.')
        return
    car = f.get('car') or s['car']
    stage = f['stage'] if 'stage' in f else s['stage']
    doc = {'car': car, 'track': stage, 'surface': surface_of(stage or f.get('stage0')), 'title': title,
           'notes': f.get('notes') or '', 'setup': f['setup'], 'author': a.s.get('name')}
    if file_only:
        s['msg'] = _('Saved: %s') % setups.write_file(doc)
        return

    def go():
        try:
            r = a.api.setup_share({'car': doc['car'], 'track': doc['track'], 'surface': doc['surface'], 'title': title,
                                   'notes': doc['notes'], 'data': doc['setup'], 'public': bool(f.get('public', True))})
            setups.write_file(dict(doc, code=r['code']))
            s['msg'] = (_('Shared. Its link: %s') % ('%s/setups/%s' % (a.api.site, r['code'])) if f.get('public', True)
                        else _('Shared privately. Its code: %s (send it, or the file).') % r['code'])
            # (the list shows it at once, picked: its car and stage in the filters; a private one kept listed, as one
            # opened by its code)
            mine = {'code': r['code'], 'car': doc['car'], 'track': doc['track'], 'surface': doc['surface'], 'title': title,
                    'notes': doc['notes'], 'public': bool(f.get('public', True)), 'votes': 0, 'stars': 0, 'downloads': 0,
                    'author': {'name': a.s.get('name')}, 'mine': True, 'data': doc['setup']}
            s['detail'][r['code']] = mine
            s['opened'] = [mine] + [x for x in s.get('opened') or () if x['code'] != r['code']]
            s['car'] = doc['car']
            s['stage'] = doc['track'] if doc['track'] in [k for k, _n in stage_options(a)] else None
            s['mode'], s['list'], s['pick'] = 'list', [mine], r['code']
            refresh(ig, force=True)
        except Exception as e:
            s['msg'] = str(e)
    threading.Thread(target=go, daemon=True).start()


def _open_code(ig, code):
    a, s = ig.app, _mem(ig)
    if not re.match(r'^[a-z0-9]{10}$', code):
        s['msg'] = _('A code is 10 letters and numbers.')
        return

    def go():
        try:
            d = a.api.setup(code)
            s['detail'][code] = d
            s['opened'] = [d] + [x for x in s.get('opened') or () if x['code'] != code]
            same_car = s['car'] == d['car']
            s['car'], s['stage'] = d['car'], d.get('track') if d.get('track') in [k for k, _n in stage_options(a)] else None
            s['list'] = [d] + [x for x in (s['list'] or ()) if same_car and x['code'] != code]
            s['pick'], s['mode'] = code, 'list'
            s['key'], s['at'] = (s['car'], s['stage'], s['sort']), time.monotonic()
            refresh(ig, force=True)              # (the car's public ones under it)
        except Exception as e:
            s['msg'] = str(e)
    threading.Thread(target=go, daemon=True).start()


# ---------------------------------------------------------------------- the page
class SetupsPane:
    """The tab's head and list, in the DOWNLOADS page (downloads.DownloadsPage): drawn again when what it shows changes."""

    def __init__(self, page):
        self.page, self.app, self.L = page, page.app, page.L
        self.font, self.cond, self.k = page.font, page.cond, page.k
        self._shown = None

    # (what click() and the rest take: the app, what is kept, and the game mod's command)
    def mem(self, _tab):
        m = getattr(self.L, '_setups', None)
        if m is None:
            m = self.L._setups = {}
        return m

    @property
    def cmd(self):
        return self.app.ingame_app.cmd

    @cmd.setter
    def cmd(self, v):
        self.app.ingame_app.cmd = v

    def do(self, action, arg=None):
        click(self, action, arg)
        self.draw()

    def draw(self):
        s = _mem(self)
        cars, stages = _filters(self)
        refresh(self)
        pick = setups.picked(s['car'], s['stage'])
        f = s['form']
        lst = s['list']
        if s['mode'] == 'list' and s['pick'] and lst:
            _detail(self, s['pick'])
        sig = (s['mode'], s['car'], s['stage'], s['sort'], s['pick'], s['msg'], bool(s.get('busy')) if lst is None else None,
               None if lst is None else tuple((x['code'], x.get('votes'), x.get('stars'), x.get('rated')) for x in lst),
               type(s['detail'].get(s['pick'])).__name__, (pick or {}).get('title'), (pick or {}).get('code'),
               f.get('setup') is None, f.get('public'), f.get('stage'), None if s['files'] is None else len(s['files']),
               len(_names(self.app)['cars']), len(stages))
        if sig == self._shown:
            return
        again = self._shown is not None and sig[:4] == self._shown[:4]
        self._shown = sig
        for w in self.page.head.winfo_children() + self.page.area.inner.winfo_children():
            w.destroy()
        self._head(s, cars, stages, pick)
        {'share': self._share, 'code': self._code, 'files': self._files}.get(s['mode'], self._list)(s)
        if not again:
            self.page.area.cv.yview_moveto(0)

    # ---- pieces
    def _label(self, parent, text, fg, size=10, font=None, bg=None, **o):
        w = tk.Label(parent, text=text, bg=bg or parent['bg'], fg=fg, font=(font or self.font, size), anchor='w', justify='left',
                     wraplength=round(790 * self.k))
        w.pack(fill='x', **o)
        return w

    def _chips(self, parent, items, **o):
        """Words to pick one of: [(words, on, what it does)]."""
        from .downloads import MUTED, WHITE
        r = tk.Frame(parent, bg=parent['bg'])
        r.pack(anchor='w', **o)
        for words, on, fn in items:
            w = tk.Label(r, text=words, bg=parent['bg'], fg=WHITE if on else MUTED, cursor='hand2',
                         font=(self.font, 10, 'underline' if on else 'normal'))
            w.pack(side='left', padx=(0, 18))
            w.bind('<Button-1>', lambda _e, fn=fn: fn())
        return r

    def _picker(self, parent, field, name, names, width):
        b = self.L._button
        b(parent, '‹', lambda: self.do(field, '-1')).pack(side='left')

        def menu():
            m = tk.Menu(self.page.f, tearoff=0, bg='#1C1C21', fg='#D4D4D8', activebackground='#E30613', activeforeground='#F4F4F5',
                        bd=0, font=(self.font, 10))
            for i, n in enumerate(names):
                m.add_command(label=n, command=lambda i=i: self.do(field, 'p%d' % i))
            m.tk_popup(w.winfo_rootx(), w.winfo_rooty() + w.winfo_height())
        w = b(parent, name + '  ▾', menu, size=11)
        w.configure(width=width, anchor='w')
        w.pack(side='left', padx=4)
        b(parent, '›', lambda: self.do(field, '1')).pack(side='left', padx=(0, 12))

    def _entry(self, parent, field, words, width):
        from .downloads import ACC, BG, LINE2, WHITE
        e = tk.Entry(parent, bg=BG, fg=WHITE, insertbackground=WHITE, relief='flat', font=(self.font, 11), width=width,
                     highlightthickness=1, highlightbackground=LINE2, highlightcolor=ACC)
        e.insert(0, words)
        e.bind('<KeyRelease>', lambda _e: text(self, field, e.get()))
        e.pack(anchor='w', ipady=4)
        return e

    def _panel(self):
        from .downloads import PANEL
        p = tk.Frame(self.page.area.inner, bg=PANEL)
        p.pack(fill='x', padx=(0, 6), pady=(0, 8))
        i = tk.Frame(p, bg=PANEL)
        i.pack(fill='x', padx=16, pady=14)
        return i

    def _buttons(self, parent, items, **o):
        r = tk.Frame(parent, bg=parent['bg'])
        r.pack(anchor='w', **o)
        for words, fn, main in items:
            self.L._button(r, words, fn, primary=main, size=10).pack(side='left', padx=(0, 8))

    # ---- the head, the list, the forms
    def _head(self, s, cars, stages, pick):
        from .downloads import FG2, GOOD, WAIT
        a, h = self.app, self.page.head
        one, two = tk.Frame(h, bg=h['bg']), tk.Frame(h, bg=h['bg'])
        one.pack(fill='x')
        two.pack(fill='x', pady=(8, 0))
        self._picker(one, 'setcar', car_name(a, s['car']), [car_name(a, c) for c in cars], 26)
        self._picker(one, 'setstage', dict(stages).get(s['stage'], _('Any stage')), [n for _k, n in stages], 30)
        for words, mode, main in ((_('SHARE MY SETUP'), 'share', True), (_('OPEN A CODE'), 'code', False), (_('MY FILES'), 'files', False)):
            self.L._button(two, words, lambda mode=mode: self.do('setmode', mode), primary=main, size=10).pack(side='right', padx=(8, 0))
        self._chips(two, [(_('Top rated'), s['sort'] == 'top', lambda: self.do('setsort', 'top')),
                          (_('Newest'), s['sort'] == 'new', lambda: self.do('setsort', 'new'))], side='left')
        self._label(h, _('DRIVE puts on: %s') % pick['title'] if pick else
                    _('Your own setup is on the car. Pick another one below to try it.'), GOOD if pick else FG2, pady=(8, 0))
        if s['msg']:
            self._label(h, s['msg'], WAIT, pady=(4, 0))

    def _list(self, s):
        from .downloads import FG2, MUTED, PANEL, PANEL2, STARS_W, WHITE
        lst, inner = s['list'], self.page.area.inner
        if not lst:
            self._label(inner, (_('Couldn\'t load the setups.') if s['msg'] and not s.get('busy') else _('Loading…')) if lst is None
                        else _('No setups for this car and stage yet. Use SHARE MY SETUP to share yours.'), MUTED, 11, pady=20)
            return
        stars_of = {}
        for x in lst:
            on = x['code'] == s['pick']
            bg = PANEL2 if on else PANEL
            p = tk.Frame(inner, bg=bg, cursor='' if on else 'hand2')
            p.pack(fill='x', padx=(0, 6), pady=(0, 6))
            i = tk.Frame(p, bg=bg)
            i.pack(fill='x', padx=16, pady=10)
            where = stage_label(self.app, x['track']) if x.get('track') else _(x['surface']) if x.get('surface') else _('Any stage')
            dls = x.get('downloads', 0) or 0
            room = tk.Frame(i, bg=bg)                        # (its stars, on the right of every one, open or not)
            room.pack(side='right', anchor='n', padx=(16, 0))
            stars = Stars(room, lambda n, x=x: self._rate(x, n, stars_of[x['code']]), self.k, self.font)
            stars.pack(anchor='w')
            tk.Frame(room, bg=bg, width=round(STARS_W * self.k), height=1).pack()      # (one under the other, however long their words)
            stars_of[x['code']] = stars
            stars.show(dict(x, mine=x.get('rated')))
            self._label(i, x['title'], WHITE, 13, self.cond)
            self._label(i, '  ·  '.join(((x.get('author') or {}).get('name') or '?', where,
                                         n_('%d download', '%d downloads', dls) % dls)), FG2, 9)
            if on:
                self._opened(i, s, x)
            else:
                for w in (p, i, *(w for w in i.winfo_children() if w is not room)):
                    w.bind('<Button-1>', lambda _e, c=x['code']: self.do('setpick', c))

    def _opened(self, p, s, x):
        from .downloads import MUTED, SOFT
        c = x['code']
        d = s['detail'].get(c)
        if x.get('notes'):
            self._label(p, x['notes'], SOFT, pady=(8, 0))
        n = len(((d or {}).get('data') or {}).get('by') or {}) if d else 0
        self._label(p, _('%d settings') % n if d else _('Couldn\'t load its settings.') if d is False else _('Loading its settings…'),
                    MUTED, 9, pady=(6, 0))
        got = setups.picked(x['car'], x.get('track') or s['stage'])
        used = got and got.get('code') == c
        self._buttons(p, [
            (_('ON MY CAR  (TAKE OFF)'), lambda: self.do('setunuse', c), True) if used else
            (_('LOAD ON MY CAR'), lambda: self.do('setuse', c), True),
            (_('SAVE FILE'), lambda: self.do('setfile', c), False), (_('COPY LINK'), lambda: self.do('setcopy', c), False),
            *([(_('DELETE'), lambda: self._delete(x), False)] if x.get('mine') else [])], pady=(10, 0))
        if acrlauncher.path():                   # (a line of its own: the others fill theirs in the longer languages)
            self._buttons(p, [(_('EDIT IN ACR LAUNCHER'), lambda: self.do('setedit', c), False)], pady=(6, 0))
        self._label(p, _("DRIVE puts it on your car for you. Already at the Service Park or on the start line? Then it goes on "
                         "straight away."), MUTED, 9, pady=(8, 0))

    def _rate(self, x, n, stars):
        def keep(r):
            x.update(votes=r.get('votes', 0), stars=r.get('stars', 0), rated=r.get('rated', n))
        self.app._give(lambda: self.app.api.setup_vote(x['code'], n), keep, stars.tell)

    def _delete(self, x):
        from tkinter import messagebox
        if messagebox.askyesno('ACR Daily', '%s: %s' % (_('DELETE'), x['title'])):
            self.do('setdel', x['code'])

    def _back(self):
        return (_('BACK'), lambda: self.do('setmode', 'list'), False)

    def _share(self, s):
        from .downloads import GOOD, MUTED, PANEL, SOFT, WHITE
        a, f, p = self.app, s['form'], self._panel()
        if f.get('setup') is None:
            last = setups.recent()[:8]
            self._label(p, _('Pick a stage you finished: its setup at the finish line is shared.') if last else
                        _('Finish a stage with ACR DAILY first: its setup is kept at the line.'), SOFT, pady=(0, 8))
            for i, x in enumerate(last):
                r = tk.Frame(p, bg=PANEL, cursor='hand2')
                r.pack(fill='x', pady=(0, 6))
                self._label(r, '%s  ·  %s' % (car_name(a, x['car']), stage_label(a, x.get('stage'))), WHITE, 12, self.cond)
                self._label(r, _('Your setup at the finish, %s') % time.strftime('%d %b %H:%M', time.localtime(x['at'])), MUTED, 9)
                for w in (r, *r.winfo_children()):
                    w.bind('<Button-1>', lambda _e, i=i: self.do('setlast', str(i)))
            self._buttons(p, [self._back()], pady=(8, 0))
            return
        pub = f.get('public', True)
        self._label(p, _('%d settings, %s') % (len(f['setup'].get('by') or {}), car_name(a, f.get('car') or s['car'])), GOOD, 11)
        self._label(p, _('For: %s') % stage_label(a, f.get('stage')), SOFT, pady=(4, 0))
        if f.get('stage0'):
            self._chips(p, [(_('THIS STAGE'), f.get('stage') is not None, lambda: self.do('setwhere', 'stage')),
                            (_('ANY STAGE'), f.get('stage') is None, lambda: self.do('setwhere', 'any'))], pady=(6, 0))
        self._label(p, _('NAME'), MUTED, 9, pady=(12, 3))
        self._entry(p, 'settitle', f.get('title') or '', 50)
        self._label(p, _('NOTES'), MUTED, 9, pady=(10, 3))
        self._entry(p, 'setnotes', f.get('notes') or '', 80)
        self._chips(p, [(_('PUBLIC'), pub, lambda: self.do('setpub', '1')),
                        (_('PRIVATE: BY CODE ONLY'), not pub, lambda: self.do('setpub', '0'))], pady=(12, 0))
        self._buttons(p, [(_('SHARE'), lambda: self.do('setsend'), True), (_('SAVE FILE ONLY'), lambda: self.do('setsave'), False),
                          self._back()], pady=(14, 0))

    def _code(self, s):
        from .downloads import SOFT
        p = self._panel()
        self._label(p, _('A setup\'s code is the end of its link: acrdaily.com/setups/<code>.'), SOFT, pady=(0, 8))
        e = self._entry(p, 'setcode', s.get('code') or '', 24)
        e.bind('<Return>', lambda _e: self.do('setopen'))
        self._buttons(p, [(_('OPEN IT'), lambda: self.do('setopen'), True), self._back()], pady=(12, 0))

    def _files(self, s):
        from .downloads import MUTED, PANEL, SOFT, WHITE
        if s['files'] is None:
            s['files'] = setups.files()
        p = self._panel()
        self._label(p, _('Setup files in your folder (a friend\'s: put the .acrsetup file there). Click one to USE it.'), SOFT)
        self._buttons(p, [(_('OPEN FOLDER'), lambda: self.do('setfolder'), False), self._back()], pady=(10, 0))
        if not s['files']:
            self._label(self.page.area.inner, _('No setup files yet.'), MUTED, 11, pady=16)
        for i, (path, x) in enumerate(s['files']):
            r = tk.Frame(self.page.area.inner, bg=PANEL, cursor='hand2')
            r.pack(fill='x', padx=(0, 6), pady=(0, 6))
            self._label(r, x['title'], WHITE, 12, self.cond, padx=16, pady=(8, 0))
            self._label(r, '%s  ·  %s' % (car_name(self.app, x['car']), os.path.basename(path)), MUTED, 9, padx=16, pady=(0, 8))
            for w in (r, *r.winfo_children()):
                w.bind('<Button-1>', lambda _e, i=i: self.do('setfileuse', str(i)))
