-- A CUSTOM event in several sessions (#168, 21 Dec 2026): its results added up across the sessions are sent to its
-- maker's website once its last session is over (src/customevents.js customGroupHookTick). hooked_group, on the group's
-- first row (id = group_id): when that was sent (or given up). NULL: not yet.
-- Apply: npx wrangler d1 execute acr-daily --remote --file=migrations/0098_custom_group_hook.sql
ALTER TABLE custom_events ADD COLUMN hooked_group INTEGER;