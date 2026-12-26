// Every drivable car in Assetto Corsa Rally. id = the car's row in the game's own car table
// (acr/Content/Data/Database/Main/CarSelection/DT_Cars): what DRIVE writes into the save - a wrong one crashes the
// game when the stage loads. The game's internal names; the name the game reports is the id with spaces (checked: "Mini Cooper S 1275",
// "Peugeot 208 Rally4"). The other names are best guesses: matching is lenient (see sameCar) so small
// differences still match, and `aliases` can be extended once the game reports a different spelling.

import { modCar } from './modset.js';

export const CARS = [
  { id: 'AlfaRomeoGTA1300', telemetry: 'Alfa_Romeo_GTA', name: 'Alfa Romeo Giulia GTA Junior 1300', cls: 'H3', group: 'Group 2/4', aliases: ['Alfa Romeo GTA 1300 Junior', 'AlfaRomeoGiuliaGTAJunior1300'] },
  { id: 'MiniCooperS1275', telemetry: 'Mini Cooper S 1275', name: 'Mini Cooper S 1275', cls: 'H3', group: 'Group 2/4', aliases: ['Mini Cooper S'] },
  { id: 'AlpineA110', telemetry: 'Alpine_A110', name: 'Alpine A110 1800', cls: 'H2', group: 'Group 2/4', aliases: ['Alpine A110 1.8', 'AlpineA1101800'] },
  { id: 'AudiQuattroGr4', telemetry: 'Audi Quattro Gr4', name: 'Audi Quattro Gr4', cls: 'H1', group: 'Group 2/4', aliases: ['Audi Quattro Gr.4'] },
  { id: 'Fiat124Abarth', telemetry: 'FIAT Abarth 124 Rally', name: 'Fiat 124 Abarth', cls: 'H2', group: 'Group 2/4', aliases: ['Fiat 124 Abarth Rally 16V'] },
  { id: 'Fiat131Abarth', telemetry: 'FIAT 131 Abarth', name: 'Fiat 131 Abarth', cls: 'H1', group: 'Group 2/4' },
  { id: 'LanciaFulviaHF', telemetry: 'Lancia Fulvia Coupé HF 1.6', name: 'Lancia Fulvia Coupe HF', cls: 'H3', group: 'Group 2/4', aliases: ['Lancia Fulvia Coupé HF', 'LanciaFulviaCoupeHF'] },
  { id: 'LanciaStratosHF', telemetry: 'Lancia Stratos HF', name: 'Lancia Stratos HF', cls: 'H1', group: 'Group 2/4' },
  { id: 'LanciaRally037Evo2', telemetry: 'Lancia 037', name: 'Lancia Rally 037 Evo2', cls: 'B2', group: 'Group B', aliases: ['Lancia Rally 037 Evoluzione 2'] },
  // (the game's 0.7, 19 Nov 2026: DT_Cars' rows LanciaDeltaS4 class B1, LanciaDeltaS4Evo2 class S; the Evo2's string table
  // name "Delta S4 Evo2 Italtecnica". The telemetry reports BOTH as "Lancia Delta S4" (checked in the game with each):
  // the Evo2 answers to it too (an alias), so its dailies arm; which of the two was driven is the save's car id
  // (the official result, rallyweekend.official), never the telemetry.)
  { id: 'LanciaDeltaS4', telemetry: 'Lancia Delta S4', name: 'Lancia Delta S4', cls: 'B1', group: 'Group B', aliases: ['LanciaDeltaS4GroupB'] },
  { id: 'LanciaDeltaS4Evo2', telemetry: 'Lancia Delta S4 Evo2 Italtecnica', name: 'Lancia Delta S4 Evo2 Italtecnica', cls: 'S', group: 'Group S', aliases: ['Lancia Delta S4', 'Lancia Delta S4 Evo2', 'LanciaDeltaS4Evo2GroupS'] },
  { id: 'LanciaDeltaIntegraleEvo', telemetry: 'Lancia Delta Integrale Evo', name: 'Lancia Delta HF Integrale Evo', cls: 'A8 EVO2', group: 'Group A', aliases: ['Lancia Delta Integrale Evo', 'Lancia Delta Integrale Evoluzione', 'LanciaDeltaHFIntegraleEvo'] },
  { id: 'SubaruImprezaS3', telemetry: 'Subaru Impreza S3', name: 'Subaru Impreza S3', cls: 'A8 EVO3', group: 'Group A' },
  { id: 'Peugeot306IIMaxiKitCar', telemetry: 'Peugeot 306 II Maxi Kit', name: 'Peugeot 306 Maxi', cls: 'K11', group: 'Group A', aliases: ['Peugeot 306 II Maxi', 'Peugeot306IIMaxi'] },
  { id: 'Peugeot206', telemetry: 'Peugeot 206 WRC', name: 'Peugeot 206 WRC', cls: 'WR EVO1', group: 'Group WR', aliases: ['Peugeot206WRC'] },
  { id: 'CitroenXsaraWRC', telemetry: 'Citroen Xsara WRC', name: 'Citroen Xsara WRC', cls: 'WR EVO2', group: 'Group WR' },
  { id: 'VWPoloGTIR5', telemetry: 'VW Polo GTI R5', name: 'VW Polo GTI R5', cls: 'Rally2/R5', group: 'Group R', aliases: ['Volkswagen Polo GTI R5'] },
  { id: 'HyundaiI20NRally2', telemetry: 'Hyundai i20N Rally2', name: 'Hyundai i20 N Rally2', cls: 'Rally2/R5', group: 'Group R', aliases: ['Hyundai i20 Rally2'] },
  { id: 'SkodaFabiaRSRally2', telemetry: 'Skoda Fabia RS Rally2', name: 'Skoda Fabia RS Rally2', cls: 'Rally2/R5', group: 'Group R', aliases: ['Škoda Fabia RS Rally2'] },
  { id: 'Peugeot208Rally4', telemetry: 'Peugeot 208 Rally4', name: 'Peugeot 208 Rally4', cls: 'Rally4', group: 'Group R' },
];

// The cars the dailies, the time trial and the shop's own daily pick from: not the ones `held` (none now: the game's 0.7
// cars were held while drivers were still on app 0.1.5, and joined the rotation from the 21 Nov 2026 dailies, when
// 0.1.6 became the oldest app taken: the user).
export const POOL_CARS = CARS.filter((c) => !c.held);

const norm = (s) => String(s || '').toLowerCase().normalize('NFD').replace(/[^a-z0-9]/g, '');
const digits = (s) => norm(s).replace(/[^0-9]/g, '');

// similarity of two normalised names (0..1), same idea as Python's difflib ratio
function ratio(a, b) {
  if (!a.length && !b.length) return 1;
  const m = Array.from({ length: a.length + 1 }, () => new Array(b.length + 1).fill(0));
  for (let i = 1; i <= a.length; i++) for (let j = 1; j <= b.length; j++) {
    m[i][j] = a[i - 1] === b[j - 1] ? m[i - 1][j - 1] + 1 : Math.max(m[i - 1][j], m[i][j - 1]);
  }
  return (2 * m[a.length][b.length]) / (a.length + b.length);
}

/** Does the car name the game reports match this car? Same model numbers and nearly the same letters. */
export function sameCar(reported, car) {
  const r = norm(reported);
  if (!r || !car) return false;
  const names = [car.id, car.name, car.telemetry, ...(car.aliases || [])].filter(Boolean);
  if (names.some((n) => norm(n) === r)) return true;
  return names.some((n) => digits(n) === digits(reported) && ratio(norm(n), r) >= 0.85);
}

export const carByName = (name) => CARS.find((c) => c.name === name || c.id === name || sameCar(name, c)) || null;
/** The car an event or an entry names: a driver's mod (src/mods.js) by its exact name, else one of the game's own. Only for
 *  what an event was made with: the dailies, the classes and CAREER know the game's own cars. */
export const anyCar = (name) => modCar(name) || carByName(name);
