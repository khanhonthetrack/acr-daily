"""COMMUNITY > ACR REMIXER in the game (the user, 3 Dec 2026: "Where is acr remixer page in community (similar to the
website)"): the website's /remixer (server src/remixerpage.js) drawn by the game. Under REMIX's banner: TOP REMIXES (the
remixed stages the drivers scored best, 3 scores at least), NEW (a score or two, or REMIX's days driven and not scored
yet), ALL STAGES (the game's own stages ranked the same way); each remixed stage with its map, its seed and length, its
score, my score (changed here, or given for a REMIX day I drove) and DRIVE IT (a rally of it, made on the website) / COPY
(its numbers for an event's sheet). Its data: /api/remixer, fetched in a thread when the tab is opened (REFRESH_S)."""
import hashlib
import math
import os
import threading
import time

from . import settings
from .i18n import _
from .ingamekit import (ACC, ACC_TEXT, FG2, LINE2, MUTED, PAGE_W, PANEL, PANEL2, PICS_DIR, SOFT, WHITE, box, btn, col,
                        empty, img, kicker, picture, primary, quiet, row, size, sp, stack, tab_id, tabs, txt)

try:
    from PIL import Image, ImageDraw
except ImportError:                     # (an app built without Pillow: no maps)
    Image = ImageDraw = None

TAB = 'community'                       # (its clicks come through COMMUNITY's: ig_community.click 'rmx...')
GOLD = 'FFD60A'
PER_ROW, GAP = 3, 22
CARD_W = (PAGE_W - GAP * (PER_ROW - 1)) // PER_ROW
MAP_H = 170
REFRESH_S = 60.0
SUBS = ('top', 'fresh', 'games')


def _mem(ig):
    return ig.mem('remixer')


def opened(ig):
    """The tab shown: the ranking fetched (again after REFRESH_S)."""
    m = _mem(ig)
    if m.get('busy') or time.monotonic() - m.get('at', -1e9) < REFRESH_S:
        return
    m['busy'], m['at'] = True, time.monotonic()
    a = ig.app

    def go():
        try:
            d = a.api.remixer() or {}
            m['data'], m['err'] = d, None
            m['mine'] = dict(d.get('mine') or {})
            if 'sub' not in m:                  # (nothing in TOP yet: NEW first, as the website)
                m['sub'] = 'fresh' if not d.get('top') and d.get('fresh') else 'top'
        except Exception as e:
            m['err'] = str(e) or _('Could not reach the server.')
        finally:
            m['busy'] = False
    threading.Thread(target=go, daemon=True, name='remixer').start()


# ---------------------------------------------------------------------- a map
def route_png(pts, w, h):
    """A remixed stage's map (its route's [x, z] points, turned along its longest way as the website's): white road,
    green start, red finish, on the card's dark -> the PNG's path (made once), or None."""
    if Image is None or not pts or len(pts) < 2:
        return None
    key = hashlib.md5(repr(pts).encode('utf-8')).hexdigest()[:16]
    out_dir = os.path.join(settings.DIR, PICS_DIR)
    out = os.path.join(out_dir, 'rmx-%s-%dx%d.png' % (key, w, h))
    if os.path.exists(out):
        return out
    try:
        n = len(pts)
        mx = sum(p[0] for p in pts) / n
        mz = sum(p[1] for p in pts) / n
        sxx = sum((p[0] - mx) ** 2 for p in pts)
        szz = sum((p[1] - mz) ** 2 for p in pts)
        sxz = sum((p[0] - mx) * (p[1] - mz) for p in pts)
        ang = -0.5 * math.atan2(2 * sxz, sxx - szz)
        c, s = math.cos(ang), math.sin(ang)
        q = [((p[0] - mx) * c - (p[1] - mz) * s, (p[0] - mx) * s + (p[1] - mz) * c) for p in pts]
        x0, x1 = min(p[0] for p in q), max(p[0] for p in q)
        y0, y1 = min(p[1] for p in q), max(p[1] for p in q)
        ss = 2                                   # (drawn twice as big, then made smaller: smooth lines)
        W, H, pad = w * ss, h * ss, 20 * ss
        k = min((W - 2 * pad) / max(1.0, x1 - x0), (H - 2 * pad) / max(1.0, y1 - y0))
        ox, oy = (W - (x1 - x0) * k) / 2, (H - (y1 - y0) * k) / 2
        xy = [((p[0] - x0) * k + ox, (p[1] - y0) * k + oy) for p in q]
        im = Image.new('RGB', (W, H), (14, 14, 16))
        d = ImageDraw.Draw(im)
        d.line(xy, fill=(43, 43, 49), width=7 * ss, joint='curve')
        d.line(xy, fill=(244, 244, 245), width=int(2.4 * ss), joint='curve')
        for (px, py), col_ in ((xy[0], (48, 209, 88)), (xy[-1], (227, 6, 19))):
            r = 5 * ss
            d.ellipse((px - r, py - r, px + r, py + r), fill=col_)
        im = im.resize((w, h), Image.LANCZOS)
        os.makedirs(out_dir, exist_ok=True)
        im.save(out + '.tmp', 'PNG')
        os.replace(out + '.tmp', out)
        return out
    except (OSError, ValueError, TypeError, IndexError):
        return None


# ---------------------------------------------------------------------- the page
def part(ig):
    """The tab's page under COMMUNITY's sub-tabs."""
    opened(ig)
    m = _mem(ig)
    sub = m.get('sub') or 'top'
    items = [('top', _('TOP REMIXES')), ('fresh', _('NEW')), ('games', _('ALL STAGES'))]
    return col(_head(), _how(), tabs(tab_id(TAB, 'rmxsub'), items, sub, pad=[0, 20, 0, 16]), _body(ig, m, sub))


def _head():
    h = 230
    words = col(kicker(_('Community'), fg=ACC_TEXT),
                row(txt('ACR-', 60, 'bold', WHITE, sh=True), txt('REMIXER', 60, 'bold', ACC, sh=True)),
                txt(_("Stages made from pieces of the game's own roads, joined in an order nobody had driven. Drivers "
                      'score each one after driving it: the best are here, ready to drive again.'),
                    18, 'medium', SOFT, wrap=True, sh=True, w=760, pad=[0, 6, 0, 0]),
                txt(_('Stages made with ACR Remixer by hiro98 and contributors (GPL-3.0):') +
                    ' github.com/vale981/acr-remixer', 14, 'medium', FG2, sh=True, pad=[0, 12, 0, 0]),
                pad=[28, 22, 28, 20])
    pic = picture('remix', PAGE_W, h)
    return stack(img(pic, PAGE_W, h), words) if pic else box(words, bg=PANEL)


def _how():
    steps = ((_('1 · Drive'), _('REMIX, a new stage every day, or any event with a remixed stage in it.')),
             (_('2 · Score'), _("1 to 10 in the post-race interview. Only drivers who drove a stage can score it; an "
                                "event's stages show here once it is over.")),
             (_('3 · Drive it again'), _('DRIVE IT makes a rally of a stage you like, for you and anyone you invite.')))
    w = (PAGE_W - 2 * 14) // 3
    return row(*[size(box(col(kicker(t, fg=WHITE), txt(s, 16, 'medium', FG2, wrap=True, pad=[0, 4, 0, 0])),
                          bg=PANEL, p=[16, 12, 16, 14], ol=LINE2), w=w, pad=[0 if i == 0 else 14, 0, 0, 0])
                 for i, (t, s) in enumerate(steps)], pad=[0, 16, 0, 0])


def _body(ig, m, sub):
    d = m.get('data')
    if d is None:
        return empty(m.get('err') or _('Loading…'), pad=[0, 10, 0, 0])
    if sub == 'games':
        return _games(ig, m, d.get('games') or [])
    xs = d.get('top' if sub == 'top' else 'fresh') or []
    if not xs:
        return empty(_('A remixed stage is listed here once 3 drivers have scored it. Drive REMIX and score it in the '
                       'post-race interview.') if sub == 'top' else
                     _('Nothing new: every REMIX stage driven so far is in TOP REMIXES.'), pad=[0, 10, 0, 0])
    cards = [_card(ig, m, x, i + 1 if sub == 'top' else 0) for i, x in enumerate(xs)]
    rows = []
    for i in range(0, len(cards), PER_ROW):
        part_ = cards[i:i + PER_ROW]
        rows.append(row(*[size(c, w=CARD_W, pad=[0 if j == 0 else GAP, 0, 0, 0]) for j, c in enumerate(part_)],
                        pad=[0, 0 if i == 0 else GAP, 0, 0]))
    return col(*rows)


def _km(m_):
    return '%.1f km' % ((m_ or 0) / 1000.0)


def _date(s):
    try:
        y, mo, da = (int(v) for v in str(s).split('-'))
        import datetime
        return datetime.date(y, mo, da).strftime('%d %b').lstrip('0')
    except (ValueError, TypeError):
        return str(s or '')


def _card(ig, m, x, rank):
    pic = route_png(x.get('route'), CARD_W, MAP_H)
    themap = img(pic, CARD_W, MAP_H) if pic else \
        size(box(txt(_('Map once a driver has made it'), 15, 'medium', MUTED, al='c', va='c'), bg='0E0E10'),
             w=CARD_W, h=MAP_H)
    if rank:
        themap = stack(themap, txt('#%d' % rank, 28, 'bold', WHITE, sh=True, pad=[12, 8, 0, 0]))
    sub = _('seed %s · %s asked') % (x.get('seed'), _km(x.get('length')))
    if x.get('date'):
        sub += ' · REMIX %s' % _date(x['date'])
    if x.get('n'):
        score = row(txt('%.1f' % float(x.get('avg') or 0), 32, 'bold', GOLD),
                    txt('/10 · ' + (_('%d score') if x['n'] == 1 else _('%d scores')) % x['n'], 16, 'medium', FG2,
                        va='b', pad=[8, 0, 0, 4]))
    else:
        nd = x.get('drivers')
        score = txt((_('%d driver · not scored yet') if nd == 1 else _('%d drivers · not scored yet')) % nd
                    if nd else _('Not scored yet'), 16, 'medium', FG2)
    mine = (m.get('mine') or {}).get(x.get('stage'))
    votes = _votes(x, mine) if ig.app.s.get('token') and (mine or x.get('drove')) else None
    acts = row(primary(tab_id(TAB, 'rmxdrive', x.get('stage')), _('DRIVE IT  ›'), sz=17, p=[20, 7, 20, 7]), sp(10),
               quiet(tab_id(TAB, 'rmxcopy', x.get('stage')), _('COPIED') if m.get('copied') == x.get('stage')
                     else _('COPY'), sz=15, p=[16, 6, 16, 6]), pad=[0, 12, 0, 0])
    body = col(txt(('%s %s' % (x.get('rally') or '', x.get('name') or '')).strip().upper(), 22, 'bold', WHITE, wrap=True),
               txt(sub, 15, 'medium', FG2, pad=[0, 2, 0, 6]), score, votes, acts, pad=[16, 12, 16, 16])
    return box(col(themap, box(body, bg=PANEL)), bg=PANEL, ol=LINE2)


def _votes(x, mine):
    """My score, 1 to 10: one given (changed here), or a REMIX day I drove and haven't scored."""
    cells = [txt(_('Your score') if mine else _('Your score?'), 14, 'bold', FG2, va='c', pad=[0, 0, 8, 0])]
    for i in range(1, 11):
        on = mine == i
        cells.append(btn(tab_id(TAB, 'rmxvote', '%s|%d' % (x.get('stage'), i)), str(i),
                         bg=GOLD if on else PANEL2, hov=WHITE, fg='0A0A0B' if on else SOFT, hfg='0A0A0B', sz=15,
                         f='semi', p=[9, 3, 9, 3], r=2, pad=[0 if i == 1 else 3, 0, 0, 0]))
    return row(*cells, pad=[0, 8, 0, 0])


def _games(ig, m, xs):
    if not xs:
        return empty(_('No stage scored yet. Score one in the post-race interview after your next run.'), pad=[0, 10, 0, 0])
    head = row(size(kicker('#'), w=60), size(kicker(_('Stage')), w=1100), size(kicker(_('Score')), w=160),
               size(kicker(_('Scores')), w=160), pad=[16, 8, 16, 8])
    rows = [box(head, bg=PANEL2)]
    for i, x in enumerate(xs):
        rows.append(box(row(size(txt(str(i + 1), 18, 'bold', FG2), w=60),
                            size(txt(x.get('track') or '', 18, 'semi', WHITE), w=1100),
                            size(txt('%.1f' % float(x.get('avg') or 0), 18, 'bold', GOLD), w=160),
                            size(txt(str(x.get('n') or 0), 18, 'semi', SOFT), w=160), pad=[16, 8, 16, 8]),
                        bg=PANEL if i % 2 == 0 else PANEL2))
    return col(*rows)


# ---------------------------------------------------------------------- clicks
def _find(m, stage):
    d = m.get('data') or {}
    for k in ('top', 'fresh', 'games'):
        for x in d.get(k) or ():
            if x.get('stage') == stage:
                return x
    return None


def click(ig, action, arg):
    a, m = ig.app, _mem(ig)
    if action == 'rmxsub':
        if arg in SUBS:
            m['sub'] = arg
        return
    if action == 'rmxdrive':                   # (a rally of it: the website's rally builder with this stage in it)
        x = _find(m, arg)
        if x and x.get('level'):
            a.open_page('/rallies/new?remix=%s:%s:%s' % (x['level'], x['seed'], x['length']))
        return
    if action == 'rmxcopy':                    # (its numbers, for an event's sheet: remix:<level>:<seed>:<length>)
        x = _find(m, arg)
        if x and x.get('level'):
            try:
                a.root.clipboard_clear()
                a.root.clipboard_append('remix:%s:%s:%s' % (x['level'], x['seed'], x['length']))
                m['copied'] = arg
            except Exception:
                pass
        return
    if action == 'rmxvote':
        stage, _sep, n = (arg or '').rpartition('|')
        x = _find(m, stage)
        try:
            score = int(n)
        except ValueError:
            return
        if x is None or not 1 <= score <= 10:
            return
        given = (m.get('mine') or {}).get(stage)

        def go():
            try:
                r = a.api.stage_rescore(stage, score) if given else a.api.stage_vote(x.get('on'), score)
                m.setdefault('mine', {})[stage] = score
                if r and r.get('avg') is not None:
                    x['avg'], x['n'] = r['avg'], r.get('n') or x.get('n')
            except Exception as e:
                m['err_vote'] = str(e)
        if given or x.get('on'):
            threading.Thread(target=go, daemon=True, name='remixer-vote').start()
