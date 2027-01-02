// /career on the website (src/careerpage.js): the ladder, this season's five rallies and their route, the garage, the
// money, the sponsors with their logos, drawn whole (no undefined, no NaN, euros not credits); hidden (no link, noindex) beside /licences; "opens
// soon" while CAREER is off. node --test test/*.test.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import worker from '../src/index.js';
import { careerPage } from '../src/careerpage.js';
import { CARDS, CAREER, CHAMPS, PRICES, ROTATIONS, SPONSORS, carTier, rallyWindow, seasonAt, sideCalendar } from '../src/careerdata.js';
import { CARS } from '../src/cars.js';
import { CAR_PHOTOS } from '../src/carphotos.js';
import { CAREER_ART } from '../src/careerart.js';
import { fakeD1 } from './faked1.mjs';

const DAY = 86400000;
const NOW = CAREER.epoch + 8 * DAY;                       // Winter 2027, Rally 1 open

test('the page: the ladder, the season\'s five rallies, the route, the garage, the money, the sponsors', () => {
  const html = careerPage({}, NOW, true);
  const body = html.slice(html.indexOf('<main'), html.indexOf('<script', html.indexOf('<main')));   // (the page's own words)
  assert.doesNotMatch(body, /undefined|NaN|\[object /);
  for (const c of CHAMPS) assert.ok(html.includes(`/career/art/champ-${c.key}.webp`), c.key);
  for (const s of SPONSORS) assert.ok(html.includes(s.name) && html.includes(`/career/art/sponsor-${s.key}.webp`), s.name);
  assert.match(html, /Winter 2027 · Rally 1 · Monte Carlo · Live/);
  // the route: the shakedown and 20 stages, a row a tier, each driving its part (8, 12, 16, 18, 20), its last its Power Stage
  assert.match(body, /class="h sd0" title="Shakedown">SD<\/div>/);
  const row = (name) => body.slice(body.indexOf(`>${name}</div>`), body.indexOf('</div>', body.indexOf(`>${name}</div>`) + 1) + 2000);
  for (const [name, n] of [['Rookie', 8], ['Club', 12], ['National', 16], ['Continental', 18], ['World', 20]]) {
    const cells = row(name).match(/class="c( off)?( pw)?"/g).slice(0, 20);
    assert.equal(cells.filter((c) => !/off/.test(c)).length, n, name);
    assert.deepEqual(cells.map((c, i) => (/pw/.test(c) ? i + 1 : 0)).filter(Boolean), [n], `${name}: the Power Stage its last`);
  }
  assert.match(body, /60<\/b>/);
  assert.match(html, /€25,000/);
  // ROAD TO PRO: best 4 of 5, the Finale's points, groups, the sponsor market, the press, the calendar buttons
  assert.match(body, /Your best 4 of 5 rallies count/);
  assert.match(body, /The Finale pays 1\.5x points\./);
  assert.match(body, /Then 400 for P11, one less a place, to 1 for P410/, 'Rookie, one big group: its own points');
  assert.match(body, /groups of 30, sorted by the daily ranking.*All Rookies are in one group/);
  assert.match(body, /P19 or better.*P14 or better.*P9 or better/s, 'the three offers');
  assert.match(body, /You can't go below zero/);
  assert.match(body, /the top 5 of each group go up and the bottom 10 go down/);
  assert.match(body, /no licence needed/);
  assert.doesNotMatch(body, /overdraft|insured|reputation|backer|pitch/i, 'the management that was cut');
  assert.match(body, /Interviews/);
  assert.doesNotMatch(body, /[Ss]anction/);
  assert.match(html, /calendar\.google\.com\/calendar\/r\?cid=webcal%3A%2F%2Facrdaily\.com%2Fcareer%2Fcal\.ics/);
  assert.match(html, /outlook\.live\.com\/calendar\/0\/addfromweb/);
  assert.match(body, /The auction house/);
  for (const h of ['The dealer', 'Packs', 'The auction house']) assert.match(body, new RegExp(`<h[23]>${h}</h[23]>`));
  for (const x of ['Bronze', 'Silver', 'Gold', '€25,000', '75 %']) assert.ok(body.includes(x), x);
  assert.match(body, /old ones too/);
  // (a car's price, its run, a pack's odds and cards: the dealer's and the store's to tell, in the app; the user, 21 Dec
  // 2026: "do you really need to state how much money is worth a car?")
  assert.match(body, /Peugeot 208 Rally4<br>|Peugeot 208 Rally4<\/i>/, 'the ladder names its cars');
  assert.doesNotMatch(body, /a run of \d|€20,000 · |free recovery trucks|Other cards: |Prize money €15,000 a rally/);
  assert.match(body, /one less a place, to 1 for P30/, 'the points after P10 in words');
  assert.doesNotMatch(body, /credits/i, 'euros, never credits');
  assert.doesNotMatch(html, /csub/);                       // (no strip under the header: its CAREER menu has both pages)
  assert.doesNotMatch(body, /CAREER opens soon/);
  const off = careerPage({}, NOW, false);
  assert.match(off.slice(off.indexOf('<main'), off.indexOf('<script', off.indexOf('<main'))), /CAREER opens soon/);
  // between rallies: the next one; before the first season: its first rally next, nothing marked as now
  assert.match(careerPage({}, CAREER.epoch + 16 * DAY, true), /Next: Rally 2 · Sweden/);
  const early = careerPage({}, CAREER.epoch - 10 * DAY, false);
  assert.match(early, /Winter 2027 · Next: Rally 1 · Monte Carlo/);
});

test('the season as a calendar (the user, 1 Jan 2027): a month at a time, every rally and side event on its days, the same for everybody', () => {
  const html = careerPage({}, NOW, true), cal = JSON.parse(html.match(/var CAL=(\{.*\}),CSEL=null/)[1]), s = seasonAt(NOW);
  assert.deepEqual(cal.months, [0, 1, 2].map((m) => Date.UTC(2027, m, 1)), 'January, February, March: a button each');
  const rallies = cal.items.filter((x) => !x.side), sides = cal.items.filter((x) => x.side);
  assert.deepEqual(rallies.map((x) => x.place), ROTATIONS[0]);
  assert.deepEqual(rallies.map((x) => [x.opens, x.closes]), [1, 2, 3, 4, 5].map((n) => { const w = rallyWindow(s, n); return [w.opens, w.closes]; }));
  assert.deepEqual(rallies.map((x) => x.fin), [false, false, false, false, true]);
  assert.deepEqual(sides.map((x) => [x.kind, x.opens]), sideCalendar(s).map((x) => [x.kind, x.opens]).sort((a, b) => a[1] - b[1]));
  for (const x of cal.items) assert.ok(x.opens >= cal.months[0] && x.closes <= Date.UTC(2027, 3, 1) && x.pic, x.k);
  assert.equal(new Set(cal.items.map((x) => x.k)).size, cal.items.length);
  for (const x of sides) assert.equal(x.cars.length, 5, 'its car in each tier');
  assert.match(html, /id="scal"><\/div><div class="cdt" id="scd">/, 'the one picked beside it');
  assert.ok(html.includes("if(d===today){c0.setAttribute('aria-current','date')"), 'today marked');
});

test('the garage has the money in it, and says why a car of mine can\'t race (1 Jan 2027: "no car yet? i literally own a car here")', () => {
  const html = careerPage({}, NOW, true);
  assert.match(html, /<div class="g2 gar2"><div id="gar">.*?<div id="mymoney"><\/div><\/div>/);
  assert.ok(html.includes('C.length?F("None of your cars can race in the {0}.'));
  assert.ok(html.includes('(o.cars||[]).length?F("No car for the {0} yet",m.champName)'));
  assert.match(html, /OLD=\{money:'garage',ladder:'about\/ladder',rules:'about\/rules'\}/, 'the links of before');
  for (const k of ['ladder', 'rules', 'money']) assert.match(html.slice(html.indexOf('id="t-about"')), new RegExp(`<section class="sec" id="s-${k}">`));
});

test('the logos and the auction house\'s lots, served to anyone', async () => {
  const { env } = fakeD1();
  const res = await worker.fetch(new Request('https://acrdaily.com/career/art/sponsor-kestrel.webp'), env, { waitUntil() {} });
  assert.equal(res.status, 200);
  assert.equal(res.headers.get('Content-Type'), 'image/webp');
  assert.equal((await worker.fetch(new Request('https://acrdaily.com/career/art/nobody.webp'), env, { waitUntil() {} })).status, 404);
  for (const k of [...SPONSORS.map((x) => `sponsor-${x.key}`), ...CHAMPS.map((x) => `champ-${x.key}`)]) {
    assert.ok(CAREER_ART[k], k);
  }
});

test('/career (COMING SOON while closed) and /licences (a page of its own): served, hidden from search engines', async () => {
  const { env } = fakeD1();
  const get = (path) => worker.fetch(new Request('https://acrdaily.com' + path), env, { waitUntil() {} });
  for (const path of ['/career', '/licences']) {
    const res = await get(path);
    assert.equal(res.status, 200, path);
    assert.match(res.headers.get('X-Robots-Tag') || '', /noindex, nofollow/);
  }
  // CAREER off (CAREER_FROM empty): ROAD TO PRO coming soon, a link to LICENCES; the API is not there
  const r = await (await get('/career')).text();
  assert.match(r, /Road to Pro/);
  assert.match(r, /Coming soon/);
  assert.match(r, /href="\/licences"/);
  assert.doesNotMatch(r, /Tiers/);
  assert.equal((await get('/api/career')).status, 404);
  // LICENCES: not under CAREER (no CAREER tabs), no longer a beta; the old address goes there
  const l = await (await get('/licences')).text();
  assert.doesNotMatch(r + l, /csub/);              // (no strip of the two: the header's CAREER menu has them; the user, 22 Dec 2026)
  assert.doesNotMatch(l, /class="lhero"[\s\S]*Beta/);
  assert.doesNotMatch(r + l, /Licences<\/?[^>]*> ?\(beta\)|Licences \(beta\)/);
  const old = await get('/career/licences?lang=de');
  assert.equal(old.status, 301);
  assert.equal(old.headers.get('Location'), 'https://acrdaily.com/licences?lang=de');
  // CAREER on: the full page, linking LICENCES
  const on = await (await worker.fetch(new Request('https://acrdaily.com/career'), { ...env, CAREER_FROM: '2026-01-01' }, { waitUntil() {} })).text();
  assert.match(on, /Tiers/);
  assert.match(on, /href="\/licences"/);
});

test('the preseason on /career: the New Year Warm-Up, its badge, its days and stages, until the first season starts', () => {
  const html = careerPage({}, Date.UTC(2026, 11, 21, 20), true);
  assert.match(html, /<h2>Preseason<\/h2>/);
  assert.match(html, /\/career\/art\/champ-preseason\.webp/);
  assert.ok(CAREER_ART['champ-preseason'], 'its badge is served');
  for (const w of ['Live', 'Day 1', 'Day 2', 'Day 3', 'Service Park before the first stage: 30 min', 'Service Park before the first stage: 60 min', 'Service Park before the first stage: 90 min',
    'Vargåsvägen South', 'Sommet de Munster', 'Zeli - Elatia', 'Power Stage', 'Light snow', 'Rain', 'Peugeot 208 Rally4', 'Finish the rally', '€5,000', 'P1 €10,000 · P2 €9,900 · P3 €9,800 … P100 €100', 'P1 €2,000 · P2 €1,900 · P3 €1,800 … P20 €100', '= €17,000', '= €10,100']) {
    assert.ok(html.includes(w), w);
  }
  assert.equal(html.split('Vargåsvägen South').length - 1, 2, 'SS1 and SS3 the same road');
  assert.doesNotMatch(careerPage({}, CAREER.epoch + 3600000, true), /<h2>Preseason<\/h2>/, 'gone once Season 1 starts');
});

test('/career in tabs: each tab its panel, the preseason first while it runs; the packs in their own art', () => {
  const pre = careerPage({}, Date.UTC(2026, 11, 21, 20), true);
  const tabs = [...pre.matchAll(/class="ctab[^"]*" href="#(\w+)" data-k="\1"/g)].map((m) => m[1]);
  assert.deepEqual(tabs, ['pre', 'season', 'garage', 'sponsor', 'dealer', 'packs', 'auction', 'standings', 'about']);
  for (const k of tabs) assert.match(pre, new RegExp(`<div class="tp" id="t-${k}">`), k);
  assert.deepEqual([...careerPage({}, CAREER.epoch + 3600000, true).matchAll(/class="ctab[^"]*" href="#(\w+)"/g)].map((m) => m[1])[0], 'season', 'no preseason tab once Season 1 starts');
  for (const p of ['bronze', 'silver', 'gold']) assert.match(pre, new RegExp(`/careerart/packs/pack-${p}\\.png`), p);
  for (const g of ['common', 'rare', 'epic']) assert.match(pre, new RegExp(`/careerart/packs/card-${g}\\.png`), g);
});

test('the shops (22 Dec 2026): the dealer a grid of every model with filters, packs a tab of their own, the auction house with filters and a sort bar', () => {
  const html = careerPage({}, NOW, true);
  const panel = (k) => { const a = html.indexOf(`<div class="tp" id="t-${k}">`); return html.slice(a, html.indexOf('<div class="tp"', a + 10)); };
  const dealer = panel('dealer'), packs = panel('packs'), auction = panel('auction');
  // the dealer: every model the career sells, signed out too, each a card with its price, a watch button and compare
  const models = CARS.filter((c) => carTier(c.id) && PRICES[c.id]);
  assert.equal(models.length, 20);
  assert.equal((dealer.match(/<div class="pc" data-car="/g) || []).length, models.length);
  for (const c of models) {
    assert.ok(dealer.includes(`data-car="${c.id}"`) && dealer.includes(`href="#dealer/${c.id}"`), c.id);
    assert.ok(dealer.includes(`data-w="${c.id}"`) && dealer.includes(`data-cmp="${c.id}"`), c.id);
  }
  assert.match(dealer, /€20,000/);
  assert.match(dealer, /<aside class="flt" id="dfl">/);
  for (const h of ['Tier', 'Class', 'Make', 'Price']) assert.ok(dealer.includes(`<h5>${h}</h5>`), h);
  assert.match(dealer, /data-g="tier" value="rookie"><span>Rookie<\/span><i>\d+<\/i>/);
  assert.match(dealer, /<select id="dsort">.*Price: low to high.*Price: high to low.*Rating/s);
  assert.doesNotMatch(dealer, /pack-bronze/, 'the packs out of the dealer');
  // each car's photo with its credit under it; a car with no photo yet: a plate with its make and tier
  for (const c of models) {
    if (CAR_PHOTOS[c.id]) assert.match(dealer, new RegExp(`class="ph" href="#dealer/${c.id}"[^>]*></a><a class="cr" href="[^"]+"[^>]*>Photo: `), c.id);
    else assert.match(dealer, new RegExp(`class="plate" href="#dealer/${c.id}" aria-label="[^"]+"><span>[^<]+</span><b>[A-Z]`), c.id);
  }
  // the packs: their own tab
  for (const p of ['bronze', 'silver', 'gold']) assert.ok(packs.includes(`pack-${p}.png`), p);
  // the auction house: its filter column and sort bar (filled by the page's script from /api/career/auctions)
  assert.match(auction, /<aside class="flt" id="afl">/);
  assert.match(auction, /<select id="asort"><option value="end">Ending soonest<\/option><option value="new">Newly listed<\/option>/);
  assert.match(auction, /Most bids/);
  assert.match(auction, /id="alot" hidden/);
  assert.match(auction, /id="asold"/);
  // the script: the views by address, watching, bidding left to the app
  assert.match(html, /window\.SUBR=function/);
  assert.match(html, /\/api\/career\/watch/);
  assert.match(html, /\/api\/career\/lot\?id=/);
  assert.ok(html.includes("api('/api/career/auction/bid',{id:x.id,amount:n})"), 'bidding on the page itself');
  // the garage (1 Jan 2027: "a garage page so u can see what cars u have and what cards u have", "a button to sell them as well"): the first
  // tab, though the page opens on the season; a car raced, repaired, put up, taken back, or sold at once: only on a second press
  assert.match(html, /<div class="tp" id="t-garage"><div class="g2 gar2"><div id="gar">/);
  assert.match(html, /DEF=T\[0\]/, 'who just looks sees the season first');
  assert.match(auction, /id="asell" hidden><a class="btn small" href="#garage">/, 'the auction house leads there');
  for (const x of ["act('repair',{id:c.id,parts:[x.part]}", "act('select',{id:c.id}", "act('return',{id:c.id}", "api('/api/career/auction/list',{id:c.id,hours:+h.value,reserve:n})", "api('/api/career/auction/withdraw',{id:id})"]) assert.ok(html.includes(x), x);
  assert.match(html, /now\.onclick=function\(\)\{if\(!sure\(now,.{0,160}\)\)return;\s*go\.disabled=true;sold2\(api\('\/api\/career\/car\/sell'/s);
  for (const k of new Set(Object.values(CARDS).flat().map((c) => c.kind).filter((k) => k !== 'cash'))) assert.match(html, new RegExp(`HN=\\{[^}]*${k}:`), `a name for the ${k} card`);
  assert.doesNotMatch(html, /href="\/career#garage" data-k="garage"/, 'a tab of Road to Pro, not an entry of the menu (1 Jan 2027)');
  assert.doesNotMatch(auction, /in the app\./, 'no longer sent to the app to sell');
  assert.doesNotMatch(html, /eBay|Amazon/);
  const body = html.slice(html.indexOf('<main'), html.indexOf('<script', html.indexOf('<main')));
  assert.doesNotMatch(body, /undefined|NaN|\[object /);
});

test('/career before the first rally: everybody in the list without a place; the Warm-Up and the past podiums only in ABOUT, behind a button', () => {
  // (a driver on Discord, 27 Dec 2026: "the participants in the table are listed in alphabetical order": then no list at all; the user, 2 Jan 2027:
  // "show standings already ... like dailies": everybody, the daily ranking's best first, a dash for the place)
  const html = careerPage({}, Date.UTC(2026, 11, 27, 20), true);
  assert.ok(html.includes(`Date.now()<${CAREER.epoch}?`), 'until the first rally opens, not the career');
  for (const w of ['Nobody has points yet: the first rally opens on {0}.', 'if(!j.drove)', "x.pos?String(x.pos):'–'", 'whoBtns(j)', 'return r.me&&r.rounds']) assert.ok(html.includes(w), w);
  // (the user, 2 Jan 2027: "Is legends necessary?", "Remove connections/buttons to warm up rally ... In About there can be a button to show prior seasons")
  const at = (id) => html.indexOf(`id="${id}"`), standings = html.slice(at('t-standings'), at('t-about'));
  assert.doesNotMatch(standings, /Legends|Warm-Up|id="past"/);
  assert.match(html.slice(at('t-about')), /id="s-past"[\s\S]{0,120}id="pastb">Show past seasons<\/button><div class="legends" id="past" hidden>/);
});

test('a phone: nothing of it wider than the screen by design, my career first, 72 groups in a list and not in a row', () => {
  const html = careerPage({}, NOW, true), css = html.slice(html.indexOf('<style>.cw') >= 0 ? html.indexOf('<style>.cw') : 0, html.lastIndexOf('</style>'));
  assert.match(css, /@media\(max-width:900px\)\{\.chero\{grid-template-columns:minmax\(0,1fr\)\}\}/, 'the top never wider than its page (1fr alone was)');
  assert.match(css, /\.grps\{display:flex;flex-wrap:wrap/);
  assert.match(html, /j\.groups\.length>8\)\{var s=el\('select'\)/);
  // the money, a tier a card there: every number with its head's word
  const row = html.slice(html.indexOf('class="mt tiermoney"')), first = row.slice(row.indexOf('<tr style'), row.indexOf('</tr>', row.indexOf('<tr style')));
  assert.deepEqual([...first.matchAll(/data-l="([^"]+)"/g)].map((m) => m[1]), ['Tier', 'Prize money', 'Each finish', 'Target', 'Rival', 'Service / min', 'Truck']);
});

// (the user, 1 Jan 2027: "I WANT FULL FUNCTIONALITY": what the app's CAREER can do, the website can, but driving; clicked through in a browser as it was made)
test('a driver\'s own career on the page (src/careermine.js): every one of the app\'s calls, and what costs money or can\'t be undone only on a second press', () => {
  const html = careerPage({}, CAREER.epoch + 86400000, true), js = [...html.matchAll(/<script>([\s\S]*?)<\/script>/g)].map((m) => m[1]).join('\n');
  for (const id of ['gar', 'scal', 'scd', 'mynews', 'mypast', 'mysponsor', 'myint', 'mymoney', 'mypack']) assert.ok(html.includes(`id="${id}"`), id);
  for (const k of ['bronze', 'silver', 'gold']) assert.match(html, new RegExp(`data-pack="${k}"><div class="odds">[^<]*\\d+ %`), `${k}: its odds beside its price`);
  assert.equal([...html.matchAll(/data-buyc="(\w+)"/g)].length, CARS.filter((c) => PRICES[c.id]).length, 'every new car with its button');
  // (src/career.js careerApi's POSTs; not here: start and champ, of before; retire, which the app hasn't either; tick, the admin's)
  for (const c of ["'car/buy',{car:", "'car/borrow',{car:", "act('loan'", "act('repair'", "act('select'", "act('return'", "car/sell',{id:", "auction/list',{id:", "auction/withdraw',{id:", "auction/bid',{id:", "'sign',{key:", "'pack',{pack:", "'press',{id:", "career/watch',{car:"]) assert.ok(js.includes(c), c);
  for (const c of ["career('car/buy'", "career('sign'", "career('pack'"]) { const at = js.indexOf(c); assert.ok(at > 0 && js.lastIndexOf('sure(b,', at) > at - 260, `${c}: asked first`); }
  assert.doesNotMatch(html, /Buy in the app/);
  for (const m of html.matchAll(/<script>([\s\S]*?)<\/script>/g)) assert.doesNotThrow(() => new Function(m[1]));
});
