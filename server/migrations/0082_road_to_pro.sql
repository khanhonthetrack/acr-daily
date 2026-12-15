-- ROAD TO PRO (docs/career.md, the user, 14 and 15 Dec 2026): a championship's groups, each driver's rival of the season,
-- the goals their sponsor set for each rally, the press (multiple-choice interviews, their answers public quotes), the
-- house's lot stories. Needs 0075 first (its rep, crew, insured and contract_id columns are no longer used). Apply:
--   npx wrangler d1 execute acr-daily --remote --file migrations/0082_road_to_pro.sql
ALTER TABLE career_drivers ADD COLUMN grp INTEGER;                       -- the group in its championship (1 = A); NULL: dealt next
ALTER TABLE career_drivers ADD COLUMN rival TEXT;                       -- a steam_id: the season's rival
ALTER TABLE career_drivers ADD COLUMN rival_season INTEGER;
ALTER TABLE career_seasons ADD COLUMN grp INTEGER;
ALTER TABLE career_auctions ADD COLUMN note TEXT;                       -- a house lot's story (careerdata.js HOUSE_STORIES)

CREATE TABLE IF NOT EXISTS career_goals (       -- a rally's goals for a driver, as first seen (src/careersponsor.js)
  event_id INTEGER NOT NULL,
  steam_id TEXT NOT NULL,
  expected INTEGER NOT NULL,                    -- the place their pace says
  field    INTEGER NOT NULL,                    -- in a field of this many
  rival    TEXT,                                -- a steam_id
  created  INTEGER NOT NULL,
  PRIMARY KEY (event_id, steam_id)
);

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
