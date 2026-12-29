"""CAREER in the game (the user, 7 Dec 2026: "Create a career page, put on the top strip of the game. Put a page called
licences"): LICENCES, the five licences (Rookie to World: server src/licences.js), each a set of short tests (15 to 30
seconds: one thing to learn each).

The look (the user, 7 Dec 2026: "take inspiration from trackmania menu (or speedfest stadium menu with black white
etc)"): black and white, hard edges, big numbers. The five licences as blocks across the top (the one picked white),
under them the tests as numbered tiles, a column per country, each with its medal slots (bronze, silver, gold, filled as
won); the test picked in white, its sheet beside with two tabs (the user, 7 Dec 2026: "2 tabs on the righthand side
where you can choose Description and leaderboard"; named OBJECTIVE after): OBJECTIVE (what it teaches, the stage, the medal times, my best,
DRIVE: licences.py, the stage made on this PC by ACR Remixer, then the game on it) and LEADERBOARD (its board).
A medal on every test (bronze or better) earns a licence; gold on every test, its gold licence.

The pictures (the user, 7 Dec 2026: "some shots of the stages for each challenge ... the licence banner is a bit too
basic. Put some nice suitable graphics ... put some effort in presentation"): the banner, the REMIX photo with the
licence picked as a licence card (its emblem, its class, the holder, a medal square per test, how far); each licence's
emblem (a shield, a chevron per tier); each tile its own road drawn faintly behind its number; the test picked, the
game's own picture of the stage it is made from, and its road as a map (licencemap.py: the timed section, run-up and
run-out, start, finish, crests). The website shows the same (server src/licencespage.js)."""
from . import licencemap, photos
from .i18n import _
from .ingamekit import (ACC, ACC_TEXT, banner, BG, img, FG2, GOOD, LINE2, MUTED, PAGE_W, PANEL, PANEL2, SOFT, WHITE, board, box, btn, chip, col, link,
                        conditions, empty, fit, kicker, picture, primary, row, size, sp, stack, tab_id, tabs, txt)
from .licences import _fmt, damage_words, medal_name, stage_timed

TAB = 'career'
# (CAREER's own pages: ig_careerpages.py; LICENCES: here). ROAD TO PRO's tabs: the rally first (the user, 15 Dec 2026: "cut
# on management and focus more on rally"), then a place each for what I own, what is sold new and what is sold used (the
# user, 17 Dec 2026: "Garage should be one tab and auction house should be one ... Similar with store/dealer (which can
# contain packs)"); the calendar and the press are reached from NEXT RALLY
# (the user, 22 Dec 2026: "lets split the tab of dealers and packs as separate": the DEALER's new cars and the PACKS, a tab
# each)
SUBS = (('event', _('NEXT RALLY')), ('standings', _('STANDINGS')), ('garage', _('GARAGE')), ('dealer', _('DEALER')), ('packs', _('PACKS')),
        ('auctions', _('AUCTION HOUSE')), ('about', _('ABOUT')))   # (ABOUT last: how it all works, the user, 22 Dec 2026)
HIDDEN_SUBS = ('calendar', 'press')
# (the tabs of before, sent to their new pages)
OLD_SUBS = {'hq': 'event', 'season': 'calendar', 'deals': 'event', 'market': 'event', 'manage': 'garage', 'money': 'garage'}
# (the DEALER's two counters of before, 17 to 22 Dec 2026: its new cars, its packs; each a tab of its own now)
SHOPS = {'showroom': 'dealer', 'store': 'packs', 'shop': 'dealer', 'cars': 'dealer', 'pack': 'packs'}
MEDAL_BG = {'gold': 'FFD60A', 'silver': 'C9CED6', 'bronze': 'C8814A'}
RANK = {'bronze': 1, 'silver': 2, 'gold': 3}
# (TILE_H 112 until 14 Dec 2026: room for two lines of title under the number, while _lines_cut allows three; in the
# game "THE SCANDINAVIAN FLICK" and "REAR-WHEEL DRIVE IN THE WET" ran out of their tiles over the next, and so do 2 to
# 6 titles in each language, Rookie's too in French, Spanish, Italian, Portuguese, Polish: square tiles hold three)
TILE_W, TILE_H, GAP = 136, 136, 10
ON_HOV = 'D4D4D8'                      # the picked tile / licence under the mouse or the wheel's focus: a light grey, so
#                                        its dark words stay readable (PANEL2 / the kit's red under them: unreadable)
GRID_W = 5 * TILE_W + 4 * GAP          # (five countries across)
LIC_GAP = 10
BLACK = '000000'
TIER = {'rookie': 1, 'club': 2, 'national': 3, 'continental': 4, 'world': 5}
HERO_H = 230
CARD_W, CARD_H = 520, 222             # (196 until 22 Dec 2026: the stamp cut, the medal squares under the card, in the game)
LIC_PHOTO = 'sweden-2'                 # LICENCES' photo, on its tile and its banner: its car between the words and the card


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


def _slots(medal, w=16, h=8, gap=4):
    """The medal slots under a tile's number: bronze, silver, gold; each filled in its colour once won."""
    got = RANK.get(medal or '', 0)
    cells = []
    for i, k in enumerate(('bronze', 'silver', 'gold')):
        cell = box(None, bg=MEDAL_BG[k]) if got > i else box(None, bg='-', ol=LINE2, olw=1)
        cells.append(size(cell, w=w, h=h, pad=[0 if i == 0 else gap, 0, 0, 0]))
    return row(*cells)


def _licence_block(x, on):
    """A licence across the top: its letter big, its name, how far (the one picked: white on black's reverse)."""
    fg, dim = (BG, '52525B') if on else (WHITE, MUTED)
    if x.get('earned'):
        state = _('GOLD LICENCE') if x.get('gold') else _('EARNED · %d / %d GOLD') % (x.get('golds') or 0, x.get('total') or 0)
    elif x.get('comingSoon'):
        state = _('COMING SOON')
    elif not x.get('open'):
        state = _('LOCKED')
    else:
        state = _('%d / %d MEDALS') % (x.get('medalled', x.get('passed')) or 0, x.get('total') or 0)
    total = x.get('total') or 0
    w = (PAGE_W - 4 * LIC_GAP) // 5
    # (how far: the medals to earn it; once earned, the golds to its gold licence)
    f = ((x.get('golds') if x.get('earned') else x.get('medalled', x.get('passed'))) or 0) / total if total else 0
    bar = row(size(box(None, bg='FFD60A' if x.get('earned') else GOOD), w=max(1, round((w - 36) * f)), h=4),
              sp(fill=1), pad=[0, 8, 0, 0]) if f else sp(h=12)
    lit = x.get('open') or x.get('earned')
    em = licencemap.emblem(TIER.get(x['id'], 1), 52, fg=BG if on else (WHITE if lit else '52525B'), bg=WHITE if on else BLACK,
                           fill=(BG if on else WHITE) if x.get('earned') else None,
                           ch=(WHITE if on else BG) if x.get('earned') else None)
    letter = img(em, 52, 52) if em else txt((x.get('name') or '?')[:1].upper(), 46, 'bold', fg)
    inner = col(row(letter,
                    col(txt((x.get('name') or '').upper(), 22, 'bold', fg, sp=80),
                        txt(state, 14, 'bold', GOOD if x.get('earned') and not on else dim, sp=100), pad=[14, 4, 0, 0]),
                    sp(fill=1), va='c'),
                bar)
    return size(btn(tab_id(TAB, 'lic', x['id']), c=inner, bg=WHITE if on else BLACK, hov=ON_HOV if on else PANEL2,
                    foc=ON_HOV if on else None, ol=None if on else LINE2, p=[18, 8, 18, 10], al='f'), w=w)


TITLE_SZ, TITLE_LINES = 12, 3


def _lines_cut(s, width, sz=TITLE_SZ, lines=TITLE_LINES):
    """s cut to what fits `lines` lines of `width` (the game's font, capitals, wide spacing: ~0.62 em a letter), the last
    one ending in '…' when it is cut. The mod can't clip words, so a long title (or a language's longer one) ran out of
    its tile over the next (the user, 13 Dec 2026: "the medals boxes overlap with other tiles. It's sloppy work")."""
    def wide(c):                                 # (Japanese, Chinese: a letter about 1 em, and lines break anywhere)
        return '⺀' <= c <= '鿿' or '＀' <= c <= '￯' or '　' <= c <= '〿'

    def ems(x):
        return sum(1.0 if wide(c) else 0.62 for c in x)

    room = width / sz
    toks = []                                    # (word, joined to the one before with a space)
    for w in s.split():
        if any(wide(c) for c in w):
            toks += [(c, False) for c in w]
        else:
            while ems(w) > room:                 # (one word longer than a line: on the next, in pieces)
                k = max(1, int(room / 0.62) - 1)
                toks.append((w[:k] + '-', True))
                w = w[k:]
            toks.append((w, True))
    out, cur = [], ''
    for w, spaced in toks:
        nxt = (cur + (' ' if spaced and cur else '') + w) if cur else w
        if cur and ems(nxt) > room:
            out.append(cur)
            cur = w
        else:
            cur = nxt
    if cur:
        out.append(cur)
    if len(out) > lines:
        out = out[:lines]
        last = out[-1]
        while last and ems(last + '…') > room:
            last = last[:-1]
        out[-1] = last.rstrip(' -') + '…'
    return '\n'.join(out)


def _tile(t, on, open_, ready=False):
    me = t.get('me') or {}
    fg = BG if on else (WHITE if open_ else MUTED)
    mark = txt(_('READY'), 11, 'bold', GOOD if not on else '1E7A36', sp=80, j=2) if ready else None
    # (a test whose car starts damaged has no mark on its tile: a "BROKEN" label read as a broken stage, the user 12 Dec
    # 2026: "dont mention these tests with broken label ... Just mention in the description")
    # (the medal slots beside the number, at the top: under the title they ran out of the tile, 13 Dec 2026)
    title = _lines_cut((t.get('title') or '').upper(), TILE_W - 24)
    inner = col(row(txt('%02d' % (t.get('no') or 0), 40, 'bold', fg), sp(fill=1),
                    col(mark, _slots(me.get('medal')), pad=[0, 6, 0, 0], al='r'), va='t'),
                txt(title, TITLE_SZ, 'bold', '3F3F46' if on else FG2, sp=40, wrap=True),
                sp(h=1, fill=1))
    behind = licencemap.road(t.get('notes'), TILE_W, TILE_H, bg=WHITE if on else BLACK, fg=BG if on else WHITE, faint=True)
    if behind:                                   # (its own road, faint, behind the number: the button over it, see-through)
        return size(stack(img(behind, TILE_W, TILE_H),
                          btn(tab_id(TAB, 'test', t['test']), c=inner, bg='-', hov=ON_HOV if on else PANEL2,
                              foc=ON_HOV if on else None, ol=None if on else LINE2,
                              p=[12, 6, 12, 10], al='f', va='f')), w=TILE_W, h=TILE_H)
    return size(btn(tab_id(TAB, 'test', t['test']), c=inner, bg=WHITE if on else BLACK, hov=ON_HOV if on else PANEL2,
                    foc=ON_HOV if on else None, ol=None if on else LINE2, p=[12, 6, 12, 10], al='f', va='f'),
                w=TILE_W, h=TILE_H)


def _grid(tests, pick, open_, lc=None):
    """The tests as tiles: a column per country (three each), its name over it."""
    cols, seen = [], []
    for t in tests:
        r = t.get('rally') or ''
        if r not in seen:
            seen.append(r)
    for i, r in enumerate(seen):
        mine = [t for t in tests if (t.get('rally') or '') == r]
        cells = [txt(r.upper(), 15, 'bold', SOFT, sp=120, pad=[0, 0, 0, 8])]
        for j, t in enumerate(mine):
            ready = bool(lc is not None and lc.built(t['test']))
            cells.append(size(_tile(t, t['test'] == pick, open_, ready), w=TILE_W, h=TILE_H, pad=[0, 0 if j == 0 else GAP, 0, 0]))
        cols.append(size(col(*cells), w=TILE_W, pad=[0 if i == 0 else GAP, 0, 0, 0]))
    return row(*cols, va='t')


# ROAD TO PRO (CAREER's seasons: ig_careerpages.py) opens by itself, by the server's word (the user, 22 Dec 2026: "Set up
# already to run automatically from january 1st 01:00 UTC"): its `epoch`, when the first season starts. Before it, THE
# PRESEASON (the user, 21 Dec 2026: "Basically i slowly open career mode"; the server's src/careerpreseason.js): these tabs
# only, the Warm-Up rally and the shops ("Drivers do get access to money from licences, access to auction house and packs")
PRE_SUBS = (('preseason', _('WARM-UP')), ('garage', _('GARAGE')), ('dealer', _('DEALER')), ('packs', _('PACKS')), ('auctions', _('AUCTION HOUSE')),
            ('about', _('ABOUT')))


def _times(app):
    """(the server's now, the first season's start), or None: no answer yet, or CAREER closed there."""
    d = getattr(getattr(app, 'career', None), 'data', None)
    if not isinstance(d, dict) or d.get('closed'):   # (not in yet, or nothing usable)
        return None
    now, epoch = d.get('now'), d.get('epoch')
    return (now, epoch) if isinstance(now, (int, float)) and isinstance(epoch, (int, float)) else None


def preseason_on(app):
    """Is CAREER in its preseason (the server's answer: a preseason, the first season not started)?"""
    t = _times(app)
    return bool(t and app.career.data.get('preseason')) and t[0] < t[1]


def season_on(app):
    """Has the first season started (the server's answer)?"""
    t = _times(app)
    return bool(t) and t[0] >= t[1]


def open_subs(app):
    """CAREER's tabs open now: ROAD TO PRO's, the preseason's, or none (coming soon)."""
    return SUBS if season_on(app) else PRE_SUBS if preseason_on(app) else ()


def career_open(app):
    """Is there anything of CAREER's own to open (HOME's tile, the menu's)?"""
    return bool(open_subs(app))


def _shown(app, sub):
    """May this page of CAREER be shown now?"""
    return sub in ('menu', 'licences') or sub in dict(open_subs(app)) or (sub in HIDDEN_SUBS and season_on(app))


MENU_H = 520                          # CAREER's two tiles (the user, 11 Dec 2026: "2 tiles. One is Road to Pro, its locked
# and coming soon. Another one is licence")


def _pro_state(ig):
    """ROAD TO PRO's tile: (its chip's words, the chip's colour, locked), and the lines under it when it is open."""
    d = getattr(getattr(ig.app, 'career', None), 'data', None) or {}
    if preseason_on(ig.app):
        ps = d.get('preseason') or {}
        return (_('WARM-UP OPEN NOW') if ps.get('status') == 'open' else _('PRESEASON')), GOOD if ps.get('status') == 'open' else WHITE, False
    if not season_on(ig.app):
        return _('COMING SOON'), LINE2, True
    if (d.get('round') or {}).get('status') == 'open':
        return _('RALLY OPEN NOW'), GOOD, False
    return (_('YOUR SEASON') if d.get('started') else _('OPEN')), WHITE, False


def menu(ig):
    """CAREER's front: ROAD TO PRO (CAREER's seasons, ig_careerpages.py: locked, coming soon) and LICENCE (below)."""
    lc = _lc(ig)
    held = lc.current() if lc is not None else None
    w = int((PAGE_W - 24) / 2)

    # (ROAD TO PRO a real photo, the FIA Rally Star juniors on their podium: the user, 22 Dec 2026, "set some real photo
    # not the ai drawing"; LICENCES a photo too, "and add the licence rectangle on top of it": my own card, as on its page)
    def face(photo, kick, title, lines, chip_words, chip_bg, locked, card=None):
        pic = picture(photo, w, MENU_H)
        back = img(pic, w, MENU_H) if pic else size(box(None, bg=BLACK), w=w, h=MENU_H)
        veil = box(None, bg=BLACK, a=0.30)       # (its small words white: red was lost on a photo's orange)
        words = col(row(col(chip(chip_words, fg=BG if not locked else WHITE, bg=chip_bg)), sp(fill=1), card, va='t'),
                    sp(h=1, fill=1),
                    txt(kick, 16, 'bold', MUTED if locked else WHITE, sp=240, sh=True),
                    txt(title, 64, 'bold', WHITE if not locked else SOFT, sh=True),
                    *[txt(x, 18, 'semi', SOFT if not locked else MUTED, wrap=True, sh=True, pad=[0, 4, 0, 0]) for x in lines],
                    pad=[30, 24, 30, 26], al='f', va='f')
        return stack(back, veil, words)

    pro = face('press-1', _('CAREER'), _('ROAD TO PRO'),
               [_('Rally seasons with your own cars and money. Five tiers, Rookie to World.')],
               *_pro_state(ig))
    if held:
        state = _('YOUR LICENCE: %s') % held['name'].upper() + (' · ' + _('GOLD') if held.get('gold') else '')
    else:
        state = _('NO LICENCE YET: START WITH ROOKIE')
    lics = ((lc.data if lc is not None else None) or {}).get('licences') or []
    mine = next((x for x in lics if held and x['id'] == held['id']), lics[0] if lics else None)   # (none yet: Rookie's)
    lic = face(LIC_PHOTO, _('CAREER'), _('LICENCES'),
               [_('Five licences, Rookie to World: 75 short tests, one thing to learn each, a medal on every test of a licence to earn it.'), state],
               _('OPEN NOW'), WHITE, False, card=_card(ig, mine) if mine else None)
    return row(btn(tab_id(TAB, 'sub', 'pro'), c=pro, bg=BG, hov=LINE2, p=[3, 3, 3, 3], fill=1),
               sp(24),
               btn(tab_id(TAB, 'sub', 'licences'), c=lic, bg=BG, hov=ACC, p=[3, 3, 3, 3], fill=1), va='t')


def scroll_key(ig):
    """Each of CAREER's pages scrolled on its own (one opened where the last one was: seen in the game, 17 Dec 2026)."""
    m = _mem(ig)
    sub = m.get('sub', 'menu')
    # (a lot's page and a car's page scrolled apart from their lists)
    more = {'packs': ':pack' if m.get('pack') else '', 'dealer': ':car' if m.get('dcar') else '',
            'auctions': ':lot' if m.get('lot') else ''}.get(sub, '')
    return sub + more


def _place(m, sub):
    """A page's name, the old ones' too (the DEALER's counters of before: their tabs now); 'auctions:<lot>' and
    'dealer:<car>' open that lot's or that car's own page, 'dealer:pack' the PACKS."""
    sub = OLD_SUBS.get(sub, sub)
    sub, _sep, more = str(sub).partition(':')
    sub = SHOPS.get(sub, sub)
    if more:
        if sub == 'dealer' and more.startswith('pack'):
            sub = 'packs'
        elif sub == 'dealer':
            m['dcar'] = more
        elif sub == 'auctions' and more.isdigit():
            m['lot'] = int(more)
        elif sub == 'auctions':
            m['auf'], m['lot'] = more, None
    return sub


def page(ig):
    m = _mem(ig)
    sub = m['sub'] = _place(m, m.get('sub', 'menu'))
    subs = open_subs(ig.app)
    if not _shown(ig.app, sub):                  # (not open yet)
        sub = m['sub'] = 'menu'
    if sub == 'menu':
        cr = getattr(ig.app, 'career', None)
        if cr is not None:
            cr.refresh()                         # (the server says whether the preseason is on)
        return col(kicker(_('Career')), sp(h=10), menu(ig))
    if sub != 'licences':
        from . import ig_careerpages
        return ig_careerpages.page(ig, sub, subs)
    lc = _lc(ig)
    strip = row(link(tab_id(TAB, 'sub', 'menu'), '‹  ' + _('CAREER')), sp(fill=1), pad=[0, 0, 0, 12])
    head = col(kicker(_('Career')), sp(h=6), strip, pad=[0, 0, 0, 14])
    if lc is not None and lc.data and lc.data.get('licences'):
        head = None                              # (the banner says it: _hero below)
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
    blocks = row(*[size(_licence_block(x, x['id'] == sel), pad=[0 if i == 0 else LIC_GAP, 0, 0, 0])
                   for i, x in enumerate(lics)])
    head = col(strip, _hero(ig, lic))
    about = txt(lic.get('about') or '', 17, 'medium', FG2, wrap=True, pad=[0, 14, 0, 18])
    if lic.get('comingSoon'):
        return col(head, blocks, about, box(txt(_('COMING SOON. EARN THE ROOKIE LICENCE FIRST: THE NEXT LICENCES OPEN LATER.'), 22, 'bold', MUTED, sp=100),
                                            bg=BLACK, ol=LINE2, p=[24, 30, 24, 30]))
    tests = lic.get('tests') or []
    pick = m.get('test')
    if not any(t['test'] == pick for t in tests):
        pick = next((t['test'] for t in tests if not (t.get('me') or {}).get('medal')),
                    next((t['test'] for t in tests if (t.get('me') or {}).get('medal') != 'gold'), tests[0]['test']))
        m['test'] = pick
    open_ = bool(lic.get('open') or lic.get('earned'))
    if lic.get('gold'):
        progress = _('EARNED · THE GOLD LICENCE: GOLD ON EVERY TEST')
    elif lic.get('earned'):
        progress = _('EARNED · %d OF %d GOLD FOR THE GOLD LICENCE') % (lic.get('golds') or 0, lic.get('total') or 0)
    else:
        progress = _('%d OF %d WITH A MEDAL') % (lic.get('medalled', lic.get('passed')) or 0, lic.get('total') or 0)
    if not open_:
        progress += ' · ' + _('OPENS ONCE THE LICENCE BEFORE IT IS EARNED')
    left = size(col(kicker(progress, fg=GOOD if lic.get('earned') else MUTED, pad=[0, 0, 0, 12]), _grid(tests, pick, open_, lc),
                    _build_all(lc, lic, open_),
                    txt((_('A medal on every test, bronze or better, earns the licence; gold on every test, the gold licence. '
                           'Each test is short, timed from the start line to the finish line, and a run with a respawn does '
                           'not count.') if any(stage_timed(x) for x in tests) else
                         _('A medal on every test, bronze or better, earns the licence; gold on every test, the gold licence. '
                           'Each test is short: only the section after the run-up is timed, and a run with a respawn does not count.'))
                        + ' ' + _('The tests, their stages and the medal times may still change.'),
                        15, 'medium', MUTED, wrap=True, pad=[0, 16, 0, 0])), w=GRID_W)
    t = next(x for x in tests if x['test'] == pick)
    return col(head, blocks, about, row(left, sp(26), _detail(ig, t, open_), va='t'))


def _hero(ig, lic):
    """The banner: CAREER · LICENCES over a real photo (LIC_PHOTO), and the licence picked as a
    licence card: ACR DAILY · RALLY LICENCE, its emblem, its class, the holder, a square per test in its medal's
    colour, and how far (GOLD LICENCE / EARNED / LOCKED / n / 15 MEDALS)."""
    # (13 Dec 2026, the user: "make it minimalistic, black red. You rally licence should not be in the middle but on the
    # righthand side ... 'Stages by acr remixer' text is not very visible"; 22 Dec 2026: "add a photo suitable and add the
    # licence rectangle on top of it", in the red diagonal's place. The card at the right edge, every part's width fixed so
    # it can't drift; the credit in a readable grey and size)
    left_w = PAGE_W - CARD_W - 34
    pic = picture(LIC_PHOTO, PAGE_W, HERO_H, fade=False)
    back = img(pic, PAGE_W, HERO_H) if pic else size(box(None, bg=BG), w=PAGE_W, h=HERO_H)
    words = col(txt(_('CAREER'), 16, 'bold', WHITE, sp=240, sh=True),
                txt(_('LICENCES'), 76, 'bold', WHITE, sh=True),
                txt(_('ROOKIE TO WORLD  ·  75 TESTS  ·  A MEDAL ON EACH TO PASS'), 17, 'bold', SOFT, sp=220, sh=True, pad=[0, 4, 0, 0]),
                sp(h=1, fill=1),
                txt(_('Stages by ACR Remixer (hiro98 & contributors, GPL-3.0-or-later)'), 15, 'semi', SOFT, sh=True),
                pad=[34, 24, 34, 20], va='f')
    face = row(size(words, w=left_w, h=HERO_H),
               size(col(sp(h=1, fill=1), _card(ig, lic), sp(h=1, fill=1), va='f'), w=CARD_W, h=HERO_H),
               va='f')
    return size(stack(back, box(None, bg=BLACK, a=0.58), face), w=PAGE_W, h=HERO_H, pad=[0, 0, 0, 16])


def _card(ig, lic):
    tests = lic.get('tests') or []
    em = licencemap.emblem(TIER.get(lic['id'], 1), 84, fg=BG, bg='EDEDEF', fill='EDEDEF')
    band = box(row(txt(_('ACR DAILY'), 14, 'bold', WHITE, sp=220), txt('  ·  ' + _('RALLY LICENCE'), 14, 'bold', ACC_TEXT, sp=220),
                   sp(fill=1), txt(_('CLASS %s') % lic['id'][:1].upper(), 14, 'bold', WHITE, sp=220), va='c'),
               bg=BLACK, p=[18, 8, 18, 8])
    if lic.get('earned'):
        stamp, stamp_c = (_('GOLD LICENCE'), '8A6D00') if lic.get('gold') else (_('EARNED'), '1E7A36')
    elif not lic.get('open'):
        stamp, stamp_c = _('LOCKED'), '71717A'
    else:
        stamp, stamp_c = _('%d / %d MEDALS') % (lic.get('medalled', lic.get('passed')) or 0, lic.get('total') or 0), BG
    squares = row(*[size(box(None, bg=MEDAL_BG.get((t.get('me') or {}).get('medal'), 'D4D4D8'), ol='A1A1AA', olw=1),
                         w=26, h=11, pad=[0 if i == 0 else 4, 0, 0, 0]) for i, t in enumerate(tests)])
    holder = ig.app.s.get('name') if hasattr(ig.app, 's') else None
    mid = row(img(em, 84, 84) if em else sp(84),
              col(txt(_('LICENCE'), 13, 'bold', '52525B', sp=200),
                  txt((lic.get('name') or '').upper(), 36, 'bold', BG),
                  txt(_('HOLDER'), 12, 'bold', '52525B', sp=200, pad=[0, 4, 0, 0]),
                  txt(fit((holder or _('Sign in with Steam')).upper(), 220, 18)[0], 18, 'bold', BG, sp=40),
                  pad=[18, 0, 0, 0], fill=1),
              col(sp(h=1, fill=1), box(txt(stamp, 18, 'bold', stamp_c, sp=140), bg='-', ol=stamp_c, olw=2, p=[10, 3, 10, 3])), va='c')
    body = col(mid, sp(h=1, fill=1), squares, pad=[18, 12, 18, 14], va='f')
    return size(col(band, size(box(body, bg='EDEDEF'), fill=1), va='f'), w=CARD_W, h=CARD_H)


def _build_all(lc, lic, open_):
    """BUILD ALL (the user, 7 Dec 2026: "press a button and go afk"): every stage of the licence made on this PC, then
    all put into the game at once (licences.py build_all); how many are made, and where a build is."""
    made, n = lc.built_count(lic['id'])
    line = lc.batch_status() if lc.batch and lc.batch.get('lic') == lic['id'] else ''
    if lc.batching() and lc.batch.get('installing'):
        button = None                            # (they are going into the game: nothing to stop)
    elif lc.batching():
        button = btn(tab_id(TAB, 'stopall', lic['id']), _('STOP'), bg=BLACK, hov=PANEL2, fg=WHITE, sz=17, f='bold', sp=100,
                     p=[18, 9, 18, 9], ol=LINE2)
    elif made < n and open_:
        button = btn(tab_id(TAB, 'buildall', lic['id']), _('BUILD THEM IN THE APP') + '  (%d)  ›' % (n - made), bg=WHITE, hov=ACC,
                     fg=BG, hfg=WHITE, sz=17, f='bold', sp=100, p=[18, 9, 18, 9])
    else:
        button = None
    return col(row(button, sp(14) if button else None,
                   txt(line or (_('%d of %d stages made on this PC') % (made, n)), 15, 'semi',
                       WHITE if lc.batching() else MUTED, wrap=True, fill=1), va='c'),
               bar(lc.batch_fraction() or 0.0, GRID_W, 10, pad=[0, 10, 0, 0]) if lc.batching() else None,
               pad=[0, 14, 0, 0])


def _stat(label, value, **o):
    return col(kicker(label), txt(value or '–', 19, 'bold', WHITE, wrap=True), **o)


def _detail(ig, t, open_):
    a = ig.app
    lc = _lc(ig)
    w = PAGE_W - GRID_W - 26
    pic = picture(photos.for_rally(t.get('rally')) or 'tt', w, 200)
    src = ((t.get('remix') or {}).get('level') or '') + 'FullForward'    # (the game's own picture of the stage it is made from)
    photo = banner(src, w, 200, pic) if src != 'FullForward' else (banner(None, w, 200, pic) if pic else
                                                                  size(box(None, bg=PANEL2), w=w, h=200))
    over = col(row(box(txt('%02d' % (t.get('no') or 0), 30, 'bold', BG), bg=WHITE, p=[12, 0, 12, 0]),
                   box(txt((t.get('focus') or '').upper(), 16, 'bold', WHITE, sp=120), bg=BLACK, p=[14, 9, 14, 9]),
                   sp(fill=1), chip(' · '.join(x for x in ((t.get('rally') or '').upper(), (t.get('stageName') or '').upper()) if x),
                                    fg=BG, bg=WHITE), va='c'),
               sp(h=1, fill=1),
               txt((t.get('title') or '').upper(), 44, 'bold', WHITE, sh=True, wrap=True),
               pad=[22, 16, 22, 12], al='f', va='f')
    me = t.get('me') or {}
    med = t.get('medals')
    sec = t.get('section')
    stats = row(_stat(_('Car'), t.get('car'), fill=2),
                _stat(_('Conditions'), conditions(t), fill=2, pad=[20, 0, 0, 0]),
                _stat(_('Stage'), t.get('stageName'), fill=2, pad=[20, 0, 0, 0]), va='t')
    targets = []
    for k in ('gold', 'silver', 'bronze'):
        got = RANK.get(me.get('medal') or '', 0) >= RANK[k]
        targets.append(size(box(col(row(size(box(None, bg=MEDAL_BG[k]), w=12, h=12), kicker(medal_name(k), fg=SOFT, pad=[8, 0, 0, 0]),
                                         va='c'),
                                     txt(_fmt(med[k]) if med else '–', 28, 'bold', WHITE)),
                                 bg=BLACK, ol=MEDAL_BG[k] if got else LINE2, olw=2 if got else 1, p=[16, 10, 16, 10]),
                             fill=1, pad=[0 if k == 'gold' else 10, 0, 0, 0]))
    best = box(col(kicker(_('Your best'), fg='52525B'),
                   row(txt(_fmt(me.get('bestMs')) if me else '–', 28, 'bold', BG), _medal_chip(me.get('medal'), pad=[10, 0, 0, 0], va='c'),
                       va='c')),
               bg=WHITE, p=[16, 10, 16, 10])
    medals = row(*targets, size(best, fill=1, pad=[10, 0, 0, 0]))
    status = lc.status() if lc is not None and lc.test == t['test'] else ''
    last = (lc.last.get(t['test']) if lc is not None else None) or ''
    drive = primary(tab_id(TAB, 'drive', t['test']), _('DRIVE  ›')) if open_ else \
        txt(_('Earn the licence before it first.'), 17, 'semi', MUTED)
    sec = t.get('section')
    whole = stage_timed(t)                       # (timed start line to finish line: no run-up to explain, 13 Dec 2026)
    timed_m = t.get('timedM') if whole else (round(sec[1] - sec[0]) if sec else t.get('sectionM'))
    road = licencemap.road(t.get('notes'), w, 190, bg='050506', grid=True)
    heading = ((_('STAGE · %d M') if whole else _('TIMED SECTION · %d M')) % timed_m) if timed_m else ''
    legend = (row(txt(_('START'), 12, 'bold', GOOD, sp=140), sp(14), txt(_('TIMED'), 12, 'bold', WHITE, sp=140), sp(fill=1),
                  txt(_('CREST'), 12, 'bold', 'FFD60A', sp=140)) if whole else
              row(txt(_('START'), 12, 'bold', GOOD, sp=140), sp(14), txt(_('TIMED'), 12, 'bold', WHITE, sp=140), sp(14),
                  txt(_('RUN-UP / RUN-OUT: NOT TIMED'), 12, 'bold', MUTED, sp=140), sp(fill=1),
                  txt(_('CREST'), 12, 'bold', 'FFD60A', sp=140)))
    the_map = size(stack(img(road, w, 190) if road else box(None, bg='050506'),
                         col(row(sp(fill=1), txt(heading, 14, 'bold', SOFT, sp=160)),
                             sp(h=1, fill=1),
                             legend,
                             # (al='f': the rows across the map, so their spacers push the heading right and CREST
                             # apart from TIMED; without it they read "TIMEDCREST", in the game 14 Dec 2026)
                             pad=[16, 10, 16, 10], al='f', va='f')), w=w, h=190)
    pane = _mem(ig).get('pane', 'desc')
    bar = row(*[size(btn(tab_id(TAB, 'pane', k), label, bg=WHITE if pane == k else BLACK, hov=WHITE if pane == k else PANEL2,
                         foc=ON_HOV if pane == k else None,     # (the kit's red under BG's words: unreadable once clicked)
                         fg=BG if pane == k else MUTED, hfg=BG if pane == k else WHITE, sz=17, f='bold', sp=160, p=[10, 10, 10, 10],
                         al='c', ol=None if pane == k else LINE2), fill=1)
                for k, label in (('desc', _('OBJECTIVE')), ('board', _('LEADERBOARD')))])
    action = row(drive, sp(16), txt(status or last, 17, 'semi', WHITE if status else SOFT, fill=1, wrap=True), va='c',
                 pad=[0, 16, 0, 0])
    # (its car starts damaged: said in the description, under the objective, not as a banner)
    hurt = (txt(_('Your car starts this test damaged: %s.') % damage_words(t['damage']), 17, 'semi', 'FFD60A', wrap=True,
                pad=[0, 10, 0, 0]) if t.get('damage') else sp(1))
    if pane == 'board':
        b = lc.board(t['test']) if lc is not None else None
        sheet = board(b, a.s.get('steamId'), rows=10, title=_('Leaderboard'), sid='career:board')
        return col(stack(photo, over), the_map, bar, box(col(medals, size(sheet, pad=[0, 16, 0, 0]), action, pad=[22, 16, 22, 18]),
                                                         bg=BLACK, ol=LINE2), fill=1)
    info = col(txt(t.get('objective') or '', 22, 'semi', WHITE, wrap=True),
               hurt,
               txt(t.get('learn') or '', 17, 'medium', FG2, wrap=True, pad=[0, 10, 0, 0]),
               box(stats, bg='-', ol=LINE2, p=[16, 10, 16, 12], pad=[0, 16, 0, 0]),
               txt(_('PACE NOTES  ') + (t.get('notes') or ''), 15, 'bold', MUTED, sp=60, wrap=True, pad=[0, 10, 0, 0]),
               size(medals, pad=[0, 14, 0, 0]),
               action,
               txt(_('The first DRIVE makes the stage on this PC with ACR Remixer (a minute or two) and restarts the game '
                     'with it. Each test is a Single Rally Stage: RESTART after the finish for another go. Gold and silver ask for a quick, clean run; bronze for a steady one: any medal counts for the licence, gold for the gold licence.'), 14, 'medium', MUTED, wrap=True,
                   pad=[0, 12, 0, 0]),
               pad=[22, 16, 22, 18])
    return col(stack(photo, over), the_map, bar, box(info, bg=BLACK, ol=LINE2), fill=1)


def click(ig, action, arg):
    m = _mem(ig)
    lc = _lc(ig)
    from . import ig_careerpages
    if action != 'sub' and ig_careerpages.click(ig, action, arg):
        return
    if action == 'sub':
        subs = open_subs(ig.app)
        if arg == 'pro' and subs:                 # (ROAD TO PRO's first tab: NEXT RALLY, or the preseason's WARM-UP)
            arg = subs[0][0]
        elif arg == 'pro':                        # (ROAD TO PRO: locked, coming soon)
            ig.ask(_('ROAD TO PRO'), [_('Coming soon: seasons, a sponsor, a rival to beat and your own cars. Earn your licences now: '
                                        'CAREER will ask for them.')], _('LICENCE'),
                   lambda: click(ig, 'sub', 'licences'), safe=True)
            return
        if arg == 'dealer':                       # (the tab itself: the list, not the car or the lot open before)
            m['dcar'] = None
        elif arg == 'auctions':
            m['lot'] = None
        arg = _place(m, arg)
        m['sub'] = arg if _shown(ig.app, arg) else 'menu'
        cr = getattr(ig.app, 'career', None)
        if cr is not None and arg != 'licences':
            if not cr.busy:
                cr.msg = ''                       # (the last page's word: not over this one, seen in the game 17 Dec 2026)
            cr.refresh()
    elif action == 'lic':
        m['lic'], m['test'] = arg, None
    elif action == 'test':
        m['test'] = arg
    elif action == 'buildall' and lc is not None:
        ig.downloads('lic')                      # (the app's download manager: downloads.py)
    elif action == 'stopall' and lc is not None:
        lc.stop_all()
    elif action == 'pane':
        m['pane'] = 'board' if arg == 'board' else 'desc'
    elif action == 'drive' and lc is not None:
        t = lc.test_of(arg)
        if not t:
            return
        if lc.at_once(arg):                       # (nothing at stake: the page says it all already, #228)
            lc.drive(arg)
            return
        from . import ingamedrive
        words = [_('%s · %s: %s · %s · %s.') % (t.get('code'), t.get('title'), t.get('stageName'), t.get('car'), conditions(t)),
                 (_('Timed from the start line to the finish line; a respawn does not count.') if stage_timed(t) else
                  _('Only the section after the run-up is timed; a respawn does not count.')),
                 _('Its stage is made on this PC by ACR Remixer the first time (a minute or two), then the game restarts '
                   'with it in.') if not ingamedrive.ready(ig.app) else
                 _('If its stage is not in the running game yet, the game restarts with it in.')]
        ig.ask(t.get('code') or _('LICENCE'), words, _('DRIVE'), lambda: lc.drive(arg), safe=True)
