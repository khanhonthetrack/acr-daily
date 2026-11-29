// Only the daily's counting run is on its stage for the others (the map, the stream overlay, WATCH): the run of the
// driver's first start, none of theirs before it (the user, 29 Nov 2026: practice runs were shown as on the stage).
import test from 'node:test';
import assert from 'node:assert/strict';
import { countingRun } from '../src/index.js';
import { fakeD1, sid } from './faked1.mjs';

const ANN = sid(1);
const DAY = '2026-11-29';

test('the first start\'s run counts; a run started later, or after a run already in, is practice', async () => {
  const { env, db } = fakeD1();
  db.prepare('INSERT INTO players (steam_id, name, created) VALUES (?, ?, 0)').run(ANN, 'Ann');
  const t0 = Date.now() - 600000;
  assert.equal(await countingRun(env, ANN, DAY, 1, null), true, 'no startedAt: can\'t tell, taken');
  assert.equal(await countingRun(env, ANN, DAY, 1, t0 / 1000), true, 'no first start yet');
  db.prepare('INSERT INTO attempts (steam_id, date, slot, started) VALUES (?, ?, ?, ?)').run(ANN, DAY, 1, t0);
  assert.equal(await countingRun(env, ANN, DAY, 1, t0 / 1000), true, 'that start\'s run');
  assert.equal(await countingRun(env, ANN, DAY, 1, (t0 + 1500) / 1000), true, 'to START_SAME_MS');
  assert.equal(await countingRun(env, ANN, DAY, 1, (t0 + 300000) / 1000), false, 'driven again: practice');
  assert.equal(await countingRun(env, ANN, DAY, 2, (t0 + 300000) / 1000), true, 'the other daily is its own');
});
