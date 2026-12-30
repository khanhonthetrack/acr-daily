-- How many were online before the counts began (online_counts, 0123): one row an hour, for COMMUNITY's Stats and the admin's Online tab (the
-- user, 30 Dec 2026: "include the history, all prior dates"). The table only: the numbers were worked out once, by hand, from our own results
-- and Cloudflare's figures. Safe to apply twice; before the server's deploy.
CREATE TABLE IF NOT EXISTS online_history (
  at      INTEGER PRIMARY KEY,           -- ms, a whole hour
  apps    INTEGER,                       -- the apps open, from Cloudflare's samples of their calls (about 20 % off); NULL: not known
  driving INTEGER NOT NULL               -- the most drivers on a stage at once, from the results sent
);
