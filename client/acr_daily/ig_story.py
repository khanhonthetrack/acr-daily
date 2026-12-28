"""STORY in the game: DON'T STOP (story.py). Its front, the warning before it, a scene playing (the game's own engine behind
a clear page, or its photograph; what is said under it, now and then something to read or to answer), the stage to drive next, the rally's table, the chapters, its
settings and its end; and over the stage, the subtitles. English only (docs/story-mode.md), so no _() here."""
import os

from . import cinesets, settings, story, storybots, storyscript
from .ingamekit import (ACC, BG, LINE2, MUTED, PAGE_W, PANEL, PANEL2, PICS_DIR, SOFT, WHITE, box, btn, col, img, kicker,
                        primary, quiet, row, scroll, size, sp, stack, txt)
from .judge import fmt_ms

try:
    from PIL import Image, ImageChops
except ImportError:
    Image = None

TAB = 'story'
PICS = os.path.join(story.DIR, 'pics')
PIC_H = 772                      # a scene's picture, across the page; the words under it
LINE_SZ = {'s': 25, 'm': 30, 'l': 37}
SUB_SZ = {'s': 22, 'm': 27, 'l': 34}
GOLD = 'FFD60A'


# ---------------------------------------------------------------------- pictures
def art(name, w, h, dim=0.0, fade=False):
    """One of the story's pictures (story/pics) cut to w x h, darkened by dim -> a PNG's path (made once), or None."""
    src = next((p for p in (os.path.join(PICS, name + x) for x in ('.jpg', '.png')) if os.path.exists(p)), None)
    if Image is None or src is None:
        return None
    out_dir = os.path.join(settings.DIR, PICS_DIR)
    out = os.path.join(out_dir, 'story-%s.%x-%dx%d-%d%s.png' % (name, os.path.getsize(src), w, h, round(dim * 100), 'f' if fade else ''))
    if os.path.exists(out):
        return out
    try:
        im = Image.open(src).convert('RGB')
        k = max(w / im.width, h / im.height)
        im = im.resize((max(w, round(im.width * k)), max(h, round(im.height * k))), Image.LANCZOS)
        x, y = (im.width - w) // 2, (im.height - h) // 2
        im = im.crop((x, y, x + w, y + h))
        if dim:
            im = Image.blend(im, Image.new('RGB', im.size, (6, 6, 8)), dim)
        if fade:
            shade = Image.new('L', (1, h))
            for i in range(h):
                shade.putpixel((0, i), round(240 * max(0.0, (i / h - 0.35) / 0.65) ** 1.3))
            im = Image.composite(Image.new('RGB', (w, h), (6, 6, 8)), im, shade.resize((w, h)))
        os.makedirs(out_dir, exist_ok=True)
        im.save(out + '.tmp', 'PNG')
        os.replace(out + '.tmp', out)
        return out
    except (OSError, ValueError):
        return None


def shade(w, h):
    """Dark to the left, under the words over a scene played live; no edge of it seen -> a PNG's path (made once), or None."""
    out = os.path.join(settings.DIR, PICS_DIR, 'story-shade2-%dx%d.png' % (w, h))
    if Image is None or os.path.exists(out):
        return out if Image is not None else None
    try:
        def soft(v, a, b):
            v = max(0.0, min(1.0, (v - a) / (b - a)))
            return v * v * (3 - 2 * v)
        across, down = Image.new('L', (w, 1)), Image.new('L', (1, h))
        for i in range(w):
            across.putpixel((i, 0), round(255 * soft(i / w, 0.0, 0.10) * (1 - soft(i / w, 0.34, 0.74))))
        for i in range(h):
            down.putpixel((0, i), round(205 * soft(i / h, 0.05, 0.45) * (1 - soft(i / h, 0.90, 1.0))))
        im = Image.new('RGBA', (w, h), (6, 6, 8, 0))
        im.putalpha(ImageChops.multiply(across.resize((w, h)), down.resize((w, h))))
        os.makedirs(os.path.dirname(out), exist_ok=True)
        im.save(out + '.tmp', 'PNG')
        os.replace(out + '.tmp', out)
        return out
    except (OSError, ValueError):
        return None


def paper(name, h):
    """A sheet to read (story/pics/paper-<name>.png) at height h -> its picture node, or None."""
    p = os.path.join(PICS, 'paper-%s.png' % name)
    if Image is None or not os.path.exists(p):
        return None
    try:
        with Image.open(p) as im:
            w = round(im.width * h / im.height)
    except OSError:
        return None
    return img(p, w, h)


# ---------------------------------------------------------------------- which page
def _view(ig):
    st, m = story.of(ig.app), ig.mem(TAB)
    if m.get('view') in ('settings', 'chapters', 'credits'):
        return m['view']
    if not m.get('in'):
        return 'front'
    if not st.data['warned']:
        return 'warning'
    if st.scene is not None:
        return 'scene'
    if st.wants_table():
        return 'table'
    if st.over():
        return 'over'
    return 'stage' if st.step()[1] == 'stage' else 'front'


def full(ig):
    """The page without the app's header (ingameapp.page): the warning and the scenes."""
    return _view(ig) in ('warning', 'scene')


def focus(ig):
    """The button the wheel / pad / keyboard starts on (ingameapp.state)."""
    v = _view(ig)
    if v == 'scene':
        a = story.of(ig.app).scene.ask
        return '%s.answer:%s' % (TAB, a['options'][0][0]) if a else TAB + '.next'
    return {'warning': TAB + '.warned', 'stage': TAB + '.drive', 'table': TAB + '.on', 'over': TAB + '.last',
            'front': TAB + '.go'}.get(v)


def _behind(ig):
    """The set that stands behind this page when no scene plays, or None."""
    v = _view(ig)
    return 'cover' if v == 'front' else ('dawn' if story.of(ig.app).flags.get('you') else 'road42') if v == 'over' else None


def backdrop(ig):
    """The film behind the front and the end (cinesets.Film), or None (ingameapp._film)."""
    name = _behind(ig) if story.of(ig.app).run is None else None
    if name is None:
        ig.story_back = None
    elif getattr(ig, 'story_back', None) is None or ig.story_back.name != name:
        ig.story_back = cinesets.Film()
        ig.story_back.to(name)
    return ig.story_back


def no_bar(ig):
    """No scroll bar beside the front and the end: they fit (ingameapp.page)."""
    return _behind(ig) is not None


def _wall(ig, w, h):
    """The picture of such a page: the set itself, or its photograph."""
    return img(shade(w, h), w, h) if ig.cine_seen() else img(art(_behind(ig), w, h, fade=True), w, h)


def opened(ig):
    story.of(ig.app)


def scroll_key(ig):
    return _view(ig)


def page(ig):
    return {'front': front, 'warning': warning, 'scene': scene, 'stage': stage, 'table': table, 'over': over,
            'chapters': chapters, 'settings': options, 'credits': credits}[_view(ig)](ig)


# ---------------------------------------------------------------------- the front
def over_pic(words, w, h, p):
    """Words over a picture w x h, p = [left, top, right, bottom] in from its edges."""
    return size(box(words, bg='-', p=p), w=w, h=h)


def front(ig):
    st = story.of(ig.app)
    w, h = PAGE_W, 850
    going = st.started()
    c = storyscript.chapter(st.step()[2])
    at = 'Chapter %d · %s' % (c['n'], c['title'].capitalize()) if going else 'Seven chapters · fourteen stages · about two hours'
    words = col(sp(h=1, fill=1),
                txt('A STORY IN SEVEN CHAPTERS', 17, 'bold', ACC, sp=200),
                txt(storyscript.TITLE, 118, 'bold', WHITE, sh=True, pad=[0, 0, 0, 0]),
                txt(storyscript.TAGLINE, 34, 'medium', SOFT, sh=True),
                txt('You are Daniel Kerr. You drive rally cars, you are loved by one woman and seeing another, and the men who '
                    'knew your father are dying in full view of everyone.', 22, 'medium', SOFT, wrap=True, sh=True, pad=[0, 22, 0, 0]),
                txt(at, 19, 'semi', WHITE, sh=True, pad=[0, 16, 0, 0]),
                row(primary(TAB + '.go', 'CONTINUE' if going else 'BEGIN'), sp(14),
                    quiet(TAB + '.view:chapters', 'CHAPTERS') if going else None, sp(14) if going else None,
                    quiet(TAB + '.view:settings', 'SETTINGS'), sp(14),
                    quiet(TAB + '.new', 'NEW STORY') if going else None, pad=[0, 24, 0, 0]),
                al='l')
    return stack(_wall(ig, w, h), over_pic(words, 1060, h, [56, 40, 0, 48]), al='l')


def warning(ig):
    return col(sp(h=150), row(sp(fill=1), size(col(
        txt('BEFORE YOU START', 19, 'bold', ACC, sp=200),
        txt(storyscript.WARNING, 30, 'medium', WHITE, wrap=True, pad=[0, 18, 0, 0]),
        txt(storyscript.WARNING2, 23, 'medium', SOFT, wrap=True, pad=[0, 20, 0, 0]),
        kicker('SCARES', pad=[0, 44, 0, 8]), choice(ig, 'scares', SCARE_WORDS),
        kicker('RIVALS', pad=[0, 26, 0, 8]), choice(ig, 'level', LEVEL_WORDS),
        txt('Best at night, with headphones.', 20, 'medium', MUTED, pad=[0, 36, 0, 0]),
        row(primary(TAB + '.warned', 'BEGIN'), sp(14), quiet(TAB + '.out', 'NOT NOW'), pad=[0, 26, 0, 0]), al='l'), w=1100),
        sp(fill=1)), sp(fill=1), al='f')


# ---------------------------------------------------------------------- a scene
def scene(ig):
    st = story.of(ig.app)
    s = st.scene
    line = s.line
    typed = line is not None and line['who'] in ('q', 'a')
    over_ = []
    if s.big:
        over_.append(col(sp(fill=1), txt(s.big[1], 27, 'bold', ACC, sp=300, j=1), txt(s.big[0], 104, 'bold', WHITE, j=1, sh=True),
                         sp(fill=1), al='c'))
    elif s.card is not None:
        over_.append(col(sp(fill=1), row(sp(fill=1), card(ig, st, s.card), sp(fill=1)), sp(fill=1), al='f'))
    elif typed:                                       # (the interview: typed, in the middle of nothing)
        over_.append(col(sp(fill=1), row(sp(fill=1), size(row(txt(line['who'].upper() + '.', 36, 'bold', ACC if line['who'] == 'q' else MUTED),
                                                             sp(26), txt(line['text'], 36, 'medium', WHITE, wrap=True, fill=1)), w=1040),
                                         sp(fill=1)), sp(fill=1), al='f'))
    if s.count:
        over_.append(col(row(box(row(txt('CAR', 21, 'bold', MUTED, sp=200, va='c'), sp(12), txt(str(s.count), 52, 'bold', WHITE)),
                                 bg='000000', a=0.55, p=[18, 4, 20, 4]), sp(fill=1), pad=[34, 26, 0, 0]), sp(fill=1), al='f'))
    live = ig.cine_seen()                             # (the game's own engine plays it behind the page: nothing over it)
    pic = art(s.pic, PAGE_W, PIC_H, dim=0.55 if s.big or s.card else 0.0) if s.pic != 'black' and not live else None
    face = img(pic, PAGE_W, PIC_H) if pic else size(box(None, bg='-' if live else '050506'), w=PAGE_W, h=PIC_H)
    shown = size(stack(face, *[dict(x, al='f', va='f') for x in over_]), w=PAGE_W, h=PIC_H)
    if s.ask:
        a = s.ask
        words = col(txt(a['text'], 34, 'bold', WHITE, j=1),
                    row(*[primary('%s.answer:%s' % (TAB, v), label, pad=[0 if i == 0 else 18, 0, 0, 0]) for i, (v, label) in
                          enumerate(a['options'])], pad=[0, 16, 0, 0]), al='c')
        foot = row(sp(fill=1), words, sp(fill=1))
        return col(shown, strip(foot) if live else size(foot, h=196, pad=[0, 22, 0, 0]), al='f')
    said = None
    if line is not None and not typed:
        name, colour, _v = storyscript.CAST[line['who']]
        sz = LINE_SZ[st.opts['size']]
        said = col(txt(name, 17, 'bold', colour, sp=160) if name else None,
                   txt(line['text'], sz, 'medium', WHITE if line['who'] != 'danv' else SOFT, wrap=True, pad=[0, 3, 0, 0]))
    keys = row(btn(TAB + '.next', 'NEXT', bg=PANEL2, hov=ACC, foc=ACC, fg=WHITE, sz=17, f='bold', sp=80, p=[20, 9, 20, 9], r=2), sp(10),
               quiet(TAB + '.skip', 'SKIP SCENE'), sp(10), quiet(TAB + '.out', 'LEAVE'), va='b')
    foot = row(size(said, w=1290) if said else sp(w=1290), sp(fill=1), keys, al='f')
    return col(shown, strip(foot) if live else size(foot, h=196, pad=[0, 22, 0, 0]), al='f')


def strip(foot):
    """The words of a scene that plays live: they are over the picture, so on a dark strip."""
    return size(box(foot, bg='000000', a=0.62, p=[34, 18, 34, 18]), h=218)


def card(ig, st, c):
    """Something to read in a scene."""
    kind = c['kind']
    if kind == 'phone':
        return size(box(col(row(txt(c['who'], 20, 'bold', 'FF9FB2', sp=120), sp(fill=1), txt('now', 17, 'medium', MUTED)),
                            txt(c['words'], 33, 'medium', WHITE, wrap=True, pad=[0, 12, 0, 0])),
                        bg='1B1B20', p=[30, 24, 30, 28], r=16, ol='34343C'), w=680)
    if kind == 'paper':
        name = c['name']
        return paper(name, PIC_H - 24) or box(txt(name, 24), bg=PANEL, p=[40, 40, 40, 40])
    if kind == 'name':
        return txt(st.who().upper(), 74, 'bold', WHITE, j=1, sh=True)
    if kind == 'entry':
        last = storybots.LAST_CAR
        rows = [(last - 2 + i, who, 'Peugeot 208 Rally4') for i, who in enumerate([c[0] for c in storybots.CREWS[-2:]] + [st.who()])]
        lines = [row(size(txt(str(n), 30, 'bold', WHITE if n == last else MUTED), w=80), size(txt(who, 30, 'bold' if n == last else 'medium',
                     WHITE if n == last else MUTED), w=520), txt(car, 24, 'medium', SOFT if n == last else MUTED, va='c'),
                     pad=[0, 0 if i == 0 else 10, 0, 0]) for i, (n, who, car) in enumerate(rows)]
        return size(box(col(txt('CWMBIGA · SPECIAL STAGE 12', 18, 'bold', ACC, sp=160), txt('ORDER ON THE ROAD', 18, 'bold', MUTED, sp=160,
                                                                                           pad=[0, 2, 0, 20]), *lines),
                        bg='0D0D10', a=0.92, p=[44, 34, 44, 38], ol=LINE2), w=1010)
    return data_card(st, c['rows'])


def data_card(st, what):
    if what == 'board':
        r = st.data['results'].get('c4s2') or {}
        b = r.get('board') or {}
        rows = [('CAR', '1 · Daniel Kerr / Gareth Pryce'), ('PLACE', 'Cwmbiga, 7.08 km. SOS board out.')]
        if b:
            rows += [('SPEED AT THE BOARD', '%d km/h' % b['kmh']), ('THROTTLE', '%d %%' % b['gas'])]
        if st.flags.get('signe'):
            rows.append(('STOOD STILL BEFORE IT', '%.1f seconds' % max(1.5, r.get('stood') or 0)))
        rows.append(('THEN', 'Drove on.'))
        head = 'CAR 1 · ON-BOARD DATA'
    else:
        n, of_ = st.stops()
        rows = [('WENT PAST', str(storybots.LAST_CAR - 1)), ('STOPPED', '0'), ('DANIEL KERR, 34', 'Died at 04:50.'),
                ('ASKED FOR YOUR HELP, IN THIS STORY', str(of_)), ('YOU STOPPED FOR', str(n))]
        head = 'CWMBIGA · SPECIAL STAGE 12'
    return size(box(col(txt(head, 18, 'bold', ACC, sp=160, pad=[0, 0, 0, 16]),
                        *[row(size(txt(k, 19, 'bold', MUTED, sp=60, va='c'), w=440), txt(v, 29, 'semi', WHITE), pad=[0, 8, 0, 0]) for k, v in rows]),
                    bg='0D0D10', a=0.92, p=[44, 34, 44, 40], ol=LINE2), w=1020)


# ---------------------------------------------------------------------- the stage to drive
def stage(ig):
    st = story.of(ig.app)
    _key, _kind, cid, sid, _w = st.step()
    c, s = storyscript.stage(sid)
    ch = st.challenge(sid)
    n = [x['id'] for x in c['stages']].index(sid) + 1
    left_w, right_w = 1180, PAGE_W - 1180 - 24
    going = st.run is not None
    facts = ' · '.join((ch['car'], ch['weatherLabel'], ch['timeLabel'], '%.1f km' % (ch['lengthM'] / 1000.0)))
    goal = None
    if c['goal']:
        goal = 'Goal: top %d in %s. The story goes on either way.' % (c['goal'], c['place'].capitalize() if c['place'] != 'MONTE CARLO' else 'Monte Carlo')
    words = col(sp(h=1, fill=1), txt('CHAPTER %d · %s' % (c['n'], c['title']), 18, 'bold', ACC, sp=160),
                txt(s['name'], 72, 'bold', WHITE, sh=True), txt(facts, 21, 'semi', SOFT, sh=True, pad=[0, 2, 0, 0]),
                txt(s['say'], 24, 'medium', WHITE, wrap=True, sh=True, pad=[0, 16, 0, 0]) if s['say'] else None,
                al='l')
    shown = stack(img(art(s.get('pic', c['pic']), left_w, 560, fade=True), left_w, 560), over_pic(words, left_w, 560, [40, 30, 40, 34]))
    buttons = row(primary(TAB + '.drive', 'DRIVE') if not going else txt('The game has it. START STAGE at the Service Park.', 22, 'semi', WHITE, va='c'),
                  sp(14), quiet(TAB + '.pass', 'CARRY ON WITHOUT DRIVING IT') if not going else quiet(TAB + '.drop', 'CANCEL'), sp(14),
                  quiet(TAB + '.view:settings', 'SETTINGS'), pad=[0, 20, 0, 0])
    left = size(col(shown, buttons, txt(st.msg, 19, 'medium', GOLD, wrap=True, pad=[0, 14, 0, 0]) if st.msg and not going else None,
                    txt(goal, 19, 'medium', SOFT, wrap=True, pad=[0, 14, 0, 0]) if goal else None), w=left_w)
    rows = st.table(cid, c['stages'][n - 2]['id']) if n > 1 and c['stages'][n - 2]['id'] not in story.QUIET else []
    right = size(col(kicker('AFTER STAGE %d' % (n - 1)), sheet(rows, right_w, 9)), w=right_w) if rows else \
        size(col(kicker(c['place'] + ' · ' + c['date']), txt(s.get('about', c['about']), 23, 'medium', SOFT, wrap=True, pad=[0, 12, 0, 0])), w=right_w)
    return row(left, sp(24), right)


def sheet(rows, w, n):
    """The table's first n lines, and the player's own if it is further down."""
    show = rows[:n]
    mine = next((r for r in rows if r['me']), None)
    if mine is not None and mine not in show:
        show = rows[:n - 1] + [mine]
    out = []
    for r in show:
        fg = WHITE if r['me'] else SOFT
        t = 'OUT' if r['out'] else fmt_ms(r['ms'], 1) if r['pos'] == 1 else '+' + fmt_ms(r['gap'], 1).lstrip('0:') if r['gap'] >= 1000 else '+0.%d' % (r['gap'] // 100)
        out.append(box(row(size(txt(str(r['pos'] or '-'), 20, 'bold', fg), w=44), size(txt(r['driver'], 20, 'bold' if r['me'] else 'medium', fg), fill=1),
                           txt(t, 20, 'semi', fg)), bg=ACC if r['me'] else PANEL, p=[14, 7, 14, 7], pad=[0, 0 if not out else 4, 0, 0]))
    return size(col(*out, pad=[0, 12, 0, 0]), w=w)


def table(ig):
    st = story.of(ig.app)
    sid = st.wants_table()
    c, s = storyscript.stage(sid)
    r = st.data['results'].get(sid) or {}
    last = sid == c['stages'][-1]['id']
    rows = st.table(c['id'], sid)
    pos = next((x['pos'] for x in rows if x['me']), None)
    met = st.goal_met(c['id']) if last else None
    lines = [txt(c['place'] + (' · FINAL' if last else ' · AFTER ' + s['name']), 18, 'bold', ACC, sp=160),
             txt('P%d' % pos if pos else 'OUT', 110, 'bold', WHITE),
             txt('%s   %s' % (s['name'].capitalize(), fmt_ms(r.get('ms'), 1)), 26, 'semi', SOFT)]
    if r.get('helped'):
        lines.append(txt('The stewards gave you a notional time: you stopped to help.', 21, 'medium', '7FD1AE', wrap=True, pad=[0, 14, 0, 0]))
    if r.get('how') == 'passed':
        lines.append(txt('Not driven.', 21, 'medium', MUTED, pad=[0, 14, 0, 0]))
    if met is not None:
        lines.append(txt('Goal reached: top %d.' % c['goal'] if met else 'Goal missed: top %d. The story goes on.' % c['goal'], 23, 'semi',
                         '7FD1AE' if met else GOLD, wrap=True, pad=[0, 14, 0, 0]))
    lines.append(row(primary(TAB + '.on', 'CONTINUE'), sp(14), quiet(TAB + '.again', 'DRIVE IT AGAIN'), pad=[0, 34, 0, 0]))
    return row(size(col(*lines, al='l'), w=720), sp(40), sheet(rows, PAGE_W - 760, 14))


# ---------------------------------------------------------------------- its end, the chapters, the settings
def over(ig):
    st = story.of(ig.app)
    good = bool(st.flags.get('you'))
    n, of_ = st.stops()
    form = 'You signed the form: YES, there was a board.' if st.flags.get('form_yes') else \
        'You signed the form: NO board was shown.' if st.flags.get('form_no') else None
    both = len(st.data['endings']) > 1
    words = col(sp(h=1, fill=1), txt('THE END', 18, 'bold', ACC, sp=200),
                txt('You stopped.' if good else 'You drove on.', 92, 'bold', WHITE, sh=True),
                txt('%d people in this story needed somebody to stop. You stopped for %d.' % (of_, n), 27, 'medium', SOFT, wrap=True, sh=True),
                txt(form, 23, 'medium', SOFT, wrap=True, sh=True, pad=[0, 10, 0, 0]) if form else None,
                txt('You have seen both ends.' if both else 'It can end another way.', 23, 'medium', WHITE, sh=True, pad=[0, 10, 0, 0]),
                row(primary(TAB + '.last', 'DRIVE THE LAST ROAD AGAIN'), sp(14), quiet(TAB + '.view:chapters', 'CHAPTERS'), sp(14),
                    quiet(TAB + '.view:credits', 'CREDITS'), sp(14), quiet(TAB + '.new', 'NEW STORY'), pad=[0, 28, 0, 0]),
                al='l')
    return stack(_wall(ig, PAGE_W, 850), over_pic(words, 1240, 850, [56, 40, 0, 48]), al='l')


def chapters(ig):
    st = story.of(ig.app)
    w = (PAGE_W - 3 * 18) // 4
    tiles = []
    for c in storyscript.CHAPTERS:
        known = st.reached(c['id'])
        face = img(art(c['pic'], w, 300, fade=True, dim=0.0 if known else 0.86), w, 300)
        words = col(sp(h=1, fill=1), txt('CHAPTER %d' % c['n'], 15, 'bold', ACC if known else MUTED, sp=140),
                    txt(c['title'] if known else '???', 27, 'bold', WHITE if known else MUTED, wrap=True, sh=True),
                    txt(c['place'] + ' · ' + c['date'].split(' ')[-1] if known else 'Not reached yet', 16, 'medium', SOFT if known else MUTED),
                    al='l')
        node = stack(face, over_pic(words, w, 300, [20, 16, 20, 18]))
        tiles.append(btn('%s.replay:%s' % (TAB, c['id']), c=node, bg=BG, hov=ACC, p=[3, 3, 3, 3]) if known else box(node, bg=BG, p=[3, 3, 3, 3]))
    rows = [row(*[dict(t, pad=[0 if i == 0 else 12, 0, 0, 0]) for i, t in enumerate(tiles[k:k + 4])], pad=[0, 0 if k == 0 else 12, 0, 0])
            for k in (0, 4)]
    return col(row(txt('CHAPTERS', 34, 'bold', WHITE, va='c'), sp(fill=1), quiet(TAB + '.view:', 'BACK')),
               txt('Play one again from its start: the story goes on from there, as it was then.', 20, 'medium', MUTED, pad=[0, 4, 0, 18]), *rows)


SCARE_WORDS = (('full', 'FULL'), ('soft', 'SOFT'), ('off', 'OFF'))
LEVEL_WORDS = (('easy', 'EASY'), ('normal', 'NORMAL'), ('hard', 'HARD'))
SIZE_WORDS = (('s', 'SMALL'), ('m', 'MEDIUM'), ('l', 'LARGE'))
SAY = {'scares': {'full': 'Figures in the road, loud sounds, the lights going out.',
                  'soft': 'Figures beside the road, quieter sounds, less dark.',
                  'off': 'No sudden sounds, no apparitions. Only the people the story needs are there.'},
       'level': {'easy': 'Rivals a little slower.', 'normal': 'Rivals at about your own pace.', 'hard': 'Rivals who want it more than you.'}}


def choice(ig, key, words):
    on = story.of(ig.app).opts[key]
    cells = [btn('%s.set:%s=%s' % (TAB, key, v), label, bg=WHITE if v == on else PANEL2, hov=ACC, foc=ACC, fg=BG if v == on else SOFT,
                 hfg=WHITE, sz=18, f='bold', sp=60, p=[22, 9, 22, 9], r=2, pad=[0 if i == 0 else 8, 0, 0, 0]) for i, (v, label) in enumerate(words)]
    say = SAY.get(key, {}).get(on)
    return row(*cells, sp(24), txt(say, 19, 'medium', MUTED, va='c') if say else None)


def volume(ig, key):
    v = story.of(ig.app).opts[key]
    b = lambda d, s: btn('%s.vol:%s=%d' % (TAB, key, max(0, min(100, v + d))), s, bg=PANEL2, hov=ACC, foc=ACC, fg=WHITE, sz=20, f='bold',   # noqa: E731
                         p=[18, 6, 18, 6], r=2)
    return row(b(-10, '-'), size(txt('%d' % v, 24, 'bold', WHITE, j=1, va='c'), w=80, va='c'), b(10, '+'))


def options(ig):
    st = story.of(ig.app)

    def line(name, node, say=None):
        return box(row(size(col(txt(name, 21, 'bold', WHITE), txt(say, 16, 'medium', MUTED, wrap=True) if say else None), w=360, va='c'),
                       node), bg=PANEL, p=[24, 16, 24, 16], pad=[0, 8, 0, 0])
    return col(row(txt('STORY SETTINGS', 34, 'bold', WHITE, va='c'), sp(fill=1), quiet(TAB + '.view:', 'BACK')), sp(h=10),
               line('SCARES', choice(ig, 'scares', SCARE_WORDS)), line('RIVALS', choice(ig, 'level', LEVEL_WORDS)),
               line('SUBTITLES', choice(ig, 'size', SIZE_WORDS)), line('MUSIC', volume(ig, 'music')), line('SOUNDS', volume(ig, 'sfx')),
               line('VOICES', volume(ig, 'voice'), 'The lines are not recorded yet: subtitles only for now.' if not voices() else None),
               txt('The story keeps its own times. Nothing in it counts for the dailies, for RANKED, for credits or for your rating.', 18,
                   'medium', MUTED, wrap=True, pad=[0, 18, 0, 0]),
               row(quiet(TAB + '.view:credits', 'CREDITS'), pad=[0, 16, 0, 0]) if st else None)


def voices():
    d = os.path.join(story.DIR, 'voice')
    try:
        return any(x.endswith('.mp3') for x in os.listdir(d))
    except OSError:
        return False


def credits(ig):
    """Who made what is not ours (story/CREDITS.txt: a line each)."""
    try:
        with open(os.path.join(story.DIR, 'CREDITS.txt'), encoding='utf-8') as f:
            lines = [x.rstrip() for x in f]
    except OSError:
        lines = []
    out = [txt(x[2:], 19, 'bold', ACC, sp=100, pad=[0, 18, 0, 4]) if x.startswith('# ') else txt(x, 18, 'medium', SOFT, wrap=True, pad=[0, 2, 0, 0])
           for x in lines if x]
    return col(row(txt('CREDITS', 34, 'bold', WHITE, va='c'), sp(fill=1), quiet(TAB + '.view:', 'BACK')), scroll(*out, id='story:credits', fill=1), fill=1)


# ---------------------------------------------------------------------- what is pressed
def click(ig, action, arg):
    st, m = story.of(ig.app), ig.mem(TAB)
    if action == 'view':
        m['view'] = arg
    elif action == 'go':
        m['in'] = True
        if not st.data['snap']:
            st.go(st.data['at'])
        if st.data['warned'] and st.step()[1] == 'scene' and st.scene is None and not st.wants_table() and not st.over():
            st.play()
    elif action == 'warned':
        st.data['warned'] = True
        st.save()
        if st.step()[1] == 'scene' and st.scene is None:
            st.play()
    elif action == 'out':
        m['in'], st.scene = False, None
        st.sound.stop()
    elif action == 'next' and st.scene is not None:
        st.scene.next()
    elif action == 'skip' and st.scene is not None:
        st.scene.skip()
    elif action == 'answer' and st.scene is not None:
        st.scene.answer(arg)
    elif action == 'drive':
        st.drive(ig)
    elif action == 'drop':
        st._off()
        st.msg = ''
    elif action == 'pass':
        ig.ask('CARRY ON WITHOUT DRIVING IT?', ['It counts as the slowest time there, and as driving past whoever needed you to stop.'],
               'CARRY ON', st.pass_stage)
    elif action == 'on':
        st.table_seen()
    elif action == 'again':
        st.drive_again()
    elif action == 'last':
        st.last_road()
        st.play()
    elif action == 'replay' and arg:
        def go():
            m['view'], m['in'] = None, True
            st.replay(arg)
            st.play()
        ig.ask('PLAY CHAPTER %s AGAIN?' % arg[1:], ['What you did from there on is forgotten; the endings you have seen are kept.'], 'PLAY', go)
    elif action == 'new':
        def new():
            m['view'], m['in'] = None, True
            st.begin()
            st.play()
        ig.ask('A NEW STORY?', ['From the very first scene. The endings you have seen are kept.'], 'NEW STORY', new, safe=True)
    elif action in ('set', 'vol') and arg and '=' in arg:
        k, _s, v = arg.partition('=')
        st.option(k, v)


# ---------------------------------------------------------------------- over the stage
def overlay(ig):
    """The subtitles over a story stage, or None."""
    st = story.of(ig.app)
    if not st.on() or st.run is None or st.run.now_line is None:
        return None
    b = st.run.now_line
    name, colour, _v = storyscript.CAST[b['who']]
    sz = SUB_SZ[st.opts['size']]
    if b['who'] == 'q':
        return col(sp(fill=1), txt(b['text'], sz + 10, 'medium', WHITE, j=1, sh=True), sp(fill=1), al='c', fill=1)
    words = col(txt(name, 15, 'bold', colour, sp=160, j=1) if name else None,
                txt(b['text'], sz - 3 if b.get('quiet') else sz, 'medium', SOFT if b.get('quiet') or b['who'] == 'danv' else WHITE, wrap=True, j=1,
                    pad=[0, 2, 0, 0]), al='c')
    return col(sp(fill=1), row(sp(fill=1), size(box(words, bg='000000', a=0.62, p=[26, 10, 26, 13], r=3), maxw=1040), sp(fill=1)), sp(h=118),
               al='f', fill=1)
