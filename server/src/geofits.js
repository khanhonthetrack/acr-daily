// Where each stage is on Earth (EXPERIMENTAL, for /lab/map): made by tools/gamefiles/geo (fit.py, build.py) by laying
// the routes on OpenStreetMap roads. lat/lon = where the game's (0, 0) is; every map is mirrored in x and turned by
// rotDeg (see labmap.js toLL); scale when not 1:1 (Saverne). ok = false: it does not fit (median / 90 % distance from
// the real roads, metres). Munster, Saverne, Loutraki, Elatia: placed from the game menu's start coordinates, then fitted.
export const GEO_FITS = {
 // ACR DAILY London (a community stage, AcrXsLn02r0): its driven route fitted to the stage's own centreline, which is
 // real British National Grid coordinates (stagegen's stage.json), 18 Nov 2026
 "London Marylebone - Whitehall": {
  "lat": 51.5042217,
  "lon": -0.1358039,
  "rotDeg": 92.51,
  "mirror": "x",
  "medianM": 0.8,
  "p90M": 1.7,
  "ok": true
 },
 // ... and the same streets the other way (AcrXsLn02r1): the same level, so the same fit (its route starts where the
 // forward one ends, 24 Nov 2026)
 "London Whitehall - Marylebone": {
  "lat": 51.5042217,
  "lon": -0.1358039,
  "rotDeg": 92.51,
  "mirror": "x",
  "medianM": 0.8,
  "p90M": 1.7,
  "ok": true
 },
 "Alsace Descente": {
  "lat": 48.0320364,
  "lon": 7.120421,
  "rotDeg": 267.39,
  "mirror": "x",
  "medianM": 6.1,
  "p90M": 17.7,
  "ok": true
 },
 "Alsace Forêt": {
  "lat": 48.6558124,
  "lon": 7.295497,
  "rotDeg": 266.69,
  "mirror": "x",
  "medianM": 11.9,
  "p90M": 34.8,
  "ok": true,
  "scale": 1.02
 },
 "Alsace Forêt de Munster": {
  "lat": 48.0320364,
  "lon": 7.120421,
  "rotDeg": 267.39,
  "mirror": "x",
  "medianM": 7.2,
  "p90M": 18.9,
  "ok": true
 },
 "Alsace La Mossig": {
  "lat": 48.6558124,
  "lon": 7.295497,
  "rotDeg": 266.69,
  "mirror": "x",
  "medianM": 5.1,
  "p90M": 20.5,
  "ok": true,
  "scale": 1.02
 },
 "Alsace Luttenbach": {
  "lat": 48.0320364,
  "lon": 7.120421,
  "rotDeg": 267.39,
  "mirror": "x",
  "medianM": 6.8,
  "p90M": 18.8,
  "ok": true
 },
 "Alsace Montée": {
  "lat": 48.0320364,
  "lon": 7.120421,
  "rotDeg": 267.39,
  "mirror": "x",
  "medianM": 5.7,
  "p90M": 17.9,
  "ok": true
 },
 "Alsace Obersteigen": {
  "lat": 48.6558124,
  "lon": 7.295497,
  "rotDeg": 266.69,
  "mirror": "x",
  "medianM": 4.8,
  "p90M": 20.5,
  "ok": true,
  "scale": 1.02
 },
 "Alsace Petit Ballon": {
  "lat": 48.0320364,
  "lon": 7.120421,
  "rotDeg": 267.39,
  "mirror": "x",
  "medianM": 4.3,
  "p90M": 8.6,
  "ok": true
 },
 "Alsace Sommet": {
  "lat": 48.0320364,
  "lon": 7.120421,
  "rotDeg": 267.39,
  "mirror": "x",
  "medianM": 4.4,
  "p90M": 8.6,
  "ok": true
 },
 "Alsace Steigenbach": {
  "lat": 48.6558124,
  "lon": 7.295497,
  "rotDeg": 266.69,
  "mirror": "x",
  "medianM": 11.6,
  "p90M": 35.5,
  "ok": true,
  "scale": 1.02
 },
 "Greece Aghii Theodori": {
  "lat": 37.9974855,
  "lon": 23.0617882,
  "rotDeg": 268.82,
  "mirror": "x",
  "medianM": 3.0,
  "p90M": 6.4,
  "ok": true
 },
 "Greece Aghii Theodori - Loutraki": {
  "lat": 37.9974855,
  "lon": 23.0617882,
  "rotDeg": 268.82,
  "mirror": "x",
  "medianM": 2.4,
  "p90M": 5.4,
  "ok": true
 },
 "Greece Aghii Theodori Reverse": {
  "lat": 37.9974855,
  "lon": 23.0617882,
  "rotDeg": 268.82,
  "mirror": "x",
  "medianM": 3.0,
  "p90M": 6.3,
  "ok": true
 },
 "Greece Elatia": {
  "lat": 38.6424201,
  "lon": 22.8264562,
  "rotDeg": 268.95,
  "mirror": "x",
  "medianM": 2.0,
  "p90M": 4.4,
  "ok": true
 },
 "Greece Elatia - Zeli": {
  "lat": 38.6424201,
  "lon": 22.8264562,
  "rotDeg": 268.95,
  "mirror": "x",
  "medianM": 2.0,
  "p90M": 3.7,
  "ok": true
 },
 "Greece Elatia Reverse": {
  "lat": 38.6424201,
  "lon": 22.8264562,
  "rotDeg": 268.95,
  "mirror": "x",
  "medianM": 2.0,
  "p90M": 4.5,
  "ok": true
 },
 "Greece Loutraki - Aghii Theodori": {
  "lat": 37.9974855,
  "lon": 23.0617882,
  "rotDeg": 268.82,
  "mirror": "x",
  "medianM": 2.5,
  "p90M": 5.3,
  "ok": true
 },
 "Greece New Loutraki": {
  "lat": 37.9974855,
  "lon": 23.0617882,
  "rotDeg": 268.82,
  "mirror": "x",
  "medianM": 2.1,
  "p90M": 4.0,
  "ok": true
 },
 "Greece New Loutraki Reverse": {
  "lat": 37.9974855,
  "lon": 23.0617882,
  "rotDeg": 268.82,
  "mirror": "x",
  "medianM": 2.1,
  "p90M": 3.9,
  "ok": true
 },
 "Greece Zeli": {
  "lat": 38.6424201,
  "lon": 22.8264562,
  "rotDeg": 268.95,
  "mirror": "x",
  "medianM": 1.9,
  "p90M": 3.4,
  "ok": true
 },
 "Greece Zeli - Elatia": {
  "lat": 38.6424201,
  "lon": 22.8264562,
  "rotDeg": 268.95,
  "mirror": "x",
  "medianM": 1.9,
  "p90M": 3.9,
  "ok": true
 },
 "Greece Zeli Reverse": {
  "lat": 38.6424201,
  "lon": 22.8264562,
  "rotDeg": 268.95,
  "mirror": "x",
  "medianM": 2.0,
  "p90M": 3.5,
  "ok": true
 },
 "Monte Carlo La Bollène": {
  "lat": 43.9661511,
  "lon": 7.3564906,
  "rotDeg": 267.0,
  "mirror": "x",
  "medianM": 2.0,
  "p90M": 4.2,
  "ok": true
 },
 "Monte Carlo Mézien - Sisteron": {
  "lat": 44.2347386,
  "lon": 6.0064018,
  "rotDeg": 267.9,
  "mirror": "x",
  "medianM": 2.5,
  "p90M": 5.0,
  "ok": true
 },
 "Monte Carlo Mézien - St. Geniez": {
  "lat": 44.2347386,
  "lon": 6.0064018,
  "rotDeg": 267.9,
  "mirror": "x",
  "medianM": 2.2,
  "p90M": 5.7,
  "ok": true
 },
 "Monte Carlo Peïra Cava": {
  "lat": 43.9661511,
  "lon": 7.3564906,
  "rotDeg": 267.0,
  "mirror": "x",
  "medianM": 2.0,
  "p90M": 4.2,
  "ok": true
 },
 "Monte Carlo Peïra Cava - Turini": {
  "lat": 43.9661511,
  "lon": 7.3564906,
  "rotDeg": 267.0,
  "mirror": "x",
  "medianM": 1.9,
  "p90M": 3.6,
  "ok": true
 },
 "Monte Carlo Pra d'Alart": {
  "lat": 43.9661511,
  "lon": 7.3564906,
  "rotDeg": 267.0,
  "mirror": "x",
  "medianM": 1.7,
  "p90M": 2.8,
  "ok": true
 },
 "Monte Carlo Sisteron - Mézien": {
  "lat": 44.2347386,
  "lon": 6.0064018,
  "rotDeg": 267.9,
  "mirror": "x",
  "medianM": 2.5,
  "p90M": 4.8,
  "ok": true
 },
 "Monte Carlo Sisteron - St. Geniez": {
  "lat": 44.2347386,
  "lon": 6.0064018,
  "rotDeg": 267.9,
  "mirror": "x",
  "medianM": 2.4,
  "p90M": 5.3,
  "ok": true
 },
 "Monte Carlo Sommet de Turini": {
  "lat": 43.9661511,
  "lon": 7.3564906,
  "rotDeg": 267.0,
  "mirror": "x",
  "medianM": 1.7,
  "p90M": 2.8,
  "ok": true
 },
 "Monte Carlo St. Geniez - Mézien": {
  "lat": 44.2347386,
  "lon": 6.0064018,
  "rotDeg": 267.9,
  "mirror": "x",
  "medianM": 2.2,
  "p90M": 5.7,
  "ok": true
 },
 "Monte Carlo St. Geniez - Sisteron": {
  "lat": 44.2347386,
  "lon": 6.0064018,
  "rotDeg": 267.9,
  "mirror": "x",
  "medianM": 2.3,
  "p90M": 5.3,
  "ok": true
 },
 "Monte Carlo Turini - Peïra Cava": {
  "lat": 43.9661511,
  "lon": 7.3564906,
  "rotDeg": 267.0,
  "mirror": "x",
  "medianM": 1.9,
  "p90M": 3.6,
  "ok": true
 },
 "Monte Carlo Turini Descente": {
  "lat": 43.9661511,
  "lon": 7.3564906,
  "rotDeg": 267.0,
  "mirror": "x",
  "medianM": 2.0,
  "p90M": 4.4,
  "ok": true
 },
 "Monte Carlo Turini Montée": {
  "lat": 43.9661511,
  "lon": 7.3564906,
  "rotDeg": 267.0,
  "mirror": "x",
  "medianM": 2.0,
  "p90M": 4.4,
  "ok": true
 },
 "Wales Afon Bidno": {
  "lat": 52.4645644,
  "lon": -3.7050868,
  "rotDeg": 269.6,
  "mirror": "x",
  "medianM": 9.5,
  "p90M": 28.8,
  "ok": true
 },
 "Wales Afon Biga": {
  "lat": 52.4807874,
  "lon": -3.7002606,
  "rotDeg": 271.9,
  "mirror": "x",
  "medianM": 4.2,
  "p90M": 10.2,
  "ok": true
 },
 "Wales Banc Gwyn": {
  "lat": 52.4807874,
  "lon": -3.7002606,
  "rotDeg": 271.9,
  "mirror": "x",
  "medianM": 4.0,
  "p90M": 10.5,
  "ok": true
 },
 "Wales Cwmbiga": {
  "lat": 52.4807874,
  "lon": -3.7002606,
  "rotDeg": 271.9,
  "mirror": "x",
  "medianM": 4.3,
  "p90M": 10.4,
  "ok": true
 },
 "Wales Fedw Fain": {
  "lat": 52.4807874,
  "lon": -3.7002606,
  "rotDeg": 271.9,
  "mirror": "x",
  "medianM": 4.3,
  "p90M": 10.0,
  "ok": true
 },
 "Wales Hafren Forest": {
  "lat": 52.4807874,
  "lon": -3.7002606,
  "rotDeg": 271.9,
  "mirror": "x",
  "medianM": 4.4,
  "p90M": 10.2,
  "ok": true
 },
 "Wales Ospreys": {
  "lat": 52.4807874,
  "lon": -3.7002606,
  "rotDeg": 271.9,
  "mirror": "x",
  "medianM": 4.1,
  "p90M": 10.5,
  "ok": true
 },
 "Wales Severn": {
  "lat": 52.4645644,
  "lon": -3.7050868,
  "rotDeg": 269.6,
  "mirror": "x",
  "medianM": 10.1,
  "p90M": 29.5,
  "ok": true
 },
 // Sweden (the game 0.7) and Lousã (a community stage): fitted to OpenStreetMap roads by tools/gamefiles/geo, 24 Nov 2026
 "Portugal (Hattori Rally) Lousã": {"lat": 40.1509334, "lon": -8.160222, "rotDeg": 100.0, "mirror": "x", "medianM": 1.9, "p90M": 3.1, "ok": true},
  // Neyte's Rallye du Touquet stages (community stages, IGN data): their centre lines, from the stages' own files, fitted to
  // OpenStreetMap roads (tools/gamefiles/geo/fit_line.py). Named as the game's telemetry does: 32 characters. His pack of
  // five, v0.3.8, 22 Dec 2026 (Camiers' is the old version's, 16 Dec: the same road in the same place, 1.4 m apart).
  "Rallye du Touquet Frencq - Wideh": {"lat": 50.5769898, "lon": 1.6778428, "rotDeg": 180.98, "mirror": "x", "medianM": 3.6, "p90M": 6.3, "ok": true},
  "Rallye du Touquet Bernieulles -": {"lat": 50.5689484, "lon": 1.7710533, "rotDeg": 180.93, "mirror": "x", "medianM": 2.2, "p90M": 6.1, "ok": true},
  "Rallye du Touquet Camiers - Long": {"lat": 50.5636044, "lon": 1.6812888, "rotDeg": 181.0, "mirror": "x", "medianM": 3.3, "p90M": 7.7, "ok": true},
  "Rallye du Touquet Verlincthun -": {"lat": 50.6113112, "lon": 1.7023435, "rotDeg": 181.0, "mirror": "x", "medianM": 3.0, "p90M": 6.0, "ok": true},
  "Rallye du Touquet Verchocq - Erg": {"lat": 50.5719468, "lon": 2.0078347, "rotDeg": 180.72, "mirror": "x", "medianM": 2.5, "p90M": 4.9, "ok": true},
  // ... and the sixth, from his v0.5 (26 Dec 2026)
  "Rallye du Touquet Lebiez - Créqu": {"lat": 50.4795958, "lon": 2.015197, "rotDeg": 180.78, "mirror": "x", "medianM": 2.3, "p90M": 8.0, "ok": true},
  // ... and the two of his v0.8 (2 Jan 2027)
  "Rallye du Touquet Bimont - Embry": {"lat": 50.5076657, "lon": 1.9386613, "rotDeg": 180.7, "mirror": "x", "medianM": 2.7, "p90M": 7.3, "ok": true},
  "Rallye du Touquet Aix-en-Issart": {"lat": 50.4848422, "lon": 1.8927119, "rotDeg": 180.72, "mirror": "x", "medianM": 4.3, "p90M": 7.9, "ok": true},
  // ... Seby31's Créquy (the game calls it "Créquy (2025)") and Albert Palahí's Tossa de Mar - Sant Feliu, the same way
  "Rallye du Touquet Créquy (2025)": {"lat": 50.5033859, "lon": 2.0365312, "rotDeg": 45.16, "mirror": "x", "medianM": 3.4, "p90M": 9.9, "ok": true},
  "Costa Brava Rally Tram Nord": {"lat": 41.7578287, "lon": 2.9877449, "rotDeg": 180.04, "mirror": "x", "medianM": 1.7, "p90M": 2.8, "ok": true},
  // ... his full Tossa (24 Dec 2026): the demo's road and place, all six stages on it; and his Semetín
  "Costa Brava Les 365 Corbes": {"lat": 41.7578287, "lon": 2.9877449, "rotDeg": 180.04, "mirror": "x", "medianM": 1.7, "p90M": 2.8, "ok": true},
  "Costa Brava Invers": {"lat": 41.7578287, "lon": 2.9877449, "rotDeg": 180.04, "mirror": "x", "medianM": 1.7, "p90M": 2.8, "ok": true},
  "Costa Brava Tram Nord": {"lat": 41.7578287, "lon": 2.9877449, "rotDeg": 180.04, "mirror": "x", "medianM": 1.7, "p90M": 2.8, "ok": true},
  "Costa Brava Penya-segats": {"lat": 41.7578287, "lon": 2.9877449, "rotDeg": 180.04, "mirror": "x", "medianM": 1.7, "p90M": 2.8, "ok": true},
  "Costa Brava Tram Sud": {"lat": 41.7578287, "lon": 2.9877449, "rotDeg": 180.04, "mirror": "x", "medianM": 1.7, "p90M": 2.8, "ok": true},
  "Costa Brava Pujada de Tossa": {"lat": 41.7578287, "lon": 2.9877449, "rotDeg": 180.04, "mirror": "x", "medianM": 1.7, "p90M": 2.8, "ok": true},
  "Barum Czech Rally Zlín Tam": {"lat": 49.337577, "lon": 17.9219671, "rotDeg": 177.76, "mirror": "x", "medianM": 2.7, "p90M": 7.0, "ok": true},
  "Barum Czech Rally Zlín Zpět": {"lat": 49.337577, "lon": 17.9219671, "rotDeg": 177.76, "mirror": "x", "medianM": 2.7, "p90M": 7.0, "ok": true},
  // ... JAnVi Sim Tech's demo: each place's whole road fitted (11 to 16 km, in the files), its stages the demo's 1.5 km of it
  "JAnVi Stages Fafe": {"lat": 41.4768851, "lon": -8.0873479, "rotDeg": 179.46, "mirror": "x", "medianM": 1.8, "p90M": 3.2, "ok": true},
  "JAnVi Stages Ruivães – Vila Pouc": {"lat": 41.4768851, "lon": -8.0873479, "rotDeg": 179.46, "mirror": "x", "medianM": 1.8, "p90M": 3.2, "ok": true},
  "JAnVi Stages Salto da Pedreira": {"lat": 41.4768851, "lon": -8.0873479, "rotDeg": 179.46, "mirror": "x", "medianM": 1.8, "p90M": 3.2, "ok": true},
  "JAnVi Stages Confurco – Malhadou": {"lat": 41.4768851, "lon": -8.0873479, "rotDeg": 179.46, "mirror": "x", "medianM": 1.8, "p90M": 3.2, "ok": true},
  "JAnVi Stages Bassacutena": {"lat": 41.1116043, "lon": 9.3323103, "rotDeg": 179.79, "mirror": "x", "medianM": 2.0, "p90M": 3.2, "ok": true},
  "JAnVi Stages Bassacutena Sud": {"lat": 41.1116043, "lon": 9.3323103, "rotDeg": 179.79, "mirror": "x", "medianM": 2.0, "p90M": 3.2, "ok": true},
  "JAnVi Stages Bassacutena Nord": {"lat": 41.1116043, "lon": 9.3323103, "rotDeg": 179.79, "mirror": "x", "medianM": 2.0, "p90M": 3.2, "ok": true},
  "JAnVi Stages Bessenay - St-Laure": {"lat": 45.7751421, "lon": 4.4928354, "rotDeg": 178.93, "mirror": "x", "medianM": 1.5, "p90M": 2.5, "ok": true},
  "JAnVi Stages Bessenay - Montrott": {"lat": 45.7751421, "lon": 4.4928354, "rotDeg": 178.93, "mirror": "x", "medianM": 1.5, "p90M": 2.5, "ok": true},
  "JAnVi Stages Montrottier - St-La": {"lat": 45.7751421, "lon": 4.4928354, "rotDeg": 178.93, "mirror": "x", "medianM": 1.5, "p90M": 2.5, "ok": true},
  "JAnVi Stages Ouninpohja": {"lat": 61.7530755, "lon": 24.9979033, "rotDeg": 181.79, "mirror": "x", "medianM": 3.2, "p90M": 10.6, "ok": true},
  "JAnVi Stages Yellow House Jump": {"lat": 61.7530755, "lon": 24.9979033, "rotDeg": 181.79, "mirror": "x", "medianM": 3.2, "p90M": 10.6, "ok": true},
  // ... Balti Racing's Fafe and Ouninpohja, the same way (22 Dec 2026): each one road, all its stages on it
  "World: Portugal Full": {"lat": 41.4817606, "lon": -8.0932559, "rotDeg": 180.05, "mirror": "x", "medianM": 1.5, "p90M": 2.4, "ok": true},
  "World: Portugal Full Reverse": {"lat": 41.4817606, "lon": -8.0932559, "rotDeg": 180.05, "mirror": "x", "medianM": 1.5, "p90M": 2.4, "ok": true},
  "World: Portugal Short 1": {"lat": 41.4817606, "lon": -8.0932559, "rotDeg": 180.05, "mirror": "x", "medianM": 1.5, "p90M": 2.4, "ok": true},
  "World: Portugal Short 1 Reverse": {"lat": 41.4817606, "lon": -8.0932559, "rotDeg": 180.05, "mirror": "x", "medianM": 1.5, "p90M": 2.4, "ok": true},
  "World: Portugal Short 2": {"lat": 41.4817606, "lon": -8.0932559, "rotDeg": 180.05, "mirror": "x", "medianM": 1.5, "p90M": 2.4, "ok": true},
  "World: Portugal Short 2 Reverse": {"lat": 41.4817606, "lon": -8.0932559, "rotDeg": 180.05, "mirror": "x", "medianM": 1.5, "p90M": 2.4, "ok": true},
  "World: Finland Full": {"lat": 61.7842944, "lon": 25.0112003, "rotDeg": 179.99, "mirror": "x", "medianM": 3.8, "p90M": 7.9, "ok": true},
  "World: Finland Full Reverse": {"lat": 61.7842944, "lon": 25.0112003, "rotDeg": 179.99, "mirror": "x", "medianM": 3.8, "p90M": 7.9, "ok": true},
  "World: Finland Half 1": {"lat": 61.7842944, "lon": 25.0112003, "rotDeg": 179.99, "mirror": "x", "medianM": 3.8, "p90M": 7.9, "ok": true},
  "World: Finland Half 1 Reverse": {"lat": 61.7842944, "lon": 25.0112003, "rotDeg": 179.99, "mirror": "x", "medianM": 3.8, "p90M": 7.9, "ok": true},
  "World: Finland Half 2": {"lat": 61.7842944, "lon": 25.0112003, "rotDeg": 179.99, "mirror": "x", "medianM": 3.8, "p90M": 7.9, "ok": true},
  "World: Finland Half 2 Reverse": {"lat": 61.7842944, "lon": 25.0112003, "rotDeg": 179.99, "mirror": "x", "medianM": 3.8, "p90M": 7.9, "ok": true},
  "World: Finland Short 1": {"lat": 61.7842944, "lon": 25.0112003, "rotDeg": 179.99, "mirror": "x", "medianM": 3.8, "p90M": 7.9, "ok": true},
  "World: Finland Short 1 Reverse": {"lat": 61.7842944, "lon": 25.0112003, "rotDeg": 179.99, "mirror": "x", "medianM": 3.8, "p90M": 7.9, "ok": true},
  "World: Finland Short 2": {"lat": 61.7842944, "lon": 25.0112003, "rotDeg": 179.99, "mirror": "x", "medianM": 3.8, "p90M": 7.9, "ok": true},
  "World: Finland Short 2 Reverse": {"lat": 61.7842944, "lon": 25.0112003, "rotDeg": 179.99, "mirror": "x", "medianM": 3.8, "p90M": 7.9, "ok": true},
  "World: Finland Short 3": {"lat": 61.7842944, "lon": 25.0112003, "rotDeg": 179.99, "mirror": "x", "medianM": 3.8, "p90M": 7.9, "ok": true},
  "World: Finland Short 3 Reverse": {"lat": 61.7842944, "lon": 25.0112003, "rotDeg": 179.99, "mirror": "x", "medianM": 3.8, "p90M": 7.9, "ok": true},
  "World: Finland Short 4": {"lat": 61.7842944, "lon": 25.0112003, "rotDeg": 179.99, "mirror": "x", "medianM": 3.8, "p90M": 7.9, "ok": true},
  "World: Finland Short 4 Reverse": {"lat": 61.7842944, "lon": 25.0112003, "rotDeg": 179.99, "mirror": "x", "medianM": 3.8, "p90M": 7.9, "ok": true},
  // ... and Lari Hoppula's Laukaa
  "Finland Laukaa": {"lat": 62.3794193, "lon": 25.979937, "rotDeg": 180.88, "mirror": "x", "medianM": 3.2, "p90M": 7.5, "ok": true},
  // ... and generaljudas' Kuri Bush (Contour, 25 Dec 2026), on Otago's real road. (Its maker's other three
  // aren't on the map: El Habal and Pánuco are Welsh forest roads scaled and changed, 18 m and more off, and the Hairpin Test is drawn by hand)
  "Contour Stages Kuri Bush - Deser": {"lat": -45.9865344, "lon": 170.230679, "rotDeg": 326.9, "mirror": "x", "medianM": 2.5, "p90M": 8.2, "ok": true},
  // PF track creator's Fafe (25 Dec 2026): not fitted, worked out: the kit's own map grid (EPSG:3763) and where its builder puts
  // it (tools/gamefiles/kit_routes.py); Lousã done the same way comes within 1.1 m of its fit above
  "Portugal - PEC de Fafe Fafe": {"lat": 41.4789952, "lon": -8.080551, "rotDeg": 155.0, "mirror": "x", "medianM": 1.0, "p90M": 1.0, "ok": true},
  // vbrdjgreg's Macinaggio - Centuri in Cap Corse (25 Dec 2026), on its real road
  "Giraglia 2006 Macinaggio - Centu": {"lat": 42.96968, "lon": 9.4156505, "rotDeg": 173.4, "mirror": "x", "medianM": 2.3, "p90M": 7.4, "ok": true},
  // SKNN's RP24 Szuter (25 Dec 2026, its version 4): fitted by its last 10 km, the Olecko stage (median 2 m). From 5 km on it is on
  // the real roads (within 14 m but for a stretch before 6 km); the first 5 km are the maker's own road, beside them: hence the 90 %.
  // realFromKm / realP90M: where the real road starts, and the 90 % of that part alone
  "RP24 Szuter RP24 Szuter": {"lat": 53.9882658, "lon": 22.4751952, "rotDeg": 350.77, "mirror": "x", "medianM": 3.6, "p90M": 140.9, "realFromKm": 5, "realP90M": 7.4, "ok": true},
  // ... and its version 5, under its new name (26 Dec 2026): the same road
  "RALLY POLAND 24 Olecko": {"lat": 53.9882658, "lon": 22.4751952, "rotDeg": 350.77, "mirror": "x", "medianM": 3.6, "p90M": 140.9, "realFromKm": 5, "realP90M": 7.4, "ok": true},
  // ... and Marcin Steblej's in Poland (tools/gamefiles/tcacr_routes.py, geo/fit_line.py)
  "Goworów Goworów": {"lat": 50.1486999, "lon": 16.7446485, "rotDeg": 122.98, "mirror": "x", "medianM": 1.6, "p90M": 2.4, "ok": true},
  "Goworów Gravel Goworów Gravel": {"lat": 50.1486999, "lon": 16.7446485, "rotDeg": 122.98, "mirror": "x", "medianM": 1.6, "p90M": 2.4, "ok": true},   // (the same road, on gravel)
  "Goworów Snow Goworów Snow": {"lat": 50.1487035, "lon": 16.7446266, "rotDeg": 122.98, "mirror": "x", "medianM": 1.6, "p90M": 2.4, "ok": true},
  "Spalona Spalona": {"lat": 50.2878862, "lon": 16.5366398, "rotDeg": 95.99, "mirror": "x", "medianM": 2.1, "p90M": 4.2, "ok": true},
  "Spalona 1983 Spalona 1983": {"lat": 50.2878858, "lon": 16.5366391, "rotDeg": 95.99, "mirror": "x", "medianM": 2.1, "p90M": 4.2, "ok": true},
  // Oxmod's Thiérache S1 (a community stage, IGN data: Braye-en-Thiérache - Harcigny): its route from the stage's own files
  // (tools/gamefiles/community_routes.py) fitted to OpenStreetMap roads (tools/gamefiles/geo/fit_community.py), 25 Nov 2026.
  // (Chemin des Érables is made up: its map is the route alone.)
  "Thiérache S1": {"lat": 49.8088826, "lon": 3.9838069, "rotDeg": 104.3, "mirror": "x", "medianM": 1.8, "p90M": 3.0, "ok": true},
 "Sweden Gravendal": {"lat": 60.0473724, "lon": 14.4083517, "rotDeg": 270.5, "mirror": "x", "medianM": 3.5, "p90M": 11.7, "ok": true},
 "Sweden Gravendal East": {"lat": 60.0473724, "lon": 14.4083517, "rotDeg": 270.5, "mirror": "x", "medianM": 2.6, "p90M": 5.9, "ok": true},
 "Sweden Gravendal West": {"lat": 60.0473724, "lon": 14.4083517, "rotDeg": 270.5, "mirror": "x", "medianM": 5.0, "p90M": 13.2, "ok": true},
 "Sweden Ransbysätter": {"lat": 60.0422147, "lon": 13.3309976, "rotDeg": 271.5, "mirror": "x", "medianM": 4.5, "p90M": 11.3, "ok": true},
 "Sweden Ransbysätter East": {"lat": 60.0422147, "lon": 13.3309976, "rotDeg": 271.5, "mirror": "x", "medianM": 4.1, "p90M": 13.1, "ok": true},
 "Sweden Ransbysätter South": {"lat": 60.0422147, "lon": 13.3309976, "rotDeg": 271.5, "mirror": "x", "medianM": 3.8, "p90M": 9.4, "ok": true},
 "Sweden Ransbysätter West": {"lat": 60.0422147, "lon": 13.3309976, "rotDeg": 271.5, "mirror": "x", "medianM": 3.8, "p90M": 8.4, "ok": true},
 "Sweden Vargåsvägen": {"lat": 60.0422147, "lon": 13.3309976, "rotDeg": 271.5, "mirror": "x", "medianM": 4.4, "p90M": 11.6, "ok": true},
 "Sweden Vargåsvägen East": {"lat": 60.0422147, "lon": 13.3309976, "rotDeg": 271.5, "mirror": "x", "medianM": 4.4, "p90M": 13.1, "ok": true},
 "Sweden Vargåsvägen South": {"lat": 60.0422147, "lon": 13.3309976, "rotDeg": 271.5, "mirror": "x", "medianM": 3.8, "p90M": 9.3, "ok": true},
 "Sweden Vargåsvägen West": {"lat": 60.0422147, "lon": 13.3309976, "rotDeg": 271.5, "mirror": "x", "medianM": 3.8, "p90M": 8.4, "ok": true},
 "Sweden Yxtjärnshöjden": {"lat": 60.0473724, "lon": 14.4083517, "rotDeg": 270.5, "mirror": "x", "medianM": 3.4, "p90M": 11.6, "ok": true},
 "Sweden Yxtjärnshöjden East": {"lat": 60.0473724, "lon": 14.4083517, "rotDeg": 270.5, "mirror": "x", "medianM": 2.7, "p90M": 5.9, "ok": true},
 "Sweden Yxtjärnshöjden West": {"lat": 60.0473724, "lon": 14.4083517, "rotDeg": 270.5, "mirror": "x", "medianM": 4.8, "p90M": 13.5, "ok": true},
};
