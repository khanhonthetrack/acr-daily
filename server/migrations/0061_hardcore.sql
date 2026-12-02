-- WIDOWMAKER (src/hardcore.js; the user, 2 Dec 2026: "a community hardcore daily ... every day a new stage is picked by
-- remixer, random"): a third daily on a stage nobody has seen, made on each driver's PC by ACR Remixer from their own
-- game files. Hardcore Mode on, assists off, no respawns, one go a day.
--
-- hc_days: the day's stage as the remixer makes it (level, seed and length, with the remixer's version: the same three
-- make the same stage only with the same version), its car and conditions.
CREATE TABLE IF NOT EXISTS hc_days (
  date     TEXT PRIMARY KEY,
  level    TEXT    NOT NULL,             -- the game level it is cut from ('WalesS4HafrenSouth')
  seed     INTEGER NOT NULL,             -- 6 digits: the game's telemetry keeps 32 characters of a stage's name
  length   INTEGER NOT NULL,             -- the length asked for, m (the stage is the closest the road allows)
  car      TEXT    NOT NULL,
  weather  TEXT,
  time     TEXT,
  remixer  TEXT    NOT NULL,             -- ACR Remixer's version the stage is made with ('0.4.3')
  created  INTEGER NOT NULL
);
-- A driver's go on a day: written as their app starts making the stage (from then on it is theirs to see: their one go),
-- 'released' when the stage couldn't be made on their PC (a few times a day: they may start again), then 'finished' or
-- 'dnf' (no result HC.driveMs after the start is a DNF).
CREATE TABLE IF NOT EXISTS hc_runs (
  id          INTEGER PRIMARY KEY AUTOINCREMENT,
  date        TEXT    NOT NULL,
  steam_id    TEXT    NOT NULL,
  state       TEXT    NOT NULL,           -- started | released | finished | dnf
  reason      TEXT,
  clock_ms    INTEGER,
  resets      INTEGER NOT NULL DEFAULT 0,
  total_ms    INTEGER,
  releases    INTEGER NOT NULL DEFAULT 0,
  app_version TEXT,
  started     INTEGER NOT NULL,
  ended       INTEGER,
  created     INTEGER NOT NULL
);
CREATE UNIQUE INDEX IF NOT EXISTS hc_runs_one ON hc_runs (date, steam_id);
CREATE INDEX IF NOT EXISTS hc_runs_board ON hc_runs (date, state, total_ms);
