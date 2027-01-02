# Licences and career

CAREER in the game has two parts, both open since app 0.2.26. **LICENCES**: 75 short tests from Rookie to World.
**ROAD TO PRO**: the career itself, seasons with your own cars, money and sponsor. The preseason is on now; the career opens on
1 January 2027 at 01:00 UTC (tiers, start money, shops) and Season 1 starts with Monte Carlo on Tuesday 5 January.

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

# Road to Pro

A driver's career in ACR Daily: championships season after season, from Rookie to World, with money to manage
between them. Built on what is there already: the licences (CAREER › LICENCES, `server/src/licences.js`), ACR Daily's
official leagues (`server/src/officialleagues.js`), the events (`server/src/leaguesapi.js`) and a league team budget's
Service Park (`server/src/teambudget.js`, the game mod's `drive.lua service_tick`).

Switched on by `CAREER_FROM` (wrangler.toml, the first day; empty = off: no championships made, no API), with
migration 0075. It has been on since 21 December 2026. The website's CAREER tab has two pages (`/career`: the ladder,
the season's five rallies and their route, the points, standings, the garage and the auction house's lots, the money, the sponsor, the signed-in driver's career; `/licences`: the licences).
The app has had its CAREER tab since 0.2.26. While it is off, the app's CAREER pages say
it opens soon (the API answers 404) and LICENCES stays open.

**ROAD TO PRO** (the user, 14 Dec 2026, branch `road-to-pro`; the design canvas:
https://claude.ai/artifact/5HyCQPA9uRwTRa4VMDKMdS): seasons of 13 weeks, the first from Tuesday 5 January 2027 (twelve of racing,
the off-season the thirteenth), five events a season of which the best four count, a Season Finale open all of week 12 on a shorter route, a
pyramid of groups of 30 (one championship a tier), a calendar for Google Calendar and Outlook. No sanctioned events (the user: "Skip sanctioned events,
dont introduce them"). Migration 0082.

**Less to manage, more rally** (the user, 15 Dec 2026, on the players' feedback: "Lets cut on management and focus more
on rally. I like rivals (beat this rival) and target (set by sponsors btw)"; "i like the thing about damage carrying
over"; "i liked paying money for repairs"): one sponsor a season, which sets each rally's **target** and **rival**
(`server/src/careersponsor.js`); repairs the one bill, the damage carried over; nobody below zero. Cut: entry fees, crews,
insurance, renting a championship car, the overdraft, sponsor pitches and seats, the image, teams' contracts, weekly jobs, reputation.

**No licence is needed** (the user, 14 Dec 2026: "doing licence as mandatory is a bit tough ... every test passed (with a
medal) gets some kind of money for career instead"): anyone starts a career, promotion is by results alone, and any car
can be bought. The licences pay instead: **every licence test's medal pays once, those won before the career started too**
(Money, below; the user, 17 Dec 2026: "Medals won before should also count!! To encourage using licence mode"). A
licence is still earned the same way, a medal on all its tests; gold on all of them is the **gold licence**; each pays a
bonus. Migration 0083 (`league_entries.superrally`).

**The store and the balance** (the user, 17 Dec 2026: "Balance the money by also introducing a notion of a store where
players can buy packs. Bronze, silver or gold (with money euro) ... Its for fun"): The dealer's packs and The balance, below.
Migration 0089 (`career_packs`, `career_perks`).

Server: `server/src/careerdata.js` (the rules and numbers, no database), `server/src/career.js` (the database, the
cron, the API), `server/src/careersponsor.js` (the sponsor, the target, the rival), `server/src/careerauction.js` (the auction house), `server/src/careerpacks.js` (the store's packs), `server/src/careerperks.js`
(the cards in hand: how a bill is paid with them), `server/src/careerhooks.js` (the event hooks: the
start, each stage, the Service Park, the money), `server/src/careerpage.js` (the website), `server/src/careerart.js`
(the logos the website serves at `/career/art/<key>.webp`). App: `client/acr_daily/career.py` (its data),
`client/acr_daily/ig_careerpages.py` (the pages), `client/acr_daily/ig_career.py` (the tab, LICENCES),
`client/acr_daily/careerart/` (the logos). The logos (13 sponsors, 12 teams, 10 championships) are drawn by
`tools/career_art/render.cjs` (`node tools/career_art/render.cjs` from the repo's root: the app's PNGs and the website's
WebPs); every name and mark is made up, no maker's logo, and the fonts are OFL (`client/acr_daily/careerart/README.md`).

The cron (`careerTick`, every 10 minutes) stays within the free plan's 50 database queries a run, shared with the
site's other ticks: one heavy job a run, in this order (two rounds settled; one championship's season ended; one rally
of the season made; one side event made), the rest the next run, about 20 queries at most. Each job is one batch led by
its mark in `career_marks` (`made:0:1`, `ended:0:rookie-m`, `side:0:3:test`, `lot:12`), a plain INSERT: a run cut
short or made twice never pays or makes anything twice. A season's rallies are made in its first five runs (50 minutes).

## Going live (read before the next server deploy from main)

Road to Pro came into main on 21 Dec 2026. The live D1 had only the first career migration then (0075: `career_drivers`
there, nothing newer). **Before any server deploy from main, apply these four in this order** (GitHub › Actions ›
deploy, its `migration` field, one run each, or `npx wrangler d1 execute acr-daily --remote --file=migrations/<file>`):
`0082_road_to_pro.sql`, `0083_career_licence_money_superrally.sql` (adds `league_entries.superrally`: every league
event's code reads it, career or not), `0089_career_store.sql`, `0090_career_press_pay.sql`. (Their numbers are shared
with other migrations of main's: the file names are what count.)

Then career opens with `CAREER_FROM` in `server/wrangler.toml` (the first day; empty = off: no career API, the app says
"opens soon") and an app release with this code (CAREER's preseason pages; ROAD TO PRO's seasons open by themselves on
1 January 2027, 01:00 UTC: the switch, below).

**Season 1's rallies (26 Dec 2026).** The live D1 still held Season 1 as the cron made it on 7 December, by the calendar of
then (Rally 2, Sweden, open from 28 December; its `made:0` mark kept the real Season 1 from ever being made).
`0114_career_season1.sql` takes those rallies away (none had an entry) with their marks. **First deploy the server with the
shakedown, then apply 0114**, before 28 December or as soon after as can be (a rally somebody has started stays). The cron
makes Season 1 again on 1 January, 01:00 UTC. ACR Daily **0.2.33 must be out before 5 January**, when Rally 1 opens.

## The preseason: New Year Warm-Up

The user, 21 Dec 2026: "prepare a preseason ... Its basiclally a practice for career ... Basically i slowly open career
mode". One rally before the first season (`PRESEASON` in `server/src/careerdata.js`, `server/src/careerpreseason.js`):

| | |
|---|---|
| Route | 8 stages, a country a day, set by hand (`PRESEASON.days[].roads`, by the game's stage id; the user: "one sweden should be (ss1 and ss3) the same, but different conditions", then the same in Alsace): **Sweden** SS1 Vargåsvägen South (clear, 09:30), SS2 Ransbysätter West (light clouds, 11:00), SS3 Vargåsvägen South again (light snow, 14:00), SS4 Yxtjärnshöjden East (clouds, 15:30); **Alsace** SS5 Sommet (clear, 09:00), SS6 Descente (clouds, 12:30), SS7 Sommet again (rain, 18:00); **Greece** SS8 Zeli - Elatia (11.7 km, Greece's longest, clear, 14:00), the **Power Stage**. Live event 943's stages were replaced by hand to this (no entries yet). |
| Service Parks | After Sweden **60 min**, after Alsace (before the Power Stage) **90 min** (the user: "60 then 90"); before SS1 the short one, 30 min (a new car; the game makes a park each day). The game's own parks (`zone`: Short 30, Default 60, Long 90). |
| Rules | Hardcore Mode, no respawn, one superrally (30 minutes a stage missed): `CAREER_RULES` with respawn off. |
| Open | **Monday 21 December 2026** (the user: "open from tomorrow 00:00 utc", then "Switch the rally to today actually"; made by the cron's first run with `CAREER_FROM` set, open from then; live event 943 moved by hand to 21 Dec 00:00 UTC) until **Friday 1 January 2027, 00:00 UTC**; settled by the cron after it closes. |
| Who | Every career driver, one field (no tiers yet: the seeding is on 1 January, 01:00 UTC). In the Rookie league with no season: no points, no standings. |
| Car | A **Peugeot 208 Rally4 lent for it** ("only loaned until the end of the event. Its not given"): a `career_cars` row of source `preseason`, made as SS1 starts, gone when the rally is settled. Not to be sold, listed, repaired in the garage or raced elsewhere. Its repairs at the parks and its truck are free. |
| Pay | €5,000 to finish; the rally's **top 100**: P1 €10,000 down €100 a place to P100 €100; the **Power Stage's top 20**: P1 €2,000 down €100 a place to P20 €100 (finishers). The €5,000 comes at once, as the last stage's time arrives (the user, 24 Dec 2026; `finishPayStmts`, the cron pays whoever finished another way); the bonuses when the rally is settled, as places can change until then. |

**Before the first season a career has only what it earns** (the user: "Earned only"): `/api/career/start` pays no
savings before the opening (`opensAt`); the seeding (`seedStmts`, the first season's groups) pays everyone's €25,000 then, once
(ref `start`), and the higher tiers' start money on top as before. The licences' medals pay at once, as always. The
sponsor's loan car isn't offered before the first season. The DEALER, the STORE's packs, the GARAGE and the AUCTION
HOUSE are open (the house's own weekly lots start with the seasons; the drivers' own lots close before them too).

**The app**: while the server's `/api/career` has a `preseason` and its `now` is before its `epoch` (the opening),
CAREER opens with WARM-UP, GARAGE, DEALER, PACKS, AUCTION HOUSE and ABOUT only (`ig_career.PRE_SUBS`, `preseason_on`).
From the opening on it shows ROAD TO PRO's own tabs by itself (`season_on`): no release and no switch needed.

### The switch to the full career: Friday 1 January 2027, 01:00 UTC

The user, 22 Dec 2026: "Set up already to run automatically from january 1st 01:00 UTC: on jan 1st seeding takes from
ranking of dailies; warm up switches to full career mode with people in appropriate classes; everything that is needed
to switch to career". The Warm-Up closes at 00:00 UTC and is settled by the cron within the hour; from 01:00 UTC the
cron's next run (`careerDue`: every run in the first hour, then once in ten minutes) or the first driver to open CAREER:

- makes Season 1 (*Winter 2027*) and its events; the first rally, Monte Carlo, opens on Tuesday 5 January, 00:00 UTC;
- starts a career for **everyone in the daily ranking** and everyone who has opened CAREER (`startCareer`: nobody presses
  START; "everyone automatically starts career");
- seeds them all by the daily ranking (The ladder, below) and deals the groups, the start money and the rivals.

The user, 23 Dec 2026: "seeding can already allocate on 1st of jan, so you get money etc according to the seeding", the
season itself from the 5th. So from 1 to 5 January drivers have their tier, group, start money, sponsor offers and the
shops, and no rally is open; the server says both dates (`/api/career`: `epoch` the opening, `racing` Season 1). These
days count as week 1. Every rally opens on its Tuesday. All of
it is written in bulk (`server/src/careerbulk.js`): the size of the field doesn't add D1 queries (the free plan's 50 a run,
shared by all of a run's jobs, so the opening's runs are the career's alone: `careerAlone`);
`server/test/careeropening.test.mjs` plays it with 1,113 drivers.

## The year

| | |
|---|---|
| A year | 4 seasons of 13 weeks (91 days), from `CAREER_EPOCH` (**Tuesday 5 January 2027**, 00:00 UTC; the user: "Season starts from first tuesday of 2027"). 4 × 13 weeks = 364 days, so every season starts on a Tuesday (Spring 6 April, Summer 6 July, Autumn 5 October, Winter 2028 4 January). |
| Seasons | Named by the weather they get: **Winter** (January to March), **Spring**, **Summer**, **Autumn**, and their year: *Winter 2027*, *Spring 2027*... |
| A week | Tuesday 00:00 UTC to the next Tuesday (Season 1's first also has the days since the opening on Friday 1 January, 01:00 UTC). |
| Events | **Five** a season, the championship's rounds: rallies in weeks **1-2, 4-5, 7-8 and 10-11** (open two weeks each), and the **Season Finale in week 12** (open one week). **The best 4 of the 5 count** (the user: "It's 1-12 and 13 is free. So 1-2, 4-5, 7-8, 10-11 and 12. Only performance from best 4 out of 5 events is counted"). |
| Off weeks | Weeks 3, 6 and 9: the **side events** (below). No points. |
| The season's end | As the Finale closes (week 12's end): the standings are final, prize money paid, drivers promoted and relegated, contracts end. |
| The off-season | **Week 13**, no event: the next season's new cars on sale at the dealer and its sponsor offers, the media day's interview. The groups and the rivals are dealt as the next season starts. |

Every season drives each of the game's five countries once, the order turning with the seasons (`ROTATIONS`: Winter
Monte Carlo, Sweden, Wales, Alsace, Greece; Spring Alsace, Greece, Sweden, Wales, Monte Carlo; Summer Greece, Wales,
Sweden, Alsace, Monte Carlo; Autumn Wales, Alsace, Greece, Sweden, Monte Carlo). Snow only in Winter and in Sweden.

## The ladder

Five tiers, the licences' five, **one championship each** (the user, 14 Dec 2026: "I think the 2 classes thing is
complicated. Why not just have 1 class ... And have historic events instead"). A tier changes only by promotion and
relegation (POST /api/career/champ answers 410). The off weeks' side events
are driven in historic cars drawn at random (Side events, below).

| Tier | Groups (places) | Championship |
|---|---|---|
| World | 1 (30) | World Rally Series · WR (206 WRC, Xsara WRC) |
| Continental | 2 (60) | Group A Masters · A8 (Delta Integrale, Impreza S3) |
| National | 4 (120) | National Rally2 · Rally2 (Polo, i20, Fabia) |
| Club | 8 (240) | Kit Car Cup · K11 (Peugeot 306 Maxi) |
| Rookie | 1, everyone in it | Junior Rally Cup · Rally4 (Peugeot 208) |

**The pyramid** (`PYRAMID`; the user: "regroup groups to 1,2,4,8, and rookies. But last 10 people get downgrades";
for a userbase of about 300): groups of 30, each tier twice the groups of the one above. At a season's end **every
group's top 5 go up and its bottom 10 go down** (World: none up; Rookie: the tier's top 80 go up, none down). That keeps
it full: a group loses 15 and gets 15 back, 5 from the group above (its 10 down shared between two) and 10 from the two
groups below (5 each). The tier's up and down are shared out between the groups it has (`shareOf`); a tier with empty
seats sends that many fewer down (they would only come back up). After every championship has ended, **empty seats are
filled from the top down** by the best of the tier below who stayed, each group's P1 first, then the P2s (`vacancyStmts`).

**The opening** (the user: "build with the seeding"): everyone in the daily ranking, and everyone with a career, is
**seeded by their place in it** (`seedStmts`) as the career opens (Friday 1 January 2027, 01:00 UTC): the best 30 in World, the next 60 in
Continental, 120 in National, 240 in Club, the rest (and anyone with no rating) in Rookie. A seeded driver gets the
**start money of their tier** (`START_MONEY`: the cheapest championship car of the tier and €11,000 × M to run it):

| Tier | Start money |
|---|---|
| Rookie | €25,000 (the 208 and four rallies) |
| Club | €74,000 |
| National | €139,000 |
| Continental | €238,000 |
| World | €556,000 |

After the opening, **everyone starts in Rookie** (€25,000), licence or not.

**Rookie is one big group** (the user, 1 Jan 2027: "all rookies are in one group lets go. Adjust points so its nice etc."), of hundreds of
finishers, so it has numbers of its own:
- points (`ROOKIE_POINTS`): 500-480-460-445-435-428-422-416-410-405 for P1 to P10, 400 for P11, one less a place to 1 for P410, and 1 for
  every finisher after it; the Power Stage 50-45-40-35-30-25-20-15-10-5; the Finale x1.5. They are the season row's (`league_seasons.points`);
- prize money (`prizePlace`): the place out of 30 a place stands for, so the best half is paid whatever the field, as in a group; the
  rally's first three get `ECON.podium` on top. The season's prizes go the same way;
- the sponsor's target (`expectedIn`): among the drivers who came to a rally this season or the last, not every ranked driver;
- standings: a page of 30 at a time with ALL / ME / MY TEAM / STARRED (`standingsPage`; STARRED on the website only), every driver, before the first
  rally too: who drove none after the others, the daily ranking's best first, without a place. Kept a minute near the asker (`groupTable`). Apps up
  to 0.3.2 ask without `page`: who drove no rally is left out there (but me), the top 200 and five on either side of me (`aroundMe`);
- its top 80 go up, and the free seats above are filled from it, as before.

**Groups** (Club and up): each tier's drivers are dealt into its groups at each season's start by driver rating (`ratings`), the
strongest to each group in turn and back (`dealGroups`), so a tier's groups are as strong as each other; a tier smaller
than its groups has as many groups of 30 as it fills (`groupsFor`). Every group drives the same rallies on the same roads
(one event a championship); its results are placed among the group (`groupView`), so points, prize money (a group's
purse by its own finishers), promotion and relegation, targets and rivals are a group's.

**Any car can be bought**, of any tier and class, at the dealer and at the auction house (the user: "allow to buy cars
outside of your class, just as collection"): only a car of the championship's class races in its rallies (the active
car); a historic car drives the off-week events it is drawn for; the rest are a collection. Only the
cars drawn for the tier's off weeks can be borrowed, for them.

Each championship is an official league of ACR Daily's (`leagues.career` = its key, e.g. `rookie-m`), unlisted:
the career puts its drivers in it. Its rounds are its events, its season one of the league's seasons.

### A rally: one route, every tier

A rally is one route for every championship, as in the real world championship, where WRC, WRC2 and WRC3 share the
roads: **20 stages over three days**, each day a loop of stages driven twice (morning and afternoon), a Service Park
before each pass. Days 1 and 2 are loops of 4 stages (8 a day), day 3 a loop of 2 (4): Service Parks before SS1, SS5,
SS9, SS13, SS17 and SS19. The server draws 10 different roads of the country (a country with fewer drives a few a third
time, never twice in one loop). Every tier drives the route from SS1, and the higher the tier, the further:
everyone drives, some drive more.

| Tier | Stages | Days |
|---|---|---|
| Rookie | SS1-SS8 | day 1 |
| Club | SS1-SS12 | day 1, day 2's morning |
| National | SS1-SS16 | days 1 and 2 |
| Continental | SS1-SS18 | and day 3's morning |
| World | SS1-SS20 | all three days |

**The Season Finale** (the user: "last week is a special week event to get money as usual, and the
delegation/relegation happens"): open the whole of week 12, on a one-day route (one in-game day), a loop of 4 roads driven twice (8 stages: an event's most in a day), a Service
Park before each pass; Rookie drives the first loop (4), Club 6, National and up all 8. Prize money ×2,
points ×1.5 (90 for the win, 33 for P10, 2 for P30; the Power Stage 15-14-12-11-9-8-6-5-3-2).

Every career event (the championships' rallies, the side events) is in the game's **Hardcore Mode
with manual respawn on** (`CAREER_RULES`; the user, 2 Jan 2027; off before Season 1): damage, wear, failures and penalties locked at Realistic, and
a car that can't go on is retired (a DNF, below). Each tier's last stage is its **Power Stage**. The stages and their weather
are hidden until a driver's DRIVE; the results show as they come in, from Season 1's first rally on up to a driver's own last stage while they
are in the middle of it (not in the Warm-Up) ([competitions.md](competitions.md), "Results up to your own stage").

### Shakedown

The user, 26 Dec 2026: "Put this in career as well, starting from first official one. The shakedown is free, single stage,
you can skip or take part and retire. Its free, no damage carries. There are still results from it."

- **Which rallies.** Every championship rally, the Finale too, from Season 1's Rally 1. Not the Warm-Up, not the side events.
- **The stage** (`career.js` `drawShakedown`): one of the three shortest of the country that no tier drives, on a road the
  route doesn't use when there is one; seeded, the same for every tier, in SS1's weather and time. It is `stages[0]` with
  `shakedown` (docs/competitions.md); every tier's own stage count is as before. `addShakedowns` puts one before a rally
  made without it, if it is not open and nobody is in it (the cron, a rally a run).
- **Free.** The career starts at **SS1**, not at the shakedown: `careerhooks.js` `careerShakedown` only checks the driver, the
  championship and the car. No `career_results` row, no repairs charged, no km, no condition, no recovery truck, no
  sponsor's goals, and the car can still be repaired or changed. `careerStart` runs at SS1's `begin`, with the career car of
  then. Refused there (no car, say): `{status: 'dnf', budget: true}`, the entry stays before SS1.
- **Skip.** SKIP SHAKEDOWN by the event's button (`leagueui.league_skip`; `POST /api/events/:id/skip {car}`), started or not.
  Any event with a shakedown has it, but a live rally (its drivers go in turn); where a team pays the entry, the shakedown
  is started first. Retiring on it goes on to SS1 as well.
- **Its results.** `eventStandings` gives `shakedown` (by time; the event page's and the app's Shakedown list, NEXT RALLY's
  in the driver's group: `round.shakedownResults`). In no total, point, stage win or gap to the rival. They stay after the
  close, also for whoever never started SS1: that driver is not in the rally's results and pays nothing.
- It needs **ACR Daily 0.2.33** (`SHAKEDOWN_MIN_APP`): an older app can't start a championship rally.

### Superrally

The user, 14 Dec 2026: "Is it possible to do superrally if someone retires on the stage?" Yes: a driver who retires on a
stage of a championship rally (or a side event; the Weekend Double too) may **rejoin once, at the next Service
Park, or else at the Power Stage** (`CAREER_RULES.superrally`: 30; `leagues.js` `superrallyAt`, `leaguesapi.js` action
`superrally`).

- **Where**: the first stage after the one retired on that opens with a Service Park (SS5, SS9, SS13, SS17, SS19); with no
  park left, **the Power Stage** (the tier's last stage), with **a Service Park of the rejoiner's own** before it (the
  user, 14 Dec 2026: "always a service park before power stage ... to let everyone have a go"; everyone still running
  drives straight through, as before). Rookie (SS1-SS8): retired on SS1-SS4, back at SS5; on SS5-SS7, back at SS8; on
  SS8 itself, nothing left. The Finale too: Rookie retired on SS1-SS3, back at SS4. The app's `leagues.calendar` puts
  that park on the rally set up from the Power Stage (the entry's `superrally` = its stage).
- **The stages missed** (the one retired on and those up to the rejoin) each count **30 minutes flat** (the user: "dont
  do slowest, just put 30 minutes"; time rows `retired` = `superrally`, `eventStandings` prices them with `ev.superMs`,
  whatever the event's retirement rule). No stage position on them.
- **Ranked with the finishers by total time** (a missed stage counts as driven for the ranking), and it **scores both**
  (the user's pick): rally points and prize money by its place, and the Power Stage's points if fast enough; the sponsor's
  money too. In practice it is usually the bottom of the finishers, so rally points only when
  fewer than ten finish; the Power Stage is open to anyone fast.
- **The car comes as the retirement left it** (`careerDnf` kept it; the recovery truck is paid as for any DNF): its
  damage goes on at the park, where the repairs are paid by the minute (an hour at most): often the money doesn't put it
  all right, a choice of its own. The entry's damage is set to {no: the park's stage − 1, parts}, so the app's
  `leagues.recover` sets the rally up in the running game from that park (the game must be open with the mod; DRIVE says so).
- **Once a rally**; not once it has closed; never for a DSQ. A second retirement after it is a DNF.
- The app: SUPERRALLY on the retired event's card (RALLIES and the in-game pages; `leagueui.league_superrally`), asked first.
  `GET /api/me/events` gives a retired entry `superrallyOffer` {at, minutes, park (a park of its own: the Power Stage)},
  and an entry back in `superrally` (its stage).

### Points, promotion, relegation

- **A rally's places**: total time over the tier's stages of the route, penalties included; placed **among the driver's
  group** only (`groupView`).
- **Points to every finisher** of the group, so the midfield and the relegation places are fought for too (players'
  feedback, 15 Dec 2026): 60-50-43-38-34-31-28-26-24-22 for P1 to P10, then 20 for P11 and one less a place, to 1 for P30.
  The **Power Stage** (the tier's last stage) 10 to 1 to its ten fastest, **for finishers only**. The Finale's ×1.5. A
  retirement scores nothing (a superrally that finishes is a finisher).
- **The best 4 of the 5 count**: once all five have run, the lowest is dropped (missing one is the drop). Ties: more wins,
  then more rallies finished.
- **Everyone in a group is in its standings** (`withAbsent`; the user, 14 Dec 2026: "whoever is not active in the group
  gets 0 ... Even if they dont take part at all, they will get degraded"): a driver who drove nothing is at the bottom
  with 0 points.
- At the season's end, **in each group** (the pyramid, above): the **top 5 go up** (results alone, no licence needed;
  Rookie the tier's top 80), the **bottom 10 go down** (not from Rookie), and **a driver who drove no rally all season
  goes down** too, even past the 10. Season prizes and the title only for drivers who drove.
- Nobody moves a tier on their own: only promotion and relegation. (A promotion that waited for its licence under the old
  rules is taken as the next season runs.)
- World's top three are the season's legends: a place in the hall of fame on the website.

### Joining midway

The user, 14 Dec 2026: "What happens if someone joins career midway?"

- A career begins as CAREER is first opened, on any day: in Rookie. Only the opening seeds by rating.
- The rally open now can still be driven, until it closes. Rallies already closed count as none: the best 4 of 5 makes
  one missed free.
- They are in the standings like everyone: promoted if their points put them in the tier's top 80 (Rookie), never
  relegated from Rookie, where every career starts.
- The sponsor: picked at once, for the rest of the season; a rival too, the closest in rating.
  The media day's interview comes as the career starts.

## Money

Career money is euros, a currency of its own: it is never ACR Daily's credits, can't be bought, sent or cashed.

A new career starts with **€25,000** of savings: a new 208 Rally4 (€20,000) and money for its repairs (a driver
seeded higher at the opening: the start money of their tier, The ladder). The off weeks' historic cars are borrowed,
or bought later. Everything below but the licences is scaled by the tier: Rookie ×1, Club ×2, National ×4, Continental ×8, World ×16 (the *M*
below).

### What comes in

| | |
|---|---|
| The sponsor | €1,000 × M a rally finished; the target met €500 / 1,000 / 2,000 × M (Safe / Fair / Bold); the rival beaten €750 × M. |
| Prize money | A rally's purse, €15,000 × M (Finale ×2), 20-14-11-9-8-7-6-5-4-4-3-3-2-2-2 % to the top fifteen. A small field gets less: × (0.4 + 0.04 a finisher), at most × 1 (15 finishers). |
| The season | Top five of a championship: €15,000 / 9,000 / 6,000 / 4,000 / 2,500 × M. Promoted: €10,000 × the new tier's M. |
| Licences | Each licence test's medal once, whenever it was won (those from before are paid as the career starts): bronze €150, silver €300, gold €550 in all (a better medal later pays the difference: silver +150, gold +250); €4,000 a licence (a medal on all its tests), €3,000 the gold licence. × the licence's own step, whoever wins them (`ECON.licenceM`: Rookie 1, Club 1.5, National 2, Continental 2.5, World 3). A licence in bronze: €6,250 to 18,750; in gold: €15,250 to 45,750; all five €62,500 and €152,500 (`licenceMoney`). |
| Side events | Below. |
| A better contract | A card from a pack: the sponsor's finish, target and rival money +25, +50 or +100 %. |
| Cars | A sale at the auction house (less the house's 5 %), or the house's 60 % at once. |

### What goes out: repairs, and cars

**Each tier pays a share** of its repairs and its truck (`ECON.repairShare`): Rookie 50 %, Club 55 %, National 60 %,
Continental 65 %, World 70 %. The prices below are before it.

| | |
|---|---|
| Service parks | €50 × M a minute of the game's mechanics. The game's own repair screen offers only the repairs the money left buys (the mod sets its time; at most 60 minutes). Paid as the car leaves the park. |
| Garage repairs | Between rallies, part by part, back to new: €8 × M a point of the part's life × the part's weight (engine 3, gearbox and turbo 2, the rest 1), at the **car's own** tier's price. Not repaired, the car starts the next rally as it ended the last one: the damage is put back on it in the first Service Park (its repair there by the minute). |
| The truck | €500 × M for a DNF. |
| Cars | Bought new at the dealer, or won at the auction house. |
| Packs | The dealer's, below. |
| A historic car borrowed | 10 % of its price each off-week event started in it, at most €1,400 × M (`ECON.rentMax`, `rentPrice`: a car above the tier must stay affordable); one at a time, given back once its repairs are paid (402 without the money). |

**Nobody goes broke:**

- No money below zero: a bill that can't be refused (the Service Park's minutes, the truck) takes what there is (`billStmt`).
- **The free patch-up** (`patchUp`): as a rally starts, the parts under 40 % that the driver can't pay to mend are brought
  up to 40 %. With the money for it, they start as they are: the driver's own choice.
- **The loan car** (`loanFor`, POST /api/career/car/loan): no car of the championship's class and none at the
  dealer they have the money for (too dear, or sold out): the sponsor lends its cheapest, until the driver has one of their own or the season ends. It can't be sold.

### The balance

A season's money left over, × M, with the Fair offer, half the goals met, a full group, 16 minutes of service and a light
garage bill a clean rally (17 Dec 2026; kept by a test, `career.test.mjs` "the balance"):

| Place, retirements | Rookie | World |
|---|---|---|
| P1, none | €39,300 | €38,100 |
| P5, none | €16,000 | €14,800 |
| P10, one | €6,100 | €4,400 |
| P15, none | €8,100 | €6,900 |
| P15, one | €4,600 | €2,900 |
| P15, two | €1,100 | -€1,200 |
| P28, two | -€100 | -€2,400 |

A P5 promoted has the money for the next tier's cheapest car new with the season's money, the promotion, what was left of the
start money and the old car sold (from Rookie to Club at the auction house, or with a licence's medals). What changed for it: the prize money went to the top nine only, repairs were full price from Club (two
crashes a season cost more than the midfield earned), a borrowed historic car cost more than any side event paid, and the
World licence in gold paid a Rookie €244,000.

### The dealer's packs ("the store" in the code)

A gamble, for fun. Three packs, opened at once, for career euros (never real money, never ACR Daily's credits), the odds
shown on each. **No limit and no car needed first** (the user, 17 Dec 2026: "Why limit? One may not have enough money to buy a
car. Or lets put much more money on packs, make them much more expensive"). **The same in every tier**, price, odds and
cards (the user, 22 Dec 2026: "Opening packs shouldnt depend on what class you are in!").

| Pack | Price | Cards | A car in it | The other cards: common / rare / epic |
|---|---|---|---|---|
| Bronze | €5,000 | 2 | 15 % | 80 / 18 / 2 % |
| Silver | €12,000 | 3 | 50 % | 54 / 40 / 6 %, one rare or better |
| Gold | €25,000 | 5 | 75 % | 30 / 52 / 18 % |

| Card | Common | Rare | Epic |
|---|---|---|---|
| Cash | €1,000 | €2,500 | €7,000 |
| Garage repairs | 25 % off, up to €800 saved | 50 %, €2,000 | 100 %, €4,000 |
| New cars at the dealer | 5 % off, up to €1,500 saved | 10 %, €4,000 | 20 %, €8,000 |
| The sponsor's pay | +25 %, two rallies | +50 %, two | +100 %, three |
| Service Park | €750 off (30 minutes in Rookie) | €1,500 | |
| Recovery truck | €250 off (all of it in Rookie), two | | |
| Historic car borrowed | | €1,400 off (all of it in Rookie), two events | |

What one use of a card is worth has a most, the same in every tier (`CARD_WORTH`; the sponsor's pay: the % of €2,750 a rally, the Fair offer's all met in Rookie): with
World's prices, 16 times Rookie's, a pack would give back three times what it costs.

- **The car** is any of the game's (the user, 17 Dec 2026: "Cars from packs should either be used or new. Historic or modern.
  Random"; `PACK_CARS`): modern or historic evenly; new 35 %, used 40 % (worn, in good shape, 4 % ex-works; 4 to 24 rallies),
  a wreck 25 % (every part 3 to 40 %). Its tier, whoever opens it: Rookie 75 %, Club 20 %, National 4 %, Continental 0.8 %, World
  0.2 %. One the driver has already is kept like any other (the user, 22 Dec 2026: "Leave the duplicates as they are").

  It goes to the garage (`source` = `pack`): raced if it is of the championship's class (at once by a driver without a car,
  the sponsor's loan car given back), kept, mended, auctioned or sold to the house.
- **A card works by itself**, at the next bill or rally it is for, and one that saves money lasts until it has saved all it
  can. A contract card is for the rallies started after it, and only a finish uses it.
- **Less than it costs on average**: about 75 to 86 % of the price with every card used to the full and the car sold to the
  house at once; about the price with the car sold at the auction house. `careerpacks.test.mjs` keeps it under 95 %.
- Drawn on the server from `crypto.getRandomValues`, in one batch with the money: paid and opened, or neither.
- `POST /api/career/pack {pack}`; `GET /api/career` has `store` (the prices, the cards in
  hand, the last pack's cards) and `rules.store` (the odds). The app: DEALER, PACKS, the cards face down until turned;
  the cards in hand are on NEXT RALLY too. The website's `/career` shows the packs and their odds.

#### The cards and the opening

The user, 17 Dec 2026: packs and cards in the way of EA SPORTS FC's, and an opening that "should feel like you open and get stuff".
Drawn by us (`tools/career_art/packs.cjs`, rendered to `client/acr_daily/careerart/packs/`; no mark of EA's or a maker's), laid out
in `client/acr_daily/ig_packs.py`.

- **A car's card** has its rating, its class, its state, the game's own picture of it, six numbers (engine, gearbox, radiator,
  rallies, kilometres, what it is worth) and a metal: bronze worn, silver used, gold new, rust for a wreck, its own for an ex-works
  car; from a pack, violet for one from Club or above and ivory for a World car then. **The rating** (1 to 99, `carRating`) is the car's price on a scale
  (a new Mini 62, a 208 65, a Delta S4 Evo2 95) less a quarter of the life its engine, gearbox and radiator have lost. It is a
  label: nothing is worked out from it. The garage and the auction house use the same cards, smaller: under 280 wide a card leaves out its five
  numbers (the page says them beside it). No word of a card may touch another: `test_ig_careerpages.py` measures them.
- **The opening**: the pack drops on the table and waits. A click tears its top strip off: light and scraps of foil come out, the
  cards rise from the bag, the bag falls away and the cards take their places face down. Each is turned by a click, or all at
  once; a car walks out first (its tier, its state, its rating, the car: 3.5 s, a click skips it). Sounds by
  `tools/career_art/sounds.py`, with an off switch on the page (`packSound`).
- **How it moves**: a node of a page may carry `an` (`{id, d, loop, pv, k: [[t, {x, y, s, sx, sy, a, o}, ease], ...]}`), played
  by the mod (`appui.lua`, `anim_*`) frame by frame. The movement's start is kept by its id, so a page drawn again goes on where
  it was; two movements on one page never share an id.

### Cars

| Car | New |
|---|---|
| Mini Cooper S · Alfa GTA 1300 · Lancia Fulvia HF | €14,000 · €16,000 · €18,000 |
| Peugeot 208 Rally4 | €20,000 |
| Fiat 124 Abarth · Alpine A110 | €34,000 · €38,000 |
| Peugeot 306 Maxi | €52,000 |
| Fiat 131 Abarth · Lancia Stratos · Audi Quattro Gr4 | €62,000 · €78,000 · €84,000 |
| VW Polo GTI R5 · Hyundai i20 N · Škoda Fabia RS | €95,000 · €110,000 · €115,000 |
| Lancia Delta Integrale Evo · Subaru Impreza S3 | €150,000 · €160,000 |
| Lancia 037 Evo2 · Lancia Delta S4 | €220,000 · €260,000 |
| Peugeot 206 WRC · Citroën Xsara WRC | €380,000 · €440,000 |
| Lancia Delta S4 Evo2 | €520,000 |

A driver owns any number of cars, of any tier and class (a collection), and races one (the **active** car, of their
championship's classes; a car bought or won outside them never becomes it). Each keeps
its condition (every part's life, as the game had it at its last finish line), its km, its rallies and its story (wins,
podiums, an ex-works car), whoever owns it next.

**The dealer** sells new cars, built in a numbered run each season: a championship's cars 1,000 each in
Rookie, 300 in Club, 50 in National, 40 in Continental, 20 in World; the historic cars 200, 100, 50, 30 and 15. Each is chassis *#n of the run* of its season's batch. When a run is
gone, it is gone until next season's batch; meanwhile, the auction house.

**The auction house** (`server/src/careerauction.js`) is where used cars change hands, as they are: their damage, their
km, their story. A car's guide price is its new price less its age (8 % off the dealer's lot, 2.5 % a rally, 40 % of new
at least) and the garage bill to put it back to new, more for its story (a rally win 6 %, a podium 2 %, an ex-works car
15 %; 1.5× at most); a wreck is still worth 10 % of new. A lot's estimate is 85 % to 110 % of the guide; bidding opens
at half the estimate's low end.

- A seller puts a car up for 24, 48 or 72 hours with a reserve (none, the low estimate, the high one, or any up to
  twice the high one); three lots at once at most. It can be withdrawn while it has no bid.
- A bid raises the top one by at least €250 (from €10,000: €500; €50,000: €1,000; €200,000: €2,500). It is held from
  the bidder's own money until outbid or the close. A bid in the last 5 minutes moves the close on by 5 minutes.
- At the close the top bid at or over the reserve buys the car (into the buyer's garage; their active car if they have
  none and it races in their championship, else a collection car); the seller is paid less the house's 5 %. Under the reserve, or no bid: back to the seller's garage
  (the top bidder is told why, as is one whose bid leads under the reserve; never the reserve's amount).
- The house buys any car at once for 60 % of its guide price, and puts it up. Each week it puts up three lots of its own
  for each tier (some wrecks, some ex-works). A house lot no one buys is gone.
- `GET /api/career/auctions` (anyone: the lots, and a signed-in driver's bids and lots), `POST
  /api/career/auction/list`, `/auction/bid`, `/auction/withdraw`; `POST /api/career/car/sell` (to the house).
- Bidding works in the app and on the website (`/career#auction/<lot>`, `careerpage.js` `bidBox`: the same `/auction/bid`; an open lot is read again every 30 s).
- **The website's GARAGE** (`/career#garage`, the user, 1 Jan 2027: "There should be a garage page so u can see what cars u have and what cards
  u have"): the first tab, from YOUR CAREER's button and the CAREER menu too (the page itself still opens on the season). Each car with its
  photo, condition, value and history, and RACE THIS CAR, REPAIR (each part's price, or all), SELL (an auction, or the house's price at once:
  asked for a second press), TAKE IT BACK, RETURN; under them the cards in hand (`careerpage.js` `gdraw`, `gcar`, `hcard`; the app's own calls).
- **Everything but the driving is on the website** (the user, 1 Jan 2027: "I WANT FULL FUNCTIONALITY"; `src/careermine.js`): SEASON my rallies, side
  events (the historic car to BORROW), news and past seasons; SPONSOR the offers to SIGN, the target, the rival and the interviews; MONEY what came in
  and went out; DEALER and PACKS to buy, a pack opened as in the app (`openPack`: torn, its cards turned one by one). YOUR CAREER lists what waits.
  Listing, withdrawing and the dealer are the app's.

### The sponsor: a target and a rival each rally

**One a season**, picked from three offers (`sponsorOffers`: three brands that look at the tier, the same on every look;
POST /api/career/sign {key}), any time before a rally is started; the Fair one signs whoever starts without picking. It
pays the entries. The thirteen brands (made up, each with a logo) look at Rookie and up, Club and up (Ferrovia, Vireo,
Northwind) or National and up (Marlow, Granite).

- **The target**: a place or better. Worked out from the place the driver's pace says (`expectedPlace`: their rating's
  place in the group, averaged with the season's results so far as shares of their fields; a DNF left out) in the field
  the last rally had (the season's first: the group). **Safe** asks 15 % of the field less, never better than P3;
  **Fair** that place, never better than P2; **Bold** 15 % more. P14 of 30: P19, P14, P9. Kept for the rally once seen
  (`career_goals`): never harder after, easier when more drivers turn up than it was worked out for.
- **The rival**: the season's, the neighbour by rating in the group, each the other's (`pairRivals`, as the groups are
  dealt; a driver joining later gets the closest). Beaten: finished ahead of them, or finished when they didn't; neither
  finished: a draw. Nobody stands in for a rival who doesn't drive a rally (the user, 21 Dec 2026: "no stand in. if you win a rally where the other driver doesnt take part, youre lucky ansd u get money"): finishing it beats them. The season's
  score counts the real rival only. The page shows the gap over the stages both have driven.
- Missing either costs nothing but its bonus.

### The press

After each championship rally (as it settles: 3 questions picked for how it went) and at the media day (as the off-season
and a career start: 3), multiple-choice interviews whose answers are public quotes (`GET /api/career/quotes`, the website's
career page); a rival or a winner called out is told.

What is said counts at the next rally the driver starts (the user, 17 Dec 2026: "Maybe we can make them affect sponsor money"
... "20 % per bold answer and calling out your rival. Careful is 5%"; `careerdata.js` `PRESS`, `careerpress.js`, `settleRound`):

| Answer | The sponsor's pay at that rally (the finish, the target, the rival; not the prize money) |
| --- | --- |
| Bold (the first of each question) | +20 % with the target met, -20 % with it missed |
| A call-out | +20 % finishing ahead of the driver called out, -20 % behind; nothing if they don't drive |
| Careful (the other two) | +5 % |
| No comment | Nothing |

Three questions, so 60 % at most either way (`PRESS.max`, for two interviews before one rally too). Answered after the start of
a rally: for the one after it (`career_press.used`, migration 0090). A retirement is paid nothing, so nothing is taken. It
adds to a better contract's card, each of the same pay. NEXT RALLY's money lists what is at stake; the ledger's line is
Interview.

### The watchlist (src/careerwatch.js, migration 0099)

A driver watches car **models** (up to 30), from any lot or dealer car, in the app or on the website. They are told,
each once, in the career's news and in their MESSAGES inbox (kind `career`):

| Alert | When |
|---|---|
| Up for auction | a car of the model goes up for auction after they started watching it |
| Ending soon | a lot of the model ends within the hour |
| New bids | a lot of the model got bids (at most once a lot an hour; their own bids and lots aside) |
| Low stock | the dealer has 10 % of its run left (2 at least) |
| New stock | the dealer's new season's run of the model is on sale |

Sent by the career's cron (every 10 minutes); `career_alerts` keeps what was sent (60 days). Watching marks the lots and
the run on sale at that moment as told. The AUCTION HOUSE and DEALER tabs count the watched models' open lots and
the watched models in stock. A lot's page lists its bids (other bidders' names masked) and the model's last sales
(`GET /api/career/lot?id=`); `/api/career/auctions` gives each model's sales over 90 days (`soldBy`). The user, 22 Dec
2026: watchlist with notifications; the AUCTION HOUSE with filters, sorting, a lot page and recent sales; the DEALER
with a product grid, a car page, filters and compare; PACKS a tab of its own.

## Side events (the off weeks)

The user, 7 Dec 2026: "add some events in the calendar. Random test day. Or fan show (both can be single player). Or
some sponsor event to get sponsors. Or a friendy custom multiplayer which 2 timeslots on satutday and sunday (but can
only take part once ...). But they are not included in the championship standings but u get money."
(`server/src/careerdata.js` `SIDES`, `sideCalendar`; `server/src/careersides.js`.)

Each off week has one of three single-player events, in an order drawn for the season, open from its Tuesday to the
next; one of the three weeks (drawn too) also has the **Weekend Double**, open its Friday to its Sunday (Weekend Warriors until 21 Dec 2026). All are career events of the driver's own
championship, driven in **a historic car drawn at random** for each event and tier (the user, 22 Dec 2026: "it should be
different historic cars randomly - dont make it all the same. Its boring"; `sideCars`, `eventCarOf`), any historic car of the game,
no car twice running for a tier: one of the driver's own (bought, won or borrowed; the championship car stays the active
one), Hardcore Mode with manual respawn on, the car's damage in and out, the Service Park by the minute, a DNF's truck paid.
Nothing is paid to enter; a borrowed historic car costs **10 % of its price** an event, at most €1,400 × M
(`rentPrice`; the user: "you can borrow a car (expensive) or you can use
your own (encourages to buy more cars)"): in Rookie €1,400 at most, most of what the event pays. None counts in the standings (the
events have no season). The pay is × the tier's M (Rookie's below).

**Across countries** (the user, 21 Dec 2026: "i expected events similar to gravel shakedown, where you could have rallies
with 4 stages, 2 here, 2 there, more experimental"; four layouts and three twists, all approved): each event's legs are in
different countries, a Service Park between them unless said otherwise. Across a season the countries are spread (the
least used first), kept from the country of the championship rally just before or after where the spread allows (a
neighbour weighs as one and a half uses: every season has at least four countries, none more than three times).
`SIDES[kind].legs`, `sideLegs`, `careersides.js sideStages`.

| Event | What | Pays (Rookie) |
|---|---|---|
| **Surface Test** | 2 stages on tarmac (Monte Carlo or Alsace), a Service Park, 2 on gravel (Wales or Greece). | €350 a stage finished (a DNF keeps the stages before it), €600 more for a car back with no part under 80 %. |
| **Night Show** | 2 short stages (8 km at most) at 21:00 and 22:30, one in each of two countries, back to back. | An appearance fee of €1,100, and €1,200 / €700 / €400 to the three fastest career drivers. |
| **Sponsor Tour** | A road trip: 1 stage in each of 3 countries, no Service Park on the way; hosted by a sponsor who looks at the tier (*Nordlys Tyres Tour · Sweden · Alsace · Greece*). | €1,600 to finish, €500 more for a car with no part under 50 %. |
| **Weekend Double** | Open its Friday to its Sunday: in one country a short stage, a long one and the short one again (the Gravel Shakedown's shape), a Service Park, then a Power Stage in another country. | €400 to finish, €4,000 split 40-25-15-10-6-4 % among the career finishers, and €300 / €200 / €100 to the three fastest on the Power Stage. |

**The twist** (one a season, drawn; never on the Night Show): the event's first leg is driven another way, in the same
country, the rest as usual. **Reverse Run**: a road, then the same road the other way (the game's Forward/Reverse pair;
none: a Weather Gamble). **Weather Gamble**: the same stage twice, dry, then turning wet on the way (the game's dynamic
weather: rain, snow in Sweden). **Dawn to Dusk**: the same stage at 07:00, 13:00 and 19:00 (the next leg on the next day).

A DNF in any of them costs the truck. They are made a week before they open, one kind each run of
the cron (`makeSides`). `GET /api/career` lists the season's (`sides`: each
with its pay in words, its event, the driver's result); the rules
(`rules.sides`) have each one's pay for every tier; the website's career page shows the season's four.

## Calendar

`GET /career/cal/<steam id>.ics` (`server/src/careercal.js`): an iCalendar feed of the driver's championship, this season
and the next (the rallies, the Finale, the side events with the Weekend Double, the off-season), a reminder a day before a rally closes; it follows the driver (promoted or relegated, the feed changes
with them). `/career/cal.ics` is everyone's. The app's CALENDAR and the website give **Add to Google Calendar**
(`calendar.google.com/calendar/r?cid=webcal://...`), **Add to Outlook** (`outlook.live.com/calendar/0/addfromweb?url=...`),
webcal for Apple's and the rest, and a download (a copy that never changes). Google and Outlook look at a followed
calendar every few hours.

## Pictures

Every page has its own (the user, 17 Dec 2026: "make many more banners, otherwise you just repeat the same picture"): 37 rally
photos from Wikimedia Commons (CC BY, CC BY-SA), in `client/acr_daily/photos/` with the others, each with its author and
licence in `photos.json` and `CREDITS.md` and in SETTINGS > About. `RALLY_PHOTOS` has three to five of each rally (another each
season, another for the rally's card, the strip and the calendar), `PAGE_PHOTOS` the garage's, the podium's, the dealer's two, the
auction house's, the press's and the calendar's, `SIDE_PHOTOS` the side events' (historic cars). A new one: its file, its two
credits, its key in one of those; `test_ig_careerpages` checks that each is there, credited, and used once on a page. The website
keeps its five shots (they are in the Worker, which has 3 MB in all).

## In the game

A career rally is an event like any other, of the tier's stages of the route: DRIVE (on CAREER's page, or in RALLIES) sets it up with the active car
(the app picks it: another car isn't taken), and the car's damage goes on it in SS1's Service Park, where the game's
repair screen has only the minutes the money buys. Leaving the park, the minutes used are paid. At the last finish
line (or a retirement) the car's damage is what the car keeps for the next rally.

### The car's last state

| What happened | What the car keeps |
|---|---|
| A stage finished | Its damage at the finish line (the mod keeps the car as it crossed it: `ACRDAILY_FINISH`). |
| Retired on a stage: in the game, stuck for good, the game closed or crashed, its settings changed | Each part's **lowest life the app read on that stage** (`leagueui._league_track_wreck`, once a second from the mod's `ingame-damage.txt`, a last look as it stops), sent with the DNF. The first look is the car as the Service Park left it, so the park's repairs count. The recovery truck is paid. |
| A stage restarted (a DNF) | The same: a part's life only drops on a stage and the game puts the car back on a restart, so the reading from before it stands. After a finish (the stage started again from its results screen): the car as the line had it. |
| The app or the PC gone on a stage | The app sends its reading with its live position (`POST /api/events/:id/live {wreck}`, when it changes; `career_results.wreck`, cleared at each finish). At the close the entry is a DNF: that reading, and the truck. |
| A DNF with no reading at all (an older app, a DNF between stages) | The car as its last finish line left it. |
| Too little money to mend a part under 40 % | Brought up to 40 % for free as the next rally starts. |
| Repairs bought at a Service Park, then the rally left before the next stage | Paid, and lost: the stored car is the last finish line's (the next stage's first look is what records a park's work). |

## The app

ROAD TO PRO's tabs: the rally first (the user, 15 Dec 2026: "focus more on rally"), then a place each for what is mine,
what is new and what is used (the user, 17 Dec 2026: "Garage should be one tab and auction house should be one ... Similar
with store/dealer (which can contain packs)"): **NEXT RALLY** (the sponsor to pick once a season, the rally open now with
DRIVE, the target and the rival, my car and each part's repair, what the rally pays, where I stand, the season),
**STANDINGS** (the five championships, a tab per group, the promotion and relegation places), **GARAGE** (my cars, their
repairs, the money, my championship: nothing is bought there), **DEALER** (two counters: NEW CARS and PACKS) and **AUCTION
HOUSE** (the lots, and SELL A CAR, where GARAGE's SELL IT leads). From NEXT RALLY: the **CALENDAR** (the 13 weeks, what
comes next, the calendar links, the side events, each with its drawn car and BORROW) and the **PRESS**. **ABOUT**, the last
tab, explains all of it (the user, 22 Dec 2026); there is no START: everyone has a career. CAREER is a tab of the in-game
menu's header too ("Add a career tab on top of the menu as well!"), and HOME's tile.

## Not in this build

- ACR Daily's official LIVE career events (a monthly showdown at a set hour, through `server/src/liverallies.js`).
- Sanctioned events (community events counting for the career): taken out (the user, 14 Dec 2026).
- An AI field to race against when few drivers are in a championship.
- Staff with skills, parts development.
- What was cut on 15 Dec 2026 (crews, insurance, pitches, the image, teams, jobs, reputation): in git before this change.
