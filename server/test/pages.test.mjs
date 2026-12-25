// The website's pages build, and the scripts in them parse (a slip in a page's inline JavaScript only shows in a
// browser otherwise).
// node --test test/*.test.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import { adminPage } from '../src/adminpage.js';
import { driverPage, rankingPage, teamPage, teamsPage } from '../src/driverpages.js';
import { cupPage, cupsPage, h2hPage, inboxPage } from '../src/socialpages.js';
import { guidePage } from '../src/guidepage.js';
import { sitePage } from '../src/site.js';
import { labMapPage } from '../src/labmap.js';
import { changelogPage } from '../src/changelogpage.js';

const ENV = { SOURCE_URL: 'https://github.com/x/y', LATEST_VERSION: '1.0.0', DOWNLOAD_URL: 'https://x/{version}/a.exe', DISCORD_URL: 'https://discord.gg/x' };
const PAGES = {
  home: () => sitePage(ENV), guide: () => guidePage(ENV), admin: () => adminPage(),
  driver: () => driverPage('76561198000000001', ENV), ranking: () => rankingPage(ENV), teams: () => teamsPage(ENV), team: () => teamPage('abcdefgh', ENV),
  cup: () => cupPage('abcdefgh', ENV), cups: () => cupsPage(ENV), h2h: () => h2hPage(ENV), inbox: () => inboxPage(ENV),
  'live map': () => labMapPage(), changelog: () => changelogPage(ENV),
};

for (const [name, make] of Object.entries(PAGES)) {
  test(`the ${name} page builds and its scripts parse`, () => {
    const h = make();
    assert.match(h, /^<!doctype html>/i);
    const scripts = [...h.matchAll(/<script>([\s\S]*?)<\/script>/g)].map((m) => m[1]);
    for (const s of scripts) assert.doesNotThrow(() => new Function(s), `${name}: a script that doesn't parse`);
  });
}

test('no LIVE page any more: no link to it in any header', () => {
  assert.doesNotMatch(sitePage(ENV), /href="\/live"/);
  for (const page of [cupPage('abcdefgh', ENV), h2hPage(ENV)]) assert.doesNotMatch(page, /href="\/live"/);
});

test('the home page has no Live map button any more; the guide covers the parts of the game', () => {
  assert.doesNotMatch(sitePage(ENV), /class="hof livemap"/);
  const g = guidePage(ENV);
  for (const id of ['dailies', 'credits', '1v1', 'cups', 'leagues', 'rating', 'driver', 'shop', 'inbox', 'app', 'faq']) assert.match(g, new RegExp(`id="${id}"`));
  assert.match(g, /Can I buy credits\?/);
});

test('the guide says how on Linux once the app that runs there is out (0.2.31)', () => {
  assert.doesNotMatch(guidePage({ LATEST_VERSION: '0.2.30' }), /protontricks/);
  for (const v of ['0.2.31', '0.3.0']) assert.match(guidePage({ LATEST_VERSION: v }), /protontricks-launch --appid 3917090/, v);
});
