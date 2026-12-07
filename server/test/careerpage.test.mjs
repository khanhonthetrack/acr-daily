// /career on the website (src/careerpage.js): the ladder, this season's five rallies and their route, the garage, the
// money, the sponsors and teams with their logos, drawn whole (no undefined, no NaN, euros not credits); hidden (no link, noindex) beside /career/licences; "opens
// soon" while CAREER is off. node --test test/*.test.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import worker from '../src/index.js';
import { careerPage } from '../src/careerpage.js';
import { CAREER, CHAMPS, ROTATIONS, SPONSORS, TEAMS } from '../src/careerdata.js';
import { CAREER_ART } from '../src/careerart.js';
import { fakeD1 } from './faked1.mjs';

const DAY = 86400000;
const NOW = CAREER.epoch + 8 * DAY;                       // Winter 2027, Rally 1 open

test('the page: the ladder, the season\'s five rallies, the route, the garage, the money, the sponsors and teams', () => {
  const html = careerPage({}, NOW, true);
  const body = html.slice(html.indexOf('<main'), html.indexOf('<script', html.indexOf('<main')));   // (the page's own words)
  assert.doesNotMatch(body, /undefined|NaN|\[object /);
  for (const c of CHAMPS) assert.ok(html.includes(`/career/art/champ-${c.key}.webp`), c.key);
  for (const s of SPONSORS) assert.ok(html.includes(s.name) && html.includes(`/career/art/sponsor-${s.key}.webp`), s.name);
  for (const x of TEAMS) assert.ok(html.includes(x.name) && html.includes(`/career/art/team-${x.key}.webp`), x.name);
  assert.match(html, /Winter 2027 · Rally 1 · Monte Carlo · open now/);
  assert.equal((html.match(/class="ry[ "]/g) || []).length, 5, 'five rallies');
  assert.match(body, /class="ry now">/, 'the rally open now marked');
  assert.match(body, /class="ry fin/, 'the Season Finale');
  for (const r of ROTATIONS[0]) assert.ok(body.includes(`/career/shot/${{ Sweden: 'sweden', Wales: 'wales', Greece: 'greece', Alsace: 'alsace', 'Monte Carlo': 'monte-carlo' }[r]}.webp`), r);
  // the route: 20 stages, a row a tier, each driving its part (8, 12, 16, 18, 20)
  const row = (name) => body.slice(body.indexOf(`>${name}</div>`), body.indexOf('</div>', body.indexOf(`>${name}</div>`) + 1) + 2000);
  for (const [name, n] of [['Rookie', 8], ['Club', 12], ['National', 16], ['Continental', 18], ['World', 20]]) {
    const cells = row(name).match(/class="c( off)?"/g).slice(0, 20);
    assert.equal(cells.filter((c) => c === 'class="c"').length, n, name);
  }
  assert.match(body, /25<\/b>/);
  assert.match(html, /€35,000/);
  assert.match(body, /The auction house/);
  assert.match(body, /a run of 40/, 'the dealer\'s runs');
  assert.doesNotMatch(body, /credits/i, 'euros, never credits');
  assert.match(html, /class="on" href="\/career"/);
  assert.doesNotMatch(body, /CAREER opens soon/);
  const off = careerPage({}, NOW, false);
  assert.match(off.slice(off.indexOf('<main'), off.indexOf('<script', off.indexOf('<main'))), /CAREER opens soon/);
  // between rallies: the next one; before the first season: its first rally next, nothing marked as now
  assert.match(careerPage({}, CAREER.epoch + 16 * DAY, true), /Next: Rally 2 · Sweden/);
  const early = careerPage({}, CAREER.epoch - 10 * DAY, false);
  assert.match(early, /Winter 2027 · Next: Rally 1 · Monte Carlo/);
  assert.doesNotMatch(early, /class="ry now/);
});

test('the logos and the auction house\'s lots, served to anyone', async () => {
  const { env } = fakeD1();
  const res = await worker.fetch(new Request('https://acrdaily.com/career/art/sponsor-kestrel.webp'), env, { waitUntil() {} });
  assert.equal(res.status, 200);
  assert.equal(res.headers.get('Content-Type'), 'image/webp');
  assert.equal((await worker.fetch(new Request('https://acrdaily.com/career/art/nobody.webp'), env, { waitUntil() {} })).status, 404);
  for (const k of [...SPONSORS.map((x) => `sponsor-${x.key}`), ...TEAMS.map((x) => `team-${x.key}`), ...CHAMPS.map((x) => `champ-${x.key}`)]) {
    assert.ok(CAREER_ART[k], k);
  }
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
