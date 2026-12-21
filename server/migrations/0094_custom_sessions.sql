-- CUSTOM events in several sessions, their results added up (#153, lockekazumaru, 18 Dec 2026: "several sessions with
-- results added up (best / average, as in WRS)"; src/customgroups.js). Each session is a custom_events row as before;
-- the sessions of one event share group_id (the first session's id; NULL: a one-off), and how a driver's starts count.
ALTER TABLE custom_events ADD COLUMN group_id INTEGER;
ALTER TABLE custom_events ADD COLUMN count_mode TEXT;      -- 'best' | 'average' | 'best2' (the World Rally Series')
ALTER TABLE custom_events ADD COLUMN dnf_ms INTEGER;       -- a stage not finished counts as this (NULL: 30 min)
CREATE INDEX IF NOT EXISTS custom_events_group ON custom_events (group_id, starts);
