"""The other crews of the story's rallies (story.py): invented names, the same all season, each quick or slow in their own
way, and their times on a stage.

A stage's reference time is a model's (tools/story/routes.py: the road's bends, the surface's grip), put right for the
conditions here (TUNE), for the difficulty (LEVELS) and, a little, for the player (calibrate): the field is roughly as
quick as they are, so a goal is there to be had by anyone who drives well for them, and still moves with how they drive.
Nothing here goes to the server.
"""
import random

FIELD = 43                         # the crews at the start, the player's with them
# (driver, co-driver, flag). The order is how quick they are, the first the quickest
CREWS = (
    ('Mikko Aaltola', 'Signe Falk', 'FIN'), ('Théo Marchetti', 'Luc Besnard', 'FRA'), ('Joakim Hedlund', 'Ola Brandvik', 'SWE'),
    ('Iker Zubeldia', 'Nerea Olano', 'ESP'), ('Tomasz Wilga', 'Ewa Rudnik', 'POL'), ('Ruairí Devane', 'Colm Hanley', 'IRL'),
    ('Matteo Sandrin', 'Giulia Ferro', 'ITA'), ('Kalle Rantanen', 'Jussi Laine', 'FIN'), ('Yannick Dupuis', 'Maud Carlier', 'BEL'),
    ('Henrik Solberget', 'Tor Nygaard', 'NOR'), ('Callum Reddie', 'Isla Baird', 'GBR'), ('Dimitris Vlachos', 'Eleni Sarri', 'GRC'),
    ('Pavel Hrubý', 'Jan Kolman', 'CZE'), ('Lukas Aigner', 'Eva Moser', 'AUT'), ('Rui Taborda', 'Inês Lobato', 'PRT'),
    ('Martin Kivisild', 'Kadri Tamm', 'EST'), ('Ben Tregaskis', 'Joe Penrose', 'GBR'), ('Arnaud Vialle', 'Clément Roux', 'FRA'),
    ('Jari Koskela', 'Mika Halme', 'FIN'), ('Stefan Bruckner', 'Nina Lorenz', 'DEU'), ('Aled Morris', 'Huw Bevan', 'GBR'),
    ('Diego Arrieta', 'Marcos Peña', 'ARG'), ('Nikolai Danev', 'Petar Iliev', 'BGR'), ('Emil Strand', 'Linn Åkerlund', 'SWE'),
    ('Jonas Petraitis', 'Rasa Urbona', 'LTU'), ('Marco Delvai', 'Paolo Rigon', 'ITA'), ('Craig Hollis', 'Dean Marsden', 'GBR'),
    ('Pierre Lacombe', 'Anne Teissier', 'FRA'), ('Toms Ozols', 'Andris Kalns', 'LVA'), ('Giorgos Manos', 'Nikos Petrou', 'GRC'),
    ('Sam Whitlock', 'Beth Arden', 'GBR'), ('Erik Nordin', 'Per Sjöö', 'SWE'), ('Vasco Pimentel', 'Tiago Reis', 'PRT'),
    ('Rhys Cadwallader', 'Megan Tudor', 'GBR'), ('Bastian Keller', 'Urs Steiner', 'CHE'), ('Olivier Tasset', 'Hugo Denis', 'FRA'),
    ('Milan Horvat', 'Ivan Kralj', 'HRV'), ('Finn Aukland', 'Siri Moen', 'NOR'), ('Peter Gaskell', 'Ray Dunning', 'GBR'),
    ('Laszlo Bakos', 'Reka Szabo', 'HUN'), ('Alun Prosser', 'Sioned Rees', 'GBR'), ('Graham Tilley', 'Moira Tilley', 'GBR'))
# 1993: the crews who signed (Alastair Kerr is the player's; Owen Pryce never finished)
CREWS_93 = (
    ('Owen Pryce', 'Gareth Pryce', 'GBR'), ('Lasse Ek', 'Bengt Sund', 'SWE'), ('Jean-Marc Talon', 'Alain Fabre', 'FRA'),
    ('Pentti Rautio', 'Olli Vainio', 'FIN'), ('Colin Strang', 'Doug Imrie', 'GBR'), ('Franco Bertolli', 'Sandro Pace', 'ITA'),
    ('Kenji Morita', 'Akio Hara', 'JPN'), ('Werner Pohl', 'Dieter Lang', 'DEU'), ('Dafydd Hughes', 'Ifor Lloyd', 'GBR'),
    ('Stig Alm', 'Ulf Berg', 'SWE'), ('Michel Garnier', 'Yves Colas', 'FRA'), ('Trevor Cope', 'Alan Birtles', 'GBR'),
    ('Seppo Harju', 'Risto Niemi', 'FIN'), ('Paddy Keane', 'Liam Roche', 'IRL'), ('Roger Stannard', 'Nigel Fry', 'GBR'),
    ('Carlo Vezzani', 'Dino Lupi', 'ITA'), ('Anders Holm', 'Leif Dahl', 'NOR'), ('Barry Ledger', 'Ken Moody', 'GBR'),
    ('Luis Carrasco', 'Pepe Marín', 'ESP'), ('Gwyn Parry', 'Emrys Jones', 'GBR'), ('Hannu Lehto', 'Ari Salo', 'FIN'),
    ('Keith Rudd', 'Tony Spall', 'GBR'), ('Bruno Lefort', 'Guy Morel', 'FRA'), ('Malcolm Ives', 'Phil Garside', 'GBR'),
    ('Jan Dekker', 'Piet Visser', 'NLD'), ('Terry Slade', 'Mick Oram', 'GBR'), ('Göran Lind', 'Sven Ros', 'SWE'),
    ('Ian Corbett', 'Rob Haigh', 'GBR'), ('Otto Zeller', 'Max Huber', 'AUT'), ('Wyn Probert', 'Idris Vaughan', 'GBR'),
    ('Derek Nunn', 'Les Pike', 'GBR'), ('Aldo Conte', 'Rino Bassi', 'ITA'), ('Frank Tait', 'Sandy Orr', 'GBR'),
    ('Hugh Brennan', 'Tom Daly', 'IRL'), ('Clive Rowntree', 'Geoff Lamb', 'GBR'), ('Mogens Friis', 'Kaj Toft', 'DNK'),
    ('Steve Hallam', 'Pete Crow', 'GBR'), ('Neville Dent', 'Ron Askew', 'GBR'), ('Elwyn Price', 'Glyn Watkin', 'GBR'),
    ('Bob Marsh', 'Jean Marsh', 'GBR'), ('Stan Wicks', 'Eric Wicks', 'GBR'))
# the statement: every crew that went past Owen Pryce's board, in the order they went past it, and nobody else. Roland Brandt
# didn't drive: he dictated it, and witnessed it with the rally's doctor
SIGNED_93 = ('Alastair Kerr',) + tuple(c[0] for c in CREWS_93 if c[0] != 'Owen Pryce')
WITNESSED_93 = ('Philip Amory', 'Roland Brandt')

# the model's times put right: how a quick crew gets round in these conditions, against the model on the bare road
TUNE = {'c1s1': 0.76, 'c1s2': 0.84, 'c2s1': 0.80, 'c2s2': 0.82, 'c3s1': 0.92, 'c3s2': 0.94, 'c4s1': 1.00, 'c4s2': 1.00,
        'c5s1': 0.96, 'c5s2': 0.93, 'c6s1': 1.00, 'c6s2': 1.02, 'c7s1': 0.98, 'c7s2': 1.05}
LEVELS = {'easy': 1.075, 'normal': 1.0, 'hard': 0.95}
SPREAD = 0.155                     # the last crew is this much slower than the first
USUAL = 1.045                      # where a player at the pace the field is set for ends up: about tenth
CAL_MIN, CAL_MAX = 0.80, 1.65
CAL_FIRST, CAL_LATER = 0.65, 0.25  # how much a stage's own time moves the field (the first one: nothing known before it)
# what the story says happened: (stage, driver) -> seconds lost, or None: out
STOPPED_FOR_SIGNE = 'Dimitris Vlachos'     # (the twelfth car to come to her: they stopped, and they went home)
FATE = {('c3s2', 'Mikko Aaltola'): 71.4, ('c6s2', 'Owen Pryce'): None}
FATE.update({(sid, who): None for sid in ('c4s2', 'c5s1', 'c5s2', 'c7s1', 'c7s2') for who in ('Mikko Aaltola', STOPPED_FOR_SIGNE)})
COUNTED = ('c4', 'c5', 'c6', 'c7')         # (Wales, both times: the story counts every car there, so nobody drops out by chance)
# the last night's cars on the road: Daniel first, the crews still in it, and last of all the player, who is in none of the tables
LAST_CAR = 1 + sum(1 for c in CREWS if ('c7s1', c[0]) not in FATE) + 1


def reference_ms(sid, model_s, level='normal'):
    """The quickest crew's time on a stage for a player the field needs no putting right for, ms."""
    return model_s * 1000.0 * TUNE.get(sid, 1.0) * LEVELS.get(level, 1.0)


def calibrate(cal, sid, model_s, level, ms, first):
    """How quick the field is for this player (a factor on every time), moved by a stage of theirs driven in ms."""
    if not ms or ms <= 0:
        return cal
    theirs = ms / (reference_ms(sid, model_s, level) * USUAL)
    w = CAL_FIRST if first else CAL_LATER
    return round(max(CAL_MIN, min(CAL_MAX, cal * (1 - w) + theirs * w)), 4)


def crews(sid):
    return CREWS_93 if sid.startswith('c6') else CREWS


def times(sid, model_s, level, cal):
    """[{driver, co, nat, ms (None: out)}] of the other crews on a stage: the same every time it is asked."""
    ref = reference_ms(sid, model_s, level) * cal
    who = crews(sid)
    out = []
    for i, (driver, co, nat) in enumerate(who):
        r = random.Random('%s/%s' % (sid, driver))
        k = 1.0 + SPREAD * (i / max(1, len(who) - 1)) ** 1.15 + r.gauss(0.0, 0.0075)
        ms = int(round(ref * max(0.985, k)))
        if (sid, driver) in FATE:
            lost = FATE[(sid, driver)]
            ms = None if lost is None else ms + int(lost * 1000)
        elif i > 2 and sid[:2] not in COUNTED and r.random() < 0.025:
            ms = None
        out.append({'driver': driver, 'co': co, 'nat': nat, 'ms': ms})
    return out


def standings(parts, me):
    """A rally's table after the stages driven. parts: [(the others' times (times()), the player's ms or None)] ; me:
    {driver, co, nat}. -> [{pos, driver, co, nat, ms, gap, me, out}], the ones out last."""
    total, dead, info = {}, set(), {}
    for others, mine in parts:
        for c in others + [dict(me, ms=mine)]:
            key = (c['driver'], c is not None and c['driver'] == me['driver'])
            info[key] = c
            if c['ms'] is None:
                dead.add(key)
            total[key] = total.get(key, 0) + (c['ms'] or 0)
    inn = sorted((k for k in total if k not in dead), key=lambda k: total[k])
    rows, best = [], total[inn[0]] if inn else 0
    for n, k in enumerate(inn + sorted(k for k in total if k in dead)):
        out = k in dead
        rows.append({'pos': None if out else n + 1, 'driver': k[0], 'co': info[k]['co'], 'nat': info[k]['nat'],
                     'ms': None if out else total[k], 'gap': None if out else total[k] - best, 'me': k[1], 'out': out})
    return rows
