// The dailies' cars in turn and their countries spread out (src/index.js carInTurn, spreadByCountry; the user,
// 22 Dec 2026: "spread cars and countries out").
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { carInTurn, spreadByCountry } from '../src/index.js';
import { POOL_CARS } from '../src/cars.js';

test('every car once before any comes back, and never twice within two days', () => {
  const N = POOL_CARS.length;
  for (let round = 0; round < 50; round++) {
    const names = new Set();
    for (let i = 0; i < N; i++) names.add(carInTurn(round * N + i).name);
    assert.equal(names.size, N);
  }
  for (let n = 0; n < 4000; n++) {
    for (let k = 1; k <= 3; k++) assert.notEqual(carInTurn(n).name, carInTurn(n + k).name, `slots ${n} and ${n + k}`);
  }
});

test('a country\'s stages are spread through the rotation', () => {
  const tracks = [...Array(16)].map((_, i) => `Sweden S${i}`).concat([...Array(14)].map((_, i) => `Monte Carlo M${i}`),
    [...Array(12)].map((_, i) => `Greece G${i}`), [...Array(10)].map((_, i) => `Alsace A${i}`), [...Array(8)].map((_, i) => `Wales W${i}`));
  const order = spreadByCountry(tracks);
  assert.deepEqual([...order].sort(), [...tracks].sort());
  let sameNext = 0;
  for (let i = 0; i < order.length; i++) if (order[i].split(' ')[0] === order[(i + 1) % order.length].split(' ')[0]) sameNext++;
  assert.ok(sameNext <= 2, `same country back to back ${sameNext} times`);
});
