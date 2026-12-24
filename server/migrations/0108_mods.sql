-- Mods the drivers add themselves (the user, 24 Dec 2026: "Set up a way for people to add their own mods so that it can be
-- integrated in game and for others ... Users have to provide links for mods, we dont host"): src/mods.js, docs/mods.md.
-- The drivers' mods (src/mods.js, /mods, the app's DOWNLOADS; migration 0108): stages and cars.
-- Never the file: its author's link, and the size and SHA-256 of the file the admin approved, which the app checks
CREATE TABLE IF NOT EXISTS mods (
  id          INTEGER PRIMARY KEY AUTOINCREMENT,   -- (the catalogue's item: mod-<id>)
  steam_id    TEXT NOT NULL,             -- who sent it (signed in with Steam)
  kind        TEXT NOT NULL,             -- track / car (src/mods.js KINDS)
  title       TEXT NOT NULL,
  author      TEXT NOT NULL,             -- who made it, as the sender gives it
  version     TEXT NOT NULL,             -- the author's own
  build       TEXT,                      -- the game's build it is made for (Steam's build id); NULL: any
  location    TEXT,                      -- a stage's place, as events list it ('Estonia')
  surface     TEXT,                      -- a stage's: Tarmac / Gravel / Snow / Mixed
  description TEXT,
  link        TEXT,                      -- where the file is (https): its author's page, or the file itself
  file_name   TEXT,
  file_size   INTEGER,                   -- bytes
  sha256      TEXT,                      -- of the whole file, taken in the sender's browser (never uploaded)
  stages      TEXT,                      -- JSON [{stageId, name}]: the game's ids of a stage mod's stages
  car         TEXT,                      -- JSON {id, telemetry, cls}: a car's id in the game's list, its name in the telemetry (both from its sender's run)
  earth       TEXT,                      -- JSON {stage id: [lat, lon, rotDeg, scale]}: where its stages are, as its sender put them on the map (src/modmap.js)
  events      INTEGER NOT NULL DEFAULT 0,   -- a car in the pool (from its publishing on, unless the admin takes it out)
  status      TEXT NOT NULL,             -- testing / pending / published / rejected / hidden / removed (src/mods.js STATUSES)
  note        TEXT,                      -- for the sender: why it was turned down or taken off
  next        TEXT,                      -- a new version waiting for the admin: JSON of the fields above (this one stays up)
  next_ready  INTEGER NOT NULL DEFAULT 0,   -- its sender has done the runs with it: the admin's turn
  clicks      INTEGER NOT NULL DEFAULT 0,
  votes       INTEGER NOT NULL DEFAULT 0,   -- kept with mod_votes
  stars_sum   INTEGER NOT NULL DEFAULT 0,
  flags       INTEGER NOT NULL DEFAULT 0,   -- reports since the admin last looked (mod_flags)
  shot_v      TEXT,                      -- the preview's version (its address changes with it)
  created     INTEGER NOT NULL,
  updated     INTEGER NOT NULL,
  published   INTEGER                    -- first shown
);
CREATE INDEX IF NOT EXISTS mods_status ON mods (status, kind);
CREATE INDEX IF NOT EXISTS mods_driver ON mods (steam_id, created);
CREATE INDEX IF NOT EXISTS mods_created ON mods (created);

-- A mod's preview, squeezed by the browser; waiting 1: the one of its new version, until the admin has looked
CREATE TABLE IF NOT EXISTS mod_shots (
  mod_id  INTEGER NOT NULL,
  waiting INTEGER NOT NULL DEFAULT 0,
  type    TEXT NOT NULL,                 -- image/jpeg / image/png / image/webp
  data    BLOB NOT NULL,
  created INTEGER NOT NULL,
  PRIMARY KEY (mod_id, waiting)
);

-- One rating a driver a mod: 1 to 5 stars, and a few words if they like (a second one changes the first)
CREATE TABLE IF NOT EXISTS mod_votes (
  mod_id   INTEGER NOT NULL,
  steam_id TEXT NOT NULL,
  stars    INTEGER NOT NULL,
  body     TEXT,
  created  INTEGER NOT NULL,
  PRIMARY KEY (mod_id, steam_id)
);

-- "Report": one a driver a mod, until the admin has looked (then cleared)
CREATE TABLE IF NOT EXISTS mod_flags (
  mod_id   INTEGER NOT NULL,
  steam_id TEXT NOT NULL,
  reason   TEXT NOT NULL,                -- link / changed / broken / stolen (src/mods.js REASONS)
  created  INTEGER NOT NULL,
  PRIMARY KEY (mod_id, steam_id)
);

-- The clean runs its sender has done with a mod's file (the user, 24 Dec 2026: "The stages have to be run at least once by
-- the submitter. If you submit 24 then drive 24"): every stage of a stage mod, a car once. All in: the admin's turn; once
-- it is up they are its stages' routes (src/mods.js)
CREATE TABLE IF NOT EXISTS mod_runs (
  mod_id   INTEGER NOT NULL,
  sha256   TEXT NOT NULL,                -- the file they were driven with: another file, all of them again
  stage    TEXT NOT NULL,                -- the stage's id as the game itself has it (its save); a car's: '' (whatever stage)
  track    TEXT NOT NULL,                -- the stage's name in the telemetry
  car      TEXT NOT NULL,                -- the car's name in the telemetry
  car_id   TEXT,                         -- its id in the game's list, from the save
  points   TEXT,                         -- JSON [[x, z], ...]: the stage's route; a car's run: none
  line     TEXT,                         -- the same with few points, for the page's cards (src/modmap.js thinLine)
  length   REAL NOT NULL,                -- m
  clock_ms INTEGER NOT NULL,
  created  INTEGER NOT NULL,
  PRIMARY KEY (mod_id, sha256, stage)
);

-- (a mod's stages looked up by their id: src/mods.js loadMods)
CREATE INDEX IF NOT EXISTS routes_stage ON routes (stage_id);
