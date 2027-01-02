# Rallies, championships, 1V1s and cups

Everything here is driven from ONLINE RALLIES in the game (its RALLIES, 1V1 and CUPS tabs) and organized on the
website. The rules every run follows are in [rules.md](rules.md).

Code: `server/src/leagues.js` (rules and standings), `leaguesapi.js` (the API), `leaguepages.js` (the pages),
`client/acr_daily/leagues.py` (setting events up in the game) and `leagueui.py` / `ig_comp.py` (the app's side). In
the code and the database a championship is a *league*, and every 1V1, cup and ranked session runs on a hidden
league of its own, so they all share the same driving, timing and standings.

## Rallies

A rally is a single event anyone signed in can make on the website (`/rallies/new`). Its maker picks who can drive it:

- **public**: it shows up in every driver's app, and driving it is joining it;
- **private**: only with its invite link (`/join/<code>`);
- **hidden**: on no list at all, joined by code only.

The maker stewards it, can edit it, copy it as a new one or delete it. A driver can have three rallies open or coming
at once. The list of rallies and championships is `/rallies`.

## Championships

Championships are clubs, like DiRT Rally's and EA WRC's: a group of drivers running their own events over seasons.
Only **Community organizers** can make one (a rank the admin gives: `admin.py organizer <steam id>`). Anyone can join
a public championship. For a private one, a driver asks to join with a short message and the championship's admins
accept or decline (they can also add a driver directly). A hidden championship is on no list and is joined by its
code or invite link.

| | |
|---|---|
| Roles | The **owner** changes the settings, banner and Discord posts, picks the admins and can delete it. **Admins** make events and seasons, handle join requests, add, remove or ban members, and steward. |
| Seasons | Each season takes some of the championship's events (an event outside any season is a one-off), with its own points table (WRC's 25-18-15-12-10-8-6-4-2-1 plus a point for every other finisher by default), an optional Power Stage bonus (5-4-3-2-1 for the fastest on each event's last stage) and a number of worst rounds dropped. |
| Class lock | A season's setting, off by default. A driver keeps the class of the first round they start (from SS1 on, a DNF included) for the whole season and may change cars within it. Every round then needs the same classes. The app is sent only the cars of the driver's class, so no app update was needed (`classlock.js`). |
| Rating limits | A season's lowest and highest daily rating, either or both, off by default. Checked once, as a driver starts their first round of the season (a live round: as they register). After that they stay in, whatever their rating does. Without a rating a driver counts as 1500 (`classlock.js`). |
| Exceptions | The owner and admins can let a driver in outside the rating limits, and put a driver in another class in a season with the class lock: under **Drivers of this season** on the championship's page. A new class applies from the next round the driver starts. |
| Divisions | Up to six (PRO and AM, for example). Each driver is put in one, and every event and season gets standings per division too. |
| Teams | Either the championship's own teams (made by its admins, with a tag, a colour and a manager; drivers placed by the admins, by themselves or by their team's manager) or ACR Daily's teams (`/teams`). An entry keeps the team its driver drove it for. A season can run a team championship: everyone's points added up, the best few drivers re-ranked as the WRC's manufacturers are, team results by summed times, average or places, or the best drivers' season points. Teams can nominate their scoring drivers before each event. Scoring: `server/src/teamscore.js`, `leagueteams.js`. |
| Team budget | A season can give every team the same credits to spend (the championship's own credits, never ACR Daily's). Each car's entry is paid as it starts SS1, and service park repairs are paid by the minute: the game's repair screen only offers what the team can still afford. The staff can grant or fine credits, with a reason everyone sees. `server/src/teambudget.js`. |
| Live rounds | A round can be run live instead of over days: drivers register, then start one car at a time as in a custom event (see [ranked-and-custom.md](ranked-and-custom.md)), and the results count in the season. |
| Discord | The owner can paste a webhook of one of their own Discord channels. The server posts there when an event opens, when it has 24 hours left, and its results with the season's standings (`leaguediscord.js`). |
| Your website | The owner can also give their site's address: once each event closes, its results (and the season's standings) are POSTed there as signed JSON. See [website.md](website.md). |
| Comments | Drivers' comments on their stages go to the organizers. The owner chooses whether drivers may also make theirs public (shown on the event page once it closes), whether all are public, or none. |

**Official championships** are ACR Daily's own, made from a JSON file by the admin
(`admin.py league new tools/leagues/<file>.json`): run by "ACR Daily", with the drivers named in the file as its
admins, marked official and listed first. Their rounds come from a plan: one event a week, each in the next rally of
the plan's list, its stages and weather drawn by the server and hidden until the round ends
(`server/src/officialleagues.js`).

## Events

An event is a Rally Weekend in the game, built on the website (`/l/<id>/new` for a championship, `/rallies/new` for a
rally) or imported from a spreadsheet.

- **Stages.** 1 to 16, over up to four days, each day opening with a service park, with more service parks between
  stages if wanted. Each stage has its own weather, start time and, optionally, the weather it turns to during the stage
  (the game's dynamic weather, at the same moment of everyone's run). A rally's or championship event's stage can also
  start on a road the organizer picks (dry, damp, wet, soaked, some snow, snow-covered), from app 0.2.35. An event can mix countries. Each country is
  driven as a leg of its own, and so is a fourth day (the game's own menus stop at three). CONTINUE sets up the next
  leg in the running game, without a restart.
- **Shakedown.** Optional, for rallies and championship events: one more stage before SS1, on day 1 and on a stage the
  rally doesn't use, to try the car and its setup. Its time and penalties count for nothing. Retiring on it isn't a DNF:
  the driver goes on to SS1, which always starts with a fresh car: no damage or wear is carried over (the shakedown is a Rally Weekend of its own). A
  driver who drives only the shakedown isn't in the rally's results. The shakedown has its own list of times on the event's
  page (`shakedownResults`). The organizer can let drivers repeat it until they start SS1 (`rules.shakedownAgain`; SHAKEDOWN AGAIN in
  the app from 0.2.35, `POST /api/events/:id/again`): only the last run is kept. SKIP SHAKEDOWN in the app goes straight on to SS1 (`POST /api/events/:id/skip`; not in a
  live rally). Tick "Shakedown before SS1" in the builder, or write
  `shakedown` in the Service park column of the event's first row in a spreadsheet. It needs ACR Daily 0.2.33
  (`SHAKEDOWN_MIN_APP` in `server/wrangler.toml`): older apps can't start such an event. In the data it is
  `stages[0].shakedown`, so SS1 is `stages[1]` (`shakedownOf`, `ssName`).
- **Stages from outside the game.** Community tracks that set up a Rally Weekend can be used (London, Lousã,
  Thiérache, Tossa de Mar, Semetín, the Côte d'Opale and Créquy stages, JAnVi's demo, Fafe, Ouninpohja, Laukaa,
  Goworów, Spalona, the Contour stages, PEC de Fafe,
  Macinaggio - Centuri, Dobka - Partecznik). DRIVE offers to install a missing one.
- **Cars.** One car for everyone, a class (each driver picks a car of it), a hand-picked list of cars, several
  classes, or the maker's own classes (2 to 8, any cars together), each with its own standings or all in one table. Community cars
  can be the one car, in a hand-picked list or in one's own classes, never in one of the game's classes. In a spreadsheet, own classes are
  written in the Car column: `Pro: Lancia Stratos; Fiat 131 | Am: Mini Cooper S`. Kept in `league_events.cars`: a list of names, or
  `{class: [names]}` (`ownClasses`, `classInEvent` in `leagues.js`).
- **Settings.** Penalties (light or realistic), manual respawn, damage, damage intensity, wear and mechanical failures,
  or the game's Hardcore Mode (which locks them all at realistic). Driving aids: each driver's choice, or none (no ABS
  or traction control; the starting handbrake assist stays allowed). Camera: each driver's choice, or cockpit only.
  Live splits on or off. A retirement rule (see below). Real weather: name any place in the world and each stage gets
  that place's real weather on its day, at its start time (looked up from Open-Meteo a few hours before the event
  opens).
- **Window.** When it opens and closes, 62 days at most. A stage finished just before the close may arrive up to 30
  minutes later. Once someone has started the event, only its name, its season and a later close can change.
- **Hidden.** The stage names (with their lengths and maps), the weather, and the times (time of day and the drivers'
  results) can each be hidden until the event ends. All three are hidden by default. Location, cars, rules and number
  of stages stay visible. A driver sees the set-up once they press DRIVE. The organizers always see everything. The
  event's live map is drawn only for those who can see the stages (`server/src/hidden.js`).
- **Results up to your own stage** (*When can drivers see the results?*: straight away, stage by
  stage, or when the event is over, which is the *Hidden* times above; `rules.ownStages`; off unless the organizer turns it on, always on in
  ROAD TO PRO, the New Year Warm-Up included). Whoever is in the middle of the event sees its results as they stood after the last stage they finished: those
  stages' times, and the places and gaps after them (`hidden.js` `upTo`, `leaguesapi.js` `upToOf`). A later retirement doesn't show
  yet either. All of it shows once they finish or retire, or the event ends. The organizers and whoever isn't driving in it see
  everything. For championships' events and rallies; not live ones, and not together with live splits.
- **Copy as the next round** fills the builder with the event, numbered and dated as the round after it.

### The form, step by step

Every form that makes an event is a few small steps with Back and Next, like the mods' (`server/src/steps.js`): a rally, a championship's event, a custom
event, a 1V1, a cup, a team 1V1 and a team cup. They share the builder (`leaguepages.js` `eventBuilder`): details, stages, cars, rules, visibility; each
page adds its own steps before or after those. A step says what is missing when Next is pressed. The last one is a look at all of it, with an Edit beside each
part. Editing an event, copying one and loading one from a spreadsheet start at that last look. An event drivers have started stays one short page.

### From a spreadsheet

Events can be written in Excel or a CSV file instead of the builder, for championships (a whole season in one file),
rallies, cups and custom events. **One row is one stage.** The event's settings go on its first row and stay empty
below; the next event name starts the next event. Each page offers the template to download: an Excel one with
drop-down lists for every stage, car, class, weather and setting, a tip on every column and a guide sheet, and a CSV
one (with a `;` variant for European Excel), the same lists in columns on its right. The lists are made at each download, so a mod is in them within a
minute of being approved, and one that comes into DOWNLOADS by itself from its first clean run (its name in the game isn't known before). Choosing a filled-in file checks it on the server without saving
anything, and every problem comes back with its row and column, what's wrong and what's allowed. Any event can be
downloaded in the same format, changed, and imported again as a new one. `server/src/eventsheet.js`, `xlsx.js`.

### Standings and stewarding

The standings are the totals (stage times, the game's penalties and the stewards' penalties), with positions stage by
stage. The owner and admins act as stewards: a time penalty on a stage or on the total (negative gives time back, up
to an hour either way), a disqualification, taking a DNF back, retiring an entry, setting a stage's time, or asking a
driver's app for a stage's replay. Every decision is listed on the event page with its reason and who made it, and
can be undone.

The **retirement rule** (off by default, 1 to 60 minutes) keeps a driver who retires in the results: each stage they
missed counts as the slowest time on it plus that many minutes, and they're classified after everyone who finished.

**Rejoining** (off by default) lets a driver who retires come back once, at the next service park. The organizer chooses what
each stage they missed counts as: the slowest time on it plus some minutes, so missing a stage is never faster than driving
it, or those minutes alone. They're ranked with everyone who finished. CAREER (30 minutes) and the World Rally Series (30:00)
have a fixed time.

## 1V1

A driver challenges another (`/1v1`, their driver page, or the app's 1V1 tab) to an event of their own making: the
stages (picked, or a few drawn at random), the car or a class, the conditions, a window of up to 14 days, and a stake
of 0 to 1,000 credits each (0 makes it a friendly). The other driver has 24 hours to accept. Both then drive it from
the app's 1V1 tab whenever they like inside the window. The lower total wins both stakes; if nobody finishes or it's a
dead heat, the stakes go back. Once it's over, either driver can send a **rematch**. `server/src/h2h.js`.

## Cups

A cup is a knockout of 1V1s for 4 to 128 drivers that anyone can make (`/cups`), with an optional entry fee (up to
1,000 credits) and a split of the pot: winner takes all, 70/30, 60/30/5/5, or the maker's own percentages down the
bracket.

At the start the bracket is the smallest that fits everyone who joined, seeded by driver rating, with byes for the top
seeds. Each round races the same stages and stays open for 12 to 72 hours; rounds close at fixed times, so a weekly cup
always ends on the same weekday and hour. A driver who hasn't driven their match gets a reminder before the round
closes. The lower total goes through; if nobody finishes, or it's a dead heat, the higher seed does. In the app, the
CUPS tab lists every cup open for entries or under way. `server/src/cups.js`.

- **Official cups** are ACR Daily's, made from a JSON file (`admin.py cup new tools/cups/<file>.json`): an OFFICIAL
  badge, prize credits added to the pot, rounds of up to two weeks, and optionally new stages drawn each round (never
  the same road twice, and rotating through a list of rallies). Their sign-ups, rounds and results are posted on
  Discord (`cupdiscord.js`).
- **Nations cups** pit countries against each other: drivers sign up for the country of their flag, and each match is
  won on the country's average time, every driver counting (`nations.js`).

## Team competitions

ACR Daily's teams (`/teams`, `/t/<id>`) have a name, a 2 to 4 character tag shown by their drivers' names, a captain
and up to three managers. The captain and managers run the team in competitions.

- **Team 1V1** (`/team1v1`): a team challenges another to an event of its making, with a scoring rule: the best X
  times added up, an average, a named lineup's times, cross-country style places, or a custom mix (who counts, how,
  and what a missing driver costs). The other team has two days to accept. No credits, not rated.
- **Team cups** (`/tcups`): knockouts of 4 to 64 teams, rounds of 1 to 7 days. Each team signs up a roster; a match is
  driven by any of the roster, the roster itself, or a lineup named for each match. Seeded by team rating. Official
  team cups are made from a file as official cups are (`tools/tcups/`).

Both are driven from the app's 1V1 and CUPS tabs. Code: `teamh2h.js`, `teamcups.js`, `teammatch.js`, `teamscore.js`.

## Who can drive what

| | |
|---|---|
| Driving events | Needs an app from `LEAGUES_MIN_APP`. Hidden events need `HIDDEN_MIN_APP`, cockpit-only events `COCKPIT_MIN_APP`, and community tracks the app version that knows how to set them up. |
| Bans | A banned driver's runs leave the boards and their public rallies are listed to nobody. |
| Moderation | The admin can take a rally down (`admin.py rally-delete`) or a championship's banner (`admin.py league-banner`). See [admin.md](admin.md). |
