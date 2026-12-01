"""After a run, on the game's menu pages only, a questionnaire: one multiple-choice question of many (questions.json),
and a line of the driver's own (the user, 1 Dec 2026: "remove the window where people write comments, so that they just
write in the menu. Also, instead of just asking for a single comment, make a questionare (1 multiple choice question
and 1 single comment). This multiple choice question is a from a pool of a lot of question").

The question is picked by the run (the same one each time the pages open), in the app's language. SEND: the answer and
the line go together as the run's comment (api.comment q, a; the server keeps both, src/comments.js); the line alone
shows on the timing sheet as before. LATER: put away (it is not asked again for that run). TV's reporter tells the
answers (tvshow.Reporter, server src/tvreporter.js)."""
import hashlib
import json
import os
import threading

from . import i18n
from .i18n import _

PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'questions.json')
_pool = None


def pool():
    global _pool
    if _pool is None:
        try:
            with open(PATH, encoding='utf-8') as f:
                _pool = [q for q in json.load(f).get('questions') or () if q.get('id') and q.get('a')]
        except (OSError, ValueError):
            _pool = []
    return _pool


def words(d, lang=None):
    """A question's or an answer's words in the app's language (English where it has none)."""
    lang = lang or i18n.lang()
    return (d or {}).get(lang) or (d or {}).get('en') or ''


def question_for(on, sid=''):
    """The question asked on this run: one of the pool, always the same for it."""
    qs = pool()
    if not qs:
        return None
    k = int(hashlib.sha1(('%s|%s' % (on, sid)).encode('utf-8')).hexdigest()[:8], 16)
    return qs[k % len(qs)]


def by_id(qid):
    return next((q for q in pool() if q['id'] == qid), None)


def offer(app, o, title=None):
    """A run that can be answered on (commentui.offer_comment's offer: {on, what, kind, short}): the questionnaire,
    waiting on the menu's pages."""
    q = question_for(o['on'], app.s.get('steamId') or '')
    if q is None:
        return
    done = getattr(app, 'quiz_done', None)
    if done is None:
        done = app.quiz_done = set()
    if o['on'] in done:
        return
    app.quiz = {'on': o['on'], 'what': o['what'], 'kind': o['kind'], 'short': o['short'],
                'title': title or _('%s · YOUR RUN') % o['short'], 'q': q['id'], 'a': None, 'text': '',
                'state': 'ask', 'err': None}


def pending(app):
    z = getattr(app, 'quiz', None)
    return z if z and z.get('state') in ('ask', 'sending', 'failed') else None


def pick(app, i):
    z = pending(app)
    q = by_id(z['q']) if z else None
    if q and 0 <= i < len(q['a']):
        z['a'] = i


def typed(app, words_):
    z = pending(app)
    if z is not None:
        z['text'] = (words_ or '')[:200]


def later(app):
    z = getattr(app, 'quiz', None)
    if z:
        app.quiz_done = getattr(app, 'quiz_done', None) or set()
        app.quiz_done.add(z['on'])
        app.quiz = None


def send(app, ui):
    """SEND: the answer and the line to the server (a thread); ui(fn, *args): back on the app's own thread."""
    z = pending(app)
    if z is None or (z['a'] is None and not z['text'].strip()):
        return
    z['state'], z['err'] = 'sending', None

    def go():
        try:
            if z['on'].startswith('event:'):
                app.flush_leagues()
            app.api.comment(z['on'], z['text'].strip(), z['q'] if z['a'] is not None else None, z['a'])
            err = None
        except Exception as e:                      # (ApiError, the network)
            err = str(e)
        ui(done, err)

    def done(err):
        if err:
            z['state'], z['err'] = 'failed', err
            return
        z['state'] = 'sent'
        app.quiz_done = getattr(app, 'quiz_done', None) or set()
        app.quiz_done.add(z['on'])
        app.quiz = None
        try:
            app.sub_l.configure(text=_('Thanks! Your answer is in.'))
            if z['kind'] == 'daily':
                app.refresh_board()
        except Exception:
            pass
    threading.Thread(target=go, daemon=True).start()


def panel(app, kit):
    """The questionnaire on the menu's pages (ingameapp.card_bar) -> node, or None: nothing to answer."""
    z = pending(app)
    q = by_id(z['q']) if z else None
    if q is None:
        return None
    box, col, row, sp, size, txt, edit, primary, quiet, btn = (kit[k] for k in (
        'box', 'col', 'row', 'sp', 'size', 'txt', 'edit', 'primary', 'quiet', 'btn'))
    c = kit['c']
    head = col(txt(z['title'], 20, 'bold', c['WHITE']), txt(z['what'], 16, 'medium', c['SOFT'], pad=[0, 2, 0, 0]))
    choices = []
    for i, a in enumerate(q['a']):
        on = z['a'] == i
        choices.append(btn('quiz:pick:%d' % i, words(a), bg=c['WHITE'] if on else c['PANEL2'], hov=c['ACC'],
                           foc=c['ACC'], fg=c['BG'] if on else c['SOFT'], hfg=c['WHITE'], sz=16, f='semi',
                           p=[14, 7, 14, 7], r=2, ol=c['LINE2'], pad=[0 if not choices else 8, 0, 0, 0]))
    field = size(box(edit('quiz.words', z['text'], _('A line on your run (optional)'), fill=1), bg=c['PANEL2'],
                     p=[12, 7, 12, 7], r=2, ol=c['LINE2']), w=560, va='c')
    sending = z['state'] == 'sending'
    buttons = row(primary('quiz:send', _('SENDING…') if sending else _('SEND')), sp(8), quiet('quiz:close', _('LATER')),
                  va='c')
    note = z['err'] and txt(_('Not sent: %s') % z['err'], 15, 'medium', c['BAD'], wrap=True, pad=[0, 6, 0, 0])
    return box(col(row(head, sp(fill=1), buttons, va='c'),
                   txt(words(q['q']), 19, 'semi', c['WHITE'], pad=[0, 12, 0, 8]),
                   row(*choices, va='c'), sp(h=10), field, note),
               bg=c['PANEL'], p=[18, 12, 18, 14], r=3, ol=c['ACC'], pad=[0, 12, 0, 0])
