-- How many play Assetto Corsa Rally on Steam, beside our own count (src/presence.js countSteam; the user, 30 Dec 2026: "some comparison or
-- ratio of people playing acr on steam"): one row every 5 minutes, from Steam's own API. The table only: the hours since 17 December were put in
-- by hand, from SteamCharts. Safe to apply twice; before the server's deploy.
CREATE TABLE IF NOT EXISTS steam_counts (
  at      INTEGER PRIMARY KEY,           -- ms, a whole 5 minutes, as online_counts' (a whole hour, as online_history's)
  players INTEGER NOT NULL
);
