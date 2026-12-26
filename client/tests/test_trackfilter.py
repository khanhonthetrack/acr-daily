"""DOWNLOADS › TRACKS' filter (trackfilter.py): what is shown, what each menu offers, INSTALL ALL only what is shown."""
import os
import sys
import unittest
from types import SimpleNamespace as NS
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
from acr_daily import downloads, trackfilter as tf  # noqa: E402

PL, PT, FR = ({'code': c, 'name': n} for c, n in (('pl', 'Poland'), ('pt', 'Portugal'), ('fr', 'France')))
ITEMS = [
    {'id': 'lousa', 'name': 'Lousã', 'author': 'Hattori Rally', 'surface': 'Gravel', 'countries': [PT]},
    {'id': 'tossa', 'name': 'Tossa', 'author': 'Albert Palahí', 'surface': 'Tarmac', 'countries': [{'code': 'es', 'name': 'Spain'}]},
    {'id': 'wrcg', 'name': 'Fafe', 'author': 'Albert Palahi, Sando Rally', 'surface': 'Gravel', 'countries': [PT],
     'stages': [{'stageId': 'X', 'name': 'Montim'}]},
    {'id': 'demo', 'name': 'JAnVi', 'author': 'JAnVi Sim Tech', 'surface': 'Gravel', 'countries': [PT, FR]},
    {'id': 'gow', 'name': 'Goworów', 'author': 'Marcin Steblej', 'surface': 'Snow', 'countries': [PL]},
    {'id': 'draw', 'name': 'Hairpin', 'author': 'generaljudas', 'surface': 'Gravel', 'countries': []},
]
STATUS = {'lousa': 'installed', 'tossa': 'update'}


def status(it):
    return STATUS.get(it['id'], 'install')


def ids(**kw):
    st = dict(tf.state(), **kw)
    return [x['id'] for x in ITEMS if tf.match(x, st, status(x))]


class Filter(unittest.TestCase):
    def test_all_until_something_is_picked(self):
        self.assertEqual(len(ids()), len(ITEMS))
        self.assertFalse(tf.on(tf.state()))
        self.assertTrue(tf.on(dict(tf.state(), author='x')))
        self.assertFalse(tf.on(dict(tf.state(), sort='top')), 'another order hides none')

    def test_by_country_author_surface_and_what_is_installed(self):
        self.assertEqual(ids(country='pt'), ['lousa', 'wrcg', 'demo'])
        self.assertEqual(ids(country='fr'), ['demo'])                        # (a pack in several countries: in each)
        self.assertEqual(ids(country=tf.NOWHERE), ['draw'])
        self.assertEqual(ids(author='albert palahi'), ['tossa', 'wrcg'])     # (with and without the accent: one person)
        self.assertEqual(ids(author='sando rally'), ['wrcg'])
        self.assertEqual(ids(surface='Snow'), ['gow'])
        self.assertEqual(ids(here='yes'), ['lousa', 'tossa'])                # (an update out: installed too)
        self.assertEqual(ids(here='update'), ['tossa'])
        self.assertEqual(ids(country='pt', here='no'), ['wrcg', 'demo'])

    def test_any_word_accents_or_not(self):
        self.assertEqual(ids(find='lousa'), ['lousa'])
        self.assertEqual(ids(find='LOUSÃ'), ['lousa'])
        self.assertEqual(ids(find='goworow'), ['gow'])
        self.assertEqual(ids(find='portugal gravel'), ['lousa', 'wrcg', 'demo'])
        self.assertEqual(ids(find='montim'), ['wrcg'])                       # (a stage's own name)
        self.assertEqual(ids(find='nothing like it'), [])

    def test_a_menu_counts_what_it_would_leave(self):
        st = dict(tf.state(), surface='Gravel', country='pt')
        got = {v: n for v, _w, n in tf.choices(ITEMS, st, 'country', status)}
        self.assertEqual(got, {'pt': 3, 'es': 0, 'fr': 1, 'pl': 0, tf.NOWHERE: 1})
        self.assertEqual(tf.choices(ITEMS, tf.state(), 'country', status)[-1][0], tf.NOWHERE)       # (last)
        self.assertIn(('albert palahi', 'Albert Palahí', 2), tf.choices(ITEMS, tf.state(), 'author', status))
        self.assertEqual([v for v, _w, _n in tf.choices(ITEMS, tf.state(), 'here', status)], ['yes', 'no', 'update'])

    def test_a_server_that_says_no_country_has_no_menu_for_it(self):
        old = [{k: v for k, v in x.items() if k != 'countries'} for x in ITEMS]
        self.assertEqual(tf.choices(old, tf.state(), 'country', status), [])


class InstallAll(unittest.TestCase):
    def test_only_what_is_shown(self):
        app = NS(_items=lambda tab: ITEMS, _community_status=status, _community_man={}, downloads=None, root=None)
        with mock.patch('acr_daily.modsui.Mods'):
            d = downloads.Downloads(app)
        d.status = lambda key: {'button': 'INSTALL'}
        self.assertEqual([k[1] for k in d.todo('tracks')], ['tossa', 'wrcg', 'demo', 'gow', 'draw'])
        self.assertEqual([k[1] for k in d.todo('tracks', {('item', 'gow'), ('item', 'lousa')})], ['gow'])


class Page(unittest.TestCase):
    def page(self, st):
        p = downloads.DownloadsPage.__new__(downloads.DownloadsPage)
        p.tab, p.filter, p.upto, p.rank = 'tracks', st, downloads.LV_PAGE, {}
        p.app = NS(_items=lambda tab: ITEMS, _community_status=status, rating=lambda i: {'gow': {'votes': 3, 'stars': 4.0}}.get(i, {}))
        p.d = NS(status=lambda key: {'state': 'none'})
        return p

    def test_the_page_shows_them_and_all_when_cleared(self):
        with mock.patch.object(downloads, '_school_open', lambda a: True):
            p = self.page(tf.state())
            self.assertEqual(p.keys()[0][:2], [('school', 'uzu'), ('item', 'lousa')])
            self.assertIsNone(p._only())
            p.filter['country'] = 'jp'
            self.assertEqual(p.keys()[0], [('school', 'uzu')])
            p.filter['country'] = 'pl'
            self.assertEqual(p.keys()[0], [('item', 'gow')])
            self.assertEqual(p._only(), {('item', 'gow')})
            # in another order: all of them alike, the school too
            p.filter.update(tf.state(), sort='name')
            self.assertEqual([k[1] for k in p.keys()[0]], ['wrcg', 'gow', 'draw', 'demo', 'lousa', 'uzu', 'tossa'])
            p.filter['sort'] = 'top'
            self.assertEqual([k[1] for k in p.keys()[0]][:2], ['gow', 'uzu'])


if __name__ == '__main__':
    unittest.main()
