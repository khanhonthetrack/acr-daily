// Real-world weather for an event (Ballaround's Discord suggestion, 3 Dec 2026): the organizer picks a place anywhere in
// the world (it needn't be where the stages are: Rome's weather on Alsace's stages), and each stage gets the weather that
// place really has on the day it runs, at its start time: day 1 = the day the event opens, in that place.
// Looked up from Open-Meteo (free, no key; its forecast reaches ~16 days ahead and back ~3 months) once, a few hours
// before the event opens (realWeatherTick) or at once when it opens sooner (leaguesapi.js checkForm). Until then,
// and when nothing is found, the stages keep the weather the organizer set by hand. Never after someone has started it.

import { WEATHER } from './conditions.js';

export const LEAD_MS = 3 * 3600000;        // looked up this long before the event opens (the forecast is good by then)
export const MAX_TRIES = 6;                // (a place the forecast never answers for: given up, the hand-set weather stays)
const GEO = 'https://geocoding-api.open-meteo.com/v1/search';
const FORECAST = 'https://api.open-meteo.com/v1/forecast';

/** rules.realWeather from a form: {name, lat, lon} or null (left out, or not a place). */
export function checkPlace(v) {
  if (!v || typeof v !== 'object') return null;
  const lat = +v.lat, lon = +v.lon;
  const name = String(v.name || '').replace(/[\u0000-\u001f<>]/g, '').trim().slice(0, 80);
  if (!name || !Number.isFinite(lat) || !Number.isFinite(lon) || Math.abs(lat) > 90 || Math.abs(lon) > 180) return null;
  return { name, lat: Math.round(lat * 1e4) / 1e4, lon: Math.round(lon * 1e4) / 1e4 };
}

/** A WMO weather code (what Open-Meteo reports) + visibility (m) + wind (km/h) -> one of the game's weathers
 *  (conditions.js WEATHER), or null for a code it doesn't know. */
export function gameWeather(code, visibility, wind) {
  const c = Math.round(+code), w = +wind || 0, vis = visibility == null || visibility === '' ? null : +visibility;
  if (c === 95 || c === 96 || c === 99) return 'Storm';                                   // thunderstorms
  if (c === 73 || c === 75 || c === 86) return w >= 35 ? 'Blizzard' : 'HeavySnow';        // moderate / heavy snow
  if (c === 71 || c === 77 || c === 85) return w >= 50 ? 'Blizzard' : 'LightSnow';        // light snow, snow grains
  if (c === 82) return 'Storm';                                                           // violent showers
  if (c === 63 || c === 65 || c === 67 || c === 81) return w >= 50 ? 'Storm' : 'HeavyRain';
  if ((c >= 51 && c <= 57) || c === 61 || c === 66 || c === 80) return w >= 60 ? 'Storm' : 'LightRain';   // drizzle, light rain
  if (c === 45 || c === 48) return vis != null && vis < 300 ? 'HeavyFog' : 'LightFog';
  if (c >= 0 && c <= 3 && vis != null && vis < 1000) return vis < 300 ? 'HeavyFog' : 'LightFog';   // (mist the code leaves out)
  if (c === 0 || c === 1) return 'Clear';
  if (c === 2) return 'LightCloud';
  if (c === 3) return 'HeavyCloud';
  return null;
}

const day = (ms) => new Date(ms).toISOString().slice(0, 10);

/** A place's country: a territory (Puerto Rico, Mayotte...) comes with its code only, so a hamlet there named Vietnam
 *  read "Vietnam, Guaynabo" and was taken for the country (issue #125). */
function countryOf(p) {
  if (p.country) return p.country;
  try { return new Intl.DisplayNames(['en'], { type: 'region' }).of(p.country_code); } catch { return p.country_code || null; }
}

/** Places matching q (Open-Meteo's geocoding): [{name, label, lat, lon}], label 'Rome, Lazio, Italy'. */
export async function findPlaces(q, fetchFn = fetch) {
  const s = String(q || '').trim().slice(0, 60);
  if (s.length < 2) return [];
  const r = await fetchFn(`${GEO}?name=${encodeURIComponent(s)}&count=8&language=en&format=json`);
  if (!r.ok) throw new Error(`geocoding ${r.status}`);
  const j = await r.json();
  return (j.results || []).filter((p) => Number.isFinite(+p.latitude) && Number.isFinite(+p.longitude)).map((p) => ({
    name: p.name, label: [p.name, p.admin1, countryOf(p)].filter(Boolean).filter((x, i, a) => a.indexOf(x) === i).join(', '),
    lat: +p.latitude, lon: +p.longitude }));
}

/** The stages (checkEvent's) with each one's weather the place's real one on its day (day 1 = the day `opens` is in,
 *  at the place) at its start time (the nearest hour); turnsTo dropped (the real weather, not a made-up change).
 *  -> {stages, found: how many got a real weather} or {error}. A stage the forecast doesn't reach keeps its weather. */
export async function lookUp(place, stages, opens, now = Date.now(), fetchFn = fetch) {
  const p = checkPlace(place);
  if (!p) return { error: 'no place' };
  const last = Math.max(...stages.map((s) => s.day));
  const start = day(opens - 86400000);
  const end = day(Math.min(opens + (last + 1) * 86400000, now + 15 * 86400000));
  if (end < start) return { error: 'too far ahead for the forecast' };
  const url = `${FORECAST}?latitude=${p.lat}&longitude=${p.lon}&hourly=weather_code,visibility,wind_speed_10m` +
    `&timezone=auto&start_date=${start}&end_date=${end}`;
  const r = await fetchFn(url);
  if (!r.ok) return { error: `forecast ${r.status}` };
  const j = await r.json();
  const h = j.hourly || {}, times = h.time || [];
  if (!times.length) return { error: 'no forecast' };
  const local0 = Date.parse(`${day(opens + (+j.utc_offset_seconds || 0) * 1000)}T00:00:00Z`);   // day 1 at the place
  let found = 0;
  const out = stages.map((s) => {
    const [hh, mm] = String(s.time).split(':').map(Number);
    const hour = Math.min(23, hh + (mm >= 30 ? 1 : 0));
    const key = `${day(local0 + (s.day - 1) * 86400000)}T${String(hour).padStart(2, '0')}:00`;
    const i = times.indexOf(key);
    const w = i < 0 ? null : gameWeather(h.weather_code[i], h.visibility && h.visibility[i], h.wind_speed_10m && h.wind_speed_10m[i]);
    if (!w || !WEATHER[w]) return s;
    found++;
    const { turnsTo, ...rest } = s;
    return { ...rest, weather: w };
  });
  return found ? { stages: out, found } : { error: 'no forecast for those days' };
}

/** An event's value (checkEvent's: {rules, stages, opens}) with its real weather looked up, when it has a place and opens
 *  within LEAD_MS: rules.realWeather.got = now. A lookup that fails counts a try (realWeatherTick tries again). Changes v. */
export async function applyRealWeather(v, now = Date.now(), fetchFn = fetch) {
  const rw = v.rules && v.rules.realWeather;
  if (!rw || rw.got || v.opens > now + LEAD_MS) return v;
  let got;
  try { got = await lookUp(rw, v.stages, v.opens, now, fetchFn); } catch (e) { got = { error: String(e && e.message || e) }; }
  if (got.error) v.rules.realWeather = { ...rw, tries: (rw.tries || 0) + 1 };
  else { v.stages = got.stages; v.rules.realWeather = { name: rw.name, lat: rw.lat, lon: rw.lon, got: now }; }
  return v;
}

/** The cron (every 10 minutes): events with a real-weather place that open within LEAD_MS, nobody started yet, not
 *  looked up: a few a run (2 queries each). */
export async function realWeatherTick(env, now, fetchFn = fetch) {
  const { results } = await env.DB.prepare(`SELECT id, rules, stages, opens FROM league_events e WHERE closes > ?1 AND opens <= ?2
    AND json_extract(rules, '$.realWeather.lat') IS NOT NULL AND json_extract(rules, '$.realWeather.got') IS NULL
    AND COALESCE(json_extract(rules, '$.realWeather.tries'), 0) < ${MAX_TRIES}
    AND NOT EXISTS (SELECT 1 FROM league_entries x WHERE x.event_id = e.id) LIMIT 4`).bind(now, now + LEAD_MS).all();
  const done = {};
  for (const ev of results) {
    const v = await applyRealWeather({ rules: JSON.parse(ev.rules), stages: JSON.parse(ev.stages), opens: ev.opens }, now, fetchFn);
    await env.DB.prepare(`UPDATE league_events SET rules = ?, stages = ? WHERE id = ?
      AND NOT EXISTS (SELECT 1 FROM league_entries x WHERE x.event_id = league_events.id)`)
      .bind(JSON.stringify(v.rules), JSON.stringify(v.stages), ev.id).run();
    done[ev.id] = v.rules.realWeather.got ? 'found' : `try ${v.rules.realWeather.tries}`;
  }
  return done;
}
