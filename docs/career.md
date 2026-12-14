# CAREER

A driver's career in ACR Daily: championships season after season, from Rookie to World, with money to manage
between them. Built on what is there already: the licences (CAREER › LICENCES, `server/src/licences.js`), ACR Daily's
official leagues (`server/src/officialleagues.js`), the events (`server/src/leaguesapi.js`) and the team budget's
Service Park (`server/src/teambudget.js`, the game mod's `drive.lua service_tick`).

Switched on by `CAREER_FROM` (wrangler.toml, the first day; empty = off: no championships made, no API), with
migration 0075. Hidden for now, like the licences: the website's `/career` pages are linked from nowhere and kept out of search
engines (`/career`: the ladder, the season's five rallies and their route, the points, standings, the garage and the
auction house's lots, the money, sponsors and teams, the signed-in driver's career; `/career/licences`: the licences);
the app's CAREER tab is on the test-build branch only until it is released. While it is off, the app's CAREER pages say
it opens soon (the API answers 404) and LICENCES stays open.

**ROAD TO PRO** (the user, 14 Dec 2026, branch `road-to-pro`; the design canvas:
https://claude.ai/artifact/5HyCQPA9uRwTRa4VMDKMdS): seasons of 13 weeks from Tuesday 5 January 2027 (twelve of racing,
the off-season the thirteenth), five events a season of which the best four count, a Season Finale open all of week 12 on a shorter route, a pyramid of
groups of 30 (one championship a tier), a backer for everyone and the brands' seats fought for in a sponsor market, multiple-choice interviews
that shape an image the sponsors look at, a calendar for Google Calendar and Outlook, an HQ of tiles in the app. No
sanctioned events (the user: "Skip sanctioned events, dont introduce them"). Migration 0082 (`server/src/careermarket.js`,
`server/src/careerpress.js`, `server/src/careercal.js`).

**No licence is needed** (the user, 14 Dec 2026: "doing licence as mandatory is a bit tough ... every test passed (with a
medal) gets some kind of money for career instead"): anyone starts a career, promotion is by results alone, and any car
can be bought. The licences pay instead: once a career is on, **every licence test's medal pays once** (Money, below). A
licence is still earned the same way, a medal on all its tests; gold on all of them is the **gold licence**; each pays a
bonus. Migration 0083 (`career_drivers.lic_start`, `league_entries.superrally`).

Server: `server/src/careerdata.js` (the rules and numbers, no database), `server/src/career.js` (the database, the
cron, the API), `server/src/careerauction.js` (the auction house), `server/src/careerhooks.js` (the event hooks: the
start, each stage, the Service Park, the app's budget), `server/src/careerpage.js` (the website), `server/src/careerart.js`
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
| The off-season | **Week 13**, no event: the next season's showroom batch on sale, the next season's team offers, the media day's interview and the pre-season sponsor pitch window. The groups are dealt as the next season starts. |

Every season drives each of the game's five countries once, the order turning with the seasons (`ROTATIONS`: Winter
Monte Carlo, Sweden, Wales, Alsace, Greece; Spring Alsace, Greece, Sweden, Wales, Monte Carlo; Summer Greece, Wales,
Sweden, Alsace, Monte Carlo; Autumn Wales, Alsace, Greece, Sweden, Monte Carlo). Snow only in Winter and in Sweden.

## The ladder

Five tiers, the licences' five, **one championship each** (the user, 14 Dec 2026: "I think the 2 classes thing is
complicated. Why not just have 1 class ... And have historic events instead"). A tier changes only by promotion and
relegation (POST /api/career/champ answers 410). Each tier also has a **historic class**, raced only in its off-week
side events (Side events, below), in a historic car of the driver's own, bought, won or rented.

| Tier | Groups (places) | Championship | Off weeks' historic class |
|---|---|---|---|
| World | 1 (30) | World Rally Series · WR (206 WRC, Xsara WRC) | Group S (Delta S4 Evo2) |
| Continental | 2 (60) | Group A Masters · A8 (Delta Integrale, Impreza S3) | Group B (037, Delta S4) |
| National | 4 (120) | National Rally2 · Rally2 (Polo, i20, Fabia) | Historic H1 (Stratos, 131, Quattro Gr4) |
| Club | 8 (240) | Kit Car Cup · K11 (Peugeot 306 Maxi) | Historic H2 (Alpine A110, Fiat 124) |
| Rookie | as many as it takes | Junior Rally Cup · Rally4 (Peugeot 208) | Historic H3 (Mini, Fulvia, Alfa GTA) |

**The pyramid** (`PYRAMID`; the user: "regroup groups to 1,2,4,8, and rookies. But last 10 people get downgrades";
for a userbase of about 300): groups of 30, each tier twice the groups of the one above. At a season's end **every
group's top 5 go up and its bottom 10 go down** (World: none up; Rookie: the tier's top 80 go up, none down). That keeps
it full: a group loses 15 and gets 15 back, 5 from the group above (its 10 down shared between two) and 10 from the two
groups below (5 each). The tier's up and down are shared out between the groups it has (`shareOf`); a tier with empty
seats sends that many fewer down (they would only come back up). After every championship has ended, **empty seats are
filled from the top down** by the best of the tier below who stayed, each group's P1 first, then the P2s (`vacancyStmts`).

**The opening** (the user: "build with the seeding"): everyone who has started a career by the first season's start
(Tuesday 5 January 2027) is **seeded by ACR Daily driver rating** (`seedStmts`): the best 30 in World, the next 60 in
Continental, 120 in National, 240 in Club, the rest (and anyone with no rating) in Rookie. A seeded driver gets the
**start money of their tier** (`START_MONEY`: the cheapest championship car of the tier and €11,000 × M to run it):

| Tier | Start money |
|---|---|
| Rookie | €25,000 (the 208 and four rallies) |
| Club | €74,000 |
| National | €139,000 |
| Continental | €238,000 |
| World | €556,000 |

After the opening, **everyone starts in Rookie** (€25,000), licence or not, into Rookie's smallest group.

**Groups**: each tier's drivers are dealt into its groups at each season's start by driver rating (`ratings`), the
strongest to each group in turn and back (`dealGroups`), so a tier's groups are as strong as each other; a tier smaller
than its groups has as many groups of 30 as it fills (`groupsFor`). Every group drives the same rallies on the same roads
(one event a championship); its results are placed among the group (`groupView`), so points, prize money (a group's
purse by its own finishers), promotion and relegation, and the sponsors' seats are a group's.

**Any car can be bought**, of any tier and class, at the showroom and at the auction house (the user: "allow to buy cars
outside of your class, just as collection"): only a car of the championship's class races in its rallies (the active
car); a historic car of the tier's class drives its off weeks; the rest are a collection. A rented car is for racing: the
championship's, or the tier's historic class.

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
Park before each pass; Rookie drives the first loop (4), Club 6, National and up all 8. Entry ×1.5, prize money ×2,
points ×1.5 (38-27-23-18-15-12-9-6-3-2, the Power Stage 8-6-5-3-2).

Every career event (the championships' rallies, the side events) is in the game's **Hardcore Mode
with no respawn** (`CAREER_RULES`; the user, 7 Dec 2026): damage, wear, failures and penalties locked at Realistic, and
a car that can't go on is retired (a DNF, below). Each tier's last stage is its **Power Stage**. The stages and their weather
are hidden until a driver's DRIVE; the results show as they come in.

### Superrally

The user, 14 Dec 2026: "Is it possible to do superrally if someone retires on the stage?" Yes: a driver who retires on a
stage of a championship rally (or a side event; not the live Weekend Friendly) may **rejoin once, at the next Service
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
  (the user's pick): rally points and prize money by its place, and the Power Stage's points if fast enough; start money
  and the sponsors' objectives too. In practice it is usually the bottom of the finishers, so rally points only when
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
  group** only (`groupView`). Points, the world championship's: 25-18-15-12-10-8-6-4-2-1 to the top ten of the group;
  the **Power Stage** (the tier's last stage) 5-4-3-2-1 to its fastest five, **for finishers only**. The Finale's ×1.5
  (38-27-23-18-15-12-9-6-3-2; 8-6-5-3-2). A retirement scores nothing (a superrally that finishes is a finisher).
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

- A career can start any day: in Rookie, into its **smallest group** (above). Only the opening seeds by rating.
- The rally open now can still be driven, until it closes. Rallies already closed count as none: the best 4 of 5 makes
  one missed free.
- They are in the standings like everyone: promoted if their points put them in the tier's top 80 (Rookie), never
  relegated from Rookie, where every career starts.
- Sponsors: the backer from the first rally; a brand's seat at the next pitch window (week 6, or the off-season's).
  The media day's interview comes as the career starts.

## Money

Career money is euros, a currency of its own: it is never ACR Daily's credits, can't be bought, sent or cashed.

A new career starts with **€25,000** of savings (was 35,000) and a **backer** (a driver seeded higher at the opening: the
start money of their tier, The ladder): enough for a new 208 Rally4 (€20,000) and about four rallies' running costs with no income at all (a Rookie rally costs about €2,500: the entry 1,200, two
Service Parks about 800, the garage after a clean rally about 500; a crash about 4,000), the €6,000 overdraft behind it
for entries and repairs. A historic H3 car for the off weeks (a Mini, €14,000) comes later, or is borrowed (20 % a side
event, `historicRentShare`: dear on purpose). Everything below is scaled by the tier: Rookie ×1, Club ×2, National ×4,
Continental ×8, World ×16 (the *M* below).

### What comes in

| | |
|---|---|
| Start money | €1,000 × M for finishing a rally. |
| The backer | €300 × M each championship rally started (finished or not): every driver's, no slot, no objective. |
| Prize money | A rally's purse, €15,000 × M (Finale ×2), 25-18-15-12-10-8-6-4-2 % to the top nine. A small field gets less: × (0.4 + 0.06 a finisher), at most × 1 (10 finishers). |
| The season | Top five of a championship: €15,000 / 9,000 / 6,000 / 4,000 / 2,500 × M. Promoted: €10,000 × the new tier's M. |
| Sponsors | A retainer each rally started, a bonus for each rally's objective met, a bonus for the season's goal (below). |
| A team | A season's budget to spend, a salary, bonuses (below). |
| Jobs | This week's three side jobs in the rest of ACR Daily (below). |
| Licences | Each licence test's medal once, won while the career is on: bronze €150, silver €300, gold €550 in all (a better medal later pays the difference: silver +150, gold +250); €4,000 a licence (a medal on all its tests), €3,000 the gold licence. × the licence's tier's M (a Club licence's medals pay twice a Rookie's, whoever wins them). Medals held as the career starts (`lic_start`) pay nothing, only a better one after (`licenceMoney`). |
| Cars | A sale at the auction house (less the house's 5 %), or the house's 60 % at once (below). |

### What goes out

| | |
|---|---|
| Entry fee | €1,200 × M a rally (Finale ×1.5), paid as SS1 starts. |
| Service parks | €50 × M a minute of the game's mechanics. The game's own repair screen offers only the repairs the money left buys (the mod sets its time; at most 60 minutes). Paid as the car leaves the park. |
| Garage repairs | Between rallies, any part put back to new: €8 × M a point of the part's life × the part's weight (engine 3, gearbox 2, radiator 1, the rest 1). Not repaired, the car starts the next rally as it ended the last one: the damage is put back on it in the first Service Park (its repair there by the minute). |
| Recovery | €500 × M for a DNF (the truck that fetches the car). |
| Crew | **Privateer** (nothing, full prices), **Semi-pro** (€500 × M a rally: service ×0.75, garage −15 %), **Works crew** (€1,200 × M a rally: service ×0.5, garage −30 %). |
| Insurance | €450 × M a rally: 75 % of every garage bill above €150 × M paid by the insurer. |
| Cars | Bought new at the dealer, won at the auction house, or rented (10 % of the price each rally started; given back only once its repairs are paid: the user, 14 Dec 2026, refused with 402 without the money). |

Money below zero is an overdraft, down to −€6,000 × M, with 4 % of it charged every week. Under that, no new entry
until there is money again: the jobs and the licences always pay, and a car can be sold.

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
podiums, a works team's car), whoever owns it next.

**The dealer** sells new cars, built in a numbered run each season: Rookie cars 40, Club 30, National 20, Continental
12, World 8 (a car's run is its lowest tier's). Each is chassis *#n of the run* of its season's batch. When a run is
gone, it is gone until next season's batch; meanwhile, the auction house. The dealer also rents.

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
  none and it races in their championship, else a collection car); the seller is paid less the house's 5 %. Under the reserve, or no bid: back to the seller's garage.
- The house buys any car at once for 60 % of its guide price, and puts it up. Each week it puts up two lots of its own
  for each tier (some wrecks, some ex-works); a works team's lent cars go to it when the contract ends. A house lot
  no one buys is gone.
- `GET /api/career/auctions` (anyone: the lots, and a signed-in driver's bids and lots), `POST
  /api/career/auction/list`, `/auction/bid`, `/auction/withdraw`; `POST /api/career/car/sell` (to the house).

### Sponsors: a backer for everyone, the brands' seats fought for

The user, 14 Dec 2026: "Design how you attract sponsors. Is everyone given a sponsor? Do you have to fight for it with
other drivers online?"; their pick: a backer for everyone, the brands' seats fought for (`server/src/careermarket.js`).

- **The backer**: every driver's, from the start: €300 × M a rally started. Nobody starts a season with nothing.
- **The brands** (thirteen, made up, each with a logo, what it pays for, and **the image it wants**: Showman, Professional
  or Fan favourite) have **a few seats in each group**: Rookie 2, Club 3, National 3, Continental 4, World 4 (Rookie: 8
  brands × 2 = 16 seats for a group of 24 with one slot each). Sponsor slots on the car: Rookie 1, Club and National 2,
  Continental and World 3.
- **Pitch windows**: the off-season week (for the whole next season; the first season's runs until 5 January 2027) and
  week 6 (the seats still free, for the rest of the season). A driver pitches to up to 3 brands of their tier (and
  reputation), in their order (`POST /api/career/pitch {brands}`).
- **A pitch's score** (0-100): 40 % results (the place in the group: last season's for the pre-season window, this
  season's so far for week 6; none yet: 50), 30 % reputation (to 100), 30 % the image's fit (the trait the brand wants);
  a Sponsor Day finished this season adds 15 for its host. The pitches and their scores are **public** and move until
  the close (`market` in GET /api/career: each brand's seats, who pitches, the board).
- **The close** (the cron, `closePitches`): each group's pitches matched as a **stable match** (`matchPitches`: drivers
  ask in their order, each brand keeps its best pitches for its free seats; a driver with two slots can win two). The
  contract's retainer is ×0.8 to ×1.2 by the image's fit at the close; the others are told who took the seats.
- **Kept, or not** (the user's pick: "Warning, then drop"): a brand's objective missed 3 rallies running, or the trait it
  wants under 30: a warning; the next time, it ends the contract (`dropped`; what it paid is kept).

| Sponsor | Wants | Each rally | The season's goal |
|---|---|---|---|
| Kestrel Fuels | Showman | top 5 | top 3 in the championship |
| Halden Insurance | Professional | finish with no part under 80 % | no DNF in 4 rallies or more |
| Nordlys Tyres | Fan favourite | top 3 on snow or gravel | 2 such podiums |
| Bramble Coffee | Fan favourite | finish | all 5 rallies finished |
| Ferrovia Logistics | Professional | each stage won (3 at most) | 8 stage wins |
| Copperline Telecom | Showman | better than the rally before | higher than last season |
| Atlas Brakes | Professional | finish without a penalty | 4 such rallies |
| Vireo Energy | Fan favourite | top 3 on the Power Stage | 3 such rallies |
| Marlow Watches | Professional | within 5 % of the winner | 3 such rallies |
| Granite Bank | Professional | (a big retainer) | top 3 in the championship |
| Pinewood Outdoor | Fan favourite | top 5 on gravel | 2 such rallies |
| Riviera Motors | Showman | top 5 on tarmac | 2 such rallies |
| Northwind Air | Showman | beat your rival (one you called out, or the driver just above you) | 3 rivals beaten |

### The press and the image

The user: "design that how you answer in interviews (multiple choice questions) affect the sponsors, similar as in F1";
their picks: after each rally and a pre-season media day, the answers public quotes (`server/src/careerpress.js`).

- **The image**: three traits, 0-100, from 50: **Showman**, **Professional**, **Fan favourite**. Each answer moves one
  or two by 2 to 8; a week moves each back toward 50 by 1, so the latest answers count most.
- **After each championship rally** (as it settles): 3 questions picked for how it went (a win, a podium, points, the
  back of the field, a retirement; the rival beaten or not; the Finale), open until the next rally opens.
- **The media day**: 5 questions as the off-season starts (and as a career starts), before the sponsor pitches.
- Not answered by the close: "no comment" (Fan favourite −2 a question). A week's job may be "Answer the press".
- **Public**: the answers are quotes (`GET /api/career/quotes`, the website's career page, the driver's own). Some
  answers **call out a rival** (the winner, or the rival): they are told in their news, and each is the other's rival
  for the season (Northwind Air pays for beating them).

| Sponsor | Each rally | The season's goal |
|---|---|---|
| Kestrel Fuels | top 5 | top 3 in the championship |
| Halden Insurance | finish with no part under 80 % | no DNF in 4 rallies or more |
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
| Northwind Air | beat your rival (the driver just above you in the standings as the rally opened) | 3 rivals beaten |

### Teams (the manufacturers' budget)

Twelve teams (made up, each with its crest), each running one make's cars. A team offers a driver who has shown something (reputation,
last season's place) a contract for the rest of the season:

- **Supported**: you drive your own car of the team's make; the team gives you a season's budget (€20,000 × M) that
  pays your entries, service, garage, crew and insurance first, and €2,500 × M for each podium. Its target: the top
  half of the championship.
- **Works**: the team lends you a new car of its make (it goes to the auction house at the season's end); a budget of
  €35,000 × M, a salary of €2,000 × M each rally finished, and a quarter of the budget left at the season's end as a
  bonus. Its target: the top 3. Each rally it sets a challenge too (beat a rival make's best driver, a podium, a stage
  win), €1,750 × M.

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
a licence gold; a REMIX finished; a CODRIVER run finished; the press answered. €250 to €500 × M each.

### Reputation

Earned rally by rally (a start, a finish, a podium, a win, stage wins, sponsors' objectives met, promotion) and lost
(a DNF, relegation, a team's target missed). It opens the better sponsors and the teams: *Unknown* (0), *Promising*
(25), *Respected* (75), *Star* (150), *Legend* (300).

## Side events (the off weeks)

The user, 7 Dec 2026: "add some events in the calendar. Random test day. Or fan show (both can be single player). Or
some sponsor event to get sponsors. Or a friendy custom multiplayer which 2 timeslots on satutday and sunday (but can
only take part once ...). But they are not included in the championship standings but u get money."
(`server/src/careerdata.js` `SIDES`, `sideCalendar`; `server/src/careersides.js`.)

Each off week has one of three single-player events, in an order drawn for the season, open from its Tuesday to the
next; one of the three weeks (drawn too) also has the **Weekend Friendly**. All are career events of the driver's own
championship, driven in **the tier's historic class** (the user: "have historic events instead"; `HISTORIC`, `eventCarOf`):
a historic car of the driver's own (bought, won or rented: the newest of the class; the championship car stays the active
one), Hardcore Mode with no respawn, the car's damage in and out, the Service Park by the minute, a DNF's truck paid.
None costs an entry, a crew fee or a premium; a borrowed (rented) historic car costs **20 % of its price** an event
(`ECON.historicRentShare`, double a championship car's 10 %; the user: "you can borrow a car (expensive) or you can use
your own (encourages to buy more cars)"): a Rookie's Mini €2,800, about what the event pays. None counts in the standings (the
events have no season). The pay is × the tier's M (Rookie's below).

| Event | What | Pays (Rookie) | Reputation |
|---|---|---|---|
| **Test Day** | 3 stages on the next rally's roads: a team's test programme. | €350 a stage finished (a DNF keeps the stages before it), €600 more for a car back with no part under 80 %. | +3 finished |
| **Fan Show** | 2 short stages (14 km at most) on the last rally's roads, in front of the crowds. | An appearance fee of €400 + €10 a point of reputation (€1,500 at most), and €1,200 / €700 / €400 to the three fastest career drivers. | +4, +2 for the fastest |
| **Sponsor Day** | 3 stages hosted by a sponsor who looks at the tier (its name on the event: *Nordlys Tyres Day · Wales*). | €500, and **15 more on the next pitch** to that sponsor (the sponsor market). | +3 |
| **Weekend Friendly** | 4 stages, **live, one car at a time** (a championship's live round: `custom_events` owned by ACR Daily, private to the championship), on its **Saturday at 18:00 UTC** and again on its **Sunday at 14:00 UTC**. Registration from the week's start (its Tuesday) (the app's SEASON page: REGISTER, or the event's page `/c/<id>`); a driver is in **one of the two** (refused at the sign-up and again at the start). | €400 to finish, and €4,000 split 40-25-15-10-6-4 % among the career finishers. | +4, +2 for the winner |

A DNF in any of them costs 2 reputation, and the truck. They are made a week before they open, one kind each run of
the cron (`makeSides`); a Weekend Friendly session's rally is made as it starts (`liverallies.publish` writes its
`career_rounds` row: kind `side`, side `friendly`, no its week). `GET /api/career` lists the season's (`sides`: each
with its pay in words, its event, the driver's result; the friendly's two sessions with their sign-ups); the rules
(`rules.sides`) have each one's pay for every tier; the website's career page shows the season's four.

## Calendar

`GET /career/cal/<steam id>.ics` (`server/src/careercal.js`): an iCalendar feed of the driver's championship, this season
and the next (the rallies, the Finale, the side events and the Weekend Friendly's two sessions, the week-6 pitch window,
the off-season), a reminder a day before a rally closes; it follows the driver (promoted or relegated, the feed changes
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
| Repairs bought at a Service Park, then the rally left before the next stage | Paid, and lost: the stored car is the last finish line's (the next stage's first look is what records a park's work). |

## The app

ROAD TO PRO's tabs (the user: "a special HQ menu ... make use of the tiles, tabs"): **HQ** (a menu of tiles: the next
event as the big one, the calendar, the standings, management, the garage, the showroom, the auction house; the press
waiting, the news, this week's jobs), **NEXT EVENT** (the rally open now with DRIVE, my part of the route, my car and its
repairs, this rally's money), **CALENDAR** (the 13 weeks, what comes next, the calendar links, the side events),
**STANDINGS** (the five championships, a tab per group, the promotion and relegation places), **GARAGE & SHOWROOM** (the
cars, the crew and insurance; the batch on sale, every tier's: my championship's first, the rest for the collection), **AUCTION HOUSE** (my tier,
all, drivers' lots, the house's lots with their story, mine), **MANAGEMENT** (the sponsors and the backer, the team,
the crew and insurance, the money, the reputation and the image), and from them the **SPONSOR MARKET** (pitches) and
the **PRESS** (an interview, question by question, each answer's effect shown). Before a career, START HERE starts it
(no licence needed) and a panel says what the licence medals pay.

## Not in this build

- ACR Daily's official LIVE career events (a monthly showdown at a set hour, through `server/src/liverallies.js`).
- Sanctioned events (community events counting for the career): taken out (the user, 14 Dec 2026).
- An AI field to race against when few drivers are in a championship.
- Staff with skills, parts development.
