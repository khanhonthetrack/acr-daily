// The shop (credits, src/credits.js): looks a driver buys with credits and shows on the timing sheets and the live
// map: a colour (their name, and their dot on the live map), a badge by their name, a frame round their avatar on the
// live map. Bought once and kept; one of each kind worn at a time (table looks). Nothing here changes a time, and
// nothing is sold for money: credits are only ever earned (credits that could be bought would make the wager daily
// gambling).

import { N_ } from './i18n.js';
import { POOL_CARS, carByName } from './cars.js';
import { itemOfStage } from './community.js';
import { MENU_TIMES, stageParts, TIMES, WEATHER } from './conditions.js';
import { clash, takeWhenStmts } from './credits.js';
import { menuName } from './stages.js';

export const KINDS = ['color', 'badge', 'frame'];

// A daily of one's own: the free daily (SS1) of a day at least two days ahead (the user, 2026-10-13), set by a driver:
// the stage (one of the dailies' pool), the car, the weather and the time of day. A day the cron has fixed already
// (index.js SCHEDULE_AHEAD: the coming 30 days, picked from the pool) gets the driver's daily in place of its pick; a day
// another driver set stays theirs. Very dear on purpose (the user, 2026-10-12: "very very very expensive"). One driver
// per day (first come), one at a time per driver; it can be changed for free until two days before. The daily names
// its driver ("set by"); like any daily it stays secret until its day (index.js: no peeking).
export const DAILY_SET = { price: 10000, slot: 1, minDays: 2, maxDays: 60 };
const dayOf = (ms) => new Date(ms).toISOString().slice(0, 10);

/** The stages a daily can be set on: the pool's (enabled, with a route and the game's stage id). */
async function dailyTracks(env) {
  const { results } = await env.DB.prepare(`SELECT DISTINCT p.track, r.stage_id FROM pool p JOIN routes r ON r.track = p.track
    WHERE p.enabled = 1 AND r.stage_id IS NOT NULL ORDER BY p.track`).all();
  return results.filter((r) => !itemOfStage(r.stage_id)).map((r) => ({ track: r.track, rally: stageParts(r.track).rally, name: menuName(r.stage_id) || stageParts(r.track).stageName }));
}

/** A day's other daily, picked already on the stage just set: that pick goes (when `cond` holds), so the cron picks it
 *  again (index.js scheduleAhead / pickDay: never the same stage twice in a day). A daily another driver set stays. */
const otherPickStmt = (env, v, cond, binds) => env.DB.prepare(
  `DELETE FROM schedule WHERE date = ? AND slot != ? AND track = ? AND set_by IS NULL AND ${cond}`)
  .bind(v.date, DAILY_SET.slot, v.track, ...binds);

/** A daily from the shop's form: b = {date, track, car, weather, time}; tracks: dailyTracks(). -> {value} or {error}. */
export function checkDailySet(b, tracks, now) {
  const from = dayOf(now + DAILY_SET.minDays * 86400000), to = dayOf(now + DAILY_SET.maxDays * 86400000);
  const date = String((b && b.date) || '');
  if (!/^\d{4}-\d{2}-\d{2}$/.test(date) || dayOf(Date.parse(date + 'T00:00:00Z') || 0) !== date || date < from || date > to) {
    return { error: `pick a day from ${from} to ${to}` };
  }
  if (!tracks.some((t) => t.track === b.track)) return { error: 'pick a stage of the dailies' };
  const car = carByName(b.car);
  if (!car || car.held) return { error: 'pick a car' };
  if (!WEATHER[b.weather]) return { error: 'pick the weather' };
  if (!TIMES.some((t) => t.id === b.time)) return { error: 'pick the time of day' };
  return { value: { date, track: b.track, car: car.name, weather: b.weather, time: b.time } };
}

// colours readable on the dark pages (the live map's palette; ACR red stays for P1 and the active stage);
// a gradient's first colour is its dot on the live map
export const ITEMS = [
  { id: 'color:sky', kind: 'color', name: N_('Sky'), price: 250, color: '#5BA8FF' },
  { id: 'color:mint', kind: 'color', name: N_('Mint'), price: 250, color: '#4CD6C0' },
  { id: 'color:ice', kind: 'color', name: N_('Ice'), price: 250, color: '#3DD5F3' },
  { id: 'color:lime', kind: 'color', name: N_('Lime'), price: 250, color: '#7BE07B' },
  { id: 'color:amber', kind: 'color', name: N_('Amber'), price: 250, color: '#FF9F43' },
  { id: 'color:rose', kind: 'color', name: N_('Rose'), price: 250, color: '#FF7AB6' },
  { id: 'color:violet', kind: 'color', name: N_('Violet'), price: 250, color: '#B48CFF' },
  { id: 'color:gold', kind: 'color', name: N_('Gold'), price: 400, color: '#FFD60A' },
  { id: 'color:sunset', kind: 'color', name: N_('Sunset'), price: 900, color: '#FF9F43', grad: ['#FF9F43', '#FF7AB6'] },
  { id: 'color:glacier', kind: 'color', name: N_('Glacier'), price: 900, color: '#3DD5F3', grad: ['#3DD5F3', '#5BA8FF', '#B48CFF'] },
  { id: 'color:goldrush', kind: 'color', name: N_('Gold rush'), price: 1200, color: '#FFD60A', grad: ['#FFD60A', '#FF9F43'] },
  { id: 'color:aurora', kind: 'color', name: N_('Aurora'), price: 1500, color: '#7BE07B', grad: ['#7BE07B', '#3DD5F3', '#B48CFF'] },
  { id: 'badge:flag', kind: 'badge', name: N_('Chequered flag'), price: 200, badge: '🏁' },
  { id: 'badge:fire', kind: 'badge', name: N_('Fire'), price: 200, badge: '🔥' },
  { id: 'badge:bolt', kind: 'badge', name: N_('Lightning'), price: 200, badge: '⚡' },
  { id: 'badge:rocket', kind: 'badge', name: N_('Rocket'), price: 300, badge: '🚀' },
  { id: 'badge:fox', kind: 'badge', name: N_('Fox'), price: 300, badge: '🦊' },
  { id: 'badge:forest', kind: 'badge', name: N_('Forest'), price: 300, badge: '🌲' },
  { id: 'badge:snow', kind: 'badge', name: N_('Snowflake'), price: 300, badge: '❄️' },
  { id: 'badge:goat', kind: 'badge', name: N_('Goat'), price: 600, badge: '🐐' },
  { id: 'badge:crown', kind: 'badge', name: N_('Crown'), price: 800, badge: '👑' },
  // won, never sold (award: where): listed only to whoever has it; src/liverallies.js SPECIALS gives it (the user, 28
  // Nov 2026: "Every finisher gets a free santa emoji to their inventory")
  { id: 'badge:santa', kind: 'badge', name: N_('Santa'), price: 0, badge: '🎅', award: N_('Secret Santa Event') },
  // (the World Rally Series champion's, src/wrsapi.js wrsTick: given once a season is over)
  { id: 'badge:wrs-champion', kind: 'badge', name: N_('WRS Champion'), price: 0, badge: '🏆', award: N_("World Rally Series '27") },
  { id: 'frame:neon', kind: 'frame', name: N_('Neon'), price: 600, ring: '#3DD5F3', width: 3 },
  { id: 'frame:bronze', kind: 'frame', name: N_('Bronze'), price: 400, ring: '#CD7F32', width: 3 },
  { id: 'frame:silver', kind: 'frame', name: N_('Silver'), price: 700, ring: '#D7DCE3', width: 3 },
  { id: 'frame:carbon', kind: 'frame', name: N_('Carbon'), price: 900, ring: '#8A8F98', width: 3, dash: true },
  { id: 'frame:gold', kind: 'frame', name: N_('Gold'), price: 1200, ring: '#FFD60A', width: 3 },
  // Twitch subscribers' (sub: never sold, never owned: worn while the driver's linked Twitch account subscribes to the
  // channel, src/twitchsubs.js; shown to everyone in the shop, with how to get them)
  { id: 'color:twitch', kind: 'color', name: N_('Twitch'), price: 0, color: '#BF94FF', grad: ['#BF94FF', '#9146FF'], sub: true },
  { id: 'frame:twitch', kind: 'frame', name: N_('Twitch'), price: 0, ring: '#9146FF', width: 3, sub: true },
];
/** By a Twitch subscriber's name, before any badge they wear (lookOf). */
export const SUB_MARK = '💜';
const BY_ID = new Map(ITEMS.map((i) => [i.id, i]));
export const itemOf = (id) => BY_ID.get(id) || null;

/** The statement giving an award (an item never sold: its award) to these drivers for good (shop_owned, price 0),
 *  when `cond` holds; one statement however many. */
export const awardStmt = (env, item, steamIds, now, cond = '1', binds = []) => env.DB.prepare(
  `INSERT OR IGNORE INTO shop_owned (steam_id, item, price, bought) SELECT j.value, ?, 0, ? FROM json_each(?) j WHERE ${cond}`)
  .bind(item, now, JSON.stringify(steamIds), ...binds);

/** A driver's look as the pages and the app draw it, from what they wear (ids, a looks row or {color, badge,
 *  frame}) and their team (tag: {text, color}, src/drivers.js): {color, grad?, badge?, frame?: {color, width, dash?},
 *  tag?: {text, color}}, or null when there is nothing to show. */
export function lookOf(worn) {
  if (!worn) return null;
  const out = {};
  const sub = Number(worn.sub) || 0;                 // a Twitch subscriber now: its tier (1-3)
  const wearable = (it, kind) => it && it.kind === kind && (!it.sub || sub);
  const c = itemOf(worn.color), b = itemOf(worn.badge), f = itemOf(worn.frame);
  if (wearable(c, 'color')) {
    out.color = c.color;
    if (c.grad) out.grad = c.grad;
  }
  if (wearable(b, 'badge')) out.badge = b.badge;
  if (sub) {
    out.sub = sub;
    out.badge = out.badge ? `${SUB_MARK} ${out.badge}` : SUB_MARK;
  }
  if (wearable(f, 'frame')) out.frame = { color: f.ring, width: f.width, ...(f.dash ? { dash: true } : {}) };
  if (worn.tag && worn.tag.text) out.tag = { text: worn.tag.text, color: worn.tag.color, ...(worn.tag.fmt ? { fmt: worn.tag.fmt } : {}) };
  return Object.keys(out).length ? out : null;
}

/** SQL for a query's looks: LEFT JOIN this on the driver's steam_id (alias), select LOOK_COLS, then lookOfRow(row)
 *  reads them (their team's tag too: lkt). */
export const lookJoin = (sid) => `LEFT JOIN looks lk ON lk.steam_id = ${sid} LEFT JOIN team_members lkm ON lkm.steam_id = ${sid}
  LEFT JOIN teams lkt ON lkt.id = lkm.team_id LEFT JOIN twitch_links lktl ON lktl.steam_id = ${sid}
  LEFT JOIN twitch_subs lkts ON lkts.twitch_id = lktl.twitch_id`;
export const LOOK_COLS = 'lk.color AS look_color, lk.badge AS look_badge, lk.frame AS look_frame, lkt.tag AS look_tag, lkt.color AS look_tag_color, lkt.tag_fmt AS look_tag_fmt, lkts.tier AS look_sub';
export const lookOfRow = (r) => lookOf(r && { color: r.look_color, badge: r.look_badge, frame: r.look_frame, sub: r.look_sub,
  tag: r.look_tag ? { text: r.look_tag, color: r.look_tag_color, fmt: r.look_tag_fmt || null } : null });
/** A row without its look columns (what lookOfRow read). */
export const unlooked = ({ look_color, look_badge, look_frame, look_tag, look_tag_color, look_tag_fmt, look_sub, ...rest }) => rest;

/** Whether this driver's linked Twitch account subscribes now -> its tier, or 0. */
async function subOf(env, steamId) {
  const r = await env.DB.prepare(`SELECT s.tier FROM twitch_links l JOIN twitch_subs s ON s.twitch_id = l.twitch_id
    WHERE l.steam_id = ?`).bind(steamId).first();
  return r ? r.tier : 0;
}

/** What a driver wears: {color, badge, frame} (ids, null for nothing). */
async function wornBy(env, steamId) {
  const r = await env.DB.prepare('SELECT color, badge, frame FROM looks WHERE steam_id = ?').bind(steamId).first();
  return { color: (r && r.color) || null, badge: (r && r.badge) || null, frame: (r && r.frame) || null };
}

/** Wear an item (or nothing of that kind: item null). */
const wearStmt = (env, steamId, kind, item, now) => env.DB.prepare(
  `INSERT INTO looks (steam_id, ${kind}, updated) VALUES (?1, ?2, ?3)
   ON CONFLICT(steam_id) DO UPDATE SET ${kind} = ?2, updated = ?3`).bind(steamId, item, now);

/** GET /api/shop, POST /api/shop/buy {item}, POST /api/shop/wear {kind, item|null}, POST /api/shop/daily {date,
 *  track, car, weather, time} (DAILY_SET). -> a Response, or null when the
 *  path is not one of them. lookChanged(): the copies to drop when a look changes (today's timing sheets). */
export async function shopApi(req, env, path, me, sameOrigin, now, { json, err, balanceOf, lookChanged }) {
  if (!path.startsWith('/api/shop')) return null;
  const post = req.method === 'POST';
  const on = !!env.CREDITS_FROM;
  if (path === '/api/shop' && !post) {
    const owned = me ? new Set((await env.DB.prepare('SELECT item FROM shop_owned WHERE steam_id = ?').bind(me.steam_id).all())
      .results.map((r) => r.item)) : new Set();
    // a daily of one's own: what it can be, and mine (editable until two days before)
    const from = dayOf(now + DAILY_SET.minDays * 86400000);
    const mine = me ? (await env.DB.prepare('SELECT date, slot, track, car, weather, time FROM schedule WHERE set_by = ? AND date >= ? ORDER BY date')
      .bind(me.steam_id, dayOf(now)).all()).results.map((r) => ({ ...r, editable: r.date >= from })) : [];
    const sub = me ? await subOf(env, me.steam_id) : 0;
    return json({ enabled: on, signedIn: !!me, balance: me ? (await balanceOf(env, me.steam_id)).balance : null,
      worn: me ? await wornBy(env, me.steam_id) : null, twitchSub: sub,
      items: ITEMS.filter((i) => !i.award || owned.has(i.id)).map((i) => ({ ...i, owned: i.sub ? !!sub : owned.has(i.id) })),
      daily: { price: DAILY_SET.price, slot: DAILY_SET.slot, from, to: dayOf(now + DAILY_SET.maxDays * 86400000),
        tracks: await dailyTracks(env), cars: POOL_CARS.map((c) => ({ name: c.name, cls: c.cls })),
        weathers: Object.entries(WEATHER).map(([id, w]) => ({ id, label: w.label })),
        times: MENU_TIMES.map((t) => ({ id: t.id, label: `${t.label} (${t.hour})` })), mine } });
  }
  if (!post) return err('not found', 404);
  if (!on) return err('the shop is not available yet', 409);
  if (!me) return err('sign in with Steam first', 401);
  if (me.banned) return err('this account is banned', 403);
  if (!sameOrigin) return err('refused: not from this site', 403);
  const b = await req.json().catch(() => ({})) || {};
  if (path === '/api/shop/buy') {                        // buy (once) and wear it straight away
    const it = itemOf(b.item);
    if (!it) return err('no such item', 404);
    if (it.award) return err(`${it.name} is not for sale: it is won at the ${it.award}`, 409);
    if (it.sub) {                                        // Twitch subscribers': worn straight away while subscribed
      if (!await subOf(env, me.steam_id)) return err('for Twitch subscribers: link your Twitch on your driver page and subscribe to the channel', 403);
      await wearStmt(env, me.steam_id, it.kind, it.id, now).run();
      await lookChanged();
      return json({ owned: true, worn: await wornBy(env, me.steam_id), balance: (await balanceOf(env, me.steam_id)).balance });
    }
    const had = await env.DB.prepare('SELECT 1 AS x FROM shop_owned WHERE steam_id = ? AND item = ?').bind(me.steam_id, it.id).first();
    if (!had) {
      // the row and the payment together: the row only when the driver has the credits, the payment only with it
      try {
        await env.DB.batch([
          env.DB.prepare(`INSERT OR IGNORE INTO shop_owned (steam_id, item, price, bought) SELECT ?1, ?2, ?3, ?4
            WHERE (SELECT balance FROM credits WHERE steam_id = ?1) >= ?3`).bind(me.steam_id, it.id, it.price, now),
          ...takeWhenStmts(env, me.steam_id, it.price, 'shop', it.id, it.name, now,
            'EXISTS (SELECT 1 FROM shop_owned WHERE steam_id = ? AND item = ? AND bought = ?)', [me.steam_id, it.id, now]),
        ]);
      } catch (e) {
        if (!clash(e)) throw e;
      }
      const got = await env.DB.prepare('SELECT 1 AS x FROM shop_owned WHERE steam_id = ? AND item = ?').bind(me.steam_id, it.id).first();
      if (!got) return err(`${it.name} is ${it.price} credits: you have ${(await balanceOf(env, me.steam_id)).balance}`, 402);
    }
    await wearStmt(env, me.steam_id, it.kind, it.id, now).run();
    await lookChanged();
    return json({ owned: true, ...(had ? { already: true } : {}), worn: await wornBy(env, me.steam_id),
      balance: (await balanceOf(env, me.steam_id)).balance });
  }
  if (path === '/api/shop/daily') {                      // set a daily of one's own (DAILY_SET), or change mine
    const c = checkDailySet(b, await dailyTracks(env), now);
    if (c.error) return err(c.error);
    const v = c.value, slot = DAILY_SET.slot, from = dayOf(now + DAILY_SET.minDays * 86400000);
    const taken = () => env.DB.prepare('SELECT set_by FROM schedule WHERE date = ? AND slot = ?').bind(v.date, slot).first();
    const row = await taken();
    if (row && row.set_by === me.steam_id) {             // mine: changed for free (checkDailySet: two days ahead or more)
      await env.DB.batch([
        env.DB.prepare('UPDATE schedule SET track = ?, car = ?, weather = ?, time = ? WHERE date = ? AND slot = ? AND set_by = ?')
          .bind(v.track, v.car, v.weather, v.time, v.date, slot, me.steam_id),
        otherPickStmt(env, v, 'EXISTS (SELECT 1 FROM schedule WHERE date = ? AND slot = ? AND set_by = ?)', [v.date, slot, me.steam_id]),
      ]);
      return json({ set: v, changed: true });
    }
    if (row && row.set_by) return err('someone has set that day already: pick another', 409);
    const mine = await env.DB.prepare('SELECT date FROM schedule WHERE set_by = ? AND date >= ?').bind(me.steam_id, from).first();
    if (mine) return err(`you have set the ${mine.date} daily already: one at a time`, 409);
    // the day's row and the payment together: the row only while the driver has the credits and no other daily to
    // come (a second request at the same time included), the payment only with that row. A day the cron has fixed
    // already (its pick from the pool, set_by NULL) takes this daily in its place; one another driver set never does.
    try {
      await env.DB.batch([
        env.DB.prepare(`INSERT INTO schedule (date, slot, track, car, weather, time, set_by, set_at)
          SELECT ?1, ?2, ?3, ?4, ?5, ?6, ?7, ?8 WHERE (SELECT balance FROM credits WHERE steam_id = ?7) >= ?9
            AND NOT EXISTS (SELECT 1 FROM schedule WHERE set_by = ?7 AND date >= ?10)
          ON CONFLICT (date, slot) DO UPDATE SET track = excluded.track, car = excluded.car, weather = excluded.weather,
            time = excluded.time, set_by = excluded.set_by, set_at = excluded.set_at WHERE schedule.set_by IS NULL`)
          .bind(v.date, slot, v.track, v.car, v.weather, v.time, me.steam_id, now, DAILY_SET.price, from),
        ...takeWhenStmts(env, me.steam_id, DAILY_SET.price, 'daily-set', `${v.date}/${slot}`, `${v.track} · ${v.car}`, now,
          'EXISTS (SELECT 1 FROM schedule WHERE date = ? AND slot = ? AND set_by = ? AND set_at = ?)', [v.date, slot, me.steam_id, now]),
        otherPickStmt(env, v, 'EXISTS (SELECT 1 FROM schedule WHERE date = ? AND slot = ? AND set_by = ? AND set_at = ?)',
          [v.date, slot, me.steam_id, now]),
      ]);
    } catch (e) {
      if (!clash(e)) throw e;
    }
    const got = await taken();
    if (got && got.set_by === me.steam_id) return json({ set: v, balance: (await balanceOf(env, me.steam_id)).balance });
    if (got) return err('someone has set that day already: pick another', 409);
    return err(`a daily of your own is ${DAILY_SET.price} credits: you have ${(await balanceOf(env, me.steam_id)).balance}`, 402);
  }
  if (path === '/api/shop/wear') {                       // wear something bought, or take a kind off (item null)
    if (!KINDS.includes(b.kind)) return err('no such kind of look', 400);
    let id = null;
    if (b.item != null) {
      const it = itemOf(b.item);
      if (!it || it.kind !== b.kind) return err('no such item', 404);
      if (it.sub) {
        if (!await subOf(env, me.steam_id)) return err('for Twitch subscribers: link your Twitch on your driver page and subscribe to the channel', 403);
      } else if (!await env.DB.prepare('SELECT 1 AS x FROM shop_owned WHERE steam_id = ? AND item = ?').bind(me.steam_id, it.id).first()) {
        return err(`buy ${it.name} first`, 403);
      }
      id = it.id;
    }
    await wearStmt(env, me.steam_id, b.kind, id, now).run();
    await lookChanged();
    return json({ worn: await wornBy(env, me.steam_id) });
  }
  return err('not found', 404);
}
