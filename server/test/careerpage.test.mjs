// /career on the website (src/careerpage.js): the ladder, this season's 13 rounds, the money, the sponsors and teams,
// drawn whole (no undefined, no NaN, euros not credits); hidden (no link, noindex) beside /career/licences; "opens
// soon" while CAREER is off. node --test test/*.test.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import worker from '../src/index.js';
import { careerPage } from '../src/careerpage.js';
import { CAREER, CHAMPS, ROTATIONS, SPONSORS, TEAMS } from '../src/careerdata.js';
import { fakeD1 } from './faked1.mjs';

const DAY = 86400000;
const NOW = CAREER.epoch + 8 * DAY;                       // Winter 2027, week 2

test('the page: the ladder, the season, the money, the sponsors and teams', () => {
  const html = careerPage({}, NOW, true);
  const body = html.slice(html.indexOf('<main'), html.indexOf('<script', html.indexOf('<main')));   // (the page's own words)
  assert.doesNotMatch(body, /undefined|NaN|\[object /);
  for (const c of CHAMPS) assert.ok(html.includes(c.name), c.name);
  for (const s of SPONSORS) assert.ok(html.includes(s.name), s.name);
  for (const x of TEAMS) assert.ok(html.includes(x.name), x.name);
  assert.match(html, /Winter 2027 · Week 2 of 13/);
  assert.equal((html.match(/class="rd[ "]/g) || []).length, 13, '13 rounds');
  assert.match(body, /class="rd now">\s*<div class="w">2</, 'this week marked');
  assert.ok(html.includes(`/career/shot/${{ Sweden: 'sweden' }[ROTATIONS[0][1]]}.webp`), 'this week\'s rally behind');
  assert.match(html, /€35,000/);
  assert.doesNotMatch(body, /credits/i, 'euros, never credits');
  assert.match(html, /class="on" href="\/career"/);
  assert.doesNotMatch(body, /CAREER opens soon/);
  const off = careerPage({}, NOW, false);
  assert.match(off.slice(off.indexOf('<main'), off.indexOf('<script', off.indexOf('<main'))), /CAREER opens soon/);
  // before the first season: Winter 2027's first week, nothing marked as now
  const early = careerPage({}, CAREER.epoch - 10 * DAY, false);
  assert.match(early, /Winter 2027 · Week 1 of 13/);
  assert.doesNotMatch(early, /class="rd now/);
});

test('/career and /career/licences: served, hidden from search engines, each linking the other', async () => {
  const { env } = fakeD1();
  for (const [path, on] of [['/career', '/career'], ['/career/licences', '/career/licences']]) {
    const res = await worker.fetch(new Request('https://acrdaily.com' + path), env, { waitUntil() {} });
    assert.equal(res.status, 200, path);
    assert.match(res.headers.get('X-Robots-Tag') || '', /noindex, nofollow/);
    const html = await res.text();
    assert.match(html, new RegExp(`class="on" href="${on}"`));
    assert.match(html, /<nav class="csub">/);
  }
  // CAREER off (CAREER_FROM empty): the page says so, the API is not there
  const r = await (await worker.fetch(new Request('https://acrdaily.com/career'), env, { waitUntil() {} })).text();
  assert.match(r.slice(r.indexOf('<main'), r.indexOf('<script', r.indexOf('<main'))), /CAREER opens soon/);
  const api = await worker.fetch(new Request('https://acrdaily.com/api/career'), env, { waitUntil() {} });
  assert.equal(api.status, 404);
});
