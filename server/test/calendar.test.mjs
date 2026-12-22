// MY CALENDAR (src/calendar.js): every event a driver is in, as a feed calendar apps subscribe to (/cal/<token>.ics),
// and the profile's list and links (/api/me/calendar). On a real SQLite (schema.sql, node:sqlite) through a stand-in for D1.
// node --test test/calendar.test.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import { CAL, calendarApi, calendarEvents, calendarLinks, icsOf, newToken } from '../src/calendar.js';
import { zoneOf } from '../src/ics.js';
import { LIVE } from '../src/liverallies.js';
import { fakeD1, sid } from './faked1.mjs';

const NOW = Date.UTC(2026, 11, 14, 18, 0);
const H = 3600000, D = 24 * H;
const ME = sid(1), YOU = sid(2), THEM = sid(3);
const SITE = 'https://acrdaily.com';
const STAGES = JSON.stringify([{ track: 'AlsaceS2MunsterShort1Reverse', day: 1, service: true, weather: 'Clear', time: '09:00' }]);
const json = (data, status = 200) => new Response(JSON.stringify(data), { status, headers: { 'Content-Type': 'application/json' } });
const err = (msg, status = 400) => json({ error: msg }, status);

function world() {
  const { env, db, count } = fakeD1();
  for (const [s, n] of [[ME, 'Me'], [YOU, 'You'], [THEM, 'Them']]) db.prepare('INSERT INTO players (steam_id, name, created) VALUES (?, ?, 0)').run(s, n);
  const league = (id, kind, name = id) => db.prepare(`INSERT INTO leagues (id, name, owner, public, code, created, kind) VALUES (?, ?, ?, 1, ?, 0, ?)`)
    .run(id, name, THEM, 'C' + id, kind);
  const member = (id, s = ME) => db.prepare("INSERT INTO league_members (league_id, steam_id, joined, role) VALUES (?, ?, 0, 'member')").run(id, s);
  const event = (lid, name, opens, closes, extra = {}) => db.prepare(`INSERT INTO league_events (league_id, name, rally, car, car_class, rules, stages,
    opens, closes, created, only_ids) VALUES (?, ?, 'Alsace', ?, ?, ?, ?, ?, ?, 0, ?)`).run(lid, name, extra.car ?? 'Peugeot 208 Rally4',
    extra.cls ?? null, extra.rules || '{}', STAGES, opens, closes, extra.only ? JSON.stringify(extra.only) : null).lastInsertRowid;
  return { env, db, count, league, member, event };
}

test('my championships\' and rallies\' events, my 1V1s and cup matches (with whom), never a match of others or a league I am banned from', async () => {
  const w = world();
  w.league('champ001', 'league', 'Club Championship'); w.member('champ001');
  const r1 = w.event('champ001', 'Rally Alsace', NOW + 2 * D, NOW + 9 * D);
  w.event('champ001', 'Last season', NOW - 40 * D, NOW - 33 * D);               // (over long ago: not in it)
  w.league('rally001', 'event', 'Sunday Sprint'); w.member('rally001');
  w.event('rally001', 'Sunday Sprint', NOW - H, NOW + 5 * H);
  w.league('h2hhold1', 'h2h'); w.member('h2hhold1'); w.member('h2hhold1', YOU);
  w.event('h2hhold1', 'Gravel duel', NOW + D, NOW + 3 * D, { only: [ME, YOU] });
  w.league('cup00001', 'cup', 'Winter Cup');
  w.event('cup00001', 'Winter Cup · Semi-final', NOW + D, NOW + 2 * D, { only: [YOU, THEM] });   // (not mine)
  w.event('cup00001', 'Winter Cup · Final', NOW + 3 * D, NOW + 4 * D, { only: [THEM, ME] });
  w.league('banned01', 'league'); w.member('banned01');
  w.db.prepare("INSERT INTO league_bans (league_id, steam_id, by, created) VALUES ('banned01', ?, ?, 0)").run(ME, THEM);
  w.event('banned01', 'Not for me', NOW + D, NOW + 2 * D);
  w.league('other001', 'league');                                              // (not a member, but started it)
  const started = w.event('other001', 'Open round', NOW - D, NOW + D);
  w.db.prepare(`INSERT INTO league_entries (event_id, steam_id, car, status, done, total_ms, started, updated)
    VALUES (?, ?, 'Peugeot 208 Rally4', 'finished', 1, 61000, 0, 0)`).run(started, ME);

  const evs = await calendarEvents(w.env, ME, NOW, SITE);
  assert.deepEqual(evs.map((e) => [e.kind, e.title]), [
    ['league', 'Open round · other001'],
    ['event', 'Sunday Sprint'],
    ['h2h', 'Gravel duel · vs You'],
    ['league', 'Rally Alsace · Club Championship'],
    ['cup', 'Winter Cup · Final · vs Them'],
  ]);
  const r = evs.find((e) => e.uid === `ev-${r1}`);
  assert.equal(r.start, NOW + 2 * D);
  assert.equal(r.end, NOW + 9 * D);
  assert.equal(r.url, `${SITE}/e/${r1}`);
  assert.equal(r.where, 'Alsace');
  assert.equal(evs[0].mine, 'finished');
  assert.ok(w.count.queries <= 3, `${w.count.queries} queries`);
});

test('my cup rounds still to come: from the cup\'s start and its round length, named as the cup names them; none once I am out', async () => {
  const w = world();
  const cup = (id, status, round, starts) => w.db.prepare(`INSERT INTO cups (id, name, owner, size, fee, split, spec, starts, round_hours, status, round, created)
    VALUES (?, ?, ?, 16, 0, '[100]', '{}', ?, 48, ?, ?, 0)`).run(id, id === 'opencup1' ? 'Open Cup' : 'Running Cup', THEM, starts, status, round);
  const enter = (id, s) => w.db.prepare('INSERT INTO cup_entries (cup_id, steam_id, fee, joined) VALUES (?, ?, 0, 0)').run(id, s);
  cup('opencup1', 'open', 0, NOW + 2 * D);
  for (let i = 1; i <= 5; i++) enter('opencup1', sid(i));                      // 5 in: a bracket of 8, three rounds
  let evs = await calendarEvents(w.env, ME, NOW, SITE);
  assert.deepEqual(evs.map((e) => [e.title, (e.start - NOW) / D, (e.end - NOW) / D]), [
    ['Open Cup · Quarter-final', 2, 4], ['Open Cup · Semi-final', 4, 6], ['Open Cup · Final', 6, 8]]);
  assert.equal(evs[0].kind, 'cupround');
  assert.equal(evs[0].url, `${SITE}/cup/opencup1`);
  assert.match(evs[0].about, /round 1 opens/);
  assert.match(evs[1].about, /If you go through/);

  // running, round 1 being driven (4 matches: a bracket of 8): rounds 2 and 3 to come, while I'm in...
  cup('runcup01', 'running', 1, NOW - D);
  for (let i = 1; i <= 8; i++) enter('runcup01', sid(i));
  for (let k = 0; k < 4; k++) w.db.prepare('INSERT INTO cup_matches (cup_id, round, slot, a, b) VALUES (?, 1, ?, ?, ?)').run('runcup01', k, sid(2 * k + 1), sid(2 * k + 2));
  evs = await calendarEvents(w.env, ME, NOW, SITE);
  assert.deepEqual(evs.filter((e) => e.uid.startsWith('cup-runcup01')).map((e) => [e.title, (e.start - NOW) / D]),
    [['Running Cup · Semi-final', 1], ['Running Cup · Final', 3]]);
  // ...and none once I lost
  w.db.prepare("UPDATE cup_matches SET winner = ? WHERE cup_id = 'runcup01' AND slot = 0").run(YOU);
  evs = await calendarEvents(w.env, ME, NOW, SITE);
  assert.equal(evs.filter((e) => e.uid.startsWith('cup-runcup01')).length, 0);
});

test('a team cup I am on the roster of: its rounds, while my team is in', async () => {
  const w = world();
  w.db.prepare(`INSERT INTO team_cups (id, name, owner, size, spec, roster_min, roster_max, starts, round_hours, status, round, created)
    VALUES ('tcup0001', 'Team Cup', ?, 8, '{}', 2, 4, ?, 24, 'open', 0, 0)`).run(THEM, NOW + D);
  for (const t of ['teamaaaa', 'teambbbb', 'teamcccc']) w.db.prepare("INSERT INTO team_cup_entries (cup_id, team_id, by, joined) VALUES ('tcup0001', ?, ?, 0)").run(t, THEM);
  w.db.prepare("INSERT INTO team_cup_roster (cup_id, team_id, steam_id, joined) VALUES ('tcup0001', 'teamaaaa', ?, 0)").run(ME);
  const evs = await calendarEvents(w.env, ME, NOW, SITE);
  assert.deepEqual(evs.map((e) => [e.kind, e.title, e.url]), [
    ['tcupround', 'Team Cup · Semi-final', `${SITE}/tcup/tcup0001`], ['tcupround', 'Team Cup · Final', `${SITE}/tcup/tcup0001`]]);
  assert.match(evs[1].about, /your team goes through/);
});

test('the live rallies I registered for, from their hour to their close; once made, the session is its event (one UID)', async () => {
  const w = world();
  const at = NOW + 5 * H;
  w.db.prepare("INSERT INTO live_signups (series, starts, steam_id, car, at) VALUES ('rally2', ?, ?, 'Skoda Fabia RS Rally2', 0)").run(at, ME);
  w.db.prepare(`INSERT INTO custom_events (id, owner, name, spec, starts, signup_from, open_ms, first_ms, turn_ms, gap_ms, break_ms,
    max_drivers, public, code, created, updated, cancelled) VALUES (?, ?, ?, '{"stages":[]}', ?, 0, ?, 0, 20000, 0, 0, 30, 1, ?, 0, 0, ?)`)
    .run(7, THEM, 'Friday Night Lights', NOW + D, 2 * H, 'CODE7', 0);
  w.db.prepare(`INSERT INTO custom_events (id, owner, name, spec, starts, signup_from, open_ms, first_ms, turn_ms, gap_ms, break_ms,
    max_drivers, public, code, created, updated, cancelled) VALUES (?, ?, ?, '{"stages":[]}', ?, 0, ?, 0, 20000, 0, 0, 30, 1, ?, 0, 0, ?)`)
    .run(8, THEM, 'Called off', NOW + 2 * D, 2 * H, 'CODE8', 1);
  w.db.prepare("INSERT INTO live_signups (series, starts, steam_id, car, at, role) VALUES ('cu7', ?, ?, 'Peugeot 208 Rally4', 0, 'codriver')").run(NOW + D, ME);
  w.db.prepare("INSERT INTO live_signups (series, starts, steam_id, car, at) VALUES ('cu8', ?, ?, 'Peugeot 208 Rally4', 0)").run(NOW + 2 * D, ME);
  let evs = await calendarEvents(w.env, ME, NOW, SITE);
  assert.deepEqual(evs.map((e) => [e.uid, e.kind, e.title, e.end - e.start, e.url]), [
    [`live-rally2-${at}`, 'live', 'Rally2 · live rally', LIVE.openMs, `${SITE}/ranked`],
    [`live-cu7-${NOW + D}`, 'custom', 'Friday Night Lights (co-driver)', 2 * H, `${SITE}/c/7`]]);
  // the session's rally made (its holder's event, only its drivers): the same UID, now the event's page
  w.league('liverly2', 'live', 'Rally2');
  const id = w.event('liverly2', 'Rally2 · 23:00', at, at + LIVE.openMs, { only: [ME, YOU] });
  evs = await calendarEvents(w.env, ME, NOW, SITE);
  const live = evs.filter((e) => e.uid === `live-rally2-${at}`);
  assert.equal(live.length, 1);
  assert.equal(live[0].url, `${SITE}/e/${id}`);
  assert.equal(live[0].kind, 'live');
});

test('the feed: valid iCalendar, lines folded at 75 octets, a reminder a day before a long one closes, 30 min before a live one', () => {
  const evs = [{ uid: 'ev-1', kind: 'league', title: 'Rallye de Fréjus, Grand Final; Season 3 · Ç'.repeat(3), start: NOW + D, end: NOW + 8 * D,
    url: `${SITE}/e/1`, where: 'Alsace', car: 'Peugeot 208 Rally4', mine: null, alarm: 'close' },
  { uid: 'live-rally2-1', kind: 'live', title: 'Rally2 · live rally', start: NOW + H, end: NOW + 2 * H, url: `${SITE}/ranked`, where: '', car: '', alarm: 'live' }];
  const text = icsOf(evs, 'ACR Daily · Me', NOW);
  assert.ok(text.startsWith('BEGIN:VCALENDAR\r\nVERSION:2.0\r\n'));
  assert.ok(text.endsWith('END:VCALENDAR\r\n'));
  for (const line of text.split('\r\n')) assert.ok(new TextEncoder().encode(line).length <= 75, line);
  const unfolded = text.replace(/\r\n /g, '');
  assert.match(unfolded, /SUMMARY:Rallye de Fréjus\\, Grand Final\\; Season 3/);
  // (issue #170: open for a week, an all-day event on its first and last days; DTEND the day after)
  assert.match(unfolded, /DTSTART;VALUE=DATE:20261215\r\nDTEND;VALUE=DATE:20261223/);
  assert.match(unfolded, /TRIGGER;VALUE=DATE-TIME:20261221T180000Z/);
  assert.doesNotMatch(unfolded, /RELATED=END/);
  assert.match(unfolded, /DTSTART:20261214T190000Z\r\nDTEND:20261214T200000Z/);
  assert.match(unfolded, /TRIGGER:-PT30M/);
  assert.match(unfolded, /UID:live-rally2-1@acrdaily.com/);
  assert.match(unfolded, /DESCRIPTION:Championship round\\nLocation: Alsace\\nCar: Peugeot 208 Rally4\\nOpens: Tue\\, 15 Dec 2026\\, 18:00\\nCloses: Tue\\, 22 Dec 2026\\, 18:00\\n\(UTC\)\\nDrive it in ACR Daily/);
  assert.equal((text.match(/BEGIN:VEVENT/g) || []).length, 2);
});

test('all-day events are on the driver\'s own days (issue #170: event 605, midnight in France)', () => {
  const at = (s) => Date.parse(s);
  const one = (start, end, tz, more = {}) => icsOf([{ uid: 'ev-605', kind: 'league', title: 'R', start: at(start), end: at(end), url: 'x', where: '', car: '',
    mine: null, alarm: 'close', ...more }], 'N', NOW, tz).replace(/\r\n /g, '');
  const days = (t) => [t.match(/DTSTART;VALUE=DATE:(\d+)/)[1], t.match(/DTEND;VALUE=DATE:(\d+)/)[1]];
  const fr = one('2026-12-09T23:00Z', '2027-02-09T22:59Z', 'Europe/Paris');
  assert.deepEqual(days(fr), ['20261210', '20270210']);                       // (10 Dec to 9 Feb, the last one in)
  assert.match(fr, /Opens: Thu\\, 10 Dec 2026\\, 00:00\\nCloses: Tue\\, 9 Feb 2027\\, 23:59\\n\(Europe\/Paris time\)/);
  assert.match(fr, /TRIGGER;VALUE=DATE-TIME:20270208T225900Z/);
  assert.deepEqual(days(one('2026-12-09T23:00Z', '2027-02-09T23:00Z', 'Europe/Paris')), ['20261210', '20270210'], 'closes at midnight: not the day after too');
  assert.deepEqual(days(one('2027-03-26T23:00Z', '2027-03-28T22:00Z', 'Europe/Paris')), ['20270327', '20270329'], 'the clocks changed in it');
  // a short one keeps its hours, with an hour's notice; a live one too, however long it stays open; no reminder once its moment has gone
  const short = one('2026-12-15T18:00Z', '2026-12-16T18:00Z', 'Europe/Paris');
  assert.match(short, /DTSTART:20261215T180000Z\r\nDTEND:20261216T180000Z/);
  assert.match(short, /TRIGGER;VALUE=DATE-TIME:20261216T170000Z/);
  assert.doesNotMatch(short, /Opens:/);
  assert.match(one('2026-12-15T18:00Z', '2026-12-18T18:00Z', 'Europe/Paris', { alarm: 'live' }), /DTSTART:20261215T180000Z[\s\S]*TRIGGER:-PT30M/);
  assert.doesNotMatch(one('2026-12-01T18:00Z', new Date(NOW + H).toISOString(), 'UTC'), /VALARM/);
  assert.deepEqual([zoneOf('Asia/Tokyo', 'fr'), zoneOf(null, 'FR'), zoneOf('Not/AZone', 'pl'), zoneOf(null, null)], ['Asia/Tokyo', 'Europe/Paris', 'Europe/Warsaw', 'UTC']);
});

test('the feed uses the time zone the driver\'s browser said, else their country\'s', async () => {
  const w = world();
  w.league('champ001', 'league', 'Club Championship'); w.member('champ001');
  w.event('champ001', 'Rally Alsace', Date.parse('2026-12-15T23:00Z'), Date.parse('2026-12-20T22:59Z'));
  const ask = async (path, me = null) => { const url = new URL(SITE + path); return calendarApi(new Request(url), w.env, url.pathname, url, me, true, NOW, { json, err }); };
  const me = { steam_id: ME, name: 'Me' };
  const ics = new URL((await (await ask('/api/me/calendar', me)).json()).feed.ics).pathname;
  const first = async () => (await (await ask(ics)).text()).match(/DTSTART;VALUE=DATE:(\d+)/)[1];
  w.db.prepare('UPDATE players SET country = NULL WHERE steam_id = ?').run(ME);
  assert.equal(await first(), '20261215');
  w.db.prepare("UPDATE players SET country = 'fr' WHERE steam_id = ?").run(ME);
  assert.equal(await first(), '20261216');
  await ask('/api/me/calendar?tz=America%2FNew_York', me);
  assert.equal(await first(), '20261215');
  await ask('/api/me/calendar?tz=nonsense', me);
  assert.equal(w.db.prepare('SELECT tz FROM calendar_feeds').get().tz, 'America/New_York');
});

test('the links: Google Calendar, Outlook.com, Microsoft 365 and webcal subscribe to the same address', () => {
  const t = newToken();
  assert.match(t, /^[A-Za-z0-9_-]{32}$/);
  assert.notEqual(t, newToken());
  const l = calendarLinks(SITE, t);
  assert.equal(l.ics, `${SITE}/cal/${t}.ics`);
  assert.equal(l.webcal, `webcal://acrdaily.com/cal/${t}.ics`);
  assert.equal(l.google, `https://calendar.google.com/calendar/r?cid=webcal://acrdaily.com/cal/${t}.ics`);
  assert.ok(l.outlook.startsWith('https://outlook.live.com/calendar/0/addfromweb?url=' + encodeURIComponent(l.ics)));
  assert.ok(l.office.startsWith('https://outlook.office.com/calendar/0/addfromweb?url='));
  assert.equal(l.download, `${l.ics}?download=1`);
});

test('the API: my list and links (one feed, made once), a new link stops the old one, the feed needs no sign-in', async () => {
  const w = world();
  w.league('champ001', 'league', 'Club Championship'); w.member('champ001');
  const r1 = w.event('champ001', 'Rally Alsace', NOW + 2 * D, NOW + 9 * D);
  w.event('champ001', 'Last week', NOW - 8 * D, NOW - D);
  const ask = async (path, { me = { steam_id: ME, name: 'Me' }, method = 'GET', same = true } = {}) => {
    const url = new URL(SITE + path);
    const res = await calendarApi(new Request(url, { method }), w.env, url.pathname, url, me, same, NOW, { json, err });
    return res;
  };
  assert.equal((await ask('/api/me/calendar', { me: null })).status, 401);
  const a = await (await ask('/api/me/calendar')).json();
  // (the list: only what isn't over, each link on this site)
  assert.deepEqual(a.events.map((e) => [e.title, e.url, e.kind]), [['Rally Alsace · Club Championship', `/e/${r1}`, 'league']]);
  assert.equal(a.events[0].alarm, undefined);
  const b = await (await ask('/api/me/calendar')).json();
  assert.equal(a.feed.ics, b.feed.ics);
  assert.equal(w.db.prepare('SELECT COUNT(*) AS n FROM calendar_feeds').get().n, 1);
  const path = new URL(a.feed.ics).pathname;
  // the feed, as a calendar app fetches it: no sign-in
  let f = await ask(path, { me: null });
  assert.equal(f.status, 200);
  assert.match(f.headers.get('Content-Type'), /^text\/calendar/);
  assert.equal(f.headers.get('Content-Disposition'), null);
  const text = await f.text();
  assert.match(text.replace(/\r\n /g, ''), /X-WR-CALNAME:ACR Daily · Me/);
  assert.equal((text.match(/BEGIN:VEVENT/g) || []).length, 2);              // (the one a week ago too)
  assert.match((await ask(path + '?download=1', { me: null })).headers.get('Content-Disposition'), /attachment; filename="acr-daily.ics"/);
  // a new link: from another site refused; from mine, the old address gone
  assert.equal((await ask('/api/me/calendar/reset', { method: 'POST', same: false })).status, 403);
  assert.equal((await ask('/api/me/calendar/reset')).status, 404);
  const c = await (await ask('/api/me/calendar/reset', { method: 'POST' })).json();
  assert.notEqual(c.feed.ics, a.feed.ics);
  f = await ask(path, { me: null });
  assert.equal(f.status, 404);
  assert.match(await f.text(), /was replaced/);
  assert.equal((await ask(new URL(c.feed.ics).pathname, { me: null })).status, 200);
  assert.equal((await ask('/cal/not-a-token.ics', { me: null })).status, 404);
  assert.equal(await ask('/api/me/other'), null);
  assert.ok(CAL.listMax > 0);
});

test('the subscription keeps itself up to date: fetched again, a moved event has new times under its UID, a new one is added, a left one goes', async () => {
  const w = world();
  w.league('champ001', 'league', 'Club Championship'); w.member('champ001');
  const r1 = w.event('champ001', 'Rally Alsace', NOW + 2 * D, NOW + 9 * D);
  const url = new URL(SITE + '/api/me/calendar');
  const api = await (await calendarApi(new Request(url), w.env, url.pathname, url, { steam_id: ME, name: 'Me' }, true, NOW, { json, err })).json();
  const feed = new URL(api.feed.ics);
  const fetchFeed = async (now) => {
    const res = await calendarApi(new Request(feed), w.env, feed.pathname, feed, null, true, now, { json, err });
    assert.equal(res.status, 200);
    assert.match(res.headers.get('Cache-Control'), /max-age=\d+/);
    const text = (await res.text()).replace(/\r\n /g, '');
    assert.match(text, /REFRESH-INTERVAL;VALUE=DURATION:PT1H\r\nX-PUBLISHED-TTL:PT1H/);
    const evs = {};
    for (const m of text.matchAll(/BEGIN:VEVENT\r\n([\s\S]*?)END:VEVENT/g)) {
      evs[m[1].match(/UID:(.*)/)[1]] = { start: m[1].match(/DTSTART(?:;VALUE=DATE)?:(.*)/)[1], summary: m[1].match(/SUMMARY:(.*)/)[1] };
    }
    return evs;
  };
  const first = await fetchFeed(NOW);
  assert.deepEqual(Object.keys(first), [`ev-${r1}@acrdaily.com`]);
  assert.equal(first[`ev-${r1}@acrdaily.com`].start, '20261216');
  // the round moved a day later, a new rally entered, then I leave the championship
  w.db.prepare('UPDATE league_events SET opens = ?, closes = ? WHERE id = ?').run(NOW + 3 * D, NOW + 10 * D, r1);
  w.league('rally001', 'event', 'Sunday Sprint'); w.member('rally001');
  const r2 = w.event('rally001', 'Sunday Sprint', NOW + 5 * D, NOW + 6 * D);
  const second = await fetchFeed(NOW + H);
  assert.deepEqual(Object.keys(second).sort(), [`ev-${r1}@acrdaily.com`, `ev-${r2}@acrdaily.com`].sort());
  assert.equal(second[`ev-${r1}@acrdaily.com`].start, '20261217');
  w.db.prepare("DELETE FROM league_members WHERE league_id = 'champ001' AND steam_id = ?").run(ME);
  assert.deepEqual(Object.keys(await fetchFeed(NOW + 2 * H)), [`ev-${r2}@acrdaily.com`]);
});
