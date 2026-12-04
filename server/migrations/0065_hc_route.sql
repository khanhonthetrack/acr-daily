-- REMIX's map on the website (the user, 2 Dec 2026: "ON the website i expect at least a map with live view (of course no
-- satelite)"): the server can't make the day's stage (it is made on each driver's PC by ACR Remixer), so the first app
-- that makes it sends its centre line (src/hardcore.js POST /api/hardcore/route); every PC makes the same stage.
ALTER TABLE hc_days ADD COLUMN route TEXT;        -- [[x, z], ...] in the game's metres, every ~10 m (client remix.route)
ALTER TABLE hc_days ADD COLUMN route_m REAL;      -- its length, m
ALTER TABLE hc_days ADD COLUMN route_by TEXT;     -- the Steam id of the app that sent it
