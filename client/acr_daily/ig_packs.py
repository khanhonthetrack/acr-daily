"""CAREER's STORE in the game (docs/career.md, The store; server src/careerpacks.js): the three packs, an opening (the pack
drops in, shakes, bursts, its cards fly out face down and are turned one by one), the cards themselves, and what is in hand.

The user, 17 Dec 2026: "Design the packs and the cards. You should take inspiration from EA SPORTS FC/FIFA Packs ...
Otherwise the packs look lame". So a card is a player card for a car: its rating big in the corner, its class and its
maker's badge under it, the game's own picture of the car across it, its name, and six numbers that are the car's own (its
engine, gearbox and radiator, the rallies it has driven, its kilometres, its worth). Its metal says what it is: bronze worn,
silver in good shape, gold new, black and gold ex-works, rust a wreck, violet a car from a tier above, ivory a World car.
The frames, packs and pictures are drawn for ACR Daily (tools/career_art/packs.cjs), the movement is the mod's (appui.lua
anim_tick: a node's `an`)."""
import os

from .career import eur
from .i18n import _
from .ingamekit import (BAD, BG, FG2, LINE2, MUTED, PANEL2, SOFT, WHITE, box, btn, chip, col, empty,
                        img, kicker, primary, quiet, row, size, sp, stack, tab_id, txt)

TAB = 'career'
DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'careerart', 'packs')
PAGE_W = 1826                           # (as ig_careerpages: the page less its scroll bar)
CW, CH = 330, 470                       # a card as it is drawn (packs.cjs), every place on it in these units
STAGE_W, STAGE_H = PAGE_W, 866
PACK_C = {'bronze': 'E9A86B', 'silver': 'DDE5F0', 'gold': 'FFD84A'}
GRADE_C = {'common': 'C5CDD9', 'rare': '7CC4FF', 'epic': 'D68BFF'}
GRADE = {'common': _('COMMON'), 'rare': _('RARE'), 'epic': _('EPIC')}
STATE = {'new': _('BRAND NEW'), 'wreck': _('WRECK'), 'worn': _('WORN'), 'good': _('GOOD SHAPE'), 'works': _('EX-WORKS')}
NAME = {'cash': _('CASH'), 'garage': _('GARAGE'), 'service': _('SERVICE PARK'), 'truck': _('RECOVERY TRUCK'), 'dealer': _('SHOWROOM'),
        'borrow': _('HISTORIC CAR'), 'contract': _('BETTER CONTRACT'), 'car': _('A CAR')}
TIERS = ('rookie', 'club', 'national', 'continental', 'world')
# a car's name as a card has room for it (its maker's badge is over it)
SHORT = {'AlfaRomeoGTA1300': 'ALFA GTA 1300', 'MiniCooperS1275': 'MINI COOPER S', 'AlpineA110': 'ALPINE A110', 'AudiQuattroGr4': 'QUATTRO GR.4',
         'Fiat124Abarth': 'FIAT 124 ABARTH', 'Fiat131Abarth': 'FIAT 131 ABARTH', 'LanciaFulviaHF': 'FULVIA HF', 'LanciaStratosHF': 'STRATOS HF',
         'LanciaRally037Evo2': 'LANCIA 037 EVO2', 'LanciaDeltaS4': 'DELTA S4', 'LanciaDeltaS4Evo2': 'DELTA S4 EVO2', 'LanciaDeltaIntegraleEvo': 'DELTA INTEGRALE',
         'SubaruImprezaS3': 'IMPREZA S3', 'Peugeot306IIMaxiKitCar': '306 MAXI', 'Peugeot206': '206 WRC', 'CitroenXsaraWRC': 'XSARA WRC',
         'VWPoloGTIR5': 'POLO GTI R5', 'HyundaiI20NRally2': 'I20 N RALLY2', 'SkodaFabiaRSRally2': 'FABIA RS RALLY2', 'Peugeot208Rally4': '208 RALLY4'}
DARK = '1B1206'                         # (the words on the light metals)
# a card's metal: (its top words, its quiet ones)
INK = {'bronze': (DARK, '4A2A10'), 'silver': ('12161D', '3A4452'), 'gold': (DARK, '5A3D05'), 'icon': (DARK, '6B5220')}


def pic(name):
    """One of the STORE's pictures, or None (an app without it: the words are drawn all the same)."""
    for ext in ('.png', '.jpg'):
        p = os.path.join(DIR, name + ext)
        if os.path.isfile(p):
            return p
    return None


def _n(n, one, many):
    return (one if n == 1 else many) % n


def words(c, m=1):
    """What a card that isn't a car says: (its big words, what it does). m: the tier's, for a card of the rules (its € before
    the tier)."""
    k, pct, left = c.get('kind'), c.get('pct') or 100, c.get('left') or 0
    if k == 'cash':
        return eur((c.get('amount') or 0) * m), _('Yours at once.')
    if k in ('garage', 'dealer'):
        return _('-%d %%') % pct, (_('Off your garage repairs, until it has saved you %s.') if k == 'garage' else
                                   _('Off new cars at the showroom, until it has saved you %s.')) % eur(left * m)
    if k == 'service':
        return _('%d MIN') % left, _('The first minutes of repairs at your next Service Parks cost nothing.')
    if k == 'truck':
        return _('FREE'), _('Your next retirement\'s truck costs nothing.') if left == 1 else _('The trucks of your next %d retirements cost nothing.') % left
    if k == 'borrow':
        return _('FREE'), _('The next off-week event in a borrowed historic car costs nothing to start.') if left == 1 else \
            _('The next %d off-week events in a borrowed historic car cost nothing to start.') % left
    return '+%d %%' % pct, _('On all your sponsor pays, for the next rally you start and finish.') if left == 1 else \
        _('On all your sponsor pays, for the next %d rallies you start and finish.') % left


def brief(c):
    """What a card does, as it has room for it on its face."""
    k, left = c.get('kind'), c.get('left') or 0
    if k == 'cash':
        return _('In your account.')
    if k in ('garage', 'dealer'):
        return (_('Garage bills. Saves up to %s.') if k == 'garage' else _('New cars. Saves up to %s.')) % eur(left)
    if k == 'service':
        return _('Free repairs at your next Service Parks.')
    if k == 'truck':
        return _n(left, _('Your next %d recovery truck.'), _('Your next %d recovery trucks.'))
    if k == 'borrow':
        return _n(left, _('Borrowed for %d off-week event.'), _('Borrowed for %d off-week events.'))
    return _n(left, _('Sponsor pay, your next %d rally.'), _('Sponsor pay, your next %d rallies.'))


def skin(c):
    """The frame of a card: a car's by what it is, another's by its grade."""
    if c.get('kind') != 'car':
        return c.get('grade') if c.get('grade') in GRADE else 'common'
    st = c.get('state')
    if st == 'wreck':
        return 'wreck'
    if (c.get('up') or 0) > 0:                   # (a tier above the driver's: the jackpot)
        return 'icon' if c.get('tier') == 'world' else 'hero'
    return {'new': 'gold', 'works': 'works', 'good': 'silver'}.get(st, 'bronze')


def of_car(x, tier=None):
    """A car of the garage or the auction house as a card: what it is now."""
    cond = x.get('condition') or {}
    lives = [v for v in cond.values() if isinstance(v, (int, float))]
    low = min(lives) if lives else 100
    new = not lives and not (x.get('rounds') or 0)
    state = 'works' if x.get('origin') == 'works' else 'wreck' if low < 40 else 'new' if new else 'good' if low >= 85 else 'worn'
    return {'kind': 'car', 'car': x.get('car'), 'name': x.get('name'), 'cls': x.get('cls'), 'state': state, 'condition': cond, 'rating': x.get('rating'),
            'rounds': x.get('rounds') or 0, 'km': x.get('km') or 0, 'guide': x.get('value') or x.get('guide') or 0}


# ---------------------------------------------------------------------- a card
def card(c, w=CW, key=None, walk=False):
    """A card face up, w wide. key: its movement's id (turned over as it comes: the mod plays it once); walk: a car's, its
    parts coming in one after the other."""
    k = w / float(CW)
    h = int(round(CH * k))
    sk = skin(c)
    ink, dim = INK.get(sk, (WHITE, 'D4D4D8'))
    car = c.get('kind') == 'car'

    def u(x):
        return int(round(x * k))

    def at(x, y, n, **o):
        return dict(n, pad=[u(x), u(y), 0, 0], al='l', va='t', **o)

    def centred(y, words_, sz, fg, f='bold', wrap=False, x=24, **o):
        return at(x, y, size(txt(words_, max(9, u(sz)), f, fg, j=1, wrap=wrap, sh=fg == WHITE), w=u(CW - 2 * x)), **o)

    def come(name, d, frames):
        return {'an': {'id': '%s:%s' % (key, name), 'd': d, 'k': frames}} if key and walk else {}
    f = pic('card-%s' % sk)
    parts = [img(f, w, h) if f else size(box(None, bg=PANEL2, ol=GRADE_C.get(c.get('grade'), LINE2), olw=2), w=w, h=h)]
    if car:
        cond = c.get('condition') or {}
        parts.append(at(6, 108, img('ue:car:%s' % c.get('car'), u(318), u(179)) if c.get('car') else sp(u(318), u(179)),
                        **come('car', 0.30, [[0, {'x': u(150), 'o': 0}], [0.45, {'x': 0, 'o': 1}, 'back']])))
        parts.append(at(34, 34, txt('%d' % (c.get('rating') or 0), u(54), 'bold', ink),
                        **come('ovr', 0.62, [[0, {'s': 2.4, 'o': 0}], [0.28, {'s': 1, 'o': 1}, 'back']])))
        parts.append(at(36, 104, txt((c.get('cls') or '').upper().replace('RALLY2/R5', 'RALLY2'), u(16), 'bold', dim), **come('cls', 0.75, [[0, {'o': 0}], [0.2, {'o': 1}]])))
        parts.append(at(36, 128, img('ue:brand:%s' % c.get('car'), u(34), u(34)) if c.get('car') else sp(u(34), u(34)), **come('brand', 0.8, [[0, {'o': 0}], [0.2, {'o': 1}]])))
        parts.append(at(150, 50, size(txt(STATE.get(c.get('state'), ''), u(16), 'bold', ink, j=2), w=u(140)), **come('st', 0.85, [[0, {'o': 0}], [0.2, {'o': 1}]])))
        parts.append(centred(281, SHORT.get(c.get('car')) or (c.get('name') or '').upper(), 26, WHITE, **come('name', 0.7, [[0, {'y': u(14), 'o': 0}], [0.25, {'y': 0, 'o': 1}]])))
        nums = [(a, '%d' % round(cond.get(p, 100)), BAD if cond.get(p, 100) < 40 else WHITE) for p, a in (('Engine', _('ENG')), ('GearBox', _('GBX')), ('Radiator', _('RAD')))]
        km = c.get('km') or 0
        nums += [(_('RAL'), '%d' % (c.get('rounds') or 0), WHITE), (_('KM'), '%d' % km if km < 1000 else '%.1fK' % (km / 1000.0), WHITE)]
        cw = 52
        parts.append(at(35, 332, row(*[size(col(txt(a, u(13), 'bold', 'D4D4D8', j=1, al='f'), txt(b, u(21), 'bold', fg, j=1, al='f', sh=True)), w=u(cw)) for a, b, fg in nums]),
                        **come('stats', 0.9, [[0, {'y': u(12), 'o': 0}], [0.25, {'y': 0, 'o': 1}]])))
        parts.append(centred(396, _('WORTH %s') % eur(c.get('guide')), 15, 'E4E4E7'))
    else:
        big, what = words(c)[0], brief(c)
        p = pic('icon-%s' % c.get('kind'))
        parts.append(at(48, 108, img(p, u(234), u(180)) if p else sp(u(234), u(180)), **come('car', 0.25, [[0, {'s': 0.4, 'o': 0}], [0.4, {'s': 1, 'o': 1}, 'back']])))
        parts.append(at(34, 48, txt(big, u(46 if len(big) < 7 else 38), 'bold', ink, sh=True)))
        parts.append(centred(282, NAME.get(c.get('kind'), ''), 25, WHITE))
        parts.append(centred(333, what, 16, 'F4F4F5', 'semi', wrap=True, x=40))
        parts.append(centred(398, GRADE.get(c.get('grade'), ''), 14, GRADE_C.get(c.get('grade'), WHITE)))
    n = size(stack(*[p for p in parts if p]), w=w, h=h)
    if key:
        n['an'] = {'id': key, 'k': [[0, {'sx': 0.0}], [0.22, {'sx': 1.0}, 'out'], [0.30, {'s': 1.06}], [0.46, {'s': 1.0}]]}
    return n


def back(pack, w=CW):
    f = pic('back-%s' % pack)
    h = int(round(CH * w / float(CW)))
    return img(f, w, h) if f else size(box(txt('?', 90, 'bold', WHITE, j=1), bg=BG, ol=PACK_C.get(pack, WHITE), olw=2), w=w, h=h)


# ---------------------------------------------------------------------- an opening
T_BURST = 2.05                          # (seconds from its start: the pack dropped, shaken, gone; then its cards)


def opening(st, m, free=0):
    """The pack on the table: None when there is none. The whole of it is one tree: the mod plays it (drop, shake, burst, the
    cards flying out), a card turned is a new tree with that card face up."""
    last = st.get('last') or {}
    if not last or m.get('pack') != last.get('id'):
        return None
    pack, cards = last.get('pack') or 'gold', last.get('cards') or []
    turned = m.setdefault('turned', [])
    pid = 'pk%s' % last.get('id')
    n = len(cards)
    gap = 24 if n < 5 else 18
    cw = CW if n < 5 else 328
    x0 = (STAGE_W - n * cw - (n - 1) * gap) // 2
    y0 = 196
    cx = STAGE_W // 2

    def at(x, y, node, **o):
        return dict(node, pad=[int(x), int(y), 0, 0], al='l', va='t', **o)
    best = max([('common', 'rare', 'epic').index(c.get('grade')) for c in cards if c.get('grade') in GRADE] or [0])
    ray = pic('burst-%s' % ('epic' if best == 2 and pack != 'gold' else 'gold' if pack == 'gold' else 'rare'))
    layers = [img(pic('stage'), STAGE_W, STAGE_H) if pic('stage') else size(box(None, bg='08090C'), w=STAGE_W, h=STAGE_H)]
    if ray:
        layers.append(at(cx - 480, 430 - 480, img(ray, 960, 960), an={'id': pid + ':burst', 'k': [
            [0, {'s': 0.2, 'o': 0, 'a': 0}], [0.7, {'o': 0}], [T_BURST - 0.15, {'s': 0.75, 'o': 0.55, 'a': 8}], [T_BURST + 0.1, {'s': 1.9, 'o': 1, 'a': 12}, 'out'],
            [T_BURST + 1.1, {'s': 1.5, 'o': 0.0, 'a': 30}]]}))
    pp = pic('pack-%s' % pack)
    if pp:
        shake = [[0.75 + i * 0.075, {'a': (1 if i % 2 else -1) * (0.8 + i * 0.42), 'x': (1 if i % 2 else -1) * (1 + i * 0.55)}, 'io'] for i in range(16)]
        layers.append(at(cx - 200, 110, img(pp, 400, 589), an={'id': pid + ':pack', 'k': [
            [0, {'y': -760, 's': 1.15, 'o': 1, 'a': -7, 'x': 0}], [0.42, {'y': 0, 'a': 2, 's': 1.0}, 'in'], [0.52, {'y': -26, 'a': 0}], [0.64, {'y': 0}, 'in'], *shake,
            [T_BURST - 0.1, {'s': 1.1, 'o': 1}], [T_BURST + 0.14, {'s': 1.9, 'o': 0}, 'out']]}))
    for i, c in enumerate(cards):
        x = x0 + i * (cw + gap)
        on = i in turned
        if c.get('grade') == 'epic' and pic('burst-epic'):        # (an epic card glows, face down too)
            layers.append(at(x + cw / 2 - 330, y0 + 230 - 330, img(pic('burst-epic'), 660, 660), an={'id': '%s:glow%d' % (pid, i), 'd': T_BURST + 0.7, 'k': [
                [0, {'s': 0.5, 'o': 0}], [0.8, {'s': 0.85, 'o': 0.5 if on else 0.32}]]}))
        fly = {'id': '%s:fly%d' % (pid, i), 'd': T_BURST + 0.05 + i * 0.11, 'k': [
            [0, {'x': cx - x - cw / 2, 'y': 60, 's': 0.25, 'a': (i - (n - 1) / 2.0) * 22, 'o': 0}], [0.08, {'o': 1}], [0.55, {'x': 0, 'y': 0, 's': 1, 'a': 0}, 'back']]}
        if on:
            layers.append(at(x, y0, card(c, cw, key='%s:c%d' % (pid, i), walk=True)))
        else:
            layers.append(dict(at(x, y0, size(btn(tab_id(TAB, 'turn', str(i)), c=back(pack, cw), bg='-', hov='-', foc='FFFFFF33', p=[0, 0, 0, 0]), w=cw)), an=fly))
    done = all(i in turned for i in range(n))
    layers.append(at(40, 30, col(txt(_('%s PACK') % (last.get('pack') or '').upper(), 44, 'bold', PACK_C.get(pack, WHITE), sh=True),
                                 dict(txt(_('It is all yours.') if done else _('Turn your cards.'), 19, 'semi', SOFT, sh=True),
                                      an={'id': pid + ':say', 'd': T_BURST + 0.9, 'k': [[0, {'o': 0}], [0.3, {'o': 1}]]}))))
    again = next((p for p in st.get('packs') or [] if p.get('key') == pack), None)
    if again and (again.get('price') or 0) > free:
        again = None
    layers.append(dict(row(primary(tab_id(TAB, 'packdone', '1'), _('DONE'), sz=20, p=[34, 11, 34, 11]) if done else
                           primary(tab_id(TAB, 'turn', 'all'), _('TURN THEM ALL'), sz=18, p=[28, 10, 28, 10]),
                           sp(14) if done and again else None,
                           quiet(tab_id(TAB, 'pack', pack), _('ANOTHER  ·  %s') % eur(again['price']), sz=18, p=[24, 11, 24, 11], bg=BG) if done and again else None),
                       al='c', va='b', pad=[0, 0, 0, 44], an={'id': pid + ':go', 'd': T_BURST + 1.0, 'k': [[0, {'o': 0}], [0.3, {'o': 1}]]}))
    return size(stack(*layers), w=STAGE_W, h=STAGE_H, clip=True)


# ---------------------------------------------------------------------- the cards in hand
def hand(perks, w, n=None):
    """The cards in hand, each a small picture and what is left of it."""
    out = []
    for i, p in enumerate(perks[:n] if n else perks):
        big, what = words(p)
        pp = pic('icon-%s' % p.get('kind'))
        out.append(row(size(box(img(pp, 78, 60) if pp else sp(78, 60), bg='0B0C10', ol=GRADE_C.get(p.get('grade'), LINE2), p=[8, 6, 8, 6]), w=96, va='c'), sp(14),
                       size(col(row(txt(NAME.get(p.get('kind'), ''), 17, 'bold', WHITE), sp(10), txt(big, 17, 'bold', GRADE_C.get(p.get('grade'), WHITE))),
                                txt(what, 14, 'medium', FG2, wrap=True)), w=w - 96 - 14, va='c'), pad=[0, 0 if i == 0 else 10, 0, 0]))
    return out


def tile(d, w):
    """The way into the STORE: its three packs, what they cost (NEXT RALLY and GARAGE)."""
    st = d.get('store') or {}
    h = 150
    prices = [p.get('price') or 0 for p in st.get('packs') or []]
    arts = [dict(img(pic('pack-%s' % k), 112, 165), pad=[x, y, 0, 0], al='l', va='t') for k, x, y in (('bronze', w - 318, 26), ('silver', w - 226, 14), ('gold', w - 134, 4))
            if pic('pack-%s' % k)]
    face = stack(size(box(None, bg='0D0E12'), w=w - 4, h=h), *arts,
                 dict(col(kicker(_('bronze, silver, gold')), txt(_('THE STORE  ›'), 32, 'bold', WHITE),
                          txt(_('Packs from %s') % eur(min(prices or [0])), 16, 'semi', PACK_C['gold'])), pad=[22, 26, 0, 0], al='l', va='t'))
    return size(btn(tab_id(TAB, 'sub', 'store'), c=size(face, w=w - 4, h=h, clip=True), bg=PANEL2, hov=LINE2, foc=WHITE, ol=LINE2, p=[2, 2, 2, 2]), w=w)


# ---------------------------------------------------------------------- the STORE
def store(d, m, tier, panel, head):
    """The page: an opening when there is one on the table; else the three packs, the cards in hand, what can be in them."""
    st = d.get('store') or {}
    table = opening(st, m, (d.get('me') or {}).get('spendable') or 0)
    if table:
        return table
    rules = (d.get('rules') or {}).get('store') or {}
    info = {p['key']: p for p in rules.get('packs') or []}
    free = (d.get('me') or {}).get('spendable') or 0
    cw, ch, gap = (PAGE_W - 2 * 20) // 3, 560, 20
    tiles = []
    for i, p in enumerate(st.get('packs') or []):
        r, colour = info.get(p['key']) or {}, PACK_C.get(p['key'], WHITE)
        short = (p.get('price') or 0) - free
        act = box(txt(_('%s SHORT') % eur(short), 18, 'bold', MUTED), ol=LINE2, p=[20, 10, 20, 10]) if short > 0 else \
            primary(tab_id(TAB, 'pack', p['key']), _('OPEN  ·  %s') % eur(p.get('price')), sz=20, p=[24, 10, 24, 10])
        car = round(100 * (r.get('car') or 0))
        odds = [(_('A car'), _('ALWAYS') if car >= 100 else '%d %%' % car, WHITE)] + \
               [(GRADE[g], '%d %%' % ((r.get('odds') or {}).get(g) or 0), GRADE_C[g]) for g in ('common', 'rare', 'epic')]
        art = pic('pack-%s' % p['key'])
        side = cw - 336
        words_ = size(col(txt((p.get('name') or '').upper(), 50, 'bold', colour, sh=True), txt(_('%d CARDS') % (r.get('cards') or 0), 18, 'bold', SOFT, sp=80),
                          sp(h=22), *[row(txt(a, 16, 'semi', FG2, fill=1), txt(b, 19, 'bold', fg), pad=[0, 0 if j == 0 else 7, 0, 0]) for j, (a, b, fg) in enumerate(odds)],
                          txt(_('One is rare or better.') if r.get('sure') else ' ', 14, 'medium', MUTED, wrap=True, pad=[0, 10, 0, 0])), w=side)
        shine = pic('burst-%s' % ('gold' if p['key'] == 'gold' else 'rare'))
        tiles.append(size(stack(size(box(None, bg='0D0E12', ol=LINE2), w=cw, h=ch),
                                dict(img(shine, 520, 520), pad=[-90, 20, 0, 0], al='l', va='t', an={'id': 'st:%s' % p['key'], 'loop': True, 'k': [
                                    [0, {'o': 0.16, 'a': 0}], [3, {'o': 0.30}, 'io'], [6, {'o': 0.16}, 'io']]}) if shine else None,
                                dict(img(art, 320, 472), pad=[8, 18, 0, 0], al='l', va='t', an={'id': 'fl:%s' % p['key'], 'loop': True, 'd': i * 0.5, 'k': [
                                    [0, {'y': 0, 'a': -0.6}], [2.4, {'y': -9, 'a': 0.6}, 'io'], [4.8, {'y': 0, 'a': -0.6}, 'io']]}) if art else None,
                                dict(words_, pad=[322, 34, 0, 0], al='l', va='t'),
                                dict(row(act), al='l', va='b', pad=[322, 0, 0, 34])), w=cw, h=ch, clip=True, pad=[0 if i == 0 else gap, 0, 0, 0]))
    top = row(col(txt(_('OPEN A PACK'), 40, 'bold', WHITE), txt(_('Any car of the game, new, used or a wreck. Money off your bills. A better contract. A gamble, for fun: a pack gives '
                                                                  'back less than it costs on average.'), 17, 'medium', FG2)),
              sp(fill=1), col(kicker(_('free to spend')), txt(eur(free), 36, 'bold', WHITE), al='r'), va='c', pad=[0, 0, 0, 14])
    perks = st.get('perks') or []
    LW, RW = 1150, 656
    mine = panel(head(_('your cards')), *(hand(perks, RW - 44) or [empty(_('None yet. A card works by itself, at the next bill or rally it is for.'))]), w=RW)
    each = (LW - 44 - 2 * 20) // 3
    mult = tier.get('m') or 1
    cols = []
    for i, g in enumerate(('common', 'rare', 'epic')):
        lines = []
        for c in (rules.get('cards') or {}).get(g) or []:
            big, what = words(c, mult)
            pp = pic('icon-%s' % c.get('kind'))
            lines.append(row(img(pp, 52, 40, va='c') if pp else None, sp(10), size(col(txt(NAME.get(c.get('kind'), '') + '  ·  ' + big, 16, 'bold', WHITE),
                                                                                     txt(what, 13, 'medium', MUTED, wrap=True)), w=each - 62), pad=[0, 12, 0, 0]))
        cols.append(size(col(chip(GRADE[g], fg=BG, bg=GRADE_C[g], al='l'), *lines), w=each, pad=[0 if i == 0 else 20, 0, 0, 0]))
    cars = rules.get('cars') or {}
    state, tiers = cars.get('state') or {}, (d.get('rules') or {}).get('tiers') or []
    odds = '  ·  '.join('%s %g %%' % (t['name'], x) for t, x in zip(tiers, (cars.get('tier') or {}).get(st.get('tier')) or []))
    inside = panel(head(_('what can be in them')), row(*cols),
                   txt(_('The car is any of the game\'s, modern or historic evenly. New %d %%, used %d %%, a wreck %d %%. Its tier: %s.') % (
                       state.get('new') or 0, sum(state.get(k) or 0 for k in ('works', 'good', 'worn')), state.get('wreck') or 0, odds),
                       15, 'semi', SOFT, wrap=True, pad=[0, 18, 0, 0]),
                   txt(_('Race it if it is of your class, keep it, mend it or sell it.'), 15, 'medium', FG2, wrap=True, pad=[0, 4, 0, 0]), w=LW)
    return col(top, row(*tiles), row(inside, sp(20), mine, pad=[0, 18, 0, 0]))

