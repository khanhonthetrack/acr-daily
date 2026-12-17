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
import random
import time

from . import settings
from .career import eur
from .i18n import _
from .ingamekit import (BAD, BG, FG2, LINE2, MUTED, PANEL2, SOFT, WHITE, box, btn, chip, col, empty,
                        img, kicker, primary, quiet, row, size, sp, stack, tab_id, txt)

TAB = 'career'
DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'careerart', 'packs')
PAGE_W = 1826                           # (as ig_careerpages: the page less its scroll bar)
CW, CH = 330, 470                       # a card as it is drawn (packs.cjs), every place on it in these units
SMALL = 280                             # narrower than this, a card says less, bigger (the page says the rest beside it)
STAGE_W, STAGE_H = PAGE_W, 866
PACK_C = {'bronze': 'E9A86B', 'silver': 'DDE5F0', 'gold': 'FFD84A'}
GRADE_C = {'common': 'C5CDD9', 'rare': '7CC4FF', 'epic': 'D68BFF'}
GRADE = {'common': _('COMMON'), 'rare': _('RARE'), 'epic': _('EPIC')}
STATE = {'new': _('BRAND NEW'), 'wreck': _('WRECK'), 'worn': _('WORN'), 'good': _('GOOD SHAPE'), 'works': _('EX-WORKS')}
NAME = {'cash': _('CASH'), 'garage': _('GARAGE'), 'service': _('SERVICE PARK'), 'truck': _('RECOVERY TRUCK'), 'dealer': _('DEALER'),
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
                                   _('Off new cars at the dealer, until it has saved you %s.')) % eur(left * m)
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
    # (a wreck by what drives it: a retirement smashes the bodywork and the lights of a car that is sound under them)
    core = min(cond.get(p, 100) for p in ('Engine', 'GearBox', 'Radiator'))
    new = not lives and not (x.get('rounds') or 0)
    state = 'works' if x.get('origin') == 'works' else 'wreck' if core < 40 else 'new' if new else 'good' if low >= 85 else 'worn'
    return {'kind': 'car', 'car': x.get('car'), 'name': x.get('name'), 'cls': x.get('cls'), 'state': state, 'condition': cond, 'rating': x.get('rating'),
            'rounds': x.get('rounds') or 0, 'km': x.get('km') or 0, 'guide': x.get('value') or x.get('guide') or 0}


# ---------------------------------------------------------------------- a card
def card(c, w=CW, key=None, walk=False, d0=0.0):
    """A card face up, w wide. key: its movement's id (turned over as it comes: the mod plays it once); walk: a car's, its
    parts coming in one after the other; d0: all of it that much later. Every word has its own room (the user, 17 Dec 2026:
    "Some cards have overlapping text"; test_ig_careerpages measures them): the picture between the top words and the name,
    the frame's line under the name; a SMALL one without the five numbers, unreadable at that size."""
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
        return {'an': {'id': '%s:%s' % (key, name), 'd': d + d0, 'k': frames}} if key and walk else {}
    f = pic('card-%s' % sk)
    parts = [img(f, w, h) if f else size(box(None, bg=PANEL2, ol=GRADE_C.get(c.get('grade'), LINE2), olw=2), w=w, h=h)]
    if car:
        cond = c.get('condition') or {}
        small = w < SMALL
        parts.append(at(6, 108 if small else 112, img('ue:car:%s' % c.get('car'), u(318), u(179)) if c.get('car') else sp(u(318), u(179)),
                        **come('car', 0.30, [[0, {'x': u(150), 'o': 0}], [0.45, {'x': 0, 'o': 1}, 'back']])))
        parts.append(at(34, 22 if small else 25, txt('%d' % (c.get('rating') or 0), u(58 if small else 52), 'bold', ink),
                        **come('ovr', 0.62, [[0, {'s': 2.4, 'o': 0}], [0.28, {'s': 1, 'o': 1}, 'back']])))
        parts.append(at(36, 104 if small else 99, txt((c.get('cls') or '').upper().replace('RALLY2/R5', 'RALLY2'), u(20 if small else 16), 'bold', dim), **come('cls', 0.75, [[0, {'o': 0}], [0.2, {'o': 1}]])))
        parts.append(at(255, 78, img('ue:brand:%s' % c.get('car'), u(36), u(36)) if c.get('car') else sp(u(36), u(36)), **come('brand', 0.8, [[0, {'o': 0}], [0.2, {'o': 1}]])))
        parts.append(at(130, 46 if small else 49, size(txt(STATE.get(c.get('state'), ''), u(20 if small else 16), 'bold', ink, j=2), w=u(161)), **come('st', 0.85, [[0, {'o': 0}], [0.2, {'o': 1}]])))
        parts.append(centred(282 if small else 285, SHORT.get(c.get('car')) or (c.get('name') or '').upper(), 27 if small else 26, WHITE, **come('name', 0.7, [[0, {'y': u(14), 'o': 0}], [0.25, {'y': 0, 'o': 1}]])))
        nums = [(a, '%d' % round(cond.get(p, 100)), BAD if cond.get(p, 100) < 40 else WHITE) for p, a in (('Engine', _('ENG')), ('GearBox', _('GBX')), ('Radiator', _('RAD')))]
        km = c.get('km') or 0
        nums += [(_('RAL'), '%d' % (c.get('rounds') or 0), WHITE), (_('KM'), '%d' % km if km < 1000 else '%.1fK' % (km / 1000.0) if km < 9950 else '%dK' % round(km / 1000.0), WHITE)]
        cw = 53
        if not small:
            parts.append(at(32, 332, row(*[size(col(txt(a, u(13), 'bold', 'D4D4D8', j=1, al='f'), txt(b, u(20), 'bold', fg, j=1, al='f', sh=True)), w=u(cw)) for a, b, fg in nums]),
                            **come('stats', 0.9, [[0, {'y': u(12), 'o': 0}], [0.25, {'y': 0, 'o': 1}]])))
        if small:
            parts.append(centred(336, _('WORTH'), 17, 'E4E4E7'))
        parts.append(centred(*((358, eur(c.get('guide')), 30, WHITE) if small else (398, _('WORTH %s') % eur(c.get('guide')), 15, 'E4E4E7')), **come('worth', 0.95, [[0, {'o': 0}], [0.25, {'o': 1}]])))
    else:
        big, what = words(c)[0], brief(c)
        p = pic('icon-%s' % c.get('kind'))
        parts.append(at(67, 108, img(p, u(196), u(151)) if p else sp(u(196), u(151)), **come('car', 0.25, [[0, {'s': 0.4, 'o': 0}], [0.4, {'s': 1, 'o': 1}, 'back']])))
        parts.append(at(34, 40, txt(big, u(44 if len(big) < 7 else 36), 'bold', ink, sh=True)))
        parts.append(centred(285, NAME.get(c.get('kind'), ''), 25, WHITE))
        parts.append(centred(333, what, 16, 'F4F4F5', 'semi', wrap=True, x=40))
        parts.append(centred(398, GRADE.get(c.get('grade'), ''), 14, GRADE_C.get(c.get('grade'), WHITE)))
    n = size(stack(*[p for p in parts if p]), w=w, h=h)
    if key:
        n['an'] = {'id': key, 'd': d0, 'k': [[0, {'sx': 0.0}], [0.22, {'sx': 1.0}, 'out'], [0.30, {'s': 1.06}], [0.46, {'s': 1.0}]]}
    return n


def back(pack, w=CW):
    f = pic('back-%s' % pack)
    h = int(round(CH * w / float(CW)))
    return img(f, w, h) if f else size(box(txt('?', 90, 'bold', WHITE, j=1), bg=BG, ol=PACK_C.get(pack, WHITE), olw=2), w=w, h=h)


# ---------------------------------------------------------------------- an opening
SOUNDS = os.path.join(DIR, 'sounds')
WALK_S = 3.5                            # a car's walk-out (its tier, what it is, its rating, the car), then its card


def sound(app, name):
    """One of the opening's sounds (tools/career_art/sounds.py: made for it), unless it is off (its button on the opening)."""
    if not (getattr(app, 's', None) or {}).get('packSound', True):
        return
    p = os.path.join(SOUNDS, name + '.wav')
    if not os.path.isfile(p):
        return
    try:
        import winsound
        winsound.PlaySound(p, winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_NODEFAULT)
    except Exception:                                # (no sound card, not Windows: a silent opening)
        pass


def opened(ig, m, last):
    """A pack just bought: on the table, closed."""
    m['pack'], m['turned'], m['torn'], m['walk'] = (last or {}).get('id'), [], False, None
    sound(ig.app, 'drop')


def click(ig, m, st, action, arg):
    """The opening's clicks: the pack torn, a card turned, all of them, a walk-out skipped, the sound on or off."""
    last = st.get('last') or {}
    cards = last.get('cards') or []
    turned = m.setdefault('turned', [])
    if action == 'tear':
        if not m.get('torn'):
            m['torn'] = True
            sound(ig.app, 'open-%s' % (last.get('pack') or 'gold'))
    elif action == 'turn':
        new = [i for i in (range(len(cards)) if arg == 'all' else [int(arg)] if str(arg).isdigit() else []) if i < len(cards) and i not in turned]
        turned += new
        car = next((i for i in new if cards[i].get('kind') == 'car'), None)
        if car is not None:
            m['walk'] = {'i': car, 't': time.monotonic(), 'd': 0.5 if len(new) > 1 else 0.0}
            sound(ig.app, 'walk')
        elif new:
            sound(ig.app, 'epic' if any(cards[i].get('grade') == 'epic' for i in new) else 'turn')
    elif action == 'skipwalk':
        if m.get('walk'):
            m['walk'] = {'i': m['walk']['i'], 't': -1e9, 'd': 0.0, 'cut': True}
    elif action == 'packsound':
        ig.app.s['packSound'] = not ig.app.s.get('packSound', True)
        try:
            settings.save(ig.app.s)
        except Exception:
            pass
    elif action == 'packdone':
        m['pack'], m['turned'], m['torn'], m['walk'] = None, [], False, None
    else:
        return False
    return True


def _at(x, y, node, **o):
    return dict(node, pad=[int(x), int(y), 0, 0], al='l', va='t', **o)


def _walk(c, pid, d):
    """A car's walk-out over the stage: its tier, what it is, its rating, then the car itself coming in (clicked: skipped)."""
    cx = STAGE_W // 2
    sk = skin(c)
    colour = {'wreck': 'E08A52', 'bronze': PACK_C['bronze'], 'silver': PACK_C['silver'], 'gold': PACK_C['gold'], 'works': 'FFD84A', 'hero': 'D68BFF', 'icon': 'FFF2C9'}.get(sk, WHITE)
    ray = pic('burst-%s' % ('epic' if sk == 'hero' else 'rare' if sk == 'silver' else 'gold'))

    def word(name, w_, sz, t0, t1, fg=WHITE):
        return _at(cx - 800, 330 - sz // 2, size(txt(w_, sz, 'bold', fg, j=1, sh=True), w=1600), an={'id': '%s:w:%s' % (pid, name), 'd': d, 'k': [
            [0, {'s': 2.6, 'o': 0, 'x': 0}], [t0, {'s': 2.6, 'o': 0}], [t0 + 0.16, {'s': 1.0, 'o': 1}, 'out'], [t1 - 0.14, {'s': 1.05, 'o': 1, 'x': 0}, 'lin'], [t1, {'o': 0, 'x': -420}, 'in']]})
    tier = {'rookie': _('ROOKIE'), 'club': _('CLUB'), 'national': _('NATIONAL'), 'continental': _('CONTINENTAL'), 'world': _('WORLD')}.get(c.get('tier'), '')
    veil = {'id': pid + ':w:veil', 'd': d, 'k': [[0, {'o': 0}], [0.18, {'o': 1}], [3.05, {'o': 1}], [3.4, {'o': 0}]]}
    out = [dict(btn(tab_id(TAB, 'skipwalk', '1'), c=size(box(None, bg='040507', a=0.93), w=STAGE_W, h=STAGE_H), bg='-', hov='-', foc='-', p=[0, 0, 0, 0]), al='l', va='t', an=veil)]
    if ray:
        out.append(_at(cx - 520, 400 - 520, img(ray, 1040, 1040), an={'id': pid + ':w:ray', 'd': d, 'k': [
            [0, {'s': 0.3, 'o': 0, 'a': 0}], [0.35, {'s': 0.8, 'o': 0.22}], [1.9, {'s': 0.95, 'o': 0.3, 'a': 30}, 'lin'], [2.1, {'s': 1.7, 'o': 0.85}, 'out'], [3.0, {'s': 1.5, 'o': 0.4, 'a': 55}, 'lin'], [3.3, {'o': 0}]]}))
    out += [word('tier', tier, 150, 0.25, 1.05, colour), word('what', STATE.get(c.get('state'), ''), 150, 1.05, 1.85)]
    out.append(_at(cx - 900, 90, size(txt('%d' % (c.get('rating') or 0), 300, 'bold', colour, j=1, sh=True), w=1800), an={'id': pid + ':w:ovr', 'd': d, 'k': [
        [0, {'s': 3, 'o': 0, 'y': 110}], [1.85, {'s': 3, 'o': 0, 'y': 110}], [2.0, {'s': 1, 'o': 1, 'y': 110}, 'out'], [2.2, {'y': 110, 's': 1}], [2.45, {'y': -285, 's': 0.5}, 'io'], [3.05, {'o': 1}], [3.25, {'o': 0}]]}))
    out.append(_at(cx - 520, 190, img('ue:car:%s' % c.get('car'), 1040, 585), an={'id': pid + ':w:car', 'd': d, 'k': [
        [0, {'x': 1500, 'o': 0, 's': 1}], [2.1, {'x': 1500, 'o': 1}], [2.6, {'x': 0}, 'out'], [3.02, {'x': -30, 's': 1.03, 'o': 1}, 'lin'], [3.3, {'s': 0.5, 'o': 0}, 'in']]}))
    out.append(_at(cx - 800, 700, size(txt(SHORT.get(c.get('car')) or (c.get('name') or '').upper(), 64, 'bold', WHITE, j=1, sh=True), w=1600), an={'id': pid + ':w:name', 'd': d, 'k': [
        [0, {'y': 60, 'o': 0}], [2.35, {'y': 60, 'o': 0}], [2.6, {'y': 0, 'o': 1}], [3.05, {'o': 1}], [3.25, {'o': 0}]]}))
    return out


def opening(st, m, free=0, on=True, moves=True):
    """The pack on the table, the whole page: None when there is none. Closed: it drops in and waits for a click. Torn: its top
    strip peels off, light and scraps of foil come out of it, its cards rise out of the bag, the bag falls away and they take
    their places, face down, to be turned one by one; a car walks out first (_walk). Each step is one tree the mod plays by itself
    (an: appui.lua); a click is a new tree, what had moved already staying where it was. on: its sound. moves: False with
    an older mod in the running game (ingameapp.py): no bag, no light, no walk-out, the cards as they end up."""
    last = st.get('last') or {}
    if not last or m.get('pack') != last.get('id'):
        return None
    pack, cards = last.get('pack') or 'gold', last.get('cards') or []
    turned = m.setdefault('turned', [])
    torn = bool(m.get('torn'))
    pid = 'pk%s' % last.get('id')
    n = len(cards)
    cx = STAGE_W // 2
    colour = PACK_C.get(pack, WHITE)
    layers = [img(pic('stage'), STAGE_W, STAGE_H) if pic('stage') else size(box(None, bg='08090C'), w=STAGE_W, h=STAGE_H)]
    glow = pic('burst-%s' % ('gold' if pack == 'gold' else 'rare' if pack == 'silver' else 'gold'))
    title = col(txt(_('%s PACK') % pack.upper(), 44, 'bold', colour, sh=True))
    layers.append(dict(row(quiet(tab_id(TAB, 'packsound', '1'), _('SOUND ON') if on else _('SOUND OFF'), sz=14, p=[14, 6, 14, 6], bg=BG)), al='r', va='t', pad=[0, 34, 36, 0]))
    pw, ph = 400, 589
    if not torn:
        # ---- closed: it drops, bounces, and breathes until it is clicked
        if glow:
            layers.append(_at(cx - 470, 400 - 470, img(glow, 940, 940), an={'id': pid + ':idle', 'loop': True, 'd': 0.6, 'k': [
                [0, {'o': 0.12, 's': 0.8, 'a': 0}], [1.1, {'o': 0.42, 's': 0.92, 'a': 8}, 'io'], [2.2, {'o': 0.12, 's': 0.8, 'a': 16}, 'io']]}))
        whole = pic('pack-%s' % pack)
        face = img(whole, pw, ph) if whole else size(box(txt(pack.upper(), 60, 'bold', BG, j=1), bg=colour, p=[20, 240, 20, 0]), w=pw, h=ph)
        bob = size(btn(tab_id(TAB, 'tear', '1'), c=face, bg='-', hov='-', foc='-', p=[0, 0, 0, 0]), w=pw, h=ph, an={'id': pid + ':bob', 'loop': True, 'd': 0.9, 'k': [
            [0, {'a': 0, 'y': 0, 's': 1}], [0.55, {'a': -1.4, 'y': -7}, 'io'], [0.8, {'a': 1.6}, 'io'], [0.95, {'a': -1.6}, 'io'], [1.1, {'a': 1.2, 's': 1.025}, 'io'], [1.3, {'a': 0}, 'io'], [2.2, {'y': 0, 's': 1}, 'io']]})
        layers.append(_at(cx - pw // 2, 106, size(bob, w=pw, h=ph), an={'id': pid + ':drop', 'k': [
            [0, {'y': -800, 'a': -9, 's': 1.15}], [0.38, {'y': 0, 'a': 2, 's': 1.0}, 'in'], [0.50, {'y': -34, 'a': -1}], [0.62, {'y': 0, 'a': 0}, 'in'], [0.69, {'y': -9}], [0.76, {'y': 0}, 'in']]}))
        layers.append(_at(40, 30, title))
        layers.append(dict(txt(_('CLICK THE PACK TO TEAR IT OPEN'), 24, 'bold', WHITE, sh=True), al='c', va='b', pad=[0, 0, 0, 62], an={'id': pid + ':ask', 'loop': True, 'd': 0.8, 'k': [
            [0, {'o': 0.35}], [0.6, {'o': 1}, 'io'], [1.2, {'o': 0.35}, 'io']]}))
        return size(stack(*layers), w=STAGE_W, h=STAGE_H, clip=True)
    # ---- torn
    DOWN = 236                                           # (the bag sinks as it opens, room over it for what comes out)
    px, py = cx - pw // 2, 106
    gap = 24 if n < 5 else 18
    cw = CW if n < 5 else 328
    x0 = (STAGE_W - n * cw - (n - 1) * gap) // 2
    y0 = 196
    walk = m.get('walk') or {}
    walking = bool(walk) and not walk.get('cut') and time.monotonic() - walk.get('t', 0) < WALK_S + walk.get('d', 0) + 0.1
    if not moves:
        m['walk'] = walk = {}
        walking = False
    if glow and moves:
        layers.append(_at(cx - 480, 400 - 480, img(glow, 960, 960), an={'id': pid + ':flash', 'k': [
            [0, {'s': 0.8, 'o': 0.2, 'a': 0}], [0.42, {'s': 0.9, 'o': 0.5}], [0.56, {'s': 1.9, 'o': 1}, 'out'], [1.5, {'s': 1.6, 'o': 0.35, 'a': 20}, 'lin'], [2.1, {'o': 0, 'a': 30}]]}))
    if moves and pic('beam-%s' % pack):
        layers.append(_at(cx - 450, py + DOWN + 70 - 620, img(pic('beam-%s' % pack), 900, 620), an={'id': pid + ':beam', 'pv': [0.5, 1.0], 'k': [
            [0, {'sy': 0.02, 'sx': 0.5, 'o': 0}], [0.24, {'sy': 0.05, 'sx': 0.6, 'o': 0}], [0.5, {'sy': 1.0, 'sx': 1.0, 'o': 1}, 'out'], [1.45, {'sx': 1.12, 'o': 0.9}, 'io'], [1.85, {'o': 0, 'sy': 1.15}]]}))
    layers.append('cards')                              # (under the bag: they come out of it)
    body, top = pic('packbody-%s' % pack), pic('packtop-%s' % pack)
    if moves and body and top:
        layers.append(_at(px, py, img(body, pw, ph), an={'id': pid + ':body', 'k': [
            [0, {'y': 0, 'a': 0, 's': 1, 'x': 0}], [0.08, {'a': -2.4, 'x': -5}, 'io'], [0.16, {'a': 2.2, 'x': 5}, 'io'], [0.24, {'a': 0, 'x': 0, 's': 1.05}, 'io'], [0.5, {'y': DOWN, 's': 1.0}, 'back'],
            [0.75, {'a': -1.2}, 'io'], [0.95, {'a': 1.4}, 'io'], [1.15, {'a': -1.4}, 'io'], [1.35, {'a': 0, 'y': DOWN + 12}, 'io'], [1.5, {'y': DOWN - 14, 'a': 1}, 'io'], [1.95, {'y': 900, 'a': 13, 'x': 60}, 'in']]}))
        layers.append(_at(px, py, img(top, pw, ph), an={'id': pid + ':top', 'pv': [0.93, 0.1], 'k': [
            [0, {'a': 0, 'x': 0, 'y': 0, 'o': 1, 's': 1}], [0.08, {'a': 1.5}, 'io'], [0.14, {'a': 0.5}, 'io'], [0.40, {'a': 27, 'y': 40, 'x': 4}, 'in'], [0.52, {'a': 46, 'y': 20, 'x': 30}, 'lin'], [0.95, {'a': 210, 'x': 560, 'y': -330, 's': 1.2}, 'out'], [1.15, {'o': 0, 'y': -260}]]}))
        rnd = random.Random(last.get('id') or 1)
        for i in range(26):
            f = pic('scrap-%s-%d' % (pack, i % 3))
            if not f:
                break
            sx = rnd.uniform(-170, 170)
            dx, up, t0 = sx * 2.2 + rnd.uniform(-160, 160), rnd.uniform(170, 430), 0.2 + (sx + 170) / 340.0 * 0.22
            z = rnd.uniform(22, 52)
            life = rnd.uniform(0.9, 1.5)
            layers.append(_at(cx + sx, py + DOWN + 40, img(f, int(z), int(z)), an={'id': '%s:bit%d' % (pid, i), 'd': t0, 'k': [
                [0, {'x': 0, 'y': -DOWN * 0.7, 'a': 0, 'o': 0, 'sx': 1}], [0.03, {'o': 1}], [life * 0.4, {'y': -up, 'sx': -0.3}], [life, {'y': 420, 'a': rnd.uniform(-900, 900), 'x': dx, 'sx': 1}, 'in'], [life + 0.1, {'o': 0}]]}))
    faces, over = [], []
    mid = (n - 1) / 2.0
    for i, c in enumerate(cards):
        x = x0 + i * (cw + gap)
        on_ = i in turned
        fx, fy = cx - x - cw / 2.0 + (i - mid) * (46 if n > 3 else 70), py + DOWN - y0
        # out of the bag: up behind its front, a fan over its mouth, then to its own place
        fly = {'id': '%s:fly%d' % (pid, i), 'k': [
            [0, {'x': cx - x - cw / 2.0, 'y': fy + 40, 's': 0.86, 'a': 0, 'o': 0}], [0.44, {'y': fy + 40, 'x': cx - x - cw / 2.0, 'a': 0, 'o': 1}],
            [0.95 + i * 0.07, {'y': fy - 262 + abs(i - mid) * 16, 'x': fx, 'a': (i - mid) * 6.5, 's': 0.86}, 'back'], [1.5 + i * 0.05, {'y': fy - 270 + abs(i - mid) * 16, 'x': fx, 'a': (i - mid) * 6.5, 's': 0.86}, 'io'],
            [2.05 + i * 0.07, {'x': 0, 'y': 0, 's': 1, 'a': 0}, 'back']]}
        if c.get('grade') == 'epic' and pic('burst-epic'):        # (an epic card glows, face down too)
            faces.append(_at(x + cw / 2 - 330, y0 + 230 - 330, img(pic('burst-epic'), 660, 660), an={'id': '%s:glow%d' % (pid, i), 'd': 2.4 + i * 0.07, 'k': [
                [0, {'s': 0.5, 'o': 0}], [0.8, {'s': 0.85, 'o': 0.5 if on_ else 0.32}]]}))
        if on_:
            d0, tag = 0.0, 'c'
            if walk.get('i') == i:
                d0, tag = (0.0, 'cut') if walk.get('cut') else (WALK_S - 0.45 + walk.get('d', 0), 'c')
            elif turned.index(i) and len(turned) == n and walk.get('d'):
                d0 = 0.07 * i
            faces.append(_at(x, y0, card(c, cw, key='%s:%s%d' % (pid, tag, i), walk=True, d0=d0)))
        else:
            faces.append(dict(_at(x, y0, size(btn(tab_id(TAB, 'turn', str(i)), c=back(pack, cw), bg='-', hov='-', foc='-', p=[0, 0, 0, 0]), w=cw)), an=fly))
        if walk.get('i') == i and walking:
            over = _walk(c, pid, walk.get('d', 0))
    k = layers.index('cards')
    layers[k:k + 1] = faces
    done = all(i in turned for i in range(n))
    layers.append(_at(40, 30, col(title, dict(txt(_('It is all yours.') if done else _('Turn your cards.'), 19, 'semi', SOFT, sh=True),
                                              an={'id': pid + ':say', 'd': 2.5, 'k': [[0, {'o': 0}], [0.3, {'o': 1}]]}))))
    again = next((p for p in st.get('packs') or [] if p.get('key') == pack), None)
    if again and (again.get('price') or 0) > free:
        again = None
    layers.append(dict(row(primary(tab_id(TAB, 'packdone', '1'), _('DONE'), sz=20, p=[34, 11, 34, 11]) if done else
                           primary(tab_id(TAB, 'turn', 'all'), _('TURN THEM ALL'), sz=18, p=[28, 10, 28, 10]),
                           sp(14) if done and again else None,
                           quiet(tab_id(TAB, 'pack', pack), _('ANOTHER  ·  %s') % eur(again['price']), sz=18, p=[24, 11, 24, 11], bg=BG) if done and again else None),
                       al='c', va='b', pad=[0, 0, 0, 44], an={'id': pid + ':go', 'd': 2.6, 'k': [[0, {'o': 0}], [0.3, {'o': 1}]]}))
    return size(stack(*layers, *over), w=STAGE_W, h=STAGE_H, clip=True)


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
    """The way to the DEALER's packs: the three, what they cost (NEXT RALLY)."""
    st = d.get('store') or {}
    h = 150
    prices = [p.get('price') or 0 for p in st.get('packs') or []]
    arts = [dict(img(pic('pack-%s' % k), 112, 165), pad=[x, y, 0, 0], al='l', va='t') for k, x, y in (('bronze', w - 318, 26), ('silver', w - 226, 14), ('gold', w - 134, 4))
            if pic('pack-%s' % k)]
    face = stack(size(box(None, bg='0D0E12'), w=w - 4, h=h), *arts,
                 dict(col(kicker(_('bronze, silver, gold')), txt(_('OPEN A PACK  ›'), 32, 'bold', WHITE),
                          txt(_('Packs from %s') % eur(min(prices or [0])), 16, 'semi', PACK_C['gold'])), pad=[22, 26, 0, 0], al='l', va='t'))
    return size(btn(tab_id(TAB, 'sub', 'store'), c=size(face, w=w - 4, h=h, clip=True), bg=PANEL2, hov=LINE2, foc=WHITE, ol=LINE2, p=[2, 2, 2, 2]), w=w)


# ---------------------------------------------------------------------- the DEALER's packs
def store(d, m, tier, panel, head, moves=True):
    """The page: the three packs, the cards in hand, what can be in them (a pack on the table: ig_careerpages.page shows opening())."""
    st = d.get('store') or {}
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
        side = cw - 344 - 22
        words_ = size(col(txt((p.get('name') or '').upper(), 50, 'bold', colour, sh=True), txt(_('%d CARDS') % (r.get('cards') or 0), 18, 'bold', SOFT, sp=80),
                          sp(h=22), *[row(txt(a, 16, 'semi', FG2, fill=1), txt(b, 19, 'bold', fg), pad=[0, 0 if j == 0 else 7, 0, 0]) for j, (a, b, fg) in enumerate(odds)],
                          txt(_('One is rare or better.') if r.get('sure') else ' ', 14, 'medium', MUTED, wrap=True, pad=[0, 10, 0, 0])), w=side)
        shine = pic('burst-%s' % ('gold' if p['key'] == 'gold' else 'rare'))
        tiles.append(size(stack(size(box(None, bg='0D0E12', ol=LINE2), w=cw, h=ch),
                                dict(img(shine, 440, 440), pad=[-64, 50, 0, 0], al='l', va='t', an={'id': 'st:%s' % p['key'], 'loop': True, 'k': [
                                    [0, {'o': 0.16, 'a': 0}], [3, {'o': 0.30}, 'io'], [6, {'o': 0.16}, 'io']]}) if shine and moves else None,          # (faint only as it moves: an older mod draws it whole)
                                dict(img(art, 312, 460), pad=[8, 22, 0, 0], al='l', va='t', an={'id': 'fl:%s' % p['key'], 'loop': True, 'd': i * 0.5, 'k': [
                                    [0, {'y': 0, 'a': -0.6}], [2.4, {'y': -9, 'a': 0.6}, 'io'], [4.8, {'y': 0, 'a': -0.6}, 'io']]}) if art else None,
                                dict(words_, pad=[344, 34, 0, 0], al='l', va='t'),
                                dict(row(act), al='l', va='b', pad=[344, 0, 0, 34])), w=cw, h=ch, clip=True, pad=[0 if i == 0 else gap, 0, 0, 0]))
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

