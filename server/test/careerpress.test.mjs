// ROAD TO PRO's interviews and the sponsor's money (src/careerpress.js, career.js settleRound; the user, 17 Dec 2026: 20 % a
// bold answer or a call-out, up or down, 5 % a careful one), on a real SQLite (schema.sql). node --test test/*.test.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import { leaguesApi } from '../src/leaguesapi.js';
import { careerApi, makeSeason, settleRound } from '../src/career.js';
import { CAREER, PRESS, seasonAt } from '../src/careerdata.js';
import { mediaQuestions, promisesOf, promisesPct, QUESTIONS, questionOut, readAnswers } from '../src/careerpress.js';
import { MENU_NAMES } from '../src/stages.js';
import { APP, fromSs1, ssStages } from './career-skip.mjs';
import { fakeD1, sid } from './faked1.mjs';

const H = 3600000, DAY = 24 * H;
const NOW = CAREER.epoch + DAY + 12 * H;
const RALLY_OF = { Alsace: 'Alsace', Greece: 'Greece', MonteCarlo: 'Monte Carlo', Weles: 'Wales', Sweden: 'Sweden' };
const [ANN, BEN] = [sid(1), sid(2)];
const UA = { 'User-Agent': APP };
function setup() {
  const f = fakeD1();
  for (const [id, name] of Object.entries(MENU_NAMES)) {
    f.db.prepare('INSERT INTO routes (track, points, length, updated, stage_id) VALUES (?, \'[]\', 6000, 0, ?)').run(`${RALLY_OF[id.match(/^[A-Z][a-z]+(?:Carlo)?/)[0]]} ${name}`, id);
  }
  for (const s of [ANN, BEN]) f.db.prepare('INSERT INTO players (steam_id, name, created) VALUES (?, ?, 0)').run(s, `Driver ${s.slice(-1)}`);
  return f;
}
async function call(api, env, who, path, body, now) {
  const url = new URL(`https://acrdaily.com${path}`);
  const req = new Request(url, body ? { method: 'POST', body: JSON.stringify(body), headers: { 'Content-Type': 'application/json', ...UA } } : { headers: UA });
  const me = { steam_id: who, name: 'Driver' };
  const res = api === careerApi
    ? await careerApi(req, env, url.pathname, url, me, true, now, { json: (o, status = 200) => Response.json(o, { status }), err: (e, status = 400) => Response.json({ error: e }, { status }) })
    : await leaguesApi(req, env, url.pathname, url, me, true, now);
  return { status: res.status, body: await res.json() };
}
const career = (env, who, path, body = null, now = NOW) => call(careerApi, env, who, path, body, now);
const league = (env, who, path, body = null, now = NOW) => fromSs1(env, (p, b) => call(leaguesApi, env, who, p, b, now))(path, body);   // (from SS1: the shakedown skipped)
const ok = async (p) => { const r = await p; assert.ok(r.status < 300, JSON.stringify(r.body)); return r.body; };
const money = (db, s) => db.prepare('SELECT COALESCE(SUM(amount), 0) AS m FROM career_ledger WHERE steam_id = ?').get(s).m;
const give = (db, s, n) => db.prepare("INSERT INTO career_ledger (steam_id, season, kind, amount, created) VALUES (?, 0, 'adjust', ?, 0)").run(s, n);
/** A career with a 208 and `extra` euros. */
async function begin(env, db, who, extra = 0) {
  await ok(career(env, who, '/api/career/start', {}));
  await ok(career(env, who, '/api/career/car/buy', { car: 'Peugeot208Rally4' }));
  if (extra) give(db, who, extra);
}
const rawRound = (db, no) => db.prepare(`SELECT r.*, e.stages, e.opens, e.closes FROM career_rounds r JOIN league_events e ON e.id = r.event_id
  WHERE r.champ = 'rookie-m' AND r.no = ?`).get(no);
const roundOf = (db, no) => { const r = rawRound(db, no); return r && { ...r, stages: ssStages(r.stages) }; };

const CTX = { rally: 'Wales', next: 'Alsace', rival: 'Ben', rivalSid: BEN, winner: 'Ben', winnerSid: BEN };
/** An answered interview: [[question id, answer], ...]. */
const say = (db, who, at, answers, ctx = CTX) => Number(db.prepare(`INSERT INTO career_press (steam_id, ref, kind, season, title, questions, answers, opened, closes, done)
  VALUES (?, ?, 'round', 0, 'After Rally 0', ?, ?, 0, ?, ?)`).run(who, `t:${at}:${Math.random()}`, JSON.stringify(answers.map(([id]) => ({ id, ctx }))),
  JSON.stringify(answers.map(([, k]) => k)), at + DAY, at).lastInsertRowid);
const used = (db, id) => db.prepare('SELECT used FROM career_press WHERE id = ?').get(id).used;
async function drive(env, who, ev, { ms = 300000, dnfAt = null } = {}) {
  const n = JSON.parse(ev.stages).length;
  await ok(league(env, who, `/api/events/${ev.event_id}/start`, { car: 'Peugeot 208 Rally4', at: NOW }));
  for (let k = 0; k < n; k++) {
    if (k) await ok(league(env, who, `/api/events/${ev.event_id}/begin`, { no: k, at: NOW + k }));
    if (k === dnfAt) { await ok(league(env, who, `/api/events/${ev.event_id}/dnf`, { no: k, reason: 'crashed', damage: {} })); return; }
    await ok(league(env, who, `/api/events/${ev.event_id}/stage`, { no: k, timeMs: ms, penaltyMs: 0 }));
  }
}
const settle = (env, db, ev) => settleRound(env, db.prepare('SELECT * FROM career_rounds WHERE event_id = ?').get(ev.event_id), ev.closes + H);
const paidOf = (db, who, ev) => Object.fromEntries(db.prepare('SELECT kind, amount FROM career_ledger WHERE steam_id = ? AND event_id = ?').all(who, ev.event_id).map((r) => [r.kind, r.amount]));
const sponsorOf = (p) => p.finish + (p.target || 0) + (p.rival || 0);

test('every question has one bold answer or call-out, the rest careful, and each says what it does', () => {
  for (const [id, q] of Object.entries(QUESTIONS)) {
    assert.deepEqual(q.a.map((a) => !!(a.bold || a.rival)), [true, false, false], id);
    const out = questionOut({ id, ctx: CTX });
    assert.deepEqual(out.answers.map((a) => a.effect.pct), [PRESS.bold, PRESS.careful, PRESS.careful], id);
    assert.equal(out.answers[0].effect.on, q.a[0].rival ? 'beat' : 'target', id);
    assert.ok(!JSON.stringify(out).includes(BEN), 'no steam id shown');
    if (q.a[0].rival) assert.equal(out.answers[0].effect.name, 'Ben');
  }
  assert.equal(questionOut({ id: 'rivB', ctx: { rally: 'Wales' } }).answers[0].effect.on, 'target', 'nobody to call out: about the target');
  assert.equal(mediaQuestions('x').length, 3);
  assert.deepEqual(readAnswers([{ id: 'win1', ctx: CTX }, { id: 'rivB', ctx: CTX }], [0, 0]).calls, [{ sid: BEN, t: 'Normal. I\'m faster than Ben.' }], 'told what was said about them');
});

test('what the answers add up to, at most 60 % either way', () => {
  const rows = [{ questions: JSON.stringify([{ id: 'win1', ctx: CTX }, { id: 'rivB', ctx: CTX }, { id: 'gen1', ctx: CTX }]), answers: '[0,0,1]' }];
  const p = promisesOf(rows);
  assert.deepEqual(p, { target: 20, sure: 5, beat: [{ sid: BEN, name: 'Ben', pct: 20 }] });
  assert.equal(promisesPct(p, true, () => true), 45);
  assert.equal(promisesPct(p, false, () => false), -35);
  assert.equal(promisesPct(p, true, () => null), 25, 'the one called out stayed away: nothing for it');
  const four = promisesOf([{ questions: JSON.stringify(['win1', 'win2', 'gen1', 'gen2'].map((id) => ({ id, ctx: CTX }))), answers: '[0,0,0,0]' }]);
  assert.deepEqual([promisesPct(four, true, () => null), promisesPct(four, false, () => null)], [60, -60]);
  assert.deepEqual(promisesOf([{ questions: rows[0].questions, answers: '[-1,-1,-1]' }]), { target: 0, sure: 0, beat: [] }, 'no comment: nothing');
});

test('paid at the next rally started: more when it is done, less when it is not; once', async () => {
  const { env, db } = setup();
  await makeSeason(env, seasonAt(NOW), NOW);
  await begin(env, db, ANN);
  await begin(env, db, BEN);
  const ev = roundOf(db, 1);
  const a = say(db, ANN, NOW - H, [['win1', 0], ['rivB', 0], ['gen1', 1]]);                       // (the target, beat Ben, careful)
  const b = say(db, BEN, NOW - H, [['rivB', 0], ['pod2', 0], ['gen1', -1]], { ...CTX, rival: 'Ann', rivalSid: ANN, winner: 'Ann', winnerSid: ANN });   // (beat Ann, twice)
  const late = say(db, ANN, NOW + H, [['win1', 0]]);
  let o = await ok(career(env, ANN, '/api/career'));
  assert.deepEqual(o.press.next, { target: 40, sure: 5, beat: [{ name: 'Ben', pct: 20 }] }, 'not started yet: all of it');
  await drive(env, ANN, ev);
  o = await ok(career(env, ANN, '/api/career'));
  assert.deepEqual(o.press.next, { target: 20, sure: 5, beat: [{ name: 'Ben', pct: 20 }] }, 'started: what was said before');
  await drive(env, BEN, ev, { ms: 310000 });
  await settle(env, db, ev);
  const pa = paidOf(db, ANN, ev), pb = paidOf(db, BEN, ev);
  assert.ok(pa.target && pa.rival && pa.prize > 0);
  assert.equal(pa.press, Math.round(sponsorOf(pa) * 0.45), 'of the sponsor\'s pay, not of the prize money');
  assert.equal(pb.press, -Math.round(sponsorOf(pb) * 0.4));
  assert.deepEqual([used(db, a), used(db, b), used(db, late)], [ev.event_id, ev.event_id, null], 'said after the start: for the next one');
  assert.equal(db.prepare('SELECT earned FROM career_results WHERE event_id = ? AND steam_id = ?').get(ev.event_id, BEN).earned, Object.entries(pb).reduce((n, [, v]) => n + v, 0));
  const news = (await ok(career(env, BEN, '/api/career', null, ev.closes + H))).news.map((n) => n.text).join('|');
  assert.match(news, /Interview: -40 %/);
  o = await ok(career(env, ANN, '/api/career', null, ev.closes + H));
  assert.deepEqual(o.press.next, { target: 20, sure: 0, beat: [] }, 'what is left to count');
});

test('a retirement: the sponsor pays nothing, so nothing is taken; no interview, no change', async () => {
  const { env, db } = setup();
  await makeSeason(env, seasonAt(NOW), NOW);
  await begin(env, db, ANN);
  await begin(env, db, BEN);
  const ev = roundOf(db, 1), a = say(db, ANN, NOW - H, [['win1', 0], ['win2', 0], ['gen1', 0]]);
  await drive(env, ANN, ev, { dnfAt: 1 });
  await drive(env, BEN, ev);
  await settle(env, db, ev);
  assert.equal(paidOf(db, ANN, ev).press, undefined);
  assert.equal(used(db, a), ev.event_id, 'said for that rally: over');
  assert.ok(money(db, ANN) >= 0);
  assert.equal(paidOf(db, BEN, ev).press, undefined);
});
