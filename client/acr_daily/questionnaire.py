"""After a run, on the game's menu pages only, a questionnaire: one multiple-choice question of many (questions.json)
(the user, 1 Dec 2026: "make a questionare ... This multiple choice question is a from a pool of a lot of question"),
then the comment on the run (the user, 1 Dec 2026: "There should be a MCQ, AND THEN (by clicking next), write a
comment"). The free text is the run's comment only: TV's reporter never reads it out.

The question is picked by the run (the same one each time the pages open), in the app's language. NEXT: the comment box
(the line sent on that run before in it); BACK: the question again. SEND: the answer and the comment to the server
(api.comment with q, a and the text; the box left empty: a line written on that run before stays as it was,
src/comments.js). LATER: put away (it is not asked again for that run). TV's reporter tells the answers in recorded
words (tvshow.Reporter: the booth's handover with the driver's name and time, then hers for that answer)."""
import hashlib
import json
import os
import re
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


FULL_KINDS = ('daily', 'live')    # the whole interview (question, voice, text): a daily and a ranked stage only (the user,
                                  # 2 Dec 2026: "only daily and ranked get 3 questions. The rest gets only 1 question (text
                                  # a comment about the stage)")


def question_for(on, sid=''):
    """The question asked on a daily / a ranked stage: one of the pool, the same for every driver of it (the user,
    2 Dec 2026: "The same MCQ question should be asked on the daily. So, there is one global mcq for daily 1, global mcq
    for daily 2. Similar for ranked. Then survey makes sense"). sid: not used any more (it made one each)."""
    qs = pool()
    if not qs:
        return None
    k = int(hashlib.sha1(str(on).encode('utf-8')).hexdigest()[:8], 16)
    return qs[k % len(qs)]


def by_id(qid):
    return next((q for q in pool() if q['id'] == qid), None)


def wanted(app):
    """SETTINGS > Post-race interview: asked after a run (on at first), or never."""
    return (getattr(app, 's', None) or {}).get('interview', True) is not False


TABS = ('question', 'voice', 'text')   # the interview's steps, in order (1 of 3, 2 of 3, 3 of 3)


def parts(app):
    """SETTINGS > What to ask: the steps the driver wants of the three (NemethR, 25 Dec 2026: "I never add an audio
    message, would there be an option to just not even show it"); all three until they pick, never none."""
    p = (getattr(app, 's', None) or {}).get('interviewParts')
    p = tuple(t for t in TABS if t in p) if isinstance(p, (list, tuple)) else ()
    return p or TABS


def set_part(app, part, on):
    """One of the three switched on or off (the last one on stays on: none at all is SETTINGS' switch above it). The
    interview up now follows. -> changed?"""
    now = parts(app)
    want = tuple(t for t in TABS if (on if t == part else t in now))
    if part not in TABS or want == now or not want:
        return False
    app.s['interviewParts'] = list(want)
    z = pending(app)
    if z is not None and z['state'] in ('ask', 'failed'):
        left = _tabs_for(app, z.get('full', True), z.get('q'))
        if not left:
            later(app)
        else:
            z['tabs'] = left
            if z.get('tab') not in left:
                m = getattr(app, '_mic', None)
                if m is not None and m.state == 'recording':
                    m.stop()
                _to(z, left[0])
    return True


def _tabs_for(app, full, q):
    """The steps of an interview for this driver: those they want (a run asked for its text alone: that, or none)."""
    return tuple(t for t in parts(app) if (full or t == 'text') and (t != 'question' or q))


def _tabs(z):
    return z.get('tabs') or (TABS if z.get('full', True) else ('text',))


def turned_off(app):
    """Switched off in SETTINGS: the one up goes, as LATER does it (one being sent still goes)."""
    z = pending(app)
    if z is not None and z.get('state') in ('ask', 'failed'):
        later(app)


HELD_KINDS = ('live',)            # a ranked session's stages: their interviews once the session is over (#159)


def _session_on(app, on):
    """Is the ranked session the run `on` ('event:<id>/<k>') belongs to still going for me (a stage of it left to drive,
    not out)? Its break is a minute or two: no time for the interview ("there's no chance im taking the time to write out
    a thing when I've got 1min to get ready for the next stage", strandedcomrade, #159, 18 Dec 2026)."""
    m = re.match(r'^event:(\d+)/(\d+)$', str(on or ''))
    run = getattr(app, 'league_run', None)
    if not m or not run or run.get('over'):
        return False
    ev = run.get('ev') or {}
    if str(ev.get('id')) != m.group(1):
        return False
    return int(m.group(2)) + 1 < len(ev.get('stages') or ())


def _held(app):
    h = getattr(app, 'quiz_held', None)
    if not isinstance(h, list):
        h = app.quiz_held = []
    return h


def release(app):
    """The held interviews (a ranked session's stages), the session over: the next one up, if none is (called as the
    interview is looked for: pending). One after another, SS1 first: each stage still gets its own answers."""
    h = getattr(app, 'quiz_held', None)
    if not isinstance(h, list) or not h:
        return
    z = getattr(app, 'quiz', None)
    if isinstance(z, dict) and z.get('state') in ('ask', 'sending', 'failed', 'queued'):
        return
    if _session_on(app, h[-1][0]['on']):              # (the latest stage held: one after it still to drive)
        return
    o, title = h.pop(0)
    o = dict(o)
    offer(app, o, title, early=bool(o.pop('_early', False)), held=True)


# ---- kept on this PC until it is sent or put away: the app closed or gone before that, its next start asks again (a
# player, 29 Dec 2026: "then I reopen the app and I can't put in a comment about the stage")
KEEP_S = 12 * 3600
KEEP_FILE = 'interviews.json'


def _keep(app):
    """The interview up and the held ones, as they are now (their answers too; a voice message isn't kept). Only in the
    app itself (restore() switches it on). Never raises."""
    if getattr(app, '_quiz_keeps', None) is not True:
        return
    try:
        from . import settings
        import time
        now, was = time.time(), getattr(app, '_quiz_at', None) or {}
        out, z = [], getattr(app, 'quiz', None)
        if z and z.get('state') in ('ask', 'sending', 'failed', 'queued'):
            out.append({'o': {k: z.get(k) for k in ('on', 'what', 'kind', 'short', 'mode')}, 'title': z.get('title'),
                        'early': not z.get('ready', True), 'text': z.get('text') or '', 'before': z.get('before') or '',
                        'a': z.get('a'), 'open': z.get('open')})
        for o, title in getattr(app, 'quiz_held', None) or ():
            out.append({'o': {k: v for k, v in o.items() if k != '_early'}, 'title': title, 'early': bool(o.get('_early'))})
        for x in out:
            x.update(steamId=(app.s or {}).get('steamId'), at=was.get(x['o']['on'], now))
        app._quiz_at = {x['o']['on']: x['at'] for x in out}
        path = os.path.join(settings.DIR, KEEP_FILE)
        if not out and not os.path.exists(path):
            return
        with open(path + '.tmp', 'w', encoding='utf-8') as f:
            json.dump(out, f)
        os.replace(path + '.tmp', path)
    except Exception:
        pass


def restore(app):
    """At the app's start: the interviews nobody sent or put away, asked again (this driver's, KEEP_S at most)."""
    app._quiz_keeps = True
    try:
        from . import settings, waiting
        import time
        with open(os.path.join(settings.DIR, KEEP_FILE), encoding='utf-8') as f:
            items = json.load(f)
        me, runs = (app.s or {}).get('steamId'), bool(waiting.load())
        items = [x for x in items if x.get('steamId') == me and 0 <= time.time() - x['at'] < KEEP_S and x['o']['on']]
        app._quiz_at = {x['o']['on']: x['at'] for x in items}
        for x in items:
            o, title = x['o'], x.get('title')
            early = bool(x.get('early')) and runs       # (its run still waiting for the game's result: SEND waits too)
            if pending(app) is not None:                # (one after another)
                _held(app).append((dict(o, _early=early), title))
                continue
            offer(app, o, title, early=early, held=True)
            z = pending(app)
            if z is not None and z['on'] == o['on']:
                z.update(text=x.get('text') or '', before=x.get('before') or '', a=x.get('a'), open=x.get('open'))
    except Exception:                                   # (no file, or one that can't be read: nothing to ask)
        pass
    _keep(app)


def offer(app, o, title=None, early=False, held=False):
    """_offer, and what is asked now kept on this PC (_keep)."""
    _offer(app, o, title, early, held)
    _keep(app)


def _offer(app, o, title=None, early=False, held=False):
    """A run that can be answered on (commentui.offer_comment's offer: {on, what, kind, short}): the post-race
    interview, on the stage after the finish (stage_panel) and on the menu's pages. early: offered at the finish line,
    before the server has the run (the user, 1 Dec 2026: "I didn't see it at the stage, only back in main menu"); its
    SEND waits until the run is in (the server refuses a comment on a run it hasn't: 'drive that daily first'), the
    offer made then (early False) is the same interview, its answers kept."""
    z = getattr(app, 'quiz', None)
    if z and z.get('on') == o['on']:                  # (the same run: its words updated, what was done kept)
        z['what'], z['short'] = o['what'], o['short']
        if o.get('mode'):
            z['mode'] = o['mode']
        if title:
            z['title'] = title
        if not early:
            z['ready'] = True
            if z.get('state') == 'queued':            # (SEND pressed before the run was in: sent now)
                pump(app)
        return
    if not wanted(app):                               # (off in SETTINGS: no window after a run, of any kind)
        return
    if o.get('kind') not in FULL_KINDS and 'text' not in parts(app):   # (it asks for a text only, not wanted)
        return
    if o.get('kind') in HELD_KINDS and not held and o['on'] not in (getattr(app, 'quiz_done', None) or ()):
        h = _held(app)
        mine = dict(o, _early=early)
        old = next((x for x in h if x[0]['on'] == o['on']), None)
        if old is not None:                           # (the same stage again: its words up to date, its place kept)
            if old[0].get('_early') is False:
                mine['_early'] = False                # (once the run is on the server, it stays so)
            h[h.index(old)] = (mine, title or old[1])
            return
        if _session_on(app, o['on']) or h:            # (a stage left to drive; or the last one: after the others)
            h.append((mine, title))
            if not _session_on(app, o['on']):
                release(app)
            return
    full = o.get('kind') in FULL_KINDS
    q = question_for(o['on']) if full else None
    full = full and q is not None
    tabs = _tabs_for(app, full, q)
    if not tabs:
        return
    done = getattr(app, 'quiz_done', None)
    if done is None:
        done = app.quiz_done = set()
    if o['on'] in done:
        return
    if z and z.get('state') in ('ask', 'failed') and z.get('ready') and _filled(z):
        # (another run's interview, answered and not sent, the next stage of an event on its way: sent, not lost)
        send(app, z.get('_ui') or _app_ui(app))
    before = (getattr(app, '_comment_said', None) or {}).get(o['on']) or ''
    app.quiz = {'on': o['on'], 'what': o['what'], 'kind': o['kind'], 'short': o['short'],
                'title': title or _('%s · YOUR RUN') % o['short'], 'q': q['id'] if full else None, 'a': None,
                'state': 'ask', 'err': None, 'step': 'answer', 'text': before, 'before': before,
                'tab': tabs[0], 'tabs': tabs, 'full': full, 'voice': None, 'ready': not early,
                'mode': o.get('mode') or None, 'open': None}


def _filled(z):
    words = (z.get('text') or '').strip()
    return z.get('a') is not None or bool(z.get('voice')) or \
        (bool(words) and words != (z.get('before') or '').strip())


def _app_ui(app):
    def ui_(fn, *args):
        from .app import ui
        ui(app.root, fn, *args)
    return ui_


def pending(app):
    z = getattr(app, 'quiz', None)
    z = z if z and z.get('state') in ('ask', 'sending', 'failed', 'queued') else None
    if z is None and isinstance(getattr(app, 'quiz_held', None), list):   # (a ranked session over: its stages', #159)
        release(app)
        z = getattr(app, 'quiz', None)
        z = z if z and z.get('state') in ('ask', 'sending', 'failed', 'queued') else None
    return z


def running(app):
    """A run of mine going on now (a daily's, a league stage's, a time trial's): no interview over it."""
    try:
        if any(d.get('judge') is not None and d['judge'].state == 'running'
               for d in (getattr(app, 'dailies', None) or {}).values()):
            return True
        run = getattr(app, 'league_run', None)
        if run and not run.get('over') and run.get('judge') is not None and run['judge'].state == 'running':
            return True
        tt = getattr(app, '_tt_running', None)
        return bool(tt and tt())
    except Exception:
        return False


def on_stage(app):
    """The interview over the stage now: one to answer, the game on a stage (the results screen after the finish line,
    the next stage of an event before its start), not while driving, nor while watching."""
    if pending(app) is None or running(app):
        return False
    w = getattr(app, 'watch', None)
    if w is not None and getattr(w, 'on', False):
        return False
    try:
        return bool(app._on_stage())
    except Exception:
        return False


def pick(app, i):
    z = pending(app)
    q = by_id(z['q']) if z else None
    if q and 0 <= i < len(q['a']):
        z['a'] = i
        _keep(app)


def _to(z, t):
    z['tab'], z['err'] = t, None
    z['step'] = 'answer' if t == 'question' else 'comment'


def _step(app, z, by):
    """The step after (1) or before (-1) the one shown, of those this driver wants."""
    tabs, t = _tabs(z), z.get('tab', 'question')
    k = (tabs.index(t) if t in tabs else 0) + by
    if not 0 <= k < len(tabs) or by > 0 and t == 'question' and z['a'] is None:
        return
    if t == 'voice':
        m = getattr(app, '_mic', None)
        if m is not None and m.state == 'recording':
            m.stop()
    _to(z, tabs[k])


def next_step(app):
    """NEXT (the user, 2 Dec 2026: "question 1 of 3, it's a multiple choice question, then there is a button NEXT, the
    second 2 of 3 it's record NEXT, 3 of 3 is text message. the users can then press SEND. Instead of having 3 tabs"):
    the question (an answer picked) -> the voice message (optional; a recording going on is stopped and kept) -> the
    text."""
    z = pending(app)
    if not z or not z.get('full', True):
        return
    _step(app, z, 1)


def back(app):
    """BACK: the step before (what was done kept)."""
    z = pending(app)
    if not z or not z.get('full', True):
        return
    _step(app, z, -1)


def tab(app, t):
    """A step of the post-race interview by name (no tabs drawn any more: NEXT / BACK; kept for the comment key)."""
    z = pending(app)
    if z and t in _tabs(z):
        _to(z, t)


def _key_act(z):
    """What the comment key does now (hotkey): 'type', 'rec', 'text', or 'none' (the question alone wanted)."""
    if z.get('tab') == 'text':
        return 'type'
    tabs = _tabs(z)
    return 'rec' if 'voice' in tabs else 'text' if 'text' in tabs else 'none'


def hotkey(app):
    """The comment key (F9, or the one picked in SETTINGS › Timer › Keys in the game; a wheel's COMMENT button) with the
    interview up, as the old comment card had it (the user, 2 Dec 2026: "for comment or record use also the old key
    binding (like F9 in my case)"): on the text, or a text-only interview, the box to type in (opened by the mod:
    stage_state's 'act'); else the voice message, recorded or stopped; no voice step: on to the text, its box opened by
    the mod once it is there. -> 'type', 'rec', 'text' or None (none up, or the question alone)."""
    z = pending(app)
    if z is None:
        return None
    act = _key_act(z)
    if act == 'type':
        return 'type'
    if act == 'text':
        _to(z, 'text')
        return 'text'
    if act != 'rec':
        return None
    _to(z, 'voice')
    voice(app, 'rec')
    return 'rec'


def mic(app):
    m = getattr(app, '_mic', None)
    from . import copilot, radio, settings
    c = copilot.settings_of(getattr(app, 's', {}) or {})      # (the microphone picked in SETTINGS, and its gain)
    if m is None or (m.state != 'recording' and (m.name, m.gain) != (c['mic'], c['micgain'])):
        m = app._mic = radio.Mic(os.path.join(settings.DIR, 'interview'), c['mic'], c['micgain'])
    return m


def voice(app, what):
    """The voice tab's buttons: 'rec' (record, or stop), 'play' (listen to it as TV will play it: team radio), 'redo'
    (put it away)."""
    z = pending(app)
    if z is None:
        return
    m = mic(app)
    if what == 'rec':
        if m.state == 'recording':
            m.stop()
        else:
            z['voice'] = None
            m.start(z.get('on'))
    elif what == 'redo':
        m.stop()
        z['voice'] = None
    elif what == 'play' and z.get('voice'):
        def go(path=z['voice']['path']):
            from . import radio
            out = path[:-4] + '-radio.wav'
            try:
                radio.team_radio(path, out)
                from . import commentator
                p = commentator.booth(app).player
                if p is not None:
                    p.play(out, 90)
            except Exception:
                pass
        threading.Thread(target=go, daemon=True).start()


def _voice_state(app, z):
    """The recording just saved: kept as the message to send (only one made for this interview: not the last run's).
    Taken once per recording (its take, not its path: every recording of a run is saved to the same file), so a
    deleted one doesn't come back, and one recorded after a DELETE is kept."""
    m = getattr(app, '_mic', None)
    took = (m.path, getattr(m, 'take', 0)) if m is not None else None
    if m is not None and m.state == 'saved' and m.path and z.get('_voice_taken') != took and \
            getattr(m, 'on', None) == z.get('on'):
        z['voice'] = {'path': m.path, 'ms': m.ms}
        z['_voice_taken'] = took
    return m


def may_open(z):
    """May the driver show this line to everyone (once the event has closed)? A league event's whose organizer left it
    to each driver (commentsMode 'driver')."""
    return bool(z) and str(z.get('on') or '').startswith('event:') and z.get('mode') == 'driver'


def toggle_open(app):
    """FOR EVERYONE: the line shown on the event's page to everyone too, once it has closed (server src/comments.js)."""
    z = pending(app)
    if may_open(z):
        z['open'] = not z.get('open')
        _keep(app)


def text(app, words):
    """The comment box's words as typed (one line, MAX at most)."""
    from .commentui import MAX
    z = pending(app)
    if z is not None:
        z['text'] = ' '.join(str(words or '').split())[:MAX]
        _keep(app)


def later(app):
    z = getattr(app, 'quiz', None)
    m = getattr(app, '_mic', None)
    if m is not None:                               # (put away while recording: the microphone off)
        m.stop()
    if z:
        app.quiz_done = getattr(app, 'quiz_done', None) or set()
        app.quiz_done.add(z['on'])
        app.quiz = None
        _keep(app)


def send(app, ui):
    """SEND: the answer to the server (a thread); ui(fn, *args): back on the app's own thread."""
    z = pending(app)
    if z is None:
        return
    # (the box as it was: nothing sent for the line, the one written before stays; changed, or emptied: that is sent)
    words = (z.get('text') or '').strip()
    line = None if words == (z.get('before') or '').strip() else words
    vo = z.get('voice')
    flip = z.get('open') is not None and may_open(z) and bool(words)   # (FOR EVERYONE changed, on a line)
    if z['a'] is None and line is None and not vo and not flip:   # (nothing to send yet)
        z['err'] = _('Please enter a comment.') if _tabs(z) == ('text',) else \
            _('Please answer the question, record a message or enter a comment.')
        return
    z['_ui'] = ui
    m = getattr(app, '_mic', None)
    if m is not None and m.state == 'recording':     # (SEND while recording: the message as it is, once saved)
        m.stop()
        z['state'], z['err'] = 'queued', None
        return
    if not z.get('ready', True):                     # (the run not on the server yet: sent once it is, offer)
        z['state'], z['err'] = 'queued', None
        return
    _go(app, z)


def pump(app):
    """A SEND waiting (state 'queued'): sent once the recording is saved and the run is on the server. Called as the
    interview is drawn (its panels, a few times a second)."""
    z = getattr(app, 'quiz', None)
    if not z or z.get('state') != 'queued' or not z.get('ready', True):
        return
    m = getattr(app, '_mic', None)
    if m is not None and m.state == 'recording':
        return
    _go(app, z)


def _go(app, z):
    ui = z.get('_ui') or _app_ui(app)
    words = (z.get('text') or '').strip()
    line = None if words == (z.get('before') or '').strip() else words
    _voice_state(app, z)
    vo = z.get('voice')
    z['state'], z['err'] = 'sending', None

    def go():
        try:
            if z['on'].startswith('event:'):
                app.flush_leagues()
            op = z.get('open') if may_open(z) else None
            if z['a'] is not None or line is not None:
                app.api.comment(z['on'], line if line is not None or z['a'] is None else None,
                                z['q'] if z['a'] is not None else None, z['a'], **({'open_': op} if op is not None else {}))
            elif op is not None and words:          # (FOR EVERYONE alone, on the line sent before)
                app.api.comment(z['on'], None, open_=op)
            if vo:                                  # (the voice message, as recorded: TV makes it team radio)
                with open(vo['path'], 'rb') as f:
                    app.api.comment_voice(z['on'], f.read())
            err = None
        except Exception as e:                      # (ApiError, the network)
            err = str(e)
        ui(done, err)

    def done(err):
        if err:
            z['state'], z['err'] = 'failed', err
            return
        z['state'] = 'sent'
        if vo:                                      # (theirs played back on TV if they watch soon: tvshow.Reporter)
            import time
            app._my_voice = {'on': z['on'], 'path': vo['path'], 'at': time.monotonic(), 'played': False}
        app.quiz_done = getattr(app, 'quiz_done', None) or set()
        app.quiz_done.add(z['on'])
        app.quiz = None
        _keep(app)
        if line is not None:                        # (the comment as sent: the box starts from it next time)
            app._comment_said = getattr(app, '_comment_said', None) or {}
            app._comment_said[z['on']] = line
        try:
            app.sub_l.configure(text=_('Thank you. Your answer has been saved.'))
            if z['kind'] == 'daily':
                app.refresh_board()
        except Exception:
            pass
    threading.Thread(target=go, daemon=True).start()


def panel(app, kit):
    """The questionnaire on the menu's pages (ingameapp.card_bar) -> node, or None: nothing to answer."""
    pump(app)
    z = pending(app)
    if z is None:
        return None
    q = by_id(z['q']) if z.get('q') else None
    if 'tab' in z:                                     # (the post-race interview: three tabs, or its text alone)
        return _interview(app, z, q, kit)
    if q is None:
        return None
    box, col, row, sp, txt, primary, quiet, btn = (kit[k] for k in (
        'box', 'col', 'row', 'sp', 'txt', 'primary', 'quiet', 'btn'))
    c = kit['c']
    head = col(txt(z['title'], 20, 'bold', c['WHITE']), txt(z['what'], 16, 'medium', c['SOFT'], pad=[0, 2, 0, 0]))
    sending = z['state'] == 'sending'
    note = z['err'] and txt(_('Not sent: %s') % z['err'], 15, 'medium', c['BAD'], wrap=True, pad=[0, 6, 0, 0])
    if z.get('step') == 'comment' and z['a'] is not None:
        # the second step: their answer, then a line of their own on the run (empty: none, or the one before kept)
        size, edit = kit['size'], kit['edit']
        field = size(box(edit('quiz.words', z.get('text') or '', _('Comment on your run (one line)'), fill=1),
                         bg=c['PANEL2'], p=[12, 7, 12, 7], r=2, ol=c['LINE2']), w=640, va='c')
        buttons = row(primary('quiz:send', _('SENDING…') if sending else _('SEND')), sp(8),
                      quiet('quiz:back', _('BACK')), sp(8), quiet('quiz:close', _('LATER')), va='c')
        said = txt('%s  ·  %s' % (words(q['q']), words(q['a'][z['a']])), 16, 'medium', c['SOFT'], wrap=True,
                   pad=[0, 10, 0, 8])
        return box(col(row(head, sp(fill=1), buttons, va='c'), said,
                       txt(_('Your comment on the run (optional): everyone sees it on the results.'), 17, 'semi',
                           c['WHITE'], pad=[0, 0, 0, 8]),
                       field, note),
                   bg=c['PANEL'], p=[18, 12, 18, 14], r=3, ol=c['ACC'], pad=[0, 12, 0, 0])
    choices = []
    for i, a in enumerate(q['a']):
        on = z['a'] == i
        choices.append(btn('quiz:pick:%d' % i, words(a), bg=c['WHITE'] if on else c['PANEL2'], hov=c['ACC'],
                           foc=c['ACC'], fg=c['BG'] if on else c['SOFT'], hfg=c['WHITE'], sz=16, f='semi',
                           p=[14, 7, 14, 7], r=2, ol=c['LINE2'], pad=[0 if not choices else 8, 0, 0, 0]))
    nxt = primary('quiz:next', _('NEXT')) if z['a'] is not None else None
    buttons = row(nxt, sp(8) if nxt else None, quiet('quiz:close', _('LATER')), va='c')
    return box(col(row(head, sp(fill=1), buttons, va='c'),
                   txt(words(q['q']), 19, 'semi', c['WHITE'], pad=[0, 12, 0, 8]),
                   row(*choices, va='c'), note),
               bg=c['PANEL'], p=[18, 12, 18, 14], r=3, ol=c['ACC'], pad=[0, 12, 0, 0])


def _interview(app, z, q, kit):
    """POST-RACE INTERVIEW: one window, three steps one after the other (the user, 2 Dec 2026, instead of 3 tabs):
    1 OF 3 the multiple choice (NEXT once one is picked), 2 OF 3 the voice message (20 s at most, played on TV as team
    radio; NEXT with or without one), 3 OF 3 the line on the run (on the results) and SEND, which sends what was done of
    the three. BACK: the step before; LATER puts it away. Another event's: the text alone, SEND."""
    box, col, row, sp, txt, primary, quiet, btn, size = (kit[k] for k in (
        'box', 'col', 'row', 'sp', 'txt', 'primary', 'quiet', 'btn', 'size'))
    c = kit['c']
    stage = kit.get('stage')                           # (over the stage: stage_panel)
    full = z.get('full', True)                         # (a daily, a ranked stage: the three tabs; else the text alone)
    key = kit.get('key')                               # (over the stage: the comment key does TYPE / RECORD, hotkey)

    def keyed(words_):
        return '%s  ·  %s' % (words_, key) if key else words_
    sending = z['state'] in ('sending', 'queued')
    m = _voice_state(app, z)
    head = col(txt(_('POST-RACE INTERVIEW') if full else z.get('title') or _('YOUR COMMENT'), 20, 'bold', c['WHITE']),
               txt(z['what'], 16, 'medium', c['SOFT'], pad=[0, 2, 0, 0]))
    tabs = _tabs(z)                                    # (those of the three this driver wants: SETTINGS)
    step = tabs.index(z['tab']) if z.get('tab') in tabs else len(tabs) - 1
    last = step == len(tabs) - 1
    if last and z['tab'] == 'question' and z['a'] is None:   # (the question alone: SEND once an answer is picked)
        go = None
    elif last:                                         # (3 OF 3, or the text alone: SEND)
        go = primary('quiz:send', _('SENDING…') if sending else _('SEND'))
    elif z['tab'] == 'question':                       # (1 OF 3: NEXT once an answer is picked)
        go = primary('quiz:next', _('NEXT')) if z['a'] is not None else None
    else:                                              # (2 OF 3: NEXT, a message recorded or not)
        go = primary('quiz:next', _('NEXT'))
    buttons = row(quiet('quiz:back', _('BACK')) if full and step > 0 else None, sp(8) if full and step > 0 else None,
                  go, sp(8) if go else None, quiet('quiz:close', _('LATER')), va='c')
    if full and len(tabs) > 1:                         # ('QUESTION  ·  1 OF 3' and three marks, the step's lit)
        label = {'question': _('QUESTION'), 'voice': _('VOICE'), 'text': _('TEXT')}[tabs[step]]
        marks = [box(sp(w=28, h=4), bg=c['WHITE'] if i <= step else c['PANEL2'], r=2,
                     pad=[0 if not i else 4, 0, 0, 0]) for i in range(len(tabs))]
        steps = row(txt('%s  ·  %s' % (label, _('%d OF %d') % (step + 1, len(tabs))), 15, 'bold', c['SOFT']),
                    sp(12), *marks, va='c', pad=[0, 12, 0, 12])
    else:
        steps = sp(h=12)
    if z['tab'] == 'voice':
        rec = m is not None and m.state == 'recording'
        if rec:
            from .radio import MAX_S
            left = int(max(0, MAX_S - m.elapsed()))
            status = txt(_('Recording… %d s left') % left, 18, 'bold', 'FF453A')
        elif z.get('voice'):
            status = txt(_('Your message: %d s') % max(1, round(z['voice']['ms'] / 1000.0)), 18, 'bold', c['WHITE'])
        elif m is not None and m.state == 'failed':
            status = txt(_('Could not record: %s') % (m.err or ''), 16, 'semi', c['BAD'], wrap=True)
        else:
            status = txt(_('Nothing recorded yet.'), 16, 'semi', c['SOFT'])
        controls = row(primary('quiz:rec', keyed(_('■  STOP') if rec else _('●  RECORD'))), sp(8),
                       quiet('quiz:play', _('▶  LISTEN AS TEAM RADIO')) if z.get('voice') and not rec else None,
                       sp(8) if z.get('voice') and not rec else None,
                       quiet('quiz:redo', _('DELETE')) if z.get('voice') and not rec else None, va='c')
        # (a line, no more: the user, 1 Dec 2026, "For voice, don't put too much text, just record your impressions
        # for TV"; how messages are played and deleted: docs/voice-messages.md)
        body = col(txt(_('Record your impressions for TV. 20 seconds at most.'),
                       16, 'semi', c['WHITE'], wrap=True, pad=[0, 0, 0, 10]),
                   row(controls, sp(16), status, va='c'))
    elif z['tab'] == 'text' and stage:
        # (over the stage: the line typed in the mod's box, appui.lua chat_open; kept when the game loads the menu)
        typed = (z.get('text') or '').strip()
        body = col(txt(_text_note(z), 17, 'semi', c['WHITE'], wrap=True, pad=[0, 0, 0, 8]),
                   row(size(box(txt(typed or _('Comment on your run (one line)'), 16, 'medium',
                                    c['WHITE'] if typed else c['SOFT'], wrap=True),
                                bg=c['PANEL2'], p=[12, 7, 12, 7], r=2, ol=c['LINE2']), w=400, va='c'), sp(8),
                       quiet('quiz:type', keyed(_('EDIT') if typed else _('TYPE'))), va='c'), _open_btn(z, kit))
    elif z['tab'] == 'text':
        edit = kit['edit']
        body = col(txt(_text_note(z), 17, 'semi', c['WHITE'], wrap=True, pad=[0, 0, 0, 8]),
                   size(box(edit('quiz.words', z.get('text') or '', _('Comment on your run (one line)'), fill=1),
                            bg=c['PANEL2'], p=[12, 7, 12, 7], r=2, ol=c['LINE2']), w=640, va='c'), _open_btn(z, kit))
    else:
        choices = []
        for i, a in enumerate(q['a']):
            on = z['a'] == i
            choices.append(btn('quiz:pick:%d' % i, words(a), bg=c['WHITE'] if on else c['PANEL2'], hov=c['ACC'],
                               foc=c['ACC'], fg=c['BG'] if on else c['SOFT'], hfg=c['WHITE'], sz=16, f='semi',
                               p=[14, 7, 14, 7], r=2, ol=c['LINE2'], pad=[0 if not choices else 8, 0, 0, 0]))
        body = col(txt(words(q['q']), 19, 'semi', c['WHITE'], pad=[0, 0, 0, 8]), row(*choices, va='c'))
    note = z['err'] and txt(_('Not sent: %s') % z['err'], 15, 'medium', c['BAD'], wrap=True, pad=[0, 6, 0, 0])
    if z['state'] == 'queued':
        note = txt(_('It will be sent once your time has been received.'), 15, 'medium', c['SOFT'], wrap=True, pad=[0, 6, 0, 0])
    return box(col(row(head, sp(fill=1), buttons, va='c'), steps, body, note),
               bg=c['PANEL'], p=[18, 12, 18, 14], r=3, ol=c['ACC'], pad=[0, 0 if stage else 12, 0, 0])


def _open_btn(z, kit):
    """FOR EVERYONE, on and off: a league stage's line shown to every driver too once the event has closed."""
    if not may_open(z):
        return None
    c, on = kit['c'], bool(z.get('open'))
    return kit['btn']('quiz:open', (u'\u2713  ' if on else '') + _('FOR EVERYONE ONCE IT CLOSES'),
                      bg=c['WHITE'] if on else c['PANEL2'], hov=c['ACC'], foc=c['ACC'], fg=c['BG'] if on else c['SOFT'],
                      hfg=c['WHITE'], sz=14, f='semi', p=[10, 5, 10, 5], r=2, ol=c['LINE2'], pad=[0, 8, 0, 0])


def _text_note(z):
    """Who sees the line: everyone on a daily's results; an event's, whoever runs it (commentui.NOTE), and everyone
    once it has closed when its organizer opened them all."""
    if z.get('kind') == 'daily':
        return _('Your comment on the run (optional): everyone sees it on the results.')
    if z.get('mode') == 'open' and str(z.get('on') or '').startswith('event:'):
        return _('Visible to the organizer, and to everyone after the event has closed.')
    from .commentui import NOTE
    return NOTE.get(z.get('kind')) or (NOTE['h2h'] if z.get('kind') == 'live' else NOTE['league'])


def stage_panel(app, kit):
    """The post-race interview over the stage (ingameapp.stage_overlay): the same three tabs, its line typed in the
    mod's box (quiz:type). -> node, or None (none to answer, or not now: on_stage)."""
    if not on_stage(app):
        return None
    pump(app)
    z = pending(app)
    if z is None or (z.get('full', True) and by_id(z.get('q')) is None):
        return None
    return _interview(app, z, by_id(z.get('q')), dict(kit, stage=True, key=comment_key(app)))


def comment_key(app):
    """The comment key the old card had (F9, or the one picked in SETTINGS › Timer › Keys in the game)."""
    try:
        return app.ingame_keys().get('comment') or 'F9'
    except Exception:
        return 'F9'


def stage_state(app):
    """What the mod needs for the interview's box over the stage (appui.lua data.quiz): its words, its hint, the comment
    key and what it does now ('type': the mod opens the box itself; 'rec': it tells the app, quiz:hot -> hotkey; 'text':
    both, the app's step first); None while it isn't up."""
    z = pending(app) if on_stage(app) else None
    if z is None:
        return None
    act = _key_act(z)
    return {'text': z.get('text') or '', 'hint': _('Comment on your run (one line). Press Enter to save.'),
            'key': comment_key(app), 'act': act}
