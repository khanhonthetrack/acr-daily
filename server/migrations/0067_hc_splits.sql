-- REMIX split times (the user, 4 Dec 2026: "Bug in remix event. I didnt see any splits correctly. It was just 'You'."):
-- the stage clock where each finished run passed the day's split points (src/hardcore.js submit), so the app's live
-- standings at a split have the field to compare with, as the time trial's and COPILOT's do.
ALTER TABLE hc_runs ADD COLUMN splits TEXT;       -- JSON [ms|null, ...], one per deps.splits fraction; finished runs only
