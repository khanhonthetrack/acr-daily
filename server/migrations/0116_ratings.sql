-- Stars, 1 to 5, on every stage, car and setup (src/ratings.js, src/setups.js). Run once, before the deploy that has them.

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

-- Setups had a vote (I like it) until now: each counts as five stars, its driver can change it
ALTER TABLE setup_votes ADD COLUMN stars INTEGER NOT NULL DEFAULT 5;
ALTER TABLE setups ADD COLUMN stars_sum INTEGER NOT NULL DEFAULT 0;
UPDATE setups SET stars_sum = 5 * votes;
