-- Live championship rounds (the user, 6 Dec 2026: "championships allowing multiplayer events which also count"): a CUSTOM
-- event made as a championship's round, run live (registration, start list, one car at a time), its rally made in the
-- championship (league_id) and counted in its season (season_id, or none: a one-off of the championship).
-- (0071 is taken by the proteam branch.)
ALTER TABLE custom_events ADD COLUMN league_id TEXT;
ALTER TABLE custom_events ADD COLUMN season_id INTEGER;
CREATE INDEX IF NOT EXISTS custom_events_league ON custom_events (league_id, starts);
