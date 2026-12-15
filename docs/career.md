# Licences and career

CAREER in the game has two parts. **LICENCE** is open: 75 short tests from Rookie to World. **ROAD TO PRO**, the career
itself (seasons, championships, money, cars, sponsors and teams), is built but not switched on yet: its tile in the
game says it's coming soon.

## Licences

Five licences, Rookie, Club, National, Continental and World, with 15 tests each: three in each of the game's five
countries. Each test teaches one thing (braking before a corner, listening to the notes, hairpins, crests, weight
transfer, snow, rain, the Scandinavian flick...), with its own car, conditions and a short stage made for it. They get
longer and harder up the ladder: gold times run from about 15 seconds in Rookie to 90 seconds in World, in faster cars
and worse weather.

| | |
|---|---|
| The stage | Built on your PC by ACR Remixer from a road written as pace notes (`100 R1 80 L1 tightens 80`), placed between the start and the finish of one of the game's stages, so the surface, trees and scenery are the real stage's. The same notes make the same stage on every PC. |
| Timing | The game's own clock, from the start line (a standing start) to the finish line. |
| Driving it | A Single Rally Stage. Drive a test as often as you like: RESTART after the finish for another go. Your best time goes on the test's board. |
| Rules | The dailies' settings. A run with a respawn doesn't count. Driving aids are up to you. Not rated, no credits. |
| Medals | Each test has a model time for a quick driver. Gold is within 4 % of it, silver within 14 %, bronze within 38 %. |
| A licence | A medal (bronze or better) on all 15 of its tests. Gold on all 15 is the gold licence. Your licence shows on your profile, in the game and on the website. |

All 75 tests are open to everyone; a licence still needs a medal on each of its own tests.

In the game: CAREER › LICENCE. Pick a test to see what it teaches, its stage, the medal times and your best (the
OBJECTIVE tab) or its board (LEADERBOARD). The first DRIVE on a test builds its stage (a minute or two) and restarts
the game with it. On the website, `/licences` shows the same: every test with its road drawn from the notes, its medal
times and its board.

Code: `server/src/licences.js` (the tests, medals and boards), `licencespage.js`, `licencemap.js` (the road drawn from
the notes); `client/acr_daily/licences.py`, `ig_career.py`, `licencemap.py`.

## Road to Pro

A driver's career: championships season after season, from Rookie to World, with money to manage between them. It
reuses what's already there: the licences, official championships, events and the team budget's paid service parks.

It's switched on with `CAREER_FROM` in `wrangler.toml` (the first day; empty means off, and `GET /api/career` answers
404). While it's off, the website's `/career` page says it's coming soon and is linked from nowhere.

Code: `server/src/careerdata.js` (the rules and numbers, no database), `career.js` (the database, the cron, the API),
`careerauction.js` (the auction house), `careerhooks.js` (the hooks into an event: the start, each stage, the service
park), `careersides.js` (side events), `careerpage.js` (the website), `careerart.js` (logos); in the app
`career.py`, `ig_careerpages.py`, `ig_career.py` and the logos in `careerart/`, drawn by `tools/career_art/render.cjs`.
Every sponsor, team and championship is made up, with original logos and OFL fonts.

### The year

| | |
|---|---|
| A year | Four seasons of 13 weeks, counted from `CAREER_EPOCH` (Monday 7 December 2026, 00:00 UTC). |
| Seasons | Named by their weather and the year most of them falls in: *Winter 2027*, *Spring 2027*... |
| Rallies | Five a season, the championship's rounds. Each opens on a Monday (weeks 1, 4, 7, 10 and 12) and stays open two weeks. The fifth is the **Season Finale**: entry and prize money × 1.5. |
| Off weeks | Weeks 3, 6 and 9 have the side events (below). No points. |
| Season's end | The last Monday: standings final, prize money paid, drivers promoted and relegated, contracts end, and the new season starts at once. |

Every season visits each of the five countries once, in an order that turns with the seasons. Snow comes only in
winter and in Sweden.

### The ladder

Five tiers, matching the five licences. Each tier has a **Modern** and a **Historic** championship. A driver races
one of their tier's two and can switch at any time (points stay where they were won).

| Tier | Licence needed | Modern | Historic |
|---|---|---|---|
| Rookie | none | Junior Rally Cup: Rally4 (Peugeot 208) | Historic Trophy: H3 (Mini, Fulvia, Alfa GTA) |
| Club | Club | Kit Car Cup: K11 (Peugeot 306 Maxi) | Classic Club Series: H2 (Alpine A110, Fiat 124) |
| National | National | National Rally2: Rally2 (Polo, i20, Fabia) | National Historic: H1 (Stratos, 131, Quattro Gr4) |
| Continental | Continental | Group A Masters: A8 (Delta Integrale, Impreza S3) | Group B Trophy: B (037, Delta S4) |
| World | World | World Rally Series: WR (206 WRC, Xsara WRC) | Group S Legends: S (Delta S4 Evo2) |

Each championship is an unlisted official league (`leagues.career` holds its key, e.g. `rookie-m`). The career puts
its drivers in it.

A career starts with the Rookie licence: without it, START sends the driver to LICENCE.

### A rally: one route for every tier

As in the real world championship, where WRC, WRC2 and WRC3 share the roads, a rally is one route for everyone:
**20 stages over three days**, each day a loop driven twice (morning and afternoon) with a service park before each
loop. The server draws ten roads of the country. Every tier starts at SS1; the higher the tier, the further it goes.

| Tier | Stages |
|---|---|
| Rookie | SS1-SS8 (day 1) |
| Club | SS1-SS12 (and day 2's morning) |
| National | SS1-SS16 (days 1 and 2) |
| Continental | SS1-SS18 (and day 3's morning) |
| World | SS1-SS20 (all three days) |

Every career event is driven in the game's **Hardcore Mode with no respawn**: damage, wear, failures and penalties at
Realistic, and a car that can't go on is retired. Each tier's last stage is its **Power Stage**. Stages and weather stay
hidden until a driver's DRIVE.

### Points, promotion and relegation

- WRC points, 25-18-15-12-10-8-6-4-2-1, and 5-4-3-2-1 on the Power Stage. Every rally counts.
- At the season's end, among drivers who started at least three rallies in their championship, the **top 20 %** go up
  a tier (at least one: the champion) if they hold the next licence. Without it the promotion waits until the end of
  the next season: earn the licence in its first four weeks and you move up at once. The **bottom 15 %** go down (not
  from Rookie).
- A driver can step down a tier at any time.
- World's top three join the website's hall of fame.

### Money

Career money is euros, a currency of its own. It isn't ACR Daily's credits and can't be bought, sent or cashed out.
A new career starts with **€35,000**. Amounts scale with the tier: Rookie × 1, Club × 2, National × 4, Continental × 8,
World × 16 (the *M* below).

**Coming in**

| | |
|---|---|
| Start money | €1,000 × M for finishing a rally. |
| Prize money | A rally's purse is €15,000 × M (Finale × 1.5), paid 25-18-15-12-10-8-6-4-2 % to the top nine. A small field gets less: × (0.4 + 0.06 per finisher), at most × 1. |
| End of season | Top five of a championship: €15,000 / 9,000 / 6,000 / 4,000 / 2,500 × M. Promotion: €10,000 × the new tier's M. |
| Sponsors | A retainer for each rally started, a bonus for each rally objective met, and one for the season's goal. |
| Teams | A season's budget, a salary and bonuses. |
| Jobs | The week's three side jobs elsewhere in ACR Daily. |
| Licences | €150 × M for the first gold on a test, €4,000 × M for a licence, €3,000 × M for a gold licence (M of the licence's tier), once each. |
| Selling cars | At the auction house, or to the house straight away for 60 % of the guide price. |

**Going out**

| | |
|---|---|
| Entry fee | €1,200 × M a rally (Finale × 1.5), paid as SS1 starts. |
| Service parks | €50 × M per minute of the game's mechanics. The game's repair screen only offers what the money left can buy. Paid as the car leaves the park. |
| Garage repairs | Between rallies, any part back to new: €8 × M per point of the part's life × its weight (engine 3, gearbox 2, others 1). An unrepaired car starts the next rally as it ended the last. |
| Recovery | €500 × M for a DNF. |
| Crew | **Privateer** (free, full prices), **Semi-pro** (€500 × M a rally: service × 0.75, garage −15 %), **Works crew** (€1,200 × M a rally: service × 0.5, garage −30 %). |
| Insurance | €450 × M a rally: the insurer pays 75 % of every garage bill above €150 × M. |
| Cars | Bought new, won at auction, or rented (10 % of the price for each rally started). |

Money below zero is an overdraft, down to −€6,000 × M, charged 4 % a week. Below that, no new entries until there's
money again: jobs and licences always pay, and a car can be sold.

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

A driver can own any number of cars and races one (the **active** car, of their championship's classes). Each car
keeps its condition (every part's life, as at its last finish line), its kilometres, its rallies and its story,
whoever owns it next.

**The dealer** sells new cars in a numbered run each season (Rookie cars 40, Club 30, National 20, Continental 12,
World 8). When a run is sold out, it's gone until next season. The dealer also rents.

**The auction house** is where used cars change hands as they are. A car's guide price is its new price less its age
and the cost of putting it back to new, plus a premium for its story (a rally win, a podium, an ex-works car); a wreck
is still worth 10 % of new.

- A seller lists a car for 24, 48 or 72 hours with an optional reserve, three lots at most at once. A lot can be
  withdrawn while it has no bids.
- Bids rise in steps of €250 (€500 from €10,000, €1,000 from €50,000, €2,500 from €200,000). The top bid is held from
  the bidder's money until they're outbid. A bid in the last five minutes extends the close by five minutes.
- At the close, the top bid at or above the reserve buys the car; the seller gets it less the house's 5 %.
- The house buys any car at once for 60 % of its guide price, and puts up two lots of its own per tier each week. A
  works team's lent cars go to auction when the contract ends.

### Sponsors

Thirteen made-up companies, each paying for something different. A driver gets three offers a season from the
sponsors their reputation reaches, more if a slot opens up by week 7. Slots: Rookie 1, Club and National 2,
Continental and World 3. A contract runs to the season's end.

| Sponsor | Each rally | The season's goal |
|---|---|---|
| Kestrel Fuels | top 5 | top 3 in the championship |
| Halden Insurance | finish with no part under 80 % | no DNF in at least 4 rallies |
| Nordlys Tyres | top 3 on snow or gravel | 2 such podiums |
| Bramble Coffee | finish | all 5 rallies finished |
| Ferrovia Logistics | each stage won (3 at most) | 8 stage wins |
| Copperline Telecom | better than the rally before | higher than last season |
| Atlas Brakes | finish without a penalty | 4 such rallies |
| Vireo Energy | top 3 on the Power Stage | 3 such rallies |
| Marlow Watches | within 5 % of the winner | 3 such rallies |
| Granite Bank | (a big retainer) | top 3 in the championship |
| Pinewood Outdoor | top 5 on gravel | 2 such rallies |
| Riviera Motors | top 5 on tarmac | 2 such rallies |
| Northwind Air | beat your rival (the driver just above you when the rally opened) | 3 rivals beaten |

### Teams

Twelve made-up teams, each running one make. A team offers a contract for the rest of the season to a driver who has
shown something (reputation, last season's place):

- **Supported**: you drive your own car of the team's make. The team gives a season's budget (€20,000 × M) that pays
  your entries, service, garage, crew and insurance first, and €2,500 × M per podium. Target: the top half.
- **Works**: the team lends you a new car of its make, with a budget of €35,000 × M, a salary of €2,000 × M per rally
  finished, a quarter of whatever budget is left at the end, and a challenge each rally (€1,750 × M). Target: the top 3.

Miss the target and the team doesn't come back next season, and your reputation suffers.

| Team | Make | Team | Make |
|---|---|---|---|
| Arden Rally Team | Peugeot | Torino Corse | Lancia |
| Bohemia Motorsport | Škoda | Mirafiori Rally Club | Fiat |
| Hanseatic Racing | Volkswagen | Danube Rally Team | Audi |
| Han River Motorsport | Hyundai | Pleiades Motorsport | Subaru |
| Chevron Rally | Citroën | Dieppe Classic | Alpine |
| Mayfair Minis | Mini | Portello Historic | Alfa Romeo |

### Jobs and reputation

Each week every driver of a tier gets the same three side jobs, paid as soon as they're done: finish three dailies, a
daily in the top half, a time in this week's time trial, a licence gold, a REMIX finished, a CODRIVER run finished, a
sanctioned event finished. €250 to €500 × M each.

Reputation is earned rally by rally (starts, finishes, podiums, wins, stage wins, sponsor objectives, promotion) and
lost (DNFs, relegation, a missed team target). It opens better sponsors and teams: *Unknown* (0), *Promising* (25),
*Respected* (75), *Star* (150), *Legend* (300).

### Side events

Each off week has one of three single-player events, open from its Monday to the next, and one of the three weeks also
has the **Weekend Friendly**. All are driven in the active career car under the career's rules (Hardcore, no respawn,
damage carried in and out, paid service, a DNF's recovery truck), with no entry fee and no championship points. Pay
below is Rookie's; multiply by M.

| Event | What | Pays | Reputation |
|---|---|---|---|
| **Test Day** | 3 stages on the next rally's roads | €350 a stage finished, €600 more for a car back with no part under 80 % | +3 |
| **Fan Show** | 2 short stages on the last rally's roads | €400 + €10 per reputation point (€1,500 at most), and €1,200 / €700 / €400 to the three fastest | +4, +2 more for the fastest |
| **Sponsor Day** | 3 stages hosted by a sponsor | €500, and that sponsor's offer for the rest of the season whatever your reputation | +3 |
| **Weekend Friendly** | 4 stages, live, one car at a time, on Saturday at 18:00 UTC and again on Sunday at 14:00 UTC; enter one of the two | €400 to finish, and €4,000 split 40-25-15-10-6-4 % | +4, +2 more for the winner |

A DNF in any of them costs two reputation points and the recovery truck.

### Sanctioned events

A Community organizer can have a rally or championship round **sanctioned** for a tier, from the event's page, before
it opens. It needs damage on, the tier's cars and at least half the tier's stages. For that tier's career drivers it
becomes part of their career: their active car, an entry fee the organizer sets (up to €1,000 × M), paid service and
carried damage, and a prize fund of 80 % of the career drivers' fees plus €2,000 × M from ACR Daily (with at least four
career finishers), paid 40-25-15-10-6-4 % to the top six. No championship points, but reputation. Everyone else drives
it as a normal event.

### In the game

A career rally is driven like any event: DRIVE (on CAREER's page or in RALLIES) sets it up with the active car, and the
car's damage goes back on it at SS1's service park, where the repair screen offers only the minutes your money buys.

What the car keeps for the next rally:

| What happened | What the car keeps |
|---|---|
| A stage finished | Its damage at the finish line (the mod records the car as it crosses the line). |
| Retired on a stage (stuck, the game closed or crashed, settings changed) | Each part's lowest life read on that stage. The recovery truck is paid. |
| A stage restarted (a DNF) | The same: a part's life only drops on a stage. |
| The app or PC gone during a stage | The last reading the app sent with its live position; at the close the entry is a DNF. |
| No reading at all | The car as its last finish line left it. |

CAREER's pages: **HQ** (your card, the rally open now with DRIVE and your part of the route, your car, this rally's
money, the news), **SEASON** (the five rallies, the side events, the route by tier, points, sanctioned events, this
week's jobs), **STANDINGS**, **GARAGE** (your cars, their condition and story, repairs), **DEALER**, **AUCTIONS**,
**DEALS** (sponsors and teams), **FINANCES** and **LICENCES**.

### The cron

`careerTick` runs every 10 minutes within the free plan's 50 database queries per run, shared with the site's other
jobs, so it does one heavy job per run: settle two rounds, end one championship's season, make one rally of the
season, or make one side event. Each job is a single batch led by a mark row in `career_marks`, so a run that's cut
short or runs twice never pays or creates anything twice.

### Not built yet

ACR Daily's own live career events, an AI field for thin championships, and staff with skills or parts development.
