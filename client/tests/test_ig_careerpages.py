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

from acr_daily import career, ig_career, ig_careerpages, ingamedrive, ingamekit, leagueui, settings
from acr_daily.api import ApiError

FIX = os.path.join(os.path.dirname(__file__), 'fixtures', 'career')


def load(name):
    with open(os.path.join(FIX, name + '.json'), encoding='utf-8') as f:
        return json.load(f)


def setUpModule():                     # (ROAD TO PRO's pages: off in the app until it opens, on for their tests)
    ig_career.ROAD_TO_PRO = True


def tearDownModule():
    ig_career.ROAD_TO_PRO = False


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
    def __init__(self, data, sub='hq', events=(), api=None):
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
                for name in ('none', 'started', 'driving', 'settled'):
                    d = load(name)
                    events = load('events') if name == 'driving' else ()
                    ig = Ig(d, events=events)
                    ig.app.career.standings[st['champ'] if 'champ' in st else d['me'].get('champ', 'rookie-m')] = dict(st, _at=1e18)
                    for sub in SUBS:
                        node = self.draw(ig, sub)
                        if not d.get('started'):
                            self.assertIn('FROM ROOKIE TO WORLD', texts(node), 'before a career: the ladder and the two ways in')
                    if d.get('started'):
                        for f in ('tier', 'all', 'drivers', 'house', 'mine'):   # (the auction house's lots, each filter)
                            ig_career.click(ig, 'auf', f)
                            self.draw(ig, 'auctions')
                        for k, v in (('lh', '24'), ('lr', 'none'), ('lr', 'hi'), ('lcar', str(d['cars'][0]['id']) if d['cars'] else '0')):
                            ig_career.click(ig, k, v)
                            self.draw(ig, 'auctions')
                        self.draw(ig, 'season')                           # (the old tabs' names: to their new pages)
                        self.draw(ig, 'dealer')
                        self.draw(ig, 'money')
                        for champ in ('rookie-h', 'world-m'):          # (standings not in yet: drawn all the same)
                            ig_career.click(ig, 'stchamp', champ)
                            self.draw(ig, 'standings')

    def test_the_banner_says_the_money_and_the_place(self):
        d = load('settled')
        node = self.draw(Ig(d), 'hq')
        words = texts(node)
        self.assertIn(career.eur(d['me']['money']), words)
        mine = next(r for r in d['standings'] if r.get('me'))
        self.assertIn('P%d' % mine['pos'], words)
        self.assertTrue(any('JUNIOR RALLY CUP' in w for w in words), words[:20])

    def test_next_event_drives_this_weeks_round(self):
        d, events = load('driving'), load('events')
        self.assertEqual(d['round']['eventId'], events[0]['id'])
        ev = dict(events[0], entry=None, status='open')            # (not started yet: DRIVE)
        node = self.draw(Ig(d, events=[ev]), 'event')
        self.assertIn('comp.drive:%d' % ev['id'], json.dumps(node), 'DRIVE on NEXT EVENT is the RALLIES card\'s own button')

    def test_hq_is_a_menu_of_tiles(self):
        d = load('driving')
        node = json.dumps(self.draw(Ig(d), 'hq'))
        for sub in ('event', 'calendar', 'standings', 'manage', 'garage', 'auctions', 'press'):
            self.assertIn('career.sub:%s' % sub, node, sub)
        self.assertIn('WEEK 1 / 13', node)
        self.assertIn('PRESS IS WAITING', node, 'the media day waits')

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

    def test_the_sponsor_market_pitches_in_order(self):
        d = load('market')
        mk = d['market']
        self.assertEqual(mk['window']['win'], 1)
        self.assertEqual(mk['pitches'], ['halden', 'atlas'])
        ig = Ig(d, api=Api(d))
        node = json.dumps(self.draw(ig, 'market'))
        self.assertIn('CHOICE 1', node)
        self.assertIn('career.pitchpick:bramble', node)
        self.assertNotIn('career.pitchpick:kestrel', node, 'Kestrel: hers this season already')
        ig_career.click(ig, 'pitchpick', 'atlas')                   # (off: Halden alone)
        ig_career.click(ig, 'pitchpick', 'bramble')
        ig_career.click(ig, 'pitchpick', 'copperline')
        ig_career.click(ig, 'pitchpick', 'pinewood')                # (a fourth: no)
        self.assertEqual(ig.m['career']['pitch'], ['halden', 'bramble', 'copperline'])
        self.assertIs(ig.app.career.ok, False)
        ig_career.click(ig, 'pitchsend', '1')
        ig.asked[3]()
        self.assertEqual(ig.app.api.posted, [('pitch', {'brands': ['halden', 'bramble', 'copperline']})])
        self.draw(ig, 'manage')

    def test_modern_or_historic_switched_only_at_a_seasons_beginning(self):
        started, settled = load('started'), load('settled')
        self.assertEqual(started['me']['canChange'], ['rookie-h'], 'week 1, no rally started yet: open')
        ig = Ig(started, api=Api(started))
        node = json.dumps(self.draw(ig, 'manage'))
        self.assertIn('career.champ:rookie-h', node)
        ig_career.click(ig, 'champ', 'rookie-h')
        self.assertEqual(ig.asked[0], 'SWITCH CHAMPIONSHIP')
        self.assertIn('whole season', ig.asked[1][1])
        ig.asked[3]()
        self.assertEqual(ig.app.api.posted, [('champ', {'champ': 'rookie-h'})])
        self.assertEqual(settled['me']['canChange'], [], 'a rally driven: closed until the off-season')
        node = json.dumps(self.draw(Ig(settled), 'manage'))
        self.assertNotIn('career.champ:', node)
        self.assertIn('switch only at a season', node)

    def test_the_press_question_by_question(self):
        d = load('settled')
        pr = d['press']['open'][0]
        ig = Ig(d, api=Api(d))
        node = json.dumps(self.draw(ig, 'press'))
        self.assertIn('QUESTION 1 OF %d' % len(pr['questions']), node)
        for k in range(len(pr['questions'])):
            ig_career.click(ig, 'answer', '%d:%d' % (k, 0 if k else -1))
        node = json.dumps(self.draw(ig, 'press'))
        self.assertIn('career.presssend:%d' % pr['id'], node)
        ig_career.click(ig, 'presssend', str(pr['id']))
        self.assertEqual(ig.app.api.posted, [('press', {'id': pr['id'], 'answers': [-1] + [0] * (len(pr['questions']) - 1)})])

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
        self.assertTrue(any('CAREER opens soon' in w for w in texts(node)))

    def test_loading_and_no_career_object(self):
        ig = Ig(None)
        self.assertEqual(ingamekit.check(ig_career.page(ig)), [])
        ig.app.career = None
        self.assertEqual(ingamekit.check(ig_career.page(ig)), [])
        self.assertFalse(ig_careerpages.click(ig, 'buy', 'x'))


class Actions(unittest.TestCase):
    def setUp(self):
        p = mock.patch.object(career.threading, 'Thread', SyncThread)
        p.start()
        self.addCleanup(p.stop)

    def test_start_needs_no_licence_and_medals_pay(self):
        none = load('none')
        self.assertEqual((none['licence']['medalled'], none['licence']['earned']), (14, False))
        ig = Ig(none, api=Api(load('started')))
        node = ig_career.page(ig)
        self.assertIn('LICENCES PAY', texts(node))
        self.assertTrue(any('bronze €150, silver €300, gold €550' in x for x in texts(node)), 'what each medal pays')
        ig_career.click(ig, 'start', 'modern')
        self.assertEqual(ig.asked[0], 'START YOUR CAREER', 'no licence asked for first')

    def test_start_is_asked_then_posted(self):
        none, started = load('none'), load('started')
        ig = Ig(none, api=Api(started))
        ig_career.click(ig, 'start', 'historic')
        title, lines, go, fn = ig.asked
        self.assertEqual(title, 'START YOUR CAREER')
        self.assertIn('€25,000', lines[0])
        fn()
        self.assertEqual(ig.app.api.posted, [('start', {'side': 'historic'})])
        cr = ig.app.career
        self.assertTrue(cr.ok)
        self.assertTrue(cr.started)
        self.assertTrue(cr.msg.startswith('Done'))
        self.assertEqual(ig.refreshed, 1, 'the RALLIES list refreshed (the round\'s budget and car)')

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
        self.assertIn(career.eur(car['repair']['total']), ig.asked[1][1])
        ig.asked[3]()
        ig_career.click(ig, 'select', str(car['id']))              # (no question)
        ig_career.click(ig, 'crew', 'works')
        ig_career.click(ig, 'insure', 'on')
        ig_career.click(ig, 'sign', 'sponsor:abc:1')
        self.assertEqual(ig.app.api.posted, [('car/buy', {'car': new['car']}), ('car/repair', {'id': car['id']}),
                                             ('car/select', {'id': car['id']}), ('settings', {'crew': 'works'}),
                                             ('settings', {'insured': True}), ('sign', {'kind': 'sponsor', 'key': 'abc:1'})])
        ig.asked = None
        ig_career.click(ig, 'repair', '999')                       # (not my car: nothing)
        self.assertIsNone(ig.asked)

    def test_the_servers_no_said_in_red(self):
        d = load('settled')
        ig = Ig(d, sub='garage', api=Api(error=ApiError('Not enough money: €840 needed.')))
        ig_career.click(ig, 'crew', 'works')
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
        ig_career.click(ig, 'auctionit', str(car['id']))               # (GARAGE's AUCTION IT: to AUCTIONS, the car picked)
        self.assertEqual((ig.m['career']['sub'], ig.m['career']['lcar']), ('auctions', car['id']))

    def test_logos_ship_with_the_app(self):
        for kind, keys in (('sponsor', ('kestrel', 'halden', 'nordlys', 'bramble', 'ferrovia', 'copperline', 'atlas', 'vireo', 'marlow',
                                        'granite', 'pinewood', 'riviera', 'northwind')),
                           ('team', ('arden', 'bohemia', 'hanseatic', 'hanriver', 'chevron', 'mayfair', 'torino', 'mirafiori', 'danube',
                                     'pleiades', 'dieppe', 'portello')),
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
        ig_career.click(ig, 'sub', 'licences')
        self.assertEqual(ig.m['career']['sub'], 'licences')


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
        self.assertEqual(leagueui.budget_line(ev), '€15,500 to spend · service €50/min', 'the money less what the bids hold, with the overdraft')
        fresh = dict(ev, entry=None, budget=dict(ev['budget'], paid=False))
        self.assertEqual(leagueui.budget_line(fresh), '€15,500 to spend · start €1,200 · service €50/min')
        self.assertEqual(leagueui.service_minutes(ev), 60, 'a CAREER park: an hour at most')
        self.assertEqual(leagueui.service_minutes(dict(ev, budget=dict(ev['budget'], balance=1000))), 20)
        team = dict(ev, budget=dict(ev['budget'], team={'name': 'Vortex Rally Team'}))
        self.assertTrue(leagueui.budget_line(team).endswith('Vortex Rally Team pays first'))

    def test_pending_damage_at_the_park(self):
        p = os.path.join(tempfile.mkdtemp(), 'sd.txt')
        line = ingamedrive.pending_damage('Peugeot208Rally4', 'MonteCarloS1', {'Engine': 70, 'Radiator': 85}, path=p, park=True)
        self.assertRegex(line, r'^ACRDAMAGE 1 \d+ Peugeot208Rally4 MonteCarloS1 park Engine=70 Radiator=85$')
        line = ingamedrive.pending_damage('Peugeot208Rally4', 'MonteCarloS1', {'Engine': 70}, path=p)
        self.assertNotIn('park', line)
        self.assertIsNone(ingamedrive.pending_damage('Peugeot208Rally4', 'MonteCarloS1', None, path=p))
        self.assertFalse(os.path.exists(p))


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
