-- A season's rating limits (src/classlock.js; issue #137): the daily rating a driver needs as they start their first round of it, NULL = no limit.
-- And what its staff decided for one driver: let in whatever their rating, or put in another class. Before the server's deploy: every read of a
-- season names the two columns.
ALTER TABLE league_seasons ADD COLUMN rating_min INTEGER;
ALTER TABLE league_seasons ADD COLUMN rating_max INTEGER;
CREATE TABLE IF NOT EXISTS league_season_drivers (
  season_id INTEGER NOT NULL,
  steam_id  TEXT NOT NULL,
  allow     INTEGER NOT NULL DEFAULT 0,   -- 1: may enter outside the season's rating limits
  cls       TEXT,                         -- their class in a season with the class lock, NULL: that of their first round
  by        TEXT NOT NULL,
  updated   INTEGER NOT NULL,
  PRIMARY KEY (season_id, steam_id)
);
