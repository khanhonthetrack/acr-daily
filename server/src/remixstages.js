// The game's stages ACR Remixer (github.com/vale981/acr-remixer, GPL-3.0, run by the app as its own program) can put a
// licence test's road in (src/licences.js: a road written as pace notes, on the ground of one of these).
//
// Remixed stages in events, and REMIX, the daily on one, are gone (the user, 22 Dec 2026: "I want to remove its existence
// (apart from necessary tools to build licence tests)"). An event made with some before keeps them to its end: its
// stages stay routes (routes.remix, migration 0063), told to the app with what it makes them from (leaguesapi.js
// eventOut, liverallies.js remixAhead). Nothing new takes one: isRemixed().

export const REMIX_LEVELS = [
  { level: 'WalesS4HafrenSouth', rally: 'Wales', name: 'Hafren South' },
  { level: 'GreeceS3Elatia', rally: 'Greece', name: 'Elatia' },
  { level: 'WalesS3HafrenNorth', rally: 'Wales', name: 'Hafren North' },
  { level: 'GreeceS4Loutraki', rally: 'Greece', name: 'Loutraki' },
  { level: 'AlsaceS2Munster', rally: 'Alsace', name: 'Munster' },
  { level: 'AlsaceS4Saverne', rally: 'Alsace', name: 'Saverne' },
  { level: 'SwedenS1Vargasen', rally: 'Sweden', name: 'Vargasen' },
  { level: 'SwedenS3Fredriksberg', rally: 'Sweden', name: 'Fredriksberg' },
  { level: 'MonteCarloS1Bollene', rally: 'Monte Carlo', name: 'Bollene' },
];
export const levelOf = (level) => REMIX_LEVELS.find((l) => l.level === level) || null;

/** Is a form's stage a remixed one: {remix: {...}}, 'remix:<level>:<seed>:<m>', or one made before ('Greece Elatia ·
 *  remix 418302 · 6.0 km')? */
export const isRemixed = (s) => !!s && ((typeof s === 'object' && !!s.remix)
  || /^remix:| · remix \d+/.test(String((typeof s === 'object' ? s.track : s) || '')));
