# CAREER: a pro team career, online only (design, 2026-12-06)

A design, not built. It joins two sets of ideas:

- **The ProTeam championship** (branch `proteam`, `server/src/teambudget.js`, migration 0071): a league season where
  each team starts with the same credits (the championship's own, never ACR Daily's), pays each car's entry, and pays
  the service park repairs by the minute. The mod gives the park only the repair time the team can still pay for, so
  the game itself hides the repairs that don't fit. **The career's damage and repairs are that, as it is.**
- **Locke's chapter** (LockeFactory's ACR Daily guide, *Feature Guide 11: ACR Dailyの可能性と今後*): a multiplayer
  career; promotion and relegation by season (下剋上方式, "upset" classes: a class you hold for a season, like a licence);
  driver licences by car category; grassroots events that become **sanctioned** (公認) from their settings and their
  number of **finishers**; trophies on the driver page ("トロフィーおじさん"); REMIX stages with a limited **practice time**
  and then one counted run; a 12-round season, one location a week; organizers and broadcasters as careers too; and a
  pyramid with a world championship at its top (**WRSC**, World Rally Sim Championship, his working name).

What the career adds to the ProTeam championship: **money coming in** (prize money, sponsors), **a ladder** of
ProTeam championships (divisions with promotion and relegation), **licences**, **sanctioned** community events, and
the **WRSC** at the top.

## The idea in one line

You run a small rally team in a ProTeam championship. Every minute the mechanics spend on the car comes out of the
team's credits; prize money and sponsors put some back. Season by season the team moves up the divisions toward the
WRSC. Credits never buy pace: they buy **entries** (how many cars the team can run) and **repair time**.

## Pillars

1. **Bring the car home.** The game's damage model is the economy. A flat-out stage that ends in a tree costs repair
   minutes, and repair minutes cost the team's next entries. Drivers manage risk over a season, not only a stage.
2. **Credits never buy pace.** Every car of a class is the game's own car. Credits buy entries and repair time, never
   practice time, a setup or a stat.
3. **Seasons, not single runs.** Divisions change only at the end of a season (Locke: changing class after every event
   would make a class worth nothing). A season is 12 weekly rounds, about 3 months.
4. **Several roads up.** You can climb through the official ladder, through sanctioned community championships, or
   both. You don't have to climb at all: a licence opens classes but never forces you out of the old car you like.
5. **Online only, server-authoritative.** The credits, the entries, the repairs and the standings are rows on the
   server (`league_budget`, as ProTeam has them). The app is a terminal to it.
6. **Built from what exists.** A career division is a ProTeam season of an official league (`teambudget.js`,
   `officialleagues.js`); a round is a league event, driven as a Rally Weekend like any other. Licence tests are
   REMIX stages. The final is a live rally on WATCH TV.

## What a player sees

**CAREER** is a tab in the app (`ig_career.py`) and a page on the website (`/career`, `/career/<steamId>`):

```
 CAREER · Season 3 · Round 7/12: Wales (Hafren)          Division 3 · NATIONAL      Licence: NATIONAL (C)
 ┌───────────────────────────────┐  ┌──────────────────────────────┐  ┌───────────────────────────────┐
 │ TEAM  Kestrel Rallysport      │  │ THIS ROUND                   │  │ SEASON                        │
 │ Credits          41 300       │  │ 5 SS · 52 km · gravel        │  │ Drivers   P9 of 64            │
 │ Entry / car       2 000       │  │ Service: 2 parks             │  │ Team      P4 of 21            │
 │ Repairs           150 / min   │  │ Repair time you can buy: 30' │  │ Promotion zone: P1-P13        │
 │ Sponsors   Brisa Oils (2/3)   │  │ Recce left  24:10 of 30:00   │  │ Next: Greece (Elatia)         │
 │ [LEDGER]                      │  │ [RECCE]   [DRIVE]            │  │ [STANDINGS]                   │
 └───────────────────────────────┘  └──────────────────────────────┘  └───────────────────────────────┘
```

The week's loop:

1. **Recce** (optional): practise the round's stages, on a clock (below).
2. **Drive** the round: a multi-stage Rally Weekend. At each service park the repair screen offers only what the
   team's credits pay for (ProTeam's `service_budget`): fix the suspension, or keep the minutes for a teammate.
3. **Results:** prize money by place and sponsor objectives paid into the team's credits; season points.
4. **Season end:** promotion and relegation, licence finishes counted, trophies kept.

## The team and the credits

### The team

A career is a **team**, as in ProTeam (a league's teams, `leagueteams.js`, or ACR Daily's own `/teams`). A driver who
starts alone is a one-driver privateer team.

| | |
|---|---|
| Drivers | 1 to 3 drivers enter a season for it, each with their own entry and standings. |
| Principal | The team's captain or a manager (`team_members.role`) signs the sponsors and decides who drives which round when the credits run short. **The principal need not drive**: a place for players who like running a team more than driving. |
| Shared credits | One balance for the team, as ProTeam has it. A teammate's crash is everyone's problem. |
| Team standings | Each division has team standings beside the drivers' (`teamscore.js`'s count *best*: the best two cars each round). |
| Transfers | Only between seasons. A driver leaving takes nothing with them. |

### Credits: ProTeam's, plus money coming in

ProTeam as it is on the branch:

- each team starts the season with the same credits (`league_seasons.budget.start`);
- a car's entry is paid as its SS1 starts (`fee`); no credits, no start;
- repairs are paid by the minute the mechanics spend (`perMin`); the mod sets the park's available time to what the
  team can pay, and tells the server what was used (`POST /api/events/:id/repairs`);
- the staff can grant or fine credits, with a reason everyone sees (`kind = 'adjust'`).

A ProTeam season only spends: what a team has is what it started with. A career also **earns**, so a good season
shows on the balance and a bad one can be recovered. New kinds of `league_budget` rows, written by the server when an
event's results are final:

| Kind | |
|---|---|
| `prize` | By place in the round, for every finisher (finishing pays). More higher up the divisions. |
| `sponsor` | A sponsor objective met (below). |
| `stipend` | Finishing the free daily (SS1): a little, at most 5 a week. It ties the career to the daily habit without making the dailies a farm. |
| `allowance` | When a team can't pay one entry, the series pays it (at most twice a season), so a broke team still drives. |

Each division's season sets its own ProTeam numbers. Example numbers, tuned once a beta season has run:

| Division | Start | Entry / car | Repairs / min | Round P1 | Each finisher |
|---|---|---|---|---|---|
| D4 Rookie | 20 000 | free | 50 | 3 000 | 500 |
| D3 National | 40 000 | 2 000 | 150 | 6 000 | 800 |
| D2 Continental | 80 000 | 5 000 | 300 | 12 000 | 1 500 |
| D1 WRSC | 150 000 | 10 000 | 600 | 25 000 | 3 000 |

- **Every season starts equal within a division**, as ProTeam does: no rich teams by inheritance. What a team earned
  shows in its season, its standings and its sponsor offers, not in a head start. (Carrying a part of it over is an
  open question below.)
- **These are the championship's credits**, as on the branch: they never become ACR Daily's credits and can't be
  bought with them (the wager daily would buy careers; careers would be farmed for credits).

### Sponsors

At the start of each season the principal signs up to one main and two minor sponsors from the offers. Each has
objectives the server checks from the results, paid as `sponsor` rows:

| Kind | Example | Pays |
|---|---|---|
| Per round | "Finish every stage" · "Top 10 on gravel" · "Under 10 minutes of repairs" | per round met |
| Season | "Finish in the top half" · "Beat Kestrel Rallysport" · "Win a round in Wales" | at season end |
| Risky | "Podium in 3 rounds" (pays big, and breaks the contract if missed by round 8) | big, or nothing |

The offers follow the team's division and last season (a promoted rookie gets better ones). A sponsor's name and logo
could go on the team's livery (`liveries.js`), as looks only.

### Later: damage carried between rounds

ProTeam repairs within a round: each round is a fresh Rally Weekend, so the car starts it whole. The `car-state`
branch keeps the whole car at each finish line and can put it back into the game, so a later step could carry a car's
damage **from one round to the next**, with a workshop between rounds billed from the parts' life points. Not in the
first version: ProTeam's per-minute repairs already make every crash cost, and they work today.

## Divisions: promotion and relegation (下剋上)

The official **Career Championship** runs in divisions, each a championship of its own with its own standings:

| | |
|---|---|
| D4 Rookie | Anyone; where every career starts. Rally4 and H3. |
| D3 National | Rally4, H2, Group A K11. |
| D2 Continental | Rally2, H1, Group A A8. |
| D1 WRSC | WR and Rally2, Group B as its own class. A fixed field (40 to start). |

- **Season:** 12 rounds, one a week (Friday 00:00 UTC to the next, as the official leagues' plans already run,
  `officialleagues.js`), each a 4 to 6 stage rally on one location. Then two weeks off for transfers and sponsors.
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
- **Pays no credits.** Credits come only from the official divisions, so an organizer and friends can't make them
  from nothing.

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
- **The booth gets the career's stories:** title fights, promotion battles, a team down to its last credits after Wales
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
| The career on the server | The credits (`league_budget`), the entries, the licences, the contracts and the divisions are rows on the server, changed only by the server. The app keeps nothing that counts. |
| Starting needs the server | The entry fee is taken as SS1 starts (ProTeam's `entryFeeStmt`, only while the team has the credits), and the app asks the server for the team's repair minutes before each service park. No connection, no entry and no paid repairs. |
| Repairs as reported | The mod caps the park's time at what the team can pay, and the app sends the minutes used. As with stage times, the server takes what the app sends; a report missing for a park the stage after it shows was passed is flagged for the stewards. |
| A finish without a connection | As now: a finished stage waits on disk and is sent when the app is back online (`apptime.js`'s rules). |
| Game update breaks the mod | Without the mod the park can't be capped: career rounds **pause** (the week extended, no penalty) until the mod works again. The dailies go on as usual. |
| One career per Steam account | As the rating is: the Steam id is the identity. |

## How it fits the code

| Part | Where |
|---|---|
| Credits, entries, repairs | The `proteam` branch as it is (`teambudget.js`, `league_budget`, the mod's `service_budget`, the app's budget line). Merge it first. |
| Money coming in | New `league_budget` kinds `prize`, `sponsor`, `stipend`, `allowance`, written by the cron when an event's results are final (`teamBalances` adds every kind already; its summary gets a column for each). |
| A division | A ProTeam season of an official league (`officialleagues.js`: a plan of weekly rounds); one league per division, its season's budget from the division's numbers. |
| Career rows | `careers` (steam id, licence, division, season), `career_contracts` (sponsors and their objectives), `career_seasons` (division moves). A migration; `server/src/career.js` (rules, the season rollover), `careerpages.js`. |
| Hardcore Mode | `docs/hardcore-and-assists.md`'s design, brought back for career events: damage, wear and failures at Realistic, or the repairs mean little. |
| Licence tests | REMIX (`remix.py`, `hardcore.js` stage names) with a seed per test; references from the drivers' runs. |
| Sanctioned | A check when an event or season closes (the cron), writing the mark and the licence finishes. |
| In the app | `ig_career.py` (the CAREER tab, as `ig_ranked.py`); DRIVE, the budget line and the park as ProTeam has them. |
| TV | `broadcast.js` / `commentator.py`: the career's material for the booth; live finals as ranked sessions. |

## Building it in steps

1. **Merge ProTeam** and run one community ProTeam season as it is: it shows what a season of real repairs costs.
2. **Money in:** prize, sponsor, stipend and allowance rows; the CAREER tab and page.
3. **Season 0 (beta):** D4 only, one official ProTeam league, 6 rounds. Tune the start, fees, per-minute price and
   prize money.
4. **Season 1:** D3 and D4 with promotion and relegation; sponsors.
5. **Licences and tests;** recce clocks on REMIX rounds.
6. **Sanctioned events,** the trophy cabinet and the organizer record.
7. **WRSC:** D1, the live final on WATCH TV, human commentators.
8. **Maybe:** damage carried between rounds (`car-state`), with a workshop between them.

## Open questions (the owner's call)

- **Carry-over:** every season starts equal within a division (as ProTeam), or does a part of what is left carry into
  the next (say up to +25 % of the start)? Equal is fairer; a carry-over makes the bank balance matter.
- **Repair price by class:** one per-minute price per division, or dearer for a WRC car than a Rally4 in the same
  multi-class round?
- **Tyres:** can the app limit the tyre sets a driver takes at a service park, through the save? If so, tyres become a
  cost and a choice (gravel softs or hards for three stages?).
- **Pace of the economy:** one big crash should hurt but not end a season. The beta season's real bills set it.
- **Divisions by region** from the start, or one world ladder until it is crowded? This design waits for ~200 a division.
- **Can a team's principal be someone who never drives?** This design says yes.
- **The name "WRSC"** is Locke's working name and close to the real championship's. A name of ACR Daily's own may be
  safer.
