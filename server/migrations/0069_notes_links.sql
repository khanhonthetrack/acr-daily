-- A driver alone, with a co-driver on a phone (4 Dec 2026): the private notes link (/n/<token>, src/casual.js notesFor)
-- of a CODRIVER daily lobby (its driver's QR) and of a CUSTOM crew event's driver (their sign-up's QR). A daily lobby's
-- driver may start alone: its run's codriver is '' then (copilot_runs.codriver stays NOT NULL).
ALTER TABLE copilot_lobbies ADD COLUMN notes_token TEXT;
CREATE UNIQUE INDEX IF NOT EXISTS copilot_lobbies_notes ON copilot_lobbies (notes_token);
ALTER TABLE live_signups ADD COLUMN notes_token TEXT;
CREATE UNIQUE INDEX IF NOT EXISTS live_signups_notes ON live_signups (notes_token);
