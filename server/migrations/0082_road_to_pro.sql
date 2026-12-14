-- ROAD TO PRO (docs/career.md, the user, 14 Dec 2026): a championship's groups, the driver's image (interviews), the
-- sponsor market's pitches, the press (multiple-choice interviews, their answers public quotes), the house's lot
-- stories. Needs 0075 first. Apply:
--   npx wrangler d1 execute acr-daily --remote --file migrations/0082_road_to_pro.sql
ALTER TABLE career_drivers ADD COLUMN grp INTEGER;                       -- the group in its championship (1 = A); NULL: dealt next
ALTER TABLE career_drivers ADD COLUMN showman INTEGER NOT NULL DEFAULT 50;
ALTER TABLE career_drivers ADD COLUMN professional INTEGER NOT NULL DEFAULT 50;
ALTER TABLE career_drivers ADD COLUMN fans INTEGER NOT NULL DEFAULT 50;
ALTER TABLE career_drivers ADD COLUMN rival TEXT;                       -- a steam_id called out (or who called them out) this season
ALTER TABLE career_drivers ADD COLUMN rival_season INTEGER;
ALTER TABLE career_seasons ADD COLUMN grp INTEGER;
ALTER TABLE career_auctions ADD COLUMN note TEXT;                       -- a house lot's story (careerdata.js HOUSE_STORIES)

CREATE TABLE IF NOT EXISTS career_pitches (     -- the sponsor market (src/careermarket.js)
  season   INTEGER NOT NULL,                    -- the contracts' season
  win      INTEGER NOT NULL,                    -- 0: pre-season (the off-season week), 1: mid-season (week 6)
  steam_id TEXT NOT NULL,
  brand    TEXT NOT NULL,                       -- careerdata.js SPONSORS key
  pref     INTEGER NOT NULL,                    -- 1 first
  created  INTEGER NOT NULL,
  PRIMARY KEY (season, win, steam_id, brand)
);
CREATE INDEX IF NOT EXISTS career_pitches_brand ON career_pitches (season, win, brand);

CREATE TABLE IF NOT EXISTS career_press (       -- interviews (src/careerpress.js)
  id        INTEGER PRIMARY KEY AUTOINCREMENT,
  steam_id  TEXT NOT NULL,
  ref       TEXT NOT NULL,                      -- 'round:<event id>', 'media:<season>'
  kind      TEXT NOT NULL,                      -- round, media
  season    INTEGER NOT NULL,
  title     TEXT NOT NULL,                      -- 'After Rally 2 · Sweden', 'Media day · Spring 2027'
  questions TEXT NOT NULL,                      -- JSON [{id, ctx}]: careerpress.js QUESTIONS, and what they speak of (a rival, a rally)
  answers   TEXT,                               -- JSON [answer index, -1: no comment]
  opened    INTEGER NOT NULL,
  closes    INTEGER NOT NULL,
  done      INTEGER,                            -- answered (or "no comment" at the close)
  UNIQUE (steam_id, ref)
);
CREATE INDEX IF NOT EXISTS career_press_open ON career_press (done, closes);
CREATE INDEX IF NOT EXISTS career_press_driver ON career_press (steam_id, opened);
