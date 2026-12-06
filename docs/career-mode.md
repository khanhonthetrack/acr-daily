# CAREER: a pro team career, online only (design, 2026-12-06)

A design, not built. Nothing of it is in the app or on the server yet. It joins two sets of ideas:

- **The pro team idea:** drive for a team with a limited budget, and manage the car's repairs.
- **Locke's chapter** (LockeFactory's ACR Daily guide, *Feature Guide 11: ACR Dailyの可能性と今後*): a multiplayer
  career; promotion and relegation by season (下剋上方式, "upset" classes: a class you hold for a season, like a licence);
  driver licences by car category; grassroots events that become **sanctioned** (公認) from their settings and their
  number of **finishers**; trophies on the driver page ("トロフィーおじさん"); REMIX stages with a limited **practice time**
  and then one counted run; a 12-round season, one location a week; organizers and broadcasters as careers too; and a
  pyramid with a world championship at its top (**WRSC**, World Rally Sim Championship, his working name).

## The idea in one line

You run a small rally team. Prize money and sponsors pay for entries, cars and repairs, and every metre you crash
comes out of the budget. Season by season you move up divisions and licences toward the WRSC. Money never buys pace,
only **access** (entries, a car of a higher class) and **condition** (a repaired car).

## Pillars

1. **Bring the car home.** The game's damage model is the economy. A flat-out stage that ends in a tree costs more than
   the time lost. Drivers manage risk over a season, not only over a stage.
2. **Money never buys pace.** Every car of a class is the game's own car, with the same setup options. The budget buys
   entries, cars and repairs. It never buys practice time, a setup or a stat.
3. **Seasons, not single runs.** Divisions change only at the end of a season (Locke: changing class after every event
   would make a class worth nothing). A season is 12 weekly rounds, about 3 months.
4. **Several roads up.** You can climb through the official ladder, through sanctioned community championships, or
   both. You don't have to climb at all: a licence opens classes but never forces you out of the old car you like.
5. **Online only, server-authoritative.** The career lives on the server: the budget, the cars and each car's
   condition. The app is a terminal to it. Nothing about a career is kept or decided on the PC.
6. **Built from what exists.** A career round is a league event (`leagues.js`), driven as a Rally Weekend like any
   other. The car's condition is the finish-line car the mod already reads and keeps (`car-state` branch). Licence
   tests are REMIX stages. The final is a live rally on WATCH TV.

## What a player sees

**CAREER** is a tab in the app (`ig_career.py`) and a page on the website (`/career`, `/career/<steamId>`):

```
 CAREER · Season 3 · Round 7/12: Wales (Hafren)          Division 3 · NATIONAL      Licence: NATIONAL (B)
 ┌─────────────────────────────┐  ┌─────────────────────────────┐  ┌───────────────────────────────┐
 │ TEAM  Kestrel Rallysport    │  │ GARAGE                      │  │ THIS ROUND                    │
 │ Budget        € 41 300      │  │ Peugeot 208 Rally4  (#1)    │  │ 5 SS · 52 km · gravel         │
 │ Next entry    €  2 000      │  │  Condition  78 %   ▓▓▓▓▓▓░░ │  │ Recce left  24:10 of 30:00    │
 │ Sponsors   Brisa Oils (2/3) │  │  Suspension FL  41 % ⚠      │  │ Opens Fri 00:00 · closes Thu  │
 │ Season pos   P9 of 64       │  │  Gearbox        88 %        │  │ Promotion zone: P1-P13        │
 │ [LEDGER]                    │  │ [WORKSHOP]  [MARKET]        │  │ [RECCE]   [DRIVE]             │
 └─────────────────────────────┘  └─────────────────────────────┘  └───────────────────────────────┘
```

The week's loop:

1. **Workshop** (between rounds): the car comes back as it finished the last round. Repair part by part, all of it, or
   run some damage and save the money. Suspension at 41 % on a gravel round is a gamble: mechanical failures are on.
2. **Recce** (optional): practice the round's stages, on a clock (below).
3. **Drive** the round: a multi-stage Rally Weekend with the game's own service parks. Every repair the crew makes at a
   service park is billed.
4. **Results:** prize money by place, sponsor objectives paid, season points, and the bill.
5. **Season end:** promotion and relegation, licence points counted, trophies kept.

## The team and the budget

### The team

A career is a **team**. A driver who starts alone is a one-driver privateer team. An ACR Daily team (`/teams`) can
enter instead as a **Pro Team**:

| | |
|---|---|
| Drivers | 1 to 3 drivers enter the season for it. Each has their own car and their own season standings. |
| Principal | The team's captain, or one of its managers (`team_members.role`), runs the budget: buys cars, signs sponsors, approves repairs. **The principal need not drive.** That gives a place to players who enjoy running a team more than driving it. |
| Shared budget | One budget for the team. A teammate's crash is everyone's problem: that is the pro team idea. |
| Team standings | Each division has team standings beside the drivers' (the best two cars each round: `teamscore.js`'s count *best*, as team cups use it). |
| Transfers | Only between seasons. A driver leaving takes no money and no car. |

### Money

**Team budget, in € (play money).** It is a currency of its own, apart from **credits**, and the two never convert.
Credits are earned and spent on looks and wagers. If credits bought budget, money from the wager daily would buy
careers; if budget bought credits, careers would be farmed for credits (`shop.js`: "nothing is sold for money"). The
€ is drawn so the bills read like a real team's; it is never bought.

A ledger as for credits (`career_ledger`): each line an amount, a kind and what it was for, shown in full on the team
page. Nothing changes a budget except a ledger line written by the server.

**Coming in:**

| Source | |
|---|---|
| Start grant | €60 000 and a car (below), once per Steam account, ever. |
| Prize money | Each round, by place in the division; more higher up. Every finisher gets something, so finishing pays. |
| Sponsors | Contracts signed at the start of a season (below). |
| Season bonus | By final place in the division; doubled for a title. |
| The dailies | A stipend for finishing the free daily (SS1): €1 000 a day, at most 5 a week. It ties the career to the daily habit without making the dailies a farm. |

**Going out:**

| Cost | |
|---|---|
| Entry fee | Per round, by division (D4 free, D3 €2 000, D2 €5 000, D1 paid by the series). |
| Repairs | At service parks during a round, and in the workshop between rounds (below). |
| Cars | Bought new or used, sold at half price (below). |

Example numbers to start from, tuned once real seasons run:

| Division | Entry | P1 | P10 | Each finisher | Season P1 |
|---|---|---|---|---|---|
| D4 Rookie | free | €8 000 | €2 500 | €1 000 | €20 000 |
| D3 National | €2 000 | €15 000 | €5 000 | €1 500 | €40 000 |
| D2 Continental | €5 000 | €30 000 | €10 000 | €2 500 | €80 000 |
| D1 WRSC | paid | €60 000 | €20 000 | €5 000 | €200 000 |

### Cars

The 18 cars of the game (`CATALOG.md`) form the garage. A team owns cars; each owned car is a row
(`career_cars`) with its **condition** (the whole car as the mod reads it at the finish line: 27 parts' life points,
the tyres, the windscreen cracks; `league_entries.car_state` on the `car-state` branch), its kilometres and its history.

| Class | Cars | New | Repair factor |
|---|---|---|---|
| Rally4 | 208 Rally4 | €60 000 | 1.0 |
| H3 | GTA 1300 Junior, Mini Cooper S, Fulvia HF | €40 000 | 0.8 |
| H2 | 124 Abarth, A110 1.8 | €70 000 | 1.0 |
| H1 | Stratos, 131 Abarth, Quattro Gr.4 | €110 000 | 1.5 |
| Group A | 306 Maxi (K11), Delta Integrale, Impreza S3 (A8) | €120 000 to €150 000 | 1.8 |
| Rally2 | Polo GTI R5, i20 Rally2, Fabia RS Rally2 | €200 000 | 2.5 |
| Group B | 037 Evo 2 | €260 000 | 3.5 |
| WR | 206 WRC, Xsara WRC | €350 000 | 5.0 |

- **First car:** the 208 Rally4 or one H3 historic, the player's pick.
- **Used cars:** the market lists cars other teams sold, at 70 % of new, **as they are**: their condition and
  kilometres come with them. A tired used Rally2 is a real choice against a fresh Rally4.
- **Selling:** at 50 % of new, less what it would cost to repair. A car is never lost: one written off (below)
  stays in the garage as a wreck worth its parts.
- **A car's class is the event's class:** a round for Rally2 takes only the team's Rally2 cars.

### Repairs: the core of it

The mod reads every part's life points (`drive.lua`, as the Service Park's repair screen shows them) and can put a
whole car back into the game (`car-state`: the windscreen cracks and the repair screen carried). So:

- **The car carries over.** A round starts with the car exactly as the workshop left it. The app takes the car from the
  server at DRIVE and the mod puts it into the game before the first stage. Damage not repaired is driven.
- **Service parks are billed.** Inside a round the game's own service parks work as always: the game's repair time
  limits what the crew can do. The mod reads the car going in and coming out, and the server bills the difference.
  Fixing everything you can in 30 minutes can cost more than the round pays.
- **The workshop** (between rounds, website or app): each part, its state ("Light damage", "Heavy damage"... the game's
  own words) and its price to put right. Repair all, repair one part, or none. No time limit, only money.
- **Price of a part** = (1 − life) × the part's base cost × the class's repair factor. A big crash in a Rally4 costs
  around €15 000; the same in a WRC car about €75 000. The part costs follow the game's own split (engine, gearbox,
  suspension corners, body panels, radiator...), set in a table on the server (`careercosts.js`).
- **Written off:** a car whose chassis or engine is below a floor can't start a round until it is rebuilt at 60 % of
  new. That is rare, and expensive on purpose.
- **Tyres:** each round includes the tyres the game gives at the service parks. Tyres charged per set come later, once
  it is known whether the game lets the app limit the sets (open question below).

The damage rules of career events are fixed: **Hardcore Mode** (the game's: damage, wear, failures and penalties at
Realistic). `docs/hardcore-and-assists.md` has its save offsets and the design shelved on 2026-10-09; the career
brings it back. With damage off the budget would mean nothing.

### Running out of money

Nobody is locked out:

- **D4 is free to enter** and always pays its finishers. A team can drive its way back with a battered car.
- **A series loan:** when a team cannot pay a round's entry or make its car start, the series lends it a Rally4 for the
  round and keeps half its prize money. A loan car's damage is billed like any other.
- **No debt.** The budget never goes below zero: a repair the team can't pay simply isn't made.

### Sponsors

At the start of each season the team is offered contracts and signs up to one main and two minor sponsors. Each has
objectives that the server checks from the results:

| Kind | Example | Pays |
|---|---|---|
| Per round | "Finish every stage" · "Top 10 on gravel" · "Repairs under €5 000" | per round met |
| Season | "Finish in the top half" · "Beat Kestrel Rallysport" · "Win a round in Wales" | at season end |
| Risky | "Podium in 3 rounds" (pays big, and breaks the contract if missed by round 8) | big, or nothing |

The offers follow the team's division and last season (a promoted rookie gets better offers). A sponsor's name and logo
could go on the team's livery (`liveries.js`), as looks only.

## Divisions: promotion and relegation (下剋上)

The official **Career Championship** runs in divisions, each a championship of its own with its own standings:

| | |
|---|---|
| D4 Rookie | Anyone; where every career starts. Rally4 and H3. |
| D3 National | Rally4, H2, Group A K11. |
| D2 Continental | Rally2, H1, Group A A8. |
| D1 WRSC | WR and Rally2, Group B as its own class. A fixed field (40 to start). |

- **Season:** 12 rounds, one a week (Friday 00:00 UTC to the next, as the official leagues' plans already run,
  `officialleagues.js`), each a 4 to 6 stage rally on one location. Then two weeks off for the market and contracts.
- **Promotion and relegation:** the top 20 % of each division go up, the bottom 20 % down (D1: the top 10 of D2 come up,
  the bottom 10 of D1 go down). Only drivers who drove 8 rounds or more count; the others stay where they were.
- **Your division is a title you hold.** It shows by your name on the timing sheets all season ("D2"), as a licence
  would, and changes only at season end.
- **Sizes follow the numbers:** rally drivers don't share a road, so a division can hold any number of drivers. A
  division splits by region (Europe, Americas, Asia-Pacific) once it holds more than ~200, and only then. With few
  drivers there are fewer divisions: the top one is always WRSC.
- **First season of a driver who comes rated:** they start in D4 but may enter D3 straight away if their daily rating
  (`rating.js`) is in the top third. The career doesn't make fast drivers grind.

## Licences

A licence says what you have done, as a real one does. It opens car classes and the divisions above. It isn't a
rating: you earn it by finishing, not by beating others.

| Licence | How | Opens |
|---|---|---|
| ROOKIE (D) | A career started | Rally4, H3 |
| NATIONAL (C) | 6 finished rounds or sanctioned events + the C test | H2, Group A K11; D3 |
| INTERNATIONAL (B) | 15 finishes, 3 in the top half of their field + the B test | Rally2, H1, Group A A8; D2 |
| WORLD (A) | 30 finishes, a season in D2 + the A test | WR, Group B; D1 |

- **The test** is a REMIX stage (a seed nobody has driven, `remix.py`): one run, with a target time from the class's
  reference (107 % of the median of the top ten drivers' times on the same seed in that class), clean (no respawn).
  Because the stage is new to everyone, the test measures reading a road, not knowing one. Failed: try again after
  24 hours, on a new seed.
- **A licence is kept**, but the classes above ROOKIE need **2 finishes a season** to stay active (Locke: places at the
  top should come free again for new drivers). An inactive licence comes back with one finish.
- **Group B is its own line:** a WORLD licence opens it, or an INTERNATIONAL one + 5 finishes in H1, as an older
  driver's road up.
- **Lower classes stay open.** An A licence still drives H3. Multi-class rallies (`leagues.js` already has classes
  and divisions within an event) show class standings and the overall one, as a real rally does.

## Recce: limited practice, then one run

From Locke's chapter: a practice clock before a one-shot run, so the skill is using a short practice well.

- Each round's stages are hidden until the driver asks for them (`hidden.js` / `event_reveals`, as now). From that
  moment the driver has a **recce clock**: e.g. 30 minutes of driving for the round's stages.
- Recce runs are driven in the round's own Rally Weekend set-up as practice. The app counts the time the car moves on
  that stage's route (`app.game_mode` tells practice from the counted run). A restart does not give the time back.
- Then the counted runs: each stage once, in order, with the service parks.
- **The weak spot:** REMIX stages are built on the player's PC from a seed, and the remixer is open source, so a
  player could build a seed and practise without the app. Two limits: the seed is only given at the reveal, and the
  counted run must start within **48 hours of the reveal**. That leaves a window, not a season of secret practice.
  Rounds on the game's own stages have no such problem but reward knowing them; a season mixes both.
- The recce clock is the same for everyone and **cannot be bought**.

## Sanctioned events: the grassroots road up

Any rally or championship made by players (`/rallies/new`, community organizers' leagues) becomes **sanctioned** if
**its settings and its results** meet the rules. Nobody reviews it by hand. The server checks it when it closes:

| Rule | Example threshold |
|---|---|
| Size | 8+ stages (a rally) or 4+ rounds and 12+ stages (a championship) |
| Settings | Hardcore Mode (damage, wear, failures, penalties at Realistic); restarts a DNF (already the leagues' rule) |
| **Finishers** | **30+ finishers** (not entries: Locke's point; entries are easy to fake, finishers aren't) |
| Field | Finishers from 3+ different teams; the organizer's own team at most half |

A sanctioned event:

- gives **licence finishes** to its finishers, and **career points** by place, scaled by the field's size and
  rating;
- shows a **SANCTIONED** mark on its page and in the RALLIES list, which gives organizers a reason to grow a field;
- counts for the organizer's record.
- **Pays no €.** Money comes only from official rounds, so an organizer and friends can't make money from nothing.

A sanctioned **championship** (4+ rounds, 30+ drivers who finished 3+ rounds) sends its champion to D2 for the next
season, or to D1 if it has 100+ such drivers. That is the road up from a club that never touches the official ladder.

## Trophies, clubs and organizers

- **Trophy cabinet** on the driver page (`driverpages.js`): every win, podium and season title, in the official
  divisions, in any league's seasons and in cups, each with its event and date. Locke's "trophy uncle": a small trophy
  from a club's monthly event, kept on the shelf.
- **Clubs keep their own world:** a league's seasons, points and divisions already exist; a league's own classes
  (divisions, handicaps) stay apart from the career's. The cabinet only collects their trophies.
- **Organizer record** on the organizer's page: events run, drivers who finished them, sanctioned events, and a
  trophy for the 10th, 50th and 100th event. Locke: what grows a scene is more organizers, not more events.

## The WRSC: the top

- **D1 is the WRSC:** ACR Daily's own world championship, run by the series (an official league, `officialleagues.js`).
- Its rounds run in the open week like the others. **The final round is live:** a set date, a start order, everyone on
  the road in turn, as RANKED's sessions already run (`liverallies.js`, `livetickets.js`), shown on **WATCH TV** with the
  booth's commentary.
- **The booth gets the career's stories:** title fights, promotion battles, a team down to its last € after Wales
  ("that's the sound of money leaving", Locke's favourite line from the booth). `commentator.py` gets each driver's
  season, division and budget mood as material.
- **Human commentators:** an organizer can name a commentator for a live round, who drives nothing and talks over the
  TV feed (pictures, timing and standings stay automatic). Locke: the machine can do it all, but people who want to
  call a rally should get the chance.
- Later, with more drivers: regional finals that feed the WRSC (the national and continental steps of Locke's pyramid)
  by the same rules as the divisions.

## Online only: what that means

| | |
|---|---|
| The career on the server | The budget, the cars, their condition, the licences and the contracts are rows on the server, changed only by the server's own ledger lines. The app keeps nothing that counts. |
| A ticket to start | DRIVE on a career round asks the server for a signed **stage ticket** (signed as `livetickets.js` signs the live relay's): the car to put into the game (its condition) and its hash. No connection, no ticket, no counted stage. |
| The car checked | At each stage's start the mod reads the car and the app sends its hash with the start. A car that isn't the one the server gave (a repaired save, an edited file) makes the stage a DNF for review. |
| A finish without a connection | As now: a finished stage waits on disk and is sent when the app is back online (`apptime.js`'s rules). The next stage needs a new ticket, so a round can't be driven offline. |
| Game update breaks the mod | No mod, no car carried: career rounds **pause** (the week extended, no penalty) until the mod works again. The dailies go on as usual. |
| One career per Steam account | As the rating is: the Steam id is the identity. The start grant comes once, ever. |

## How it fits the code

| Part | Where |
|---|---|
| A round | A league event of an official league (`leagues.js`, `officialleagues.js`): Rally Weekend, stages, service parks, the retirement rule, stewards, seasons. Nothing new to drive it. |
| Career rows | `careers` (steam id, team, licence, division, season), `career_cars` (owner, car, condition, km), `career_ledger`, `career_contracts`, `career_seasons`. A migration; `server/src/career.js` (rules, prices), `careerapi.js`, `careerpages.js`. |
| The car carried | The `car-state` branch (the whole car at the finish line, kept per entry, restored for recovery) extended to put a team's car into a **new** rally, and to read the car at service park entry and exit. |
| Billing | `careercosts.js`: part costs × class factor; the bill from the car's snapshots, never a figure from the app. |
| Hardcore Mode | `docs/hardcore-and-assists.md`'s design, brought back for career events. |
| Licence tests | REMIX (`remix.py`, `hardcore.js` stage names) with a seed per test; references from the drivers' runs. |
| Sanctioned | A check when an event or season closes (the cron), writing the mark and the licence finishes. |
| In the app | `ig_career.py` (the CAREER tab, as `ig_ranked.py`), the workshop and the ledger; DRIVE as for any league event. |
| TV | `broadcast.js` / `commentator.py`: the career's material for the booth; live finals as ranked sessions. |

## Building it in steps

1. **Prove the car carries over.** With the `car-state` branch merged: put a stored car into a brand new Rally Weekend
   and check, in the game, that the parts, the windscreen and the repair screen come as stored; read the car at a
   service park's entry and exit. If this doesn't work, the repairs design changes (bills only, no carried damage).
2. **Season 0 (beta):** D4 only, one division, 6 rounds. The budget, one car, the workshop, the bills, prize money.
   Learn how much a season of real crashes costs and tune the numbers.
3. **Season 1:** D3 and D4 with promotion; sponsors; the used car market; Pro Teams.
4. **Licences and tests;** recce clocks on REMIX rounds.
5. **Sanctioned events,** the trophy cabinet and the organizer record.
6. **WRSC:** D1, the live final on WATCH TV, human commentators.

## Open questions (the owner's call)

- **Currency:** a separate € budget (this design) or careers paid in credits? This design keeps them apart (wager daily,
  farming).
- **Tyres:** can the app limit the tyre sets a driver takes at a service park, through the save? If so, tyres become a
  cost and a choice (gravel softs or hards for three stages?).
- **Pace of the economy:** one big crash should hurt but not end a season. The beta season's real bills set it.
- **Divisions by region** from the start, or one world ladder until it is crowded? This design waits for ~200 a division.
- **Can a Pro Team's principal be someone without a licence** (a manager who never drives)? This design says yes.
- **The name "WRSC"** is Locke's working name and close to the real championship's. A name of ACR Daily's own may be
  safer.
