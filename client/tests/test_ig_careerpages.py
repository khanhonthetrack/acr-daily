"""CAREER's pages in the game (ig_careerpages.py, career.py; server src/career.js): every page drawn from real
GET /api/career answers (tests/fixtures/career: server test/career-fixtures.mjs, a round played on the server's own
code) before a career, just started, mid-round and after the round's settlement; the actions asked first and posted;
the server's no said in red; a career round's car and damage on the way to the game (leagueui, ingamedrive)."""
import json
import os
import tempfile
import time
import unittest
from types import SimpleNamespace as NS
from unittest import mock

from acr_daily import career, ig_career, ig_careerpages, ig_packs, ingamedrive, ingamekit, leagueui, settings
from acr_daily.api import ApiError

FIX = os.path.join(os.path.dirname(__file__), 'fixtures', 'career')


def load(name):
    with open(os.path.join(FIX, name + '.json'), encoding='utf-8') as f:
        return json.load(f)


class SyncThread:
    """career.py's threads run at once (the test sees the answer)."""
    def __init__(self, target, daemon=None):
        self.target = target

    def start(self):
        self.target()


class Api:
    configured = False                     # (no fetches of its own: the test gives the data)

    def __init__(self, answer=None, error=None):
        self.posted, self.answer, self.error = [], answer, error

    def career_post(self, what, body):
        self.posted.append((what, body))
        if self.error:
            raise self.error
        return self.answer


class Ig:
    def __init__(self, data, sub='event', events=(), api=None):
        self.m = {'career': {'sub': sub}}
        self.asked = None
        self.refreshed = 0
        evs = {e['id']: e for e in events}
        app = NS(s={'steamId': ((data or {}).get('me') or {}).get('steamId', '1')}, api=api or Api(),
                 root=NS(after=lambda ms, fn, *a: fn(*a)), league_run=None, drive_target=None, licences=None,
                 _league_event=evs.get, refresh_leagues=self._refresh)
        app.career = career.Career(app)
        app.career.data = data
        self.app = app
        self.moves = True

    def _refresh(self):
        self.refreshed += 1

    def mem(self, k):
        return self.m.setdefault(k, {})

    def ask(self, title, lines, go, fn, safe=False):
        self.asked = (title, lines, go, fn)


def texts(node):
    """Every txt's words in a tree."""
    out = []

    def walk(n):
        if isinstance(n, dict):
            if n.get('t') == 'txt' or n.get('k') == 'txt':
                out.append(str(n.get('s') or n.get('text') or ''))
            for v in n.values():
                walk(v)
        elif isinstance(n, (list, tuple)):
            for v in n:
                walk(v)
    walk(node)
    return out


def anims(node):
    """Every movement (an: appui.lua's) in a tree."""
    out = []

    def walk(n):
        if isinstance(n, dict):
            if isinstance(n.get('an'), dict):
                out.append(n['an'])
            for v in n.values():
                walk(v)
        elif isinstance(n, (list, tuple)):
            for v in n:
                walk(v)
    walk(node)
    return out


def walk(n):
    """Every node of a tree."""
    if isinstance(n, dict):
        yield n
    for v in n.values() if isinstance(n, dict) else n if isinstance(n, (list, tuple)) else ():
        yield from walk(v)


SUBS = [k for k, _label in ig_career.SUBS if k != 'licences'] + list(ig_career.HIDDEN_SUBS)


class Pages(unittest.TestCase):
    def setUp(self):
        p = mock.patch.object(settings, 'DIR', tempfile.mkdtemp())
        p.start()
        self.addCleanup(p.stop)
        p = mock.patch.object(career.threading, 'Thread', SyncThread)
        p.start()
        self.addCleanup(p.stop)

    def draw(self, ig, sub=None):
        if sub:
            ig.m['career']['sub'] = sub
        node = ig_career.page(ig)
        self.assertEqual(ingamekit.check(node), [], sub)
        return node

    def test_every_page_in_every_state(self):
        st = load('standings')
        pic = os.path.join(settings.DIR, 'wales-1194x200-f.png')
        open(pic, 'wb').close()
        for photo in (None, pic):                          # (no Pillow: no picture; with it, a file)
            with mock.patch.object(ig_careerpages, 'picture', return_value=photo):
                for name in ('none', 'started', 'driving', 'settled', 'store'):
                    d = load(name)
                    events = load('events') if name == 'driving' else ()
                    ig = Ig(d, events=events)
                    ig.app.career.standings[st['champ'] if 'champ' in st else d['me'].get('champ', 'rookie-m')] = dict(st, _at=1e18)
                    for sub in SUBS:
                        node = self.draw(ig, sub)
                        if not d.get('started'):
                            self.assertIn('YOUR TIER', texts(node), 'signed out: how it all works')
                            self.assertIn('Sign in with Steam in the app to see your career.', texts(node))
                    if d.get('started'):
                        for f in ('tier', 'all', 'drivers', 'house', 'mine', 'sell'):   # (the auction house's lots, each filter)
                            ig_career.click(ig, 'auf', f)
                            self.draw(ig, 'auctions')
                        for k, v in (('lh', '24'), ('lr', 'none'), ('lr', 'hi'), ('lcar', str(d['cars'][0]['id']) if d['cars'] else '0')):
                            ig_career.click(ig, k, v)
                            self.draw(ig, 'auctions')
                        self.draw(ig, 'season')                           # (the old tabs' names: to their new pages)
                        self.draw(ig, 'showroom')
                        self.draw(ig, 'store')
                        self.draw(ig, 'money')
                        for champ in ('club-m', 'world-m'):          # (standings not in yet: drawn all the same)
                            ig_career.click(ig, 'stchamp', champ)
                            self.draw(ig, 'standings')

    def test_the_standings_a_page_of_30_at_a_time(self):
        """Every driver of a big group, 30 a page, with ALL / ME / MY TEAM, before the first rally too (the user, 2 Jan 2027)."""
        d = load('started')
        ig = Ig(d)
        cr, champ, me = ig.app.career, d['me']['champ'], d['me'].get('steamId')
        asked = []

        def answer(c, grp, page, who):
            asked.append((c, grp, page, who))
            no = 3 if page == 'me' else page
            n = 30 if who == 'all' else 2
            return {'groups': [{'grp': 1, 'name': 'A', 'n': 2593}], 'page': no, 'pages': 87 if who == 'all' else 1, 'per': 30, 'found': 2593 if who == 'all' else 2,
                    'me': {'pos': None, 'page': 3}, 'standings': [{'steamId': str(no * 100 + i), 'name': 'Driver %d' % (no * 100 + i), 'pos': None, 'points': 0,
                                                                   'rounds': 0, 'wins': 0} for i in range(n)]}
        ig.app.api.career_standings = answer
        m = ig.m['career']
        self.draw(ig, 'standings')
        words = texts(self.draw(ig, 'standings'))
        for w in ('1–30  /  2593', 'Driver 100', '–'):
            self.assertIn(w, words)
        self.assertNotIn('0 rallies', words)
        node = json.dumps(self.draw(ig, 'standings'), ensure_ascii=False)
        for w in ('"ALL"', '"ME"', '"MY TEAM"'):
            self.assertIn(w, node)
        ig_career.click(ig, 'stpage', '2')
        self.draw(ig, 'standings')
        self.assertIn('31–60  /  2593', texts(self.draw(ig, 'standings')))
        ig_career.click(ig, 'stwho', 'me')
        self.draw(ig, 'standings')
        self.assertIn('61–90  /  2593', texts(self.draw(ig, 'standings')))
        ig_career.click(ig, 'stwho', 'team')
        self.draw(ig, 'standings')
        words = texts(self.draw(ig, 'standings'))
        self.assertIn('Driver 101', words)
        self.assertNotIn('1–30  /  2593', words)
        self.assertEqual([(p, w) for _c, _g, p, w in asked], [(1, 'all'), (2, 'all'), ('me', 'all'), (1, 'team')])
        ig_career.click(ig, 'stchamp', 'world-m')
        self.assertEqual((m['stpage'], m['stgrp']), (1, None))

    def test_the_banner_says_the_money_and_the_place(self):
        d = load('settled')
        node = self.draw(Ig(d), 'garage')
        words = texts(node)
        self.assertIn(career.eur(d['me']['money']), words)
        mine = next(r for r in d['standings'] if r.get('me'))
        self.assertIn('P%d' % mine['pos'], words)
        self.assertIn('champ-rookie-m.png', json.dumps(node), 'the championship\'s logo')

    def test_next_event_drives_this_weeks_round(self):
        d, events = load('driving'), load('events')
        self.assertEqual(d['round']['eventId'], events[0]['id'])
        ev = dict(events[0], entry=None, status='open')            # (not started yet: DRIVE)
        node = self.draw(Ig(d, events=[ev]), 'event')
        self.assertIn('comp.drive:%d' % ev['id'], json.dumps(node), 'DRIVE on NEXT EVENT is the RALLIES card\'s own button')

    def test_the_tabs_and_what_they_lead_to(self):
        self.assertEqual([k for k, _l in ig_career.SUBS], ['event', 'standings', 'garage', 'dealer', 'packs', 'auctions', 'about'])
        d = load('driving')
        node = json.dumps(self.draw(Ig(d), 'event'))
        for sub in ('standings', 'garage', 'calendar', 'press'):
            self.assertIn('career.sub:%s' % sub, node, sub)
        # (GARAGE is mine alone: nothing is bought or bid for there; the user, 17 Dec 2026)
        garage = json.dumps(self.draw(Ig(load('store')), 'garage'))
        for x in ('career.buy:', 'career.bid:', 'career.pack:', 'career.sub:store', 'career.sub:showroom', 'career.sell:'):
            self.assertNotIn(x, garage)
        # DEALER: the new cars only; PACKS: the packs only, a tab each (the user, 22 Dec 2026)
        for sub, has, hasnt in (('dealer', 'career.buy:', 'career.pack:'), ('packs', 'career.pack:', 'career.buy:')):
            node = json.dumps(self.draw(Ig(d), sub))
            self.assertIn(has, node)
            self.assertNotIn(hasnt, node)
            for k in ('dealer', 'packs'):
                self.assertIn('career.sub:%s' % k, node)
        for old, sub in (('showroom', 'dealer'), ('store', 'packs'), ('dealer:pack', 'packs'), ('packs', 'packs')):   # (the old ways to each)
            ig = Ig(d)
            ig_career.click(ig, 'sub', old)
            self.assertEqual(ig.m['career']['sub'], sub)
            self.assertEqual(ig_career.scroll_key(ig), sub)
            self.draw(ig)
        for shop, sub in (('packs', 'packs'), ('cars', 'dealer')):      # (the DEALER's counters of before)
            ig = Ig(d, sub='dealer')
            ig_career.click(ig, 'shop', shop)
            self.assertEqual(ig.m['career']['sub'], sub)
        for old, new in (('hq', 'event'), ('manage', 'garage'), ('market', 'event'), ('money', 'garage')):
            ig = Ig(d)
            ig_career.click(ig, 'sub', old)
            self.assertEqual(ig.m['career']['sub'], new)
        for sub in SUBS:                                       # (what was cut is nowhere)
            words = ' '.join(texts(self.draw(Ig(d), sub))).lower()
            for gone in ('insur', 'overdraft', 'reputation', 'backer', 'pitch', 'crew', 'rent one'):
                self.assertNotIn(gone, words, sub)

    def test_the_sponsor_is_picked_once_a_season(self):
        d = load('started')
        ig = Ig(d, api=Api(d))
        offers = d['sponsor']['offers']
        words = texts(self.draw(ig, 'event'))
        self.assertIn('PICK YOUR SPONSOR', words)
        for o in offers:
            self.assertIn('P%d OR BETTER' % o['target'], words)
        ig_career.click(ig, 'sign', offers[2]['key'])
        self.assertIn(offers[2]['name'], ig.asked[1][0])
        self.assertIn(career.eur(2000), ig.asked[1][1])
        ig.asked[3]()
        self.assertEqual(ig.app.api.posted, [('sign', {'key': offers[2]['key']})])
        self.assertNotIn('PICK YOUR SPONSOR', texts(self.draw(Ig(load('driving')), 'event')))

    def test_the_target_and_the_rival(self):
        d = load('driving')
        goal = d['sponsor']['goal']
        words = texts(self.draw(Ig(d), 'event'))
        self.assertIn('P%d OR BETTER' % goal['target'], words)
        self.assertIn('BEAT %s' % goal['rival']['name'].upper(), words)
        self.assertTrue(any(w.startswith('You lead by 32.0 s after SS8') for w in words), [w for w in words if 'SS8' in w])
        d = load('settled')                                    # (between rallies: how the last one's went)
        self.assertIn('DONE', texts(self.draw(Ig(d), 'event')))
        for last, line in (({'target': 2, 'targetMet': True, 'rivalBeaten': True, 'standIn': False}, 'You beat them last rally.'),
                           ({'target': 2, 'targetMet': True, 'rivalBeaten': True, 'rivalAway': True},   # (no stand-in: 21 Dec 2026)
                            'They didn\'t drive the last rally, so you won that one.'),
                           ({'target': 2, 'targetMet': False, 'rivalBeaten': None, 'standIn': False}, 'Last rally: a draw.')):
            e = json.loads(json.dumps(d))
            e['sponsor']['last'] = last
            words = texts(self.draw(Ig(e), 'event'))
            self.assertIn(line, words)
            self.assertIn('Last rally: P2 or better.', words)
        e['sponsor']['goal'] = dict(goal, rival=None, target=None)      # (alone in the group, between rallies)
        self.assertIn('NOBODY YET', texts(self.draw(Ig(e), 'event')))

    def test_repairs_part_by_part_and_never_stuck(self):
        d = load('settled')
        car = d['cars'][0]
        ig = Ig(d, api=Api(d))
        node = json.dumps(self.draw(ig, 'event'))
        line = car['repair']['lines'][0]
        self.assertIn('career.fix:%s:%s' % (car['id'], line['part']), node)
        ig_career.click(ig, 'fix', '%s:%s' % (car['id'], line['part']))
        self.assertEqual(ig.app.api.posted, [('car/repair', {'id': car['id'], 'parts': [line['part']]})])
        ig_career.click(ig, 'fix', '999:Engine')                   # (not my car: nothing asked)
        # no money: no button, the free patch-up said
        e = json.loads(json.dumps(d))
        e['me']['spendable'], e['cars'][0]['patch'] = 0, True
        node = self.draw(Ig(e), 'event')
        self.assertNotIn('career.fix:', json.dumps(node))
        self.assertTrue(any('for free at the start' in w for w in texts(node)))
        # no car: the sponsor's loan car
        e['cars'], e['me']['loan'] = [], 'Peugeot208Rally4'
        ig = Ig(e, api=Api(e))
        for sub in ('event', 'garage'):
            self.assertIn('career.loan:1', json.dumps(self.draw(ig, sub)))
        ig_career.click(ig, 'loan', '1')
        self.assertEqual(ig.app.api.posted, [('car/loan', {})])

    def test_calendar_syncs_with_google_and_outlook(self):
        d = load('settled')
        ig = Ig(d)
        node = json.dumps(self.draw(ig, 'calendar'))
        for k in ('google', 'outlook', 'webcal', 'download'):
            self.assertIn('career.cal:%s' % k, node)
        self.assertIn('FINALE', node)
        with mock.patch('webbrowser.open') as opened:
            ig_career.click(ig, 'cal', 'google')
        opened.assert_called_once_with(d['calendarLinks']['google'])
        self.assertTrue(d['calendarLinks']['google'].startswith('https://calendar.google.com/'))

    def test_one_championship_a_tier_and_its_historic_off_weeks(self):
        started = load('started')
        self.assertNotIn('canChange', started['me'])
        ow = started['me']['offWeek']
        self.assertEqual(ow['car'], started['sides'][0]['car']['id'], 'the next off week\'s car')
        node = json.dumps(self.draw(Ig(started), 'garage'))
        self.assertNotIn('career.champ:', node)
        self.assertIn('in the %s.' % ow['carName'], node)
        rules = started['rules']
        self.assertEqual([c['key'] for c in rules['champs']], ['rookie-m', 'club-m', 'national-m', 'continental-m', 'world-m'])
        self.assertEqual([t['groups'] for t in rules['tiers']], [None, 8, 4, 2, 1])

    def test_the_press_question_by_question(self):
        d = load('settled')
        pr = d['press']['open'][0]
        ig = Ig(d, api=Api(d))
        node = json.dumps(self.draw(ig, 'press'))
        self.assertIn('QUESTION 1 OF %d' % len(pr['questions']), node)
        self.assertIn(pr['questions'][0]['q'], node)
        self.assertIn('icon-press.png', node, 'a plain banner: no photo behind the question')
        for k in range(len(pr['questions'])):
            ig_career.click(ig, 'answer', '%d:%d' % (k, 0 if k else -1))
        node = json.dumps(self.draw(ig, 'press'))
        self.assertIn('career.presssend:%d' % pr['id'], node)
        ig_career.click(ig, 'presssend', str(pr['id']))
        self.assertEqual(ig.app.api.posted, [('press', {'id': pr['id'], 'answers': [-1] + [0] * (len(pr['questions']) - 1)})])

    def test_interview_answers_say_what_they_do_to_the_money(self):
        d = load('settled')
        pr = d['press']['open'][0]
        pr['questions'][0]['answers'] = [{'t': 'Enjoy it, Ben.', 'rival': True, 'effect': {'on': 'beat', 'pct': 20, 'name': 'Ben'}},
                                         {'t': 'To win.', 'rival': False, 'effect': {'on': 'target', 'pct': 20}},
                                         {'t': 'A clean rally.', 'rival': False, 'effect': {'on': 'sure', 'pct': 5}}]
        words = texts(self.draw(Ig(d), 'press'))
        for w in ('+20 % if you beat Ben', '+20 % if you reach your target', "-20 % if you don't", '+5 %', 'CHALLENGES A RIVAL'):
            self.assertIn(w, words)
        d['press']['next'] = {'target': 40, 'sure': 5, 'beat': [{'name': 'Ben', 'pct': 20}]}
        words = texts(self.draw(Ig(d), 'event'))
        for w in ('Interview: reach your target', '+40 %', '  /  -40 %', 'Interview: beat Ben', 'Interview', '+5 %'):
            self.assertIn(w, words)
        d['press'].pop('next')                                        # (a server from before: nothing said)
        self.assertFalse(any(w.startswith('Interview') for w in texts(self.draw(Ig(d), 'event'))))

    def test_not_open_yet(self):
        class Closed(Api):
            configured = True

            def career(self):
                raise ApiError('CAREER is not open yet', code=404)
        ig = Ig(None, api=Closed())
        ig.app.career.refresh(force=True)
        self.assertEqual(ig.app.career.data, {'closed': True})
        node = ig_career.page(ig)
        self.assertEqual(ingamekit.check(node), [])
        self.assertIn('COMING SOON', texts(node), 'its front, ROAD TO PRO locked')
        self.assertEqual(ig_career.open_subs(ig.app), ())

    def test_loading_and_no_career_object(self):
        ig = Ig(None)
        self.assertEqual(ingamekit.check(ig_career.page(ig)), [])
        ig.app.career = None
        self.assertEqual(ingamekit.check(ig_career.page(ig)), [])
        self.assertFalse(ig_careerpages.click(ig, 'buy', 'x'))

    def test_my_place_in_rookies_one_big_group(self):
        # the list is cut short (the top and the places around me): "of" says how many there are, not how many are listed
        d = load('settled')
        mine = dict(next(r for r in d['standings'] if r.get('me')), pos=312, points=99, rounds=1, zone=None)
        d['standings'] = [dict(mine, me=False, steamId='x', pos=1, points=500), mine]
        d['zones'] = {'up': 80, 'down': 0, 'classified': 448}
        words = texts(ig_career.page(Ig(d, sub='standings')))
        self.assertIn('P312', words)
        self.assertTrue(any(w.startswith('OF 448') for w in words), words[:20])


class Preseason(unittest.TestCase):
    """THE PRESEASON (server src/careerpreseason.js; the user, 21 Dec 2026: "Basically i slowly open career mode"): with
    ROAD TO PRO still off, CAREER opens WARM-UP and the shops only, from the server's real answers (career-fixtures.mjs:
    a driver halfway through the Warm-Up in the lent 208, and one paid after it closed)."""
    def setUp(self):
        p = mock.patch.object(settings, 'DIR', tempfile.mkdtemp())
        p.start()
        self.addCleanup(p.stop)
        p = mock.patch.object(career.threading, 'Thread', SyncThread)
        p.start()
        self.addCleanup(p.stop)

    def test_open_with_its_tabs_only(self):
        ig = Ig(load('preseason'), sub='menu')
        self.assertTrue(ig_career.preseason_on(ig.app))
        self.assertEqual([k for k, _l in ig_career.open_subs(ig.app)], ['preseason', 'garage', 'dealer', 'packs', 'auctions', 'about'])
        ig_career.click(ig, 'sub', 'pro')
        self.assertEqual(ig.m['career']['sub'], 'preseason', 'ROAD TO PRO\'s tile opens the Warm-Up')
        for sub in ('standings', 'calendar', 'event', 'press'):
            ig.m['career']['sub'] = sub
            ingamekit.check(ig_career.page(ig))
            self.assertEqual(ig.m['career']['sub'], 'menu', '%s: not open in the preseason' % sub)
        # the career opened (the server's clock, 1 January 2027 01:00 UTC; Season 1's first rally: 5 January): ROAD TO PRO's own pages, by themselves
        pre = load('preseason')
        self.assertEqual(time.strftime('%Y-%m-%d %H:%M', time.gmtime(pre['epoch'] / 1000)), '2027-01-01 01:00')
        self.assertEqual(time.strftime('%Y-%m-%d %H:%M', time.gmtime(ig_careerpages._racing(pre) / 1000)), '2027-01-05 00:00')
        self.assertEqual(ig_careerpages._racing({'epoch': 5}), 5, 'a server that says the opening only')
        after = Ig(dict(pre, now=pre['epoch'], preseason=None), sub='preseason')
        self.assertEqual(ig_career.open_subs(after.app), ig_career.SUBS)
        self.assertEqual(ingamekit.check(ig_career.page(after)), [])
        self.assertEqual(after.m['career']['sub'], 'menu', 'the Warm-Up is over')
        ig_career.click(after, 'sub', 'pro')
        self.assertEqual(after.m['career']['sub'], 'event')
        self.assertIs(ig_career.season_on(Ig(dict(pre, now=pre['epoch'] - 1)).app), False)

    def test_every_page_drawn(self):
        pic = os.path.join(settings.DIR, 'sweden-1194x200-f.png')
        open(pic, 'wb').close()
        for name, events in (('preseason', load('preseason-events')), ('preseason-settled', ())):
            for photo in (None, pic):
                with mock.patch.object(ig_careerpages, 'picture', return_value=photo):
                    for sub in ('preseason', 'garage', 'dealer', 'packs', 'auctions', 'about'):
                        ig = Ig(load(name), sub=sub, events=events)
                        node = ig_career.page(ig)
                        self.assertEqual(ingamekit.check(node), [], (name, sub))
                        self.assertEqual(ig.m['career']['sub'], sub, (name, sub))

    def test_the_warm_up_page(self):
        d = load('preseason')
        words = ' | '.join(texts(ig_career.page(Ig(d, sub='preseason', events=load('preseason-events')))))
        for w in ('NEW YEAR WARM-UP', 'PRESEASON', 'SWEDEN', 'ALSACE', 'GREECE', 'POWER STAGE: ITS LONGEST ROAD',
                  'SERVICE PARK 60 MIN', 'SERVICE PARK 90 MIN', 'PEUGEOT 208 RALLY4', 'LENT FOR THE WARM-UP', '3 / 8',
                  'Finish the rally', '€5,000', 'P1 €10,000 · P2 €9,900 · P3 €9,800 … P100 €100', 'P1 €2,000 · P2 €1,900 · P3 €1,800 … P20 €100', '= €17,000', '= €10,100', 'up to €556,000 in World', 'Hardcore Mode, no respawn'):
            self.assertIn(w, words)
        self.assertNotIn('NO POINTS YET', words, 'no championship in the banner')
        settled = ' | '.join(texts(ig_career.page(Ig(load('preseason-settled'), sub='preseason'))))
        self.assertIn('P1', settled)
        self.assertIn('EARNED €17,000', settled)

    def test_finished_shown_at_the_finish_line(self):
        """osiek, 24 Dec 2026: the Warm-Up finished, its page still "7 / 8": the overview was from before SS8, the RALLIES
        list had the finish already."""
        d = load('preseason')
        d['preseason']['me'] = dict(d['preseason']['me'], status='running', done=7)
        ev = load('preseason-events')[0]

        def words(**entry):
            ev['entry'] = dict(ev['entry'], **entry)
            return ' | '.join(texts(ig_career.page(Ig(d, sub='preseason', events=[ev]))))
        self.assertIn('7 / 8', words(status='running', done=7))
        w = words(status='finished', done=8)
        self.assertNotIn('7 / 8', w)
        self.assertNotIn('IN PROGRESS', w.upper())
        self.assertIn('YOUR RESULT', w.upper())
        # the overview the newer of the two (the list not read again yet): it stands
        d['preseason']['me'].update(status='finished', done=8)
        self.assertNotIn('IN PROGRESS', words(status='running', done=7).upper())

    def test_asked_again_once_the_stage_is_sent(self):
        from acr_daily import leagueui
        asked = []
        api = NS(configured=True, career=lambda: asked.append(1) or {'n': len(asked)})
        app = Ig({}, api=api).app
        app.league_events = [{'id': 943, 'career': {'preseason': True}}, {'id': 5}]
        app.career.refresh()
        app.career.refresh()
        self.assertEqual(len(asked), 1, 'once a minute')
        leagueui.LeaguesUI._career_after(app, 943)
        self.assertEqual(len(asked), 2, 'a stage sent: at once')
        leagueui.LeaguesUI._career_after(app, 5)
        self.assertEqual(len(asked), 2, 'not for a league\'s rally')
        app.career._fetching = True              # (one on its way, asked before the stage was in: again after it)
        leagueui.LeaguesUI._career_after(app, 943)
        app.career._fetching = False
        app.career.refresh()
        self.assertEqual(len(asked), 3)

    def test_the_lent_car_in_the_garage(self):
        d = load('preseason')
        lent = next(c for c in d['cars'] if c['source'] == 'preseason')
        ig = Ig(d, sub='garage')
        ig.m['career']['gcar'] = lent['id']
        node = ig_career.page(ig)
        words = ' | '.join(texts(node))
        self.assertIn('LENT FOR THE WARM-UP', words)
        self.assertNotIn('RACE THIS CAR', words)
        self.assertNotIn('SELL IT', words)

    def test_home_shows_career_in_the_preseason(self):
        from acr_daily import ig_home
        ig = Ig(load('preseason'))
        s = ig_home.spec(NS(app=NS(career=ig.app.career, _home_spec=lambda k: {})), 'career')
        self.assertEqual(s['badge'][0], 'OPEN NOW')
        self.assertIn('New Year Warm-Up', s['lines'][0][0])
        # (nothing of ROAD TO PRO open: the tile stays, its licences are)
        s = ig_home.spec(NS(app=NS(career=None, _home_spec=lambda k: {})), 'career')
        self.assertEqual((s['badge'], s['lines']), (None, [('Road to Pro and licences', 'sub')]))


class SideEvents(unittest.TestCase):
    """The off weeks' side events across countries, one a season with a twist (the server's careerdata.js SIDES and
    TWISTS; the user, 21 Dec 2026)."""
    def setUp(self):
        p = mock.patch.object(settings, 'DIR', tempfile.mkdtemp())
        p.start()
        self.addCleanup(p.stop)
        p = mock.patch.object(career.threading, 'Thread', SyncThread)
        p.start()
        self.addCleanup(p.stop)

    def test_a_card_with_its_countries_and_twist(self):
        d = load('settled')
        x = d['sides'][0]
        x.update(kind='weekend', title='Weekend Double', places=['Greece', 'Wales'], rally='Greece · Wales', stages=3,
                 twist={'key': 'gamble', 'name': 'Weather Gamble', 'about': 'The same stage twice: dry, then turning wet on the way.'})
        node = ig_career.page(Ig(d, sub='calendar'))
        self.assertEqual(ingamekit.check(node), [])
        words = ' | '.join(texts(node))
        for w in ('WEEKEND DOUBLE', 'GREECE · WALES', 'SPECIAL RULE: WEATHER GAMBLE', 'The same stage twice: dry, then turning wet on the way.', '3 stages'):
            self.assertIn(w, words)


class Actions(unittest.TestCase):
    def setUp(self):
        p = mock.patch.object(career.threading, 'Thread', SyncThread)
        p.start()
        self.addCleanup(p.stop)

    def test_about_explains_it_all(self):
        """The user, 22 Dec 2026: "everyone automatically starts career. You can add another tab at the end called ABOUT -
        this page would explain everything"."""
        self.assertEqual((ig_career.SUBS[-1][0], ig_career.PRE_SUBS[-1][0]), ('about', 'about'))
        for name in ('started', 'preseason'):
            node = ig_career.page(Ig(load(name), sub='about'))
            self.assertEqual(ingamekit.check(node), [])
            words = ' | '.join(texts(node))
            for w in ('YOUR TIER', 'the daily ranking decided your tier', 'POINTS AND PROMOTION', 'YOUR SPONSOR AND YOUR RIVAL',
                      'YOUR CAR AND ITS DAMAGE', 'THE OFF WEEKS', 'The car is picked for you', 'up to €1,400 in Rookie', 'LICENCE BONUSES',
                      'bronze €150, silver €300, gold €550', 'Start money: €25,000', 'Start money: €556,000'):
                self.assertIn(w, words)
            self.assertEqual('THE WARM-UP' in words, name == 'preseason')
            self.assertEqual('YOU' in texts(node), name == 'started', 'my tier marked once there is one')
            self.assertNotIn('career.start:', json.dumps(node), 'nothing to press to start')
        # the five cards of the ladder within the page (World's ran past its right edge, seen in the game)
        cards = [n for n in walk(node) if n.get('t') == 'size' and (n.get('c') or {}).get('t') == 'box' and n.get('w') and 'Start money' in json.dumps(n)]
        self.assertEqual(len(cards), 5)
        self.assertLessEqual(sum(n['w'] + (n.get('pad') or [0])[0] for n in cards), ig_careerpages.PAGE_W)

    def test_season_ones_first_week_begins_with_the_opening(self):
        d = load('started')
        words = texts(ig_career.page(Ig(d, sub='calendar')))
        self.assertIn('05 JAN', [w.upper() for w in words])            # (Monte Carlo's start, not the opening's 1 January)
        self.assertNotIn('01 JAN', [w.upper() for w in words])
        self.assertNotIn('WEEK 0', words)
        self.assertNotIn('WARRIORS', words)

    def test_names_stay_in_their_boxes(self):
        """The user, 22 Dec 2026: "for auction house the names of cars can slightly go outside of the box"."""
        long = 'Alfa Romeo Giulia GTA Junior 1300 Very Long Name'
        for w, sz in ((200, 14), (438, 24), (868, 22), (90, 14)):
            s, got = ingamekit.fit(long.upper(), w, sz)
            self.assertLessEqual(ingamekit.ems(s) * got, w, (w, sz))
        self.assertEqual(ingamekit.fit('Mini', 200, 14), ('Mini', 14), 'one that fits as it is')
        d = load('settled')
        lot = d['auction']['lots'][0]
        d['auction']['recent'] = [dict(lot, name=long, price=1234567, at=1)]
        node = ig_careerpages._recent(d, ig_careerpages.FILTER_W, 5)
        name = next(n for n in walk(node) if n.get('t') == 'txt' and str(n.get('s', '')).startswith('Alfa'))
        price = next(n for n in walk(node) if n.get('s') == career.eur(1234567))
        self.assertLessEqual(ingamekit.ems(name['s']) * name['sz'] + 12 + ingamekit.ems(price['s']) * price['sz'], ig_careerpages.FILTER_W - 44)
        # SELL A CAR: many cars on lines of their own, none past the panel
        cars = [dict(next(c for c in d['cars'] if c.get('estimate')), id=i, name=long) for i in range(1, 9)]
        node = ig_careerpages._sell(d, {}, cars, d['auction']['rules'])
        rows = [n for n in walk(node) if n.get('t') == 'row' and any((c or {}).get('id', '').startswith('career.lcar') for c in n.get('c') or [] if isinstance(c, dict))]
        self.assertGreater(len(rows), 2)

    def test_garage_actions(self):
        d = load('settled')
        car = d['cars'][0]
        ig = Ig(d, api=Api(d))
        new = d['dealer']['new'][0]
        ig_career.click(ig, 'buy', new['car'])
        self.assertEqual(ig.asked[0], 'BUY')
        self.assertIn(career.eur(new['price']), ig.asked[1][0])
        ig.asked[3]()
        ig_career.click(ig, 'repair', str(car['id']))
        ig_career.click(ig, 'select', str(car['id']))              # (no question)
        self.assertEqual(ig.app.api.posted, [('car/buy', {'car': new['car']}), ('car/repair', {'id': car['id']}),
                                             ('car/select', {'id': car['id']})])
        ig.asked = None
        ig_career.click(ig, 'repair', '999')                       # (not my car: nothing)
        self.assertIsNone(ig.asked)

    def test_a_historic_car_borrowed_for_the_off_weeks(self):
        d = load('settled')
        ig = Ig(d, sub='showroom', api=Api(d))
        node = json.dumps(ig_career.page(ig))
        side = next(x for x in d['sides'] if x['status'] != 'closed')
        car, rent = side['car']['id'], side['car']['rent']
        self.assertIn('career.borrow:' + car, node, 'the car drawn for the off week')
        drawn = {x['car']['id'] for x in d['sides'] if x['status'] != 'closed'}
        self.assertEqual({c['car'] for c in d['dealer']['new'] if 'career.borrow:%s"' % c['car'] in node}, drawn, 'and no other')
        # its card on the CALENDAR: the car, and BORROW there too
        cal = ig_career.page(Ig(d, sub='calendar'))
        self.assertIn(side['car']['name'], texts(cal))
        self.assertIn('career.borrow:' + car, json.dumps(cal))
        ig_career.click(ig, 'borrow', car)
        self.assertLessEqual(rent, 1400)
        self.assertIsNone(ig.asked)                                  # (its price is on the button)
        self.assertEqual(ig.app.api.posted, [('car/borrow', {'car': car})])
        e = json.loads(json.dumps(d))
        e['cars'].append(dict(e['cars'][0], id=77, car='MiniCooperS1275', source='rent', active=False, fits=False, historic=True, rent=1400, estimate=None))
        ig = Ig(e, sub='garage', api=Api(e))
        self.assertIn('career.return:77', json.dumps(self.picked(e, 77)))
        bill = e['cars'][-1]['repair']['total']
        self.assertIn('RETURN  ·  %s' % career.eur(bill), json.dumps(self.picked(e, 77), ensure_ascii=False))
        ig_career.click(ig, 'return', '77')
        self.assertEqual(ig.app.api.posted, [('car/return', {'id': 77})])

    def test_the_store_a_pack_opened_card_by_card(self):
        d, before = load('store'), load('settled')
        last = d['store']['last']
        e = json.loads(json.dumps(before))
        e['me']['spendable'] = 26000
        ig = Ig(e, sub='event', api=Api(d))
        self.assertIn('career.sub:store', json.dumps(ig_career.page(ig)), 'reached from NEXT RALLY too')
        ig.m['career']['sub'] = 'store'
        node = ig_career.page(ig)
        self.assertEqual(ingamekit.check(node), [])
        words = texts(node)
        for w in ('BRONZE', 'SILVER', 'GOLD', '75 %', '15 %', '50 %', '52 %'):
            self.assertIn(w, words, 'every pack with its odds')
        for k in ('bronze', 'silver', 'gold'):
            self.assertIn('career.pack:%s' % k, json.dumps(node))
        ig_career.click(ig, 'pack', 'gold')
        self.assertIn('€25,000', ig.asked[1][0])
        self.assertEqual(ig.app.api.posted, [], 'asked first')
        ig.asked[3]()
        self.assertEqual(ig.app.api.posted, [('pack', {'pack': 'gold'})])
        node = ig_career.page(ig)                                  # (closed: torn by a click on it)
        self.assertEqual(ingamekit.check(node), [])
        self.assertIn('career.tear:1', json.dumps(node))
        self.assertNotIn('career.turn:', json.dumps(node))
        ig_career.click(ig, 'tear', '1')
        node = ig_career.page(ig)                                  # (face down: nothing given away)
        self.assertEqual(ingamekit.check(node), [])
        self.assertNotIn('career.tear:', json.dumps(node))
        self.assertEqual(json.dumps(node).count('"career.turn:'), 5 + 1, 'five face down, and TURN THEM ALL')
        self.assertNotIn(ig_packs.SHORT[last['cards'][4]['car']], texts(node))
        ig_career.click(ig, 'turn', '0')
        node = ig_career.page(ig)
        self.assertEqual(ingamekit.check(node), [])
        self.assertEqual(json.dumps(node).count('"career.turn:'), 4 + 1)
        self.assertNotIn('career.packdone', json.dumps(node))
        ig_career.click(ig, 'turn', 'all')
        ig_career.click(ig, 'turn', '9')
        node = ig_career.page(ig)
        self.assertEqual(ingamekit.check(node), [])
        self.assertNotIn('career.turn:', json.dumps(node))
        self.assertIn('career.skipwalk', json.dumps(node), 'the car walks out first')
        ids = [a['id'] for a in anims(node)]
        self.assertEqual(len(ids), len(set(ids)), 'each movement its own name: the mod remembers where each one is by it')
        ig_career.click(ig, 'skipwalk', '1')
        node = ig_career.page(ig)
        self.assertEqual(ingamekit.check(node), [])
        self.assertNotIn('career.skipwalk', json.dumps(node))
        self.assertIn(ig_packs.SHORT[last['cards'][4]['car']], texts(node))
        self.assertIn('%d' % last['cards'][4]['rating'], texts(node))
        ig_career.click(ig, 'packdone', '1')
        self.assertNotIn('GOLD PACK', texts(ig_career.page(ig)))
        self.assertTrue(d['store']['perks'])
        self.assertIn('YOUR CARDS', texts(ig_career.page(Ig(d, sub='event'))), 'the cards in hand on NEXT RALLY too')
        mine = next(c for c in d['cars'] if c['source'] == 'pack')
        self.assertIn('career.auctionit:%d' % mine['id'], json.dumps(self.picked(d, mine['id'])), 'a pack\'s car is theirs to sell')
        e = json.loads(json.dumps(d))                              # (no car, no limit: only the money counts)
        e['cars'], e['me']['spendable'] = [], 5000
        node = ig_career.page(Ig(e, sub='store'))
        self.assertIn('career.pack:bronze', json.dumps(node))
        self.assertNotIn('career.pack:silver', json.dumps(node))
        self.assertIn('€7,000 SHORT', texts(node))
        self.assertTrue(any('Rookie 75 %  ·  Club 20 %' in w for w in texts(node)), 'the car\'s odds')
        e['store']['last']['cards'][4].update(state='new', condition={}, bill=0)
        ig = Ig(e, sub='store')
        ig.m['career'].update(pack=last['id'], turned=[4], torn=True)
        node = ig_career.page(ig)
        self.assertEqual(ingamekit.check(node), [])
        self.assertIn('BRAND NEW', texts(node))

    def test_every_pack_torn_and_turned(self):
        """Two, three and five cards, the sound off, a pack without a car."""
        d = load('store')
        for pack, n in (('bronze', 2), ('silver', 3), ('gold', 5)):
            e = json.loads(json.dumps(d))
            last = e['store']['last']
            last['pack'], last['cards'] = pack, [c for c in last['cards'] if c['kind'] != 'car'][:n]
            last['cards'] += [dict(last['cards'][0])] * (n - len(last['cards']))
            ig = Ig(e, sub='store')
            ig.app.s['packSound'] = False
            ig_packs.opened(ig, ig.m['career'], last)
            for action, arg in (('tear', '1'), ('turn', '0'), ('turn', 'all'), ('packsound', '1'), ('packsound', '1')):
                ig_career.click(ig, action, arg)
                self.assertEqual(ingamekit.check(ig_career.page(ig)), [], (pack, action))
            node = ig_career.page(ig)
            self.assertIn('career.packdone', json.dumps(node))
            self.assertNotIn('career.skipwalk', json.dumps(node))
            for name in ('body', 'top'):
                self.assertTrue(os.path.isfile(ig_packs.pic('pack%s-%s' % (name, pack))))

    def test_an_older_mod_shows_the_pack_still(self):
        """The app updated while the game is open: its mod plays no movement, so nothing is drawn that has to leave."""
        d = load('store')
        ig = Ig(d, sub='store')
        ig.moves = False
        ig_packs.opened(ig, ig.m['career'], d['store']['last'])
        ig_career.click(ig, 'tear', '1')
        ig_career.click(ig, 'turn', 'all')
        node = ig_career.page(ig)
        self.assertEqual(ingamekit.check(node), [])
        for x in ('packbody-', 'packtop-', 'beam-', 'scrap-', 'career.skipwalk'):
            self.assertNotIn(x, json.dumps(node))
        self.assertIn(ig_packs.SHORT[d['store']['last']['cards'][4]['car']], texts(node))

    def test_pictures_are_there_and_credited_and_not_repeated(self):
        """Every picture a page names is in the app with its author and licence, and one page's are all different."""
        from acr_daily import photos
        meta = photos.meta()
        for keys in list(ig_careerpages.RALLY_PHOTOS.values()) + list(ig_careerpages.PAGE_PHOTOS.values()) + list(ig_careerpages.SIDE_PHOTOS.values()):
            for k in keys:
                self.assertIn(k, meta)
                self.assertTrue(os.path.isfile(os.path.join(photos.DIR, meta[k]['file'])), k)
                self.assertTrue(meta[k]['author'] and meta[k]['licence'] and meta[k]['url'].startswith('https://'), k)
        for sub in ('event', 'standings', 'garage', 'auctions', 'showroom', 'store', 'press', 'calendar'):
            used = []
            with mock.patch.object(ig_careerpages, 'picture', side_effect=lambda k, *a, **o: used.append(k)):
                ig_career.page(Ig(load('started'), sub=sub))
            self.assertEqual(len(used), len(set(used)), (sub, used))
            self.assertNotIn('remix', used)

    def test_no_words_over_others_on_a_card(self):
        """Every card, at every width it is drawn: each word measured (as wide and as high as the game draws it: seen in its
        screenshots, 17 Dec 2026, a capital about 0.63 of the size wide) with room around it, none over another, over a picture of a card that isn't a
        car, over the frame's line at 327, or out of the frame (the user, 17 Dec 2026: "Some cards have overlapping text")."""
        def boxes(n, w):
            out = []

            def walk(x, left, top, width):
                pad = x.get('pad') or [0, 0, 0, 0]
                left, top, width = left + pad[0], top + pad[1], x.get('w', width)
                if x['t'] == 'size':
                    walk(x['c'], left, top, width)
                elif x['t'] == 'txt':
                    sz, s = x['sz'], x['s']
                    ems = sum(0.32 if c in ' .,:' else 0.63 if c.upper() == c else 0.53 for c in s) * sz
                    lines = 1
                    if x.get('wrap'):
                        lines = -(-int(ems * 1.08) // width)
                        ems = min(ems, width)
                    gap = (width - ems) * (0.5 if x.get('j') == 1 else 1 if x.get('j') == 2 else 0)
                    out.append((s, left + gap, top + 0.15 * sz, left + gap + ems, top + 1.35 * sz + (lines - 1) * 1.65 * sz))
                elif x['t'] == 'img' and 'icon-' in str(x['src']):
                    out.append(('picture', left, top + 0.06 * x['h'], left + x['w'], top + 0.98 * x['h']))
                elif x['t'] == 'row':
                    at = left
                    for k in x['c']:
                        walk(k, at, top, k['w'])
                        at += k['w']
                elif x['t'] == 'col':
                    for k in x['c']:
                        walk(k, left, top, width)
                        top += 1.8 * k['sz']
                elif x['t'] == 'stack':
                    for k in x['c']:
                        walk(k, left, top, width)
            walk(n, 0, 0, w)
            return out + [('the line', 45 * w / 330.0, 326.5 * w / 330.0, 285 * w / 330.0, 329 * w / 330.0)]
        d = load('store')
        ours = [c for c in d['store']['last']['cards'] if c['kind'] == 'car'][0]
        cards = []
        for car in ig_packs.SHORT:
            for state, cls in zip(('works', 'good', 'worn', 'wreck', 'new'), ('Rally2/R5', 'Group A', 'Rally4', 'K11', 'WRC')):
                cards.append(dict(ours, car=car, state=state, cls=cls, rating=100, km=12345 if state == 'works' else 9876, rounds=48, guide=1250000))
        for grade, xs in d['rules']['store']['cards'].items():
            for c in xs:                                             # (as a Rookie's and as a World driver's)
                for m in (1, 16):
                    cards.append(dict(c, grade=grade, **{k: c[k] * m for k in ('amount',) if k in c}, **({'left': c['left'] * m} if c['kind'] in ('garage', 'dealer') else {})))
        for c in cards:
            for w in (330, 328, 258, 236, 190):
                bs, room = boxes(ig_packs.card(c, w), w), 2.5 * w / 330.0
                self.assertGreaterEqual(len(bs), 6, 'its words found')
                for i, a in enumerate(bs):
                    if a[0] != 'the line':
                        self.assertGreaterEqual(a[1], 20 * w / 330.0, (w, a))
                        self.assertLessEqual(a[3], 310 * w / 330.0, (w, a))
                    for b in bs[i + 1:]:
                        self.assertFalse(a[1] < b[3] and b[1] < a[3] and a[2] < b[4] + room and b[2] < a[4] + room, (w, a, b))

    def test_every_part_the_game_names(self):
        """The parts of a car retired in the game (17 Dec 2026), all named, none over its bar."""
        for p in ('Bodywork', 'Clutch', 'FrontLights', 'Gauge', 'GearBox', 'Intercooler', 'Radiator', 'SuspensionRearLeft', 'Engine', 'RearLights', 'Turbo',
                  'WheelGeometryFrontLeft', 'WindShield', 'SuspensionFrontRight', 'WheelGeometryRearLeft', 'BrakeFrontLeft', 'FrontDifferential', 'NewThing'):
            n = career.part_name(p)
            self.assertLessEqual(len(n), 18, n)
            self.assertNotRegex(n, r'[a-z][A-Z]')
        self.assertEqual(career.part_name('SuspensionRearLeft'), 'Suspension RL')
        d = load('settled')
        c = d['cars'][0]
        c['repair']['lines'] = [{'part': 'Part%s' % chr(65 + i), 'life': 50 + i, 'cost': 10} for i in range(18)]
        node = self.picked(d, c['id'])
        self.assertEqual(ingamekit.check(node), [])
        self.assertEqual(json.dumps(node).count('career.fix:'), 18)

    def picked(self, d, car):
        """GARAGE with that car picked."""
        ig = Ig(d, sub='garage')
        ig_career.click(ig, 'gcar', str(car))
        return ig_career.page(ig)

    def test_a_garage_card_takes_its_share_of_a_bill(self):
        d = load('settled')
        line = d['cars'][0]['repair']['lines'][0]
        line['pay'] = line['cost'] // 2
        ig = Ig(d, sub='garage', api=Api(d))
        node = ig_career.page(ig)
        self.assertIn('REPAIR  ·  %s' % career.eur(line['pay']), json.dumps(node, ensure_ascii=False))
        self.assertIn('  card %s' % career.eur(line['pay'] - line['cost'], True), texts(node))
        ig_career.click(ig, 'fix', '%s:%s' % (d['cars'][0]['id'], line['part']))
        self.assertEqual(ig.app.api.posted[0][0], 'car/repair')          # (its price is on the button: not asked, issue #241)

    def test_the_servers_no_said_in_red(self):
        d = load('settled')
        ig = Ig(d, sub='garage', api=Api(error=ApiError('Not enough money: €840 needed.')))
        ig_career.click(ig, 'select', str(d['cars'][0]['id']))
        cr = ig.app.career
        self.assertIs(cr.ok, False)
        self.assertFalse(cr.busy)
        self.assertIs(cr.data, d, 'the career as it was')
        node = ig_career.page(ig)
        self.assertEqual(ingamekit.check(node), [])
        self.assertIn('Not enough money: €840 needed.', texts(node))
        self.assertIn('"bg": "%s"' % ingamekit.ACC, json.dumps(ig_careerpages._say(cr)))

    def test_auction_actions(self):
        d = load('driving')
        ig = Ig(d, api=Api(d))
        lot = next(x for x in d['auction']['lots'] if not x.get('mine') and x['next'] < x['lo'])
        ig_career.click(ig, 'bid', str(lot['id']))
        self.assertEqual(ig.asked[0], 'BID')
        self.assertIn(career.eur(lot['next']), ig.asked[1][0])
        ig.asked[3]()
        ig_career.click(ig, 'bidlo', str(lot['id']))                 # (a bid at the low estimate: the reserve's usual)
        ig.asked[3]()
        car = d['cars'][0]
        ig_career.click(ig, 'lh', '72')
        ig_career.click(ig, 'lr', 'none')
        ig_career.click(ig, 'list', str(car['id']))
        self.assertIn('72 hours', ig.asked[1][0])
        ig.asked[3]()
        ig_career.click(ig, 'lr', 'hi')
        ig_career.click(ig, 'list', str(car['id']))
        ig.asked[3]()
        ig_career.click(ig, 'sell', str(car['id']))                   # (to the house, now)
        self.assertIn(career.eur(car['house']), ig.asked[1][0])
        ig.asked[3]()
        ig_career.click(ig, 'withdraw', '7')
        ig.asked[3]()
        self.assertEqual(ig.app.api.posted, [
            ('auction/bid', {'id': lot['id'], 'amount': lot['next']}), ('auction/bid', {'id': lot['id'], 'amount': lot['lo']}),
            ('auction/list', {'id': car['id'], 'hours': 72, 'reserve': 0}),
            ('auction/list', {'id': car['id'], 'hours': 72, 'reserve': car['estimate']['hi']}),
            ('car/sell', {'id': car['id']}), ('auction/withdraw', {'id': 7})])
        ig_career.click(ig, 'auctionit', str(car['id']))               # (GARAGE's SELL IT: to the AUCTION HOUSE's SELL A CAR, the car picked)
        self.assertEqual([ig.m['career'][k] for k in ('sub', 'auf', 'lcar')], ['auctions', 'sell', car['id']])
        node = json.dumps(ig_career.page(ig))
        for x in ('career.list:%d', 'career.sell:%d'):
            self.assertIn(x % car['id'], node)
        ig_career.click(ig, 'mylots', '1')                             # (its SEE THE LOT)
        self.assertEqual([ig.m['career'][k] for k in ('sub', 'auf')], ['auctions', 'mine'])
        e = json.loads(json.dumps(d))                                  # (nothing of mine to sell: said)
        e['cars'] = []
        ig = Ig(e, sub='auctions')
        ig_career.click(ig, 'auf', 'sell')
        node = ig_career.page(ig)
        self.assertEqual(ingamekit.check(node), [])
        self.assertTrue(any(w.startswith('You have no car to sell') for w in texts(node)))

    def test_logos_ship_with_the_app(self):
        for kind, keys in (('sponsor', ('kestrel', 'halden', 'nordlys', 'bramble', 'ferrovia', 'copperline', 'atlas', 'vireo', 'marlow',
                                        'granite', 'pinewood', 'riviera', 'northwind')),
                           ('champ', ('rookie-m', 'rookie-h', 'club-m', 'club-h', 'national-m', 'national-h', 'continental-m',
                                      'continental-h', 'world-m', 'world-h'))):
            for k in keys:
                self.assertTrue(ig_careerpages.art('%s-%s.png' % (kind, k)), (kind, k))
                if kind != 'champ':
                    self.assertTrue(ig_careerpages.art('%s-%s-tile.jpg' % (kind, k)), (kind, k))
        self.assertIsNone(ig_careerpages.logo('sponsor', 'nobody', 300))

    def test_mem_only_and_unknown(self):
        ig = Ig(load('settled'))
        ig_career.click(ig, 'auf', 'all')
        ig_career.click(ig, 'stchamp', 'club-m')
        self.assertEqual((ig.m['career']['auf'], ig.m['career']['stchamp']), ('all', 'club-m'))
        self.assertFalse(ig_careerpages.click(ig, 'nope', ''))
        ig.app.career.msg = 'Done: answers sent.'
        ig_career.click(ig, 'sub', 'garage')
        self.assertEqual(ig.app.career.msg, '', 'another page: the last word gone')
        ig_career.click(ig, 'sub', 'licences')
        self.assertEqual(ig.m['career']['sub'], 'licences')


def watched(name='driving'):
    """A career whose driver watches two models (server careerwatch.js): one at auction ending within the hour with bids,
    one new at the dealer nearly sold out; each model's sales of late; the watchlist's news."""
    d = load(name)
    now = time.time() * 1000
    cars = ['LanciaFulviaHF', 'Peugeot208Rally4']
    d['watch'] = {'cars': cars, 'max': 30, 'lots': 1, 'dealer': 1}
    au = d['auction']
    au['watching'] = cars
    au['soldBy'] = {'LanciaFulviaHF': {'n': 3, 'avg': 13400, 'lo': 12100, 'hi': 15000, 'last': now - 86400000}}
    au['recent'] = [{'id': 90, 'car': 'LanciaFulviaHF', 'name': 'Lancia Fulvia Coupe HF', 'price': 13900, 'lo': 11600, 'hi': 15100, 'at': now - 86400000,
                     'chassis': '#3 of 40 · Winter 2027'}]
    lot = next(x for x in au['lots'] if x['id'] == 3)
    lot.update(closes=now + 20 * 60000 + 30000, top=7400, bids=3, next=7800)
    new = next(c for c in d['dealer']['new'] if c['car'] == 'Peugeot208Rally4')
    new.update(left=2, pay=18000)
    d['news'] = [{'at': now, 'kind': 'watch-auction', 'text': 'The Lancia Fulvia Coupe HF auction ends in 20 min.', 'amount': None},
                 {'at': now, 'kind': 'watch-dealer', 'text': 'Only 2 new Peugeot 208 Rally4s left at the dealer.', 'amount': None}] + (d.get('news') or [])
    return d


LOT = {'id': 3, 'car': 'LanciaFulviaHF', 'bids': [{'amount': 7400, 'at': 1797000000000, 'me': False, 'who': 'S***r'},
                                                   {'amount': 6600, 'at': 1796900000000, 'me': True, 'who': None},
                                                   {'amount': 5800, 'at': 1796800000000, 'me': False, 'who': 'M***x'}],
       'sold': [{'price': 13900, 'at': 1796000000000, 'km': 640.2}, {'price': 12100, 'at': 1795000000000, 'km': 1210}]}


class ShopApi(Api):
    def __init__(self, answer=None, error=None, lot=None):
        super().__init__(answer, error)
        self.lot, self.lots_asked = lot, []

    def career_lot(self, lid):
        self.lots_asked.append(lid)
        return dict(self.lot or LOT, id=lid)


def seen(node):
    """Every word drawn: a txt's, a button's label."""
    out = []

    def walk(n):
        if isinstance(n, dict):
            if n.get('t') in ('txt', 'btn') and isinstance(n.get('s'), str):
                out.append(n['s'])
            for v in n.values():
                walk(v)
        elif isinstance(n, list):
            for v in n:
                walk(v)
    walk(node)
    return out


def ids(node, action):
    """The args of every button of that action, in the order drawn."""
    import re
    return re.findall(r'"career\.%s:([^"]*)"' % action, json.dumps(node, ensure_ascii=False))


class BidWord(unittest.TestCase):
    def test_a_bid_under_the_reserve_says_so(self):
        after = {'auction': {'lots': [{'id': 7, 'reserveMet': False}, {'id': 8, 'reserveMet': True}]}}
        self.assertIn('reserve', ig_careerpages.bid_word(after, 7, 10500))
        for data, lot in ((after, 8), (after, 9), ({}, 7), (None, 7)):
            self.assertEqual(ig_careerpages.bid_word(data, lot, 10500), 'Done: you lead at €10,500.')

    def test_the_word_can_come_from_the_answer(self):
        cr = career.Career(NS(root=None))
        cr._acted({'x': 1}, lambda d: 'got %d' % d['x'], None)
        self.assertEqual((cr.msg, cr.ok), ('got 1', True))


class Shops(unittest.TestCase):
    """The AUCTION HOUSE and the DEALER as the big shops online have them (the user, 22 Dec 2026): filters on the left with
    counts, a sort bar, a page for each lot and each car, COMPARE, and a watchlist of car models with its counts on the tabs,
    its news and its inbox notices."""

    def setUp(self):
        p = mock.patch.object(settings, 'DIR', tempfile.mkdtemp())
        p.start()
        self.addCleanup(p.stop)
        p = mock.patch.object(career.threading, 'Thread', SyncThread)
        p.start()
        self.addCleanup(p.stop)

    def draw(self, ig, sub=None):
        if sub:
            ig.m['career']['sub'] = sub
        node = ig_career.page(ig)
        self.assertEqual(ingamekit.check(node), [], sub)
        return node

    def test_the_tabs_count_the_watched(self):
        d = watched()
        subs = dict((k, n) for k, _l, *n in ig_careerpages._counted(d, ig_career.SUBS))
        self.assertEqual((subs['auctions'], subs['dealer'], subs['packs']), ([1], [1], []))
        node = self.draw(Ig(d), 'garage')
        self.assertEqual(seen(node).count('1'), 2, 'a count after AUCTION HOUSE and after DEALER')
        self.assertEqual(ig_careerpages._counted(load('driving'), ig_career.SUBS), [(k, l) for k, l in ig_career.SUBS], 'nothing watched: no counts')

    def test_auction_filters_and_sort(self):
        d = watched()
        lots = d['auction']['lots']
        ig = Ig(d, sub='auctions')
        node = self.draw(ig)
        self.assertEqual(len(set(ids(node, 'lot'))), len(lots), 'BROWSE: every lot')
        self.assertEqual([int(x) for x in ids(node, 'lot')[::2]], [x['id'] for x in sorted(lots, key=lambda x: x['closes'])], 'ending soonest first')
        words = seen(node)
        for w in ('FILTER', 'TIER', 'CLASS', 'MAKE', 'PRICE NOW', 'CONDITION: WORST PART', 'EX-WORKS ONLY', 'MODELS YOU WATCH', 'ENDING SOONEST', 'MOST BIDS'):
            self.assertIn(w, words)
        self.assertIn('20 MIN LEFT', words)
        soon = next(n for n in self.walk(node) if n.get('s') == '20 MIN LEFT')
        self.assertEqual(soon['fg'], ingamekit.BAD, 'red in its last hour')
        ig_career.click(ig, 'af', 'tier=world')
        node = self.draw(ig)
        self.assertEqual(sorted({int(x) for x in ids(node, 'lot')}), sorted(x['id'] for x in lots if x['tier'] == 'world'))
        self.assertIn('3 cars', seen(node))
        self.assertIn('af:tier=rookie', json.dumps(node), 'the other tiers still there to pick, with their counts')
        ig_career.click(ig, 'af', 'make=Citroën')
        self.assertEqual(len(set(ids(self.draw(ig), 'lot'))), 3)
        ig_career.click(ig, 'af', 'tier=world')                      # (again: off)
        ig_career.click(ig, 'af', 'make=Citroën')
        self.assertEqual(ig.m['career']['af'], {})
        ig_career.click(ig, 'af', 'works=1')
        self.assertEqual(sorted({int(x) for x in ids(self.draw(ig), 'lot')}), sorted(x['id'] for x in lots if x['origin'] == 'works'))
        ig_career.click(ig, 'af', 'clear')
        ig_career.click(ig, 'af', 'watched=1')
        self.assertEqual(set(ids(self.draw(ig), 'lot')), {'3'})
        ig_career.click(ig, 'af', 'clear')
        ig_career.click(ig, 'af', 'cond=good')
        node = self.draw(ig)
        self.assertTrue(all(career.worst(x['condition']) >= 85 for x in lots if str(x['id']) in ids(node, 'lot')))
        ig_career.click(ig, 'af', 'clear')
        ig_career.click(ig, 'af', 'price=0')
        node = self.draw(ig)
        self.assertTrue(ids(node, 'lot'))
        self.assertTrue(all(ig_careerpages._price(x) < 20000 for x in lots if str(x['id']) in ids(node, 'lot')))
        ig_career.click(ig, 'af', 'clear')
        for sort, key in (('lo', lambda x: ig_careerpages._price(x)), ('hi', lambda x: -ig_careerpages._price(x)), ('new', lambda x: -x['id']),
                          ('bids', lambda x: (-x['bids'], x['closes']))):
            ig_career.click(ig, 'aus', sort)
            got = [int(x) for x in ids(self.draw(ig), 'lot')[::2]]
            self.assertEqual([key(x) for x in sorted(lots, key=lambda x: got.index(x['id']))], sorted(key(x) for x in lots), sort)
        ig_career.click(ig, 'af', 'tier=nobody')                     # (nothing left: said)
        self.assertIn('No cars match these filters.', seen(self.draw(ig)))

    def walk(self, n):
        if isinstance(n, dict):
            yield n
            for v in n.values():
                yield from self.walk(v)
        elif isinstance(n, list):
            for v in n:
                yield from self.walk(v)

    def test_old_views_and_the_views_kept(self):
        d = watched()
        ig = Ig(d, sub='auctions')
        ig_career.click(ig, 'auf', 'tier')                           # (YOUR TIER, FROM THE HOUSE of before: filters now)
        self.assertEqual((ig.m['career']['auf'], ig.m['career']['af']), ('all', {'tier': 'rookie'}))
        ig_career.click(ig, 'auf', 'house')
        self.assertEqual(ig.m['career']['af'], {'tier': 'rookie', 'seller': 'house'})
        self.assertTrue(all(x['house'] and x['tier'] == 'rookie' for x in d['auction']['lots'] if str(x['id']) in ids(self.draw(ig), 'lot')))
        for v in ('mine', 'sell', 'sold'):
            ig_career.click(ig, 'auf', v)
            node = self.draw(ig)
        words = seen(node)
        for w in ('RECENT SALES', 'BY MODEL  ·  LAST 90 DAYS', 'Lancia Fulvia Coupe HF', '€13,400', '3 sold'):
            self.assertIn(w, words)
        ig = Ig(d)
        ig_career.click(ig, 'sub', 'auctions:3')                     # (a deep link: that lot's page)
        self.assertEqual((ig.m['career']['sub'], ig.m['career']['lot']), ('auctions', 3))
        self.assertEqual(ig_career.scroll_key(ig), 'auctions:lot')
        ig_career.click(ig, 'sub', 'auctions')                       # (the tab: the list)
        self.assertIsNone(ig.m['career']['lot'])

    def test_a_lot_page(self):
        d = watched()
        ig = Ig(d, sub='auctions', api=ShopApi(d))
        ig_career.click(ig, 'lot', '3')
        self.assertEqual(ig.app.api.lots_asked, [3], 'its bids fetched as it opens')
        node = self.draw(ig)
        self.assertEqual(ig.app.api.lots_asked, [3], 'once')
        words = seen(node)
        for w in ('LANCIA FULVIA COUPE HF', 'CONDITION, PART BY PART', 'ENGINE', 'REPAIRS TO AS NEW: €596', 'HISTORY', 'BIDS', 'YOU', 'S***r', 'M***x',
                  'RECENTLY SOLD: LANCIA FULVIA COUPE HF', '€13,400', '€12,100', '€15,000', '3 sold in the last 90 days.', '€7,400', '20 MIN'):
            self.assertIn(w, words)
        self.assertIn('career.bid:3', json.dumps(node))
        self.assertIn('career.watch:LanciaFulviaHF', json.dumps(node))
        self.assertIn('WATCHING', words)
        self.assertIn('career.lot:', json.dumps(node), 'back to the list')
        ig_career.click(ig, 'bid', '3')                              # (the BID box: the same bid as the list's)
        ig.asked[3]()
        self.assertEqual(ig.app.api.posted, [('auction/bid', {'id': 3, 'amount': 7800})])
        self.assertIsNone(ig.app.career.lots.get('3'), 'a bid: its bids asked for anew')
        e = watched()                                                  # (not in yet: said; sold already: said)
        ig = Ig(e, sub='auctions')
        ig.app.api.career_lot = lambda lid: (_ for _ in ()).throw(ApiError('down'))
        ig.m['career']['lot'] = 3
        self.assertIn('Loading the bids…', seen(self.draw(ig)))
        ig.m['career']['lot'] = 999
        self.assertIn('THIS AUCTION HAS ENDED', seen(self.draw(ig)))
        ig_career.click(ig, 'lot', '')
        self.assertIsNone(ig.m['career']['lot'])
        self.draw(ig)

    def test_dealer_grid_car_page_and_compare(self):
        d = watched()
        d['me']['spendable'] = 100000
        new = d['dealer']['new']
        ig = Ig(d, sub='dealer', api=Api(d))
        node = self.draw(ig)
        words = seen(node)
        self.assertEqual(len(set(ids(node, 'dcar'))), len(new), 'every car, its picture and its name to its page')
        for w in ('ONLY 2 LEFT THIS SEASON', '€18,000', '€20,000', 'YOUR CLASS FIRST', 'RATING', 'RACES IN IT', 'NEW CARS', 'FREE TO SPEND'):
            self.assertIn(w, words)
        self.assertEqual(ids(node, 'dcar')[0], 'Peugeot208Rally4', 'my class first')
        ig_career.click(ig, 'df', 'tier=club')
        self.assertEqual(set(ids(self.draw(ig), 'dcar')), {c['car'] for c in new if c['tier'] == 'club'})
        ig_career.click(ig, 'df', 'clear')
        ig_career.click(ig, 'df', 'fits=1')
        self.assertEqual(set(ids(self.draw(ig), 'dcar')), {c['car'] for c in new if 'rookie-m' in c['champs']})
        ig_career.click(ig, 'df', 'clear')
        ig_career.click(ig, 'df', 'watched=1')
        self.assertEqual(set(ids(self.draw(ig), 'dcar')), {'Peugeot208Rally4', 'LanciaFulviaHF'})
        ig_career.click(ig, 'df', 'clear')
        ig_career.click(ig, 'ds', 'hi')
        got = ids(self.draw(ig), 'dcar')[::2]
        self.assertEqual(got[0], 'LanciaDeltaS4Evo2', 'dearest first')
        ig_career.click(ig, 'ds', 'rating')
        self.draw(ig)
        # a car's page: what it is, the buy box, the others of its class (one not drawn for an off week of mine)
        for c in new:
            c['offWeek'] = None
        ig_career.click(ig, 'dcar', 'AlpineA110')
        self.assertEqual(ig_career.scroll_key(ig), 'dealer:car')
        node = self.draw(ig)
        words = seen(node)
        for w in ('ALPINE A110 1800', 'ABOUT THIS CAR', 'OTHERS IN THIS CLASS', 'FIAT 124 ABARTH', 'No: for your collection', 'You can\'t race it in your championship.',
                  'BUY  ·  €38,000', '+ WATCH', '+ COMPARE'):
            self.assertIn(w, words)
        ig_career.click(ig, 'buy', 'AlpineA110')                     # (the BUY of before, the same)
        self.assertEqual(ig.asked[0], 'BUY')
        ig.asked[3]()
        self.assertEqual(ig.app.api.posted, [('car/buy', {'car': 'AlpineA110'})])
        # COMPARE: up to three, the oldest out for a fourth
        for car in ('AlpineA110', 'Fiat124Abarth', 'Peugeot208Rally4', 'MiniCooperS1275'):
            ig_career.click(ig, 'cmp', car)
        self.assertEqual(ig.m['career']['cmp'], ['Fiat124Abarth', 'Peugeot208Rally4', 'MiniCooperS1275'])
        ig_career.click(ig, 'cmp', 'Fiat124Abarth')
        self.assertEqual(ig.m['career']['cmp'], ['Peugeot208Rally4', 'MiniCooperS1275'])
        node = self.draw(ig)
        words = seen(node)
        for w in ('COMPARE', 'PEUGEOT 208 RALLY4', 'MINI COOPER S 1275', '2 OF 1000', '199 OF 200', '2 OF 3'):
            self.assertIn(w, words)
        ig_career.click(ig, 'dcar', '')
        self.assertIn('COMPARE', seen(self.draw(ig)), 'on the grid too')
        ig_career.click(ig, 'cmp', '')
        self.assertEqual(ig.m['career']['cmp'], [])
        self.assertNotIn('COMPARE', seen(self.draw(ig)))
        ig_career.click(ig, 'dcar', 'NoSuchCar')                     # (gone: the grid)
        self.draw(ig)
        self.assertIsNone(ig.m['career']['dcar'])

    def test_watch_and_stop(self):
        d = watched()
        ig = Ig(d, sub='dealer', api=Api(d))
        self.assertIn('career.watch:AlpineA110', json.dumps(self.draw(ig)))
        ig_career.click(ig, 'watch', 'AlpineA110')
        ig_career.click(ig, 'watch', 'LanciaFulviaHF')
        self.assertEqual(ig.app.api.posted, [('watch', {'car': 'AlpineA110', 'on': True}), ('watch', {'car': 'LanciaFulviaHF', 'on': False})])
        self.assertIn('Lancia Fulvia Coupe HF', ig.app.career.msg)
        e = watched()
        e['watch']['max'] = 2                                         # (as many as the server allows: said, not sent)
        ig = Ig(e, sub='dealer', api=Api(e))
        ig_career.click(ig, 'watch', 'AlpineA110')
        self.assertEqual(ig.app.api.posted, [])
        self.assertIs(ig.app.career.ok, False)
        self.assertIn('You can watch up to 2 cars', ' '.join(seen(self.draw(ig))))
        f = load('driving')                                            # (an older server: no watch at all, still drawn)
        for sub in ('auctions', 'dealer', 'packs', 'event'):
            self.draw(Ig(f), sub)

    def test_the_watchlists_news(self):
        node = self.draw(Ig(watched()), 'event')
        words = seen(node)
        self.assertIn('WATCHED  ·  AUCTION HOUSE', words)
        self.assertIn('WATCHED  ·  DEALER', words)
        self.assertIn('career.sub:auctions', json.dumps(node))

    def test_a_career_notice_in_the_inbox(self):
        from acr_daily import ig_inbox
        n = {'id': 5, 'kind': 'career', 'ref': 'career:dealer', 'body': 'Only 2 new Peugeot 208 Rally4s left at the dealer.', 'created': 0}
        node = ig_inbox.notice_row(n, 0, True)
        self.assertEqual(ingamekit.check(node), [])
        self.assertIn('inbox.career:dealer', json.dumps(node))
        self.assertIn('CAREER  ›  DEALER  ›', seen(node))
        clicked = []
        ig = Ig(watched(), sub='event')
        ig.m['career'].update(dcar='AlpineA110')
        ig.click = clicked.append
        ig_inbox.click(ig, 'career', 'dealer')
        self.assertEqual((ig.m['career']['sub'], ig.m['career']['dcar'], clicked), ('dealer', None, ['tab:career']))
        self.assertNotIn('inbox.career:', json.dumps(ig_inbox.notice_row(dict(n, kind='cup', ref='cup:1'), 0, False)))


class Drive(unittest.TestCase):
    """A career round on its way to the game: the career car, its damage at SS1's Service Park, the money line."""

    def test_career_damage(self):
        ev = load('events')[0]
        car = {'id': 'Peugeot208Rally4'}
        self.assertEqual(leagueui.career_damage(ev, car), {'Engine': 70.0, 'Radiator': 85.0})
        self.assertIsNone(leagueui.career_damage(ev, {'id': 'MiniCooperS1275'}), 'another car: whole')
        self.assertIsNone(leagueui.career_damage(dict(ev, career=None), car))
        self.assertIsNone(leagueui.career_damage(dict(ev, career=dict(ev['career'], condition={})), car))

    def test_budget_line_and_service_minutes(self):
        ev = load('events')[0]
        free = career.eur(ev['budget']['balance'])
        self.assertLess(ev['budget']['balance'], ev['budget']['money'], 'the money less what the bids hold')
        self.assertEqual(leagueui.budget_line(ev), '%s to spend · service €25/min' % free)
        fresh = dict(ev, entry=None, budget=dict(ev['budget'], paid=False))
        self.assertEqual(leagueui.budget_line(fresh), '%s to spend · service €25/min' % free, 'no entry: the sponsor pays it')
        self.assertEqual(leagueui.service_minutes(ev), 60, 'a CAREER park: an hour at most')
        self.assertEqual(leagueui.service_minutes(dict(ev, budget=dict(ev['budget'], balance=1000))), 40)
        card = dict(ev, budget=dict(ev['budget'], balance=0, freeMin=15))      # (free minutes from a pack of the STORE)
        self.assertEqual(leagueui.service_minutes(card), 15)
        self.assertIn('first 15 min free', leagueui.budget_line(card))

    def test_pending_damage_at_the_park(self):
        p = os.path.join(tempfile.mkdtemp(), 'sd.txt')
        line = ingamedrive.pending_damage('Peugeot208Rally4', 'MonteCarloS1', {'Engine': 70, 'Radiator': 85}, path=p, park=True)
        self.assertRegex(line, r'^ACRDAMAGE 1 \d+ Peugeot208Rally4 MonteCarloS1 park Engine=70 Radiator=85$')
        line = ingamedrive.pending_damage('Peugeot208Rally4', 'MonteCarloS1', {'Engine': 70}, path=p)
        self.assertNotIn('park', line)
        self.assertIsNone(ingamedrive.pending_damage('Peugeot208Rally4', 'MonteCarloS1', None, path=p))
        self.assertFalse(os.path.exists(p))


class Shakedown(unittest.TestCase):
    """A championship rally's shakedown (server career.js drawShakedown): skipped or driven, its own times, none of the
    rally's stages."""
    def page(self, data, events):
        with mock.patch.object(settings, 'DIR', tempfile.mkdtemp()):
            node = ig_career.page(Ig(data, events=events))
        self.assertEqual(ingamekit.check(node), [])
        return json.dumps(node, ensure_ascii=False)

    def test_to_drive_or_skip(self):
        d, ev = load('warming'), load('warming-events')
        now = ev[0]['opens'] / 1000 + 3600
        with mock.patch.object(ig_careerpages.time, 'time', return_value=now):
            page = self.page(d, ev)
            for words in ('SHAKEDOWN DONE. SS1 IS NEXT', 'CONTINUE  ›', 'Driver 1', 'counts for nothing'):
                self.assertIn(words, page)
            self.assertNotIn('skipsd', page)
            self.assertNotIn('0 / 8', page)
            ev[0]['entry'], d['round']['me'], d['round']['shakedownResults'] = None, None, []
            page = self.page(d, ev)
            for words in ('A FREE SHAKEDOWN FIRST', 'DRIVE  ›', 'SKIP SHAKEDOWN', 'skipsd'):
                self.assertIn(words, page)

    def test_my_run_of_it(self):
        ev = {'stages': [{'shakedown': True}, {}, {}], 'entry': {'status': 'running', 'done': 1}}
        run = career.Career.run_of
        self.assertEqual(run({'status': 'running', 'done': 0, 'warming': 'on'}, ev), {'status': 'running', 'done': 0, 'warming': 'over'})
        ev['entry']['done'] = 2
        self.assertEqual(run({'status': 'running', 'done': 0, 'warming': 'over'}, ev), {'status': 'running', 'done': 1})
        ev['entry'].update(status='finished', done=3)
        self.assertEqual(run({'status': 'running', 'done': 1}, ev), {'status': 'finished', 'done': 2})


class Money(unittest.TestCase):
    def test_eur_and_condition(self):
        self.assertEqual(career.eur(12400), '€12,400')
        self.assertEqual(career.eur(-500), '-€500')
        self.assertEqual(career.eur(500, sign=True), '+€500')
        self.assertEqual(career.eur(0, sign=True), '€0')
        self.assertEqual(career.condition_words({'Engine': 62.4, 'Radiator': 100}), 'ENGINE 62 %')
        self.assertEqual(career.condition_words({}), 'AS NEW')
        self.assertEqual(career.worst({'Engine': 62.4, 'GearBox': 80}), 62.4)
        self.assertEqual(career.worst(None), 100)


class Superrally(unittest.TestCase):
    """A career rally retired from: SUPERRALLY (its entry's superrallyOffer from the server: leaguesapi.js) asked, posted,
    the entry running again at the Service Park, and DRIVE going on from there (leagueui.league_superrally)."""

    def ev(self):
        return {'id': 7, 'name': 'Rally Wales', 'status': 'open', 'stages': [{}] * 8, 'opens': 0, 'closes': 9e15,
                'entry': {'status': 'dnf', 'done': 1, 'reason': 'crashed', 'superrallyOffer': {'at': 4, 'minutes': 5}}}

    def test_the_button(self):
        from acr_daily import ig_comp
        ig = Ig(load('driving'))
        node = ig_comp.event_action(ig, self.ev(), time.time() * 1000)
        self.assertIn('SUPERRALLY  ›', json.dumps(node, ensure_ascii=False))
        self.assertIn('superrally', json.dumps(node), 'its click: ig_comp superrally')
        ev = self.ev()
        ev['entry'].pop('superrallyOffer')
        node = ig_comp.event_action(ig, ev, time.time() * 1000)
        self.assertNotIn('SUPERRALLY', json.dumps(node, ensure_ascii=False), 'used, or no park left: DNF')

    def test_a_park_of_its_own_at_the_power_stage(self):
        """Back in at the Power Stage (no park of the event's there): the rally set up from it opens with a Service Park,
        where the car's damage goes on and the minutes are paid (leagues.calendar, leagues.recover)."""
        from acr_daily import leagues
        ids = ['WelesS4HafrenSouthFullForward', 'WelesS4HafrenSouthFullReverse']
        st = lambda k, service=False: {'stageId': ids[k % 2], 'weatherGame': 'Clear', 'startSeconds': 30000 + k, 'day': 1,
                                       'service': service}
        ev = {'id': 7, 'stages': [st(0, True), st(1), st(2), st(3), st(4, True), st(5), st(6), st(7)],
              'entry': {'status': 'running', 'done': 7, 'superrally': 7, 'damage': {'no': 6, 'parts': {'Engine': 40}}}}
        rec = leagues.recover(ev, 'none', None)
        self.assertEqual((rec['start'], rec['damage']), (7, {'Engine': 40}))
        cal = leagues.calendar(ev, rec['leg'], start=rec['start'])
        self.assertEqual([c['service'] for c in cal], [True])
        ev['entry']['superrally'] = None                 # (a plain recovery from SS8: no park the event hasn't)
        self.assertEqual([c['service'] for c in leagues.calendar(ev, 0, start=7)], [False])

    def test_asked_posted_then_driven_from_the_park(self):
        ev = self.ev()
        posted, driven = [], []
        api = NS(superrally=lambda eid: posted.append(eid) or {'status': 'running', 'done': 4, 'superrally': 4,
                                                             'damage': {'no': 3, 'parts': {'Engine': 40}}})
        me = NS(_league_event={7: ev}.get, api=api, root=None, sub_l=NS(configure=lambda **k: None),
                _render_leagues=lambda: None, league_drive=driven.append)
        me._league_superrallied = lambda eid, r: leagueui.LeaguesUI._league_superrallied(me, eid, r)
        with mock.patch.object(leagueui.messagebox, 'askyesno', return_value=True) as asked, \
                mock.patch.object(leagueui.threading, 'Thread', SyncThread), \
                mock.patch.object(leagueui, '_c', return_value=NS(ui=lambda root, fn, *a: fn(*a))), \
                mock.patch.object(leagueui.leagues, 'forget_parked'):
            leagueui.LeaguesUI.league_superrally(me, 7)
        self.assertIn('SS5', asked.call_args[0][1])
        self.assertIn('5 minutes', asked.call_args[0][1])
        self.assertEqual(posted, [7])
        e = ev['entry']
        self.assertEqual((e['status'], e['done'], e['superrally'], e['damage']['no']), ('running', 4, 4, 3))
        self.assertNotIn('superrallyOffer', e)
        self.assertEqual(driven, [7])


if __name__ == '__main__':
    unittest.main()
