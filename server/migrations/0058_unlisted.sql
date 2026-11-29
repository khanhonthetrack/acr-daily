-- A hidden rally or championship (the user, 29 Nov 2026): on no list (the leagues' and rallies' lists, the app's
-- events, a driver's page), its page and events seen by its members only, joined by its code or invite link alone.
-- Always private too (public 0). src/leaguesapi.js
ALTER TABLE leagues ADD COLUMN unlisted INTEGER NOT NULL DEFAULT 0;
