// ROAD TO PRO's cards in hand (career_perks: the store's packs, src/careerpacks.js; careerdata.js CARDS): what is left of
// each, and how a bill is paid with them. A card is used by itself at the next bill or rally it is for, and a card that
// saves money lasts until it has saved all it can, so none is wasted on a small bill:
//   garage, dealer   pct % off the garage's bills / a new car, until `left` € are saved
//   service          `left` seconds at a Service Park, at Rookie's rate (a dearer tier's minute takes more of them)
//   truck, borrow    `left` times: so much off the recovery truck / a borrowed historic car's event (all of it in Rookie)
//   contract         the next `left` rallies started after it and finished: the sponsor pays pct % more, to a most
//   (what one use is worth at most, the same in every tier: careerdata.js CARD_WORTH)
// No imports of the career's other files: src/careerhooks.js and src/career.js both use it.

/** A driver's cards with something left, the best first. */
export const perksStmt = (env, sid) => env.DB.prepare('SELECT * FROM career_perks WHERE steam_id = ? AND left > 0 ORDER BY pct DESC, id').bind(sid);
export const perksOf = async (env, sid) => (await perksStmt(env, sid).all()).results || [];

/** A bill paid with the cards of a kind: {pay, off, uses: [{id, n}]}. One showroom card a car, the best: several at once made a
 *  new car cheaper than what the house pays for it (found in the game, 17 Dec 2026: 35 % off a 208, then sold at a profit). */
export function withCards(perks, kind, amount) {
  let pay = Math.max(0, Math.round(amount || 0));
  const uses = [];
  for (const p of perks || []) {
    if (p.kind !== kind || pay <= 0) continue;
    const n = Math.min(p.left, Math.floor(pay * (p.pct || 100) / 100));
    if (n <= 0) continue;
    uses.push({ id: p.id, n });
    pay -= n;
    if (kind === 'dealer') break;
  }
  return { pay, off: Math.round(amount || 0) - pay, uses };
}
/** What is left in all of a kind (service: seconds; truck, borrow: times). */
export const leftOf = (perks, kind) => (perks || []).filter((p) => p.kind === kind).reduce((a, p) => a + p.left, 0);

/** The cards' use, taken off: the statements. ref: what used it, once (a ledger row's ref: put these BEFORE the row, and a
 *  bill asked for twice takes its cards once). */
export const useStmts = (env, sid, uses, now, ref = null) => uses.map((u) => env.DB.prepare(`UPDATE career_perks SET left = MAX(0, left - ?1),
  used = ?2, ref = COALESCE(?3, ref) WHERE id = ?4 AND steam_id = ?5
  AND (?3 IS NULL OR NOT EXISTS (SELECT 1 FROM career_ledger WHERE steam_id = ?5 AND ref = ?3))`).bind(u.n, now, ref, u.id, sid));

/** One use of a "for nothing" card (truck, borrow), if there is one and `ref` isn't in the ledger yet: the statement. The
 *  bill after it looks for it (careerhooks.js truckStmts). */
export const onceStmt = (env, sid, kind, ref, now) => env.DB.prepare(`UPDATE career_perks SET left = left - 1, used = ?1, ref = ?2
  WHERE id = (SELECT id FROM career_perks WHERE steam_id = ?3 AND kind = ?4 AND left > 0 ORDER BY id LIMIT 1)
  AND NOT EXISTS (SELECT 1 FROM career_ledger WHERE steam_id = ?3 AND ref = ?2)`).bind(now, ref, sid, kind);
