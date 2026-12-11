-- Webhooks for community websites (src/sitehooks.js; #119): a championship's owner, or a rally's maker, gives their
-- site's address, and each event's results (and its season's standings) are POSTed there as JSON once it has closed,
-- signed with a key of their own. Apply:
-- npx wrangler d1 execute acr-daily --remote --file=migrations/0076_site_hooks.sql
ALTER TABLE leagues ADD COLUMN site_hook TEXT;
ALTER TABLE leagues ADD COLUMN site_hook_key TEXT;
ALTER TABLE league_events ADD COLUMN hooked_results INTEGER;
