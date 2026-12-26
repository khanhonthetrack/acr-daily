-- Which files a time on a mod's stage, or in a mod's car, was driven with (the user, 26 Dec 2026: "build the fingerprints first").
-- src/modprints.js, docs/mods.md. Names, sizes and CRC-32s only, as a zip's own list has them: never a file.
CREATE TABLE IF NOT EXISTS file_sets (
  id      TEXT PRIMARY KEY,              -- the start of the SHA-256 of the list below: the same files, the same id
  files   TEXT NOT NULL,                 -- JSON [[name, size, crc32], ...]
  created INTEGER NOT NULL
);

-- What each version of a mod really holds: read from its package's list (ACR Launcher's library), or as its sender's own runs had it
CREATE TABLE IF NOT EXISTS mod_files (
  item    TEXT NOT NULL,                 -- the catalogue's: mod-<id>, pool-<ref>
  sha256  TEXT NOT NULL,                 -- the package's
  version TEXT,
  files   TEXT NOT NULL,                 -- JSON [[name, size, crc32], ...]
  created INTEGER NOT NULL,
  PRIMARY KEY (item, sha256)
);

CREATE TABLE IF NOT EXISTS run_files (
  kind     TEXT NOT NULL,                -- event / tt / daily
  id       INTEGER NOT NULL,             -- the event's id, or the run's (tt_runs, runs)
  stage    INTEGER NOT NULL,             -- an event's stage (0 = SS1); else 0
  steam_id TEXT NOT NULL,
  part     TEXT NOT NULL,                -- stage / car
  item     TEXT,                         -- the mod it is (the catalogue's id)
  files    TEXT NOT NULL,                -- file_sets.id
  version  TEXT,                         -- the version the driver's app put in, when it did
  made     INTEGER NOT NULL DEFAULT 0,   -- built on the driver's PC: its files are like nobody else's
  over_by  TEXT,                         -- JSON: other mods in the game that change something in the same files
  created  INTEGER NOT NULL,
  PRIMARY KEY (kind, id, stage, steam_id, part)
);
