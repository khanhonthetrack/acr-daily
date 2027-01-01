"""Tyres and livery picked for an event (gear.py): the counts, what goes to the game, the liveries found."""
import os
import tempfile
import unittest
from unittest import mock

from acr_daily import gear

EV = {'id': 7, 'rally': 'Wales', 'kind': 'league'}


class Tyres(unittest.TestCase):
    def setUp(self):
        p = mock.patch('acr_daily.gear.settings.save')
        p.start()
        self.addCleanup(p.stop)

    def test_counts_always_add_up(self):
        s = {}
        self.assertEqual(sum(gear.start_counts(EV).values()), gear.TYRES)
        for row, d in (('GravelSoft', 1), ('GravelSoft', 1), ('GravelHard', -1), ('GravelMedium', 1)):
            c = gear.step_tyres(s, EV, row, d)
            self.assertEqual(sum(c.values()), gear.TYRES)
            self.assertTrue(all(v >= 0 for v in c.values()))
        self.assertEqual(gear.tyres_of(s, EV), {k: v for k, v in c.items() if v})

    def test_auto_and_what_goes_to_the_game(self):
        s = {}
        self.assertEqual(gear.for_setup(s, EV, 'NoSuchCar'), {})        # (nothing picked: the game's own)
        gear.step_tyres(s, EV, 'GravelSoft', 1)
        self.assertIn('tyres', gear.for_setup(s, EV, 'NoSuchCar'))
        self.assertNotIn('tyres', gear.for_setup(s, dict(EV, kind='live'), 'NoSuchCar'))   # (ranked: all alike)
        gear.auto_tyres(s, EV)
        self.assertIsNone(gear.tyres_of(s, EV))

    def test_compounds_by_rally(self):
        self.assertEqual(gear.compounds({'rally': 'Sweden'}), ('FullSnow',))
        for _k, rows in gear.SURFACES:                       # (no two tyres of one picker, nor two snow tyres, alike: #184)
            self.assertEqual(len({gear.NAMES[r] for r in rows}), len(rows))
        self.assertNotEqual(gear.NAMES['TarmacSnow'], gear.NAMES['FullSnow'])
        # (Marcin Steblej's three on one road, each on its own tyres: the longer names before Goworów's tarmac)
        for track, rows in (('Goworów Snow Goworów Snow', gear.SNOW), ('Goworów Gravel Goworów Gravel', gear.GRAVEL), ('Goworów Goworów', gear.TARMAC)):
            self.assertEqual(gear.compounds({'rally': 'Poland', 'stages': [{'track': track}]}), rows)
        self.assertIn('TarmacWet', gear.compounds({'rally': 'Alsace'}))
        self.assertEqual(gear.compounds({'rally': 'Somewhere new'}), ())


def monte(days):
    """A Monte Carlo event of that many days, two stages a day."""
    return {'id': 30 + days, 'rally': 'Monte Carlo', 'kind': 'league',
            'stages': [{'track': 'Monte Carlo La Bollène', 'stageId': 'MonteCarloS1BolleneCut3Reverse', 'day': d,
                        'service': i == 0} for d in range(1, days + 1) for i in range(2)]}


class TyresTotal(unittest.TestCase):
    """The game's own total for a rally's calendar: by its stages, service parks and rain (gear.game_total; the app counted 16 for all
    till 29 Nov 2026, then by days)."""
    def setUp(self):
        p = mock.patch('acr_daily.gear.settings.save')
        p.start()
        self.addCleanup(p.stop)

    def test_every_total_read_in_the_game(self):
        """200 calendars made in the game's menu on 1 Jan 2027, its own allocation read: [stages, parks, rain, tyres]."""
        import json
        with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'fixtures', 'tyre-totals.json'), encoding='utf-8') as f:
            rows = json.load(f)
        self.assertEqual(len(rows), 200)
        self.assertEqual([r for r in rows if gear.game_total(*r[:3]) != r[3]], [])

    def test_the_total_and_the_picker_counts_to_it(self):
        self.assertEqual([gear.tyres_total(monte(d)) for d in (1, 2, 3)], [16, 24, 36])
        ev, s = monte(3), {}
        self.assertEqual(sum(gear.start_counts(ev, 'winter').values()), 36)
        for _ in range(5):
            c = gear.step_tyres(s, ev, 'TarmacSnow', 1, surface='winter')
        self.assertEqual(sum(c.values()), 36)
        self.assertEqual(sum(gear.for_setup(s, ev, 'NoSuchCar')['tyres'].values()), 36)

    def test_a_pick_counted_out_of_16_is_the_same_shares_of_36(self):
        ev = monte(3)
        s = {'eventTyres': {str(ev['id']): {'TarmacSnow': 8, 'TarmacWinter': 8}}}   # (an older app's 16)
        self.assertEqual(gear.tyres_of(s, ev), {'TarmacSnow': 18, 'TarmacWinter': 18})
        self.assertEqual(gear.scaled({'TarmacSnow': 10, 'TarmacSoft': 6}, 36), {'TarmacSnow': 23, 'TarmacSoft': 13})

    def test_the_picked_tyres_kept_for_a_rally_set_up_in_the_save(self):
        from acr_daily import ingamedrive
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, 'ingame-tyres.txt')
            line = ingamedrive.pending_tyres('Fiat131Abarth', 'MonteCarloS1BolleneCut3Reverse',
                                             {'TarmacWinter': 16, 'TarmacSoft': 0}, path=p)
            self.assertRegex(line, r'^ACRTYRES 1 \d+ Fiat131Abarth MonteCarloS1BolleneCut3Reverse TarmacWinter=16$')
            with open(p) as f:
                self.assertEqual(f.read(), line)
            self.assertIsNone(ingamedrive.pending_tyres('Fiat131Abarth', 'MonteCarloS1BolleneCut3Reverse', None, path=p))
            self.assertFalse(os.path.exists(p), 'none picked: the game\'s own, the older pick gone')


ROADS = {'dry': (0, 0), 'damp': (.3, 0), 'wet': (.6, 0), 'soaked': (1, 0), 'some': (0, .5), 'snow': (0, 1)}


def winter(loops, leg=None, shakedown=True):
    """A Monte Carlo rally: loops [(day, [roads])], each from a service park; leg: the loop (1..) that opens a rally of its own."""
    st = [{'day': 1, 'service': True, 'shakedown': True, 'road': {'wet': 0, 'snow': 0}}] if shakedown else []
    for i, (day, roads) in enumerate(loops, 1):
        for j, r in enumerate(roads):
            st.append({'day': day, 'service': j == 0, 'weatherGame': {'wet': 'WT_LIGHT_RAIN', 'soaked': 'WT_HEAVY_RAIN', 'some': 'WT_LIGHT_SNOW', 'snow': 'WT_BLIZZARD'}.get(r, 'WT_CLEAR'), 'road': dict(zip(('wet', 'snow'), ROADS[r])),
                       **({'leg': True} if j == 0 and (i == leg or (i == 1 and shakedown)) else {})})
    return {'id': 50, 'rally': 'Monte Carlo', 'kind': 'league',
            'stages': [dict(x, track='Monte Carlo Sisteron - Mézien', stageId='MonteCarloS2SisteronCut1Forward') for x in st]}


class WinterTyres(unittest.TestCase):
    """A winter rally's tyres by its weather (the user, 1 Jan 2027: "make sure tyres are prepared for this")."""
    ROOKIE = winter([(1, ['dry', 'dry', 'damp']), (1, ['wet', 'wet', 'soaked']), (2, ['damp'])])
    WORLD = winter([(1, ['dry', 'dry', 'damp']), (1, ['wet', 'wet', 'soaked']), (1, ['some', 'some']), (2, ['damp', 'dry', 'some']),
                    (2, ['soaked', 'wet']), (2, ['snow', 'snow', 'snow']), (3, ['some', 'damp']), (3, ['damp'])], leg=4)
    WORLD['stages'][13]['weatherGame'] = 'WT_HEAVY_FOG'        # (SS13: fog on a wet road, no rain)

    def setUp(self):
        p = mock.patch('acr_daily.gear.settings.save')
        p.start()
        self.addCleanup(p.stop)

    def test_the_rallys_own_total_not_the_shakedowns(self):
        self.assertEqual(gear.tyres_total(self.ROOKIE), 40)
        self.assertEqual([gear.tyres_total(self.ROOKIE, leg) for leg in (0, 1)], [16, 40])
        # (World's Monte Carlo, as the game had it on 1 Jan 2027: its two parts, then set up again from SS3, SS6, SS11, SS13, SS19)
        self.assertEqual([gear.tyres_total(self.WORLD, leg) for leg in (0, 1, 2)], [16, 44, 60])
        self.assertEqual([gear._from_total(self.WORLD, k) for k in (1, 3, 6, 9, 11, 13, 19)], [44, 36, 24, 60, 52, 36, 16])

    def test_weather_that_turns_to_rain_and_weather_not_known(self):
        ev = winter([(1, ['dry'] * 8)], shakedown=False)
        dry = gear.tyres_total(ev)
        ev['stages'][4]['turnsToGame'] = 'WT_STORM'
        self.assertEqual((dry, gear.tyres_total(ev)), (gear.game_total(8, 1), gear.game_total(8, 1, True)))
        for s in ev['stages']:
            s['weatherGame'] = s['turnsToGame'] = None             # (hidden until DRIVE)
        self.assertEqual(gear.tyres_total(ev), dry)

    def test_set_up_again_from_a_later_stage(self):
        """A set for every loop left (issue #101's other half: the last stage alone had the whole part's mix, 2 Soft of 16)."""
        self.assertEqual(gear.for_setup({}, self.WORLD, 'NoSuchCar', 2, 19)['tyres'], {'TarmacSoft': 16})
        for k in range(1, 20):
            leg = 1 if k < 9 else 2
            got = gear.for_setup({}, self.WORLD, 'NoSuchCar', leg, k)['tyres']
            self.assertEqual(sum(got.values()), gear._from_total(self.WORLD, k), k)
            left = gear.loops(self.WORLD, 'winter#%d' % leg, k)
            self.assertEqual(left[0][0], k)
            for row in {r for _a, _b, r in left}:
                self.assertGreaterEqual(got[row], 4 * sum(r == row for _a, _b, r in left), (k, row))
        for k, leg in ((1, 1), (9, 2)):                            # (from the part's first stage: as the whole part)
            self.assertEqual(gear.for_setup({}, self.WORLD, 'NoSuchCar', leg, k), gear.for_setup({}, self.WORLD, 'NoSuchCar', leg))

    def test_a_tyre_for_each_loop(self):
        self.assertEqual(gear.loops(self.ROOKIE), [(1, 3, 'TarmacSoft'), (4, 6, 'TarmacWet'), (7, 7, 'TarmacSoft')])
        self.assertEqual(gear.surfaces(self.WORLD), ['winter#1', 'winter#2'])
        self.assertEqual([r for _a, _b, r in gear.loops(self.WORLD, 'winter#2')],
                         ['TarmacWinter', 'TarmacWet', 'TarmacSnow', 'TarmacWinter', 'TarmacSoft'])

    def test_auto_has_a_set_for_every_loop(self):
        for ev in (self.ROOKIE, self.WORLD):
            for k in gear.surfaces(ev):
                got = gear.suggested(ev, k)
                self.assertEqual(sum(got.values()), gear.tyres_total(ev, surface=k))
                for row in {r for _a, _b, r in gear.loops(ev, k)}:
                    self.assertGreaterEqual(got[row], 4 * sum(r == row for _a, _b, r in gear.loops(ev, k)))
        legs = [gear.for_setup({}, self.WORLD, 'NoSuchCar', i).get('tyres') for i in range(3)]
        self.assertIsNone(legs[0], "the shakedown: the game's own")
        self.assertEqual(legs[1:], [gear.suggested(self.WORLD, 'winter#1'), gear.suggested(self.WORLD, 'winter#2')])

    def test_each_part_its_own_pick(self):
        s = {}
        gear.step_tyres(s, self.WORLD, 'TarmacSnow', 1, surface='winter#2')
        self.assertEqual(list(s['eventTyres']['50']), ['@winter#2'])
        two = gear.for_setup(s, self.WORLD, 'NoSuchCar', 2)['tyres']
        self.assertEqual((sum(two.values()), two['TarmacSnow']), (60, gear.suggested(self.WORLD, 'winter#2')['TarmacSnow'] + 1))
        self.assertEqual(gear.for_setup(s, self.WORLD, 'NoSuchCar', 1)['tyres'], gear.suggested(self.WORLD, 'winter#1'))

    def test_elsewhere_and_ranked_the_games_own(self):
        self.assertIsNone(gear.suggested(monte(2)), 'roads not known')
        self.assertEqual(gear.for_setup({}, monte(2), 'NoSuchCar', 0), {})
        self.assertEqual(gear.for_setup({}, dict(self.ROOKIE, kind='live'), 'NoSuchCar', 1), {})

    def test_the_set_up_screen(self):
        import json
        from acr_daily import ig_prep, ingamekit
        a = mock.Mock(s={})
        a._league_event.return_value, a._league_car.return_value = self.WORLD, None
        ig = mock.Mock(app=a, prep={'kind': 'event', 'key': 50})
        nodes = ig_prep.tyres(ig, self.WORLD)
        said = json.dumps(nodes, ensure_ascii=False)
        for w in ('WINTER · SS1, SS2', 'WINTER · SS9', '44 tyres in all', 'SS1-3 Soft', 'SS7-8 Winter'):
            self.assertIn(w, said)
        ig_prep.click(ig, 'tyretab', 'winter#2')
        self.assertIn('SS14-16 Tarmac snow', json.dumps(ig_prep.tyres(ig, self.WORLD), ensure_ascii=False))
        ig_prep.click(ig, 'tyre', 'winter#2:TarmacSnow:1')
        self.assertIn('@winter#2', a.s['eventTyres']['50'])
        self.assertEqual(ingamekit.check(ig_prep.page(ig)), [])


MIXED = {'id': 9, 'rally': 'Alsace · Wales · Sweden', 'kind': 'league',
         'stages': [{'track': 'Alsace Obersteigen', 'stageId': 'AlsaceS4SaverneShort1Forward', 'day': 1},
                    {'track': 'Wales Afon Bidno', 'stageId': 'WelesS4HafrenSouthFullForward', 'day': 1},
                    {'track': 'Sweden Gravendal East', 'stageId': 'SwedenS3FredriksbergCut2Reverse', 'day': 1},
                    {'track': 'Alsace La Mossig', 'stageId': 'AlsaceS4SaverneShort1Reverse', 'day': 2}]}


class TyresBySurface(unittest.TestCase):
    """An event on several surfaces: a set picked for each at the start, each leg given its own (the user, 24 Nov 2026)."""
    def setUp(self):
        p = mock.patch('acr_daily.gear.settings.save')
        p.start()
        self.addCleanup(p.stop)

    def test_one_set_a_surface(self):
        self.assertEqual(gear.surfaces(MIXED), ['tarmac', 'gravel', 'snow'])
        self.assertEqual(gear.surface_stages(MIXED, 'tarmac'), [1, 4])
        self.assertEqual(gear.compounds(MIXED), ())                       # (no one set for all of it)
        s = {}
        gear.step_tyres(s, MIXED, 'TarmacSoft', 1, surface='tarmac')
        gear.step_tyres(s, MIXED, 'GravelHard', 1, surface='gravel')
        kept = s['eventTyres']['9']
        self.assertEqual(sorted(kept), ['@gravel', '@tarmac'])
        self.assertEqual(sum(gear.tyres_of(s, MIXED, surface='tarmac').values()), gear.TYRES)
        self.assertIsNone(gear.tyres_of(s, MIXED, surface='snow'))
        gear.auto_tyres(s, MIXED, surface='gravel')                       # (that surface back to the game's own)
        self.assertEqual(sorted(s['eventTyres']['9']), ['@tarmac'])

    def test_each_leg_its_own(self):
        s = {}
        gear.step_tyres(s, MIXED, 'TarmacSoft', 1, surface='tarmac')
        gear.step_tyres(s, MIXED, 'GravelHard', 1, surface='gravel')
        from acr_daily import leagues
        self.assertEqual(leagues.legs(MIXED), [(0, 1), (1, 2), (2, 3), (3, 4)])
        legs = [gear.for_setup(s, MIXED, 'NoSuchCar', leg).get('tyres') for leg in range(4)]
        self.assertIn('TarmacSoft', legs[0])
        self.assertIn('GravelHard', legs[1])
        self.assertIsNone(legs[2])                                        # (snow: the game's)
        self.assertEqual(legs[3], legs[0])

    def test_a_one_surface_events_counts_as_before(self):
        s = {'eventTyres': {'7': {'GravelSoft': 6, 'GravelMedium': 5, 'GravelHard': 5}}}
        self.assertEqual(gear.tyres_of(s, EV), {'GravelSoft': 6, 'GravelMedium': 5, 'GravelHard': 5})
        gear.step_tyres(s, EV, 'GravelSoft', 1)
        self.assertFalse(any(k.startswith('@') for k in s['eventTyres']['7']))


class PickerInTheGame(unittest.TestCase):
    """ACR DAILY's event card in the game (ig_comp.gear_picker): a set for each surface, each its own clicks."""
    def setUp(self):
        p = mock.patch('acr_daily.gear.settings.save')
        p.start()
        self.addCleanup(p.stop)

    def test_a_picker_a_surface(self):
        import json
        from acr_daily import ig_comp
        a = mock.Mock()
        a.s = {}
        a._league_car.return_value = None
        a._league_event.return_value = MIXED
        ig = mock.Mock(app=a)
        said = json.dumps(ig_comp.gear_picker(ig, MIXED), ensure_ascii=False)
        self.assertIn('TARMAC · SS1, SS4', said)
        self.assertIn('GRAVEL · SS2', said)
        self.assertNotIn('SNOW · SS3', said)                         # (one compound: nothing to pick)
        ig_comp.gear_click(a, 'tyre', '9:GravelHard:1:gravel')
        self.assertIn('@gravel', a.s['eventTyres']['9'])
        ig_comp.gear_click(a, 'tyreauto', '9:gravel')
        self.assertNotIn('9', a.s['eventTyres'])


class TabsOnTheSetUpScreen(unittest.TestCase):
    """DRIVE's set-up screen (ig_prep.tyres): a tab a surface, named with its stages; snow shown, nothing to pick."""
    def setUp(self):
        p = mock.patch('acr_daily.gear.settings.save')
        p.start()
        self.addCleanup(p.stop)

    def _ig(self, ev):
        a = mock.Mock()
        a.s = {}
        a._league_event.return_value = ev
        a._league_car.return_value = None
        ig = mock.Mock(app=a, prep={'kind': 'event', 'key': ev['id']})
        return ig

    def test_a_tab_a_surface(self):
        import json
        from acr_daily import ig_prep, ingamekit
        ig = self._ig(MIXED)
        said = json.dumps(ig_prep.tyres(ig, MIXED), ensure_ascii=False)
        for tab in ('TARMAC · SS1, SS4', 'GRAVEL · SS2', 'SNOW · SS3'):
            self.assertIn(tab, said)
        self.assertIn('TarmacWet', said)                                  # (the first tab open)
        self.assertNotIn('GravelHard', said)
        ig_prep.click(ig, 'tyretab', 'gravel')
        said = json.dumps(ig_prep.tyres(ig, MIXED), ensure_ascii=False)
        self.assertIn('GravelHard', said)
        self.assertNotIn('TarmacWet', said)
        ig_prep.click(ig, 'tyre', 'gravel:GravelHard:1')
        self.assertIn('@gravel', ig.app.s['eventTyres']['9'])
        ig_prep.click(ig, 'tyretab', 'snow')
        nodes = ig_prep.tyres(ig, MIXED)
        said = json.dumps(nodes, ensure_ascii=False)
        self.assertIn('The only tyre here.', said)
        self.assertNotIn('prep.tyre:snow', said)                          # (no arrows: nothing to pick)
        self.assertEqual(ingamekit.check(ig_prep.page(ig)), [])

    def test_one_surface_no_tabs(self):
        import json
        from acr_daily import ig_prep
        said = json.dumps(ig_prep.tyres(self._ig(EV), EV), ensure_ascii=False)
        self.assertNotIn('tyretab', said)
        self.assertIn('GravelSoft', said)
        sweden = {'id': 8, 'rally': 'Sweden', 'kind': 'league'}
        said = json.dumps(ig_prep.tyres(self._ig(sweden), sweden), ensure_ascii=False)
        self.assertIn('The only tyre here.', said)
        self.assertIn('"16"', said)


class Liveries(unittest.TestCase):
    def test_official_and_own(self):
        base = tempfile.mkdtemp()
        for n in ('DLR', 'B team', '_off'):
            os.makedirs(os.path.join(base, 'Hyundaii20NRally2', n))
        c = gear.choices('HyundaiI20NRally2', base=base)
        self.assertEqual(c, [('Hyundaii20NRally2', 'Official'), ('usergen_B team', 'B team'), ('usergen_DLR', 'DLR')])
        self.assertEqual(gear.choices('SomeModCar', base=base), [])

    def test_only_a_livery_still_there_goes(self):
        s = {'carLivery': {'SkodaFabiaRSRally2': 'usergen_Gone'}}
        with mock.patch('acr_daily.gear.own', return_value=[]):
            self.assertEqual(gear.for_setup(s, EV, 'SkodaFabiaRSRally2'), {})
        s['carLivery']['SkodaFabiaRSRally2'] = 'SkodaFabiaRSRally2'
        self.assertEqual(gear.for_setup(s, EV, 'SkodaFabiaRSRally2')['livery'], 'SkodaFabiaRSRally2')


if __name__ == '__main__':
    unittest.main()
