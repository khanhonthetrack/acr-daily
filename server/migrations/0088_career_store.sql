-- ROAD TO PRO's STORE (docs/career.md, the user, 17 Dec 2026): packs bought with the career's euros, and the cards in hand.
-- Needs 0083 first. Apply:
--   npx wrangler d1 execute acr-daily --remote --file migrations/0088_career_store.sql
CREATE TABLE IF NOT EXISTS career_packs (       -- the store's packs, as opened (src/careerpacks.js)
  id       INTEGER PRIMARY KEY AUTOINCREMENT,
  steam_id TEXT NOT NULL,
  pack     TEXT NOT NULL,                       -- bronze, silver, gold
  season   INTEGER NOT NULL,
  week     INTEGER NOT NULL,                    -- weeks since the first season's start
  no       INTEGER NOT NULL,                    -- the driver's pack of that week (1, 2...: two opened at once can't both be it)
  price    INTEGER NOT NULL,                    -- (NULL when the money isn't there: the purchase is undone)
  cards    TEXT NOT NULL,                       -- JSON: what was in it
  opened   INTEGER NOT NULL,
  UNIQUE (steam_id, week, no)
);
CREATE TABLE IF NOT EXISTS career_perks (       -- the cards in hand from them (src/careerperks.js)
  id       INTEGER PRIMARY KEY AUTOINCREMENT,
  steam_id TEXT NOT NULL,
  kind     TEXT NOT NULL,                       -- garage, dealer, service, truck, borrow, contract
  grade    TEXT NOT NULL,                       -- common, rare, epic
  pct      INTEGER NOT NULL DEFAULT 100,
  full     INTEGER NOT NULL,                    -- what it had at first: EUR to save, seconds (service) or times
  left     INTEGER NOT NULL,                    -- and has left
  created  INTEGER NOT NULL,
  used     INTEGER,                             -- last used
  ref      TEXT                                 -- by which bill (career_ledger.ref)
);
CREATE INDEX IF NOT EXISTS career_perks_driver ON career_perks (steam_id, left);
