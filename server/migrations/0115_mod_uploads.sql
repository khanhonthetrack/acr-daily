-- A shared mod's file kept here when its author wants it to be (the user, 26 Dec 2026: "then the hosting choice"): "ACR Daily hosts it" or
-- "I host it myself", on the /mods form. src/modhost.js, docs/mods.md. The files are in an R2 bucket (binding MODS); without one the choice isn't
-- offered and every mod is at its author's link, as before.
ALTER TABLE mods ADD COLUMN upload TEXT;       -- mod_uploads.id: hosted here; NULL: at its author's link
ALTER TABLE mod_flags ADD COLUMN note TEXT;    -- "someone else's work": whose, and where the original is

CREATE TABLE IF NOT EXISTS mod_uploads (
  id       TEXT PRIMARY KEY,             -- random, 32 letters: in the file's address, so one that isn't up yet is its sender's (and the admin's) alone
  steam_id TEXT NOT NULL,                -- who uploaded it
  name     TEXT NOT NULL,
  size     INTEGER NOT NULL,             -- bytes, as the browser said; the whole file's once it is here
  sha256   TEXT NOT NULL,                -- as the sender's browser read it: the app checks each download against it
  r2       TEXT,                         -- R2's id for it while its parts come in
  status   TEXT NOT NULL,                -- open (parts coming in) / done / gone (deleted: only the row is left)
  created  INTEGER NOT NULL,
  updated  INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS mod_uploads_who ON mod_uploads (steam_id, status);
CREATE TABLE IF NOT EXISTS mod_upload_parts (
  upload TEXT NOT NULL,
  part   INTEGER NOT NULL,               -- from 1
  etag   TEXT NOT NULL,
  PRIMARY KEY (upload, part)
);

-- "This is my work, take it down": from anyone, with an account or without
CREATE TABLE IF NOT EXISTS mod_claims (
  id      INTEGER PRIMARY KEY AUTOINCREMENT,
  mod_id  INTEGER,                       -- the one it is about, when they picked it
  name    TEXT NOT NULL,
  email   TEXT NOT NULL,                 -- where to answer; nobody but the admin sees it
  body    TEXT NOT NULL,
  ip      TEXT,                          -- a code made from their internet address, for a day (no flood)
  status  TEXT NOT NULL,                 -- new / done
  created INTEGER NOT NULL,
  updated INTEGER NOT NULL
);
