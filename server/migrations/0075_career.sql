-- CAREER (src/career.js, src/careerdata.js, docs/career.md): seasons of five rallies in ten championships (five tiers,
-- Modern and Historic), each an official league of ACR Daily's; a driver's money (euros, never credits), cars (the
-- dealer's numbered production runs, the auction house), contracts, results and news.
ALTER TABLE leagues ADD COLUMN career TEXT;     -- a career championship's key ('rookie-m'): ACR Daily's, unlisted
CREATE UNIQUE INDEX IF NOT EXISTS leagues_career ON leagues (career) WHERE career IS NOT NULL;

CREATE TABLE IF NOT EXISTS career_drivers (
  steam_id TEXT PRIMARY KEY,
  champ    TEXT NOT NULL,                 -- the championship raced ('rookie-m')
  rep      INTEGER NOT NULL DEFAULT 0,    -- reputation
  car_id   INTEGER,                       -- career_cars.id: the car raced
  crew     TEXT NOT NULL DEFAULT 'privateer',
  insured  INTEGER NOT NULL DEFAULT 0,
  promo    TEXT,                          -- JSON {to, until (a season's index)}: a promotion waiting for its licence
  started  INTEGER NOT NULL,
  updated  INTEGER NOT NULL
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
  settled  INTEGER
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
  kind     TEXT NOT NULL,                 -- round (a championship's), sanctioned (a community event's), side (an off
                                          -- week's: src/careersides.js)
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
