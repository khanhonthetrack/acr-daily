-- Mods the drivers add themselves (the user, 24 Dec 2026: "Set up a way for people to add their own mods so that it can be
-- integrated in game and for others ... Users have to provide links for mods, we dont host"): src/mods.js, docs/mods.md.
-- The drivers' mods (src/mods.js, /mods, the app's DOWNLOADS; migration 0108): stages, cars and anything else for the game.
-- Never the file: its author's link, and the size and SHA-256 of the file the admin approved, which the app checks
CREATE TABLE IF NOT EXISTS mods (
  id          INTEGER PRIMARY KEY AUTOINCREMENT,   -- (the catalogue's item: mod-<id>)
  steam_id    TEXT NOT NULL,             -- who sent it (signed in with Steam)
  kind        TEXT NOT NULL,             -- track / car / other (src/mods.js KINDS)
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
  car         TEXT,                      -- JSON {id, telemetry, cls}: a car's id in the game's list, its name in the telemetry
  events      INTEGER NOT NULL DEFAULT 0,   -- a car the admin has cleared for events (a stage: once it has a route)
  status      TEXT NOT NULL,             -- pending / published / rejected / hidden / removed (src/mods.js STATUSES)
  note        TEXT,                      -- for the sender: why it was turned down or taken off
  next        TEXT,                      -- a new version waiting for the admin: JSON of the fields above (this one stays up)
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

-- (a mod's stages looked up by their id: src/mods.js loadMods)
CREATE INDEX IF NOT EXISTS routes_stage ON routes (stage_id);
