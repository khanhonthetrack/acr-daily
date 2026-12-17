# What Assetto Corsa Rally offers

The game's stages, cars, weather and times, as its menus name them, up to its 0.7 update (Sweden and the two Lancia
Delta S4s). The server's copies are `server/src/stages.js` (stage names by the game's stage id), `server/src/cars.js`
and `server/src/conditions.js`.

## Stages: 5 rallies, 10 stages, 58 variants

| Rally | Stage | Variant | Length | Surface |
|---|---|---|---|---|
| Alsace | Vallée de Munster | 1 Vallée de Munster Descente | 10 km | Tarmac |
| | | 2 Vallée de Munster Montée | 10 km | Tarmac |
| | | 3 Forêt de Munster | 6 km | Tarmac |
| | | 4 Luttenbach près Munster | 7 km | Tarmac |
| | | 5 Col du petit Ballon | 5 km | Tarmac |
| | | 6 Sommet de Munster | 5 km | Tarmac |
| | Saverne | 1 Steigenbach | 8 km | Tarmac |
| | | 2 Forêt de Saverne | 9 km | Tarmac |
| | | 3 Obersteigen | 4 km | Tarmac |
| | | 4 La traversée de La Mossig | 4 km | Tarmac |
| Greece | Elatia | 1 Elatia - Zeli | 11 km | Gravel 85 / Tarmac 15 |
| | | 2 Zeli - Elatia | 11 km | Gravel 85 / Tarmac 15 |
| | | 3 Elatia | 4 km | Gravel |
| | | 4 Elatia Reverse | 6 km | Gravel |
| | | 5 Zeli | 5 km | Gravel 65 / Tarmac 35 |
| | | 6 Zeli Reverse | 5 km | Gravel 65 / Tarmac 35 |
| | Loutraki | 1 Loutraki - Aghii Theodori | 10 km | Gravel |
| | | 2 Aghii Theodori - Loutraki | 10 km | Gravel |
| | | 3 New Loutraki | 4 km | Gravel |
| | | 4 New Loutraki Reverse | 4 km | Gravel |
| | | 5 Aghii Theodori | 5 km | Gravel |
| | | 6 Aghii Theodori Reverse | 5 km | Gravel |
| Monte Carlo | Col de Turini | 1 La Bollène-Vésubie - Peïra Cava | 18 km | Tarmac |
| | | 2 Peïra Cava - La Bollène-Vésubie | 18 km | Tarmac |
| | | 3 La Bollène-Vésubie - Turini | 11 km | Tarmac |
| | | 4 Turini - La Bollène-Vésubie | 11 km | Tarmac |
| | | 5 Turini - Peïra Cava | 6 km | Tarmac |
| | | 6 Peïra Cava - Turini | 6 km | Tarmac |
| | | 7 Pra d'Alart | 5 km | Tarmac |
| | | 8 Sommet de Turini | 5 km | Tarmac |
| | Sisteron | 1 Sisteron - St. Geniez | 13 km | Tarmac |
| | | 2 St. Geniez - Sisteron | 13 km | Tarmac |
| | | 3 Sisteron - Mézien | 7 km | Tarmac |
| | | 4 Mézien - Sisteron | 7 km | Tarmac |
| | | 5 Mézien - St. Geniez | 5 km | Tarmac |
| | | 6 St. Geniez - Mézien | 5 km | Tarmac |
| Sweden | Vargasen | Vargåsvägen | 19 km | Snow |
| | | Ransbysätter | 19 km | Snow |
| | | Vargåsvägen East | 12 km | Snow |
| | | Ransbysätter East | 12 km | Snow |
| | | Vargåsvägen West | 12 km | Snow |
| | | Ransbysätter West | 12 km | Snow |
| | | Vargåsvägen South | 11 km | Snow |
| | | Ransbysätter South | 11 km | Snow |
| | Fredriksberg | Yxtjärnshöjden | 12 km | Snow |
| | | Gravendal | 12 km | Snow |
| | | Yxtjärnshöjden West | 7 km | Snow |
| | | Gravendal West | 7 km | Snow |
| | | Yxtjärnshöjden East | 6 km | Snow |
| | | Gravendal East | 6 km | Snow |
| Wales | Hafren North | 1 Cwmbiga - Afon Biga | 11 km | Gravel |
| | | 2 Afon Biga - Cwmbiga | 11 km | Gravel |
| | | 3 Cwmbiga - Fedw Fain | 6 km | Gravel |
| | | 4 Fedw Fain - Cwmbiga | 6 km | Gravel |
| | | 5 Banc Gwyn - Afon Biga | 5 km | Gravel |
| | | 6 Afon Biga - Banc Gwyn | 5 km | Gravel |
| | Hafren South | 1 Afon Bidno - Severn | 4 km | Gravel |
| | | 2 Severn - Afon Bidno | 4 km | Gravel |

The lengths are the menus' (Sweden's are the driven routes', rounded). The telemetry reports a shorter name, such as
"Wales Afon Bidno" for Afon Bidno - Severn, and in the player's language, so each stage is matched by the game's stage
id (`AlsaceS4SaverneFullForward` and so on), which the save carries.

## Cars: 20

| Menu name | Year | Group | Class |
|---|---|---|---|
| Alfa Romeo GTA 1300 Junior | 1972 | Group 2/4 | H3 |
| Mini Cooper S | 1964 | Group 2/4 | H3 |
| Lancia Fulvia Coupé HF | 1970 | Group 2/4 | H3 |
| Fiat 124 Abarth Rally 16V | 1974 | Group 2/4 | H2 |
| Alpine A110 1.8 | 1973 | Group 2/4 | H2 |
| Lancia Stratos HF | 1976 | Group 2/4 | H1 |
| Fiat 131 Abarth | 1976 | Group 2/4 | H1 |
| Audi Quattro Gr.4 | 1981 | Group 2/4 | H1 |
| Lancia Rally 037 Evoluzione 2 | 1984 | Group B | B2 |
| Lancia Delta S4 | | Group B | B1 |
| Lancia Delta S4 Evo2 Italtecnica | | Group S | S |
| Lancia Delta Integrale Evoluzione | 1992 | Group A | A8 EVO2 |
| Subaru Impreza S3 | 1993 | Group A | A8 EVO3 |
| Peugeot 306 II Maxi | 1997 | Group A | K11 |
| Peugeot 206 WRC | 1999 | Group WR | WR EVO1 |
| Citroën Xsara WRC | 2003 | Group WR | WR EVO2 |
| Volkswagen Polo GTI R5 | 2018 | Group R | Rally2/R5 |
| Hyundai i20 Rally2 | 2021 | Group R | Rally2/R5 |
| Škoda Fabia RS Rally2 | 2022 | Group R | Rally2/R5 |
| Peugeot 208 Rally4 | 2020 | Group R | Rally4 |

The telemetry reports both Delta S4s as "Lancia Delta S4"; which one was driven is read from the save's car id.

## Weather and time

- Start time: 00:00 to 23:30 in 30-minute steps. Time speed: fixed (0×), realistic (1×), accelerated (2×), fast (10×),
  very fast (25×), unrealistic (60×). ACR Daily always uses fixed, so everyone drives in the same light.
- Weather, in menu order: Clear, Light Clouds, Clouds, Light Fog, Fog, Light Rain, Rain, Storm, Light Snow, Snow, Snow
  Blizzard, Random. Every rally offers the whole list. A Rally Weekend stage can also turn to another weather during
  the stage (the game's dynamic weather).
- Track condition: starting road wetness, snow level and grip level.

Which weather comes up how often on each rally in the dailies is ACR Daily's choice (`RALLY_WEATHER` in
`server/src/conditions.js`): snow only in Monte Carlo, Wales and Sweden, and never rain in Sweden.
