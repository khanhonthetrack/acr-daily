"""CAREER in the game (the user, 7 Dec 2026: "Create a career page, put on the top strip of the game. Put a page called
licences"): LICENCES, the five licences (Rookie to World: server src/licences.js), each a list of short tests; a test
picked shows what it teaches (its objective, a few lines on how), its stage, car and conditions, its medal times, my
best, DRIVE (licences.py: the stage made on this PC by ACR Remixer, then the game on it) and its board."""
from . import photos
from .i18n import _
from .ingamekit import (ACC_TEXT, banner, FG2, GOOD, LINE2, MUTED, PAGE_W, PANEL, PANEL2, SOFT, WHITE, board, box, btn, chip, col,
                        conditions, empty, kicker, picture, primary, row, size, sp, stack, tab_id, tabs, txt)
from .licences import _fmt, medal_name

TAB = 'career'
SUBS = (('licences', _('LICENCES')),)
LIST_W = 620
MEDAL_BG = {'gold': 'FFD60A', 'silver': 'C9CED6', 'bronze': 'C8814A'}


def _lc(ig):
    return getattr(ig.app, 'licences', None)


def _mem(ig):
    return ig.mem(TAB)


def opened(ig):
    lc = _lc(ig)
    if lc is not None:
        lc.refresh(force=True)


def _medal_chip(m, **o):
    if not m:
        return sp(1)
    return chip(medal_name(m), fg='111111', bg=MEDAL_BG.get(m, FG2), **o)


def page(ig):
    a, m = ig.app, _mem(ig)
    lc = _lc(ig)
    head = col(kicker(_('Career')), sp(h=6), tabs(tab_id(TAB, 'sub'), SUBS, m.get('sub', 'licences')), pad=[0, 0, 0, 14])
    if lc is None:
        return col(head, empty(_('Loading…')))
    lc.refresh()
    d = lc.data
    if not d:
        return col(head, empty(_('Loading the licences…')))
    lics = d.get('licences') or []
    sel = m.get('lic')
    if not any(x['id'] == sel for x in lics):
        sel = next((x['id'] for x in lics if x.get('open') and not x.get('earned')), lics[0]['id'] if lics else None)
        m['lic'] = sel
    lic = next((x for x in lics if x['id'] == sel), None)
    items = []
    for x in lics:
        label = x['name'].upper()
        if x.get('earned'):
            label += '  · ' + _('EARNED')
        elif x.get('comingSoon'):
            label += '  · ' + _('SOON')
        elif x.get('total'):
            label += '  %d/%d' % (x.get('passed') or 0, x['total'])
        items.append((x['id'], label))
    top = col(tabs(tab_id(TAB, 'lic'), items, sel), txt(lic.get('about') or '', 17, 'medium', FG2, wrap=True, pad=[0, 12, 0, 0]),
              pad=[0, 0, 0, 16])
    if lic.get('comingSoon'):
        return col(head, top, empty(_('Its tests are coming soon.')))
    tests = lic.get('tests') or []
    pick = m.get('test')
    if not any(t['test'] == pick for t in tests):
        pick = next((t['test'] for t in tests if not (t.get('me') or {}).get('medal')), tests[0]['test'])
        m['test'] = pick
    progress = (_('EARNED · ALL GOLD') if lic.get('gold') else _('EARNED')) if lic.get('earned') else \
        _('%d OF %d PASSED · %d GOLD') % (lic.get('passed') or 0, lic.get('total') or 0, lic.get('golds') or 0)
    if not lic.get('open') and not lic.get('earned'):
        progress += ' · ' + _('OPENS ONCE THE LICENCE BEFORE IT IS EARNED')
    lst = [kicker(progress, fg=GOOD if lic.get('earned') else MUTED, pad=[0, 0, 0, 8])]
    for t in tests:
        here = t['test'] == pick
        me = t.get('me') or {}
        inner = row(size(txt(t.get('code') or '', 20, 'bold', ACC_TEXT if here else MUTED), w=56),
                    col(txt((t.get('focus') or '').upper(), 13, 'bold', MUTED, sp=80),
                        txt(t.get('title') or '', 19, 'bold', WHITE if here else SOFT), fill=1),
                    _medal_chip(me.get('medal'), va='c'), va='c')
        lst.append(btn(tab_id(TAB, 'test', t['test']), c=inner, bg=PANEL2 if here else PANEL, hov=PANEL2, p=[14, 8, 14, 8],
                       ol=LINE2 if here else None, al='f', pad=[0, 0 if len(lst) == 1 else 4, 0, 0]))
    left = size(col(*lst), w=LIST_W)
    t = next(x for x in tests if x['test'] == pick)
    return col(head, top, row(left, sp(26), _detail(ig, t, bool(lic.get('open') or lic.get('earned'))), va='t'))


def _detail(ig, t, open_):
    a = ig.app
    lc = _lc(ig)
    w = PAGE_W - LIST_W - 26
    pic = picture(photos.for_rally(t.get('rally')) or 'tt', w, 220)
    photo = banner(None, w, 220, pic) if pic else size(box(None, bg=PANEL2), w=w, h=220)
    over = col(row(chip(' · '.join(x for x in (t.get('code'), (t.get('rally') or '').upper()) if x)), sp(fill=1)),
               sp(h=1, fill=1),
               txt((t.get('focus') or '').upper(), 15, 'bold', SOFT, sp=100, sh=True),
               txt((t.get('title') or '').upper(), 34, 'bold', WHITE, sh=True, wrap=True),
               pad=[22, 16, 22, 14], al='f', va='f')
    me = t.get('me') or {}
    med = t.get('medals')
    medals = row(*[col(kicker(medal_name(k), fg=MEDAL_BG[k]), txt(_fmt(med[k]) if med else '–', 22, 'bold', WHITE),
                       pad=[0 if k == 'gold' else 28, 0, 0, 0]) for k in ('gold', 'silver', 'bronze')],
                 sp(fill=1),
                 col(kicker(_('Your best')), row(txt(_fmt(me.get('bestMs')) if me else '–', 22, 'bold', WHITE),
                                                 _medal_chip(me.get('medal'), pad=[10, 0, 0, 0], va='c'))))
    status = lc.status() if lc is not None and lc.test == t['test'] else ''
    last = (lc.last.get(t['test']) if lc is not None else None) or ''
    drive = primary(tab_id(TAB, 'drive', t['test']), _('DRIVE  ›')) if open_ else \
        txt(_('Earn the licence before it first.'), 17, 'semi', MUTED)
    info = col(txt(t.get('objective') or '', 20, 'semi', WHITE, wrap=True),
               txt(t.get('learn') or '', 17, 'medium', FG2, wrap=True, pad=[0, 10, 0, 0]),
               txt('%s · %s · %s' % (t.get('stageName') or '', t.get('car') or '', conditions(t)), 16, 'semi', SOFT, wrap=True,
                   pad=[0, 14, 0, 0]),
               txt(_('Pace notes: %s') % (t.get('notes') or ''), 15, 'medium', MUTED, wrap=True, pad=[0, 4, 0, 0]),
               box(medals, bg=PANEL2, p=[18, 12, 18, 12], pad=[0, 16, 0, 0]),
               row(drive, sp(16), txt(status or last, 17, 'semi', ACC_TEXT if status else SOFT, fill=1, wrap=True), va='c',
                   pad=[0, 16, 0, 0]),
               txt(_('The first DRIVE makes the stage on this PC with ACR Remixer (a minute or two) and restarts the game '
                     'with it. Medals: gold, silver (+10 %), bronze (+25 %); bronze on every test earns the licence.'),
                   14, 'medium', MUTED, wrap=True, pad=[0, 12, 0, 0]),
               pad=[22, 16, 22, 18])
    b = lc.board(t['test']) if lc is not None else None
    sheet = board(b, a.s.get('steamId'), rows=8, title=_('Leaderboard'), sid='career:board')
    return col(stack(photo, over), box(info, bg=PANEL), box(sheet, bg=PANEL2, p=[22, 16, 22, 18]), fill=1)


def click(ig, action, arg):
    m = _mem(ig)
    lc = _lc(ig)
    if action == 'sub':
        m['sub'] = arg
    elif action == 'lic':
        m['lic'], m['test'] = arg, None
    elif action == 'test':
        m['test'] = arg
    elif action == 'drive' and lc is not None:
        t = lc.test_of(arg)
        if not t:
            return
        from . import ingamedrive
        words = [_('%s · %s: %s · %s · %s.') % (t.get('code'), t.get('title'), t.get('stageName'), t.get('car'), conditions(t)),
                 _('Its stage is made on this PC by ACR Remixer the first time (a minute or two), then the game restarts '
                   'with it in.') if not ingamedrive.ready(ig.app) else
                 _('If its stage is not in the running game yet, the game restarts with it in.')]
        ig.ask(t.get('code') or _('LICENCE'), words, _('DRIVE'), lambda: lc.drive(arg), safe=True)
