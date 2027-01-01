// The daily results of chosen teams on Discord (src/discordteams.js): /results, /results-channel, the channel's daily post; then the whole worker.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import worker from '../src/index.js';
import { fakeD1, sid } from './faked1.mjs';
import { teamsMessage } from '../src/discord.js';
import { rsvpApi, syncCommands } from '../src/discordrsvp.js';
import { TEAM_COMMANDS, TEAM_TABLES, TEAMS_MAX, addBotUrl, handleTeamCommand, postTeamResults, tagsIn, teamStore } from '../src/discordteams.js';

const NOW = Date.UTC(2027, 0, 2, 12, 0), GUILD = '1556808894205141145', ANN = '100000000000000001', CH = '200000000000000001';
const days = { today: '2027-01-02', yesterday: '2027-01-01' };
const ALL_MAY = String((1n << 10n) | (1n << 11n) | (1n << 14n));
const drv = (rank, name, tag, extra = {}) => ({ status: 'finished', rank, name, country: 'fi', totalMs: 300000 + rank * 1000, clockMs: 300000 + rank * 1000,
  gapMs: (rank - 1) * 1000, ...(tag ? { look: { tag: { text: tag, color: '#fff' } } } : {}), ...extra });
const head = (slot) => ({ slot, menuName: `Stage ${slot}`, car: 'Hyundai i20 N Rally2' });
const STAGES = [
  { slot: 1, head: head(1), board: [drv(1, 'Solo'), drv(2, 'Ann', 'EXR'), drv(3, 'Ben', 'GFX'), drv(4, 'Cal', 'Vbr'),
    { status: 'dnf', rank: null, name: 'Dan', look: { tag: { text: 'VBR' } } }, { status: 'dnf', rank: null, name: 'Eve' }] },
  { slot: 2, head: head(2), board: [drv(1, 'Solo')] }];

function withTeams() {
  const f = fakeD1({});
  for (const [id, tag] of [['aaaaaaa1', 'EXR'], ['aaaaaaa2', 'VBR'], ['aaaaaaa3', 'GFX'], ['aaaaaaa4', 'Mix']]) {
    f.db.prepare('INSERT INTO teams (id, name, tag, tag_key, color, captain, code, created) VALUES (?, ?, ?, ?, ?, ?, ?, 0)')
      .run(id, tag + ' team', tag, tag.toUpperCase(), '#fff', sid(1), 'code' + id);
  }
  return f;
}
const call = (name, options = {}, extra = {}) => ({ type: 2, application_id: '400', token: 'tok', guild_id: GUILD, channel_id: CH, app_permissions: ALL_MAY,
  member: { user: { id: ANN } }, data: { name, options: Object.entries(options).map(([k, value]) => ({ name: k, value })) }, ...extra });
/** A command run to its end -> {response, asked: [[day, teams]], edited} */
async function run(f, it, over = {}) {
  const asked = [], out = { asked, edited: null };
  const r = await handleTeamCommand(it, { store: teamStore(f.env), now: NOW, days, settled: days.yesterday,
    results: async (day, teams) => { asked.push([day, teams && teams.map((t) => t.tag)]); return { content: 'sheets' }; },
    edit: async (app, tok, msg) => { out.edited = [app, tok, msg]; return { ok: true, status: 200 }; }, ...over });
  if (r && r.after) out.after = await r.after();
  return { ...out, response: r && r.response };
}

test('the sheets of two teams: their drivers alone, with the places and gaps of the whole field', () => {
  const { message, drivers } = teamsMessage({ date: '2027-01-01', stages: STAGES, site: 'https://s', teams: [{ tag: 'EXR' }, { tag: 'VBR' }], final: true });
  assert.equal(drivers, 3);
  assert.equal(message.content, '**Fri 01 Jan · results · EXR, VBR**');
  assert.deepEqual(message.embeds[0].description.split('\n'), ['*Hyundai i20 N Rally2*', '` 2` 🇫🇮 **[EXR] Ann**  `5:02.000`  +1.000',
    '` 4` 🇫🇮 **[Vbr] Cal**  `5:04.000`  +3.000', '*1 DNF*']);
  assert.match(message.embeds[0].title, /^SS1 · Stage 1 · final$/);
  assert.equal(message.embeds[0].url, 'https://s/stage/2027-01-01/1');
  assert.match(message.embeds[1].description, /No driver of these teams\./);
  const all = teamsMessage({ date: '2027-01-02', stages: STAGES, site: '' });
  assert.equal(all.message.content, '**Sat 02 Jan · results so far**');
  assert.match(all.message.embeds[0].description, /Solo[\s\S]*Ann[\s\S]*Ben/);
});

test('a large team stays within Discord\'s 6000 characters', () => {
  const board = Array.from({ length: 60 }, (_, i) => drv(i + 1, 'N'.repeat(32), 'EXR', { country: 'gb-eng', clockMs: 1000 }));
  const { message } = teamsMessage({ date: '2027-01-01', stages: [{ slot: 1, head: head(1), board }, { slot: 2, head: head(2), board }], site: 'https://s', teams: [{ tag: 'EXR' }] });
  const size = message.embeds.reduce((n, e) => n + e.title.length + e.description.length + e.footer.text.length, 0);
  assert.ok(size <= 6000 && size > 3500, String(size));
  assert.match(message.embeds[0].description, /\*\d+ more\*$/);
});

test('what people type: tags with commas, brackets, in a sentence', () => {
  assert.deepEqual(tagsIn('EXR, vbr exr'), ['EXR', 'VBR']);
  assert.deepEqual(tagsIn('[EXR] [VBR]'), ['EXR', 'VBR']);
  assert.deepEqual(tagsIn(' , '), []);
});

test('/results: the teams named, kept for the next time, the day asked for', async () => {
  const f = withTeams();
  assert.deepEqual((await run(f, call('results'))).asked, [['2027-01-02', null]]);      // nobody named yet: every driver
  const a = await run(f, call('results', { teams: 'only exr and VBR', day: 'yesterday' }));
  assert.deepEqual(a.response, { type: 5, data: {} });                                 // at once; the sheets follow
  assert.deepEqual(a.asked, [['2027-01-01', ['EXR', 'VBR']]]);
  assert.deepEqual(a.edited, ['400', 'tok', { content: 'sheets', allowed_mentions: { parse: [] } }]);
  assert.deepEqual((await run(f, call('results'))).asked, [['2027-01-02', ['EXR', 'VBR']]]);
  f.db.exec("UPDATE teams SET tag = 'VBX', tag_key = 'VBX' WHERE id = 'aaaaaaa2'; DELETE FROM teams WHERE id = 'aaaaaaa1'");
  assert.deepEqual((await run(f, call('results'))).asked, [['2027-01-02', ['VBX']]]);  // a new tag is followed, a team that is gone left out
  assert.deepEqual((await run(f, call('results', { teams: 'mix', private: true }))).response, { type: 5, data: { flags: 64 } });
});

test('/results: a tag nobody has is named, and nothing is kept', async () => {
  const f = withTeams();
  const r = await run(f, call('results', { teams: 'EXR QQQ <@1>' }));
  assert.equal(r.response.data.flags, 64);
  assert.match(r.response.data.content, /No team has the tag `QQQ`, `1`/);
  assert.match((await run(f, call('results', { teams: '--' }))).response.data.content, /at least one team/);
  assert.match((await run(f, call('results', { teams: 'and only' }))).response.data.content, /No team has the tag/);
  assert.equal(f.db.prepare('SELECT COUNT(*) AS n FROM discord_teams').get().n, 0);
  for (let i = 0; i <= TEAMS_MAX; i++) f.db.prepare("INSERT INTO teams (id, name, tag, tag_key, color, captain, code, created) VALUES (?, 'x', ?, ?, '', '', ?, 0)").run('b' + i, 'B' + i + 'B', 'B' + i + 'B', 'c' + i);
  const many = Array.from({ length: TEAMS_MAX + 1 }, (_, i) => `B${i}B`).join(' ');
  assert.match((await run(f, call('results', { teams: many }))).response.data.content, /10 teams at most/);
});

test('a tag that looks the same, its colour codes, a team\'s whole name (0BAD\'s captain typed OBAD, 2 Jan 2027)', async () => {
  const f = withTeams(), add = (id, tag, name) => f.db.prepare("INSERT INTO teams (id, name, tag, tag_key, color, captain, code, created) VALUES (?, ?, ?, ?, '', '', ?, 0)").run(id, name, tag, tag, 'x' + id);
  add('zero', '0BAD', '0BIAD Racing Team');
  const got = async (teams) => { const r = await run(f, call('results', { teams })); return r.asked[0] ? r.asked[0][1] : r.response.data.content; };
  for (const typed of ['OBAD', '0bad', '$f0$51BB$f00AD', '$f0$51BB$f00IAD $f31Racing $f99Team', '0biad racing team']) assert.deepEqual(await got(typed), ['0BAD'], typed);
  assert.deepEqual(await got('EXR, 0BIAD Racing Team, VBR'), ['EXR', '0BAD', 'VBR']);
  assert.deepEqual(await got('EXR team'), ['EXR']);
  add('oh', 'OBAD', 'Oh Bad');                                                    // (one with the letter now: each by its own)
  assert.deepEqual([await got('OBAD'), await got('0BAD')], [['OBAD'], ['0BAD']]);
  add('i1', 'AI1', 'One'); add('l1', 'AL1', 'Two');
  assert.match(await got('A11'), /No team has the tag `A11`/, 'two look the same: not guessed');
});

test('a busy database: said, not silence', async () => {
  const f = withTeams(), bad = { ...teamStore(f.env), byTags: async () => { throw new Error('D1 DB is overloaded'); } };
  assert.match((await run(f, call('results', { teams: 'EXR' }), { store: bad })).response.data.content, /busy/);
  const late = await run(f, call('results', { teams: 'EXR' }), { results: async () => { throw new Error('D1 DB is overloaded'); } });
  assert.match(late.edited[2].content, /could not be loaded/);
});

test('/results-channel: set up, asked about, ended; the permissions it lacks are named', async () => {
  const f = withTeams(), row = () => f.db.prepare("SELECT * FROM discord_teams WHERE scope = 'channel'").get();
  const no = await run(f, call('results-channel', { teams: 'EXR' }, { app_permissions: String(1n << 10n) }));
  assert.match(no.response.data.content, /Send Messages, Embed Links\./);
  assert.equal(row(), undefined);
  const yes = await run(f, call('results-channel', { teams: 'EXR VBR' }));
  assert.match(yes.response.data.content, /\*\*EXR\*\*, \*\*VBR\*\* will be posted/);
  assert.deepEqual([row().id, row().guild_id, row().teams, row().posted, row().created_by], [CH, GUILD, '["aaaaaaa1","aaaaaaa2"]', '2027-01-01', ANN]);
  assert.match((await run(f, call('results-channel'))).response.data.content, /receives the daily results of \*\*EXR\*\*, \*\*VBR\*\*/);
  assert.match((await run(f, call('results-channel', { stop: true }))).response.data.content, /no longer/);
  assert.equal(row(), undefined);
  assert.match((await run(f, call('results-channel'))).response.data.content, /receives no daily results/);
  assert.equal(await handleTeamCommand({ type: 2, data: { name: 'event' } }, {}), null);       // another one's
  assert.match((await run(f, call('results', {}, { guild_id: undefined }))).response.data.content, /in a channel of a server/);
});

test('the channels\' post: once a day, tried again when Discord is down, a channel that is gone forgotten', async () => {
  const f = withTeams(), store = teamStore(f.env), posts = [];
  const teams = { exr: [{ id: 'aaaaaaa1' }], gone: [{ id: 'aaaaaaa2' }], mix: [{ id: 'aaaaaaa4' }] };
  const add = (id, t, now) => store.keep({ scope: 'channel', id, guild: GUILD, teams: t, posted: '2026-12-31', by: ANN, now });
  await add('1', teams.exr, 1); await add('2', teams.gone, 2); await add('3', teams.mix, 3); await add('4', teams.exr, 4); await add('5', teams.exr, 5);
  const answers = { 2: { ok: false, status: 404, data: { code: 10003, message: 'Unknown Channel' } }, 4: { ok: false, status: 500, data: null },
    5: { ok: false, status: 403, data: { code: 50001, message: 'Missing Access' } } };
  const api = { post: async (ch, msg) => { posts.push([ch, msg]); return answers[ch] || { ok: true, status: 200, data: { id: '9' } }; } };
  let read = 0;
  const go = (day = '2027-01-01') => postTeamResults({ api, store, day, now: NOW, site: 'https://s', stages: async () => { read++; return STAGES; } });
  assert.deepEqual(await go(), { 1: 'posted', 2: 'the channel is gone: forgotten', 3: 'nobody drove', 4: 'error: Discord answered 500',
    5: 'error: Discord answered 403 (50001: Missing Access)' });
  assert.match(posts[0][1].content, /results · EXR/);
  assert.deepEqual(posts[0][1].allowed_mentions, { parse: [] });
  assert.equal(read, 1);
  delete answers[4];
  assert.deepEqual(await go(), { 4: 'posted' });
  assert.deepEqual(await go(), {});
  assert.equal(read, 2);                                             // (nobody waits: the boards aren't read)
  assert.deepEqual(Object.keys(await go('2027-01-02')), ['1', '3', '4', '5']);
});

test('the commands fit Discord, are registered in every server, and the table is the migration\'s', async () => {
  for (const c of TEAM_COMMANDS) {
    assert.match(c.name, /^[-a-z]{1,32}$/);
    assert.match(c.options[0].description, /^Up to 10 team tags/);
    for (const d of [c, ...c.options]) assert.ok(d.description.length <= 100, d.description);
  }
  const calls = [], kept = new Map();
  const api = rsvpApi('x'.repeat(30), GUILD, async (url, init) => { calls.push([init.method, url.replace(/.*v10/, ''), init.body && JSON.parse(init.body)]);
    return { ok: true, status: 200, json: async () => ({ id: '400', verify_key: 'ab' }) }; });
  const opts = { api, hashOf: async (s) => s, global: TEAM_COMMANDS, store: { get: async (k) => kept.get(k), set: async (k, id, hash) => kept.set(k, { id, hash }) } };
  assert.equal(await syncCommands(opts), 'registered');
  assert.deepEqual(calls.at(-1)[1], '/applications/400/commands');
  assert.deepEqual(calls.at(-1)[2].map((c) => c.name), ['results', 'results-channel']);
  assert.equal(await syncCommands(opts), 'unchanged');
  const cols = (sql) => { const { db } = fakeD1(); db.exec('DROP TABLE discord_teams'); db.exec(sql); return db.prepare("SELECT name, type, \"notnull\", dflt_value, pk FROM pragma_table_info('discord_teams')").all(); };
  const want = fakeD1().db.prepare("SELECT name, type, \"notnull\", dflt_value, pk FROM pragma_table_info('discord_teams')").all();
  assert.deepEqual(cols(TEAM_TABLES[0]), want);
  assert.deepEqual(cols(readFileSync(new URL('../migrations/0133_discord_teams.sql', import.meta.url), 'utf8')), want);
  assert.equal(addBotUrl('1234567890123456789'), 'https://discord.com/oauth2/authorize?client_id=1234567890123456789&scope=bot+applications.commands&permissions=19456');
  assert.equal(addBotUrl(null), null);
});

test('the worker: a signed /results gets the real sheets of a team; /discord/bot', async () => {
  const f = withTeams(), { env, db } = f;
  const k = await crypto.subtle.generateKey({ name: 'Ed25519' }, true, ['sign', 'verify']);
  const pub = Buffer.from(await crypto.subtle.exportKey('raw', k.publicKey)).toString('hex');
  db.prepare("INSERT INTO discord (key, message_id, hash, date, updated) VALUES ('app', '1234567890123456789', ?, '', 0)").run(pub);
  env.DISCORD_BOT_TOKEN = 'x'.repeat(30); env.DISCORD_GUILD_ID = GUILD; env.SITE_URL = 'https://acrdaily.com';
  const now = Date.now();
  const yday = new Date(now - 86400000).toISOString().slice(0, 10);
  for (const slot of [1, 2]) db.prepare("INSERT INTO schedule (date, slot, track, car, weather, time) VALUES (?, ?, 'X', 'Car', 'clear', 'noon')").run(yday, slot);
  const at = Date.parse(yday + 'T12:00:00Z');
  [['Ann', 1, 'aaaaaaa1', 200000], ['Ben', 2, null, 190000]].forEach(([name, i, team, ms]) => {
    db.prepare('INSERT INTO players (steam_id, name, created) VALUES (?, ?, 0)').run(sid(i), name);
    if (team) db.prepare('INSERT INTO team_members (steam_id, team_id, joined) VALUES (?, ?, 0)').run(sid(i), team);
    db.prepare("INSERT INTO runs (steam_id, track, car, date, slot, status, total_ms, clock_ms, resets, created, started_at) VALUES (?, 'X', 'Car', ?, 1, 'finished', ?, ?, 0, ?, ?)")
      .run(sid(i), yday, ms, ms, at + ms, at);
  });
  const sent = [], real = globalThis.fetch, waits = [];
  globalThis.fetch = async (url, init) => { sent.push([String(url), init && init.body && JSON.parse(init.body)]); return new Response('{"id":"1"}', { status: 200 }); };
  try {
    const body = JSON.stringify(call('results', { teams: 'EXR', day: 'yesterday' })), ts = String(Math.floor(now / 1000));
    const sig = Buffer.from(await crypto.subtle.sign({ name: 'Ed25519' }, k.privateKey, new TextEncoder().encode(ts + body))).toString('hex');
    const r = await worker.fetch(new Request('https://acrdaily.com/discord/interactions', { method: 'POST', body,
      headers: { 'X-Signature-Timestamp': ts, 'X-Signature-Ed25519': sig } }), env, { waitUntil: (p) => waits.push(p) });
    assert.deepEqual(await r.json(), { type: 5, data: {} });
    await Promise.all(waits);
    const [url, msg] = sent.find(([u]) => u.includes('/webhooks/'));
    assert.match(url, /\/webhooks\/400\/tok\/messages\/@original$/);
    assert.match(msg.embeds[0].description, /` 2` \*\*\[EXR\] Ann\*\* {2}`3:20\.000` {2}\+10\.000/);
    assert.doesNotMatch(JSON.stringify(msg), /Ben/);
  } finally { globalThis.fetch = real; }
  const add = await worker.fetch(new Request('https://acrdaily.com/discord/bot'), env, { waitUntil() {} });
  assert.match(add.headers.get('location'), /client_id=1234567890123456789/);
});
