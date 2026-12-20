// A run sent without a start time the server can use (the PC's clock hours off) is matched to the server's own record of
// the driver's first start, so its finish counts (DAWID SZPOT 2013, 20 Dec 2026: a 4:01 run sent 4.5 min after its start
// was off the board for an hour, then a DNF).
import test from 'node:test';
import assert from 'node:assert/strict';
import { attemptStart, countedRuns } from '../src/index.js';
import { fakeD1, sid } from './faked1.mjs';

const ANN = sid(1);
const DAY = '2026-12-20';

test('a run with no usable start time takes the first start it can be', async () => {
  const { env, db } = fakeD1();
  db.prepare('INSERT INTO players (steam_id, name, created) VALUES (?, ?, 0)').run(ANN, 'Ann');
  const start = 1797774653293;
  const now = start + 276000;                       // sent 4 min 36 s after the start, a 4:01.289 stage clock
  assert.equal(await attemptStart(env, ANN, DAY, 2, 241289, now), null, 'no start recorded: nothing to take');
  db.prepare('INSERT INTO attempts (steam_id, date, slot, started) VALUES (?, ?, ?, ?)').run(ANN, DAY, 2, start);
  assert.equal(await attemptStart(env, ANN, DAY, 2, 241289, now), start, 'that start\'s run');
  assert.equal(await attemptStart(env, ANN, DAY, 2, 241289, now + 30 * 60000), start, 'the official result 30 min late');
  assert.equal(await attemptStart(env, ANN, DAY, 2, 241289, now + 60 * 60000), null, 'an hour later: another run');
  assert.equal(await attemptStart(env, ANN, DAY, 2, 30000, start + 45 * 60000), null,
    'a short run begun 45 min after the start: not its run');
  assert.equal(await attemptStart(env, ANN, DAY, 2, 400000, now), null, 'a clock longer than the time since the start');

  // with it the run counts, not the start abandoned
  db.prepare(`INSERT INTO runs (date, slot, steam_id, track, car, status, reason, clock_ms, resets, total_ms, flags,
      app_version, created, started_at) VALUES (?, 2, ?, 'S', 'C', 'finished', '', 241289, 0, 241289, '[]', '0.2.24', ?, ?)`)
    .run(DAY, ANN, now, start);
  const mine = (await countedRuns(env, DAY, 2, now + 2 * 3600000)).counted.get(ANN);
  assert.ok(mine.run, 'counted');
  assert.equal(mine.dnf, null);
  assert.equal(await attemptStart(env, ANN, DAY, 2, 241289, now + 60000), null, 'its start is taken: a second run is not it');
});

test('without the start the arrival time leaves the run off (what it did before)', async () => {
  const { env, db } = fakeD1();
  db.prepare('INSERT INTO players (steam_id, name, created) VALUES (?, ?, 0)').run(ANN, 'Ann');
  const start = 1797774653293, now = start + 276000;
  db.prepare('INSERT INTO attempts (steam_id, date, slot, started) VALUES (?, ?, ?, ?)').run(ANN, DAY, 2, start);
  db.prepare(`INSERT INTO runs (date, slot, steam_id, track, car, status, reason, clock_ms, resets, total_ms, flags,
      app_version, created, started_at) VALUES (?, 2, ?, 'S', 'C', 'finished', '', 241289, 0, 241289, '[]', '0.2.24', ?, ?)`)
    .run(DAY, ANN, now, now);
  const mine = (await countedRuns(env, DAY, 2, now + 2 * 3600000)).counted.get(ANN);
  assert.equal(mine.run, null);
  assert.equal(mine.dnf, 'abandoned');
});
