// Each daily sets the conditions to drive in: weather + time of day.
// The weather types are the game's own (acr/Content/.../DA_<Rally><Weather>Ranges); which ones come up on which rally,
// and how often, is ours (RALLY_WEATHER). The game doesn't report weather or time of day, and its air temperature
// (physics +288, kelvin) can't stand in for them: the game draws it anew each time it sets a stage up (the same save,
// stage, time and weather gave 13.0 °C, then 15.7 °C), so nothing checks the conditions.

// game = the game's own weather name (acr.exe), written into the save by the app's "Drive daily" button
import { modTrack } from './modset.js';

export const WEATHER = {
  Clear: { label: 'Clear', game: 'WT_CLEAR' },
  LightCloud: { label: 'Light clouds', game: 'WT_LIGHT_CLOUDS' },
  HeavyCloud: { label: 'Clouds', game: 'WT_HEAVY_CLOUDS' },
  LightFog: { label: 'Light fog', game: 'WT_LIGHT_FOG' },
  HeavyFog: { label: 'Fog', game: 'WT_HEAVY_FOG' },
  LightRain: { label: 'Light rain', game: 'WT_LIGHT_RAIN' },
  HeavyRain: { label: 'Rain', game: 'WT_HEAVY_RAIN' },
  Storm: { label: 'Storm', game: 'WT_STORM' },
  LightSnow: { label: 'Light snow', game: 'WT_LIGHT_SNOW' },
  HeavySnow: { label: 'Snow', game: 'WT_HEAVY_SNOW' },
  Blizzard: { label: 'Snow blizzard', game: 'WT_BLIZZARD' },
};

// The road as a stage starts, when its organizer sets it (issue #135): the game's own Starting Road Wetness and Starting Snow Level, 0 to
// 1. Not set: the wetness the game's menu gives the weather, and no snow (client rallyweekend.WETNESS).
export const ROADS = {
  Dry: { label: 'Dry road', wet: 0, snow: 0 },
  Damp: { label: 'Damp road', wet: 0.3, snow: 0 },
  Wet: { label: 'Wet road', wet: 0.6, snow: 0 },
  Soaked: { label: 'Soaked road', wet: 1, snow: 0 },
  SomeSnow: { label: 'Some snow on the road', wet: 0, snow: 0.5 },
  Snow: { label: 'Snow-covered road', wet: 0, snow: 1 },
};

// How often each weather comes up on each rally (relative weights; a weather left out never does). The game offers
// all 11 everywhere (its Weather & Time menu); these follow the real events: Alsace in October (often wet), Greece in
// early summer (dry), Monte Carlo in January (snow on the cols now and then), Wales in November (rain and fog).
// Snow only in Monte Carlo (about 1 daily in 14 there) and Wales (1 in 27), never a blizzard in Wales.
export const RALLY_WEATHER = {
  Alsace: { Clear: 4, LightCloud: 3, HeavyCloud: 2, LightFog: 1, HeavyFog: 0.5, LightRain: 2, HeavyRain: 1, Storm: 0.5 },
  Greece: { Clear: 7, LightCloud: 3, HeavyCloud: 1, LightFog: 0.3, LightRain: 0.7, HeavyRain: 0.3, Storm: 0.3 },
  'Monte Carlo': { Clear: 4, LightCloud: 3, HeavyCloud: 2, LightFog: 1, HeavyFog: 0.5, LightRain: 1.5, HeavyRain: 0.7,
    Storm: 0.3, LightSnow: 0.6, HeavySnow: 0.3, Blizzard: 0.1 },
  Wales: { Clear: 2, LightCloud: 3, HeavyCloud: 3, LightFog: 1.5, HeavyFog: 1, LightRain: 3, HeavyRain: 1.5, Storm: 0.5,
    LightSnow: 0.4, HeavySnow: 0.2 },
  Livigno: { Clear: 3, LightCloud: 2, HeavyCloud: 2, LightFog: 1, LightSnow: 2, HeavySnow: 1.5, Blizzard: 0.5 },   // the ice circuit
  // (the game's 0.7: Rally Sweden in February, snow and ice, cold and clear, never rain)
  Sweden: { Clear: 4, LightCloud: 3, HeavyCloud: 2, LightFog: 0.7, HeavyFog: 0.3, LightSnow: 2, HeavySnow: 1, Blizzard: 0.3 },
};
const OTHER = RALLY_WEATHER.Alsace;   // a rally not listed: no snow
// Community stages of snow in a country that isn't: Sweden's odds, never rain (Marcin Steblej's Goworów Snow, 22 Dec 2026)
const SNOW_STAGES = ['Goworów Snow'];

// Start times of the dailies. The game stores any time of day (seconds since midnight), and time stands still
// during the run (TimeSpeed WT_SPEEDFIX) so everyone drives in the same light.
export const TIMES = [
  { id: 'morning', label: 'Morning', hour: '08:00', weight: 3 },
  { id: 'midday', label: 'Midday', hour: '12:00', weight: 3 },
  { id: 'afternoon', label: 'Afternoon', hour: '16:00', weight: 3 },
  // (weight 0: never drawn, set by hand only: the game's Škoda eRally challenge starts at 18:00, copied to a time trial)
  { id: 'dusk', label: 'Evening', hour: '18:00', weight: 0 },
  { id: 'evening', label: 'Evening', hour: '19:00', weight: 1 },
];
/** The times a menu offers (casual rooms, a daily of your own): the drawn ones. */
export const MENU_TIMES = TIMES.filter((t) => t.weight > 0);

export const SURFACE = { Alsace: 'Tarmac', 'Monte Carlo': 'Tarmac', Wales: 'Gravel', Greece: 'Gravel', Livigno: 'Snow',
  Sweden: 'Snow' };

/** Community locations named in more than one word, as the game names them: [its name, the place events call it].
 *  The overtake.gg ones (14 Dec 2026, in events from then: src/leagues.js COMMUNITY_EVENT_GROUPS) as src/community.js
 *  names their locations: Neyte's Côte d'Opale, Seby31's Rallye du Touquet (Créquy), JAnVi Sim Tech's JAnVi Stages. (Not
 *  seen in a run yet: the game's own words for them come with the first route driven.) A third word: what the stage's
 *  name lacks (Balti Racing's stages, 22 Dec 2026: the game says "World: Portugal Short 1", Fafe's; their only stage in
 *  each country so far, another one there needs telling apart by its stage id; PF track creator's Fafe is "Portugal - PEC de Fafe Fafe": PEC de Fafe). Marcin Steblej's stages (Poland, 22 Dec
 *  2026) are each a location of their own in the game, called as the stage: "Goworów Goworów" (the longer name first); SKNN's was too, "RP24 Szuter RP24 Szuter", until its version 5: "RALLY POLAND 24 Olecko". */
const NAMED_PLACES = [['Costa Brava Rally', 'Costa Brava'], ['Costa Brava', 'Costa Brava'], ['Barum Czech Rally Zlín', 'Czechia'], ['Côte d\'Opale', 'Côte d\'Opale'],
  ['Rallye du Touquet', 'Rallye du Touquet'], ['JAnVi Stages', 'JAnVi Stages'], ['Contour Stages', 'Contour Stages'], ['Giraglia 2006', 'Giraglia 2006'],
  ['World: Portugal', 'Portugal', 'Fafe'], ['Portugal - PEC de Fafe', 'Portugal', 'PEC de'], ['World: Finland', 'Finland', 'Ouninpohja'],
  ['Goworów Gravel', 'Poland'], ['Goworów Snow', 'Poland'], ['Goworów', 'Poland'], ['Spalona 1983', 'Poland'], ['Spalona', 'Poland'],
  ['RP24 Szuter', 'Poland'], ['RALLY POLAND 24', 'Poland'], ['Polska', 'Poland']];
// (the same letters either way: "Côte d’Opale" with the typographic apostrophe; case as it comes)
const placeKey = (s) => s.replace(/[’‘`´]/g, '\'').toLowerCase();

/** "Wales Afon Bidno" -> {rally: 'Wales', stageName: 'Afon Bidno', surface: 'Gravel'}. A community location with its
 *  maker in brackets ("Portugal (Hattori Rally) Lousã", as the game names Lousã) -> {rally: 'Portugal', stageName:
 *  'Lousã'}. */
export function stageParts(track) {
  const mod = modTrack(track);                     // (a driver's mod's: the place and the name it was sent with, src/mods.js)
  if (mod) return { ...mod };
  const rally = rallyOf(track);
  const t = String(track || '');
  // (a community location the game names in more words: Albert Palahí's "Costa Brava Rally" + "Tram Nord"; one with a
  // word in brackets after it, "Côte d'Opale (Rallye du Touquet) Frencq - Widehem", without it)
  const named = !rally && NAMED_PLACES.find(([loc]) => placeKey(t).startsWith(placeKey(loc) + ' '));
  if (named) {
    const name = t.slice(named[0].length).trim().replace(/^\([^()]+\)\s+(?=\S)/, '');
    // ("World: Portugal Full Reverse": Fafe Reverse, as its card says)
    return { rally: named[1], stageName: named[2] ? `${named[2]} ${name.replace(/^Full\b\s*/i, '')}`.trim() : name, surface: null };
  }
  const tagged = !rally && t.match(/^([^()[\]]+?) \([^()]+\) (\S.*)$/);
  if (tagged) return { rally: tagged[1], stageName: tagged[2], surface: null };
  return {
    rally: rally || t.split(' ')[0] || null,
    stageName: rally ? t.slice(rally.length).trim() || t : t.split(' ').slice(1).join(' ') || t,
    surface: rally ? SURFACE[rally] || null : null,
  };
}

export const rallyOf = (track) => {
  const t = String(track || '');
  return Object.keys(RALLY_WEATHER).find((r) => t.toLowerCase().startsWith(r.toLowerCase())) || null;
};

function weighted(list, weightOf, h) {
  const total = list.reduce((a, x) => a + weightOf(x), 0);
  let r = (h % 100000) / 100000 * total;
  for (const x of list) { r -= weightOf(x); if (r < 0) return x; }
  return list[list.length - 1];
}

/** Conditions for a daily, chosen from a stable hash (same day + slot + stage = same conditions). */
export function pickConditions(track, h1, h2) {
  const odds = RALLY_WEATHER[rallyOf(track)] || (SNOW_STAGES.some((s) => String(track || '').startsWith(s + ' ')) ? RALLY_WEATHER.Sweden : OTHER);
  const weather = weighted(Object.keys(odds), (w) => odds[w], h1);
  const time = weighted(TIMES, (t) => t.weight, h2);
  return { weather, time: time.id };
}

export function describe(weather, time) {
  const w = WEATHER[weather], t = TIMES.find((x) => x.id === time);
  const [hh, mm] = t ? t.hour.split(':').map(Number) : [null, null];
  return {
    weather, weatherLabel: w ? w.label : weather || null, weatherGame: w ? w.game : null,
    time, timeLabel: t ? `${t.label} (${t.hour})` : time || null,
    startSeconds: t ? hh * 3600 + mm * 60 : null,
  };
}
