// The queries that read the most rows use their index (migration 0119, 28 Dec 2026): a scan of the whole ledger on every look at the
// live rally list cost more than everything else together.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { fakeD1 } from './faked1.mjs';

test('the prize check and a driver\'s licence runs go by an index, and the migration may run twice', () => {
  const { db } = fakeD1();
  const sql = readFileSync(new URL('../migrations/0119_read_indexes.sql', import.meta.url), 'utf8');
  db.exec(sql);
  db.exec(sql);
  const plan = (q) => db.prepare(`EXPLAIN QUERY PLAN ${q}`).all('x').map((r) => r.detail).join('; ');
  const src = readFileSync(new URL('../src/liverallies.js', import.meta.url), 'utf8');
  const q = "SELECT 1 AS x FROM credit_ledger WHERE kind = 'special-prize' AND ref = ? LIMIT 1";
  assert.ok(src.includes(q), 'the query as payPrize asks it');
  assert.match(plan(q), /credit_ledger_special/);
  assert.match(plan('SELECT test, total_ms, runs FROM lc_runs WHERE steam_id = ?'), /lc_runs_driver/);
});
