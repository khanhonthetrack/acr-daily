"""SETUPS (setups.py, ig_setups.py): the .acrsetup file, the setup picked for a car (and a stage) and DRIVE's preload,
the game mod's answer, and the in-game page drawn and clicked (no game, the server faked)."""
import json
import os
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from acr_daily import ig_setups, ingamedrive, setups  # noqa: E402

DATA = {'id': 'Custom', 'by': {'Suspension.Front.Spring': '62000', 'Brakes.Bias': '0.58'}}
ONE = {'code': 'abcd2345ef', 'car': 'HyundaiI20NRally2', 'track': 'GreeceS4LoutrakiFullForward', 'surface': 'Gravel',
       'title': 'Loutraki safe', 'notes': 'Soft rear.', 'votes': 3, 'downloads': 7, 'author': {'name': 'Ann'}, 'mine': False}


class Files(unittest.TestCase):
    def test_a_setup_file_written_and_read_back(self):
        with tempfile.TemporaryDirectory() as d:
            s = {'car': 'HyundaiI20NRally2', 'track': None, 'surface': 'Gravel', 'title': 'Any gravel / v2!', 'notes': 'x',
                 'author': 'Ann', 'code': 'abcd2345ef', 'setup': DATA}
            p = setups.write_file(s, d)
            self.assertTrue(os.path.basename(p).startswith('Any-gravel-v2-abcd2345ef'))
            got = setups.read_file(p)
            self.assertEqual((got['car'], got['track'], got['title'], got['code']), ('HyundaiI20NRally2', None,
                                                                                    'Any gravel / v2!', 'abcd2345ef'))
            self.assertEqual(got['setup'], DATA)
            self.assertNotEqual(setups.write_file(s, d), p, 'a second one of the same name: numbered')
            self.assertEqual(len(setups.files(d)), 2)
            with open(os.path.join(d, 'bad.acrsetup'), 'w') as f:
                f.write('{"format": "other"}')
            self.assertEqual(len(setups.files(d)), 2, 'not one: left out')

    def test_what_is_not_a_setup(self):
        for doc in ({}, {'format': 'acrsetup'}, {'format': 'acrsetup', 'car': '../x', 'setup': DATA},
                    {'format': 'acrsetup', 'car': 'HyundaiI20NRally2', 'setup': {'by': {}}}):
            with self.assertRaises(setups.SetupError):
                setups.from_file_data(doc)
        self.assertIsNone(setups.clean_setup({'by': {'a': True}}))
        self.assertEqual(setups.clean_setup({'by': {'a': 5}}), {'by': {'a': '5'}})


class Picks(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        p = mock.patch.object(setups, 'PICKS', os.path.join(self.d, 'picks.json'))
        p.start()
        self.addCleanup(p.stop)

    def test_the_stage_s_own_pick_first_else_any_stage(self):
        car = 'HyundaiI20NRally2'
        self.assertIsNone(setups.picked(car, 'GreeceS4LoutrakiFullForward'))
        setups.pick({'car': car, 'title': 'Any', 'setup': DATA})
        setups.pick({'car': car, 'title': 'Loutraki', 'code': 'abcd2345ef', 'setup': DATA}, 'GreeceS4LoutrakiFullForward')
        self.assertEqual(setups.picked(car, 'GreeceS4LoutrakiFullForward')['title'], 'Loutraki')
        self.assertEqual(setups.picked(car, 'WelesS4HafrenSouthFullForward')['title'], 'Any')
        self.assertIsNone(setups.picked(car, 'GreeceS4LoutrakiFullForward')['stage'] and None)
        setups.unpick(car, 'GreeceS4LoutrakiFullForward')
        self.assertEqual(setups.picked(car, 'GreeceS4LoutrakiFullForward')['title'], 'Any')
        setups.unpick(car)
        self.assertIsNone(setups.picked(car))
        self.assertEqual(setups.all_picks(), {})

    def test_drive_puts_the_pick_on_the_car(self):
        stages = [{'stage': 'GreeceS4LoutrakiFullForward', 'weather': 'WT_CLEAR', 'start': 43200, 'day': 0, 'service': True}]
        self.assertNotIn('carSetup', ingamedrive.setup_of(stages, 'HyundaiI20NRally2', own_setup=True))
        setups.pick({'car': 'HyundaiI20NRally2', 'title': 'Any', 'setup': DATA})
        self.assertEqual(ingamedrive.setup_of(stages, 'HyundaiI20NRally2', own_setup=True)['carSetup'], DATA)
        self.assertNotIn('carSetup', ingamedrive.setup_of(stages, 'Peugeot208Rally4', own_setup=True), 'another car: its own')
        self.assertNotIn('carSetup', ingamedrive.setup_of(stages, 'HyundaiI20NRally2'), 'WATCH, a replay, CODRIVER: none')
        self.assertNotIn('carSetup', ingamedrive.setup_of(stages, 'HyundaiI20NRally2', tail=True, own_setup=True),
                         'a leg carrying the car on: its own setup')

    def test_the_game_mod_s_answer(self):
        p = os.path.join(self.d, 'ingame-carsetup.json')
        self.assertIsNone(setups.read_answer(1, p))
        with open(p, 'w') as f:
            json.dump({'v': 1, 'n': 4, 'at': 1000, 'what': 'read', 'ok': True, 'setup': DATA}, f)
        self.assertIsNone(setups.read_answer(3, p), 'another command\'s')
        self.assertEqual(setups.read_answer(4, p)['setup'], DATA)
        self.assertIsNone(setups.read_answer(4, p, since=2000), 'an earlier game\'s answer to the same number')
        self.assertIsNotNone(setups.read_answer(4, p, since=1001))

    def test_the_car_by_the_pawn_s_class(self):
        cars = ['HyundaiI20NRally2', 'Peugeot208Rally4', 'Peugeot208']
        self.assertEqual(setups.car_of_pawn('BP_HyundaiI20NRally2_C', cars), 'HyundaiI20NRally2')
        self.assertEqual(setups.car_of_pawn('BP_Peugeot208Rally4_C', cars), 'Peugeot208Rally4', 'the longest match')
        self.assertIsNone(setups.car_of_pawn('BP_ServiceParkPawn_C', cars))
        self.assertIsNone(setups.car_of_pawn(None, cars))

    def test_a_file_too_deep_to_read_is_left_out(self):
        with open(os.path.join(self.d, 'deep.acrsetup'), 'w') as f:
            f.write('[' * 100000 + ']' * 100000)
        self.assertEqual(setups.files(self.d), [])


class FakeIg:
    def __init__(self):
        self.app = mock.Mock()
        self.app.dailies = {1: {'ch': {'carId': 'HyundaiI20NRally2', 'car': 'Hyundai i20 N Rally2',
                                       'stageId': 'GreeceS4LoutrakiFullForward', 'menuName': 'Aghii Theodori - Loutraki'}}}
        self.app.tt = {}
        self.app.s = {'name': 'Me'}
        self.app.api.configured = True
        self.app.api.site = 'https://acrdaily.com'
        self.app.api.setups.return_value = [ONE]
        self.app.api.setup.return_value = dict(ONE, data=DATA)
        self.app.root.after.side_effect = lambda ms, fn: fn()
        self.cmd = {'n': 10}
        self._mem = {}

    def mem(self, tab):
        return self._mem.setdefault(tab, {})


def walk(n, out):
    if isinstance(n, dict):
        if n.get('t') in ('txt', 'btn') and n.get('s'):
            out.append(n['s'])
        if n.get('t') == 'btn' and n.get('id'):
            out.append('#' + n['id'])
        for v in n.values():
            walk(v, out)
    elif isinstance(n, list):
        for v in n:
            walk(v, out)
    return out


class Page(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        for name, value in (('PICKS', os.path.join(self.d, 'picks.json')), ('DIR', self.d)):
            p = mock.patch.object(setups, name, value)
            p.start()
            self.addCleanup(p.stop)
        p = mock.patch.object(ig_setups.threading, 'Thread', side_effect=lambda target, daemon: mock.Mock(start=target))
        p.start()
        self.addCleanup(p.stop)

    def test_the_list_the_card_and_use(self):
        ig = FakeIg()
        out = walk(ig_setups.part(ig), [])
        ig.app.api.setups.assert_called_once_with(car='HyundaiI20NRally2', track=None, surface=None, sort='top')
        self.assertIn('Hyundai i20 N Rally2', out)
        self.assertIn('Loutraki safe', out)
        self.assertIn('DRIVE keeps your own setup for this car.', out)
        ig_setups.click(ig, 'setstage', '1')                           # today's daily's stage
        ig.app.api.setups.assert_called_with(car='HyundaiI20NRally2', track='GreeceS4LoutrakiFullForward',
                                             surface='Gravel', sort='top')
        out = walk(ig_setups.part(ig), [])
        self.assertIn('Aghii Theodori - Loutraki', out)
        self.assertIn('#community.setuse:abcd2345ef', out)
        ig_setups.click(ig, 'setuse', 'abcd2345ef')
        self.assertEqual(setups.picked('HyundaiI20NRally2', 'GreeceS4LoutrakiFullForward')['code'], 'abcd2345ef')
        self.assertEqual(ig.cmd, {'n': 11, 'do': 'putsetup', 'setup': DATA}, 'on the car now too, if it is there')
        out = walk(ig_setups.part(ig), [])
        self.assertIn('DRIVE puts on: Loutraki safe', out)
        self.assertIn('#community.setunuse:abcd2345ef', out)
        ig_setups.click(ig, 'setunuse', 'abcd2345ef')
        self.assertIsNone(setups.picked('HyundaiI20NRally2', 'GreeceS4LoutrakiFullForward'))
        ig_setups.click(ig, 'setfile', 'abcd2345ef')
        self.assertEqual(len(setups.files(self.d)), 1)

    def test_share_my_setup_read_from_the_game(self):
        ig = FakeIg()
        ig_setups.click(ig, 'setmode', 'share')
        with mock.patch.object(setups, 'read_answer', return_value={'n': 11, 'ok': True, 'setup': DATA}):
            ig_setups.click(ig, 'setread', None)
        self.assertEqual(ig.cmd, {'n': 11, 'do': 'readsetup'})
        out = walk(ig_setups.part(ig), [])
        self.assertIn('#community.setsend', out)
        ig_setups.click(ig, 'setsend', None)
        self.assertIn('name', ig_setups._mem(ig)['msg'])                # (a name first)
        ig_setups.text(ig, 'settitle', 'My Loutraki')
        ig_setups.text(ig, 'setnotes', 'Fast')
        ig_setups.click(ig, 'setpub', '0')
        ig.app.api.setup_share.return_value = {'code': 'zzzz2345ef'}
        ig_setups.click(ig, 'setsend', None)
        body = ig.app.api.setup_share.call_args.args[0]
        self.assertEqual((body['car'], body['title'], body['notes'], body['public'], body['data']),
                         ('HyundaiI20NRally2', 'My Loutraki', 'Fast', False, DATA))
        self.assertIn('zzzz2345ef', ig_setups._mem(ig)['msg'])
        self.assertEqual(setups.files(self.d)[0][1]['code'], 'zzzz2345ef', 'kept as a file too')

    def test_shared_from_a_finish_its_car_and_stage_with_it(self):
        # (the pages are in the game's menus: no car to read; the setup at each finish line is kept instead)
        finish = os.path.join(self.d, 'finish.json')
        import time as _t
        with open(finish, 'w') as f:
            json.dump({'v': 1, 'at': _t.time(), 'car': {}, 'setup': dict(DATA, n=2)}, f)
        last = os.path.join(self.d, 'last.json')
        with mock.patch.object(setups, 'LAST', last):
            setups.remember('Peugeot208Rally4', 'WelesS4HafrenSouthFullForward', finish_file=finish)
            setups.remember('Peugeot208Rally4', 'WelesS4HafrenSouthFullForward', finish_file=finish)   # (the same: once)
            self.assertEqual([(x['car'], x['stage']) for x in setups.recent()], [('Peugeot208Rally4', 'WelesS4HafrenSouthFullForward')])
            ig = FakeIg()
            ig_setups.click(ig, 'setmode', 'share')
            out = walk(ig_setups.part(ig), [])
            self.assertIn('#community.setlast:0', out)
            ig_setups.click(ig, 'setlast', '0')
            ig_setups.click(ig, 'setwhere', 'any')
            ig_setups.text(ig, 'settitle', 'Hafren 208')
            ig.app.api.setup_share.return_value = {'code': 'yyyy2345ef'}
            ig_setups.click(ig, 'setsend', None)
        body = ig.app.api.setup_share.call_args.args[0]
        self.assertEqual((body['car'], body['track'], body['surface'], body['data']),
                         ('Peugeot208Rally4', None, 'Gravel', DATA))

    def test_not_read_the_game_says_why(self):
        ig = FakeIg()
        ig_setups.click(ig, 'setmode', 'share')
        with mock.patch.object(setups, 'read_answer', return_value={'n': 11, 'ok': False, 'why': 'no car'}):
            ig_setups.click(ig, 'setread', None)
        self.assertIn('no car', ig_setups._mem(ig)['form']['state'])

    def test_a_private_one_by_its_code(self):
        ig = FakeIg()
        ig_setups.click(ig, 'setopen', None)
        self.assertIn('10 letters', ig_setups._mem(ig)['msg'])
        ig_setups.text(ig, 'setcode', 'ABCD2345EF ')
        ig_setups.click(ig, 'setopen', None)
        ig.app.api.setup.assert_called_with('abcd2345ef')
        self.assertEqual(ig_setups._mem(ig)['pick'], 'abcd2345ef')
        # (private: not in the public list the refresh brings, kept listed all the same)
        ig.app.api.setups.return_value = []
        ig_setups.refresh(ig, force=True)
        self.assertEqual([x['code'] for x in ig_setups._mem(ig)['list']], ['abcd2345ef'])

    def test_a_code_for_a_car_the_filters_don_t_offer(self):
        ig = FakeIg()
        ig.app.api.setup.return_value = dict(ONE, car='ModCarXyz', data=DATA)
        ig_setups.text(ig, 'setcode', 'abcd2345ef')
        ig_setups.click(ig, 'setopen', None)
        ig_setups.part(ig)
        self.assertEqual(ig_setups._mem(ig)['car'], 'ModCarXyz')

    def test_read_from_the_car_names_its_car(self):
        ig = FakeIg()
        ig_setups.click(ig, 'setmode', 'share')
        with mock.patch.object(setups, 'read_answer', return_value={'n': 11, 'ok': True, 'setup': DATA,
                                                                   'pawn': 'BP_Peugeot208Rally4_C'}):
            ig_setups.click(ig, 'setread', None)
        f = ig_setups._mem(ig)['form']
        self.assertEqual((f['car'], f['carwarn']), ('Peugeot208Rally4', False))
        ig_setups.click(ig, 'setmode', 'share')
        with mock.patch.object(setups, 'read_answer', return_value={'n': 12, 'ok': True, 'setup': DATA,
                                                                   'pawn': 'BP_ServiceParkPawn_C'}):
            ig_setups.click(ig, 'setread', None)
        self.assertTrue(ig_setups._mem(ig)['form']['carwarn'])
        self.assertIn("The game didn't say which car this is: check it is the car above.", walk(ig_setups.part(ig), []))

    def test_a_setup_that_fails_to_load_isn_t_asked_for_every_frame(self):
        ig = FakeIg()
        ig.app.api.setup.side_effect = RuntimeError('offline')
        ig_setups.part(ig)
        ig_setups.part(ig)
        ig_setups.part(ig)
        self.assertEqual(ig.app.api.setup.call_count, 1)
        self.assertIn("Couldn't load its settings.", walk(ig_setups.part(ig), []))

    def test_use_with_any_stage_goes_on_the_setup_s_stage(self):
        ig = FakeIg()
        ig_setups.part(ig)
        ig_setups.click(ig, 'setuse', 'abcd2345ef')
        self.assertEqual(setups.picked('HyundaiI20NRally2', 'GreeceS4LoutrakiFullForward')['code'], 'abcd2345ef')
        self.assertIsNone(setups.picked('HyundaiI20NRally2', 'WelesS4HafrenSouthFullForward'), 'not on every stage')


if __name__ == '__main__':
    unittest.main()
