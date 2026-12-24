import { test } from 'node:test';
import assert from 'node:assert/strict';
import { gameWeather, checkPlace, lookUp, applyRealWeather, findPlaces, LEAD_MS } from '../src/realweather.js';
import { checkEvent } from '../src/leagues.js';
import { WEATHER } from '../src/conditions.js';

test('WMO codes become the game weathers', () => {
  assert.equal(gameWeather(0, 24000, 5), 'Clear');
  assert.equal(gameWeather(2, 24000, 5), 'LightCloud');
  assert.equal(gameWeather(3, 24000, 5), 'HeavyCloud');
  assert.equal(gameWeather(45, 800, 5), 'LightFog');
  assert.equal(gameWeather(48, 100, 5), 'HeavyFog');
  assert.equal(gameWeather(3, 600, 5), 'LightFog');       // mist the code leaves out
  assert.equal(gameWeather(61, 9000, 10), 'LightRain');
  assert.equal(gameWeather(65, 5000, 20), 'HeavyRain');
  assert.equal(gameWeather(65, 5000, 55), 'Storm');
  assert.equal(gameWeather(95, 5000, 20), 'Storm');
  assert.equal(gameWeather(71, 5000, 10), 'LightSnow');
  assert.equal(gameWeather(75, 2000, 10), 'HeavySnow');
  assert.equal(gameWeather(75, 2000, 40), 'Blizzard');
  assert.equal(gameWeather(42, 2000, 40), null);
  for (const c of [0, 1, 2, 3, 45, 48, 51, 53, 55, 56, 57, 61, 63, 65, 66, 67, 71, 73, 75, 77, 80, 81, 82, 85, 86, 95, 96, 99]) {
    assert.ok(WEATHER[gameWeather(c, 10000, 10)], `code ${c}`);
  }
});

test('a place: name and coordinates, or nothing', () => {
  assert.deepEqual(checkPlace({ name: 'Rome, Lazio, Italy', lat: 41.89193, lon: 12.51133 }), { name: 'Rome, Lazio, Italy', lat: 41.8919, lon: 12.5113 });
  assert.equal(checkPlace({ name: 'Rome' }), null);
  assert.equal(checkPlace({ name: '', lat: 1, lon: 2 }), null);
  assert.equal(checkPlace({ name: 'X', lat: 91, lon: 2 }), null);
  assert.equal(checkPlace(null), null);
});

// Open-Meteo's answer for Rome (UTC+1), 10-12 Dec 2026, every hour clear but 10 Dec 09:00 rain and 11 Dec 14:00 snow
function fakeForecast(calls) {
  return async (url) => {
    calls.push(url);
    const time = [], code = [], vis = [], wind = [];
    for (const d of ['2026-12-09', '2026-12-10', '2026-12-11', '2026-12-12']) {
      for (let h = 0; h < 24; h++) {
        const t = `${d}T${String(h).padStart(2, '0')}:00`;
        time.push(t); vis.push(20000); wind.push(10);
        code.push(t === '2026-12-10T09:00' ? 63 : t === '2026-12-11T14:00' ? 73 : 0);
      }
    }
    return { ok: true, json: async () => ({ utc_offset_seconds: 3600, hourly: { time, weather_code: code, visibility: vis, wind_speed_10m: wind } }) };
  };
}

const opens = Date.parse('2026-12-10T07:00:00Z');   // 08:00 in Rome
const stages = [
  { track: 'a', day: 1, service: true, weather: 'Clear', time: '09:10' },
  { track: 'b', day: 1, service: false, weather: 'Storm', turnsTo: 'Clear', time: '12:00' },
  { track: 'c', day: 2, service: true, weather: 'Clear', time: '13:45' },
];
const ROME = { name: 'Rome, Lazio, Italy', lat: 41.89, lon: 12.51 };

test("each stage gets the place's weather on its day, at its start time", async () => {
  const calls = [];
  const r = await lookUp(ROME, stages, opens, opens - 3600000, fakeForecast(calls));
  assert.deepEqual(r.stages.map((s) => s.weather), ['HeavyRain', 'Clear', 'HeavySnow']);
  assert.equal(r.stages[1].turnsTo, undefined);           // the real weather, not a made-up change
  assert.equal(r.found, 3);
  assert.match(calls[0], /latitude=41\.89&longitude=12\.51/);
  assert.match(calls[0], /start_date=2026-12-09&end_date=2026-12-13/);
});

test('looked up only within a few hours of opening; a failure counts a try and keeps the hand-set weather', async () => {
  const far = { rules: { realWeather: ROME }, stages, opens };
  await applyRealWeather(far, opens - LEAD_MS - 60000, fakeForecast([]));
  assert.equal(far.rules.realWeather.got, undefined);
  assert.equal(far.stages, stages);
  const near = { rules: { realWeather: ROME }, stages, opens };
  await applyRealWeather(near, opens - 60000, fakeForecast([]));
  assert.equal(near.rules.realWeather.got, opens - 60000);
  assert.equal(near.stages[0].weather, 'HeavyRain');
  const down = { rules: { realWeather: ROME }, stages, opens };
  await applyRealWeather(down, opens - 60000, async () => ({ ok: false, status: 503 }));
  assert.equal(down.rules.realWeather.tries, 1);
  assert.equal(down.stages, stages);
});

test('place search answers labels and coordinates', async () => {
  const got = await findPlaces('Rome', async (url) => {
    assert.match(url, /name=Rome/);
    return { ok: true, json: async () => ({ results: [{ name: 'Rome', admin1: 'Lazio', country: 'Italy', latitude: 41.89, longitude: 12.51 }] }) };
  });
  assert.deepEqual(got, [{ name: 'Rome', label: 'Rome, Lazio, Italy', lat: 41.89, lon: 12.51 }]);
  assert.deepEqual(await findPlaces('R', async () => { throw new Error('not called'); }), []);
});

test('the place search is a route of the leagues API: signed out it asks for a sign-in, never a 404', async () => {
  // (4 Dec 2026: leaguesApi's own list of its paths lacked /api/places, so the live search always answered 404)
  const { leaguesApi } = await import('../src/leaguesapi.js');
  const url = new URL('https://acrdaily.com/api/places?q=Rome');
  const r = await leaguesApi(new Request(url), {}, '/api/places', url, null);
  assert.ok(r, 'answered, not passed on');
  assert.equal(r.status, 401);
});

test('checkEvent keeps a real-weather place, refuses one without coordinates, drops the lookup state', () => {
  const cat = { rallies: [{ name: 'Alsace', stages: [{ track: 'Alsace Vosges', lengthM: 1 }] }], classes: [{ cls: 'R5' }] };
  const b = (rw) => ({ name: 'Test rally', rally: 'Alsace', carClass: 'R5', rules: { realWeather: rw },
    stages: [{ track: 'Alsace Vosges', day: 1, weather: 'Clear', time: '10:00' }], opens: Date.now(), closes: Date.now() + 86400000 });
  assert.deepEqual(checkEvent(b({ ...ROME, got: 5 }), cat).value.rules.realWeather, ROME);
  assert.match(checkEvent(b({}), cat).error, /place for the real weather/);
  assert.equal(checkEvent(b(undefined), cat).value.rules.realWeather, undefined);
});

test('a place in a territory is named with it, not taken for a country of that name (#125)', async () => {
  const answer = { results: [
    { name: 'Vietnam', country: 'Vietnam', country_code: 'VN', latitude: 16.17, longitude: 107.83 },
    { name: 'Vietnam', admin1: 'Guaynabo', country_code: 'PR', latitude: 18.43689, longitude: -66.11156 },
    { name: 'Nowhere', country_code: '??', latitude: 1, longitude: 2 }] };
  const got = await findPlaces('Vietnam', async () => ({ ok: true, json: async () => answer }));
  assert.deepEqual(got.map((p) => p.label), ['Vietnam', 'Vietnam, Guaynabo, Puerto Rico', 'Nowhere, ??']);
});
