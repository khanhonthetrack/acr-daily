-- How many are online, kept for the admin page's Online tab (src/presence.js countOnline; the user, 30 Dec 2026: "build the online count
-- chart"): every 5 minutes one row, the apps open and the drivers on a stage. Safe to apply twice; before the server's deploy.
CREATE TABLE IF NOT EXISTS online_counts (
  at      INTEGER PRIMARY KEY,           -- ms, a whole 5 minutes
  apps    INTEGER NOT NULL,              -- the apps open (heard from in the 5 minutes before)
  driving INTEGER NOT NULL               -- the drivers on a stage of a daily, a time trial or an event
);
