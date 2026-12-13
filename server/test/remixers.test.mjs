import { test } from 'node:test';
import assert from 'node:assert/strict';
import { BUILDS, INSTALLER, RELEASES, remixersOut } from '../src/remixers.js';
import { LC } from '../src/licences.js';
import { readFileSync } from 'node:fs';

test('the ACR Remixer builds apps fetch by themselves: ours only, each with its size and SHA-256', () => {
  const out = remixersOut();
  assert.equal(out.installer, INSTALLER);
  assert.ok(out.versions[out.installer], 'the installer is one of them');
  for (const [v, x] of Object.entries(out.versions)) {
    assert.match(v, /^0\.4\.5-acrd\.\d+$/);
    assert.equal(x.url, `${RELEASES}${v}/stagegen-backend.exe`);
    assert.ok(x.url.startsWith('https://github.com/khanhonthetrack/acr-daily/releases/download/remixer-v'));
    assert.ok(Number.isInteger(x.size) && x.size > 1e7, v);
    assert.match(x.sha256, /^[0-9a-f]{64}$/, v);
    assert.equal(x.bare, true);
  }
  // (newest last, the installer the newest)
  const n = (v) => Number(v.split('.').at(-1));
  const vs = Object.keys(BUILDS);
  assert.deepEqual(vs.map(n), [...vs.map(n)].sort((a, b) => a - b));
  assert.equal(INSTALLER, vs.at(-1));
});

test('every remixer the server asks for is one an app can learn here', () => {
  for (const v of [LC.build, ...LC.older]) assert.ok(BUILDS[v], `licences: ${v}`);
  const toml = readFileSync(new URL('../wrangler.toml', import.meta.url), 'utf8');
  const next = (toml.match(/^HC_REMIXER_NEXT\s*=\s*"([^"]*)"/m) || [])[1] || '';
  // (an entry may carry its first day: 'version@YYYY-MM-DD', hardcore.remixerFor)
  for (const v of next.split(',').map((x) => x.trim().split('@')[0]).filter(Boolean)) assert.ok(BUILDS[v], `REMIX: ${v}`);
});
