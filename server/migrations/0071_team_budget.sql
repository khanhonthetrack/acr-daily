-- A season's team budget (src/teambudget.js, 4 Dec 2026): every team starts the season with the same credits; entries
-- and service park repairs are paid from them, the staff's grants and fines too.
ALTER TABLE league_seasons ADD COLUMN budget TEXT;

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
