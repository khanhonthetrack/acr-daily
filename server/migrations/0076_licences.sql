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
