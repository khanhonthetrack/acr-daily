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
  updated INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS setups_car ON setups (car, public, votes);
CREATE INDEX IF NOT EXISTS setups_driver ON setups (steam_id, created);
CREATE TABLE IF NOT EXISTS setup_votes (
  code TEXT NOT NULL,
  steam_id TEXT NOT NULL,
  created INTEGER NOT NULL,
  PRIMARY KEY (code, steam_id)
);
