-- ACR Daily database (Cloudflare D1 / SQLite)

-- reference route of each stage, recorded with the app in admin mode
CREATE TABLE IF NOT EXISTS routes (
  track   TEXT PRIMARY KEY,
  points  TEXT NOT NULL,          -- JSON [[x, z], ...]
  length  REAL NOT NULL,          -- metres
  updated INTEGER NOT NULL,
  stage_id TEXT,                  -- the game's id of the stage variant, e.g. AlsaceS4SaverneFullForward
  contributed_by TEXT,            -- steam id when recorded automatically by a player's app
  remix TEXT                      -- a stage ACR Remixer makes: JSON {level, seed, length, version} (0063, src/remixstages.js)
);

-- routes that change at a set time (0103, src/routesnext.js): moved into routes by the cron, then gone from here
CREATE TABLE IF NOT EXISTS routes_next (
  track   TEXT PRIMARY KEY,
  points  TEXT NOT NULL,          -- as in routes
  length  REAL NOT NULL,
  stage_id TEXT,
  contributed_by TEXT,
  from_ms INTEGER NOT NULL        -- when it takes the place of the one in routes
);

-- stages the dailies rotate through; car '*' = a random car (src/cars.js) each time, or a fixed car name
CREATE TABLE IF NOT EXISTS pool (
  track   TEXT NOT NULL,
  car     TEXT NOT NULL,
  enabled INTEGER NOT NULL DEFAULT 1,
  PRIMARY KEY (track, car)
);

-- the two challenges of each day (slot 1 and 2), fixed once the day starts or set by an admin
CREATE TABLE IF NOT EXISTS schedule (
  date  TEXT NOT NULL,            -- YYYY-MM-DD (UTC)
  slot    INTEGER NOT NULL,
  track   TEXT NOT NULL,
  car     TEXT NOT NULL,
  weather TEXT,                  -- conditions to drive in (src/conditions.js)
  time    TEXT,
  set_by  TEXT,                  -- a driver who bought this daily in the shop (src/shop.js DAILY_SET), NULL: picked (0024)
  set_at  INTEGER,
  PRIMARY KEY (date, slot)
);

-- where everyone on a stage is right now (the app sends it every few seconds while LIVE); the cron deletes a row
-- 2 minutes after its last update, so the table only holds who is on a stage
CREATE TABLE IF NOT EXISTS live (
  steam_id   TEXT NOT NULL,
  date       TEXT NOT NULL,
  slot       INTEGER NOT NULL,
  x          REAL NOT NULL,
  z          REAL NOT NULL,
  progress   REAL NOT NULL,
  total_ms   INTEGER NOT NULL,
  resets     INTEGER NOT NULL,
  state      TEXT NOT NULL,          -- live | finished | dnf
  updated    INTEGER NOT NULL,
  PRIMARY KEY (steam_id, date, slot)
);
-- the live map reads one day's rows (not `updated`: it changes on every position, and each index write is billed)
CREATE INDEX IF NOT EXISTS live_day ON live (date, slot);

CREATE TABLE IF NOT EXISTS players (
  steam_id TEXT PRIMARY KEY,
  name     TEXT NOT NULL,          -- the name every page shows: custom_name, else the Steam name
  avatar   TEXT,                   -- the picture every page shows: their own (avatar_set), else Steam's
  created  INTEGER NOT NULL,
  banned   INTEGER NOT NULL DEFAULT 0,
  country  TEXT,                   -- ISO code: picked on the driver page (country_set), else from the in-game driver profile
  steam_name   TEXT,               -- as Steam has them (refreshed at each sign-in)
  steam_avatar TEXT,
  custom_name  TEXT,               -- the driver's own name (src/drivers.js); NULL: their Steam name
  name_key     TEXT,               -- custom_name folded (drivers.js nameKey): no two alike
  name_set     INTEGER,            -- when the name was last changed (one change a week)
  avatar_set   INTEGER,            -- when a picture of their own went up; NULL: Steam's
  ach_at       INTEGER,            -- the last achievements check (src/achievements.js; 0021)
  country_set  INTEGER,            -- when the driver picked their flag (src/drivers.js); NULL: the app's in-game country (0026)
  organizer    INTEGER             -- when the admin made them a Community organizer (ms): they make championships (0033)
);
CREATE UNIQUE INDEX IF NOT EXISTS players_name_key ON players (name_key) WHERE name_key IS NOT NULL;

CREATE TABLE IF NOT EXISTS sessions (
  token_hash TEXT PRIMARY KEY,
  steam_id   TEXT NOT NULL,
  created    INTEGER NOT NULL
);

-- Steam sign-ins under way: started by the app (back to it on 127.0.0.1:port with a one-time code, swapped for the
-- token with its verifier) or on the website (back to `next` with the cookie)
CREATE TABLE IF NOT EXISTS logins (
  state     TEXT PRIMARY KEY,
  token     TEXT,
  steam_id  TEXT,
  name      TEXT,
  created   INTEGER NOT NULL,
  next      TEXT,
  port      INTEGER,                    -- the app's: where it listens on 127.0.0.1
  challenge TEXT,                       -- the app's: sha256 (hex) of its verifier
  code      TEXT                        -- sha256 (hex) of the one-time code the browser takes back to the app
);

-- Signing in the PC with a phone (src/qrlogin.js): a code the phone said yes to. h: sha256 (hex) of the secret only the
-- PC knows; token: the PC's new session, until the PC has picked it up (then NULL). Kept 15 minutes, so a code is
-- approved once only.
CREATE TABLE IF NOT EXISTS qr_logins (
  h        TEXT PRIMARY KEY,
  steam_id TEXT NOT NULL,
  token    TEXT,
  created  INTEGER NOT NULL
);

-- Signing in by email (17 Dec 2026, src/emaillogin.js, docs/party-mode.md).
-- emails: an address and its account. key: the address folded (Gmail's dots and +words are one mailbox). Never in players:
-- an address there could end up in an answer by mistake.
CREATE TABLE IF NOT EXISTS emails (
  key      TEXT PRIMARY KEY,
  email    TEXT NOT NULL,
  steam_id TEXT NOT NULL UNIQUE,
  created  INTEGER NOT NULL
);
-- Sign-in emails sent, a day of them (the limits count them). Only hashes: id of the asking page's ticket, the code, the link.
CREATE TABLE IF NOT EXISTS email_logins (
  id      TEXT PRIMARY KEY,
  key     TEXT NOT NULL,
  email   TEXT NOT NULL,
  code    TEXT NOT NULL,
  link    TEXT NOT NULL UNIQUE,
  ip      TEXT NOT NULL,
  next    TEXT,
  tries   INTEGER NOT NULL DEFAULT 0,
  used    INTEGER,
  adds    TEXT,                                  -- the Steam account to add the address to; NULL: a sign-in
  created INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS email_logins_key ON email_logins (key, created);
CREATE INDEX IF NOT EXISTS email_logins_ip ON email_logins (ip, created);

CREATE TABLE IF NOT EXISTS runs (
  id          INTEGER PRIMARY KEY AUTOINCREMENT,
  date        TEXT NOT NULL,
  slot        INTEGER NOT NULL DEFAULT 1,   -- daily 1 or 2
  steam_id    TEXT NOT NULL,
  track       TEXT NOT NULL,
  car         TEXT NOT NULL,
  status      TEXT NOT NULL,      -- finished | dnf | invalid | rejected
  reason      TEXT,
  clock_ms    INTEGER,
  resets      INTEGER,
  total_ms    INTEGER,
  flags       TEXT,               -- JSON list of soft warnings for review
  app_version TEXT,
  created     INTEGER NOT NULL,
  started_at  INTEGER,            -- PC time the stage clock started (ms)
  trace       TEXT,               -- counted runs only (src/traces.js): "gz:<base64 gzip>" of the JSON
                                  --   [[clockMs, x, z, kmh, resets, wallMs, physicsPackets,
                                  --     throttle, brake, steer, gear, rpm, airTempK], ...]
                                  -- (older runs: the plain JSON); NULL when in R2, or after 14 days but for the top 3
  sections    TEXT,               -- JSON stage clock at 10 %, 20 % ... 100 % of the route
  checks      TEXT,               -- JSON realism measurements (see src/realism.js)
  splits      TEXT,               -- JSON time incl. penalties at 25 / 50 / 75 % (live split standings)
  temps       TEXT,               -- JSON air temperature (K) at 10 %, 20 % ... (kept, not checked: the game draws it anew)
  jumps       TEXT,               -- JSON [[clockMs, airtime ms, metres along the route, km/h], ...]
  profile     TEXT,               -- JSON what the stats page needs from the trace (src/stats.js runProfile; counted runs)
  assists     TEXT                -- ABS / TC / cockpit as the app read them: '1' / '0' / '-' each (src/assists.js, 0096)
);
CREATE INDEX IF NOT EXISTS runs_board ON runs (date, status, total_ms);
CREATE INDEX IF NOT EXISTS runs_board2 ON runs (date, slot, status, total_ms);
CREATE INDEX IF NOT EXISTS runs_recent ON runs (date, steam_id, created);   -- (who drove lately, without the traces: 0131)
CREATE INDEX IF NOT EXISTS runs_day ON runs (date, slot, created, id, steam_id, status, started_at, total_ms);   -- (nothing read behind the trace: 0132)
CREATE INDEX IF NOT EXISTS runs_driver_day ON runs (steam_id, date, slot, created, status, started_at, total_ms);   -- (nothing read behind the trace: 0132)
CREATE INDEX IF NOT EXISTS runs_player ON runs (steam_id, date);
CREATE INDEX IF NOT EXISTS runs_stage ON runs (steam_id, track, car, status);

-- "this run looks wrong" reports from the website's run viewer
CREATE TABLE IF NOT EXISTS reports (
  run_id  INTEGER NOT NULL,
  who     TEXT NOT NULL,          -- the reporting driver's steam id, one report each (before 2026-10-13: a hashed IP)
  reason  TEXT,
  created INTEGER NOT NULL,
  PRIMARY KEY (run_id, who)
);

-- built boards, weeks and stage stats, kept until their time is up or what they are built from changes (src/cache.js)
CREATE TABLE IF NOT EXISTS cache (
  key     TEXT PRIMARY KEY,         -- board:<date>/<slot> | stats:<date>/<slot>
  body    TEXT NOT NULL,            -- JSON
  expires INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS cache_expires ON cache (key, expires);   -- (a copy's time without its body: 0131)

-- the Discord bot's messages (src/discord.js): the live board it edits, and the days it has wrapped up
CREATE TABLE IF NOT EXISTS discord (
  key        TEXT PRIMARY KEY,     -- 'board' or 'day:<date>'
  message_id TEXT,
  hash       TEXT,                 -- the board's last content (it is edited only when that changes)
  date       TEXT,
  updated    INTEGER NOT NULL
);

-- the first time a player started each daily (first run counts; started and never finished = DNF)
CREATE TABLE IF NOT EXISTS attempts (
  steam_id TEXT NOT NULL,
  date     TEXT NOT NULL,
  slot     INTEGER NOT NULL,
  started  INTEGER NOT NULL,
  PRIMARY KEY (steam_id, date, slot)
);
-- every leaderboard reads one daily's attempts (the primary key starts with steam_id, so it can't)
CREATE INDEX IF NOT EXISTS attempts_day ON attempts (date, slot);

-- Leagues: groups of drivers running their own multi-stage events (Rally Weekends in the game), seasons with their
-- championships, stewards' decisions and the league's own Discord posts (src/leagues.js, src/leaguesapi.js)
CREATE TABLE IF NOT EXISTS leagues (
  id      TEXT PRIMARY KEY,           -- 8 random characters, in the league's address (/l/<id>)
  name    TEXT NOT NULL,
  about   TEXT NOT NULL DEFAULT '',
  owner   TEXT NOT NULL,              -- steam_id of who made it: the one who runs it
  public  INTEGER NOT NULL DEFAULT 1, -- every one is listed; 1: anyone can join; 0: a championship by application
                                      -- (league_applications, 0043), a rally with its code
  code    TEXT NOT NULL UNIQUE,       -- a rally's code (/join/<code>, its password); a championship's lets nobody in
                                      -- since 0043 (its old /join/<code> link opens its page)
  banner  INTEGER,                    -- when its banner was last set (ms; in the banner's address), NULL = none
  discord TEXT,                       -- a Discord webhook of the league's channel (the owner's; never sent back whole)
  site_hook TEXT,                     -- a community website's address: the results POSTed there as JSON (0076, src/sitehooks.js)
  site_hook_key TEXT,                 -- the key its deliveries are signed with (HMAC-SHA256), shown to the owner
  comments TEXT,                      -- who reads its drivers' stage comments once an event closes (0077, src/comments.js):
                                      -- NULL/'driver' each driver's choice, 'open' everyone, 'private' only whoever runs it
  created INTEGER NOT NULL,
  kind    TEXT NOT NULL DEFAULT 'league',  -- league (a championship); event: a rally's holder (its one event, 0033);
                                   -- h2h / cup: the hidden holder of a head-to-head's or a cup's events
  divisions TEXT,                     -- JSON ["PRO", "AM"]: its divisions, each with its own standings; NULL: none (0023)
  official INTEGER NOT NULL DEFAULT 0, -- 1: ACR Daily's own (owner 'acr-daily', src/officialleagues.js; 0030)
  teams   TEXT,                       -- JSON: its teams' settings (src/leaguesapi.js checkLeagueTeams), NULL: no teams (0042)
  unlisted INTEGER NOT NULL DEFAULT 0, -- 1: hidden: on no list, seen by its members, joined by its code only (0058)
  career  TEXT                        -- a career championship's key ('rookie-m', src/career.js; 0075)
);
CREATE UNIQUE INDEX IF NOT EXISTS leagues_career ON leagues (career) WHERE career IS NOT NULL;
CREATE INDEX IF NOT EXISTS leagues_owner ON leagues (owner);
CREATE INDEX IF NOT EXISTS leagues_kind ON leagues (kind, public);   -- the public rallies every app lists (0033)

-- A league's banner: a picture across the top of its page (the website makes it 1200 x 400, at most 250 KB)
CREATE TABLE IF NOT EXISTS league_banners (
  league_id TEXT PRIMARY KEY,
  type      TEXT NOT NULL,              -- image/jpeg, image/png or image/webp, from its bytes
  data      BLOB NOT NULL,
  updated   INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS league_members (
  league_id TEXT NOT NULL,
  steam_id  TEXT NOT NULL,
  joined    INTEGER NOT NULL,
  role      TEXT NOT NULL DEFAULT 'member',  -- member / admin (the owner is leagues.owner)
  division  TEXT,                            -- one of leagues.divisions, NULL: none (0023)
  team_id   INTEGER,                         -- their league team (league_teams.id; teams of the league's own), NULL: none (0042)
  team_invite INTEGER,                       -- a league team whose manager invited them (they accept or decline; 0032)
  PRIMARY KEY (league_id, steam_id)
);
CREATE INDEX IF NOT EXISTS league_members_player ON league_members (steam_id);

-- Drivers removed and kept out of a league (by its owner or an admin)
CREATE TABLE IF NOT EXISTS league_bans (
  league_id TEXT NOT NULL,
  steam_id  TEXT NOT NULL,
  reason    TEXT NOT NULL DEFAULT '',
  by        TEXT NOT NULL,
  created   INTEGER NOT NULL,
  PRIMARY KEY (league_id, steam_id)
);

-- A driver asking to join a private championship: its owner and admins accept (a member: the row goes) or decline (0043)
CREATE TABLE IF NOT EXISTS league_applications (
  league_id TEXT NOT NULL,
  steam_id  TEXT NOT NULL,
  message   TEXT NOT NULL DEFAULT '',          -- a short word to the admins (optional)
  status    TEXT NOT NULL DEFAULT 'pending',   -- pending / declined
  created   INTEGER NOT NULL,                  -- when they asked
  decided   INTEGER,                           -- declined: when (they can ask again LIMITS.reapplyDays after it)
  by        TEXT,                              -- declined: who
  PRIMARY KEY (league_id, steam_id)
);
CREATE INDEX IF NOT EXISTS league_applications_status ON league_applications (league_id, status);
CREATE INDEX IF NOT EXISTS league_applications_player ON league_applications (steam_id);

-- A championship over some of a league's events
CREATE TABLE IF NOT EXISTS league_seasons (
  id         INTEGER PRIMARY KEY AUTOINCREMENT,
  league_id  TEXT NOT NULL,
  name       TEXT NOT NULL,
  points     TEXT NOT NULL,             -- JSON {table: [25, 18, ...] from P1, finisher: points for every other finisher}
  power      TEXT NOT NULL,             -- JSON [5, 4, 3, 2, 1]: the Power Stage bonus (each event's last stage), [] = none
  drop_worst INTEGER NOT NULL DEFAULT 0, -- each driver's worst rounds that don't count
  created    INTEGER NOT NULL,
  team_champ TEXT,                      -- JSON: its team championship (src/teamscore.js checkTeamChamp), NULL: none (0042)
  budget     TEXT,                      -- JSON {start, fee, perMin}: its team budget (src/teambudget.js), NULL: none (0071)
  class_lock INTEGER NOT NULL DEFAULT 0, -- 1: a driver keeps the class of their first round (src/classlock.js; 0127)
  rating_min INTEGER,                   -- the daily rating a driver needs as they start their first round (src/classlock.js; 0134), NULL: no limit
  rating_max INTEGER
);
-- What a season's staff decided for one driver (src/classlock.js; 0134)
CREATE TABLE IF NOT EXISTS league_season_drivers (
  season_id INTEGER NOT NULL,
  steam_id  TEXT NOT NULL,
  allow     INTEGER NOT NULL DEFAULT 0,   -- 1: may enter outside the season's rating limits
  cls       TEXT,                         -- their class in a season with the class lock, NULL: that of their first round
  by        TEXT NOT NULL,
  updated   INTEGER NOT NULL,
  PRIMARY KEY (season_id, steam_id)
);
CREATE INDEX IF NOT EXISTS league_seasons_league ON league_seasons (league_id);

CREATE TABLE IF NOT EXISTS league_events (
  id             INTEGER PRIMARY KEY AUTOINCREMENT,
  league_id      TEXT NOT NULL,
  season_id      INTEGER,               -- its season, or NULL: a one-off
  name           TEXT NOT NULL,
  rally          TEXT NOT NULL,         -- the location (one per event, as in the game): Alsace / Greece / Monte Carlo / Wales
  car            TEXT,                  -- one car for everyone (its name in cars.js), or NULL and...
  car_class      TEXT,                  -- ...a class: each driver picks a car of it, or NULL and...
  car_classes    TEXT,                  -- ...JSON ["Rally2/R5", "Rally4"]: several, each its own standings (0023)
  rules          TEXT NOT NULL,         -- JSON {penalty, respawn, damage, damageIntensity, wear, failures}
  stages         TEXT NOT NULL,         -- JSON [{track, day, service, weather, time}] in driving order
  opens          INTEGER NOT NULL,      -- ms: drivers can start from then...
  closes         INTEGER NOT NULL,      -- ...and must have finished every stage by then
  created        INTEGER NOT NULL,
  posted_open    INTEGER,               -- when the league's Discord was told it opened, 24 hours were left, its results
  posted_24h     INTEGER,
  posted_results INTEGER,
  hooked_results INTEGER,               -- when its results were sent to the league's website (0076), or given up on
  cars           TEXT,                  -- JSON [car name]: the exact cars allowed, of its class(es) (0078); NULL: every one
  one_table      INTEGER NOT NULL DEFAULT 0,   -- several classes, its results in one table, not split by class (0078)
  only_ids       TEXT,                  -- JSON [steamId, ...]: only they drive it (a 1v1); NULL: every member
  hide           TEXT                   -- JSON {weather, times, stages}: what is kept from drivers until it ends (0029); NULL: nothing
);
CREATE INDEX IF NOT EXISTS league_events_league ON league_events (league_id, opens);
CREATE INDEX IF NOT EXISTS league_events_season ON league_events (season_id);
CREATE INDEX IF NOT EXISTS league_events_closes ON league_events (closes);                         -- (0136)

-- A hidden event's details given to a driver: when they press DRIVE in the app (0029). From then on the app gets them.
CREATE TABLE IF NOT EXISTS event_reveals (
  event_id INTEGER NOT NULL,
  steam_id TEXT NOT NULL,
  at       INTEGER NOT NULL,
  PRIMARY KEY (event_id, steam_id)
);

-- A stage the app judged "doesn't count", with why and what it read (0061): no entry, no DNF, for answering "my drives
-- don't count". At most LIMITS.ignoredPerEntry per driver and event.
CREATE TABLE IF NOT EXISTS event_ignored (
  id          INTEGER PRIMARY KEY AUTOINCREMENT,
  event_id    INTEGER NOT NULL,
  steam_id    TEXT    NOT NULL,
  stage_no    INTEGER,                 -- 0 = SS1
  code        TEXT    NOT NULL,        -- here / leg / rally / aids / settings
  reason      TEXT,                    -- the words the driver saw (English)
  detail      TEXT,                    -- JSON: what the app read (the game's settings and aids, the save's rally)
  app_version TEXT,
  created     INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS event_ignored_entry ON event_ignored (event_id, steam_id);

-- One entry per driver and event: the first start is the one that counts.
CREATE TABLE IF NOT EXISTS league_entries (
  event_id    INTEGER NOT NULL,
  steam_id    TEXT NOT NULL,
  car         TEXT NOT NULL,
  status      TEXT NOT NULL,            -- running / finished / dnf
  reason      TEXT,
  done        INTEGER NOT NULL DEFAULT 0,  -- stages finished
  on_stage    INTEGER,                     -- the stage started and not finished yet (0 = SS1): a second start = DNF
  total_ms    INTEGER NOT NULL DEFAULT 0,  -- their times + the game's penalties so far
  started     INTEGER NOT NULL,
  updated     INTEGER NOT NULL,
  app_version TEXT,
  dsq         TEXT,                     -- disqualified by the stewards: why (NULL = not)
  dsq_by      TEXT,
  dsq_at      INTEGER,
  stage_at    INTEGER,                  -- when on_stage started, as the app sent it (ms): the same start sent again is no second one (0031)
  team_id     INTEGER,                  -- the league team they drove it for (league_teams.id, set as they start; 0032): points stay with it
  damage      TEXT,                     -- the car after the last counted stage, at its finish line: {no, parts} (0046)
  car_state   TEXT,                     -- the whole car there (the mod's copy, gzip + base64): {no, z} (0053)
  superrally  INTEGER,                  -- (0083) the stage (0-based) a DNF rejoined at under the event's rules.superrally (once)
  PRIMARY KEY (event_id, steam_id)
);
CREATE INDEX IF NOT EXISTS league_entries_updated ON league_entries (updated, steam_id);   -- (0131)

-- The stewards' decisions on entries (0046): a DNF taken back, an entry retired, a stage's time set
CREATE TABLE IF NOT EXISTS league_decisions (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  event_id INTEGER NOT NULL,
  steam_id TEXT NOT NULL,
  op TEXT NOT NULL,
  stage_no INTEGER,
  ms INTEGER,
  penalty_ms INTEGER,
  reason TEXT NOT NULL,
  by TEXT NOT NULL,
  created INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS league_decisions_event ON league_decisions (event_id);

CREATE TABLE IF NOT EXISTS league_stage_times (
  event_id   INTEGER NOT NULL,
  steam_id   TEXT NOT NULL,
  stage_no   INTEGER NOT NULL,          -- 0 = SS1
  time_ms    INTEGER NOT NULL,          -- the game's stage time
  penalty_ms INTEGER NOT NULL,          -- the game's penalties on the stage
  splits     TEXT,                      -- JSON: ms at the game's split points
  started    INTEGER,
  created    INTEGER NOT NULL,
  retired    TEXT,                      -- why the stage counts as retired (its slowest time + the rule's minutes); NULL: driven (0032)
  live_splits TEXT,                     -- JSON: the app's own splits (ms at the route's fractions), the live splits (0054)
  PRIMARY KEY (event_id, steam_id, stage_no)
);

-- The stewards' time penalties (negative: time given back), on a stage or on the total
CREATE TABLE IF NOT EXISTS league_penalties (
  id       INTEGER PRIMARY KEY AUTOINCREMENT,
  event_id INTEGER NOT NULL,
  steam_id TEXT NOT NULL,
  stage_no INTEGER,                     -- 0 = SS1; NULL = on the total
  ms       INTEGER NOT NULL,
  reason   TEXT NOT NULL,
  by       TEXT NOT NULL,               -- the steward (owner or admin)
  created  INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS league_penalties_event ON league_penalties (event_id);

-- Credits (a prototype, on only with CREDITS_FROM): src/credits.js
CREATE TABLE IF NOT EXISTS credits (
  steam_id TEXT PRIMARY KEY,
  balance  INTEGER NOT NULL DEFAULT 0,
  streak   INTEGER NOT NULL DEFAULT 0,  -- days in a row the daily bonus was claimed
  last_day TEXT                         -- the last day it was claimed (UTC, YYYY-MM-DD)
);

CREATE TABLE IF NOT EXISTS credit_ledger (
  id       INTEGER PRIMARY KEY AUTOINCREMENT,
  steam_id TEXT NOT NULL,
  delta    INTEGER NOT NULL,
  kind     TEXT NOT NULL,               -- welcome / daily / finish / finish-back / wager / wager-win / wager-refund / shop
  ref      TEXT,                        -- the daily ("2026-10-09/2"), or what was bought ("color:gold")
  note     TEXT,
  created  INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS credit_ledger_created ON credit_ledger (created, steam_id);   -- (0131)
CREATE INDEX IF NOT EXISTS credit_ledger_player ON credit_ledger (steam_id, id);
-- the free daily's finish bonus: once per driver and daily (paid as the run comes in)
CREATE UNIQUE INDEX IF NOT EXISTS credit_ledger_finish ON credit_ledger (steam_id, ref) WHERE kind = 'finish';
-- (is a special event's prize paid? src/liverallies.js payPrize; migration 0119)
CREATE INDEX IF NOT EXISTS credit_ledger_special ON credit_ledger (ref) WHERE kind = 'special-prize';

-- Stakes on the wager daily
CREATE TABLE IF NOT EXISTS wagers (
  date     TEXT NOT NULL,
  slot     INTEGER NOT NULL,
  steam_id TEXT NOT NULL,
  stake    INTEGER NOT NULL,
  created  INTEGER NOT NULL,
  settled  INTEGER,
  paid     INTEGER,                     -- what came back (0: lost)
  PRIMARY KEY (date, slot, steam_id)
);

-- The dailies already settled (finish bonuses, wagers)
CREATE TABLE IF NOT EXISTS credit_days (
  date    TEXT NOT NULL,
  slot    INTEGER NOT NULL,
  settled INTEGER NOT NULL,
  PRIMARY KEY (date, slot)
);

-- The shop (credits, src/shop.js): looks bought with credits, kept for good, one of each kind worn at a time
CREATE TABLE IF NOT EXISTS shop_owned (
  steam_id TEXT NOT NULL,
  item     TEXT NOT NULL,               -- an id in src/shop.js ITEMS, e.g. color:gold
  price    INTEGER NOT NULL,            -- what it cost then
  bought   INTEGER NOT NULL,
  PRIMARY KEY (steam_id, item)
);
CREATE TABLE IF NOT EXISTS looks (
  steam_id TEXT PRIMARY KEY,
  color    TEXT,
  badge    TEXT,
  frame    TEXT,
  updated  INTEGER NOT NULL
);

-- Messages (src/social.js), head-to-heads (src/h2h.js) and cups (src/cups.js)
-- The inbox: notices from ACR Daily (from_id NULL) and 1:1 messages between drivers
CREATE TABLE IF NOT EXISTS messages (
  id      INTEGER PRIMARY KEY AUTOINCREMENT,
  to_id   TEXT NOT NULL,
  from_id TEXT,                        -- the sender; NULL: a notice
  kind    TEXT NOT NULL,               -- msg / h2h / cup
  body    TEXT NOT NULL,
  ref     TEXT,                        -- what a notice is about: h2h:<id>, cup:<id>
  created INTEGER NOT NULL,
  read_at INTEGER
);
CREATE INDEX IF NOT EXISTS messages_to ON messages (to_id, id);
CREATE INDEX IF NOT EXISTS messages_from ON messages (from_id, id);

-- Drivers someone takes no messages or challenges from
CREATE TABLE IF NOT EXISTS blocks (
  steam_id TEXT NOT NULL,
  blocked  TEXT NOT NULL,
  created  INTEGER NOT NULL,
  PRIMARY KEY (steam_id, blocked)
);

-- Messages reported to the site's admins
CREATE TABLE IF NOT EXISTS message_reports (
  message_id INTEGER PRIMARY KEY,
  by         TEXT NOT NULL,
  reason     TEXT,
  created    INTEGER NOT NULL
);

-- Head-to-heads: a challenge for one driver, the challenger's event, an equal stake each (0: a friendly)
CREATE TABLE IF NOT EXISTS h2h (
  id         INTEGER PRIMARY KEY AUTOINCREMENT,
  challenger TEXT NOT NULL,
  opponent   TEXT NOT NULL,
  stake      INTEGER NOT NULL DEFAULT 0,
  spec       TEXT NOT NULL,            -- JSON: the event as the challenger set it (checkEvent's value)
  status     TEXT NOT NULL,            -- sent / accepted / declined / expired / cancelled / settled
  holder     TEXT,                     -- its holder league (made on accepting)
  event_id   INTEGER,
  winner     TEXT,                     -- settled: the winner's steam_id, NULL for no contest
  note       TEXT,
  created    INTEGER NOT NULL,
  answer_by  INTEGER NOT NULL,         -- not accepted by then: it expires (the stake goes back)
  answered   INTEGER,
  settled    INTEGER
);
CREATE INDEX IF NOT EXISTS h2h_challenger ON h2h (challenger, status);
CREATE INDEX IF NOT EXISTS h2h_opponent ON h2h (opponent, status);

-- Cups: a knockout of 1v1s anyone can make, with an entry fee the winners share
CREATE TABLE IF NOT EXISTS cups (
  id          TEXT PRIMARY KEY,        -- also its holder league's id
  name        TEXT NOT NULL,
  about       TEXT NOT NULL DEFAULT '',
  owner       TEXT NOT NULL,
  size        INTEGER NOT NULL,        -- 4 / 8 / 16 / 32 / 64 / 128 drivers at most
  fee         INTEGER NOT NULL DEFAULT 0,
  split       TEXT NOT NULL,           -- JSON: the pot's % by place, e.g. [60, 30, 5, 5]
  spec        TEXT NOT NULL,           -- JSON: what each match races (checkEvent's value)
  starts      INTEGER NOT NULL,        -- sign-ups close, round 1 opens
  round_hours INTEGER NOT NULL,        -- how long each round is open
  status      TEXT NOT NULL,           -- open / running / finished / cancelled
  round       INTEGER NOT NULL DEFAULT 0,   -- the round being driven (1..)
  round_at    INTEGER,                 -- when that round was opened (the cron run's mark)
  created     INTEGER NOT NULL,
  settled     INTEGER,
  official    INTEGER NOT NULL DEFAULT 0,   -- 1: ACR Daily's own (owner 'acr-daily', made by the admin; 0019)
  prize       INTEGER NOT NULL DEFAULT 0    -- credits ACR Daily adds to the pot (shared as the fees)
);
CREATE INDEX IF NOT EXISTS cups_status ON cups (status, starts);

CREATE TABLE IF NOT EXISTS cup_entries (
  cup_id   TEXT NOT NULL,
  steam_id TEXT NOT NULL,
  fee      INTEGER NOT NULL,
  joined   INTEGER NOT NULL,
  seed     INTEGER,                    -- 1 = the top seed (set at the start)
  place    INTEGER,                    -- settled: 1, 2, 3 (both losing semi-finalists), 5 ...
  nation   TEXT,                       -- a nations cup: the country joined for, kept for the whole cup (0055)
  PRIMARY KEY (cup_id, steam_id)
);

CREATE TABLE IF NOT EXISTS cup_matches (
  id       INTEGER PRIMARY KEY AUTOINCREMENT,
  cup_id   TEXT NOT NULL,
  round    INTEGER NOT NULL,           -- 1..
  slot     INTEGER NOT NULL,           -- 0.. in the round: the winners of 2k and 2k+1 meet in slot k next round
  a        TEXT,                       -- the drivers (a: the higher seed); NULL: a bye
  b        TEXT,
  event_id INTEGER,
  winner   TEXT,
  note     TEXT,                       -- how it was decided
  UNIQUE (cup_id, round, slot)
);

-- Driver pages (src/drivers.js), results and the rating (src/rating.js)
-- A driver's own picture (square, made 256 x 256 by the website, at most 60 KB), served at /avatar/<steamId>
CREATE TABLE IF NOT EXISTS player_avatars (
  steam_id TEXT PRIMARY KEY,
  type     TEXT NOT NULL,                 -- image/jpeg, image/png or image/webp, from its bytes
  data     BLOB NOT NULL,
  updated  INTEGER NOT NULL
);

-- Teams: a coloured tag by their drivers' names (as in Trackmania); one team per driver, a captain, an invite code
CREATE TABLE IF NOT EXISTS teams (
  id       TEXT PRIMARY KEY,              -- 8 random characters (/t/<id>)
  name     TEXT NOT NULL,
  tag      TEXT NOT NULL,                 -- 2 to 4 letters or digits, shown by the names
  tag_key  TEXT NOT NULL UNIQUE,          -- the tag in capitals: no two teams alike
  color    TEXT NOT NULL,                 -- the tag's colour (src/drivers.js TEAM.colors)
  captain  TEXT NOT NULL,
  code     TEXT NOT NULL UNIQUE,          -- the invite code
  created  INTEGER NOT NULL,
  name_fmt TEXT,                          -- the name / the tag with Trackmania's $ codes (src/tmtext.js; 0022), NULL: none
  tag_fmt  TEXT,
  about    TEXT,                          -- the captain's description of the team (0097, #163), NULL: none
  labels   TEXT                           -- its #labels, a JSON list (["casual","oceania"]), NULL: none
);
CREATE TABLE IF NOT EXISTS team_members (
  steam_id TEXT PRIMARY KEY,              -- one team per driver
  team_id  TEXT NOT NULL,
  joined   INTEGER NOT NULL,
  role     TEXT NOT NULL DEFAULT 'member' -- member / manager (the captain's help: team cups, team 1V1s, lineups; 0032)
);
CREATE INDEX IF NOT EXISTS team_members_team ON team_members (team_id);

-- Each daily's results, kept once the day is over (the cron, src/rating.js): the driver pages read them
CREATE TABLE IF NOT EXISTS daily_done (
  date    TEXT NOT NULL,
  slot    INTEGER NOT NULL,
  rated   INTEGER NOT NULL,               -- 1: it changed the ratings (from RATING_FROM)
  splits  INTEGER,                        -- how many splits it was rated in (splits, 12 Dec 2026 only; now unused, 0074)
  created INTEGER NOT NULL,
  PRIMARY KEY (date, slot)
);
CREATE TABLE IF NOT EXISTS daily_results (
  date     TEXT NOT NULL,
  slot     INTEGER NOT NULL,
  steam_id TEXT NOT NULL,
  place    INTEGER,                       -- NULL: DNF
  field    INTEGER NOT NULL,              -- drivers on the board
  status   TEXT NOT NULL,                 -- finished / dnf
  total_ms INTEGER,
  gap_ms   INTEGER,
  run_id   INTEGER,
  track    TEXT,
  car      TEXT,
  delta    REAL,                          -- the rating it gave or took (NULL: not rated)
  split         INTEGER,                  -- the driver's split, 1 = the top one (NULL: not split; 0074)
  split_place   INTEGER,                  -- their place in it (NULL: DNF or not split)
  split_field   INTEGER,                  -- drivers in it
  locked_rating REAL,                     -- the rating they were split by (when the day began)
  rating_before REAL,                     -- the rating the daily's change was added to
  PRIMARY KEY (steam_id, date, slot)
);
CREATE INDEX IF NOT EXISTS daily_results_day ON daily_results (date, slot);

-- The driver rating (like iRacing's iRating): from both dailies and cup matches
CREATE TABLE IF NOT EXISTS ratings (
  steam_id TEXT PRIMARY KEY,
  rating   REAL NOT NULL,
  races    INTEGER NOT NULL,
  peak     REAL NOT NULL,
  updated  INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS ratings_rating ON ratings (rating);
CREATE TABLE IF NOT EXISTS rating_history (
  steam_id TEXT NOT NULL,
  ref      TEXT NOT NULL,                 -- daily:<date>/<slot> or cup:<match id>
  delta    REAL NOT NULL,
  after    REAL NOT NULL,
  created  INTEGER NOT NULL,
  PRIMARY KEY (steam_id, ref)
);
-- what has been rated (a daily, a cup match): once
CREATE TABLE IF NOT EXISTS rating_done (
  ref     TEXT PRIMARY KEY,
  created INTEGER NOT NULL
);

-- things the cron does once, by key: a cup round's reminder ('remind:cup:<id>:<round>'); the first run's row stays
CREATE TABLE IF NOT EXISTS marks (
  key TEXT PRIMARY KEY,
  at  INTEGER NOT NULL
);

-- achievements (src/achievements.js): unlocked once, kept (players.ach_at: the driver's last check)
CREATE TABLE IF NOT EXISTS achievements (
  steam_id TEXT NOT NULL,
  id       TEXT NOT NULL,
  at       INTEGER NOT NULL,
  PRIMARY KEY (steam_id, id)
);
CREATE INDEX IF NOT EXISTS achievements_id ON achievements (id);

-- where drivers are on a league event's stage right now (cup matches followed live): gone 2 minutes after the last update
CREATE TABLE IF NOT EXISTS event_live (
  event_id INTEGER NOT NULL,
  steam_id TEXT NOT NULL,
  stage_no INTEGER NOT NULL,
  x        REAL,
  z        REAL,
  progress REAL NOT NULL DEFAULT 0,
  total_ms INTEGER,
  state    TEXT NOT NULL,                 -- live / finished / dnf
  updated  INTEGER NOT NULL,
  PRIMARY KEY (event_id, steam_id)
);
CREATE INDEX IF NOT EXISTS event_live_updated ON event_live (updated);

-- The weekly time trial (src/timetrial.js, from TIME_TRIAL_FROM): two stages a week, Monday 00:00 UTC to the next,
-- driven as often as one likes, each driver's best time on the board. A week is its Monday (YYYY-MM-DD).
CREATE TABLE IF NOT EXISTS tt_schedule (
  week    TEXT NOT NULL,
  slot    INTEGER NOT NULL,              -- TT1 / TT2
  track   TEXT NOT NULL,
  car     TEXT NOT NULL,
  weather TEXT,
  time    TEXT,
  PRIMARY KEY (week, slot)
);
-- finished runs only (the app keeps its DNFs and restarts to itself); the driver's best keeps its trace ("gz:..." as
-- runs.trace), and once the week is settled only the fastest few do
CREATE TABLE IF NOT EXISTS tt_runs (
  id          INTEGER PRIMARY KEY AUTOINCREMENT,
  week        TEXT NOT NULL,
  slot        INTEGER NOT NULL,
  steam_id    TEXT NOT NULL,
  track       TEXT NOT NULL,
  car         TEXT NOT NULL,
  status      TEXT NOT NULL,             -- finished | rejected
  reason      TEXT,
  clock_ms    INTEGER,
  resets      INTEGER,
  total_ms    INTEGER,                   -- the game's stage time + its penalty
  splits      TEXT,
  app_version TEXT,
  started_at  INTEGER,
  created     INTEGER NOT NULL,
  trace       TEXT,
  assists     TEXT                -- as runs.assists (src/assists.js, 0096)
);
CREATE INDEX IF NOT EXISTS tt_runs_board ON tt_runs (week, slot, status, total_ms);
CREATE INDEX IF NOT EXISTS tt_runs_player ON tt_runs (steam_id, week, slot);
-- entries (credits on): the fee paid before the first run on a stage; settled: what came back (0: lost)
CREATE TABLE IF NOT EXISTS tt_entries (
  week     TEXT NOT NULL,
  slot     INTEGER NOT NULL,
  steam_id TEXT NOT NULL,
  fee      INTEGER NOT NULL,
  created  INTEGER NOT NULL,
  settled  INTEGER,
  paid     INTEGER,
  PRIMARY KEY (week, slot, steam_id)
);
-- each week's stage settled once (written in the same batch as its payouts)
CREATE TABLE IF NOT EXISTS tt_weeks (
  week    TEXT NOT NULL,
  slot    INTEGER NOT NULL,
  settled INTEGER NOT NULL,
  PRIMARY KEY (week, slot)
);
-- where drivers are on a time trial stage right now (the /tt page's live maps, the app's stage strip), as `live` for the
-- dailies: gone 2 minutes after the last update (the cron)
CREATE TABLE IF NOT EXISTS tt_live (
  steam_id TEXT NOT NULL,
  week     TEXT NOT NULL,
  slot     INTEGER NOT NULL,
  x        REAL,
  z        REAL,
  progress REAL NOT NULL DEFAULT 0,
  total_ms INTEGER,
  state    TEXT NOT NULL,                 -- live / finished / dnf
  updated  INTEGER NOT NULL,
  PRIMARY KEY (steam_id, week, slot)
);
CREATE INDEX IF NOT EXISTS tt_live_week ON tt_live (week, slot);
-- private time trials (src/timetrial.js setTtPrivate; migration 0041): each stage open from starts_at to ends_at, on a
-- page only its link reaches (/tt/p/<code>) and in the app from min_app on; the stage itself is a tt_schedule row with
-- the page's key ('p-<code>') for the week, its runs and live positions tt_runs / tt_live rows with that key.
-- slot: TT3, TT4... on its page, from TT3 again on each page after any page open at the same time (migration 0047;
-- the app keeps the open stages by slot)
CREATE TABLE IF NOT EXISTS tt_private (
  slot      INTEGER NOT NULL,
  page      TEXT NOT NULL,
  title     TEXT,
  starts_at INTEGER NOT NULL,
  ends_at   INTEGER NOT NULL,
  min_app   TEXT,
  created   INTEGER NOT NULL,
  listed    INTEGER NOT NULL DEFAULT 0,    -- public (migration 0044): the main time trial page points to it while open
  PRIMARY KEY (page, slot)
);
CREATE INDEX IF NOT EXISTS tt_private_page ON tt_private (page);
CREATE INDEX IF NOT EXISTS tt_private_open ON tt_private (ends_at);

-- Bug reports (src/reports.js, /report; migration 0028; the runs' "Report this run" is `reports`)
CREATE TABLE IF NOT EXISTS bug_reports (
  id          INTEGER PRIMARY KEY AUTOINCREMENT,
  steam_id    TEXT NOT NULL,             -- who sent it (signed in with Steam)
  title       TEXT NOT NULL,
  body        TEXT NOT NULL,             -- what happened, what they expected
  area        TEXT NOT NULL,             -- daily / time trial / league / 1v1 / cup / app / website / other
  app_version TEXT,                      -- e.g. 0.0.24
  event_url   TEXT,                      -- the event, run or page it happened on
  happened    TEXT,                      -- when, in their words
  system      TEXT,                      -- Windows, screen, wheel..., in their words
  status      TEXT NOT NULL,             -- new / seen / needs-info / pr / fixed / closed (src/reports.js STATUSES)
  note        TEXT,                      -- for the reporter: a question, what was done
  pr_url      TEXT,                      -- the fix proposed
  created     INTEGER NOT NULL,
  updated     INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS bug_reports_driver ON bug_reports (steam_id, created);
CREATE INDEX IF NOT EXISTS bug_reports_status ON bug_reports (status, id);
CREATE INDEX IF NOT EXISTS bug_reports_created ON bug_reports (created);

-- A report's files, each its own row (D1: 2 MB a row), packed by the browser: pictures as images, the rest gzipped
CREATE TABLE IF NOT EXISTS bug_files (
  id        INTEGER PRIMARY KEY AUTOINCREMENT,
  report_id INTEGER NOT NULL,
  name      TEXT NOT NULL,               -- as the driver's PC named it
  kind      TEXT NOT NULL,               -- screenshot / log / save / other
  type      TEXT NOT NULL,               -- image/jpeg / image/png / image/webp / application/gzip
  size      INTEGER NOT NULL,            -- before the browser packed it
  stored    INTEGER NOT NULL,            -- as kept
  data      BLOB NOT NULL,
  created   INTEGER NOT NULL             -- deleted REPORT.keepDays after (the report's text stays)
);
CREATE INDEX IF NOT EXISTS bug_files_report ON bug_files (report_id);
CREATE INDEX IF NOT EXISTS bug_files_created ON bug_files (created);

-- Drivers' comments on their stages (src/comments.js; migration 0034): one per driver and daily, time trial stage and
-- week, or league event stage. A daily's and a time trial's are shown with the time; a league event's (cup and 1V1
-- matches too) are read by its league's owner and admins, a cup's maker and the site's admin.
CREATE TABLE IF NOT EXISTS comments (
  id       INTEGER PRIMARY KEY AUTOINCREMENT,
  steam_id TEXT NOT NULL,
  target   TEXT NOT NULL,               -- what it is on: '2026-11-15/1' (a daily), 'tt:2026-11-09/2', 'event:12/0'
  event_id INTEGER,                     -- a league event's (target event:...): who reads it comes from its league
  body     TEXT NOT NULL,               -- one line, at most 200 characters; '' = taken back by its driver
  created  INTEGER NOT NULL,
  updated  INTEGER NOT NULL,
  hidden   INTEGER NOT NULL DEFAULT 0,  -- taken down by the site's admin: shown to nobody but its driver
  q        TEXT,                        -- the questionnaire's question (src/questions.js id), NULL: none (0059)
  a        INTEGER,                     -- the answer picked: its index
  open     INTEGER NOT NULL DEFAULT 0,  -- a league stage's: its driver let everyone read it once the event closes (0077)
  UNIQUE (target, steam_id)
);
CREATE INDEX IF NOT EXISTS comments_event ON comments (event_id);
CREATE INDEX IF NOT EXISTS comments_updated ON comments (updated);
-- the post-race interview's voice message (0060, src/comments.js): one per driver and run, kept three days
CREATE TABLE IF NOT EXISTS comment_voice (
  id        INTEGER PRIMARY KEY AUTOINCREMENT,
  target    TEXT    NOT NULL,
  steam_id  TEXT    NOT NULL,
  ms        INTEGER NOT NULL,
  data      BLOB    NOT NULL,
  created   INTEGER NOT NULL
);
CREATE UNIQUE INDEX IF NOT EXISTS comment_voice_one ON comment_voice (target, steam_id);
CREATE INDEX IF NOT EXISTS comment_voice_created ON comment_voice (created);

-- Liveries (src/liveries.js, /liveries, the app's COMMUNITY > LIVERIES; migration 0035)
CREATE TABLE IF NOT EXISTS liveries (
  id          INTEGER PRIMARY KEY AUTOINCREMENT,
  steam_id    TEXT NOT NULL,             -- who sent it (signed in with Steam)
  car         TEXT NOT NULL,             -- the car's id (src/cars.js: the game's own name for it)
  title       TEXT NOT NULL,             -- the livery's name
  author      TEXT NOT NULL,             -- who painted it, as the sender gives it (their driver name by default)
  description TEXT,
  link        TEXT,                      -- where the file is (https); NULL: shown only, not shared
  status      TEXT NOT NULL,             -- pending / published / rejected / hidden (src/liveries.js STATUSES)
  note        TEXT,                      -- for the sender: why it was turned down or taken off
  clicks      INTEGER NOT NULL DEFAULT 0,   -- downloads (the website's button, the app's INSTALL)
  votes       INTEGER NOT NULL DEFAULT 0,   -- kept with livery_votes
  stars_sum   INTEGER NOT NULL DEFAULT 0,
  flags       INTEGER NOT NULL DEFAULT 0,   -- "link not working" since the admin last looked (livery_flags)
  shot_v      TEXT,                      -- the preview's version (its address changes with it, so it can be kept for good)
  created     INTEGER NOT NULL,
  updated     INTEGER NOT NULL,
  published   INTEGER,                   -- first shown
  source      TEXT,                      -- another site it comes from ('modscloud', migration 0037; NULL: a driver's)
  source_id   TEXT,                      -- its id there
  shot_url    TEXT,                      -- its preview there (https), instead of livery_shots
  download_url TEXT                      -- the file's own link there (migration 0038): the app installs it
);
CREATE INDEX IF NOT EXISTS liveries_status ON liveries (status, car);
CREATE UNIQUE INDEX IF NOT EXISTS liveries_source ON liveries (source, source_id) WHERE source IS NOT NULL;
CREATE INDEX IF NOT EXISTS liveries_driver ON liveries (steam_id, created);
CREATE INDEX IF NOT EXISTS liveries_created ON liveries (created);

-- A livery's preview, squeezed by the browser (JPEG, at most 1600 px wide), apart so the lists never read it
CREATE TABLE IF NOT EXISTS livery_shots (
  livery_id INTEGER PRIMARY KEY,
  type      TEXT NOT NULL,               -- image/jpeg / image/png / image/webp
  data      BLOB NOT NULL,
  created   INTEGER NOT NULL
);

-- Stars for the stages and cars that aren't a driver's own mod (src/ratings.js, migration 0116).
-- What has no table of its own for them: the catalogue's stages and cars, ACR Launcher's, the rally school
CREATE TABLE IF NOT EXISTS item_votes (
  item     TEXT NOT NULL,                -- its id in /api/community ('acrdaily-london', 'pool-...'), or 'uzu'
  steam_id TEXT NOT NULL,
  stars    INTEGER NOT NULL,             -- 1..5
  created  INTEGER NOT NULL,
  PRIMARY KEY (item, steam_id)
);
CREATE INDEX IF NOT EXISTS item_votes_driver ON item_votes (steam_id);
CREATE TABLE IF NOT EXISTS item_stars (  -- each one's sum, kept with item_votes
  item      TEXT PRIMARY KEY,
  votes     INTEGER NOT NULL DEFAULT 0,
  stars_sum INTEGER NOT NULL DEFAULT 0
);


-- One vote a driver a livery (1 to 5 stars; a second vote changes the first)
CREATE TABLE IF NOT EXISTS livery_votes (
  livery_id INTEGER NOT NULL,
  steam_id  TEXT NOT NULL,
  stars     INTEGER NOT NULL,
  created   INTEGER NOT NULL,
  PRIMARY KEY (livery_id, steam_id)
);

-- "Link not working?": one a driver a livery, until the admin has looked (then cleared)
CREATE TABLE IF NOT EXISTS livery_flags (
  livery_id INTEGER NOT NULL,
  steam_id  TEXT NOT NULL,
  created   INTEGER NOT NULL,
  PRIMARY KEY (livery_id, steam_id)
);
-- The drivers' mods (src/mods.js, /mods, the app's DOWNLOADS; migration 0112): stages and cars.
-- Never the file: its author's link, and the size and SHA-256 of the file the admin approved, which the app checks
CREATE TABLE IF NOT EXISTS mods (
  id          INTEGER PRIMARY KEY AUTOINCREMENT,   -- (the catalogue's item: mod-<id>)
  steam_id    TEXT NOT NULL,             -- who sent it (signed in with Steam)
  kind        TEXT NOT NULL,             -- track / car (src/mods.js KINDS)
  title       TEXT NOT NULL,
  author      TEXT NOT NULL,             -- who made it, as the sender gives it
  version     TEXT NOT NULL,             -- the author's own
  build       TEXT,                      -- the game's build it is made for (Steam's build id); NULL: any
  location    TEXT,                      -- a stage's place, as events list it ('Estonia')
  surface     TEXT,                      -- a stage's: Tarmac / Gravel / Snow / Mixed
  description TEXT,
  link        TEXT,                      -- where the file is (https): its author's page, or the file itself
  file_name   TEXT,
  file_size   INTEGER,                   -- bytes
  sha256      TEXT,                      -- of the whole file, taken in the sender's browser (never uploaded)
  stages      TEXT,                      -- JSON [{stageId, name}]: the game's ids of a stage mod's stages
  car         TEXT,                      -- JSON {id, telemetry, cls}: a car's id in the game's list, its name in the telemetry (both from its sender's run)
  earth       TEXT,                      -- JSON {stage id: [lat, lon, rotDeg, scale]}: where its stages are, as its sender put them on the map (src/modmap.js)
  events      INTEGER NOT NULL DEFAULT 0,   -- a car in the pool (from its publishing on, unless the admin takes it out)
  status      TEXT NOT NULL,             -- testing / pending / published / rejected / hidden / removed (src/mods.js STATUSES)
  note        TEXT,                      -- for the sender: why it was turned down or taken off
  next        TEXT,                      -- a new version waiting for the admin: JSON of the fields above (this one stays up)
  next_ready  INTEGER NOT NULL DEFAULT 0,   -- its sender has done the runs with it: the admin's turn
  clicks      INTEGER NOT NULL DEFAULT 0,
  votes       INTEGER NOT NULL DEFAULT 0,   -- kept with mod_votes
  stars_sum   INTEGER NOT NULL DEFAULT 0,
  flags       INTEGER NOT NULL DEFAULT 0,   -- reports since the admin last looked (mod_flags)
  shot_v      TEXT,                      -- the preview's version (its address changes with it)
  created     INTEGER NOT NULL,
  updated     INTEGER NOT NULL,
  published   INTEGER,                   -- first shown
  access      TEXT,                      -- NULL: anyone's / members: for its maker's supporters only, whose link is their page (0113)
  upload      TEXT,                      -- mod_uploads.id: hosted here, as its author chose; NULL: at its author's link (0115)
  answers     TEXT                      -- what its maker ticked before sending it (src/mods.js ANSWERS): JSON ["driven", ...]; NULL: before 31 Dec 2026
);
CREATE INDEX IF NOT EXISTS mods_status ON mods (status, kind);
CREATE INDEX IF NOT EXISTS mods_driver ON mods (steam_id, created);
CREATE INDEX IF NOT EXISTS mods_created ON mods (created);

-- A mod's preview, squeezed by the browser; waiting 1: the one of its new version, until the admin has looked
CREATE TABLE IF NOT EXISTS mod_shots (
  mod_id  INTEGER NOT NULL,
  waiting INTEGER NOT NULL DEFAULT 0,
  type    TEXT NOT NULL,                 -- image/jpeg / image/png / image/webp
  data    BLOB NOT NULL,
  created INTEGER NOT NULL,
  PRIMARY KEY (mod_id, waiting)
);

-- One rating a driver a mod: 1 to 5 stars, and a few words if they like (a second one changes the first)
CREATE TABLE IF NOT EXISTS mod_votes (
  mod_id   INTEGER NOT NULL,
  steam_id TEXT NOT NULL,
  stars    INTEGER NOT NULL,
  body     TEXT,
  created  INTEGER NOT NULL,
  PRIMARY KEY (mod_id, steam_id)
);

-- "Report": one a driver a mod, until the admin has looked (then cleared)
CREATE TABLE IF NOT EXISTS mod_flags (
  mod_id   INTEGER NOT NULL,
  steam_id TEXT NOT NULL,
  reason   TEXT NOT NULL,                -- link / changed / broken / stolen (src/mods.js REASONS)
  created  INTEGER NOT NULL,
  note     TEXT,                         -- "someone else's work": whose, and where the original is (0115)
  PRIMARY KEY (mod_id, steam_id)
);

-- The clean runs its sender has done with a mod's file (the user, 24 Dec 2026: "The stages have to be run at least once by
-- the submitter. If you submit 24 then drive 24"): every stage of a stage mod, a car once. All in: the admin's turn; once
-- it is up they are its stages' routes (src/mods.js)
CREATE TABLE IF NOT EXISTS mod_runs (
  mod_id   INTEGER NOT NULL,
  sha256   TEXT NOT NULL,                -- the file they were driven with: another file, all of them again
  stage    TEXT NOT NULL,                -- the stage's id as the game itself has it (its save); a car's: '' (whatever stage)
  track    TEXT NOT NULL,                -- the stage's name in the telemetry
  car      TEXT NOT NULL,                -- the car's name in the telemetry
  car_id   TEXT,                         -- its id in the game's list, from the save
  points   TEXT,                         -- JSON [[x, z], ...]: the stage's route; a car's run: none
  line     TEXT,                         -- the same with few points, for the page's cards (src/modmap.js thinLine)
  length   REAL NOT NULL,                -- m
  clock_ms INTEGER NOT NULL,
  created  INTEGER NOT NULL,
  PRIMARY KEY (mod_id, sha256, stage)
);

-- (a mod's stages looked up by their id: src/mods.js loadMods)
CREATE INDEX IF NOT EXISTS routes_stage ON routes (stage_id);
CREATE INDEX IF NOT EXISTS routes_list ON routes (stage_id, track, length, remix, contributed_by);   -- (the list without the roads: 0129)

-- Stages and cars that are in the pool though ACR Daily doesn't install them (src/poolmods.js; migration 0113): ACR Launcher's
-- library, and the ones found in drivers' own games. Never a file, never a link to one
CREATE TABLE IF NOT EXISTS pool_mods (
  ref         TEXT PRIMARY KEY,          -- the library's own id ('poland-gmina-mragowo'), or a found one's ('x-' + its pak)
  source      TEXT NOT NULL,             -- acrlauncher (its library) / found (in drivers' games)
  kind        TEXT NOT NULL,             -- track / car
  title       TEXT NOT NULL,
  author      TEXT NOT NULL,
  author_url  TEXT,                      -- its maker's page (https), for who wants it
  version     TEXT,
  sha256      TEXT,                      -- the library's, of its package: when it changes, its ids are read again
  location    TEXT,                      -- a stage's place, as events list it
  surface     TEXT,                      -- Tarmac / Gravel / Snow / Mixed, when known
  paks        TEXT NOT NULL DEFAULT '[]',   -- JSON: its containers' names in the game, without extension
  stages      TEXT NOT NULL DEFAULT '[]',   -- JSON [{stageId, name}]
  car         TEXT,                      -- JSON {id, telemetry, cls}: in the pool once all three are known
  access      TEXT,                      -- NULL: anyone's / members: for its maker's supporters (Patreon...) only
  image       TEXT,                      -- the library's picture of it, at its own address (poolmods.js THEIRS)
  about       TEXT,                      -- and what it says of it, as written there
  roads       TEXT,                      -- JSON {since, done: [ids]}: a stage with a new version, its road asked of drivers again (poolmods.js roadAsked)
  held        TEXT NOT NULL DEFAULT '[]',   -- JSON: the fields the admin set, which the sync leaves as they are
  status      TEXT NOT NULL,             -- listed / waiting (found, the admin's turn) / gone (off the library) / hidden (the admin)
  looked      TEXT,                      -- the sha256 its ids were read from
  created     INTEGER NOT NULL,
  updated     INTEGER NOT NULL
);

-- Clean runs on a stage or in a car the site doesn't know (or whose name in the telemetry it doesn't): one a driver each
CREATE TABLE IF NOT EXISTS pool_runs (
  key      TEXT NOT NULL,                -- 'stage:<id>' / 'car:<id>', in small letters
  steam_id TEXT NOT NULL,
  id       TEXT NOT NULL,                -- as the game spells it
  name     TEXT NOT NULL,                -- the stage's or the car's in the telemetry
  pak      TEXT NOT NULL,                -- the container it is in
  ids      TEXT NOT NULL,                -- JSON: that container's stages
  points   TEXT,                         -- JSON [[x, z], ...]: a stage's
  length   REAL,
  created  INTEGER NOT NULL,
  PRIMARY KEY (key, steam_id)
);
CREATE INDEX IF NOT EXISTS pool_runs_created ON pool_runs (created);

-- A test build's daily runs that didn't count (src/voids.js): started with START OFFICIAL RALLY and finished, but without
-- the game's official time (Practice, Single Rally Stage, or a time the game lost). Not DNFs: their start is forgotten
-- (attempts), so the driver's next run can count. Kept for the admin. Public builds never send them.
CREATE TABLE IF NOT EXISTS voided_runs (
  id          INTEGER PRIMARY KEY AUTOINCREMENT,
  steam_id    TEXT NOT NULL,
  date        TEXT NOT NULL,
  slot        INTEGER NOT NULL,
  started_at  INTEGER,
  clock_ms    INTEGER,
  reason      TEXT NOT NULL DEFAULT '',
  app_version TEXT NOT NULL DEFAULT '',
  forgot      INTEGER NOT NULL DEFAULT 0,      -- 1: it was the daily's first start, forgotten
  created     INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS voided_runs_daily ON voided_runs (steam_id, date, slot);
-- Event sign-ups on Discord (src/discordrsvp.js): a card posted with /event, with Attending / Maybe / Not attending
-- buttons, and each member's answer (one per member and event; taking it back deletes the row).
CREATE TABLE IF NOT EXISTS discord_events (
  id              INTEGER PRIMARY KEY AUTOINCREMENT,
  guild_id        TEXT NOT NULL,
  channel_id      TEXT NOT NULL DEFAULT '',
  title           TEXT NOT NULL,
  description     TEXT NOT NULL DEFAULT '',
  location        TEXT NOT NULL DEFAULT '',
  starts          INTEGER NOT NULL,           -- ms
  ends            INTEGER NOT NULL,           -- ms
  created_by      TEXT NOT NULL DEFAULT '',   -- the Discord user id of who posted it
  created_by_name TEXT NOT NULL DEFAULT '',
  scheduled_id    TEXT,                       -- the matching Discord server Event, once made
  created         INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS discord_rsvps (
  event_id INTEGER NOT NULL,
  user_id  TEXT NOT NULL,                     -- Discord user id
  name     TEXT NOT NULL DEFAULT '',
  answer   TEXT NOT NULL,                     -- 'yes' | 'maybe' | 'no'
  updated  INTEGER NOT NULL,
  PRIMARY KEY (event_id, user_id)
);
-- Live rallies (src/liverallies.js): scheduled sessions of a series, every 2 hours, the two series in turn. Drivers sign
-- up in the 30 minutes before the hour; at the hour the session's rally is drawn (a league event of a hidden holder of
-- kind 'live', as a cup match's) and its start list published: car 1 at the hour + 5 minutes, one every 30 s. Each stage
-- after SS1 is a queue: a driver who finishes a stage gets the next 30-s slot on the next one, at least 2 minutes on.
CREATE TABLE IF NOT EXISTS live_signups (
  series   TEXT NOT NULL,                 -- the series' key (liverallies.js SERIES)
  starts   INTEGER NOT NULL,              -- the session's hour (ms)
  steam_id TEXT NOT NULL,
  car      TEXT NOT NULL,                 -- the car of the series' class they drive (its name in cars.js)
  at       INTEGER NOT NULL,              -- when they signed up
  role     TEXT,                          -- a CUSTOM crew event's (0068): null / 'driver' / 'codriver'
  partner  TEXT,                          -- ...the Steam id asked, or paired with
  paired   INTEGER NOT NULL DEFAULT 0,
  signal   TEXT,                          -- ...a crew's link details for the partner (voice: client crew.py)
  notes_token TEXT,                       -- ...a crew event driver's private notes link /n/<token> (0069)
  phone    INTEGER NOT NULL DEFAULT 0,    -- ...1: a co-driver on a phone, without the game (0089)
  PRIMARY KEY (series, starts, steam_id)
);
CREATE UNIQUE INDEX IF NOT EXISTS live_signups_notes ON live_signups (notes_token);
-- CUSTOM events (0068, src/customevents.js): a ranked-style session anyone sets up on the website
CREATE TABLE IF NOT EXISTS custom_events (
  id          INTEGER PRIMARY KEY AUTOINCREMENT,
  owner       TEXT    NOT NULL,
  name        TEXT    NOT NULL,
  about       TEXT,
  spec        TEXT    NOT NULL,
  starts      INTEGER NOT NULL,
  signup_from INTEGER NOT NULL,
  open_ms     INTEGER NOT NULL,
  first_ms    INTEGER NOT NULL,
  turn_ms     INTEGER NOT NULL,
  gap_ms      INTEGER NOT NULL,
  break_ms    INTEGER NOT NULL,
  max_drivers INTEGER NOT NULL,
  public      INTEGER NOT NULL DEFAULT 1,
  code        TEXT    NOT NULL,
  crew        INTEGER NOT NULL DEFAULT 0,
  logo        INTEGER,
  cancelled   INTEGER NOT NULL DEFAULT 0,
  created     INTEGER NOT NULL,
  updated     INTEGER NOT NULL,
  league_id   TEXT,               -- a championship's live round: its championship (0073), and its season (none: a one-off)
  season_id   INTEGER,
  group_id    INTEGER,            -- one event in several sessions (0094): the first session's id; NULL: a one-off
  count_mode  TEXT,               -- how a driver's starts count across them: 'best' | 'average' | 'best2'
  dnf_ms      INTEGER,            -- a stage not finished counts as this (NULL: 30 min)
  hooked_group INTEGER            -- (the group's first row) its added-up results sent to its maker's website (0098, #168)
);
CREATE INDEX IF NOT EXISTS custom_events_starts ON custom_events (starts);
CREATE INDEX IF NOT EXISTS custom_events_group ON custom_events (group_id, starts);
CREATE INDEX IF NOT EXISTS custom_events_league ON custom_events (league_id, starts);
CREATE INDEX IF NOT EXISTS custom_events_owner ON custom_events (owner, starts);
CREATE TABLE IF NOT EXISTS custom_logos (
  id      INTEGER PRIMARY KEY,
  type    TEXT    NOT NULL,
  data    BLOB    NOT NULL,
  updated INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS live_sessions (
  series   TEXT NOT NULL,
  starts   INTEGER NOT NULL,
  event_id INTEGER,                       -- its league event once published; 0: nobody signed up (or no stages); NULL: being published
  created  INTEGER NOT NULL,              -- when publishing began (taken over when it stalls)
  PRIMARY KEY (series, starts)
);
-- Each driver's start on each stage: SS1's from the start list, the later ones as they finish the one before.
CREATE TABLE IF NOT EXISTS live_slots (
  event_id   INTEGER NOT NULL,
  stage_no   INTEGER NOT NULL,            -- 0 = SS1
  steam_id   TEXT NOT NULL,
  slot_at    INTEGER NOT NULL,            -- ms: ready from (in the queue by this, then by rowid: the start list's order)
  moved      INTEGER NOT NULL DEFAULT 0,  -- turns missed: sent to the end of the queue
  moved_at   INTEGER,                     -- ms: when the last turn missed ended (or its turn when taken out)...
  prev_at    INTEGER,                     -- ...and the slot_at it had until then
  started    INTEGER,                     -- ms: when their stage clock started (server time, as the app sent it)
  penalty_ms INTEGER NOT NULL DEFAULT 0,  -- started this long before their turn (a league_penalties row too)
  out        TEXT,                        -- no longer queued: 'dns' (SS1 missed too often), 'dnf' (a later stage), 'retired'
  created    INTEGER NOT NULL,
  turn_at    INTEGER,                     -- ms: when its turn opened (null: not yet, or missed and back in the queue)
  told_at    INTEGER,                     -- ms: when its driver's own app was last told of it: the first answer of a turn, every 30 s before (0135)
  missed_at  INTEGER,                     -- ms: their first missed turn there ended: nobody is out of a later stage within 5 minutes of it (0139)
  PRIMARY KEY (event_id, stage_no, steam_id)
);
CREATE INDEX IF NOT EXISTS live_slots_queue ON live_slots (event_id, stage_no, slot_at);
-- A session's chat (0045, src/liverallies.js chatApi): read and written by the session's drivers only
CREATE TABLE IF NOT EXISTS live_chat (
  id       INTEGER PRIMARY KEY AUTOINCREMENT,
  series   TEXT NOT NULL,                 -- the session: its series' key and its hour (ms), as live_signups has them
  starts   INTEGER NOT NULL,
  steam_id TEXT NOT NULL,
  name     TEXT NOT NULL,                 -- the driver's name when they wrote it
  body     TEXT NOT NULL,                 -- one line, 200 characters at most
  created  INTEGER NOT NULL               -- ms
);
CREATE INDEX IF NOT EXISTS live_chat_session ON live_chat (series, starts, id);
-- Team competitions (0042): team championships in leagues, team 1V1s and team cups. How a team's drivers' results make
-- the team's: src/teamscore.js. A team's captain and its managers (team_members.role) run it in them.
-- A league's teams (leagues.teams): its own (made by its admins) or ACR Daily's teams (one row each, made as their drivers
-- start the league's events)
CREATE TABLE IF NOT EXISTS league_teams (
  id        INTEGER PRIMARY KEY AUTOINCREMENT,
  league_id TEXT NOT NULL,
  name      TEXT NOT NULL,
  tag       TEXT,                         -- 2 to 4 letters or digits, shown by its drivers' names in the league
  color     TEXT NOT NULL,                -- one of src/drivers.js TEAM.colors
  manager   TEXT,                         -- a driver who runs it (its drivers, its nominations), NULL: the league's admins
  site_team TEXT,                         -- the ACR Daily team it stands for (the league's teams are those), NULL: the league's own
  created   INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS league_teams_league ON league_teams (league_id);
CREATE UNIQUE INDEX IF NOT EXISTS league_teams_site ON league_teams (league_id, site_team);

-- The drivers a team nominates for a league event (a season whose team championship has nominations): only they count
CREATE TABLE IF NOT EXISTS league_nominations (
  event_id INTEGER NOT NULL,
  team_id  INTEGER NOT NULL,              -- league_teams.id
  steam_id TEXT NOT NULL,
  by       TEXT NOT NULL,
  at       INTEGER NOT NULL,
  PRIMARY KEY (event_id, steam_id)
);
CREATE INDEX IF NOT EXISTS league_nominations_team ON league_nominations (team_id, event_id);

-- The stewards' points penalties on a team in a season's team championship (negative: points given back)
CREATE TABLE IF NOT EXISTS league_team_penalties (
  id        INTEGER PRIMARY KEY AUTOINCREMENT,
  season_id INTEGER NOT NULL,
  team_id   INTEGER NOT NULL,
  points    INTEGER NOT NULL,
  reason    TEXT NOT NULL,
  by        TEXT NOT NULL,
  created   INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS league_team_penalties_season ON league_team_penalties (season_id);

-- A season's team budget (src/teambudget.js, 0071): entries and service park repairs paid, the staff's grants and fines
CREATE TABLE IF NOT EXISTS league_budget (
  id        INTEGER PRIMARY KEY AUTOINCREMENT,
  season_id INTEGER NOT NULL,
  team_id   INTEGER NOT NULL,             -- league_teams.id
  kind      TEXT NOT NULL,                -- entry (a car's), repair (a service park's), adjust (the staff's)
  credits   INTEGER NOT NULL,             -- + given, - paid
  event_id  INTEGER,                      -- entry / repair: the event
  steam_id  TEXT,                         -- entry / repair: the driver
  stage_no  INTEGER,                      -- repair: the service park before this stage (0 = SS1); entry: -1
  seconds   INTEGER,                      -- repair: the game's repair time
  reason    TEXT,                         -- adjust: why (everyone sees it)
  by        TEXT,                         -- adjust: the steward
  created   INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS league_budget_season ON league_budget (season_id, team_id);
CREATE UNIQUE INDEX IF NOT EXISTS league_budget_once ON league_budget (event_id, steam_id, kind, stage_no) WHERE kind IN ('entry', 'repair');

-- Team 1V1s: a team's captain or a manager challenges another team to an event of their making, scored as they chose
CREATE TABLE IF NOT EXISTS team_h2h (
  id          INTEGER PRIMARY KEY AUTOINCREMENT,
  challenger  TEXT NOT NULL,            -- the challenging team (teams.id)
  opponent    TEXT NOT NULL,            -- the challenged team
  by          TEXT NOT NULL,            -- who sent it
  spec        TEXT NOT NULL,            -- JSON: the event (checkEvent's value) + scoring (src/teamscore.js checkScoring)
  status      TEXT NOT NULL,            -- sent / accepted / declined / expired / cancelled / settled
  holder      TEXT,                     -- its holder league (kind th2h, made on accepting)
  event_id    INTEGER,
  winner      TEXT,                     -- settled: the winning team's id, NULL for no contest
  note        TEXT,
  result      TEXT,                     -- JSON: the teams' results as settled (teamResult)
  created     INTEGER NOT NULL,
  answer_by   INTEGER NOT NULL,
  answered    INTEGER,
  answered_by TEXT,
  settled     INTEGER
);
CREATE INDEX IF NOT EXISTS team_h2h_challenger ON team_h2h (challenger, status);
CREATE INDEX IF NOT EXISTS team_h2h_opponent ON team_h2h (opponent, status);
CREATE INDEX IF NOT EXISTS team_h2h_status ON team_h2h (status, answer_by);

-- Who drives for which team in a team match (a team 1V1's or a team cup's): its open roster, or the drivers it named
CREATE TABLE IF NOT EXISTS team_lineups (
  event_id INTEGER NOT NULL,              -- the match (league_events.id)
  team_id  TEXT NOT NULL,
  steam_id TEXT NOT NULL,
  by       TEXT,                          -- who named them (NULL: the roster, set when the match was made)
  at       INTEGER NOT NULL,
  PRIMARY KEY (event_id, steam_id)
);
CREATE INDEX IF NOT EXISTS team_lineups_team ON team_lineups (team_id, event_id);

-- Team cups: a knockout of team matches (src/teamcups.js); no entry fee, no prizes, not rated
CREATE TABLE IF NOT EXISTS team_cups (
  id          TEXT PRIMARY KEY,         -- also its holder league's id (kind tcup)
  name        TEXT NOT NULL,
  about       TEXT NOT NULL DEFAULT '',
  owner       TEXT NOT NULL,            -- who made it ('acr-daily': an official one)
  size        INTEGER NOT NULL,         -- 4 / 8 / 16 / 32 / 64 teams at most
  spec        TEXT NOT NULL,            -- JSON: what each match races (checkEvent's value) + scoring + lineupFor (cup / match)
  roster_min  INTEGER NOT NULL,         -- each team signs up this many drivers at least...
  roster_max  INTEGER NOT NULL,         -- ...and this many at most
  starts      INTEGER NOT NULL,
  round_hours INTEGER NOT NULL,
  status      TEXT NOT NULL,            -- open / running / finished / cancelled
  round       INTEGER NOT NULL DEFAULT 0,
  round_at    INTEGER,
  created     INTEGER NOT NULL,
  settled     INTEGER,
  official    INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS team_cups_status ON team_cups (status, starts);

CREATE TABLE IF NOT EXISTS team_cup_entries (
  cup_id  TEXT NOT NULL,
  team_id TEXT NOT NULL,
  by      TEXT NOT NULL,                  -- who signed it up (its captain or a manager)
  joined  INTEGER NOT NULL,
  seed    INTEGER,
  place   INTEGER,
  PRIMARY KEY (cup_id, team_id)
);

-- The drivers each team signed up for a cup: one team per driver per cup
CREATE TABLE IF NOT EXISTS team_cup_roster (
  cup_id   TEXT NOT NULL,
  team_id  TEXT NOT NULL,
  steam_id TEXT NOT NULL,
  joined   INTEGER NOT NULL,
  PRIMARY KEY (cup_id, steam_id)
);
CREATE INDEX IF NOT EXISTS team_cup_roster_team ON team_cup_roster (cup_id, team_id);

CREATE TABLE IF NOT EXISTS team_cup_matches (
  id       INTEGER PRIMARY KEY AUTOINCREMENT,
  cup_id   TEXT NOT NULL,
  round    INTEGER NOT NULL,
  slot     INTEGER NOT NULL,
  a        TEXT,                          -- the teams (a: the higher seed); NULL: a bye
  b        TEXT,
  event_id INTEGER,
  winner   TEXT,
  note     TEXT,
  UNIQUE (cup_id, round, slot)
);

-- COPILOT (migration 0048)
-- Each day's stage, car and conditions (hidden in the app until you have driven it).
CREATE TABLE IF NOT EXISTS copilot_days (
  date    TEXT PRIMARY KEY,
  track   TEXT NOT NULL,
  car     TEXT NOT NULL,
  weather TEXT,
  time    TEXT
);
-- A lobby: its host's role, the other who joined, both READY -> started. code: a private one's (never listed).
-- host_signal / guest_signal: each side's details for the apps' direct link (copilotlink.py).
CREATE TABLE IF NOT EXISTS copilot_lobbies (
  id           INTEGER PRIMARY KEY AUTOINCREMENT,
  date         TEXT NOT NULL,
  code         TEXT,
  host         TEXT NOT NULL,
  host_role    TEXT NOT NULL CHECK (host_role IN ('driver', 'codriver')),
  guest        TEXT,
  host_ready   INTEGER NOT NULL DEFAULT 0,
  guest_ready  INTEGER NOT NULL DEFAULT 0,
  state        TEXT NOT NULL DEFAULT 'open',      -- open | started | finished | dnf | closed
  created      INTEGER NOT NULL,
  updated      INTEGER NOT NULL,
  started      INTEGER,
  host_signal  TEXT,
  guest_signal TEXT,
  langs        TEXT,                              -- JSON list of language codes (0050)
  notes_token  TEXT,                              -- the driver's private notes link /n/<token>, a phone co-driver (0069)
  guest_phone  INTEGER NOT NULL DEFAULT 0         -- 1: the guest is a co-driver on a phone, without the game (0089)
);
CREATE INDEX IF NOT EXISTS copilot_lobbies_open ON copilot_lobbies (date, state);
CREATE INDEX IF NOT EXISTS copilot_lobbies_state ON copilot_lobbies (state);                       -- (0136)
CREATE INDEX IF NOT EXISTS copilot_lobbies_code ON copilot_lobbies (code);
CREATE UNIQUE INDEX IF NOT EXISTS copilot_lobbies_notes ON copilot_lobbies (notes_token);
-- Once a day in each role: a row as a lobby starts.
CREATE TABLE IF NOT EXISTS copilot_tries (
  date     TEXT NOT NULL,
  steam_id TEXT NOT NULL,
  role     TEXT NOT NULL CHECK (role IN ('driver', 'codriver')),
  lobby_id INTEGER NOT NULL,
  created  INTEGER NOT NULL,
  PRIMARY KEY (date, steam_id, role)
);
CREATE INDEX IF NOT EXISTS copilot_tries_lobby ON copilot_tries (lobby_id);
-- A started lobby's run: the crew's (the driver's app sends it), or a DNF.
CREATE TABLE IF NOT EXISTS copilot_runs (
  id          INTEGER PRIMARY KEY AUTOINCREMENT,
  date        TEXT NOT NULL,
  lobby_id    INTEGER NOT NULL UNIQUE,
  driver      TEXT NOT NULL,
  codriver    TEXT NOT NULL,
  status      TEXT NOT NULL,                       -- finished | dnf
  reason      TEXT,
  clock_ms    INTEGER,
  resets      INTEGER NOT NULL DEFAULT 0,
  total_ms    INTEGER,
  splits      TEXT,
  app_version TEXT,
  started_at  INTEGER,
  created     INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS copilot_runs_date ON copilot_runs (date, status, total_ms);

-- CASUAL (migration 0050): lobbies of up to 4 (the host drives, up to 3 co-drivers), no results.
CREATE TABLE IF NOT EXISTS casual_lobbies (
  id      INTEGER PRIMARY KEY AUTOINCREMENT,
  token   TEXT NOT NULL UNIQUE,                  -- the pacenotes page's (/n/<token>)
  code    TEXT,                                  -- a private lobby's
  host    TEXT NOT NULL,
  track   TEXT NOT NULL,
  car     TEXT NOT NULL,
  weather TEXT NOT NULL,
  time    TEXT NOT NULL,
  langs   TEXT,                                  -- JSON list of language codes
  camera  TEXT NOT NULL DEFAULT 'any',           -- any | cockpit
  state   TEXT NOT NULL DEFAULT 'open',          -- open | started | finished | closed
  created INTEGER NOT NULL,
  updated INTEGER NOT NULL,
  started INTEGER
);
CREATE INDEX IF NOT EXISTS casual_lobbies_state ON casual_lobbies (state, created);
CREATE INDEX IF NOT EXISTS casual_lobbies_host ON casual_lobbies (host, state);
CREATE INDEX IF NOT EXISTS casual_lobbies_code ON casual_lobbies (code);
CREATE TABLE IF NOT EXISTS casual_members (
  lobby_id INTEGER NOT NULL,
  steam_id TEXT NOT NULL,
  seat     INTEGER NOT NULL CHECK (seat BETWEEN 0 AND 3),   -- 0 the host (the driver)
  ready    INTEGER NOT NULL DEFAULT 0,
  joined   INTEGER NOT NULL,
  phone    INTEGER NOT NULL DEFAULT 0,           -- 1: a co-driver on a phone, without the game (0089)
  PRIMARY KEY (lobby_id, steam_id),
  UNIQUE (lobby_id, seat)
);
CREATE INDEX IF NOT EXISTS casual_members_player ON casual_members (steam_id);
CREATE TABLE IF NOT EXISTS casual_signals (
  lobby_id INTEGER NOT NULL,
  from_id  TEXT NOT NULL,
  to_id    TEXT NOT NULL,
  data     TEXT NOT NULL,
  updated  INTEGER NOT NULL,
  PRIMARY KEY (lobby_id, from_id, to_id)
);
CREATE INDEX IF NOT EXISTS casual_signals_to ON casual_signals (lobby_id, to_id);

-- REPLAYS (src/replays.js): a counted run followed by the server while it is driven (its hash chain, on the server's
-- clock), the drivers' replay keys, the replays uploaded (a proof, a steward's request, one shared), and the stewards'
-- requests for one.
CREATE TABLE IF NOT EXISTS replay_keys (
  steam_id TEXT NOT NULL,
  key      TEXT NOT NULL,                        -- the app's Ed25519 public key (hex)
  created  INTEGER NOT NULL,
  PRIMARY KEY (steam_id, key)
);
CREATE TABLE IF NOT EXISTS replay_runs (
  rid        TEXT PRIMARY KEY,
  nonce      TEXT NOT NULL,
  steam_id   TEXT NOT NULL,
  kind       TEXT NOT NULL,                      -- daily | event
  ref        TEXT NOT NULL,                      -- a daily's id (2026-11-26/1), event:<id>:<stage index>
  track      TEXT NOT NULL,
  car        TEXT NOT NULL,
  key        TEXT NOT NULL,
  begin_ms   INTEGER NOT NULL,                   -- the server's clock at the begin
  begin_clock INTEGER NOT NULL,                  -- the stage clock the app said then (ms)
  commits    TEXT NOT NULL DEFAULT '[]',         -- JSON [[count, hash, server ms, stage clock ms], ...]
  fin_ms     INTEGER,                            -- the stage clock at the finish line, as the final commit said
  uploaded   TEXT                                -- the replay's code once uploaded
);
CREATE INDEX IF NOT EXISTS replay_runs_driver ON replay_runs (steam_id, begin_ms);
CREATE INDEX IF NOT EXISTS replay_runs_ref ON replay_runs (ref, steam_id, begin_ms);
CREATE INDEX IF NOT EXISTS replay_runs_names ON replay_runs (kind, ref, track);   -- (the stages' names: 0129)
CREATE TABLE IF NOT EXISTS replay_files (
  code      TEXT PRIMARY KEY,                    -- its address: /r/<code>
  rid       TEXT,
  steam_id  TEXT NOT NULL,
  kind      TEXT NOT NULL,
  ref       TEXT,
  track     TEXT NOT NULL,
  car       TEXT NOT NULL,
  status    TEXT NOT NULL,                       -- finished | dnf | ended...
  fin_ms    INTEGER,
  penalty_ms INTEGER,
  verdict   TEXT NOT NULL,                       -- clean | review | refused
  report    TEXT NOT NULL,                       -- JSON: the checks
  digest    TEXT NOT NULL,                       -- what the driver's key signed (hex)
  why       TEXT NOT NULL,                       -- dnf | steward | event | share
  public    INTEGER NOT NULL DEFAULT 0,
  action    TEXT,                                -- what it did: reinstated / time set / sent to review
  data      BLOB NOT NULL,                       -- the file as uploaded (gzip'd)
  size      INTEGER NOT NULL,
  views     INTEGER NOT NULL DEFAULT 0,
  created   INTEGER NOT NULL,
  expires   INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS replay_files_driver ON replay_files (steam_id, created);
CREATE INDEX IF NOT EXISTS replay_files_ref ON replay_files (ref);
CREATE INDEX IF NOT EXISTS replay_files_expires ON replay_files (expires);
CREATE TABLE IF NOT EXISTS replay_requests (
  id        INTEGER PRIMARY KEY AUTOINCREMENT,
  event_id  INTEGER NOT NULL,
  stage_no  INTEGER NOT NULL,                    -- 0 = SS1
  steam_id  TEXT NOT NULL,                       -- the driver asked
  by        TEXT NOT NULL,                       -- the steward who asked
  reason    TEXT NOT NULL,
  state     TEXT NOT NULL DEFAULT 'open',        -- open | sent | none
  code      TEXT,                                -- the replay sent
  created   INTEGER NOT NULL,
  answered  INTEGER
);
CREATE INDEX IF NOT EXISTS replay_requests_driver ON replay_requests (steam_id, state);
CREATE INDEX IF NOT EXISTS replay_requests_event ON replay_requests (event_id);


-- Supporters on Buy Me a Coffee (src/supporters.js): kept from its webhook, for the app's thank-you bar.
CREATE TABLE IF NOT EXISTS supporters (
  id      TEXT PRIMARY KEY,                     -- <object>:<Buy Me a Coffee id> (donation:98765, membership:12)
  kind    TEXT NOT NULL,                        -- coffee | shop | member | monthly
  name    TEXT NOT NULL,                        -- the name shown on Buy Me a Coffee ("Someone" when hidden)
  coffees INTEGER,
  level   TEXT,                                 -- a member's level
  active  INTEGER NOT NULL DEFAULT 1,           -- members / monthly: 0 once cancelled or paused
  at      INTEGER NOT NULL,                     -- unix seconds: given / started
  updated INTEGER NOT NULL                      -- ms
);
CREATE INDEX IF NOT EXISTS supporters_at ON supporters (at);

-- SETUPS (src/setups.js): car setups the drivers share, for a car and a stage (track NULL: any stage, of surface or
-- any). data: the game's setup as the app reads it, {id, by: {path: value}}. public 0: reached by its code only.
CREATE TABLE IF NOT EXISTS setups (
  code TEXT PRIMARY KEY,
  steam_id TEXT NOT NULL,
  car TEXT NOT NULL,
  track TEXT,
  surface TEXT,
  title TEXT NOT NULL,
  notes TEXT,
  data TEXT NOT NULL,
  public INTEGER NOT NULL DEFAULT 1,
  votes INTEGER NOT NULL DEFAULT 0,
  downloads INTEGER NOT NULL DEFAULT 0,
  created INTEGER NOT NULL,
  updated INTEGER NOT NULL,
  stars_sum INTEGER NOT NULL DEFAULT 0   -- kept with setup_votes, as votes (how many)
);
CREATE INDEX IF NOT EXISTS setups_car ON setups (car, public, votes);
CREATE INDEX IF NOT EXISTS setups_driver ON setups (steam_id, created);
CREATE TABLE IF NOT EXISTS setup_votes (
  code TEXT NOT NULL,
  steam_id TEXT NOT NULL,
  created INTEGER NOT NULL,
  stars INTEGER NOT NULL DEFAULT 5,      -- 1..5
  PRIMARY KEY (code, steam_id)
);

-- REMIX (src/hardcore.js; the user, 2 Dec 2026: "a community hardcore daily ... every day a new stage is picked by
-- remixer, random"): a third daily on a stage nobody has seen, made on each driver's PC by ACR Remixer from their own
-- game files. Hardcore Mode on, assists off, no respawns, one go a day.
--
-- hc_days: the day's stage as the remixer makes it (level, seed and length, with the remixer's version: the same three
-- make the same stage only with the same version), its car and conditions.
CREATE TABLE IF NOT EXISTS hc_days (
  date     TEXT PRIMARY KEY,
  level    TEXT    NOT NULL,             -- the game level it is cut from ('WalesS4HafrenSouth')
  seed     INTEGER NOT NULL,             -- 6 digits: the game's telemetry keeps 32 characters of a stage's name
  length   INTEGER NOT NULL,             -- the length asked for, m (the stage is the closest the road allows)
  car      TEXT    NOT NULL,
  weather  TEXT,
  time     TEXT,
  remixer  TEXT    NOT NULL,             -- ACR Remixer's version the stage is made with ('0.4.3')
  created  INTEGER NOT NULL,
  route    TEXT,                         -- its centre line [[x, z]...] as the first app made it (0065: the website's map)
  route_m  REAL,
  route_by TEXT
);
-- A driver's go on a day: written as their app starts making the stage (from then on it is theirs to see: their one go),
-- 'released' when the stage couldn't be made on their PC (a few times a day: they may start again), then 'finished' or
-- 'dnf' (no result HC.driveMs after the start is a DNF).
CREATE TABLE IF NOT EXISTS hc_runs (
  id          INTEGER PRIMARY KEY AUTOINCREMENT,
  date        TEXT    NOT NULL,
  steam_id    TEXT    NOT NULL,
  state       TEXT    NOT NULL,           -- started | released | finished | dnf
  reason      TEXT,
  clock_ms    INTEGER,
  resets      INTEGER NOT NULL DEFAULT 0,
  total_ms    INTEGER,
  releases    INTEGER NOT NULL DEFAULT 0,
  app_version TEXT,
  started     INTEGER NOT NULL,
  ended       INTEGER,
  created     INTEGER NOT NULL,
  splits      TEXT                         -- JSON [ms|null, ...] at the split fractions, finished runs (0067)
);
CREATE UNIQUE INDEX IF NOT EXISTS hc_runs_one ON hc_runs (date, steam_id);
CREATE INDEX IF NOT EXISTS hc_runs_board ON hc_runs (date, state, total_ms);

-- Twitch (src/twitchsubs.js): drivers' linked Twitch accounts, the channel's current subscribers (kept from Twitch's
-- EventSub), the alerts the stream overlays show (subs, gifts, Bits, raids, follows, Channel Points sounds) and the
-- channel's own sign-in (kept, encrypted: the sound reward's redemptions are fulfilled or refunded with it).
CREATE TABLE IF NOT EXISTS twitch_links (
  steam_id  TEXT PRIMARY KEY,                   -- the driver
  twitch_id TEXT NOT NULL UNIQUE,               -- their Twitch user id (one driver per Twitch account)
  login     TEXT NOT NULL,                      -- twitch.tv/<login>
  name      TEXT NOT NULL,                      -- their Twitch display name
  linked    INTEGER NOT NULL                    -- ms
);
CREATE TABLE IF NOT EXISTS twitch_subs (
  twitch_id TEXT PRIMARY KEY,                   -- a subscriber to the channel, linked or not
  login     TEXT,
  tier      INTEGER NOT NULL,                   -- 1, 2 or 3 (Twitch's 1000 / 2000 / 3000)
  gift      INTEGER NOT NULL DEFAULT 0,
  updated   INTEGER NOT NULL                    -- ms
);
CREATE TABLE IF NOT EXISTS twitch_alerts (
  seq    INTEGER PRIMARY KEY AUTOINCREMENT,     -- the overlays' place in the list (never used twice)
  id     TEXT NOT NULL UNIQUE,                  -- Twitch's message id: a delivery sent twice is kept once
  kind   TEXT NOT NULL,                         -- sub | resub | gift | cheer | raid | follow | sound
  name   TEXT NOT NULL,                         -- who ("Anonymous" for an anonymous gift or cheer)
  amount INTEGER,                               -- gift: subs given; cheer: Bits; raid: viewers; resub: months
  tier   INTEGER,
  sound  TEXT,                                  -- sound: the sound's name
  at     INTEGER NOT NULL                       -- ms (a sound: when it plays)
);
CREATE INDEX IF NOT EXISTS twitch_alerts_at ON twitch_alerts (at);
CREATE TABLE IF NOT EXISTS twitch_channel (
  id         INTEGER PRIMARY KEY CHECK (id = 1),
  broadcaster_id TEXT NOT NULL,
  login      TEXT NOT NULL,
  refresh    TEXT,                              -- the channel's refresh token, AES-GCM with a key from TWITCH_CLIENT_SECRET
  reward_id  TEXT,                              -- the "Play a sound" Channel Points reward (made by this app)
  sound_cost INTEGER NOT NULL DEFAULT 300,
  sounds     TEXT NOT NULL DEFAULT '[]',        -- JSON: the names viewers may type (the sound board's file names)
  next_sound INTEGER NOT NULL DEFAULT 0,        -- ms: the earliest the next sound may play
  revoked    TEXT,                              -- what Twitch stopped (a revocation), null while all is well
  updated    INTEGER NOT NULL
);

-- Stage scores (src/stagevotes.js): 1 to 10 for a stage a driver has driven, given in the post-race interview (the
-- app's questionnaire.py) or changed on /remixer. One score a driver per stage, whichever run it came after.
CREATE TABLE IF NOT EXISTS stage_votes (
  stage    TEXT NOT NULL,              -- 'remix:<level>:<seed>:<length>' | the game's stage id | 'track:<track>'
  steam_id TEXT NOT NULL,
  score    INTEGER NOT NULL,           -- 1..10
  target   TEXT NOT NULL,              -- the run it was given after: '2026-12-03/1', 'tt:...', 'event:12/0', 'hc:2026-12-03'
  created  INTEGER NOT NULL,
  updated  INTEGER NOT NULL,
  shown_at INTEGER NOT NULL DEFAULT 0, -- on /remixer from then: an event's once its championship / cup / rally is over (its
                                       -- stages may be hidden, a cup's next round the same stages), REMIX's day once over
  PRIMARY KEY (stage, steam_id)
);
CREATE INDEX IF NOT EXISTS stage_votes_steam ON stage_votes (steam_id);
-- what a scored stage is, for its page: written with its first score
CREATE TABLE IF NOT EXISTS voted_stages (
  stage    TEXT PRIMARY KEY,
  track    TEXT NOT NULL,              -- ACR DAILY's name for it ('Sweden Vargasen · remix 418302 · 4.5 km')
  rally    TEXT,
  level    TEXT,                       -- a remixed stage's: the level it is cut from, its seed and length asked
  seed     INTEGER,
  length   INTEGER,
  first_on TEXT,
  created  INTEGER NOT NULL
);
-- CAREER > LICENCES (src/licences.js): each test's stage as the first app made it (its centre line and length: the
-- section is timed on it), and each driver's best run on each test.
CREATE TABLE IF NOT EXISTS lc_stages (
  test     TEXT PRIMARY KEY,              -- 'rookie-03'
  remixer  TEXT NOT NULL,                 -- the ACR Remixer version it was made with
  length_m INTEGER NOT NULL,
  route    TEXT NOT NULL,                 -- JSON [[x, z]...]: the stage's centre line, every ~10 m
  section_from REAL,                      -- the timed section (the road written as notes), m along the route
  section_to   REAL,
  by       TEXT,                          -- the Steam id of the app that sent it
  at       INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS lc_runs (
  test        TEXT NOT NULL,
  steam_id    TEXT NOT NULL,
  total_ms    INTEGER NOT NULL,           -- the best run's: the game's stage time + penalties
  clock_ms    INTEGER,
  resets      INTEGER NOT NULL DEFAULT 0,
  splits      TEXT,                       -- JSON [ms...]: the best run's clock at the split points
  app_version TEXT,
  at          INTEGER NOT NULL,           -- when the best run was sent
  runs        INTEGER NOT NULL DEFAULT 1, -- finished runs sent, all told
  PRIMARY KEY (test, steam_id)
);
CREATE INDEX IF NOT EXISTS lc_runs_board ON lc_runs (test, total_ms);
CREATE INDEX IF NOT EXISTS lc_runs_driver ON lc_runs (steam_id);           -- (0119)

-- CAREER (src/career.js, src/careerdata.js, docs/career.md; 0075): a driver's career, money (euros, never credits),
-- cars, contracts, results and news; the championships are leagues (leagues.career)
CREATE TABLE IF NOT EXISTS career_drivers (
  steam_id TEXT PRIMARY KEY,
  champ    TEXT NOT NULL,                 -- the championship raced ('rookie-m')
  rep      INTEGER NOT NULL DEFAULT 0,    -- reputation
  car_id   INTEGER,                       -- career_cars.id: the car raced
  crew     TEXT NOT NULL DEFAULT 'privateer',
  insured  INTEGER NOT NULL DEFAULT 0,
  promo    TEXT,                          -- JSON {to, until (a season's index)}: a promotion waiting for its licence
  started  INTEGER NOT NULL,
  updated  INTEGER NOT NULL,
  grp      INTEGER,                       -- (0082) the group in its championship (1 = A); NULL: dealt next
  rival    TEXT,                          -- (0082) a steam_id: the season's rival (src/careersponsor.js)
  rival_season INTEGER
);
CREATE TABLE IF NOT EXISTS career_ledger (
  id          INTEGER PRIMARY KEY AUTOINCREMENT,
  steam_id    TEXT NOT NULL,
  season      INTEGER NOT NULL,           -- the season's index (0: Winter 2027)
  kind        TEXT NOT NULL,              -- careerdata.js LEDGER
  amount      INTEGER NOT NULL,           -- € (+ in, - out)
  contract_id INTEGER,                    -- paid from a team's budget (career_contracts.id): not the driver's money
  event_id    INTEGER,
  ref         TEXT,                       -- what makes it once ('entry:123')
  note        TEXT,
  created     INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS career_ledger_driver ON career_ledger (steam_id, created);
CREATE UNIQUE INDEX IF NOT EXISTS career_ledger_once ON career_ledger (steam_id, ref) WHERE ref IS NOT NULL;
CREATE TABLE IF NOT EXISTS career_cars (
  id          INTEGER PRIMARY KEY AUTOINCREMENT,
  steam_id    TEXT NOT NULL,
  car         TEXT NOT NULL,              -- src/cars.js id
  source      TEXT NOT NULL,              -- how its owner has it: new (the dealer), auction, rent, works, house (the house's lot)
  paid        INTEGER NOT NULL DEFAULT 0,
  condition   TEXT,                       -- JSON {part: life 0-100}: the parts not new, as the last finish line left them
  km          REAL NOT NULL DEFAULT 0,
  rounds      INTEGER NOT NULL DEFAULT 0, -- rallies started in it (every owner's)
  contract_id INTEGER,                    -- works: the team's contract
  bought      INTEGER NOT NULL,
  gone        INTEGER,                    -- given back, sold to the house, or a house lot nobody bought
  batch       INTEGER,                    -- the season (index) it was built in
  chassis     INTEGER,                    -- its number in its model's run that season (the dealer's: 1 to the run)
  origin      TEXT,                       -- where it began: dealer, works (a team's car), house
  listed      INTEGER                     -- career_auctions.id: up for auction now (locked)
);
CREATE INDEX IF NOT EXISTS career_cars_driver ON career_cars (steam_id);
CREATE UNIQUE INDEX IF NOT EXISTS career_cars_chassis ON career_cars (car, batch, chassis) WHERE chassis IS NOT NULL;
CREATE TABLE IF NOT EXISTS career_auctions (  -- the auction house: a car (with its condition, km and story) for sale
  id       INTEGER PRIMARY KEY AUTOINCREMENT,
  car_id   INTEGER NOT NULL,              -- career_cars.id
  seller   TEXT NOT NULL,                 -- a steam_id, or 'house'
  lo       INTEGER NOT NULL,              -- the estimate (EUR)
  hi       INTEGER NOT NULL,
  start    INTEGER NOT NULL,              -- the first bid's least
  reserve  INTEGER NOT NULL DEFAULT 0,    -- the least it sells for
  closes   INTEGER NOT NULL,              -- (a late bid moves it on)
  state    TEXT NOT NULL,                 -- open, sold, unsold, withdrawn
  top      INTEGER,                       -- the highest bid
  top_sid  TEXT,                          -- and its bidder (their money held until outbid or the close)
  bids     INTEGER NOT NULL DEFAULT 0,
  price    INTEGER,                       -- sold: the hammer price
  created  INTEGER NOT NULL,
  settled  INTEGER,
  note     TEXT                           -- (0082) a house lot's story (careerdata.js HOUSE_STORIES)
);
CREATE INDEX IF NOT EXISTS career_auctions_open ON career_auctions (state, closes);
CREATE INDEX IF NOT EXISTS career_auctions_top ON career_auctions (top_sid, state);
CREATE TABLE IF NOT EXISTS career_bids (
  id         INTEGER PRIMARY KEY AUTOINCREMENT,
  auction_id INTEGER NOT NULL,
  steam_id   TEXT NOT NULL,
  amount     INTEGER NOT NULL,
  at         INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS career_bids_auction ON career_bids (auction_id, amount);
CREATE TABLE IF NOT EXISTS career_contracts (
  id       INTEGER PRIMARY KEY AUTOINCREMENT,
  steam_id TEXT NOT NULL,
  kind     TEXT NOT NULL,                 -- sponsor, team
  key      TEXT NOT NULL,                 -- careerdata.js SPONSORS / TEAMS
  season   INTEGER NOT NULL,
  champ    TEXT NOT NULL,
  terms    TEXT NOT NULL,                 -- JSON: the € it pays, a team's type, budget and target
  state    TEXT NOT NULL,                 -- active, ended, released, declined (an offer turned down)
  signed   INTEGER NOT NULL,
  ended    INTEGER
);
CREATE INDEX IF NOT EXISTS career_contracts_driver ON career_contracts (steam_id, season);
CREATE TABLE IF NOT EXISTS career_rounds (
  event_id INTEGER PRIMARY KEY,           -- league_events.id
  kind     TEXT NOT NULL,                 -- round (a championship's), side (an off week's: src/careersides.js)
  side     TEXT,                          -- side: test, fanshow, sponsor, friendly (careerdata.js SIDES)
  season   INTEGER NOT NULL,
  tier     TEXT NOT NULL,
  champ    TEXT,                          -- round, side: its championship
  no       INTEGER,                       -- round: the season's rally, 1 to 5 (5: the Season Finale); side: its week
  fee      INTEGER,                       -- sanctioned: its entry fee (€)
  by       TEXT,                          -- sanctioned: who asked; a Sponsor Day: its sponsor
  settled  INTEGER,
  created  INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS career_rounds_season ON career_rounds (season, tier);
CREATE TABLE IF NOT EXISTS career_results (
  event_id INTEGER NOT NULL,
  steam_id TEXT NOT NULL,
  car_id   INTEGER,                       -- career_cars.id driven
  champ    TEXT,
  pos      INTEGER,
  finished INTEGER,
  facts    TEXT,                          -- JSON: what the settlement saw (careerdata.js objectiveUnits)
  earned   INTEGER,                       -- € the settlement paid
  started  INTEGER NOT NULL,
  settled  INTEGER,
  wreck    TEXT,                          -- JSON {part: life}: the worst the app saw on the stage being driven (its live
                                          -- posts; cleared at each finish line): the car of a DNF or one left on a stage
  PRIMARY KEY (event_id, steam_id)
);
CREATE INDEX IF NOT EXISTS career_results_driver ON career_results (steam_id, started);
CREATE TABLE IF NOT EXISTS career_seasons (
  season   INTEGER NOT NULL,
  steam_id TEXT NOT NULL,
  champ    TEXT NOT NULL,
  pos      INTEGER,
  field    INTEGER,
  points   INTEGER,
  rounds   INTEGER,
  outcome  TEXT,                          -- up, down, stay, waiting (up, the licence missing)
  created  INTEGER NOT NULL,
  grp      INTEGER,                       -- (0082) the group it was in
  PRIMARY KEY (season, steam_id)
);
CREATE TABLE IF NOT EXISTS career_news (
  id       INTEGER PRIMARY KEY AUTOINCREMENT,
  steam_id TEXT NOT NULL,
  at       INTEGER NOT NULL,
  kind     TEXT NOT NULL,
  text     TEXT NOT NULL,
  amount   INTEGER
);
CREATE INDEX IF NOT EXISTS career_news_driver ON career_news (steam_id, at);
CREATE TABLE IF NOT EXISTS career_marks (     -- what the cron has done once ('made:0', 'ended:0', 'jobs:12')
  key TEXT PRIMARY KEY,
  at  INTEGER NOT NULL
);
-- ROAD TO PRO (0082): the sponsor market's pitches, the press
CREATE TABLE IF NOT EXISTS career_goals (       -- a rally's goals for a driver, as first seen (src/careersponsor.js)
  event_id INTEGER NOT NULL,
  steam_id TEXT NOT NULL,
  expected INTEGER NOT NULL,                    -- the place their pace says
  field    INTEGER NOT NULL,                    -- in a field of this many
  rival    TEXT,                                -- a steam_id
  created  INTEGER NOT NULL,
  PRIMARY KEY (event_id, steam_id)
);

CREATE TABLE IF NOT EXISTS career_packs (       -- (0089) the store's packs, as opened (src/careerpacks.js)
  id       INTEGER PRIMARY KEY AUTOINCREMENT,
  steam_id TEXT NOT NULL,
  pack     TEXT NOT NULL,                       -- bronze, silver, gold
  season   INTEGER NOT NULL,
  week     INTEGER NOT NULL,                    -- weeks since the first season's start
  no       INTEGER NOT NULL,                    -- the driver's pack of that week (1, 2...: two opened at once can't both be it)
  price    INTEGER NOT NULL,                    -- (NULL when the money isn't there: the purchase is undone)
  cards    TEXT NOT NULL,                       -- JSON: what was in it
  opened   INTEGER NOT NULL,
  UNIQUE (steam_id, week, no)
);
CREATE TABLE IF NOT EXISTS career_perks (       -- (0089) the cards in hand from them (src/careerperks.js)
  id       INTEGER PRIMARY KEY AUTOINCREMENT,
  steam_id TEXT NOT NULL,
  kind     TEXT NOT NULL,                       -- garage, dealer, service, truck, borrow, contract
  grade    TEXT NOT NULL,                       -- common, rare, epic
  pct      INTEGER NOT NULL DEFAULT 100,
  full     INTEGER NOT NULL,                    -- what it had at first: EUR to save, seconds (service) or times
  left     INTEGER NOT NULL,                    -- and has left
  created  INTEGER NOT NULL,
  used     INTEGER,                             -- last used
  ref      TEXT                                 -- by which bill (career_ledger.ref)
);
CREATE INDEX IF NOT EXISTS career_perks_driver ON career_perks (steam_id, left);
CREATE TABLE IF NOT EXISTS career_press (       -- interviews (src/careerpress.js)
  id        INTEGER PRIMARY KEY AUTOINCREMENT,
  steam_id  TEXT NOT NULL,
  ref       TEXT NOT NULL,                      -- 'round:<event id>', 'media:<season>'
  kind      TEXT NOT NULL,                      -- round, media
  season    INTEGER NOT NULL,
  title     TEXT NOT NULL,
  questions TEXT NOT NULL,                      -- JSON [{id, ctx}]
  answers   TEXT,                               -- JSON [answer index, -1: no comment]
  opened    INTEGER NOT NULL,
  closes    INTEGER NOT NULL,
  done      INTEGER,
  used      INTEGER,                            -- (0090) the rally (event id) its answers were paid or charged at
  UNIQUE (steam_id, ref)
);
CREATE INDEX IF NOT EXISTS career_press_open ON career_press (done, closes);
CREATE INDEX IF NOT EXISTS career_press_driver ON career_press (steam_id, opened);

-- MY CALENDAR (src/calendar.js, migration 0083): each driver's private calendar feed, /cal/<token>.ics
CREATE TABLE IF NOT EXISTS calendar_feeds (
  steam_id TEXT PRIMARY KEY,
  token    TEXT NOT NULL UNIQUE,        -- 32 characters, base64url: the feed's address, its only key
  created  INTEGER NOT NULL,            -- ms: when this token was made
  tz       TEXT                         -- the driver's time zone, as their browser says it (0105); NULL: their country's
);
-- Stream bets (src/streambets.js): Twitch Predictions on the dailies for the channel's own stream, opened, closed and
-- settled by the site; the state of it all (one row), and today's best predictors (points won, from Twitch's top
-- predictors of each settled bet).
CREATE TABLE IF NOT EXISTS stream_bets (
  id        INTEGER PRIMARY KEY AUTOINCREMENT,
  kind      TEXT NOT NULL,                      -- where | line | clean | h2h | record | count
  date      TEXT NOT NULL,                      -- the dailies' day
  slot      INTEGER NOT NULL,                   -- SS1 / SS2
  title     TEXT NOT NULL,
  outcomes  TEXT NOT NULL,                      -- JSON [{key, title, id (Twitch's), points, users, top, from?, to?}]
  subject   TEXT NOT NULL,                      -- JSON: the driver(s) {sid, name, country, seen}, the line
  twitch_id TEXT,                               -- the prediction on Twitch
  status    TEXT NOT NULL,                      -- open | locked | resolved | canceled
  opened    INTEGER NOT NULL,                   -- ms
  locks     INTEGER NOT NULL,                   -- ms: betting closes (or closed)
  deadline  INTEGER,                            -- ms: a quiet bet's end
  winner    TEXT,                               -- the winning outcome's key
  result    TEXT,                               -- what happened, in words
  top       TEXT,                               -- JSON: the best winners [{id, name, won}]
  settled   INTEGER                             -- ms
);
CREATE INDEX IF NOT EXISTS stream_bets_status ON stream_bets (status);
CREATE INDEX IF NOT EXISTS stream_bets_date ON stream_bets (date);
CREATE TABLE IF NOT EXISTS stream_bets_state (
  id         INTEGER PRIMARY KEY CHECK (id = 1),
  paused     INTEGER NOT NULL DEFAULT 0,
  kinds      TEXT NOT NULL DEFAULT '["where","line","clean","h2h","record","count"]',
  tick       INTEGER NOT NULL DEFAULT 0,        -- ms: the last time the bets moved on
  idle_since INTEGER NOT NULL DEFAULT 0,        -- ms: nobody on a stage since
  next_at    INTEGER NOT NULL DEFAULT 0,        -- ms: no new bet before
  force      INTEGER NOT NULL DEFAULT 0,        -- "a bet now" pressed
  last_kind  TEXT,
  quiet_slot INTEGER,
  cam        TEXT,                              -- the driver TV shows (the card on the streamer's PC says)
  cam_slot   INTEGER,
  cam_at     INTEGER,
  access     TEXT,                              -- the channel's access token, sealed (src/twitchsubs.js sealToken)
  access_exp INTEGER,
  error      TEXT,                              -- what Twitch said last time it refused
  error_at   INTEGER
);
CREATE TABLE IF NOT EXISTS stream_bet_wins (
  twitch_id TEXT NOT NULL,
  date      TEXT NOT NULL,                      -- the day (UTC) of the stream
  name      TEXT NOT NULL,
  won       INTEGER NOT NULL DEFAULT 0,         -- Channel Points won that day
  bets      INTEGER NOT NULL DEFAULT 0,         -- bets won that day
  PRIMARY KEY (twitch_id, date)
);

-- World Rally Series '27 (src/wrs.js, src/wrsapi.js wrsTick): each counted round's podium (round 1..12) and each
-- season's top three (round 0), written once the round or the season is over. A round's winner: a trophy on their
-- driver page; the season's champion also gets the badge:wrs-champion shop item.
CREATE TABLE IF NOT EXISTS wrs_awards (
  season INTEGER NOT NULL,
  round INTEGER NOT NULL,
  steam_id TEXT NOT NULL,
  place INTEGER NOT NULL,
  points INTEGER NOT NULL DEFAULT 0,
  score_ms INTEGER,
  at INTEGER NOT NULL,
  PRIMARY KEY (season, round, steam_id)
);
CREATE INDEX IF NOT EXISTS wrs_awards_driver ON wrs_awards (steam_id);


-- World Rally Series '27 (src/wrs.js loadItineraries): each event's six stages, kept off the public repository so they
-- stay secret until the event's itinerary is out (its Friday 00:00 UTC). stages: JSON [{id, weather, time}] (game stage
-- id, weather key of src/conditions.js WEATHER, 'HH:MM'). Filled by tools/wrs_itinerary.mjs from a private file.
CREATE TABLE IF NOT EXISTS wrs_itineraries (
  season INTEGER NOT NULL,
  round INTEGER NOT NULL,
  stages TEXT NOT NULL,
  updated INTEGER NOT NULL,
  PRIMARY KEY (season, round)
);


-- LIVE NOW in the app (src/presence.js): one row per open app, its own random id and when it last said it was open.
CREATE TABLE IF NOT EXISTS app_presence (
  id TEXT PRIMARY KEY,
  seen INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS app_presence_seen ON app_presence (seen);
-- how many were online, every 5 minutes (src/presence.js countOnline): the admin page's Online tab
CREATE TABLE IF NOT EXISTS online_counts (
  at      INTEGER PRIMARY KEY,           -- ms, a whole 5 minutes
  apps    INTEGER NOT NULL,              -- the apps open (heard from in the 5 minutes before)
  driving INTEGER NOT NULL               -- the drivers on a stage of a daily, a time trial or an event
);
-- ... and before those counts began, one row an hour (migrations/0124)
CREATE TABLE IF NOT EXISTS online_history (
  at      INTEGER PRIMARY KEY,           -- ms, a whole hour
  apps    INTEGER,                       -- the apps open, from Cloudflare's samples of their calls (about 20 % off); NULL: not known
  driving INTEGER NOT NULL               -- the most drivers on a stage at once, from the results sent
);
-- how many play the game on Steam at the same moments (migrations/0125)
CREATE TABLE IF NOT EXISTS steam_counts (
  at      INTEGER PRIMARY KEY,           -- ms, a whole 5 minutes, as online_counts' (a whole hour, as online_history's)
  players INTEGER NOT NULL
);
-- FREE ROAM in SAPPORO TEINE RALLY SCHOOL (src/roam.js, migrations/0092): each driver's best on each activity's board.
CREATE TABLE IF NOT EXISTS roam_scores (
  board TEXT NOT NULL,
  steam_id TEXT NOT NULL,
  value INTEGER NOT NULL,
  car TEXT,
  at INTEGER NOT NULL,
  weather TEXT,                -- (0095) the best's weather: clear, overcast, drizzle, rain, fog (NULL: not known)
  tod INTEGER,                 -- (0095) and its time of day, minutes from midnight
  PRIMARY KEY (board, steam_id)
);
CREATE INDEX IF NOT EXISTS roam_scores_board ON roam_scores (board, value);

-- PARTY: hotseat, several people on one PC (17 Dec 2026, src/party.js, docs/party-mode.md).
CREATE TABLE IF NOT EXISTS parties (
  id      INTEGER PRIMARY KEY AUTOINCREMENT,
  code    TEXT NOT NULL UNIQUE,                  -- /p/<code>, the QR on the host's screen
  host    TEXT NOT NULL,                         -- whose app runs it
  state   TEXT NOT NULL DEFAULT 'open',          -- open | over
  mode    TEXT,                                  -- rally (a party rally) | official (a daily...); NULL: not picked yet
  spec    TEXT,                                  -- JSON: the rally (checkRally), or {what: 'ss1'...}
  created INTEGER NOT NULL,
  expires INTEGER NOT NULL,
  ended   INTEGER
);
CREATE INDEX IF NOT EXISTS parties_host ON parties (host, state);
-- Who takes turns. steam_id NULL: a guest, a name the host typed. ok: the host let them in. left_at: out (kept: the
-- standings have them). skipped: the stage they asked to drive later.
CREATE TABLE IF NOT EXISTS party_seats (
  id       INTEGER PRIMARY KEY AUTOINCREMENT,
  party_id INTEGER NOT NULL,
  steam_id TEXT,
  name     TEXT NOT NULL,
  joined   INTEGER NOT NULL,
  ok       INTEGER NOT NULL DEFAULT 0,
  left_at  INTEGER,
  car      TEXT,
  skipped  INTEGER
);
CREATE INDEX IF NOT EXISTS party_seats_party ON party_seats (party_id);
CREATE UNIQUE INDEX IF NOT EXISTS party_seats_one ON party_seats (steam_id) WHERE left_at IS NULL AND steam_id IS NOT NULL;
-- A party rally's stage times.
CREATE TABLE IF NOT EXISTS party_times (
  party_id   INTEGER NOT NULL,
  seat_id    INTEGER NOT NULL,
  no         INTEGER NOT NULL,
  status     TEXT NOT NULL,                      -- finished | dnf
  total_ms   INTEGER,
  penalty_ms INTEGER,
  created    INTEGER NOT NULL,
  PRIMARY KEY (party_id, seat_id, no)
);
-- READY, pressed on the driver's own phone, for one official event: without it the host's PC can't drive it for them.
CREATE TABLE IF NOT EXISTS party_ready (
  seat_id INTEGER NOT NULL,
  cid     TEXT NOT NULL,                         -- '2026-12-18/1', 'cp:2026-12-18', 'tt:2026-12-14/1'
  at      INTEGER NOT NULL,
  PRIMARY KEY (seat_id, cid)
);

-- CAREER's watchlist (migrations/0099_career_watch.sql)
CREATE TABLE IF NOT EXISTS career_watch (
  steam_id TEXT NOT NULL,
  car      TEXT NOT NULL,                 -- a car model's id (cars.js)
  created  INTEGER NOT NULL,
  PRIMARY KEY (steam_id, car)
);
CREATE INDEX IF NOT EXISTS career_watch_car ON career_watch (car);
CREATE TABLE IF NOT EXISTS career_alerts (
  steam_id TEXT NOT NULL,
  ref      TEXT NOT NULL,                 -- l:<lot> listed, e:<lot> ending, b:<lot>:<hour> bids, s:<batch>:<car> low stock, r:<batch>:<car> new stock
  at       INTEGER NOT NULL,
  PRIMARY KEY (steam_id, ref)
);

-- RANK (src/rankpoints.js): the ranked and World Rally Series sessions' own number, apart from the dailies' rating.
-- Everyone starts at 1200. rank_done: a session is taken once (rated 0: fewer than 6 signed up).
CREATE TABLE IF NOT EXISTS rank_ratings (
  steam_id TEXT PRIMARY KEY,
  rating   REAL NOT NULL,
  races    INTEGER NOT NULL,
  peak     REAL NOT NULL,
  updated  INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_rank_ratings ON rank_ratings (rating DESC);
CREATE TABLE IF NOT EXISTS rank_history (
  steam_id TEXT NOT NULL,
  ref      TEXT NOT NULL,                 -- live:<the session's event id>
  delta    REAL NOT NULL,
  after    REAL NOT NULL,
  created  INTEGER NOT NULL,
  PRIMARY KEY (steam_id, ref)
);
CREATE TABLE IF NOT EXISTS rank_done (
  ref     TEXT PRIMARY KEY,
  rated   INTEGER NOT NULL,
  drivers INTEGER NOT NULL,
  created INTEGER NOT NULL
);
-- (a session by its event: the driver page's graph names each)
CREATE INDEX IF NOT EXISTS idx_live_sessions_event ON live_sessions (event_id);

-- Which files a time on a mod's stage, or in a mod's car, was driven with (the user, 26 Dec 2026: "build the fingerprints first").
-- src/modprints.js, docs/mods.md. Names, sizes and CRC-32s only, as a zip's own list has them: never a file.
CREATE TABLE IF NOT EXISTS file_sets (
  id      TEXT PRIMARY KEY,              -- the start of the SHA-256 of the list below: the same files, the same id
  files   TEXT NOT NULL,                 -- JSON [[name, size, crc32], ...]
  created INTEGER NOT NULL
);

-- What each version of a mod really holds: read from its package's list (ACR Launcher's library), or as its sender's own runs had it
CREATE TABLE IF NOT EXISTS mod_files (
  item    TEXT NOT NULL,                 -- the catalogue's: mod-<id>, pool-<ref>
  sha256  TEXT NOT NULL,                 -- the package's
  version TEXT,
  files   TEXT NOT NULL,                 -- JSON [[name, size, crc32], ...]
  created INTEGER NOT NULL,
  PRIMARY KEY (item, sha256)
);

CREATE TABLE IF NOT EXISTS run_files (
  kind     TEXT NOT NULL,                -- event / tt / daily
  id       INTEGER NOT NULL,             -- the event's id, or the run's (tt_runs, runs)
  stage    INTEGER NOT NULL,             -- an event's stage (0 = SS1); else 0
  steam_id TEXT NOT NULL,
  part     TEXT NOT NULL,                -- stage / car
  item     TEXT,                         -- the mod it is (the catalogue's id)
  files    TEXT NOT NULL,                -- file_sets.id
  version  TEXT,                         -- the version the driver's app put in, when it did
  made     INTEGER NOT NULL DEFAULT 0,   -- built on the driver's PC: its files are like nobody else's
  over_by  TEXT,                         -- JSON: other mods in the game that change something in the same files
  created  INTEGER NOT NULL,
  PRIMARY KEY (kind, id, stage, steam_id, part)
);

-- Shared mods' files kept here when their authors want it (0115)
CREATE TABLE IF NOT EXISTS mod_uploads (
  id       TEXT PRIMARY KEY,             -- random, 32 letters: in the file's address, so one that isn't up yet is its sender's (and the admin's) alone
  steam_id TEXT NOT NULL,                -- who uploaded it
  name     TEXT NOT NULL,
  size     INTEGER NOT NULL,             -- bytes, as the browser said; the whole file's once it is here
  sha256   TEXT NOT NULL,                -- as the sender's browser read it: the app checks each download against it
  r2       TEXT,                         -- R2's id for it while its parts come in
  status   TEXT NOT NULL,                -- open (parts coming in) / done / gone (deleted: only the row is left)
  created  INTEGER NOT NULL,
  updated  INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS mod_uploads_who ON mod_uploads (steam_id, status);
CREATE TABLE IF NOT EXISTS mod_upload_parts (
  upload TEXT NOT NULL,
  part   INTEGER NOT NULL,               -- from 1
  etag   TEXT NOT NULL,
  PRIMARY KEY (upload, part)
);

-- "This is my work, take it down": from anyone, with an account or without
CREATE TABLE IF NOT EXISTS mod_claims (
  id      INTEGER PRIMARY KEY AUTOINCREMENT,
  mod_id  INTEGER,                       -- the one it is about, when they picked it
  name    TEXT NOT NULL,
  email   TEXT NOT NULL,                 -- where to answer; nobody but the admin sees it
  body    TEXT NOT NULL,
  ip      TEXT,                          -- a code made from their internet address, for a day (no flood)
  status  TEXT NOT NULL,                 -- new / done
  created INTEGER NOT NULL,
  updated INTEGER NOT NULL
);
-- The teams somebody follows on Discord (src/discordteams.js): a member's, for /results, and a channel's, for its daily post (/results-channel)
CREATE TABLE IF NOT EXISTS discord_teams (
  scope      TEXT NOT NULL,               -- user / channel
  id         TEXT NOT NULL,               -- the member's or the channel's Discord id
  guild_id   TEXT NOT NULL DEFAULT '',    -- a channel's server
  teams      TEXT NOT NULL,               -- the teams' ids, a JSON list
  posted     TEXT,                        -- a channel's: the last day done (2027-01-01)
  created_by TEXT NOT NULL DEFAULT '',    -- a channel's: who set it up (Discord id)
  updated    INTEGER NOT NULL,
  PRIMARY KEY (scope, id)
);
