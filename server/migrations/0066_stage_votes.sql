-- Stage scores (src/stagevotes.js): 1 to 10 for a stage a driver has driven, given in the post-race interview (the
-- app's questionnaire.py) or changed on /remixer. One score a driver per stage, whichever run it came after.
CREATE TABLE IF NOT EXISTS stage_votes (
  stage    TEXT NOT NULL,              -- 'remix:<level>:<seed>:<length>' | the game's stage id | 'track:<track>'
  steam_id TEXT NOT NULL,
  score    INTEGER NOT NULL,           -- 1..10
  target   TEXT NOT NULL,              -- the run it was given after: '2026-12-03/1', 'tt:...', 'event:12/0', 'hc:2026-12-03'
  created  INTEGER NOT NULL,
  updated  INTEGER NOT NULL,
  shown_at INTEGER NOT NULL DEFAULT 0, -- on /remixer from then: an event's once its championship / cup / rally is over (its
                                       -- stages may be hidden, a cup's next round the same stages), REMIX's day once over
  PRIMARY KEY (stage, steam_id)
);
CREATE INDEX IF NOT EXISTS stage_votes_steam ON stage_votes (steam_id);
-- what a scored stage is, for its page: written with its first score
CREATE TABLE IF NOT EXISTS voted_stages (
  stage    TEXT PRIMARY KEY,
  track    TEXT NOT NULL,              -- ACR DAILY's name for it ('Sweden Vargasen · remix 418302 · 4.5 km')
  rally    TEXT,
  level    TEXT,                       -- a remixed stage's: the level it is cut from, its seed and length asked
  seed     INTEGER,
  length   INTEGER,
  first_on TEXT,
  created  INTEGER NOT NULL
);
