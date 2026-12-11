-- Comments other drivers can read (src/comments.js; #119): a league event's stage comments were for whoever runs it
-- only. Now its driver can let everyone read one (shown on the event's page once it has closed), and the organizer
-- chooses: each driver's choice (the default), every comment open, or none. Apply:
-- npx wrangler d1 execute acr-daily --remote --file=migrations/0077_open_comments.sql
ALTER TABLE leagues ADD COLUMN comments TEXT;
ALTER TABLE comments ADD COLUMN open INTEGER NOT NULL DEFAULT 0;
