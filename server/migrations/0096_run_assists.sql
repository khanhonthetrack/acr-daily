-- What a run was driven with (src/assists.js): ABS, traction control and the cockpit camera, as the app's game mod read
-- them while the stage clock ran. Three characters, ABS / TC / cockpit: '1' used (cockpit: the whole way in the
-- cockpit), '0' not, '-' not known; NULL: sent by an app from before (0.2.25). Shown as icons on a daily's and a time
-- trial stage's results once they are over (the user, 20 Dec 2026).
-- Apply: npx wrangler d1 execute acr-daily --remote --file=migrations/0096_run_assists.sql
ALTER TABLE runs ADD COLUMN assists TEXT;
ALTER TABLE tt_runs ADD COLUMN assists TEXT;
