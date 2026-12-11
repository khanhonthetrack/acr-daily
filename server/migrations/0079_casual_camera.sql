-- Cockpit camera lock (PR #102, Cruz75): a CASUAL lobby can be cockpit only (any | cockpit); events keep it in their
-- rules (rules.camera). Apply:
-- npx wrangler d1 execute acr-daily --remote --file=migrations/0079_casual_camera.sql
ALTER TABLE casual_lobbies ADD COLUMN camera TEXT NOT NULL DEFAULT 'any';
