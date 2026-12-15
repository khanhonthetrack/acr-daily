# CAREER

A driver's career in ACR Daily: championships season after season, from Rookie to World, with money to manage
between them. Built on what is there already: the licences (CAREER › LICENCES, `server/src/licences.js`), ACR Daily's
official leagues (`server/src/officialleagues.js`), the events (`server/src/leaguesapi.js`) and a league team budget's
Service Park (`server/src/teambudget.js`, the game mod's `drive.lua service_tick`).

Switched on by `CAREER_FROM` (wrangler.toml, the first day; empty = off: no championships made, no API), with
migration 0075. Hidden for now, like the licences: the website's `/career` pages are linked from nowhere and kept out of search
engines (`/career`: the ladder, the season's five rallies and their route, the points, standings, the garage and the
auction house's lots, the money, the sponsor, the signed-in driver's career; `/career/licences`: the licences);
the app's CAREER tab is on the test-build branch only until it is released. While it is off, the app's CAREER pages say
it opens soon (the API answers 404) and LICENCES stays open.

**ROAD TO PRO** (the user, 14 Dec 2026, branch `road-to-pro`; the design canvas:
https://claude.ai/artifact/5HyCQPA9uRwTRa4VMDKMdS): seasons of 13 weeks from Tuesday 5 January 2027 (twelve of racing,
the off-season the thirteenth), five events a season of which the best four count, a one-day Season Finale, even groups
past 30 drivers, a calendar for Google Calendar and Outlook. No sanctioned events (the user: "Skip sanctioned events,
dont introduce them"). Migration 0082.

**Less to manage, more rally** (the user, 15 Dec 2026, on the players' feedback: "Lets cut on management and focus more
on rally. I like rivals (beat this rival) and target (set by sponsors btw)"; "i like the thing about damage carrying
over"; "i liked paying money for repairs"): one sponsor a season, which sets each rally's **target** and **rival**
(`server/src/careersponsor.js`); repairs the one bill, the damage carried over; nobody below zero. Cut: entry fees, crews,
insurance, renting, the overdraft, sponsor pitches and seats, the image, teams' contracts, weekly jobs, reputation.

A career starts with the **Rookie licence**: a medal (bronze or better) on each of its 15 tests. Every licence is
earned the same way, a medal on all its tests; gold on all of them is the **gold licence**, a bonus.

Server: `server/src/careerdata.js` (the rules and numbers, no database), `server/src/career.js` (the database, the
cron, the API), `server/src/careersponsor.js` (the sponsor, the target, the rival), `server/src/careerauction.js` (the auction house), `server/src/careerhooks.js` (the event hooks: the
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

## The year

| | |
|---|---|
| A year | 4 seasons of 13 weeks (91 days), from `CAREER_EPOCH` (**Tuesday 5 January 2027**, 00:00 UTC; the user: "Season starts from first tuesday of 2027"). 4 × 13 weeks = 364 days, so every season starts on a Tuesday (Spring 6 April, Summer 6 July, Autumn 5 October, Winter 2028 4 January). |
| Seasons | Named by the weather they get: **Winter** (January to March), **Spring**, **Summer**, **Autumn**, and their year: *Winter 2027*, *Spring 2027*... |
| A week | Tuesday 00:00 UTC to the next Tuesday. |
| Events | **Five** a season, the championship's rounds: rallies in weeks **1-2, 4-5, 7-8 and 10-11** (open two weeks each), and the **Season Finale in week 12** (open one week). **The best 4 of the 5 count** (the user: "It's 1-12 and 13 is free. So 1-2, 4-5, 7-8, 10-11 and 12. Only performance from best 4 out of 5 events is counted"). |
| Off weeks | Weeks 3, 6 and 9: the **side events** (below). No points. |
| The season's end | As the Finale closes (week 12's end): the standings are final, prize money paid, drivers promoted and relegated, contracts end. |
| The off-season | **Week 13**, no event: the next season's showroom batch on sale and its sponsor offers, the media day's interview. The groups and the rivals are dealt as the next season starts. |

Every season drives each of the game's five countries once, the order turning with the seasons (`ROTATIONS`: Winter
Monte Carlo, Sweden, Wales, Alsace, Greece; Spring Alsace, Greece, Sweden, Wales, Monte Carlo; Summer Greece, Wales,
Sweden, Alsace, Monte Carlo; Autumn Wales, Alsace, Greece, Sweden, Monte Carlo). Snow only in Winter and in Sweden.

## The ladder

Five tiers, the licences' five. Each tier has two championships, one **Modern** and one **Historic**; a driver
races one of their tier's, **one championship a whole season** (the user, 14 Dec 2026: "pick and commit to one - just
to make it simple ... only at the beginning of the season"). Modern and Historic switch **only at the beginning of a
season**: in the off-season week (for the next season) or in the season's first week before the driver starts a rally
of it (switchWindow; POST /api/career/champ). The points stay where they were
won, and the new championship needs a car of its class. No stepping down a tier: only promotion and relegation move a
driver between tiers, on the same side (the Historic Trophy's top goes up to the Classic Club Series).

| Tier | Licence to get in | Modern | Historic |
|---|---|---|---|
| Rookie | Rookie (to start a career) | Junior Rally Cup · Rally4 (Peugeot 208) | Historic Trophy · H3 (Mini, Fulvia, Alfa GTA) |
| Club | Club | Kit Car Cup · K11 (Peugeot 306 Maxi) | Classic Club Series · H2 (Alpine A110, Fiat 124) |
| National | National | National Rally2 · Rally2 (Polo, i20, Fabia) | National Historic · H1 (Stratos, 131, Quattro Gr4) |
| Continental | Continental | Group A Masters · A8 (Delta Integrale, Impreza S3) | Group B Trophy · B (037, Delta S4) |
| World | World | World Rally Series · WR (206 WRC, Xsara WRC) | Group S Legends · S (Delta S4 Evo2) |

**Everyone starts in Rookie** (Modern or Historic), with the Rookie licence. A tier's licence is needed to be promoted
into it and to **buy its cars** (at the showroom and at the auction house: a driver may buy ahead, before racing there).

**Groups** (the user: "Figure out a way to distribute people"): a championship of more than 30 drivers is split into
groups of 20 to 30 (`groupsFor`: 70 drivers make three), dealt at each season's start by driver rating (`ratings`), the
strongest to each group in turn and back (`dealGroups`), so each group's field is as strong as the others. A driver who
joins mid-season, or changes championship, goes into the smallest group (a new one past 30). Every group drives the same
rallies on the same roads (one event a championship); its results are placed among the group (`groupView`), so points,
prize money (a group's purse by its own finishers), promotion and relegation, targets and rivals are a group's.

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
delegation/relegation happens"): one day, a loop of 4 roads driven twice (8 stages: an event's most in a day), a Service
Park before each pass; Rookie drives the first loop (4), Club 6, National and up all 8. Prize money ×2,
points ×1.5 (90 for the win, 33 for P10, 2 for P30; the Power Stage 15-14-12-11-9-8-6-5-3-2).

Every career event (the championships' rallies, the side events) is in the game's **Hardcore Mode
with no respawn** (`CAREER_RULES`; the user, 7 Dec 2026): damage, wear, failures and penalties locked at Realistic, and
a car that can't go on is retired (a DNF, below). Each tier's last stage is its **Power Stage**. The stages and their weather
are hidden until a driver's DRIVE; the results show as they come in.

### Points, promotion, relegation

- Points to **every finisher** of a group (30 at most), so the midfield and the relegation places are fought for too
  (players' feedback, 15 Dec 2026): 60-50-43-38-34-31-28-26-24-22 for P1 to P10, then 20 for P11 and one less a place, to
  1 for P30; a DNF nothing. The Power Stage 10 to 1 for its ten fastest (finishers only). The Finale's ×1.5. **The
  best 4 of the 5 count**: once all five have run, the lowest is dropped (missing one is the drop).
- At the season's end, of the drivers who started 3 rallies or more, **in each group**:
  - the **top 20 %** (at least one: the champion) go **up** a tier, if they hold the next tier's licence. Without it the
    promotion waits for them until the end of the next season: earned in its first four weeks, they move up at once;
    later, at that season's end.
  - the **bottom 15 %** go **down** (not from Rookie).
- Nobody moves a tier on their own: only promotion and relegation (a promotion that waits for its licence is taken as
  soon as the licence is earned in the next season's first four weeks).
- World's top three are the season's legends: a place in the hall of fame on the website.

## Money

Career money is euros, a currency of its own: it is never ACR Daily's credits, can't be bought, sent or cashed.

A new career starts with **€25,000** of savings: a new Mini Cooper S (€14,000) or 208 Rally4 (€20,000), and money for its
repairs. Everything below is scaled by the tier: Rookie ×1, Club ×2, National ×4, Continental ×8, World ×16 (the *M*
below).

### What comes in

| | |
|---|---|
| The sponsor | €1,000 × M a rally finished; the target met €500 / 1,000 / 2,000 × M (Safe / Fair / Bold); the rival beaten €750 × M. |
| Prize money | A rally's purse, €15,000 × M (Finale ×2), 25-18-15-12-10-8-6-4-2 % to the top nine. A small field gets less: × (0.4 + 0.06 a finisher), at most × 1 (10 finishers). |
| The season | Top five of a championship: €15,000 / 9,000 / 6,000 / 4,000 / 2,500 × M. Promoted: €10,000 × the new tier's M. |
| Licences | €150 × M the first gold on each licence test, €4,000 × M a licence, €3,000 × M the gold licence (M of the licence's tier), once each. |
| Side events | Below. |
| Cars | A sale at the auction house (less the house's 5 %), or the house's 60 % at once. |

### What goes out: repairs, and cars

**Rookie pays half** for its repairs and its truck (× 0.5); full price from Club.

| | |
|---|---|
| Service parks | €50 × M a minute of the game's mechanics. The game's own repair screen offers only the repairs the money left buys (the mod sets its time; at most 60 minutes). Paid as the car leaves the park. |
| Garage repairs | Between rallies, part by part, back to new: €8 × M a point of the part's life × the part's weight (engine 3, gearbox and turbo 2, the rest 1), at the **car's own** tier's price. Not repaired, the car starts the next rally as it ended the last one: the damage is put back on it in the first Service Park (its repair there by the minute). |
| The truck | €500 × M for a DNF. |
| Cars | Bought new at the dealer, or won at the auction house. |

**Nobody goes broke:**

- No money below zero: a bill that can't be refused (the Service Park's minutes, the truck) takes what there is (`billStmt`).
- **The free patch-up** (`patchUp`): as a rally starts, the parts under 40 % that the driver can't pay to mend are brought
  up to 40 %. With the money for it, they start as they are: the driver's own choice.
- **The loan car** (`loanFor`, POST /api/career/car/loan): no car of the championship's class and not the money for its
  cheapest: the sponsor lends that one, until the driver has one of their own or the season ends. It can't be sold.

What it comes to, with the Fair offer (a clean rally: 16 minutes of service and a light garage bill, about €640 in Rookie;
a crash about €1,770): P15 with two retirements and half the goals met ends a Rookie season about level; P5 makes about
€19,000, and promoted has about €61,000 with the savings, the promotion, the licence and the old car sold, for a Club car
of 34,000 (Historic) or 52,000 (Modern). In Club and up, two crashes a season cost more than the midfield earns: the
savings, then the patch-up.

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

A driver owns any number of cars and races one (the **active** car, of their championship's classes). Each keeps
its condition (every part's life, as the game had it at its last finish line), its km, its rallies and its story (wins,
podiums, an ex-works car), whoever owns it next.

**The dealer** sells new cars, built in a numbered run each season: Rookie cars 40, Club 30, National 20, Continental
12, World 8 (a car's run is its lowest tier's). Each is chassis *#n of the run* of its season's batch. When a run is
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
  none); the seller is paid less the house's 5 %. Under the reserve, or no bid: back to the seller's garage.
- The house buys any car at once for 60 % of its guide price, and puts it up. Each week it puts up three lots of its own
  for each tier (some wrecks, some ex-works). A house lot no one buys is gone.
- `GET /api/career/auctions` (anyone: the lots, and a signed-in driver's bids and lots), `POST
  /api/career/auction/list`, `/auction/bid`, `/auction/withdraw`; `POST /api/career/car/sell` (to the house).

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
  finished: a draw. A rival who never started is stood in for at the close by the starter closest in rating. The season's
  score counts the real rival only. The page shows the gap over the stages both have driven.
- Missing either costs nothing but its bonus.

### The press

After each championship rally (as it settles: 3 questions picked for how it went) and at the media day (as the off-season
and a career start: 5), multiple-choice interviews whose answers are public quotes (`GET /api/career/quotes`, the website's
career page); a rival or a winner called out is told. For fun: nothing depends on it.

## Side events (the off weeks)

The user, 7 Dec 2026: "add some events in the calendar. Random test day. Or fan show (both can be single player). Or
some sponsor event to get sponsors. Or a friendy custom multiplayer which 2 timeslots on satutday and sunday (but can
only take part once ...). But they are not included in the championship standings but u get money."
(`server/src/careerdata.js` `SIDES`, `sideCalendar`; `server/src/careersides.js`.)

Each off week has one of three single-player events, in an order drawn for the season, open from its Tuesday to the
next; one of the three weeks (drawn too) also has **Weekend Warriors**, open its Friday to its Sunday. All are career events of the driver's own
championship: the active career car, Hardcore Mode with no respawn, the car's damage in and out, the Service Park by
the minute, a DNF's truck paid. None counts in the standings (the events have no season). The pay is × the tier's M (Rookie's below).

| Event | What | Pays (Rookie) |
|---|---|---|
| **Test Day** | 3 stages on the next rally's roads: a team's test programme. | €350 a stage finished (a DNF keeps the stages before it), €600 more for a car back with no part under 80 %. |
| **Fan Show** | 2 short stages (14 km at most) on the last rally's roads, in front of the crowds. | An appearance fee of €700, and €1,200 / €700 / €400 to the three fastest career drivers. |
| **Sponsor Day** | 3 stages hosted by a sponsor who looks at the tier (its name on the event: *Nordlys Tyres Day · Wales*). | €1,200 to finish. |
| **Weekend Warriors** | 4 stages on the next rally's roads, single player like the others, open from its **Friday 00:00 to its Monday 00:00 UTC** (a live Weekend Friendly at two set times until 15 Dec 2026: the user wanted no synced event). | €400 to finish, and €4,000 split 40-25-15-10-6-4 % among the career finishers. |

A DNF in any of them costs the truck. They are made a week before they open, one kind each run of
the cron (`makeSides`). `GET /api/career` lists the season's (`sides`: each
with its pay in words, its event, the driver's result); the rules
(`rules.sides`) have each one's pay for every tier; the website's career page shows the season's four.

## Calendar

`GET /career/cal/<steam id>.ics` (`server/src/careercal.js`): an iCalendar feed of the driver's championship, this season
and the next (the rallies, the Finale, the side events with Weekend Warriors, the off-season), a reminder a day before a rally closes; it follows the driver (promoted or relegated, the feed changes
with them). `/career/cal.ics` is everyone's. The app's CALENDAR and the website give **Add to Google Calendar**
(`calendar.google.com/calendar/r?cid=webcal://...`), **Add to Outlook** (`outlook.live.com/calendar/0/addfromweb?url=...`),
webcal for Apple's and the rest, and a download (a copy that never changes). Google and Outlook look at a followed
calendar every few hours.

## In the game

A career rally is an event like any other, of the tier's stages of the route: DRIVE (on CAREER's page, or in RALLIES) sets it up with the active car
(the app picks it: another car isn't taken), and the car's damage goes on it in SS1's Service Park, where the game's
repair screen has only the minutes the money buys. Leaving the park, the minutes used are paid. At the last finish
line (or a retirement) the car's damage is what the car keeps for the next rally.

### The car's last state

| What happened | What the car keeps |
|---|---|
| A stage finished | Its damage at the finish line (the mod keeps the car as it crossed it: `ACRDAILY_FINISH`). |
| Retired on a stage: in the game, stuck (no respawn), the game closed or crashed, its settings changed | Each part's **lowest life the app read on that stage** (`leagueui._league_track_wreck`, once a second from the mod's `ingame-damage.txt`, a last look as it stops), sent with the DNF. The first look is the car as the Service Park left it, so the park's repairs count. The recovery truck is paid. |
| A stage restarted (a DNF) | The same: a part's life only drops on a stage and the game puts the car back on a restart, so the reading from before it stands. After a finish (the stage started again from its results screen): the car as the line had it. |
| The app or the PC gone on a stage | The app sends its reading with its live position (`POST /api/events/:id/live {wreck}`, when it changes; `career_results.wreck`, cleared at each finish). At the close the entry is a DNF: that reading, and the truck. |
| A DNF with no reading at all (an older app, a DNF between stages) | The car as its last finish line left it. |
| Too little money to mend a part under 40 % | Brought up to 40 % for free as the next rally starts. |
| Repairs bought at a Service Park, then the rally left before the next stage | Paid, and lost: the stored car is the last finish line's (the next stage's first look is what records a park's work). |

## The app

ROAD TO PRO's tabs, three (the user, 15 Dec 2026: "focus more on rally"): **NEXT RALLY** (the sponsor to pick once a
season, the rally open now with DRIVE, the target and the rival, my car and each part's repair, what the rally pays, where
I stand, the season), **STANDINGS** (the ten championships, a tab per group, the promotion and relegation places) and
**GARAGE** (the cars, the money, my championship, the showroom). From them: the **CALENDAR** (the 13 weeks, what comes
next, the calendar links, the side events), the **AUCTION HOUSE** and the **PRESS**. Without the Rookie licence, START sends
the driver to LICENCES.

## Not in this build

- ACR Daily's official LIVE career events (a monthly showdown at a set hour, through `server/src/liverallies.js`).
- Sanctioned events (community events counting for the career): taken out (the user, 14 Dec 2026).
- An AI field to race against when few drivers are in a championship.
- Staff with skills, parts development.
- What was cut on 15 Dec 2026 (crews, insurance, pitches, the image, teams, jobs, reputation): in git before this change.
- A pyramid that keeps its shape: 20 % up and 15 % down make the higher tiers grow past the lower ones in time; about
  twice as many down as up would hold them (proposed 15 Dec 2026, not decided).
