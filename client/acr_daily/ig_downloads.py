"""DOWNLOADS on the phone (the ACR Daily app for Android draws the app's pages: phonelink.py; the user, 19 Dec 2026: "you
should add settings (like app settings), downloads..."): the app's download manager (downloads.py: the same line, the
same rows, the same buttons as the launcher's DOWNLOADS page) as a page. Not a tab in the game: downloading is the app's
(the user, 16 Dec 2026), and the phone is the app.

    [COMMENTARY] [TRACKS] [CARS] [LIVERIES] [LICENCES]
    NOW  Monte Carlo pack · 120 of 400 MB · about 2 min left   ====-----   [STOP]
    a row per thing: its picture, name, whose, where it stands (its bar while it goes), its button, CANCEL, ×

LIVERIES are picked by car, as in the launcher (the cars first, then one's liveries, SHOW MORE); a box finds one. SETUPS
and the folder (CHANGE FOLDER) stay on the PC: they pick files there."""
from . import photos
from .i18n import _, n_
from .ingamekit import (BAD, FG2, GOOD, LINE2, MUTED, PANEL, PANEL2, SOFT, WHITE, bar, box, btn, col, edit, empty,
                        kicker, picture, primary, quiet, row, size, sp, tab_id, tabs, txt)

TAB = 'downloads'
SUBS = (('comm', _('COMMENTARY')), ('tracks', _('TRACKS')), ('cars', _('CARS')), ('liveries', _('LIVERIES')),
        ('lic', _('LICENCES')))
PIC_W, PIC_H = 224, 126                 # a row's picture (the launcher's THUMB, twice)
BAR_W = 1200
LV_PAGE = 30
WAIT = 'FFD60A'
TONE = {'busy': SOFT, 'waiting': WAIT, 'failed': BAD, 'ready': GOOD, 'update': WAIT, 'queued': SOFT}


def _d(ig):
    return getattr(ig.app, 'downloads', None)


def _arg(key):
    return '%s|%s' % key


def _key(arg):
    kind, _sep, ident = str(arg or '').partition('|')
    return (kind, ident)


def opened(ig):
    """As the launcher's DOWNLOADS opens: the licences and the community's lists fetched if they aren't here."""
    a = ig.app
    lc = getattr(a, 'licences', None)
    if lc is not None:
        try:
            lc.refresh()
        except Exception:
            pass
    if getattr(a, 'liveries_data', None) is None or getattr(a, 'community_data', None) is None:
        try:
            a.refresh_community()
        except Exception:
            pass


def _cars(ig):
    """LIVERIES: [(car id, name, how many)], by name (downloads.DownloadsPage.cars)."""
    out = {}
    for x in (ig.app.liveries_data or {}).get('liveries') or []:
        i = x.get('car') or x.get('carName') or ''
        c = out.setdefault(i, [x.get('carName') or i, 0])
        c[1] += 1
    return sorted(((i, *c) for i, c in out.items()), key=lambda c: c[1].lower())


def keys(ig):
    """The sub-tab's things, in order, and how many more there are (downloads.DownloadsPage.keys)."""
    from .downloads import DownloadsPage, _school_open
    a, m = ig.app, ig.mem(TAB)
    tab = m.get('sub') or 'comm'
    if tab == 'comm':
        from . import commentator
        return [('comm', c) for c in commentator.LANG_NAMES if c in commentator.packs.manifest()
                or commentator.packs.state(c)['state'] == 'shipped'], 0
    if tab in ('tracks', 'cars'):
        ks = [('item', str(x['id'])) for x in a._items(tab)]
        if tab == 'tracks' and _school_open(a):
            ks.insert(0, ('school', 'uzu'))
        return ks, 0
    if tab == 'lic':
        return [('lic', x['id']) for x in (getattr(a.licences, 'data', None) or {}).get('licences') or []], 0
    want = (m.get('find') or '').strip().lower().split()
    car = m.get('car') or ''
    if not car and not want:
        return [('car', c[0]) for c in _cars(ig)], 0
    from . import liveries
    here = {str(i) for i in liveries.installed()} if car == 'here' else None
    xs = [x for x in (a.liveries_data or {}).get('liveries') or []
          if (not car or (str(x['id']) in here if here is not None else (x.get('car') or x.get('carName') or '') == car))
          and all(w in ' '.join(str(x.get(k) or '') for k in ('title', 'carName', 'author')).lower() for w in want)]
    ks = [('livery', str(x['id'])) for x in DownloadsPage._sorted(xs, 'top')]
    upto = m.get('upto') or LV_PAGE
    return ks[:upto], max(0, len(ks) - upto)


def _pic(ig, key):
    d = _d(ig)
    x = d.item(key[1]) if key[0] == 'item' else d.livery(key[1]) if key[0] == 'livery' else None
    if not x:
        return None
    own = x.get('photo') if photos.has(x.get('photo')) else None
    k = photos.fetch(x.get('image') or x.get('shot')) or own
    return picture(k, PIC_W, PIC_H, fade=False) if k else None


def _row(ig, key):
    from .downloads import DownloadsPage
    d = _d(ig)
    st = d.status(key)
    state, words = st['state'], st['words']
    if state == 'busy':
        left = d.left(key, st['frac'])
        if left:
            from .communityui import _span
            words += '  ·  ' + _('about %s left') % _span(left)
    about = ' '.join(DownloadsPage._about(_Fake(d), key).split()) if key[0] != 'school' else ''
    credits = (d.item(key[1]) or {}).get('credits') if key[0] == 'item' else None
    pic = _pic(ig, key) if key[0] in ('item', 'livery') else None
    a = _arg(key)
    buttons = []
    if st['button']:
        buttons += [primary(tab_id(TAB, 'go', a), st['button'], sz=16, p=[18, 7, 18, 7], va='c'), sp(8)]
    if st['stop']:
        buttons += [quiet(tab_id(TAB, 'stop', a), _('CANCEL'), va='c'), sp(8)]
    if st['remove']:
        buttons += [quiet(tab_id(TAB, 'out', a), '×', va='c'), sp(8)]
    going = state in ('busy', 'queued')
    shot = size(box(_img(pic) if pic else None, bg=PANEL2), w=PIC_W, h=PIC_H, va='c') if key[0] in ('item', 'livery') else None
    return box(col(row(shot, sp(16) if shot else None,
                       col(txt(d.name(key), 20, 'bold', WHITE, wrap=True),
                           txt(about, 15, 'medium', FG2, wrap=True, pad=[0, 2, 0, 0]) if about else None,
                           txt(_('Credits: %s') % credits, 14, 'medium', MUTED, wrap=True, pad=[0, 2, 0, 0]) if credits else None,
                           txt(words, 15, 'semi', TONE.get(state, MUTED), wrap=True, pad=[0, 4, 0, 0]) if words else None,
                           fill=1, va='c'),
                       sp(12), row(*buttons[:-1], va='c') if buttons else None, va='c'),
                   bar(st['frac'] if state == 'busy' else 0.0, BAR_W, h=6, pad=[0, 10, 0, 0], al='f') if going else None),
               bg=PANEL, p=[14, 12, 14, 12], r=3, ol=LINE2, pad=[0, 0, 0, 10])


def _img(path):
    from .ingamekit import img
    return img(path, PIC_W, PIC_H)


class _Fake:
    """(DownloadsPage._about wants self.d: the rows' second line, the launcher's own words)"""

    def __init__(self, d):
        self.d = d


def _car_row(ig, ident):
    c = next((c for c in _cars(ig) if c[0] == ident), None)
    if c is None:
        return None
    return btn(tab_id(TAB, 'car', ident), c=row(txt(c[1], 19, 'bold', WHITE, fill=1, va='c'),
                                                 txt(n_('%d livery', '%d liveries', c[2]) % c[2], 15, 'medium', MUTED, va='c'),
                                                 va='c'),
               bg=PANEL, hov=PANEL2, p=[16, 12, 16, 12], r=3, ol=LINE2, pad=[0, 0, 0, 8])


def _now(ig):
    d = _d(ig)
    c = d.current()
    if c is None:
        return box(col(txt(_('Nothing is downloading'), 18, 'bold', FG2),
                       txt(_('Pick as many as you want: they are done one after another.'), 15, 'medium', MUTED,
                           wrap=True, pad=[0, 2, 0, 0])),
                   bg=PANEL2, p=[16, 12, 16, 12], r=3, ol=LINE2)
    name, words, frac, after = c
    words = words + ('  ·  %d%%' % int(100 * frac) if frac is not None and '%' not in words else '')
    return box(col(row(txt(name, 18, 'bold', WHITE, fill=1, va='c'),
                       txt(_('In line: %d') % after, 15, 'medium', MUTED, va='c') if after else None,
                       sp(12), quiet(tab_id(TAB, 'stopall'), _('STOP'), va='c'), va='c'),
                   txt(words, 15, 'medium', SOFT, wrap=True, pad=[0, 4, 0, 0]),
                   bar(frac or 0.0, BAR_W, h=6, pad=[0, 10, 0, 0], al='f')),
               bg=PANEL2, p=[16, 12, 16, 12], r=3, ol=LINE2)


def _going(ig, tab):
    d = _d(ig)
    n = 0
    for kind, ident in ([d.now] if d.now else []) + d.waiting + d.queue:
        if kind == 'item':
            n += any(str(x['id']) == ident for x in ig.app._items(tab)) if tab in ('tracks', 'cars') else 0
        else:
            n += {'comm': 'comm', 'livery': 'liveries', 'lic': 'lic', 'school': 'tracks'}.get(kind) == tab
    return n


def page(ig):
    d = _d(ig)
    if d is None:
        return empty(_('Loading…'))
    m = ig.mem(TAB)
    sub = m.get('sub') or 'comm'
    items = [(k, label, _going(ig, k)) for k, label in SUBS]
    head = [tabs(tab_id(TAB, 'sub'), items, sub), sp(h=14), _now(ig), sp(h=14)]
    note = {'comm': _('The voices of WATCH and TV. Download the languages you want, then USE one.'),
            'tracks': _('Tracks made by the community. They are in the game\'s rally selection once they are in.'),
            'cars': _('Cars made by the community.'),
            'lic': _('The stages of the licence tests, made on your PC from your own game. The game doesn\'t need to run for this.')
            }.get(sub)
    if sub in ('tracks', 'cars'):
        n = len(d.todo(sub))
        head.append(row(txt(note, 15, 'medium', FG2, wrap=True, fill=1, va='c'),
                        quiet(tab_id(TAB, 'all', sub), _('INSTALL ALL') + '  (%d)' % n, va='c') if n > 1 else None,
                        va='c', pad=[0, 0, 0, 12]))
    elif note:
        head.append(txt(note, 15, 'medium', FG2, wrap=True, pad=[0, 0, 0, 12]))
    ks, more = keys(ig)
    if sub == 'liveries':
        car = m.get('car') or ''
        name = next((c[1] for c in _cars(ig) if c[0] == car), None)
        top = row(quiet(tab_id(TAB, 'car', ''), '‹  ' + _('All cars')) if car else kicker(_('Pick your car.')),
                  sp(12), txt(name or (_('Installed') if car == 'here' else ''), 18, 'bold', WHITE, va='c'),
                  sp(fill=1), quiet(tab_id(TAB, 'car', 'here'), _('Installed')) if car != 'here' else None, sp(12),
                  size(box(edit(tab_id(TAB, 'find'), m.get('find') or '', _('Find a car, livery or painter'), fill=1),
                           bg=PANEL2, p=[12, 6, 12, 6], r=2, ol=LINE2), w=420, va='c'),
                  va='c', pad=[0, 0, 0, 12])
        head.append(top)
    rows = []
    for key in ks:
        if key[0] == 'car':
            rows.append(_car_row(ig, key[1]))
        else:
            try:
                rows.append(_row(ig, key))
            except Exception as e:              # (one row that fails: said on it, the others still shown)
                rows.append(txt('%s: %s' % (key[1], e), 15, 'medium', BAD, pad=[0, 0, 0, 8]))
    if not ks:
        a = ig.app
        rows.append(empty({'tracks': a.community_msg or (_('No tracks yet. They will be here as the community makes them.')
                                                         if a.community_data is not None else _('Loading…')),
                           'cars': a.community_msg or (_('No cars yet. They will be here as the community makes them.')
                                                       if a.community_data is not None else _('Loading…')),
                           'liveries': a.liveries_msg or (_('Nothing found.') if (m.get('find') or '').strip() else
                                                          _('None installed yet.') if a.liveries_data is not None else _('Loading…')),
                           }.get(sub, _('Loading…'))))
    if more:
        rows.append(quiet(tab_id(TAB, 'more'), _('SHOW MORE') + '  (%d)' % more, pad=[0, 4, 0, 16]))
    from . import dlfolder
    gone = dlfolder.ready()
    said, well = d.moved or ('', True)
    foot = txt(gone or said or _('Downloads folder: %s') % dlfolder.root(), 14, 'medium', BAD if gone or not well else MUTED,
               wrap=True, pad=[0, 8, 0, 0])
    return col(*head, *rows, foot)


def click(ig, action, arg):
    d = _d(ig)
    m = ig.mem(TAB)
    if d is None:
        return
    if action == 'sub':
        m['sub'], m['upto'] = arg, LV_PAGE
    elif action == 'car':
        m['car'], m['upto'], m['find'] = arg or '', LV_PAGE, ''
    elif action == 'more':
        m['upto'] = (m.get('upto') or LV_PAGE) + LV_PAGE
    elif action == 'go':
        key = _key(arg)
        if key[0] == 'livery':
            from . import liveries
            x = d.livery(key[1])
            if x is not None and liveries.status(x) == 'page':      # (its page: in the browser, on the PC)
                ig.browser()
        d.press(key)
    elif action == 'stop':
        d.stop(_key(arg))
    elif action == 'out':
        d.remove(_key(arg))
    elif action == 'stopall':
        d.stop_all()
    elif action == 'all':
        for key in d.todo(arg):
            d.press(key)


def text(ig, field, words):
    m = ig.mem(TAB)
    if field == 'find' and (words or '').strip().lower() != (m.get('find') or '').strip().lower():
        m['find'], m['upto'] = words or '', LV_PAGE
