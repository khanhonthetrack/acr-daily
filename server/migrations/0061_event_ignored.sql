-- A league stage the app judged "doesn't count" (not set up from ACR DAILY, not the event's rally, a leg not set up yet,
-- driving aids the event forbids, its settings changed in the game's menus): the app sends why, with what it read, so a
-- driver's "my drives don't count" can be answered from here (the user, 2 Dec 2026, after a driver's runs never reached
-- the server). Nothing in the event changes: no entry, no DNF. At most LIMITS.ignoredPerEntry rows per driver and event.
CREATE TABLE IF NOT EXISTS event_ignored (
  id          INTEGER PRIMARY KEY AUTOINCREMENT,
  event_id    INTEGER NOT NULL,
  steam_id    TEXT    NOT NULL,
  stage_no    INTEGER,                 -- 0 = SS1
  code        TEXT    NOT NULL,        -- here / leg / rally / aids / settings
  reason      TEXT,                    -- the words the driver saw (English)
  detail      TEXT,                    -- JSON: what the app read (the game's settings and aids, the save's rally)
  app_version TEXT,
  created     INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS event_ignored_entry ON event_ignored (event_id, steam_id);
