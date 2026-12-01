// The questionnaire after a run (src/comments.js answerOf, liveAnswers): its answers, for TV's reporter and poll (the
// reporter's words are recorded in the app: nothing written by a driver is read out), through the whole worker on a
// real SQLite.
import test from 'node:test';
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import worker from '../src/index.js';
import { answerOf } from '../src/comments.js';
import { QUESTIONS } from '../src/questions.js';
import { fakeD1, sid } from './faked1.mjs';

const [ANN, BEN] = [sid(1), sid(2)];
const tokenOf = (s) => s.slice(-8).repeat(8);
const today = () => new Date().toISOString().slice(0, 10);

function world() {
  const f = fakeD1();
  for (const [s, n] of [[ANN, 'Ann'], [BEN, 'Ben']]) {
    f.db.prepare('INSERT INTO players (steam_id, name, created) VALUES (?, ?, 0)').run(s, n);
    f.db.prepare('INSERT INTO sessions (token_hash, steam_id, created) VALUES (?, ?, 0)')
      .run(createHash('sha256').update(tokenOf(s)).digest('hex'), s);
  }
  return f;
}

function dailyRun(db, who, status, totalMs) {
  db.prepare(`INSERT INTO runs (date, slot, steam_id, track, car, status, reason, clock_ms, resets, total_ms, created, started_at)
    VALUES (?, 1, ?, 'Wales Sweet Lamb', 'Ford Fiesta Rally2', ?, NULL, ?, 0, ?, ?, ?)`)
    .run(today(), who, status, totalMs, totalMs, Date.now() - 60000, Date.now() - 400000);
}

async function call(env, method, path, who = null, body = null) {
  const headers = { 'Content-Type': 'application/json', 'User-Agent': 'ACR-Daily/0.2.4 public' };
  if (who) headers.Authorization = 'Bearer ' + tokenOf(who);
  const r = await worker.fetch(new Request('https://acrdaily.com' + path, { method, headers,
    ...(body ? { body: JSON.stringify(body) } : {}) }), env, { waitUntil() {} });
  return { status: r.status, body: await r.json() };
}

test('an answer is checked against the questions', () => {
  assert.deepEqual(answerOf({ q: 'feel', a: 1 }), { q: 'feel', a: 1 });
  assert.equal(answerOf({ q: 'feel', a: 9 }), null);
  assert.equal(answerOf({ q: 'nope', a: 0 }), null);
  assert.equal(answerOf({ q: 'feel', a: 1.5 }), null);
  assert.equal(answerOf({}), null);
  for (const [id, q] of Object.entries(QUESTIONS)) assert.ok(q.q && q.a.length >= 3, id);
});

test('the answers alone: the daily\'s live list and its poll, never what a driver wrote', async () => {
  const { env, db } = world();
  dailyRun(db, ANN, 'finished', 201456);
  dailyRun(db, BEN, 'dnf', null);
  const on = `${today()}/1`;
  let r = await call(env, 'POST', '/api/comments', ANN, { on, text: 'Loved the fast bits' });   // (a line from before)
  assert.equal(r.status, 200, JSON.stringify(r.body));
  r = await call(env, 'POST', '/api/comments', ANN, { on, q: 'feel', a: 0 });   // (the questionnaire: no text)
  assert.equal(r.status, 200, JSON.stringify(r.body));
  assert.equal(r.body.comment.q, 'feel');
  assert.equal(db.prepare('SELECT body FROM comments WHERE steam_id = ?').get(ANN).body, 'Loved the fast bits');  // (kept)
  r = await call(env, 'POST', '/api/comments', BEN, { on, q: 'feel', a: 3 });
  assert.equal(r.status, 200, JSON.stringify(r.body));
  assert.equal(db.prepare('SELECT body FROM comments WHERE steam_id = ?').get(BEN).body, '');
  r = await call(env, 'GET', `/api/comments/live?on=${encodeURIComponent(on)}`, ANN);
  assert.equal(r.status, 200, JSON.stringify(r.body));
  const by = Object.fromEntries(r.body.answers.map((x) => [x.name, x]));
  assert.equal(by.Ann.ms, 201456);
  assert.equal(by.Ann.text, undefined);
  assert.equal(by.Ben.status, 'dnf');
  assert.equal(by.Ben.a, 3);
  assert.deepEqual(r.body.poll, { q: 'feel', counts: [1, 0, 0, 1], n: 2 });
  // (the board as before: today's lines on it once the day is over)
  const board = (await call(env, 'GET', `/api/leaderboard?date=${today()}&slot=1`, BEN)).body.entries;
  assert.equal(board.find((e) => e.name === 'Ann').comment, undefined);
});

test('no reporter route on the server any more: its words are recorded in the app', async () => {
  const { env } = world();
  const r = await call(env, 'POST', '/api/tv/reporter', ANN, { on: `${today()}/1`, lang: 'en' });
  assert.equal(r.status, 404);
});
