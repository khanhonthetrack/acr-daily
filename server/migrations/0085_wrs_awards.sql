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
