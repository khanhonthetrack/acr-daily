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
    off = kw.pop('off', ())
    st = dict(tf.state(), **{k: [v] if k in tf.FIELDS and isinstance(v, str) else v for k, v in kw.items()})
    return [x['id'] for x in ITEMS if tf.match(x, st, status(x), off=off)]


class Filter(unittest.TestCase):
    def test_all_until_something_is_picked(self):
        self.assertEqual(len(ids()), len(ITEMS))
        self.assertFalse(tf.on(tf.state()))
        self.assertTrue(tf.on(dict(tf.state(), author=['x'])))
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

    def test_several_of_one_kind(self):
        self.assertEqual(ids(country=['pl', 'fr']), ['demo', 'gow'])         # (issue #198: any of them)
        self.assertEqual(ids(country=['pt', 'es'], surface=['Tarmac', 'Snow']), ['tossa'])
        self.assertEqual(ids(here=['no', 'update']), ['tossa', 'wrcg', 'demo', 'gow', 'draw'])

    def test_the_ones_the_player_hid(self):
        s = {}
        tf.hide(s, 'wrcg')
        tf.hide(s, 'tossa')
        off = tf.hidden(s)
        self.assertEqual(ids(off=off), ['lousa', 'demo', 'gow', 'draw'])
        self.assertEqual(ids(off=off, find='fafe'), [], 'nor found by a word')
        self.assertEqual(ids(off=off, here='hidden'), ['tossa', 'wrcg'])
        self.assertEqual(ids(off=off, here=['hidden', 'yes']), ['lousa', 'tossa', 'wrcg'])
        self.assertEqual(ids(off=off, here='update'), [], 'hidden is hidden, an update or not')
        self.assertEqual(len(ids(off=off, all=True)), len(ITEMS), 'sent here by the game for one: all of them')
        self.assertEqual([(v, n) for v, _w, n in tf.choices(ITEMS, tf.state(), 'here', status, off)], [('yes', 1), ('no', 3), ('hidden', 2)])
        self.assertEqual({v: n for v, _w, n in tf.choices(ITEMS, tf.state(), 'country', status, off)}['es'], 0)
        tf.hide(s, 'tossa', False)
        self.assertEqual(s, {tf.HIDDEN: ['wrcg']})
        self.assertEqual(tf.hidden({tf.HIDDEN: 'broken'}), set())

    def test_kept_for_the_next_start(self):
        s = {}
        st = dict(tf.state(), country=['pl', 'pt'], here=['no'], sort='top', find='fafe')
        self.assertTrue(tf.keep(s, 'tracks', st))
        self.assertFalse(tf.keep(s, 'tracks', st))
        self.assertEqual(tf.kept(s, 'tracks'), dict(st, find=''))
        self.assertEqual(tf.kept(s, 'cars'), tf.state())
        for broken in ({}, {tf.FILTERS: 3}, {tf.FILTERS: {'tracks': 'x'}}, {tf.FILTERS: {'tracks': {'country': 'pl', 'here': ['nonsense'], 'sort': 5}}}):
            self.assertEqual(tf.kept(broken, 'tracks'), tf.state())

    def test_any_word_accents_or_not(self):
        self.assertEqual(ids(find='lousa'), ['lousa'])
        self.assertEqual(ids(find='LOUSÃ'), ['lousa'])
        self.assertEqual(ids(find='goworow'), ['gow'])
        self.assertEqual(ids(find='portugal gravel'), ['lousa', 'wrcg', 'demo'])
        self.assertEqual(ids(find='montim'), ['wrcg'])                       # (a stage's own name)
        self.assertEqual(ids(find='nothing like it'), [])

    def test_a_menu_counts_what_it_would_leave(self):
        st = dict(tf.state(), surface=['Gravel'], country=['pt'])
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
        p.app = NS(s={}, _items=lambda tab: ITEMS, _community_status=status, rating=lambda i: {'gow': {'votes': 3, 'stars': 4.0}}.get(i, {}))
        p.d = NS(status=lambda key: {'state': 'none'})
        return p

    def test_the_page_shows_them_and_all_when_cleared(self):
        with mock.patch.object(downloads, '_school_open', lambda a: True):
            p = self.page(tf.state())
            self.assertEqual(p.keys()[0][:2], [('school', 'uzu'), ('item', 'lousa')])
            self.assertIsNone(p._only())
            p.filter['country'] = ['jp']
            self.assertEqual(p.keys()[0], [('school', 'uzu')])
            p.filter['country'] = ['pl']
            self.assertEqual(p.keys()[0], [('item', 'gow')])
            self.assertEqual(p._only(), {('item', 'gow')})
            # one hidden: INSTALL ALL leaves it out, with no filter on
            p.filter.update(tf.state())
            tf.hide(p.app.s, 'gow')
            self.assertNotIn(('item', 'gow'), p.keys()[0])
            self.assertEqual(p._only(), {('school', 'uzu')} | {('item', x['id']) for x in ITEMS if x['id'] != 'gow'})
            tf.hide(p.app.s, 'gow', False)
            # in another order: all of them alike, the school too
            p.filter.update(tf.state(), sort='name')
            self.assertEqual([k[1] for k in p.keys()[0]], ['wrcg', 'gow', 'draw', 'demo', 'lousa', 'uzu', 'tossa'])
            p.filter['sort'] = 'top'
            self.assertEqual([k[1] for k in p.keys()[0]][:2], ['gow', 'uzu'])
            # by when they came and were last updated (issue #239): one without a date after those with one, by name
            dated = [dict(x, **{'lousa': {'added': 10, 'updated': 50}, 'gow': {'added': 30, 'updated': 30}, 'tossa': {'added': 20}}.get(x['id'], {})) for x in ITEMS]
            p.app._items = lambda tab: dated
            p.filter['sort'] = 'new'
            self.assertEqual([k[1] for k in p.keys()[0]], ['gow', 'tossa', 'lousa', 'wrcg', 'draw', 'demo', 'uzu'])
            p.filter['sort'] = 'upd'
            self.assertEqual([k[1] for k in p.keys()[0]][:3], ['lousa', 'gow', 'tossa'])


def row_page(root, items, s=None, button=None):
    """A page just real enough to make its rows in `root`."""
    import tkinter as tk
    p = downloads.DownloadsPage.__new__(downloads.DownloadsPage)
    by = {x['id']: x for x in items}
    p.tab, p.filter, p.wide, p.k, p.font, p.cond, p._shown = 'tracks', tf.state(), set(), 1, 'DejaVu Sans', 'DejaVu Sans', None
    p.area = NS(inner=tk.Frame(root, bg=downloads.BG))
    p.area.inner.pack(fill='both', expand=True)
    p.L = NS(_button=button or (lambda where, text, fn, primary=False, **_k: tk.Label(where, text=text)))
    p.app = NS(s={} if s is None else s, mod_page=lambda _it: None)
    p.d = NS(item=by.get, name=lambda key: by[key[1]]['name'], stop=None, remove=None)

    def stars(_key, room):
        w = tk.Frame(room, bg=downloads.PANEL)
        w.said = tk.Label(w)
        return w
    p._stars, p.draw = stars, lambda: None
    return p


class HideButton(unittest.TestCase):
    """HIDE stands in a yellow box of its own: as grey as the links beside it, nobody saw it (the user, 1 Jan 2027)."""

    def setUp(self):
        import tkinter as tk
        try:
            self.root = tk.Tk()
        except tk.TclError as e:
            self.skipTest('no display: %s' % e)
        self.addCleanup(self.root.destroy)

    def test_a_yellow_box_that_hides_and_shows_again(self):
        p = row_page(self.root, ITEMS)
        r = p._row(('item', 'lousa'))
        w = r['hide']
        self.assertEqual((w['text'], str(w['fg']), str(w['highlightbackground']), int(w['highlightthickness'])),
                         ('HIDE', downloads.WAIT, downloads.WAIT, 1))
        self.root.update()
        with mock.patch.object(downloads.settings, 'save') as save:
            w.event_generate('<Button-1>')
            self.root.update()
        self.assertEqual(tf.hidden(p.app.s), {'lousa'})
        save.assert_called_once()
        self.assertEqual(p._row(('item', 'lousa'))['hide']['text'], 'SHOW AGAIN')

    def test_not_on_your_own_mod_before_it_is_up(self):
        own = dict(ITEMS[0], id='mine', mod={'test': True})
        self.assertNotIn('hide', row_page(self.root, [own])._row(('item', 'mine')))


class Bar(unittest.TestCase):
    def bar(self, st, s):
        b = tf.TrackBar.__new__(tf.TrackBar)
        b.st, b.items, b.status, b.off, b.said = st, lambda: ITEMS, status, lambda: tf.hidden(s), []
        b.changed = lambda: b.said.append(1)
        return b

    def test_a_menu_ticks_several(self):
        b = self.bar(tf.state(), {})
        b.pick('country', 'pt')
        b.pick('country', 'pl')
        self.assertEqual(b.st['country'], ['pt', 'pl'])
        self.assertEqual([w for w, _f, t in b.offers('country') if t], ['Poland (1)', 'Portugal (3)'])
        self.assertEqual(b.offers('country')[0][0], 'All (6)')
        b.pick('country', 'pt')
        self.assertEqual(b.st['country'], ['pl'])
        b.pick('country', '')
        self.assertEqual((b.st['country'], b.offers('country')[0][2]), ([], True))
        b.pick('sort', 'top')
        self.assertEqual((b.st['sort'], len(b.said)), ('top', 5))

    def test_any_pick_ends_all_of_them(self):
        b = self.bar(dict(tf.state(), all=True), {tf.HIDDEN: ['gow']})
        b.pick('surface', 'Snow')
        self.assertNotIn('all', b.st)


if __name__ == '__main__':
    unittest.main()
