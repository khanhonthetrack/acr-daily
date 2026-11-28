// A nations cup (spec.nations on a cup, src/cups.js): drivers sign up for the country of their flag at that moment
// (cup_entries.nation: kept for the whole cup, whatever flag they pick later), each with the entry fee. At the start
// the countries with at least `min` drivers make the bracket (the others' drivers get their fee back), seeded by their
// drivers' average rating (or at random). A match is two countries: an event every driver of both drives, and the
// country with the better average time goes through. Every driver of a country counts: one who didn't finish (a DNF, or
// not driven at all by the close) counts as the match's slowest finisher plus `plusS` seconds (src/teamscore.js
// teamResult: by avg, short slowest). The pot is shared by the countries' places (the cup's split), each country's
// share equally among its drivers.
//
// The user, 28 Nov 2026: "People sign up and already commit to the country they represent (even if they change flags
// after the start of the event, this doesnt change). They cant sign up without nationality. ... When we have country A
// vs country B, country wins if average of times submitted is better." Their answers: a country needs 2 drivers (else
// refunded), a DNF or a no-show counts as the slowest + 60 s, a country's prize split equally among its drivers.

import { teamResult, decideTeams } from './teamscore.js';
import { countryName } from './countries.js';
import { RATING } from './rating.js';

export const NATIONS = { min: 2, plusS: 60 };

/** The scoring a nations match uses (src/teamscore.js): everyone counts, the average, a missing one the slowest + plusS. */
export const nationScoring = (plusS = NATIONS.plusS) => ({ lineup: 'open', count: 'all', by: 'avg', short: 'slowest', plusS, plusPct: 0, min: 1 });

/** A cup's nations settings, or null (not a nations cup). */
export const nationsOf = (spec) => (spec && spec.nations ? { min: spec.nations.min || NATIONS.min, plusS: spec.nations.plusS ?? NATIONS.plusS } : null);

/** A country said: "Poland" (its code when unknown). */
export const nationName = (code) => countryName(code) || String(code || '').toUpperCase();

/** entries [{steam_id, nation, rating?}] -> Map nation -> [steam ids], in the order given. */
export function groupNations(entries) {
  const out = new Map();
  for (const e of entries) {
    if (!e.nation) continue;
    if (!out.has(e.nation)) out.set(e.nation, []);
    out.get(e.nation).push(e.steam_id);
  }
  return out;
}

/** Who plays: the countries with at least min drivers, and the drivers of the others (their fees go back).
 *  -> {teams: Map nation -> [steam ids], out: [entries]} */
export function splitNations(entries, min) {
  const g = groupNations(entries), teams = new Map(), short = new Set();
  for (const [n, ids] of g) (ids.length >= min ? teams.set(n, ids) : short.add(n));
  return { teams, out: entries.filter((e) => !e.nation || short.has(e.nation)) };
}

/** The countries as seedOrderOf takes them: [{steam_id: nation, rating: its drivers' average rating}]. */
export function nationSeedRows(teams, entries) {
  const rating = new Map(entries.map((e) => [e.steam_id, e.rating == null ? RATING.start : e.rating]));
  return [...teams].map(([n, ids]) => ({ steam_id: n, rating: ids.reduce((a, s) => a + rating.get(s), 0) / ids.length }));
}

/** A match's event standings rows with every driver of the two countries in (one who hasn't started it: 'dns'), so a
 *  no-show counts. rows: eventStandings rows; teams: [{id, drivers}]. */
export function withNoShows(rows, teams, names = new Map()) {
  const have = new Set(rows.map((r) => r.steamId));
  const add = teams.flatMap((t) => t.drivers.filter((s) => !have.has(s)).map((s) => ({ steamId: s, name: names.get(s) || null, status: 'dns', totalMs: null, done: 0 })));
  return [...rows, ...add];
}

/** One nations match as it stands: teamResult over both countries' drivers. -> [{id, rank, score, finishers, need,
 *  missing, pending, out, drivers}] best first. */
export function nationResult(rows, a, b, driversOf, plusS = NATIONS.plusS, names) {
  const teams = [a, b].filter(Boolean).map((n) => ({ id: n, drivers: driversOf.get(n) || [] }));
  return teamResult(withNoShows(rows, teams, names), teams, nationScoring(plusS));
}

/** A nations match decided once it closed: the better average goes through; neither country with a finisher, or a dead
 *  heat: the higher seed. seedOf(nation) -> seed. -> {winner, note} */
export function decideNations(rows, a, b, driversOf, seedOf, plusS = NATIONS.plusS) {
  if (!a || !b) return { winner: a || b, note: 'a bye' };
  const d = decideTeams(nationResult(rows, a, b, driversOf, plusS), a, b, nationScoring(plusS));
  const higher = seedOf(a) <= seedOf(b) ? a : b;
  if (!d.winner) return { winner: higher, note: d.note === 'nobody finished' ? 'nobody finished: the higher seed goes through' : 'a dead heat: the higher seed goes through' };
  return { winner: d.winner, note: d.note === 'the only team with a finisher' ? 'the only country with a finisher' : `on average ${d.note}` };
}

/** The pot shared: byNation Map nation -> credits (potPayouts over the countries' places) -> Map steamId -> credits,
 *  each country's share equally among its drivers (what doesn't divide: a credit more to its first drivers). */
export function nationPayouts(byNation, driversOf) {
  const out = new Map();
  for (const [n, amt] of byNation) {
    const ids = driversOf.get(n) || [];
    if (!ids.length || !(amt > 0)) continue;
    const each = Math.floor(amt / ids.length), left = amt - each * ids.length;
    ids.forEach((s, i) => out.set(s, each + (i < left ? 1 : 0)));
  }
  return out;
}
