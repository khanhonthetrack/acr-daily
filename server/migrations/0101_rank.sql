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
