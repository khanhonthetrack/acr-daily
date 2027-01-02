-- Two indexes against rows read for nothing (D1 is paid by the row read). No data changes. Safe to apply twice, and before or after the deploy.
-- The events still open (src/leaguesapi.js, /api/me/events): without the ones long closed.
CREATE INDEX IF NOT EXISTS league_events_closes ON league_events (closes);
-- The co-driver lobbies open or under way (src/copilot.js tidy): three looks at every lobby there ever was, each time.
CREATE INDEX IF NOT EXISTS copilot_lobbies_state ON copilot_lobbies (state);
