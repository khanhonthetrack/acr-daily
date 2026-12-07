# CAREER

A driver's career in ACR Daily: championships season after season, from Rookie to World, with money to manage
between them. Built on what is there already: the licences (CAREER › LICENCES, `server/src/licences.js`), ACR Daily's
official leagues (`server/src/officialleagues.js`), the events (`server/src/leaguesapi.js`) and the team budget's
Service Park (`server/src/teambudget.js`, the game mod's `drive.lua service_tick`).

Switched on by `CAREER_FROM` (wrangler.toml, the first day; empty = off: no championships made, no API), with
migration 0075. Hidden for now, like the licences: the website's `/career` pages are linked from nowhere and kept out of search
engines (`/career`: the ladder, the season, standings, the money, sponsors and teams, the signed-in driver's career;
`/career/licences`: the licences); the app's CAREER tab is on the test-build branch only until it is released. While
it is off, the app's CAREER pages say it opens soon (the API answers 404) and LICENCES stays open.

Server: `server/src/careerdata.js` (the rules and numbers, no database), `server/src/career.js` (the database, the
cron, the API), `server/src/careerhooks.js` (the event hooks: the start, each stage, the Service Park, the app's
budget), `server/src/careerpage.js` (the website). App: `client/acr_daily/career.py` (its data),
`client/acr_daily/ig_careerpages.py` (the pages), `client/acr_daily/ig_career.py` (the tab, LICENCES).

## The year

| | |
|---|---|
| A year | 4 seasons of 13 weeks (91 days), from `CAREER_EPOCH` (Monday 7 December 2026, 00:00 UTC). |
| Seasons | Named by the weather they get: **Winter** (December to early March), **Spring**, **Summer**, **Autumn**, and the year most of them falls in: *Winter 2027*, *Spring 2027*... |
| A week | Monday 00:00 UTC to the next Monday. |
| Rounds | One a week in every championship: rounds 1 to 12, then round 13, the **Season Finale** (a stage more, longer roads, double prize money). Each round is open its whole week. |
| The season's end | The last Monday: the standings are final, prize money paid, drivers promoted and relegated, contracts end; the new season starts at once. |

Every championship of a tier drives the same rally each week (the same stages, drawn by the server, hidden until
DRIVE), so the Modern and Historic drivers can compare. Where: each season has its own rotation of the game's five
rallies, as the real calendar would (Winter: Monte Carlo and Sweden in the snow; Summer: Greece and Alsace; no snow
outside Winter but in Sweden).

## The ladder

Five tiers, the licences' five. Each tier has two championships, one **Modern** and one **Historic**; a driver
races one of their tier's (and may change to the other at any time: the points stay where they were won).

| Tier | Licence to get in | Modern | Historic |
|---|---|---|---|
| Rookie | none | Junior Rally Cup · Rally4 (Peugeot 208) | Historic Trophy · H3 (Mini, Fulvia, Alfa GTA) |
| Club | Club | Kit Car Cup · K11 (Peugeot 306 Maxi) | Classic Club Series · H2 (Alpine A110, Fiat 124) |
| National | National | National Rally2 · Rally2 (Polo, i20, Fabia) | National Historic · H1 (Stratos, 131, Quattro Gr4) |
| Continental | Continental | Group A Masters · A8 (Delta Integrale, Impreza S3) | Group B Trophy · B (037, Delta S4) |
| World | World | World Rally Series · WR (206 WRC, Xsara WRC) | Group S Legends · S (Delta S4 Evo2) |

Each championship is an official league of ACR Daily's (`leagues.career` = its key, e.g. `rookie-m`), unlisted:
the career puts its drivers in it. Its rounds are its events, its season one of the league's seasons.

### A round

| Tier | Stages | Days | Service parks | Most km | Damage, wear, failures | Penalties |
|---|---|---|---|---|---|---|
| Rookie | 3 | 1 | before SS1 | 22 | light, light, off | light |
| Club | 4 | 1 | before SS1, SS3 | 32 | severe, light, off | light |
| National | 5 | 1 | before SS1, SS3 | 45 | severe, light, off | realistic |
| Continental | 6 | 2 | each morning | 62 | realistic, severe, light | realistic |
| World | 8 | 2 | each morning and midday | 90 | realistic, realistic, light | realistic |

The Finale has one stage more and about a third more km. Alsace and Wales have only two roads each: a round there has
6 stages at most (the server draws one stage fewer until the roads fit). The Finales are where the whole round fits
(Monte Carlo, Greece). Respawn is on everywhere (with its penalty). The stages and their weather are hidden until a
driver's DRIVE; the results show as they come in.

### Points, promotion, relegation

- Points: 25-18-15-12-10-8-6-4-2-1, then 1 for every other finisher; the Power Stage (the last) 3-2-1. The best 9 of
  the 13 rounds count.
- At the season's end, of the drivers who started 4 rounds or more in their championship:
  - the **top 20 %** (at least one: the champion) go **up** a tier, if they hold the next tier's licence. Without it the
    promotion waits for them until the end of the next season: earned in its first four weeks, they move up at once;
    later, at that season's end.
  - the **bottom 15 %** go **down** (not from Rookie).
- A driver may step down a tier at any time (no money back for anything).
- World's top three are the season's legends: a place in the hall of fame on the website.

## Money

Career money is euros, a currency of its own: it is never ACR Daily's credits, can't be bought, sent or cashed.

A new career starts with **€35,000**. Everything below is scaled by the tier: Rookie ×1, Club ×2, National ×4,
Continental ×8, World ×16 (the *M* below).

### What comes in

| | |
|---|---|
| Start money | €400 × M for finishing a round. |
| Prize money | A round's purse, €6,000 × M (Finale ×2), 25-18-15-12-10-8-6-4-2 % to the top nine. A small field gets less: × (0.4 + 0.06 a finisher), at most × 1 (10 finishers). |
| The season | Top five of a championship: €10,000 / 6,000 / 4,000 / 2,500 / 1,500 × M. Promoted: €10,000 × the new tier's M. |
| Sponsors | A retainer each round started, a bonus for each round's objective met, a bonus for the season's goal (below). |
| A team | A season's budget to spend, a salary, bonuses (below). |
| Jobs | This week's three side jobs in the rest of ACR Daily (below). |
| Licences | €150 × M the first gold on each licence test, €4,000 × M a licence (M of the licence's tier), once each. |

### What goes out

| | |
|---|---|
| Entry fee | €500 × M a round (Finale ×1.5), paid as SS1 starts. |
| Service parks | €50 × M a minute of the game's mechanics. The game's own repair screen offers only the repairs the money left buys (the mod sets its time; at most 60 minutes). Paid as the car leaves the park. |
| Garage repairs | Between rallies, any part put back to new: €8 × M a point of the part's life × the part's weight (engine 3, gearbox 2, radiator 1, the rest 1). Not repaired, the car starts the next rally as it ended the last one: the damage is put back on it in the first Service Park (its repair there by the minute). |
| Recovery | €300 × M for a DNF (the truck that fetches the car). |
| Crew | **Privateer** (nothing, full prices), **Semi-pro** (€250 × M a round: service ×0.75, garage −15 %), **Works crew** (€600 × M a round: service ×0.5, garage −30 %). |
| Insurance | €200 × M a round: 75 % of every garage bill above €150 × M paid by the insurer. |
| Cars | Bought new, bought used (60 % of the price, worn: engine and gearbox 70 to 90 %), or rented (6 % of the price each round started). Sold: up to 80 % of what was paid, less for a worn or old car. |

Money below zero is an overdraft, down to −€4,000 × M, with 4 % of it charged every week. Under that, no new entry
until there is money again: the jobs and the licences always pay, and a car can be sold.

### Cars

| Car | New |
|---|---|
| Mini Cooper S · Alfa GTA 1300 · Lancia Fulvia HF | €14,000 · €16,000 · €18,000 |
| Peugeot 208 Rally4 | €26,000 |
| Fiat 124 Abarth · Alpine A110 | €34,000 · €38,000 |
| Peugeot 306 Maxi | €52,000 |
| Fiat 131 Abarth · Lancia Stratos · Audi Quattro Gr4 | €62,000 · €78,000 · €84,000 |
| VW Polo GTI R5 · Hyundai i20 N · Škoda Fabia RS | €95,000 · €110,000 · €115,000 |
| Lancia Delta Integrale Evo · Subaru Impreza S3 | €150,000 · €160,000 |
| Lancia 037 Evo2 · Lancia Delta S4 | €220,000 · €260,000 |
| Peugeot 206 WRC · Citroën Xsara WRC | €380,000 · €440,000 |
| Lancia Delta S4 Evo2 | €520,000 |

A driver owns any number of cars and races one (the **active** car, of their championship's classes). Each keeps
its condition (every part's life, as the game had it at its last finish line), its km and its rounds.

### Sponsors

Thirteen companies (made up), each with a personality: what it pays for. A driver gets three offers a season (more
when a slot is free at week 7), from the sponsors of their tier their reputation reaches; slots: Rookie 1, Club and
National 2, Continental and World 3. A contract runs to the season's end; released early, it pays nothing more.

| Sponsor | Each round | The season's goal |
|---|---|---|
| Kestrel Fuels | top 5 | top 3 in the championship |
| Halden Insurance | finish with no part under 80 % | no DNF in 8 rounds or more |
| Nordlys Tyres | top 3 on snow or gravel | 3 such podiums |
| Bramble Coffee | finish | 10 rounds finished |
| Ferrovia Logistics | each stage won (3 at most) | 10 stage wins |
| Copperline Telecom | better than the round before | higher than last season |
| Atlas Brakes | finish without a penalty | 6 such rounds |
| Vireo Energy | top 3 on the Power Stage | 4 such rounds |
| Marlow Watches | within 5 % of the winner | 5 such rounds |
| Granite Bank | (a big retainer) | top 3 in the championship |
| Pinewood Outdoor | top 5 on gravel | 4 such rounds |
| Riviera Motors | top 5 on tarmac | 4 such rounds |
| Northwind Air | beat your rival (the driver just above you in the standings as the round opened) | 5 rivals beaten |

### Teams (the manufacturers' budget)

Twelve teams (made up), each running one make's cars. A team offers a driver who has shown something (reputation,
last season's place) a contract for the rest of the season:

- **Supported**: you drive your own car of the team's make; the team gives you a season's budget (€15,000 × M) that
  pays your entries, service, garage, crew and insurance first, and €1,000 × M for each podium. Its target: the top
  half of the championship.
- **Works**: the team lends you a new car of its make (returned at the season's end); a budget of €25,000 × M, a
  salary of €800 × M each round finished, and a quarter of the budget left at the season's end as a bonus. Its target:
  the top 3. Each round it sets a challenge too (beat a rival make's best driver, a podium, a stage win), €700 × M.

Over the budget, the rest is the driver's. A target missed: the team doesn't come back next season (and reputation
suffers); met: it offers again.

| Team | Make | Team | Make |
|---|---|---|---|
| Arden Rally Team | Peugeot | Torino Corse | Lancia |
| Bohemia Motorsport | Škoda | Mirafiori Rally Club | Fiat |
| Hanseatic Racing | Volkswagen | Danube Rally Team | Audi |
| Han River Motorsport | Hyundai | Pleiades Motorsport | Subaru |
| Chevron Rally | Citroën | Dieppe Classic | Alpine |
| Mayfair Minis | Mini | Portello Historic | Alfa Romeo |

### Jobs

Each week, three side jobs for every driver of a tier (the same three), paid as soon as they are done (checked when the
CAREER page loads and by the cron). From: finish 3 dailies; a daily in the top half; a time in this week's time trial;
a licence gold; a REMIX finished; a CODRIVER run finished; a sanctioned event finished. €250 to €500 × M each.

### Reputation

Earned round by round (a start, a finish, a podium, a win, stage wins, sponsors' objectives met, promotion) and lost
(a DNF, relegation, a team's target missed). It opens the better sponsors and the teams: *Unknown* (0), *Promising*
(25), *Respected* (75), *Star* (150), *Legend* (300).

## Sanctioned events

A Community organizer's rally or championship round can be **sanctioned** for a tier (`POST /api/career/sanction`:
on the website's event page, a box for its organizer while CAREER is on, `GET /api/career/sanction?eventId=`; taken
back until it opens): it must not have opened yet, have damage on, the tier's cars (one of its championships'
classes) and at least the tier's stages. It shows as SANCTIONED on the app's CAREER › CALENDAR. For the career drivers of that tier who drive
it, it is part of their career: their active car, an entry fee the organizer sets (0 to €1,000 × M), the Service Park
by the minute, the car's damage in and out; and a prize: 80 % of the career drivers' fees and ACR Daily's €2,000 × M
(from 4 career finishers), 40-25-15-10-6-4 % to the top six career drivers. No championship points; reputation.
Other drivers drive it as any event.

## In the game

A career round is an event like any other: DRIVE (on CAREER's page, or in RALLIES) sets it up with the active car
(the app picks it: another car isn't taken), and the car's damage goes on it in SS1's Service Park, where the game's
repair screen has only the minutes the money buys. Leaving the park, the minutes used are paid. At the last finish
line (or a retirement) the car's damage is what the car keeps for the next rally.

## The app

CAREER's pages: **HQ** (the driver's card, this week's round with DRIVE, where they stand, the news), **CALENDAR**
(the season's 13 rounds, sanctioned events, this week's jobs), **STANDINGS** (the championship, the promotion and
relegation places), **GARAGE** (the cars, each part's life, repairs, the dealer), **DEALS** (sponsors and teams: offers,
contracts, objectives), **FINANCES** (the money, the season's in and out, crew and insurance), **LICENCES**.

## Not in this build

- ACR Daily's official LIVE career events (a monthly showdown at a set hour, through `server/src/liverallies.js`).
- An AI field to race against when few drivers are in a championship.
- Staff with skills, parts development.
