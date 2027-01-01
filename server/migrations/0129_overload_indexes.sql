-- Two indexes against "D1 DB is overloaded" (1 Jan 2027: bursts of 500s on every address during a World Rally Series session). No data
-- changes. Safe to apply twice; no deploy needed. Making them reads both tables once (a few seconds in which other questions wait): not
-- during a session.
-- The list of stages without their roads (src/leaguesapi.js routesRows, src/index.js listRoutes and contributeRoute): its columns come after
-- `points` in a row, so each look read 4.5 MB of roads, 4 ms, 20% of all the database's time.
CREATE INDEX IF NOT EXISTS routes_list ON routes (stage_id, track, length, remix, contributed_by);
-- The stages' names in every language (src/replays.js stageNames): from the index alone, without the runs' rows and their commits.
CREATE INDEX IF NOT EXISTS replay_runs_names ON replay_runs (kind, ref, track);
