"""WATCH's broadcast over the stage, as a rally's TV graphics (watch.py says what WATCH is; the mod draws it: appui.lua's
overlay, never taking a key or a click). The user, 21 Nov 2026: "more professional and more with broadcast soul ...
Make it look like real broadcast. LIVE stuff. Like WRC broadcast" (examples: the WRC TV graphics, Rally.TV).

    top left     the standings tower: the stage, today's best (place, a three-letter code, the gap), then ON STAGE: the
                 drivers on the stage now, with where their time puts them; the one followed lit
    top right    the LIVE bug; the camera on (a moment after each cut); the split times, the followed driver against
                 the day's #1 (SPLITS)
    bottom       the dash (revs, speed, gear, brake and throttle) and the driver bar: the stage line with its splits and
                 where they are, their name, flag, car, the gap to #1 and their time; a split's time a moment as they
                 pass it
    middle left  the spectator menu (Select / Enter): the driver, the camera, AUTO driver, the graphics, the splits

The parts that move many times a second (bars, the dot on the stage line, colours) are marked lv: the mod sets them in
place (appui.lua set_lives), the widgets made once."""
import os
import time

from . import liverally, watch as watch_mod
from .i18n import _, n_
from .ingamekit import (MUTED, SOFT, WHITE, box, col, conditions, fmt_ms, img, kicker, row, size, sp, stage_name, stack,
                        txt)

# the broadcast's look: deep navy panels, the app's red, white words
NAVY, NAVY2, NAVY3 = '0A1428', '13213D', '1C2D4F'
RED, RED2 = 'E30613', 'FF2D3A'
GREEN, AMBER, GREY = '2BD96B', 'FFB020', '5C6A84'
FAST, SLOW = '2BD96B', 'FF453A'
NA = 0.88                          # the panels' alpha
TOWER_W, TOWER_TOP, TOWER_LIVE = 285, 10, 6
BAR_W, DASH_W = 920, 380
SPLITS_W = 430
LINE_W = 580                       # the stage line's width in the driver bar
SPLIT_SHOW_S = 8.0                 # a split's time shown this long after it is passed
SHOT_SHOW_S = 4.0                  # the camera's name shown this long after a cut
LOGO = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'logo-96.png')   # (79 x 96: ACR and the car)


def _code(name, taken):
    """A driver's three letters (as the TV's tower: OGI, EVA...), not one already taken."""
    letters = ''.join(ch for ch in (name or '').upper() if ch.isalnum()) or 'DRV'
    for c in (letters[:3], letters[:2] + letters[-1:], letters[:1] + letters[2:4]):
        c = (c + 'XXX')[:3]
        if c not in taken:
            taken.add(c)
            return c
    return letters[:3]


def _gap_s(ms, dec=1):
    if ms is None:
        return ''
    return ('+' if ms > 0 else '-') + ('%.*f' % (dec, abs(ms) / 1000.0))


def _clock(ms):
    """A running time as the TV shows it: 4:43.9 (tenths)."""
    if ms is None or ms < 0:
        return '–:––.–'
    ms = int(ms)
    m, s = divmod(ms, 60000)
    return '%d:%04.1f' % (m, int(s / 100) / 10.0)


def _slash(colour=RED, h=30, w=6):
    return size(box(None, bg=colour), w=w, h=h, sk=-18, pad=[4, 0, 4, 0], va='c')


def _flag(code, w=36, h=24):
    try:
        from .ig_ranked import flag_png
        p = flag_png(code)
    except Exception:
        p = None
    return img(p, w, h, va='c') if p else None


def _tower_flag(code):
    """A driver's flag in the tower, before their letters (the user, 24 Nov 2026: "include the flags of the users");
    room kept while it comes, the letters in line."""
    f = _flag(code, 27, 18)
    return row(f if f is not None else sp(27), sp(8), va='c')


# ---------------------------------------------------------------------- the parts
def _tower(w, rows, fol, now, board_entries, codes):
    ch = w.ch() or {}
    # (the stage's name smaller the longer it is: "YXTJÄRNSHÖJDEN WEST" ran past the box, the user 22 Nov 2026)
    name = stage_name(ch, short=True).upper()
    nsz = 18 if len(name) <= 14 else (15 if len(name) <= 18 else 13)
    if len(name) > 24:
        name = name[:23].rstrip() + '…'
    head = box(row(txt(('TT%d' % w.slot) if w.kind == 'tt' else stage_label(w), 20, 'bold', WHITE, va='c'),
                   _slash(WHITE, 20, 3),
                   txt(name, nsz, 'bold', WHITE, va='c', fill=1)),
               bg=RED, p=[12, 5, 12, 5])
    best = {'daily': _("TODAY'S BEST"), 'tt': _("THIS WEEK'S BEST")}.get(w.kind) or _('STAGE BEST')
    lines = [head, box(txt(best, 13, 'bold', SOFT, sp=140, j=1), bg=NAVY, a=NA, p=[8, 5, 8, 4])] if board_entries else [head]
    lead = board_entries[0]['totalMs'] if board_entries else None
    # (the place's box wide enough for three digits, the same in every row: P104 ran out of 28, the user 1 Dec 2026)
    places = [w.running_place((r['at'] or {}).get('gap')) or 0 for r in (rows or [])[:TOWER_LIVE]]
    pw = 40 if any(p >= 100 for p in places) else 28
    for i, e in enumerate(board_entries[:TOWER_TOP]):
        code = codes.get(('b', i)) or '???'
        right = fmt_ms(e['totalMs'], 1) if i == 0 else _gap_s(e['totalMs'] - lead, 1)
        lines.append(box(row(size(box(txt('%d' % (i + 1), 16, 'bold', NAVY, j=1), bg=WHITE, al='c', va='c'), w=pw, h=26,
                                  va='c'),
                             _slash(RED, 24, 4),
                             _tower_flag(e.get('country')),
                             # (a Twitch subscriber's letters in Twitch's purple, back to white once they stop: their look)
                             txt(code, 19, 'bold', TWITCH if (e.get('look') or {}).get('sub') else WHITE, va='c', sp=40),
                             sp(fill=1),
                             txt(right, 15, 'semi', SOFT if i else WHITE, va='c')),
                         bg=NAVY, a=NA, p=[8, 3, 10, 3]))
    if rows:
        lines.append(box(txt(_('ON STAGE'), 13, 'bold', SOFT, sp=140, j=1), bg=NAVY, a=NA, p=[8, 6, 8, 4]))
        for k, r in enumerate(rows[:TOWER_LIVE]):
            d = r['driver']
            at = r['at'] or {}
            on = fol is not None and d is not None and d.id == fol.id
            place = w.running_place(at.get('gap'))
            g = at.get('gap')
            sub = _is_sub(w, r, board_entries)
            lines.append(box(row(size(box(txt('%d' % place if place else '–', 16, 'bold', WHITE if on else NAVY, j=1),
                                          bg=NAVY if on else 'C9D1E0', al='c', va='c'), w=pw, h=26, va='c'),
                                 _slash(WHITE if on else RED, 24, 4),
                                 _tower_flag(r.get('country')),
                                 # (followed, on red: white letters, a purple mark before them, readable)
                                 size(box(None, bg=TWITCH), w=4, h=18, va='c', pad=[0, 0, 6, 0]) if sub and on else None,
                                 txt(codes.get(('l', k)) or '???', 19, 'bold', TWITCH if sub and not on else WHITE, va='c',
                                     sp=40), sp(fill=1),
                                 txt(_gap_s(g) if g is not None else ('%.1f km' % at['km'] if at.get('km') else ''), 15,
                                     'semi', WHITE if on else (SLOW if (g or 0) > 0 else FAST) if g is not None else SOFT,
                                     va='c', lv=True)),
                             bg=RED if on else NAVY, a=1.0 if on else NA, p=[8, 3, 10, 3]))
        lines.append(size(box(None, bg=RED), h=3))
    return size(col(*lines), w=TOWER_W)


def _is_sub(w, r, board_entries):
    """An ON STAGE row's driver a Twitch subscriber (who_facts; their look on the board or the live list, else their
    driver page once fetched)."""
    try:
        d = r.get('driver')
        return who_facts(w, r.get('name'), getattr(d, 'sid', None), board_entries)['sub']
    except Exception:
        return False


def _bug(w, now, following=True, anyone=True):
    """The LIVE bug top right (STANDBY, grey, with nobody on the stage), and under it the camera on (a moment after
    each cut, or while the menu is open). ACR DAILY's own mark is in the corner, bottom left."""
    rp = getattr(w, 'replay', None)
    if rp is not None:                                   # (a REPLAY: not live; its speed beside it, || paused)
        # (▌▌ is not in the game's font: two boxes, the in-game test 26 Nov 2026; ▶ is)
        live = box(row(txt('||' if rp.paused else '▶', 15, 'bold', WHITE, va='c'), sp(8),
                       txt(_('REPLAY'), 18, 'bold', WHITE, sp=120, va='c'),
                       txt('  %g×' % rp.rate, 16, 'bold', WHITE, va='c') if rp.rate != 1 else None),
                   bg=NAVY3, p=[12, 5, 14, 5])
    elif anyone:
        live = box(row(size(box(None, bg=WHITE, r=5), w=10, h=10, va='c'), sp(8),
                       txt(_('LIVE'), 18, 'bold', WHITE, sp=120, va='c')), bg=RED, p=[12, 5, 14, 5])
    else:
        live = box(txt(_('STANDBY'), 18, 'bold', WHITE, sp=120, va='c'), bg=GREY, p=[12, 5, 14, 5])
    if w.kind == 'event':
        ev = w.held()
        what = '%s · %s' % (_fit(ev.get('name') or _('EVENT'), 26), stage_label(w))
    else:
        what = (_('DAILY · SS%d') % w.slot) if w.kind == 'daily' else (_('TIME TRIAL · TT%d') % w.slot)
    name = box(txt(what, 15, 'bold', WHITE, sp=100, va='c'), bg=NAVY, a=NA, p=[12, 6, 14, 6])
    shot = w.shot if w.shot and following else None    # (nobody followed: no camera on anyone)
    show = shot and (now - w.shot_at < SHOT_SHOW_S or w.menu is not None)
    cam_word = watch_mod.CAM_NAMES.get(shot, (shot or '').upper()) if shot else ''
    if w.cam_name() == 'auto' and shot:
        cam_word = _('AUTO · %s') % cam_word
    cam = box(txt(cam_word if show else '', 14, 'bold', WHITE, sp=120), bg=NAVY, a=NA if show else 0.0, lv=True,
              p=[12, 4, 12, 4], al='r')
    return col(row(sp(fill=1), live, name), row(sp(fill=1), cam, pad=[0, 6, 0, 0]), al='r')


def _splits_panel(w, fol, now, leader_name, codes):
    """The followed driver against today's #1 at each split (Rally.TV's head to head): their time there, the #1's,
    the gap; on top, NOW: the gap where they are this moment (it moves as they drive)."""
    if fol is None:
        return None
    sp_rows = w.splits_of(fol, now)
    if not sp_rows or all(s['best'] is None for s in sp_rows):
        return None
    me = codes.get('fol') or ''
    # (both in three letters, as the tower has them: "KOW VS BVR_TAMA64" mixed a code and a name)
    lead = codes.get(('b', 0)) or (leader_name or '').upper()[:3]
    head = box(row(txt(me, 18, 'bold', WHITE, va='c'), sp(8), txt(_('VS'), 13, 'bold', SOFT, va='c'),
                   sp(8), txt(lead, 18, 'bold', WHITE, va='c'), sp(fill=1),
                   txt({'daily': _('TODAY\'S #1'), 'tt': _('THE WEEK\'S #1')}.get(w.kind) or _('#1'), 12, 'bold', SOFT,
                       sp=100, va='c')),
               bg=NAVY2, a=NA, p=[12, 6, 12, 6])
    at_now = w.where(fol, now) or {}
    g_now = at_now.get('gap')
    # (the clock of the car on screen, as the driver bar's: clock_now ran the broadcast's delay ahead, 5 s, seen in the
    # game 29 Nov 2026)
    now_row = box(row(size(txt(_('NOW'), 15, 'bold', WHITE, va='c'), w=70),
                      txt(_clock(at_now.get('ms')), 15, 'semi', WHITE, va='c', fill=1),
                      size(box(txt(_gap_s(g_now) if g_now is not None else '', 15, 'bold', WHITE, j=1),
                               bg=(SLOW if (g_now or 0) > 0 else FAST) if g_now is not None else NAVY,
                               a=1.0 if g_now is not None else 0.0, p=[8, 1, 8, 1], lv=True), minw=64)),
                  bg=NAVY3, a=0.95, p=[12, 4, 12, 4])
    # (the first column's word fits 70 px, six letters or so: "MIĘDZYCZAS" ran over the next one, the user's Polish
    # screenshot of 1 Dec 2026; a longer word: KM, what the column lists)
    split_word = _('split') if len(_('split')) <= 6 else 'km'
    lines = [head, now_row, box(row(size(kicker(split_word), w=70), size(kicker(me), w=88), size(kicker(_('#1')), w=88),
                                    sp(fill=1), kicker(_('gap'))), bg=NAVY, a=NA, p=[12, 4, 12, 2])]
    for k, s in enumerate(sp_rows):
        last = k == len(sp_rows) - 1
        where = _('FINISH') if last else '%.1f km' % s['km']
        g = s['gap']
        lines.append(box(row(size(txt(where, 15, 'semi', SOFT, va='c'), w=70),
                             size(txt(fmt_ms(s['ms'], 1) if s['ms'] is not None else '–', 15, 'semi',
                                      WHITE if s['ms'] is not None else GREY, va='c', lv=True), w=88),
                             size(txt(fmt_ms(s['best'], 1) if s['best'] is not None else '–', 15, 'semi', SOFT, va='c'),
                                  w=88),
                             sp(fill=1),
                             size(box(txt(_gap_s(g) if g is not None else '', 15, 'bold', WHITE, j=1),
                                      bg=(SLOW if (g or 0) > 0 else FAST) if g is not None else NAVY,
                                      a=1.0 if g is not None else 0.0, p=[8, 1, 8, 1], lv=True), minw=64)),
                         bg=NAVY, a=NA, p=[12, 3, 12, 3]))
    return size(col(*lines), w=SPLITS_W)

# ---------------------------------------------------------------------- the gauge, as the WRC broadcast's
# (the user, 22 Nov 2026: "couldn't you make a gauge like in WRC broadcast?", then a WRC TV dash for reference: a round
# dial, the revs in segments round its right, a thin arc on its left, the speed big in the middle over a "Km/h" line,
# under it the maker's badge, two bars and the gear). The dial and every state of its two arcs are pictures drawn once
# (curves the game's flat boxes can't draw); the mod swaps the arcs' pictures in place as they move (lv src), the
# words and bars set in place too.
# 24 Nov 2026 (the user: "remove the logos ... and the circles around them ... on the left of the gauge there is brake
# and on the right from the gauge it's throttle ... The gears should [have] a nice dedicated space"): no maker's badge,
# no throttle arc; the brake a segmented bar out to the dial's left, the throttle out to its right (as the WRC's TV
# dash), the gear on its own plate under the speed.
GD = 300                                   # the dial's size (square)
REV_N, THR_N = 28, 14                      # the revs' segments; (the throttle arc's steps: no longer drawn)
REV_A = (-16.0, 98.0)                      # the revs' arc: from just under the line on the right round to the top (degrees)
THR_A = (214.0, 146.0)
LINE_Y = 176                               # the Km/h line
PEDAL_N, PEDAL_SEG, PEDAL_GAP, PEDAL_H = 12, 9, 3, 20   # the brake / throttle bars: segments, each one's width, gap, height
PEDAL_Y = 166                              # (their top, in the dial's square: level with the Km/h line)
GEAR_W, GEAR_H = 88, 86                    # the gear's plate
DIAL_V = 'v6'


def _gauge_dir():
    from . import settings
    return os.path.join(settings.DIR, 'hud', 'app', 'dial-%s' % DIAL_V)


def _arc_points(cx, cy, r, a0, a1):
    import math
    n = max(2, int(abs(a1 - a0) / 2))
    return [(cx + r * math.cos(math.radians(a0 + (a1 - a0) * i / n)), cy - r * math.sin(math.radians(a0 + (a1 - a0) * i / n)))
            for i in range(n + 1)]


def gauge_pictures():
    """The dial's pictures, drawn once with PIL (3x, then scaled down: smooth edges) -> {'body', 'rev': [path for 0..REV_N
    lit], 'thr': [path for 0..THR_N]}, or None (no PIL)."""
    try:
        from PIL import Image, ImageDraw
    except ImportError:
        return None
    import math
    d0 = _gauge_dir()
    out = {'body': os.path.join(d0, 'body.png'), 'rev': [os.path.join(d0, 'rev-%d.png' % k) for k in range(REV_N + 1)]}
    if all(os.path.exists(p) for p in [out['body']] + out['rev']):
        return out
    os.makedirs(d0, exist_ok=True)
    s = 3
    W = GD * s
    c = W / 2.0

    def save(im, path):
        im.resize((GD, GD), Image.LANCZOS).save(path + '.tmp', 'PNG')
        os.replace(path + '.tmp', path)
    # the dial: a dark disc, lighter at its middle, its rings, the Km/h line with a gap for the words
    body = Image.new('RGBA', (W, W), (0, 0, 0, 0))
    disc = Image.new('RGBA', (W, W), (0, 0, 0, 0))
    dd = ImageDraw.Draw(disc)
    R = c - 2 * s
    for i in range(60, 0, -1):
        k = i / 60.0
        col = (round(14 + 26 * (1 - k)), round(24 + 36 * (1 - k)), round(44 + 52 * (1 - k)), 232)
        dd.ellipse([c - R * k, c - R * k, c + R * k, c + R * k], fill=col)
    body.alpha_composite(disc)
    d = ImageDraw.Draw(body)
    d.ellipse([c - R, c - R, c + R, c + R], outline=(150, 175, 215, 200), width=2 * s)
    r2 = R - 30 * s
    d.ellipse([c - r2, c - r2, c + r2, c + r2], outline=(120, 150, 200, 70), width=s)
    ly = LINE_Y * s
    d.line([(c - R * 0.80, ly), (c - 34 * s, ly)], fill=(225, 232, 245, 230), width=2 * s)
    d.line([(c + 34 * s, ly), (c + R * 0.80, ly)], fill=(225, 232, 245, 230), width=2 * s)
    save(body, out['body'])
    # the revs: REV_N segments round the right, lime, the last ones red
    for k in range(REV_N + 1):
        im = Image.new('RGBA', (W, W), (0, 0, 0, 0))
        g = ImageDraw.Draw(im)
        for i in range(REV_N):
            a = math.radians(REV_A[0] + (REV_A[1] - REV_A[0]) * (i + 0.5) / REV_N)
            r_in, r_out = R - 31 * s, R - 6 * s
            half = math.radians((REV_A[1] - REV_A[0]) / REV_N * 0.32)
            pts = [(c + r * math.cos(a + h), c - r * math.sin(a + h)) for r, h in
                   ((r_in, -half), (r_out, -half), (r_out, half), (r_in, half))]
            hot = i >= REV_N - 4
            if i < k:
                fill = (255, 60, 70, 255) if hot else (176, 238, 40, 255)
            else:
                fill = (60, 30, 36, 150) if hot else (40, 60, 40, 130)
            g.polygon(pts, fill=fill)
        save(im, out['rev'][k])
    return out


def _at(x, y, node, w=None, h=None):
    """A node placed at (x, y) in the dial's square (its own size, or w x h)."""
    inner = size(node, w=w, h=h) if (w or h) else node
    return row(sp(w=x), col(sp(h=y), inner, al='l', va='t'), al='l', va='t')


BRAKE_ON, BRAKE_OFF = 'FF3B47', '3A1A22'
GAS_ON, GAS_OFF = '9BE22B', '1F3318'


def _pedal(value, on, off, outward_left, label):
    """A pedal's segmented bar beside the dial (the WRC TV dash's): PEDAL_N segments lit from the dial outwards (the
    brake's to the left, the throttle's to the right), each one's colour set in place as it moves (lv)."""
    lit = round(PEDAL_N * max(0.0, min(1.0, value or 0.0)))
    segs = []
    for i in range(PEDAL_N):
        k = PEDAL_N - 1 - i if outward_left else i         # (the segment's place counted from the dial)
        segs.append(size(box(None, bg=on if k < lit else off, lv=True, sk=-14), w=PEDAL_SEG, h=PEDAL_H))
        if i < PEDAL_N - 1:
            segs.append(sp(PEDAL_GAP))
    bar = row(*segs, va='c')
    word = txt(label, 11, 'bold', SOFT, sp=140, j=0 if outward_left else 2)
    return col(sp(h=PEDAL_Y), bar, sp(h=4), size(word, w=PEDAL_N * (PEDAL_SEG + PEDAL_GAP)), al='r' if outward_left else 'l')


def _gear_plate(cur, lo=None):
    """The gear on a plate of its own under the speed, the digit in a fixed area inside it (a 46-size digit with the gear
    before it beside it ran out of the plate's bottom, the user 24 Nov 2026: "the gear is not in the box")."""
    return size(box(col(size(txt(_('GEAR'), 10, 'bold', SOFT, sp=160, j=1, va='c'), w=GEAR_W - 8, h=14),
                        size(txt(cur, 34, 'bold', WHITE, j=1, va='c'), w=GEAR_W - 8, h=GEAR_H - 26)),
                    bg=NAVY3, a=0.96, r=8, ol='3A4F78', olw=2, p=[4, 4, 4, 4], al='c', va='c'),
                w=GEAR_W, h=GEAR_H)


def _dash(dash, car_id=None):
    """The dial (gauge_pictures): the followed car's revs round it, its speed big in the middle, the gear on its plate
    under it; the brake's bar out to its left and the throttle's to its right."""
    dash = dash or {}
    pics = gauge_pictures()
    frac = dash.get('rpm_frac')
    gas, brake = dash.get('gas'), dash.get('brake')
    kmh = dash.get('kmh')
    g = dash.get('gear')
    if g is None:
        cur, lo = '–', ''
    else:
        cur = 'R' if g == 0 else ('N' if g == 1 else '%d' % (g - 1))
        lo = '' if g <= 1 else ('N' if g == 2 else '%d' % (g - 2))
    layers = []
    if pics:
        nrev = round(REV_N * max(0.0, min(1.0, frac or 0.0)))
        layers += [img(pics['body'], GD, GD), img(pics['rev'][nrev], GD, GD, lv=True)]
    else:
        layers.append(box(None, bg=NAVY, a=NA, r=GD // 2))
    layers += [
        _at(50, 74, txt('%d' % round(kmh) if kmh is not None else '–', 66, 'bold', WHITE, j=1), w=200, h=90),
        _at(116, LINE_Y - 11, txt('Km/h', 14, 'bold', WHITE, j=1), w=68, h=22),
        _at((GD - GEAR_W) // 2, LINE_Y + 12, _gear_plate(cur), w=GEAR_W, h=GEAR_H),
    ]
    dial = size(stack(*layers), w=GD, h=GD)
    return row(_pedal(brake, BRAKE_ON, BRAKE_OFF, True, _('BRAKE')), sp(6), dial, sp(6),
               _pedal(gas, GAS_ON, GAS_OFF, False, _('THROTTLE')), va='t')

def _stage_line(w, fol, at, splits):
    """The stage across: its splits (km under each), the part driven red, a dot where they are."""
    marks = w.split_marks()
    j = w.judge()
    length_km = (j.route.length / 1000.0) if j is not None and getattr(j, 'route', None) else None
    prog = max(0.0, min(1.0, (at or {}).get('progress') or 0.0))
    done = round(LINE_W * prog)
    line = size(stack(box(None, bg='3A4F78'),
                      row(size(box(None, bg=RED, lv=True), w=done, h=3, lv=True), sp(fill=1))),
                w=LINE_W, h=3)
    ticks, labels, x = [], [], 0
    for k, (idx, km) in enumerate(marks):
        px = round(LINE_W * km / length_km) if length_km else 0
        passed = splits[k]['ms'] is not None if k < len(splits) else False
        ticks.append(sp(max(0, px - x - 5)))
        ticks.append(size(box(None, bg=RED if passed else '8FA0C0', r=4), w=10, h=10, va='c'))
        x = px + 5
        lab = ('%.1f' % km) + (' km' if k == len(marks) - 1 else '')
        labels.append((px, lab))
    dot = row(sp(max(0, done - 7), lv=True), size(box(None, bg=WHITE, r=7, ol=RED, olw=3), w=14, h=14, va='c'))
    lab_row, x = [], 0
    for px, lab in labels:
        lw = 64
        left = max(0, px - lw // 2 - x)
        lab_row.append(sp(left))
        lab_row.append(size(txt(lab, 13, 'semi', SOFT, j=1), w=lw))
        x += left + lw
    return col(size(stack(col(sp(h=6), line, va='c'), row(*ticks), dot), w=LINE_W, h=16),
               row(*lab_row, pad=[0, 4, 0, 0]))


# cars the game has no maker's logo for (seen in the game, 22 Nov 2026): another car of the same maker's, or the
# maker's letters
NO_LOGO = {'LanciaDeltaHFIntegraleEvo': 'LanciaStratosHF', 'LanciaDeltaS4Evo2GroupS': 'LanciaStratosHF',
           'LanciaDeltaS4GroupB': 'LanciaStratosHF', 'LanciaFulviaCoupeHF': 'LanciaStratosHF',
           'Peugeot206WRC': 'Peugeot208Rally4', 'Peugeot306IIMaxi': 'Peugeot208Rally4',
           'AlfaRomeoGiuliaGTAJunior1300': None}
BADGE_BG, BADGE_RING = '5C6A84', 'C9D1E0'   # (slate: the game's logos are white, black and coloured; all read on it)


def _badge(car_id, s):
    """The car maker's logo (the game's own: ue:brand) on a round slate badge: most of the game's logos are white (they
    were lost on the white badge, the user 22 Nov 2026 "barely visible"), some black; every one reads on slate."""
    inner = s - max(6, s // 8)                  # (the logo nearly the badge's size: they were too small, 22 Nov 2026)
    cid = NO_LOGO.get(car_id, car_id)
    if cid:
        face = img('ue:brand:%s' % cid, inner, inner)
    else:                                       # (no logo of its maker in the game: its letters)
        face = txt(''.join(w[0] for w in ('Alfa Romeo' if car_id.startswith('Alfa') else car_id[:2]).split())[:2],
                   max(12, s // 3), 'bold', WHITE, j=1)
    return size(box(face, bg=BADGE_BG, r=s // 2, ol=BADGE_RING, olw=2, al='c', va='c'), w=s, h=s, va='c')


def tag_colours(tag):
    """A team tag's colours: (its own colour, the words' colour: dark on a light one, white on a dark one), as hex."""
    bg = str((tag or {}).get('color') or '3A4F78').lstrip('#')[:6]
    try:
        r, g, b = int(bg[0:2], 16), int(bg[2:4], 16), int(bg[4:6], 16)
    except (ValueError, IndexError):
        bg, (r, g, b) = '3A4F78', (0x3A, 0x4F, 0x78)
    light = 0.299 * r + 0.587 * g + 0.114 * b > 150
    return bg.upper(), ('0A1428' if light else 'FFFFFF')


def team_text(tag, most=6):
    """A team tag's words as read (its Trackmania $-codes gone: tmtext.py), in capitals."""
    raw = str((tag or {}).get('text') or '')
    try:
        from . import tmtext
        raw = tmtext.plain(raw)
    except Exception:
        pass
    return raw.strip()[:most].upper()


TWITCH = 'BF94FF'     # a Twitch subscriber's name on TV (Twitch's purple, light enough on the navy; the site's color:twitch)


def who_facts(w, name, sid, entries=None, held=None):
    """A driver as TV shows them: {'country', 'team' (their tag), 'sub' (a Twitch subscriber of ACR DAILY now: their
    look's 'sub', server shop.js lookOf, gone when they stop)}. From the board, their driver page, the live list."""
    held = held if held is not None else (w.held() or {})
    if entries is None:
        entries = list(((held.get('board') or {}).get('entries')) or ())
    n = (name or '').strip().lower()
    country, team, look = None, None, None
    for e in entries:
        if (e.get('steamId') and sid and str(e.get('steamId')) == str(sid)) or (n and (e.get('name') or '').strip().lower() == n):
            country, look = e.get('country'), e.get('look') or {}
            team = look.get('tag') or None
            break
    prof = w.profile(sid) if sid and hasattr(w, 'profile') else None   # (their driver page, fetched once: team and flag)
    if prof:
        country = country or prof.get('country')
        team = team or ((prof.get('look') or {}).get('tag')) or None
        if prof.get('look') is not None:          # (the page's look is the newest: a sub ended shows there first)
            look = prof.get('look') or {}
    for x in held.get('live') or ():
        if n and (x.get('name') or '').strip().lower() == n:
            country = country or x.get('country')
            if look is None:
                look = x.get('look') or {}
            break
    return {'country': country, 'team': team, 'sub': bool((look or {}).get('sub'))}


def _fit(name, most=18):
    name = (name or '').upper()
    return name if len(name) <= most else name[:most - 1].rstrip() + '…'


def _driver_bar(w, fol, now, codes, country, team=None, car_id=None, pop_below=False, sub=False):
    at = w.where(fol, now) or {}
    splits = w.splits_of(fol, now)
    g = at.get('gap')
    place = w.running_place(g)
    ch = w.ch() or {}
    top = row(_stage_line(w, fol, at, splits), sp(fill=1),
              txt(stage_name(ch, short=True).upper(), 15, 'bold', WHITE, va='t', sp=60), pad=[16, 10, 16, 0])
    gap_box = box(row(txt(_gap_s(g) if g is not None else '', 22, 'bold', WHITE, va='c'),
                      txt(('  P%d' % place) if place else '', 18, 'bold', WHITE, va='c')),
                  bg=(SLOW if (g or 0) > 0 else FAST) if g is not None else NAVY, a=1.0 if g is not None else 0.0, lv=True,
                  p=[12, 4, 12, 4], va='c')
    # (as the WRC's: the team, the driver, the flag, the maker's badge; the user, 22 Nov 2026 "their TEAM, their
    # NATIONALITY (if set) and the logo of the car")
    team_box = None
    if team and team.get('text'):
        tbg, tfg = tag_colours(team)
        team_box = box(txt(team_text(team), 15, 'bold', tfg, sp=40), bg=tbg, p=[8, 2, 8, 2], va='c',
                       pad=[0, 0, 12, 0])
    nsz = 30 if len(fol.name or '') <= 12 else 24
    # (the car's name as long as the bar has room for: "PEUGEOT 306 II MAXI K..." cut at 22 letters with room left,
    # the TV watches of 2 and 3 Dec 2026; the room: the bar less the name, team, flag, gap and clock, ~0.62 em a letter)
    used = 16 * 2 + 10 + 14 + (len(team_text(team)) * 10 + 28 if team_box else 0) + \
        len(_fit(fol.name)) * nsz * 0.62 + 14 + 36 + 14 + 14 + 110 + 8 + 190
    car_most = max(14, min(40, int((BAR_W - used - 20) / (15 * 0.66))))
    name = row(size(box(None, bg=RED), w=10, h=44, sk=-18, va='c'), sp(14), team_box,
               # (a long name smaller, then cut: SARUKAISEKI031 pushed the time off the bar, 22 Nov 2026)
               # (a Twitch subscriber's in Twitch's purple: the user, 3 Dec 2026)
               txt(_fit(fol.name), nsz, 'bold', TWITCH if sub else WHITE, va='c', sp=30),
               sp(14), _flag(country), sp(fill=1),
               # (the car's name only: no maker's logo, the user 24 Nov 2026 "remove the logos")
               txt(_fit(fol.car or '', car_most), 15, 'bold', SOFT, va='c', sp=40), sp(14), gap_box, sp(8),
               size(box(txt(_clock(at.get('ms')), 34, 'bold', WHITE, j=1), bg=RED, p=[14, 0, 14, 0], va='c', al='c', sk=-8),
                    w=190, h=50),
               pad=[16, 8, 16, 10])
    # their world ranking's facts, a line under their name in the same bar (the user, 1 Dec 2026: "The player card with
    # world ranking and stats should be integrated with the card which already shows player name, team, country")
    stats = None
    try:
        from .commentator import facts
        facts.ensure(w.app.api.base)                 # (fetched now and then, commentary on or off)
        f = facts.of(getattr(fol, 'sid', None)) or {}
    except Exception:
        f = {}
    parts = [(label, val) for label, val in ((_('WORLD'), '#%d' % f['rank'] if f.get('rank') else None),
                                             (_('RATING'), str(f['rating']) if f.get('rating') else None),
                                             (_('RACES'), str(f['races']) if f.get('races') else None)) if val]
    if parts or sub:
        cells = []
        for label, val in parts:
            cells += [txt(label, 12, 'bold', SOFT, sp=160, va='c'), sp(6), txt(val, 16, 'bold', WHITE, va='c'), sp(22)]
        if sub:                                      # (next to the ranking: "TWITCH SUBSCRIBER", in its purple)
            cells += [size(box(None, bg=TWITCH, r=2), w=8, h=8, va='c'), sp(7),
                      txt(_('TWITCH SUBSCRIBER'), 12, 'bold', TWITCH, sp=160, va='c'), sp(22)]
        stats = row(sp(38), *cells[:-1], va='c', pad=[16, 0, 16, 10])
    bar = box(col(top, name, stats), bg=NAVY, a=NA, r=4)
    # a split just passed: its time a moment over the bar
    pop = None
    for k, s in enumerate(splits):
        if s['ms'] is None:
            continue
        clock = fol.clock_now(now)
        if clock is not None and 0 <= clock - s['ms'] <= SPLIT_SHOW_S * 1000 and s['gap'] is not None:
            last = k == len(splits) - 1
            pop = box(row(txt(_('FINISH') if last else (_('SPLIT %d') % (k + 1)), 17, 'bold', SOFT, sp=100, va='c'), sp(12),
                          txt(fmt_ms(s['ms'], 1), 22, 'bold', WHITE, va='c'), sp(12),
                          box(txt(_gap_s(s['gap']), 20, 'bold', WHITE), bg=SLOW if s['gap'] > 0 else FAST, p=[10, 1, 10, 1],
                              va='c')),
                      bg=NAVY2, a=0.95, p=[14, 6, 10, 6], al='r')
    if pop_below:                               # (the bar at the top of the screen: the split's time under it)
        return size(col(bar, row(sp(fill=1), pop, pad=[0, 6, 0, 0]) if pop else None), w=BAR_W)
    return size(col(row(sp(fill=1), pop, pad=[0, 0, 0, 6]) if pop else None, bar), w=BAR_W)


def _free_keys():
    """FREE CAM's keys, bottom right (mod freecam.lua): what each does, one under the other."""
    def line(keys, what):
        return row(size(txt(keys, 14, 'bold', WHITE, sp=60, va='c'), w=150), txt(what, 14, 'semi', SOFT, va='c'),
                   pad=[0, 3, 0, 0])
    return box(col(txt(_('FREE CAM'), 18, 'bold', WHITE, sp=120),
                   line(_('MOUSE'), _('look around')), line('W A S D', _('fly')), line('E / Q', _('up / down')),
                   line(_('WHEEL'), _('flying speed')), line('SHIFT / CTRL', _('faster / slower')),
                   line(_('RIGHT MOUSE'), _('zoom')), al='l'),
               bg=NAVY, a=NA, p=[18, 12, 22, 14], va='b')


def _menu(w, fol):
    """The spectator menu: its lines, the one on lit (Up / Down), each changed with Left / Right."""
    vals = {
        'driver': (_('DRIVER'), (fol.name if fol is not None else '–')),
        'camera': (_('CAMERA'), watch_mod.CAM_NAMES.get(w.cam_name(), w.cam_name().upper())),
        'auto_driver': (_('AUTO DRIVER'), _('ON') if w.auto_driver else _('OFF')),
        'graphics': (_('GRAPHICS'), watch_mod.GRAPHICS_NAMES.get(w.graphics, w.graphics.upper())),
        'splits': (_('SPLITS'), _('ON') if w.splits else _('OFF')),
        'commentary': (_('COMMENTARY'), {'on': _('ON'), 'voice': _('VOICE ONLY'), 'off': _('OFF')}.get(
            w.commentary_mode() if hasattr(w, 'commentary_mode') else 'on')),
    }
    rp = getattr(w, 'replay', None)
    if rp is not None:                                   # (a REPLAY: replayplay.py)
        vals['play'] = (_('REPLAY'), _('PAUSED') if rp.paused else _('PLAYING'))
        vals['speed'] = (_('SPEED'), '%g×' % rp.rate)
    close = box(row(txt('×', 16, 'bold', WHITE, va='c'), sp(6), txt(_('BACK'), 12, 'bold', WHITE, sp=100, va='c')),
                bg='000000', a=0.25, p=[8, 2, 8, 2], r=3, va='c')
    lines = [box(row(txt(_('SPECTATOR'), 20, 'bold', WHITE, sp=120, va='c'), sp(fill=1), close),
                 bg=RED, p=[16, 8, 10, 8])]
    for i, key in enumerate(w.menu_lines() if hasattr(w, 'menu_lines') else watch_mod.MENU):
        label, value = vals[key]
        on = i == w.menu
        lines.append(box(row(size(box(None, bg=RED if on else NAVY), w=5, h=30, va='c'), sp(12),
                             txt(label, 16, 'bold', WHITE if on else SOFT, sp=100, va='c', fill=1),
                             txt('‹', 22, 'bold', WHITE if on else GREY, va='c'), sp(10),
                             size(txt(str(value)[:22], 18, 'bold', WHITE, j=1, va='c'), w=170),
                             sp(10), txt('›', 22, 'bold', WHITE if on else GREY, va='c')),
                         bg=NAVY3 if on else NAVY, a=0.95, p=[0, 4, 14, 4]))
    lines.append(box(txt(_('UP / DOWN choose  ·  LEFT / RIGHT change  ·  BACK close'), 13, 'semi', MUTED, j=1),
                     bg=NAVY, a=0.95, p=[12, 8, 12, 8]))
    return size(col(*lines), w=460)


# ---------------------------------------------------------------------- the stage's map (the studio's stage page)
MAP_W, MAP_H = 440, 330


def stage_map_png(points, splits_km=(), w=MAP_W, h=MAP_H):
    """The stage's route as a picture (the website's stage map: the line turned to fill the box, start green, finish
    white, the splits as dots), drawn once with PIL and kept -> its path, or None (no route, no PIL). The game's own
    widgets draw no lines (the user, 24 Nov 2026: "the stage tab of overlay should have a map of the track")."""
    if not points or len(points) < 2:
        return None
    try:
        from PIL import Image, ImageDraw
    except ImportError:
        return None
    import hashlib
    import json
    import math
    from . import settings
    key = hashlib.sha1(json.dumps([points[0], points[-1], len(points), list(splits_km), w, h, 'v1']).encode()).hexdigest()[:16]
    d0 = os.path.join(settings.DIR, 'hud', 'app', 'maps')
    path = os.path.join(d0, key + '.png')
    if os.path.exists(path):
        return path
    os.makedirs(d0, exist_ok=True)
    pts = [(float(p[0]), float(p[1])) for p in points]
    n = len(pts)
    mx, mz = sum(p[0] for p in pts) / n, sum(p[1] for p in pts) / n
    sxx = sum((p[0] - mx) ** 2 for p in pts)
    szz = sum((p[1] - mz) ** 2 for p in pts)
    sxz = sum((p[0] - mx) * (p[1] - mz) for p in pts)
    an = -0.5 * math.atan2(2 * sxz, sxx - szz)            # (its long side across, as the website's map)
    c, s = math.cos(an), math.sin(an)
    rot = [(-(x - mx) * c + (z - mz) * s, (x - mx) * s + (z - mz) * c) for x, z in pts]   # (x mirrored: the game's)
    x0, x1 = min(p[0] for p in rot), max(p[0] for p in rot)
    y0, y1 = min(p[1] for p in rot), max(p[1] for p in rot)
    k = 3
    W, H, pad = w * k, h * k, 26 * k
    sc = min((W - 2 * pad) / ((x1 - x0) or 1), (H - 2 * pad) / ((y1 - y0) or 1))
    ox, oy = (W - (x1 - x0) * sc) / 2 - x0 * sc, (H - (y1 - y0) * sc) / 2 - y0 * sc
    xy = [(p[0] * sc + ox, p[1] * sc + oy) for p in rot]
    im = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    g = ImageDraw.Draw(im)
    g.line(xy, fill=(8, 14, 28, 255), width=13 * k, joint='curve')          # (a dark edge under the line)
    g.line(xy, fill=(201, 209, 224, 255), width=6 * k, joint='curve')
    cum = [0.0]
    for a, b in zip(pts, pts[1:]):
        cum.append(cum[-1] + math.dist(a, b))
    for km in splits_km[:-1]:
        i = next((j for j, v in enumerate(cum) if v >= km * 1000), len(cum) - 1)
        x, y = xy[i]
        g.ellipse([x - 9 * k, y - 9 * k, x + 9 * k, y + 9 * k], fill=(227, 6, 19, 255), outline=(255, 255, 255, 255), width=2 * k)
    for (x, y), col in ((xy[0], (43, 217, 107, 255)), (xy[-1], (255, 255, 255, 255))):
        g.ellipse([x - 12 * k, y - 12 * k, x + 12 * k, y + 12 * k], fill=col, outline=(8, 14, 28, 255), width=3 * k)
    im.resize((w, h), Image.LANCZOS).save(path + '.tmp', 'PNG')
    os.replace(path + '.tmp', path)
    return path


def _stage_map(w):
    """The watched stage's map with its legend, or None (its route not known)."""
    j = w.judge()
    r = getattr(j, 'route', None) if j is not None else None
    if r is None or not getattr(r, 'points', None):
        return None
    try:
        pic = stage_map_png(r.points, [km for _i, km in w.split_marks()])
    except Exception:
        pic = None
    if not pic:
        return None
    dot = lambda c: size(box(None, bg=c, r=5), w=10, h=10, va='c')
    legend = row(dot('2BD96B'), sp(6), txt(_('START'), 12, 'bold', SOFT, sp=120, va='c'), sp(16),
                 dot(RED), sp(6), txt(_('SPLITS'), 12, 'bold', SOFT, sp=120, va='c'), sp(16),
                 dot(WHITE), sp(6), txt(_('FINISH'), 12, 'bold', SOFT, sp=120, va='c'), pad=[0, 8, 0, 0])
    return box(col(img(pic, MAP_W, MAP_H), legend), bg=NAVY, a=NA, p=[14, 12, 14, 12])


# ---------------------------------------------------------------------- nobody on the stage: the studio
# the studio's pages: each at least this long, in turn, and held while the booth still talks it through (the user,
# 1 Dec 2026: "change tabs of that a bit slower, so that commentators have time to talk and analyse what's on the
# screen"; 10 s before: the page had gone before its names were said)
STUDIO_PAGE_S = 20.0
STUDIO_HOLD_MAX_S = 25.0           # (held past its length while they talk: this much more at most)
STUDIO_TAIL_S = 5.0                # (and once they stop, this much more: the page not gone with its last word)
STUDIO_W = 1040
SEC_W, SEC_H = 1000, 430           # a key section's whiteboard (watchstudio.section_png)


def _analysis(w, entries):
    """The leaders' runs taken apart (watchstudio.py), worked out once for the same runs: {'runs', 'secs', 'sectors',
    'best', 'pics'}, or None (no route, no traces yet: they are fetched meanwhile)."""
    j = w.judge()
    route = getattr(j, 'route', None) if j is not None else None
    if route is None or not getattr(route, 'length', 0):
        return None
    from . import watchstudio
    runs = watchstudio.traces_for(getattr(w.app, 'api', None), entries)
    if len(runs) < 2:
        return None
    key = (tuple(e.get('runId') for e, _t in runs), len(route.points))
    got = w.__dict__.get('_studio_an')
    if got and got['key'] == key:
        return got
    try:
        secs = watchstudio.key_sections(runs, route)
        rows, best = watchstudio.sectors(runs, route, w.split_marks())
    except Exception:
        secs, rows, best = [], [], []
    got = {'key': key, 'runs': runs, 'secs': secs, 'sectors': rows if len(w.split_marks()) > 1 else [], 'best': best,
           'pics': {}}
    w._studio_an = got
    return got


def _section_pic(w, an, sec, faded=True):
    """A key section's picture and its runs' tracks (watchstudio.section_draw), made once: {'path', 'tracks', 'dur'} or
    None."""
    from . import settings, watchstudio
    k = (sec['i0'], sec['i1'], faded)
    if k not in an['pics']:
        try:
            an['pics'][k] = watchstudio.section_draw(w.judge().route, an['runs'], sec, SEC_W, SEC_H,
                                                     os.path.join(settings.DIR, 'hud', 'app', 'studio'), faded=faded)
        except Exception:
            an['pics'][k] = None
    return an['pics'][k]


def _cars_over(pic, codes, colours, t, w, h, tags=range(5)):
    """The section's cars where they are at its clock t (ms), over its picture: a dot each and the three letters of
    those in `tags`, placed by spacers (their sizes set in place by the mod: no page made again each frame)."""
    from . import watchstudio
    layers = [img(pic['path'], w, h)]
    for k, tk in enumerate(pic['tracks']):
        at = watchstudio.track_at(tk, t)
        x, y = (at[0], at[1]) if at else (-50.0, -50.0)
        dot = size(box(None, bg=colours[k], r=8, ol='0A1428', olw=2), w=16, h=16, va='c')
        tag = box(txt(codes[k], 12, 'bold', NAVY, sp=40), bg=colours[k], p=[4, 0, 4, 0], va='c')
        layers.append(col(sp(w=1, h=max(0, int(y) - 8)),
                          row(sp(w=max(0, int(x) - 8), h=1), dot, sp(w=4, h=1), tag if k in tags else None),
                          al='l', va='t'))
    return stack(*layers)


SLOWMO = 0.4                       # the leaders' cars played back this fast...
LINES_MAX_S = 45.0                 # ...the page at most this long (slower stretches: a little faster)
LINES_HOLD_S = 4.0                 # (the end held a moment)


def _lines_len(an):
    """The leaders' lines page's length: the slowest of them through the longest key stretch at SLOWMO, and the hold."""
    most = max([t for s in (an or {}).get('secs') or () for t in s['times'] if t] or [8000])
    return min(LINES_MAX_S, most / 1000.0 / SLOWMO + LINES_HOLD_S)


def _lines_page(w, an, sec, pos=None, length=LINES_MAX_S):
    """A key section: the leaders' cars played back through it in slow motion over their lines (the user, 29 Nov 2026:
    "can the lines be animated in slowmo?"), their speed under it, each one's metres behind and time through it."""
    from . import watchstudio
    pic = _section_pic(w, an, sec)
    times = sec['times']
    fast = min(t for t in times if t is not None)
    slow = max(SLOWMO, (pic or {}).get('dur', 0) / ((length - LINES_HOLD_S) * 1000.0))
    t = (pos or 0.0) * slow * 1000.0
    colours = [watchstudio.hexc(watchstudio.COLOURS[i % len(watchstudio.COLOURS)]) for i in range(len(an['runs']))]
    codes = [_code(e.get('name'), set()) for e, _tr in an['runs']]
    where = [watchstudio.track_at(tk, t) for tk in (pic or {}).get('tracks') or []]
    front = max((x[2] for x in where if x), default=0.0)
    cells = []
    for i, ((e, _tr), tt) in enumerate(zip(an['runs'], times)):
        c = colours[i]
        through = tt is not None and t >= tt
        if tt is None:
            gap = ''
        elif through or not pic:
            gap = '%.1f s' % (tt / 1000.0) if tt == fast else _gap_s(tt - fast, 1)
        else:
            m = where[i][2] if i < len(where) and where[i] else 0.0
            gap = '%.0f m' % (m - front) if front - m >= 1 else _('front')
        cells.append(size(row(size(box(None, bg=c), w=14, h=14, va='c'), sp(8),
                              txt('%d' % (i + 1), 15, 'bold', SOFT, va='c'), sp(8),
                              txt(_fit(e.get('name') or '', 20), 17, 'bold', WHITE, va='c', fill=1),
                              txt(gap, 15, 'semi', FAST if (through and tt == fast) else SOFT, va='c')),
                          w=470))
    grid = [row(cells[i], sp(20), cells[i + 1] if i + 1 < len(cells) else None) for i in range(0, len(cells), 2)]
    title = box(row(txt(_('%.1f – %.1f km') % (sec['km0'], sec['km1']), 20, 'bold', WHITE, va='c'), sp(14),
                    txt(_('the top drivers %.1f s apart here') % (sec['spread'] / 1000.0), 16, 'semi', SOFT, va='c'),
                    sp(fill=1), txt(_('SLOW MOTION ×%.1f') % slow, 14, 'bold', SOFT, sp=120, va='c')),
                bg=NAVY2, a=NA, p=[20, 8, 20, 8])
    body = [title, box(_cars_over(pic, codes, colours, t, SEC_W, SEC_H), bg=NAVY, a=NA, p=[20, 6, 20, 6])
            if pic else None, box(col(*grid), bg=NAVY, a=NA, p=[20, 8, 20, 10])]
    return body, _('All from the stretch\'s start at once, sideways ×4; their speed under it.')


POP_S = 10.0                       # the tricky stretch's window: shown this long once the followed car is through it
POP_W, POP_H = SPLITS_W, 230


def _tricky(w, fol, now, entries, codes=None):
    """The followed driver just through one of the stage's tricky stretches (where the leaders' times are furthest
    apart: watchstudio.key_sections): a small window, their line and speed there against the leader's and their time
    through it (the user, 29 Nov 2026: "after someone does some tricky sector, there can be a small window pop up with
    analysis of their racing line and comparison with the leader"). Worked out in a thread once per run and stretch."""
    from . import settings, watchstudio
    if fol is None or watch_mod.before_start(fol) or w.kind not in ('daily', 'tt'):
        return None
    an = _analysis(w, entries)
    j = w.judge()
    if not an or not an['secs'] or j is None:
        return None
    route = j.route
    st = w.__dict__.setdefault('_tricky', {})
    at = w.where(fol, now)
    if at and at.get('progress') is not None:
        m = at['progress'] * route.length
        for sec in an['secs']:
            key = (fol.id, getattr(fol, 'run', None), sec['i0'])
            end = route.cum[sec['i1']]
            if key in st or m < end + 20:
                continue
            if m > end + 400:                   # (through it long before we saw them: not news)
                st[key] = None
                continue
            st[key] = {'state': 'busy', 'at': now, 'sec': sec, 'name': fol.name}
            leader = an['runs'][0]

            def go(key=key, sec=sec, leader=leader, d=fol):
                try:
                    live = watchstudio.live_trace(d)
                    vs = watchstudio.section_vs_leader(route, leader[1], live, sec)
                    pic = None
                    if vs:
                        pic = watchstudio.section_draw(
                            route, [leader, ({'runId': 'live-%s-%s' % (d.id, getattr(d, 'run', '')), 'name': d.name},
                                             live)],
                            dict(sec, times=vs['times']), POP_W - 24, POP_H,
                            os.path.join(settings.DIR, 'hud', 'app', 'studio'), faded=True)
                    st[key].update(state='ready' if vs else 'none', vs=vs, pic=pic, at=time.monotonic())
                except Exception:
                    st[key]['state'] = 'none'
            import threading
            threading.Thread(target=go, daemon=True).start()
    ready = [v for v in st.values() if v and v.get('state') == 'ready' and now - v['at'] < _pop_len(v)]
    if not ready:
        return None
    v = max(ready, key=lambda x: x['at'])
    return _tricky_window(v, an, now - v['at'], fol, codes)


POP_IN_S = 0.9                     # the window's opening: it slides in, its header then the rest fade in
POP_SLOWMO = 0.5                   # the two cars played back through the stretch this fast...
POP_HOLD_S = 3.0                   # ...their times then held this long
POP_MAX_S = 24.0


def _pop_len(v):
    """How long a tricky stretch's window stays: its opening, the cars played back in slow motion, the hold."""
    dur = max(v['vs']['times']) if v.get('vs') else 0
    return min(POP_MAX_S, POP_IN_S + dur / 1000.0 / POP_SLOWMO + POP_HOLD_S) if v.get('pic') else POP_S


def _tricky_window(v, an, age, fol, codes):
    """The tricky stretch's window, `age` seconds after it opened: sliding in (a spacer beside it, set in place) as an
    empty panel, the header then the rest fading in (covers over them, their alpha set in place: no page made again
    each frame, appui.lua SET_IN_PLACE), then the driver's car and the leader's played back through the stretch in slow
    motion over their lines, the metres between them live, their times once through (the user, 29 Nov 2026: "an opening
    animation for the window instead of suddenly showing. Also slow motion to show driving lines")."""
    from . import watchstudio
    vs, sec, pic = v['vs'], v['sec'], v.get('pic')
    lead = an['runs'][0][0]
    gap = vs['gap']
    red, yel = (watchstudio.hexc(watchstudio.COLOURS[i]) for i in (0, 1))
    ease = lambda u: 1 - (1 - max(0.0, min(1.0, u))) ** 3
    slide = int(round(70 * (1 - ease(age / (POP_IN_S * 0.6)))))
    cover_head = 1 - ease((age - POP_IN_S * 0.3) / (POP_IN_S * 0.35))
    cover_body = 1 - ease((age - POP_IN_S * 0.55) / (POP_IN_S * 0.45))
    t = max(0.0, age - POP_IN_S) * POP_SLOWMO * 1000.0
    me = ((codes or {}).get('fol') if v['name'] == fol.name else None) or _code(v['name'], set())
    lc = (codes or {}).get(('b', 0)) or _code(lead.get('name'), set())
    where = [watchstudio.track_at(tk, t) for tk in (pic or {}).get('tracks') or []]

    def right(i):
        """Theirs: the gap through the stretch once through, the metres between the two cars while played back."""
        if t >= vs['times'][i] or not pic or len(where) < 2 or not where[0] or not where[1]:
            if i == 0:
                return '', SOFT
            return _gap_s(gap, 1), SLOW if gap > 0 else FAST
        d = where[1][2] - where[0][2] if i == 1 else 0.0
        return ('%+.0f m' % d if abs(d) >= 1 else '') if i == 1 else '', SLOW if d < 0 else FAST

    def line(i, c, code):
        words, fg = right(i)
        done = t >= vs['times'][i] or not pic
        return row(size(box(None, bg=c), w=12, h=12, va='c'), sp(8), txt(code, 16, 'bold', WHITE, va='c'), sp(10),
                   txt('%.1f s' % (vs['times'][i] / 1000.0) if done else '', 16, 'semi', SOFT, va='c'), sp(fill=1),
                   txt(words, 16, 'bold', fg, va='c'), pad=[0, 3, 0, 0])
    vmin = vs.get('vmin') or [None, None]
    corner = (_('slowest point %d km/h (#1 %d)') % (round(vmin[1]), round(vmin[0]))) if None not in vmin else ''
    head = box(row(txt(_('TRICKY STRETCH'), 14, 'bold', WHITE, sp=140, va='c'), sp(fill=1),
                   txt(_('%.1f – %.1f km') % (sec['km0'], sec['km1']), 14, 'bold', WHITE, va='c')),
               bg=RED, p=[12, 5, 12, 5])
    picture = _cars_over(pic, [lc + ' #1', me], [red, yel], t, POP_W - 24, POP_H, tags=(1,)) if pic else None
    body = col(box(picture, bg=NAVY, a=NA, p=[12, 6, 12, 2]),
               box(col(line(1, yel, me), line(0, red, lc + '  #1'),
                       txt(corner, 13, 'semi', SOFT, pad=[0, 4, 0, 0]) if corner else None),
                   bg=NAVY, a=NA, p=[12, 4, 12, 8]))
    cover = lambda a: box(None, bg=NAVY, a=round(a, 3), al='f', va='f')
    head['al'], body['al'] = 'f', 'f'               # (across the window under their covers: the words kept apart)
    window = col(stack(head, cover(cover_head), al='f'), stack(body, cover(cover_body), al='f'))
    return row(size(window, w=POP_W), sp(w=slide, h=1))


def _compare_window(c, now):
    """TV's comparison of two runs (tvshow.Director.compare): the stretch's picture, each one's line in its colour, the
    two cars on them where they are now (the replay's clock), the metres between them, then their times through it."""
    from . import tvshow, watchstudio
    cm = c.cmp
    pic = cm.get('pic')
    sec = cm['sec']
    t = max(0.0, c.driver.clock(now) - cm['at0'])
    cols = [watchstudio.hexc(x) for x in tvshow.CMP_COLOURS]     # (red the faster, blue the other)
    taken = set()
    codes = [_code(n, taken) for n in cm['names']]
    ta, tb = cm['times']
    where = [watchstudio.track_at(tk, t) for tk in (pic or {}).get('tracks') or []]
    through = t >= tb

    def line(i):
        tt = cm['times'][i]
        done = t >= tt
        if i == 1 and done:
            right, fg = _gap_s(tb - ta, 2), SLOW
        elif i == 1 and len(where) == 2 and where[0] and where[1] and not through:
            d = where[0][2] - where[1][2]
            right, fg = ('%.0f m' % d if d >= 1 else ''), SLOW
        else:
            right, fg = '', SOFT
        return row(size(box(None, bg=cols[i]), w=12, h=12, va='c'), sp(8),
                   txt(_fit(cm['names'][i], 20), 17, 'bold', WHITE, va='c'), sp(10),
                   txt('%.2f s' % (tt / 1000.0) if done else '', 16, 'semi', SOFT, va='c'), sp(fill=1),
                   txt(right, 16, 'bold', fg, va='c'), pad=[0, 3, 0, 0])
    head = box(row(txt(_('LINE COMPARISON'), 14, 'bold', WHITE, sp=140, va='c'), sp(fill=1),
                   txt(_('%.1f – %.1f km') % (sec['km0'], sec['km1']), 14, 'bold', WHITE, va='c')),
               bg=RED, p=[12, 5, 12, 5])
    picture = _cars_over(pic, codes, cols, t, tvshow.CMP_W, tvshow.CMP_H, tags=(0, 1)) if pic else None
    body = box(col(box(picture, p=[0, 6, 0, 2]) if picture else None, line(0), line(1),
                   txt(_('Lines drawn wider than the road: the difference shows.'), 12, 'semi', SOFT,
                       pad=[0, 4, 0, 0])),
               bg=NAVY, a=NA, p=[12, 4, 12, 8])
    return size(col(head, body), w=tvshow.CMP_W + 24)


def _sectors_page(an):
    """Each leader's time between the splits, the fastest of each sector in red."""
    rows, best = an['sectors'], an['best']
    n = len(best)
    cw = max(90, min(140, int(600 / max(1, n))))
    from . import watchstudio
    head = box(row(size(kicker(_('driver')), w=330),
                   *[size(kicker(_('S%d') % (j + 1), j=2), w=cw) for j in range(n)], sp(fill=1),
                   size(kicker(_('time'), j=2), w=120)),
               bg=NAVY, a=NA, p=[20, 8, 20, 6])
    out = [head]
    for i, r in enumerate(rows):
        c = watchstudio.hexc(r['colour'])
        cells = []
        for j, t in enumerate(r['sectors']):
            on = best[j] == i
            cells.append(size(box(txt(fmt_ms(t, 1) if t is not None else '–', 17, 'bold' if on else 'semi',
                                      WHITE if on else SOFT, j=2), bg=RED if on else NAVY, a=1.0 if on else 0.0,
                                  p=[8, 2, 8, 2]), w=cw))
        out.append(box(row(size(row(size(box(None, bg=c), w=14, h=14, va='c'), sp(10),
                                    txt('%d' % (i + 1), 16, 'bold', SOFT, va='c'), sp(10),
                                    txt(_fit(r['entry'].get('name') or '', 22), 18, 'bold', WHITE, va='c')), w=330),
                           *cells, sp(fill=1),
                           size(txt(fmt_ms(r['entry'].get('totalMs'), 1) if r['entry'].get('totalMs') is not None
                                    else '', 18, 'bold', WHITE, j=2, va='c'), w=120)),
                       bg=NAVY2 if i % 2 else NAVY, a=NA, p=[20, 4, 20, 4]))
    return out, _('Each sector\'s fastest in red.')


def _studio(w, entries, now, why=None):
    """Nobody on the stage: as a TV broadcast between cars (the user, 24 Nov 2026: "When there is no one on stage, there
    could be a full table of top 10 with full names, teams, nationality and driving times, switching tabs to the daily
    information, weather etc. MAKE IT FEEL LIKE REAL BROADCAST"): the classification, then the stage, in turn."""
    an = _analysis(w, entries)
    pages = (['top'] if entries else []) + (['lines'] if an and an['secs'] else []) + \
        (['sectors'] if an and an['sectors'] else []) + ['stage']
    held = w.held() or {}
    sv = None
    if held.get('ranked') and held.get('session'):     # (RANKED TV: the entry list, the session's standings first)
        sv = (getattr(w.app, 'lr_data', None) or {}).get(held['session']) or {}
        if sv.get('standings'):
            pages = ['entry', 'session'] + pages
    # (each page STUDIO_PAGE_S, the leaders' lines LINES_S: their cars played back in slow motion)
    lines_s = _lines_len(an)
    lens = [lines_s if p == 'lines' else STUDIO_PAGE_S for p in pages]
    cycle = sum(lens)

    def at(t):
        turn, pos = int(t // cycle), t % cycle
        k = 0
        while k < len(lens) - 1 and pos >= lens[k]:
            pos -= lens[k]
            k += 1
        return turn, k, pos
    # the studio's own clock: held on a page's last moment while the commentator talks about it (_talking)
    # (not shown a while, a car followed meanwhile: on from where it was)
    last, vt = w.__dict__.get('_st_last'), w.__dict__.get('_st_vt')
    t = now if vt is None else vt + (now - last if now - last <= 5.0 else 0.0)
    hf = w.__dict__.get('_st_hold_from')
    turning = vt is not None and at(t)[:2] != at(vt)[:2]
    if turning and (_talking() or _studio_talk()) and (hf is None or now - hf < STUDIO_HOLD_MAX_S):
        if hf is None:
            w._st_hold_from = now
        t = vt                                           # (the page stays while they talk it through)
    elif turning and hf is not None and now - hf < STUDIO_HOLD_MAX_S:
        # (held while they talked: a moment more once they stop. Its call came last, after Jimmie, and the next page
        # was up 3 s later - "Here's where the fastest drivers commit." / "Here's the full stage.", TV 3 Dec 2026)
        w._st_hold_from, w._st_tail = None, now + STUDIO_TAIL_S
        t = vt
    elif turning and now < (w.__dict__.get('_st_tail') or 0.0):
        t = vt
    else:
        w._st_hold_from = None
    w._st_last, w._st_vt = now, t
    turn, k, pos = at(t)
    page = pages[k]
    sec = an['secs'][turn % len(an['secs'])] if page == 'lines' else None
    w._studio_now = (page, sec)
    if w.__dict__.get('_studio_cast_of') != (turn, k):     # (once a page: its one name of 4th-10th kept)
        w._studio_cast_of, w._studio_cast = (turn, k), studio_cast(page, entries, an, sec, sv)
    ch = w.ch() or {}
    names = {'top': _('CLASSIFICATION'), 'lines': _('KEY MOMENTS'), 'sectors': _('SECTORS'), 'stage': _('THE STAGE'),
             'entry': _('ENTRY LIST'), 'session': _('STANDINGS')}
    tabs = row(*[box(txt(names[p], 14, 'bold', WHITE if p == page else SOFT,
                         sp=140), bg=RED if p == page else NAVY2, a=1.0 if p == page else NA, p=[16, 6, 16, 6],
                     pad=[0, 0, 4, 0]) for p in pages], sp(fill=1),
               box(row(size(box(None, bg=WHITE, r=4), w=8, h=8, va='c'), sp(8),
                       txt(_('BETWEEN CARS'), 13, 'bold', WHITE, sp=140, va='c')), bg=GREY, p=[12, 6, 12, 6]))
    kind = {'daily': _('DAILY · SS%d') % w.slot, 'tt': _('TIME TRIAL · TT%d') % w.slot}.get(w.kind) or \
        ('%s · %s' % (_fit((w.held() or {}).get('name') or _('EVENT'), 30), stage_label(w)))
    head = box(row(txt(kind, 16, 'bold', WHITE, sp=120, va='c'), _slash(WHITE, 22, 3),
                   txt(stage_name(ch).upper(), 26, 'bold', WHITE, va='c', fill=1),
                   txt(((ch.get('rally') or '').upper()), 16, 'bold', WHITE, sp=120, va='c')),
               bg=RED, p=[20, 10, 20, 10])
    if page == 'top':
        lead = entries[0]['totalMs']
        cars = {e.get('car') for e in entries[:10] if e.get('car')}
        lines = [box(row(size(kicker(_('pos')), w=103), kicker(_('driver'), fill=1), size(kicker(_('team')), w=110),
                         size(kicker(_('car')), w=230) if len(cars) > 1 else None,
                         size(kicker(_('time'), j=2), w=130), size(kicker(_('gap'), j=2), w=100)),
                     bg=NAVY, a=NA, p=[20, 8, 20, 6])]
        for i, e in enumerate(entries[:10]):
            team = (e.get('look') or {}).get('tag')
            tb = None
            if team and team.get('text'):
                tbg, tfg = tag_colours(team)
                tb = box(txt(team_text(team), 14, 'bold', tfg, sp=40), bg=tbg, p=[8, 2, 8, 2], va='c')
            f = _flag(e.get('country'), 33, 22)
            lines.append(box(row(size(box(txt('%d' % (i + 1), 18, 'bold', NAVY if i else WHITE, j=1),
                                          bg=WHITE if i else RED, al='c', va='c'), w=38, h=32, va='c'), sp(18),
                                 f if f is not None else sp(33), sp(14),
                                 txt(_fit(e.get('name') or '', 26), 20, 'bold',
                                     TWITCH if (e.get('look') or {}).get('sub') else WHITE, va='c', fill=1),
                                 size(row(tb, sp(fill=1)) if tb else sp(), w=110),
                                 size(txt(_fit(e.get('car') or '', 22), 15, 'semi', SOFT, va='c'), w=230)
                                 if len(cars) > 1 else None,
                                 size(txt(fmt_ms(e['totalMs'], 1), 20, 'bold', WHITE, j=2, va='c'), w=130),
                                 size(txt('' if i == 0 else _gap_s(e['totalMs'] - lead, 1), 18, 'semi',
                                          SOFT, j=2, va='c'), w=100)),
                             bg=NAVY2 if i % 2 else NAVY, a=NA, p=[20, 5, 20, 5]))
        foot = _('%d drivers on the board') % len(entries)
    elif page in ('entry', 'session'):
        lines, foot = _ranked_page(w, sv, page)
    elif page == 'lines':
        sec = an['secs'][turn % len(an['secs'])]
        lines, foot = _lines_page(w, an, sec, pos, lines_s)
    elif page == 'sectors':
        lines, foot = _sectors_page(an)
    else:
        km = ('%.2f km' % (ch['lengthM'] / 1000.0)) if ch.get('lengthM') else ''
        facts = [(_('RALLY'), (ch.get('rally') or '').upper()), (_('LENGTH'), km),
                 (_('SURFACE'), (ch.get('surface') or '').upper()),
                 (_('CAR'), (ch.get('car') or '') + ('  ·  %s' % ch['carClass'] if ch.get('carClass') else '')),
                 (_('CONDITIONS'), conditions(ch) if ch else ''),
                 (_('DRIVERS'), '%d' % len(entries) if entries else _('nobody yet')),
                 (_('BEST'), ('%s  ·  %s' % (fmt_ms(entries[0]['totalMs'], 1), entries[0].get('name') or ''))
                  if entries else '–')]
        rows_ = []
        for i, (k, v) in enumerate(f for f in facts if f[1]):
            rows_.append(box(row(size(txt(k, 15, 'bold', SOFT, sp=160, va='c'), w=180),
                                 txt(v, 21, 'bold', WHITE, va='c', fill=1)),
                             bg=NAVY2 if i % 2 else NAVY, a=NA, p=[20, 9, 20, 9]))
        # (the stage's map beside its facts, as the website's stage map: the user, 24 Nov 2026)
        m = _stage_map(w)
        lines = [row(col(*rows_, fill=1), m, va='t')] if m else rows_
        foot = why or _('The broadcast continues automatically with the next driver on the stage.')
    bottom = box(row(size(box(None, bg=RED), w=4, h=16, va='c'), sp(10), txt(foot, 15, 'semi', SOFT, va='c')),
                 bg=NAVY, a=NA, p=[20, 8, 20, 8])
    return size(col(tabs, sp(h=6), head, *lines, size(box(None, bg=RED), h=3), bottom), w=STUDIO_W)


RANKED_ROWS = 12
STATUS_WORDS = {'running': 'ON THE ROAD', 'finished': 'FINISHED', 'dnf': 'DNF', 'dsq': 'DSQ', 'out': 'OUT',
                'retired': 'DNF', 'waiting': 'WAITING'}


def _ranked_page(w, v, page):
    """RANKED TV's studio pages (the user, 1 Dec 2026: "entry list discussion"): the ENTRY LIST (every driver of the
    session: flag, name, team, car, world rank, how they stand) or the session's STANDINGS (stages done, the total,
    the gap) -> (lines, foot)."""
    from .commentator import facts
    st = list(v.get('standings') or ())
    n = len((v.get('event') or {}).get('stages') or []) or 1
    lines = []
    if page == 'entry':
        rank = lambda s: (facts.of(s.get('steamId')) or {}).get('rank') or 99999
        st.sort(key=rank)                                        # (the best-ranked first: the favourites)
        lines.append(box(row(size(kicker(_('world')), w=103), kicker(_('driver'), fill=1), size(kicker(_('car')), w=260),
                             size(kicker(_('status'), j=2), w=170)), bg=NAVY, a=NA, p=[20, 8, 20, 6]))
        for i, s in enumerate(st[:RANKED_ROWS]):
            r = rank(s)
            f = _flag(s.get('country'), 33, 22)
            status = STATUS_WORDS.get(s.get('status') or '', (s.get('status') or '').upper())
            lines.append(box(row(size(txt('#%d' % r if r < 99999 else '–', 18, 'bold', WHITE, va='c'), w=103),
                                 f if f is not None else sp(33), sp(14),
                                 txt(_fit(s.get('name') or '', 26), 20, 'bold', WHITE, va='c', fill=1),
                                 size(txt(_fit(s.get('car') or '', 24), 15, 'semi', SOFT, va='c'), w=260),
                                 size(txt(status, 14, 'bold', SOFT, j=2, va='c'), w=170)),
                             bg=NAVY2 if i % 2 else NAVY, a=NA, p=[20, 6, 20, 6]))
        foot = n_('%d driver in this session', '%d drivers in this session', len(st)) % len(st)
        return lines, foot
    done = [s for s in st if (s.get('done') or 0) > 0 and s.get('status') not in ('dnf', 'dsq')]
    done.sort(key=lambda s: (-(s.get('done') or 0), s.get('totalMs') or 0))
    lines.append(box(row(size(kicker(_('pos')), w=103), kicker(_('driver'), fill=1), size(kicker(_('stages'), j=2), w=110),
                         size(kicker(_('time'), j=2), w=150), size(kicker(_('gap'), j=2), w=110)),
                     bg=NAVY, a=NA, p=[20, 8, 20, 6]))
    lead = done[0] if done else None
    for i, s in enumerate(done[:RANKED_ROWS]):
        f = _flag(s.get('country'), 33, 22)
        same = lead and (s.get('done') or 0) == (lead.get('done') or 0)
        gap = '' if i == 0 else (_gap_s((s.get('totalMs') or 0) - (lead.get('totalMs') or 0), 1) if same else
                                 _('%d stage(s) behind') % ((lead.get('done') or 0) - (s.get('done') or 0)))
        lines.append(box(row(size(box(txt('%d' % (i + 1), 18, 'bold', NAVY if i else WHITE, j=1), bg=WHITE if i else RED,
                                      al='c', va='c'), w=38, h=32, va='c'), sp(65),
                             f if f is not None else sp(33), sp(14),
                             txt(_fit(s.get('name') or '', 26), 20, 'bold', WHITE, va='c', fill=1),
                             size(txt('%d / %d' % (s.get('done') or 0, n), 18, 'bold', SOFT, j=2, va='c'), w=110),
                             size(txt(fmt_ms(s.get('totalMs') or 0, 1), 20, 'bold', WHITE, j=2, va='c'), w=150),
                             size(txt(gap, 16, 'semi', SOFT, j=2, va='c'), w=110)),
                         bg=NAVY2 if i % 2 else NAVY, a=NA, p=[20, 5, 20, 5]))
    out = [s for s in st if s.get('status') in ('dnf', 'dsq', 'out', 'retired')]
    foot = (_('Out: %s') % ', '.join(s.get('name') or '?' for s in out[:6])) if out else \
        _('The session\'s standings after each driver\'s stages.')
    if not done:
        lines.append(box(txt(_('No stage finished yet.'), 18, 'semi', SOFT), bg=NAVY, a=NA, p=[20, 10, 20, 10]))
    return lines, foot


def _tv_notice(n):
    """TV moving to the other daily (ig_tv.notice): MOVING TO DAILY · SS2, who is driving there, in how long."""
    if not n:
        return None
    sub = (_('%s is on the stage there.') % n['name']) if n.get('name') else _('Someone is on the stage there.')
    when = (_('In %d s') % max(1, round(n['left']))) if n['left'] > 0 else _('Loading…')
    return size(col(box(row(size(box(None, bg=WHITE, r=5), w=10, h=10, va='c'), sp(10),
                            txt(_('NO DRIVERS ON THIS STAGE'), 15, 'bold', WHITE, sp=140, va='c'), sp(fill=1),
                            txt(when, 15, 'bold', WHITE, va='c')), bg=GREY, p=[20, 8, 20, 8]),
                    box(row(txt(_('MOVING TO'), 18, 'bold', SOFT, sp=140, va='c'), _slash(WHITE, 26, 3),
                            txt((_('STAGE · SS%d') if n.get('ranked') else _('DAILY · SS%d')) % n['to'], 34, 'bold',
                                WHITE, va='c')), bg=RED, p=[20, 12, 20, 12]),
                    box(txt(sub, 18, 'semi', WHITE), bg=NAVY, a=NA, p=[20, 10, 20, 10])), w=640)


MIDDLE_ABOVE = 310                 # TV's middle windows (the drivers' poll): their foot this high, over the dash and
                                   # the driver bar (those ~295 of the 1080 on the user's 3440 x 1440, 2 Dec 2026)
CAPTION_W = 520                   # the commentators' words, bottom left above the ACR DAILY mark


def _caption(a, now=None):
    """The line a commentator is saying (commentator.py), as a TV lower third in the broadcast's look: a small
    speaking mark (red for the lead, white for the analyst), their role, the words. None: nobody talking, or SETTINGS >
    Commentary's words off."""
    from . import commentator
    c = commentator.caption(a, now)
    if not c or not c.get('text'):
        return None
    colour = RED if c.get('voice') == 'lead' else WHITE
    bars = row(*[size(box(None, bg=colour), w=4, h=h, va='b', pad=[0 if i == 0 else 3, 0, 0, 0])
                 for i, h in enumerate((9, 16, 11))], va='c')
    label = {'COMMENTARY': _('COMMENTARY'), 'ANALYSIS': _('ANALYSIS')}.get(c.get('label'), c.get('label') or '')
    head = row(bars, sp(10), txt(label, 12, 'bold', SOFT, sp=160, va='c'))
    return size(box(row(size(box(None, bg=colour), w=4, h=40, va='t'), sp(14),
                        col(head, txt(c['text'], 19, 'semi', WHITE, wrap=True, pad=[0, 6, 0, 0]), fill=1), va='t'),
                    bg=NAVY, a=NA, p=[0, 10, 18, 12], r=4), w=CAPTION_W)


def _talking():
    from . import commentator
    return commentator.talking()


def _studio_talk():
    from . import commentator
    return commentator.studio_talk()


def studio_cast(page, entries, an, sec, sv=None):
    """Who the studio's page shows, for the booth to name (the user, 1 Dec 2026: "when there is noone, 'between cars'
    state - why dont commentators mention player names at all? There is a leaderboard and stuff"):
    [{'sid', 'name', 'role', 'gap': ms behind the first or None}], in the order they are talked through.
      top       the first three ('top', 'second', 'third', with their gaps), then one of 4th to 10th ('board')
      lines     the quickest through the key stretch shown ('stretch')
      sectors   each sector's quickest, each driver once ('sector')
      stage     the day's #1 ('top')
      entry     two of RANKED's entry list ('board');  session: its first three, as 'top'"""
    import random as _r

    def who(e, role, gap=None):
        e = e or {}
        return {'sid': str(e.get('steamId') or e.get('sid') or ''), 'name': e.get('name') or '', 'role': role,
                'gap': gap}
    out = []
    try:
        if page == 'top' and entries:
            lead = entries[0].get('totalMs')
            for e, role in zip(entries[:3], ('top', 'second', 'third')):
                out.append(who(e, role, (e['totalMs'] - lead) if role != 'top' and lead is not None and
                                         e.get('totalMs') is not None else None))
            if len(entries) > 3:
                out.append(who(_r.choice(entries[3:10]), 'board'))
        elif page == 'lines' and an and sec:
            times = [(t, r[0]) for r, t in zip(an['runs'], sec.get('times') or ()) if t is not None]
            if times:
                out.append(who(min(times, key=lambda x: x[0])[1], 'stretch'))
        elif page == 'sectors' and an:
            seen = set()
            for i in an.get('best') or ():
                e = (an['sectors'][i] or {}).get('entry') or {}
                key = str(e.get('steamId') or e.get('name') or '')
                if key and key not in seen:
                    seen.add(key)
                    out.append(who(e, 'sector'))
        elif page == 'stage' and entries:
            out.append(who(entries[0], 'top'))
        elif page == 'entry' and sv:
            ents = list(sv.get('entrants') or sv.get('standings') or ())
            out += [who(e, 'board') for e in _r.sample(ents, min(2, len(ents)))]
        elif page == 'session' and sv:
            st = list(sv.get('standings') or ())
            out += [who(e, r) for e, r in zip(st[:3], ('top', 'second', 'third'))]
    except (KeyError, IndexError, TypeError, ValueError):
        pass
    return [x for x in out if x['name']]


LOG_EVERY_S = 5.0
LOG_MAX = 512 * 1024


def log_line(a, w, fol, now, rows):
    """What WATCH saw, every LOG_EVERY_S, to logs/watch.log (the user, 30 Nov 2026: "people are literally on stage and
    tv mode isnt showing anyone": that session left nothing to tell why): the relay link, its room, every car it has,
    those shown, the website's live list, the car followed. -> the line, or None when not yet time."""
    if now - w.__dict__.get('_log_at', -1e9) < LOG_EVERY_S:
        return None
    w._log_at = now
    live = getattr(getattr(a, 'ghostcars', None), 'live', None)
    try:
        raw = list(live.drivers.values()) if live is not None else []
    except Exception:
        raw = []
    shown = {id(d) for d in w.drivers()}
    cars = ' '.join('%s:%s%s%s' % (getattr(d, 'id', '?'), (getattr(d, 'name', '') or '')[:16],
                                   '*' if id(d) in shown else '', '(st)' if getattr(d, 'standing', False) else '')
                    for d in raw[:12])
    listed = ','.join((x.get('name') or '?')[:16] for x in (w.held().get('live') or ())
                      if isinstance(x, dict) and x.get('state', 'live') == 'live')
    sent = getattr(live, '_want_sent', None)
    try:
        q = live._out.qsize() if live is not None else -1
    except Exception:
        q = -1
    beat = time.monotonic() - getattr(live, 'writer_beat', 0.0) if live is not None else -1
    line = ('%s %s%s tv=%d link=%s room=%s joined=%s want=%d sent=%s q=%d wbeat=%.0fs werr=%s link_id=%x '
            'relay=[%s] list=[%s] fol=%s why=%s') % (
        time.strftime('%H:%M:%S'), w.kind, w.slot, int(bool(getattr(w, 'tv', False))),
        getattr(live, 'state', None), getattr(live, 'room', None), getattr(live, '_joined', None),
        len(getattr(live, 'want', ()) or ()), '-' if sent is None else len(sent), q, beat,
        getattr(live, 'writer_err', None), id(live) & 0xffff, cars, listed,
        getattr(fol, 'name', None), '' if fol is not None else w.why_waiting(rows))
    try:
        from . import settings
        import os as _os
        folder = _os.path.join(settings.DIR, 'logs')
        _os.makedirs(folder, exist_ok=True)
        path = _os.path.join(folder, 'watch.log')
        if _os.path.exists(path) and _os.path.getsize(path) > LOG_MAX:
            _os.replace(path, path + '.old')
        with open(path, 'a', encoding='utf-8') as f:
            f.write(line + '\n')
    except OSError:
        pass
    return line


# ---------------------------------------------------------------------- the whole
def overlay(ig):
    """-> the broadcast's tree, or None (not watching)."""
    a = ig.app
    w = getattr(a, 'watch', None)
    if w is None or not w.on:
        return None
    if w.kind == 'school':                       # (WATCH SCHOOL: its own, no stage, clock or board: school_overlay)
        return school_overlay(ig, w)
    if w.kind == 'event':                        # (an event's stage: WATCH's list, its drivers on this stage)
        from . import ig_watchlist
        ig_watchlist.refresh(ig)
        held = w.held()
        if held:
            m = ig.mem(ig_watchlist.TAB)
            held['live'] = [dict(x, state='live') for x in m.get('events') or []
                            if x.get('eventId') == held.get('eventId') and x.get('stageNo') == w.slot]
            held['live_at'] = m.get('events_at', time.monotonic())
            ranked_board(a, held, w.slot)            # (a ranked stage: its times so far, the board)
    else:
        from . import ig_daily
        ig_daily.refresh_live(ig, w.kind)        # (the website's list too: the drivers with no car on the relay)
    now = time.monotonic()
    rows = w.rows(now)
    fol = w.followed()
    held = w.held()
    entries = [e for e in (held.get('board') or {}).get('entries', []) if e.get('totalMs') is not None]
    # three letters each, the board's first, then those on the stage (a driver on both: the same letters)
    taken, codes, by_name = set(), {}, {}
    for i, e in enumerate(entries[:TOWER_TOP]):
        n = (e.get('name') or '').strip().lower()
        codes[('b', i)] = by_name.get(n) or _code(e.get('name'), taken)
        by_name[n] = codes[('b', i)]
    for k, r in enumerate(rows[:TOWER_LIVE]):
        n = (r['name'] or '').strip().lower()
        codes[('l', k)] = by_name.get(n) or _code(r['name'], taken)
        by_name[n] = codes[('l', k)]
    country, team, sub = None, None, False
    if fol is not None:
        n = (fol.name or '').strip().lower()
        codes['fol'] = by_name.get(n) or _code(fol.name, taken)
        f = who_facts(w, fol.name, getattr(fol, 'sid', None), entries, held)
        country, team, sub = f['country'], f['team'], f['sub']

    if a.s.get('streamOverlay'):                 # (the overlay for OBS from this PC: broadcastfeed.py)
        from . import broadcastfeed
        if broadcastfeed.start(a.api.site):
            broadcastfeed.publish(w, fol, w.where(fol, now) if fol is not None else None,
                                  fol.dash_at(now) if fol is not None else None, country, team)
    g = w.graphics
    menu = _menu(w, fol) if w.menu is not None else None
    from . import ig_tv
    try:
        log_line(a, w, fol, now, rows)
    except Exception:
        pass
    from . import ig_rtv
    mv = (ig_tv.notice(a) or ig_rtv.notice(a)) if getattr(w, 'tv', False) else None
    move = _tv_notice(mv)
    from . import commentator, tvshow
    kit = {'box': box, 'col': col, 'row': row, 'sp': sp, 'size': size, 'stack': stack, 'txt': txt, 'img': img,
           'NAVY': NAVY, 'RED': RED, 'WHITE': WHITE, 'SOFT': SOFT, 'stage_name': stage_name}
    whole = tvshow.screen(w, w.ch(), commentator._booth, now, kit)   # (the stage loading: stand-by; the titles)
    if whole is not None and getattr(w, 'replay', None) is None:
        return whole
    if move is not None:                          # (TV moving to the other daily: over everything, whatever the graphics)
        return col(sp(fill=1), row(sp(fill=1), move, sp(fill=1)), sp(fill=1))
    if g == 'off':
        return col(sp(fill=1), row(menu, sp(fill=1)) if menu else None)
    # (the REPLAY bug says whose run: their flag, name, team; a Twitch subscriber's name in purple)
    kit.update(who=lambda nm, sid: who_facts(w, nm, sid, entries, held), flag=_flag, TWITCH=TWITCH)
    bug, wipe = tvshow.replay_bug(w, now, kit)      # (TV's replay: the REPLAY bug, the wipe in and out)
    if bug is not None:
        # TV's replay on screen: REPLAY alone, nothing else over it, the times, the splits and the tower back with the
        # live stage (the user, 1 Dec 2026: "During replay maybe lets remove all overlays ... bring back when it goes
        # back to live"); two runs compared: their lines' window, bottom right
        clip = tvshow.director.clip
        try:
            cmpw = _compare_window(clip, now) if clip is not None and clip.cmp else None
        except Exception:
            cmpw = None
        clean = col(row(sp(fill=1), bug, sp(fill=1)), sp(fill=1), row(sp(fill=1), cmpw) if cmpw else None)
        if wipe is not None:
            return stack(dict(clean, al='f', va='f'), dict(wipe, al='f', va='f'))
        return clean
    full = g == 'full'
    left = _tower(w, rows, fol, now, entries, codes) if full else None
    try:
        pop = _tricky(w, fol, now, entries, codes) if full else None
    except Exception:
        pop = None
    # (TV: no splits window; a driver's team radio under the tricky stage window while it plays: the user, 1 Dec 2026,
    # "I only need this for voice commentary of players ... lined up below the tricky stage window")
    radio_card = tvshow.speaker_card(a, w, commentator._booth, now, kit) if getattr(w, 'tv', False) else None
    right = col(_bug(w, now, fol is not None, bool(rows)), sp(h=14),
                _splits_panel(w, fol, now, entries[0].get('name') if entries else '', codes)
                if full and w.splits and not getattr(w, 'tv', False) else None,
                sp(h=12) if pop else None, pop,
                sp(h=12) if radio_card is not None else None, radio_card, al='r')
    top = row(left, sp(fill=1), right)
    # bottom left: the spectator menu when open (the user, 21 Nov 2026: "bottom left with a X to close"), and the
    # ACR DAILY mark, as a TV channel's in its corner
    mark = row(size(box(None, bg=RED), w=6, h=40, sk=-18, va='c'), sp(10),
               col(txt('ACR DAILY', 22, 'bold', WHITE, sp=60),
                   txt(_('REPLAY') if getattr(w, 'replay', None) is not None else
                       _('TV · LIVE COVERAGE') if getattr(w, 'tv', False) else _('LIVE COVERAGE'), 11, 'bold', SOFT,
                       sp=160)),
               va='b', al='l')
    # the keys, small under the mark (the user's players could not find how to change the driver or the camera, 26 Nov
    # 2026: "is it possible to switch to another driver directly from the live view?"). Not for a COPILOT's co-driver
    # (his keys are the notes'); the spectator menu says its own when open.
    hint = None
    if menu is None and not w.copilot():
        hint = txt(_('LEFT / RIGHT: replay 10 s  ·  ENTER: menu') if getattr(w, 'replay', None) is not None else
                   _('LEFT / RIGHT: fly to a driver  ·  F: back  ·  ENTER: menu') if w.free() else
                   _('LEFT / RIGHT: driver  ·  UP / DOWN: camera  ·  F: free cam  ·  ENTER: menu'), 12, 'semi', SOFT,
                   pad=[0, 6, 0, 0])
    # (no words of the commentators on screen: the user, 1 Dec 2026: "you don't need to write transcripts of what
    # commentators say. It's annoying")
    # (who the two are: on the titles now, not over the coverage; tvshow.hosts_cards)
    corner = col(menu, sp(h=14) if menu else None, mark, hint, va='b')
    if w.free():                                   # (FREE CAM: on nobody: no driver's bar or dash, how to fly it instead)
        bottom = row(corner, sp(fill=1), _free_keys(), va='b')
    elif fol is not None:
        dash = w and fol.dash_at(now)
        car_id = (w.ch() or {}).get('carId')
        for c in held.get('cars') or ():           # (an event of many cars: the followed one's own)
            if fol.car and (c.get('name') or '').lower() == fol.car.lower():
                car_id = c.get('id') or car_id
        bottom = row(corner, sp(fill=1), _dash(dash, car_id), sp(20), _driver_bar(w, fol, now, codes, country, team, car_id, sub=sub),
                     va='b')
    else:
        waiting = w.why_waiting(rows)
        if (not any(r.get('driver') for r in rows) or getattr(w, 'start_parked', False)) and g == 'full':
            # (nobody to show: the studio in the middle of the screen, the classification and the stage in turn; the
            # drivers' poll in its place while the booth talks it through: it was said over the results page with no
            # poll on screen, the user, 4 Dec 2026)
            poll = tvshow._middle_right(a, w, now, kit) if getattr(w, 'tv', False) else None
            mid = row(sp(fill=1), poll if poll is not None else _studio(w, entries, now, waiting), sp(fill=1))
            # (a driver's team radio over the studio too: a message recalled in a quiet moment had no card, the user,
            # 2 Dec 2026: "if commentars recall a voice message, let it show team radio - it doesnt show yet")
            studio = col(row(sp(fill=1), col(_bug(w, now, False, bool(rows)),
                                             sp(h=12) if radio_card is not None else None, radio_card, al='r')),
                         sp(fill=1), mid, sp(fill=1), row(corner, sp(fill=1), va='b'))
            if wipe is not None:                   # (a run looked back at: its wipe in, before the cut; out, after)
                return stack(dict(studio, al='f', va='f'), dict(wipe, al='f', va='f'))
            return studio
        wait_box = box(row(size(box(None, bg=RED, r=5), w=10, h=10, va='c'), sp(10), txt(waiting, 20, 'semi', WHITE, va='c')),
                       bg=NAVY, a=NA, p=[22, 14, 22, 14], va='b')
        # (in the middle of the screen, the corner beside it not pushing it over)
        bottom = stack(row(corner, sp(fill=1), va='b', al='f'), row(sp(fill=1), wait_box, sp(fill=1), va='b', al='f'))
    whole = col(top, sp(fill=1), bottom)
    mid = tvshow.middle(a, w, now, kit)
    if mid is not None:
        # (its own layer, just above the bottom row: in the column it took its height from the screen and pushed the
        # dash and the driver bar off the bottom edge, the user's TV, 2 Dec 2026)
        whole = stack(dict(whole, al='f', va='f'),
                      dict(col(sp(fill=1), mid, sp(h=MIDDLE_ABOVE)), al='f', va='f'))
    if wipe is not None:
        return stack(dict(whole, al='f', va='f'), dict(wipe, al='f', va='f'))
    return whole

def school_overlay(ig, w, now=None):
    """WATCH SCHOOL over the stage (ig_practice.watch_school): the school's free drive, no timing. Top right: LIVE (or
    STANDBY with nobody there) and SCHOOL · FREE DRIVE, the camera's name; top left: who is driving there (8 at most);
    bottom left: the driver followed (not on FREE CAM: the names are over every car there, freecam.lua); the spectator
    menu when open."""
    ds = w.drivers()
    fol = w.followed()
    anyone = bool(ds)
    live = box(row(size(box(None, bg=WHITE, r=5), w=10, h=10, va='c'), sp(8),
                   txt(_('LIVE'), 18, 'bold', WHITE, sp=120, va='c')), bg=RED, p=[12, 5, 14, 5]) if anyone else \
        box(txt(_('STANDBY'), 18, 'bold', WHITE, sp=120, va='c'), bg=NAVY3, p=[12, 5, 14, 5])
    name = box(txt(_('SCHOOL · FREE DRIVE'), 15, 'bold', WHITE, sp=100, va='c'), bg=NAVY, a=NA, p=[12, 6, 14, 6])
    cam = box(txt(watch_mod.CAM_NAMES.get(w.cam_name(), w.cam_name().upper()), 14, 'bold', WHITE, sp=120), bg=NAVY,
              a=NA, p=[12, 4, 12, 4], al='r')
    right = col(row(sp(fill=1), live, name), row(sp(fill=1), cam, pad=[0, 6, 0, 0]), al='r') \
        if w.graphics != 'off' else None
    lines = []
    if w.graphics == 'full':
        for d in ds[:8]:
            on = fol is not None and d.id == fol.id
            lines.append(box(txt(_fit(d.name or _('Driver'), 22), 15, 'bold' if on else 'semi', WHITE if on else SOFT),
                             bg=RED if on else NAVY, a=1.0 if on else NA, p=[12, 4, 12, 4], pad=[0, 2, 0, 0]))
    left = col(box(txt(_('IN THE SCHOOL NOW'), 13, 'bold', SOFT, sp=120), bg=NAVY3, p=[12, 4, 12, 4]), *lines) \
        if lines else None
    bottom = None
    if fol is not None and not w.free() and w.graphics != 'off':
        bottom = box(row(txt(_fit(fol.name or _('Driver'), 26), 24, 'bold', WHITE, va='c'),
                         txt('  ' + (getattr(fol, 'car', '') or ''), 16, 'semi', SOFT, va='c')),
                     bg=NAVY, a=NA, p=[18, 8, 18, 8])
    elif not anyone and w.graphics != 'off':
        bottom = box(txt(_('No drivers in free drive at the moment. FREE CAM is available with F.'), 18,
                         'semi', WHITE), bg=NAVY, a=NA, p=[18, 10, 18, 10])
    menu = _menu(w, fol) if w.menu is not None else None
    # (the bottom line in the middle: the school's own menu covers the screen's left third as the stage starts, and
    # hid it there, in the game 17 Dec 2026)
    return col(row(left, sp(fill=1), right, va='t'), sp(fill=1),
               row(menu, sp(fill=1)) if menu else None,
               row(sp(fill=1), bottom, sp(fill=1), va='b') if bottom else None, pad=[30, 30, 30, 40])


def start(ig, kind, slot, prefer=None, tv=False):
    """WATCH on a daily / a time trial: its stage set up in the game, the game on to the Service Park; at the start line
    the camera goes to the others (watch.py). prefer: the Steam id of the driver to follow first (WATCH's list). tv:
    TV's (ig_tv.py): the director picks the driver; else TV is over (another WATCH picked by hand)."""
    a = ig.app
    from . import ig_rtv
    ig_rtv.stop(a)                                # (a daily or a time trial watched: RANKED TV over)
    if not tv:
        from . import ig_tv
        ig_tv.stop(a)
    from . import ingamedrive, saveslot
    ch = ((a.dailies or {}).get(slot) or {}).get('ch') if kind == 'daily' else \
        ((getattr(a, 'tt', None) or {}).get(slot) or {}).get('ch')
    if not ch:
        return
    try:
        setup = None
        if tv and kind == 'daily':                # (TV: both dailies in one rally, NEXT STAGE moves between them)
            setup = tv_setup(a, slot)
        setup = setup or watch_setup(ch, ch['carId'], ch.get('weekend'))
    except (saveslot.SaveError, KeyError):
        return

    def begin():
        a.watch.start(kind, slot, prefer=prefer)
        a.watch.tv = tv
        if tv:
            a.watch.auto_driver, a.watch._auto_at = True, 0.0
            a.watch.graphics, a.watch.cam = 'full', 0     # (AUTO: the director's cameras)
    _when_ready(ig, lambda: _go(ig, setup, ch, begin))


def watch_setup(ch, car_id, rules=None):
    """The in-game set-up for watching a stage: its one stage with no Service Park before it (the game's NoZone: it
    goes straight to the stage, nothing to press; the user, 29 Nov 2026: "open the watch by skipping the service
    park"). Raises saveslot.SaveError."""
    from . import ingamedrive
    stages = [dict(s, service=False) for s in ingamedrive.daily_stages(ch)]
    return ingamedrive.setup_of(stages, car_id, rules, tail=True)


TV_STAGES = 6                     # TV's rally: the dailies' stages in turn, this many (moves before the menu is needed)


def tv_setup(a, slot):
    """TV's set-up (the user, 1 Dec 2026: "learn how to switch dailies without going back to the menu"): one Rally
    Weekend of the day's dailies in turn, the one to watch first (SS1 = daily `slot`, SS2 = the other, SS3 = `slot`...),
    so TV goes from one daily to the other with the game's own NEXT STAGE (ig_tv: retire, the results, NEXT STAGE),
    never through the main menu. a.tv['plan'] = the slot of each stage. None: only one daily, or the game can't take
    them in one rally (TV then sets each up from the menu, as before)."""
    from . import ingamedrive
    slots = sorted(s for s, d in (a.dailies or {}).items() if (d or {}).get('ch'))
    if slot not in slots or len(slots) < 2:
        return None
    other = next(s for s in slots if s != slot)
    plan = [slot if k % 2 == 0 else other for k in range(TV_STAGES)]
    stages = []
    for s in plan:
        ch = a.dailies[s]['ch']
        got = ingamedrive.daily_stages(ch)
        if len(got) != 1:
            return None                           # (a daily of several stages: not this way)
        stages.append(dict(got[0], service=False))
    ch0 = a.dailies[slot]['ch']
    try:
        setup = ingamedrive.setup_of(stages, ch0['carId'], ch0.get('weekend'), tail=True)
    except Exception:
        return None
    t = getattr(a, 'tv', None)
    if isinstance(t, dict):
        t['plan'], t['stage'] = plan, 0
    return setup


def _go(ig, setup, ch, begin):
    """WATCH's stage set up in the running game (begin: WATCH on, on that stage), the game straight on to the stage."""
    a = ig.app
    begin()
    a.watch.own_car = ch.get('car') or ch.get('carId')     # (the car the game is set up with: your own while watching)

    def ok():
        a.sub_l.configure(text=_('On the way to the stage: you watch from the start line.'))

    def old_way():
        a.watch.stop()
    a.sub_l.configure(text=_('Taking you to %s to watch...') % stage_name(ch))
    a.ingame_drive(setup, ok, 'WATCH', old_way, offer_restart=False)


def _when_ready(ig, go):
    """go() now if the running game can take WATCH's stage; a rally of the player's left in progress in it: asked first
    (WATCH sets its own stage up over it; the user 22 Nov 2026 was told "go to the main menu first" while there, a
    ranked rally left half-driven in the save); else what to do first."""
    from . import ingamedrive
    a = ig.app
    if ingamedrive.ready(a):
        go()
        return
    held = ingamedrive.held_by_rally(a)
    if held is not None:
        n = len(held.get('stages') or [])
        line = (_('Your rally in progress in the game (%d of %d stages driven) will be closed: WATCH sets up its own '
                  'stage. The stages you drove stay counted.') % (held.get('done') or 0, n)) if n else \
            _('Your rally in progress in the game will be closed: WATCH sets up its own stage.')
        ig.ask(_('WATCH'), [line], _('WATCH ANYWAY'), go)
        return
    ig.say(_('WATCH'), [_('Start the game first and wait for its main menu.')])


def event_held(x):
    """An event's stage to watch, from a line of WATCH's list (api.events_live): {'ch', 'judge', 'live', 'board', 'name',
    'eventId', 'kind', 'cars'}, or None (its stage not known well enough to set it up)."""
    st = x.get('stage') if isinstance(x.get('stage'), dict) else {}
    cars = [c for c in (x.get('cars') or []) if isinstance(c, dict) and c.get('id')]
    if not cars and isinstance(x.get('car'), dict) and x['car'].get('id'):     # (the event's car is its name, a string)
        cars = [x['car']]
    if not st.get('stageId') or not cars:
        return None
    no = int(x.get('stageNo') or 1)
    car = cars[0]
    from .rallyweekend import WEATHERS
    if st.get('weatherGame') not in WEATHERS:
        st = dict(st, weatherGame=None)
    if not isinstance(st.get('startSeconds'), (int, float)):
        st = dict(st, startSeconds=None)
    ch = {'id': 'league:%d:%d' % (int(x['eventId']), no - 1), 'track': st.get('track'), 'menuName': st.get('name'),
          'stageId': st['stageId'], 'car': car.get('name'), 'carId': car['id'], 'carAliases': car.get('aliases') or [],
          'route': st.get('route'), 'penaltyMs': 0, 'mode': 'weekend', 'eventId': x['eventId'], 'stageNo': no - 1,
          # (its weather / start time kept from this viewer: the game's own, any, as the car just watches)
          'weatherGame': st.get('weatherGame') or 'WT_CLEAR', 'startSeconds': st.get('startSeconds') or 12 * 3600,
          'weekend': None}           # (the game's default rules: only watching, nothing driven)
    judge = None
    if ch.get('route'):
        try:
            from .judge import Judge
            judge = Judge(ch)
        except Exception:
            judge = None
    return {'ch': ch, 'judge': judge, 'live': [], 'board': None, 'name': x.get('event') or '', 'eventId': x['eventId'],
            'kind': x.get('kind'), 'cars': cars, 'session': x.get('session'), 'ss': x.get('ss')}


def stage_label(w):
    """The stage watched, as its event numbers it (the server's `ss`: 'Shakedown', and SS1 after it), else its place."""
    ss = (w.held() or {}).get('ss') if w.kind == 'event' else None
    return _('Shakedown') if ss == 'Shakedown' else ss or 'SS%d' % w.slot


RANKED_POLL_S = 15.0                   # a ranked session watched: its queues (the stage's times) asked again this often


def ranked_board(a, held, no):
    """A ranked stage watched (its session: held['session'], from RANKED's WATCH LIVE): the stage's times so far as
    WATCH's board (the tower's best, the studio's classification), its session asked again every RANKED_POLL_S."""
    key = held.get('session')
    if not key:
        return
    at = getattr(a, '_lr_at', {}) or {}
    if hasattr(a, '_lr_poll') and time.monotonic() - at.get(key, -1e9) >= liverally.session_every(a, key, RANKED_POLL_S):
        a._lr_poll(key)
    v = (getattr(a, 'lr_data', None) or {}).get(key) or {}
    qs = v.get('queues') or []
    q = qs[no - 1] if 0 < no <= len(qs) else []
    rows = []
    for x in q:
        if x.get('timeMs') is None:
            continue
        team = x.get('team') if isinstance(x.get('team'), dict) else None
        rows.append({'name': x.get('name') or '', 'steamId': x.get('steamId'), 'country': x.get('country'),
                     'car': x.get('car') or '', 'totalMs': x['timeMs'],
                     'look': {'tag': {'text': team.get('tag'), 'color': team.get('color')}} if team and team.get('tag') else {}})
    rows.sort(key=lambda e: e['totalMs'])
    held['board'] = {'entries': rows}
    if v:
        from . import eventgap
        eventgap.update(held, v.get('standings'), no)      # (the live gap to the stage's leader)


def _ranked_x(a, key, no):
    """A ranked session's stage no (1..) as a line of WATCH's list (event_held's), from its session view."""
    v = (getattr(a, 'lr_data', None) or {}).get(key) or {}
    ev = v.get('event') or {}
    stages = ev.get('stages') or []
    if not (1 <= no <= len(stages)):
        return None
    qs = v.get('queues') or []
    sid = next((x.get('steamId') for x in (qs[no - 1] if no - 1 < len(qs) else []) if x.get('state') == 'driving'),
               None)
    name = a._lr_series_name(key[0]) if hasattr(a, '_lr_series_name') else key[0]
    st = stages[no - 1]
    route = (getattr(a, '_route_cache', None) or {}).get(st.get('track')) if isinstance(st, dict) else None
    if route and not st.get('route'):
        st = dict(st, route=route)       # (the session's view has none: fetched by start_ranked, the car on its road)
    return {'eventId': v.get('eventId') or ev.get('id'), 'kind': 'live', 'stageNo': no, 'stage': st,
            'cars': ev.get('cars') or [], 'car': ev.get('car'), 'event': '%s · %s' % (name, v.get('rally') or ''),
            'league': name, 'steamId': sid, 'session': key}


def _ranked_held(a, key, no):
    x = _ranked_x(a, key, no)
    held = event_held(x) if x else None
    if held is not None:
        from . import ig_rtv
        held['ranked'] = {'series': key[0], 'special': ig_rtv.special(key[0]),
                          'stages': len(((a.lr_data.get(key) or {}).get('event') or {}).get('stages') or [])}
    return held


def _fetch_routes(ig, key, no, crew=None):
    """The routes of a ranked session's stages from `no` on, not fetched yet (its view has none; without one WATCH
    can't tell where the car is: no stage clock, no splits, no finish call, ranked TV 1 Dec 2026), fetched in a thread,
    then start_ranked again. -> True when that is under way."""
    a = ig.app
    cache = a.__dict__.setdefault('_route_cache', {})
    stages = (((getattr(a, 'lr_data', None) or {}).get(key) or {}).get('event') or {}).get('stages') or []
    need = [s['track'] for s in stages[no - 1:] if isinstance(s, dict) and s.get('track') and s['track'] not in cache]
    api = getattr(a, 'api', None)
    if not need or api is None:
        return False

    def go():
        for track in need:
            try:
                cache[track] = api.route(track)
            except Exception:
                cache[track] = None              # (none: watched without it, as before)
        _c().ui(a.root, lambda: start_ranked(ig, key, no, routes_ready=True, **({'crew': crew} if crew else {})))
    import threading
    threading.Thread(target=go, daemon=True, name='ranked-routes').start()
    return True


def _c():
    from . import app
    return app


def start_ranked(ig, key, no, routes_ready=False, crew=None):
    """RANKED TV's WATCH (ig_rtv.py): session `key`'s stages from no on set up as one rally (NEXT STAGE moves on: drive.lua
    next_stage), WATCH on stage no as TV (the director, AUTO cameras, the studio's pages, the booth). crew: a CUSTOM crew
    event's co-driver (customcrew.py), {'driver': their driver's Steam id, 'notes': the stage's notes}: their driver's car
    only, from inside, the notes over it (no TV)."""
    a = ig.app
    from . import ingamedrive, saveslot
    if not routes_ready and _fetch_routes(ig, key, no, crew):
        return                            # (its stages' routes on their way: this again once they're here)
    held = _ranked_held(a, key, no)
    if held is None:
        ig.say(_('WATCH'), [_("This stage can't be watched from here.")])
        return
    if crew:                              # (a crew's co-driver: this stage only, their driver's car)
        held['crew'] = dict(crew)
        ch = held['ch']
        try:
            setup = watch_setup(ch, ch['carId'], None)
        except (saveslot.SaveError, KeyError, ValueError):
            ig.say(_('WATCH'), [_("This stage can't be watched from here.")])
            return
        from . import customcrew
        customcrew.begin(a, key, no, crew)
        _when_ready(ig, lambda: _go(ig, setup, ch, lambda: a.watch.start('event', no, event=held, prefer=crew.get('driver'))))
        return
    stages = []
    n = held['ranked']['stages'] or no
    from .ig_rtv import same_rally
    v = (getattr(a, 'lr_data', None) or {}).get(key) or {}
    for k in range(no, n + 1):
        h = _ranked_held(a, key, k)
        if h is None or (k > no and not same_rally(v, no, k)):     # (another country, or a rally of its own: later)
            break
        stages.append(dict(ingamedrive.daily_stages(h['ch'])[0], service=False))
    ch = held['ch']
    try:
        setup = ingamedrive.setup_of(stages, ch['carId'], None, tail=True)
    except (saveslot.SaveError, KeyError, ValueError):
        try:
            setup = watch_setup(ch, ch['carId'], None)        # (one stage, then: moves through the menu)
        except (saveslot.SaveError, KeyError, ValueError):
            ig.say(_('WATCH'), [_("This stage can't be watched from here.")])
            return

    def begin():
        _as_tv(a, 'event', no, held)
    _when_ready(ig, lambda: _go(ig, setup, ch, begin))


def _as_tv(a, kind, no, held):
    a.watch.start(kind, no, event=held)
    w = a.watch
    w.tv = True
    w.auto_driver, w._auto_at = True, 0.0
    w.graphics, w.cam = 'full', 0


def rewatch_ranked(a, key, no):
    """RANKED TV on stage no now, the game going there by NEXT STAGE (no set-up: the rally has it)."""
    held = _ranked_held(a, key, no)
    if held is not None:
        _as_tv(a, 'event', no, held)
        if callable(getattr(a.watch, 'next_stage', None)):
            a.watch.next_stage()              # (the menus between the stages: not WATCH left, ig_tv._rewatch)


def start_event(ig, x):
    """WATCH on an event's stage (a line of WATCH's list), following that driver first."""
    a = ig.app
    from . import ig_rtv, ig_tv
    ig_tv.stop(a)
    ig_rtv.stop(a)
    from . import ingamedrive, saveslot
    held = event_held(x)
    if held is None:
        ig.say(_('WATCH'), [_("This stage can't be watched from here.")])
        return
    ch = held['ch']
    try:
        setup = watch_setup(ch, ch['carId'], ch.get('weekend'))
    except (saveslot.SaveError, KeyError, ValueError):
        ig.say(_('WATCH'), [_("This stage can't be watched from here.")])
        return
    _when_ready(ig, lambda: _go(ig, setup, ch, lambda: a.watch.start('event', int(x.get('stageNo') or 1), event=held,
                                                                     prefer=x.get('steamId'))))
