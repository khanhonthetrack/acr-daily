-- Tossa de Mar - Sant Feliu (Albert Palahí) is ACR Launcher's to install from now on (the user, 28 Dec 2026: "move this to ACR Launcher as
-- it's available there already"; "if there is content update in acr launcher, it should be reflected here as well"). Its library has the very
-- file our catalogue had (the same SHA-256), so it is one of the library's in the pool (src/poolmods.js), read every hour like the others: a
-- new version, a changed road or a new stage of it come in by themselves. The stages' names are the ones our card had; their roads are in
-- `routes` already, driven. Apply just before the server's deploy: until then the old catalogue keeps its own entry and leaves this one out.
-- Safe to apply twice.
INSERT INTO pool_mods (ref, source, kind, title, author, author_url, version, sha256, location, surface, paks, stages, car, image, about, status, looked, created, updated) VALUES
  ('tossa-sant-feliu', 'acrlauncher', 'track', 'Tossa de Mar / Sant Feliu', 'Albert Palahí', 'https://www.patreon.com/AlbertPalahi', '0.9.8',
   '246ab4069dd887e8d872180f067a775d08114f5c9eff1061c0817d32066d4ea1', 'Costa Brava', 'Tarmac', '["tossasantfeliu_P"]',
   '[{"stageId":"WrcgTossaFull","name":"Tossa - Sant Feliu (Les 365 Corbes)"},{"stageId":"WrcgTossaRFull","name":"Sant Feliu - Tossa (Invers)"},{"stageId":"WrcgTossaNord","name":"Rosamar - Sant Feliu (Tram Nord)"},{"stageId":"WrcgTossaPenya","name":"Sant Feliu - Rosamar (Penya-segats)"},{"stageId":"WrcgTossaSud","name":"Rosamar - Tossa (Tram Sud)"},{"stageId":"WrcgTossaPujada","name":"Tossa - Rosamar (Pujada de Tossa)"}]',
   NULL, 'https://raw.githubusercontent.com/VictorLab75/AssettoCorsaRally-Launcher/main/catalog/images/tossa-sant-feliu-plate.jpg',
   'Tarmac road on the Costa Brava in Spain: 6 variants, from 7.7 to 19.9 km.', 'listed',
   '246ab4069dd887e8d872180f067a775d08114f5c9eff1061c0817d32066d4ea1', 1798243200000, 1798243200000)
  ON CONFLICT (ref) DO NOTHING;
-- its stars, and which files the times on it were driven with, go with it
INSERT OR IGNORE INTO item_votes (item, steam_id, stars, created) SELECT 'pool-tossa-sant-feliu', steam_id, stars, created FROM item_votes WHERE item = 'palahi-tossa-full';
DELETE FROM item_votes WHERE item = 'palahi-tossa-full';
INSERT INTO item_stars (item, votes, stars_sum) SELECT 'pool-tossa-sant-feliu', COUNT(*), SUM(stars) FROM item_votes WHERE item = 'pool-tossa-sant-feliu' HAVING COUNT(*) > 0
  ON CONFLICT (item) DO UPDATE SET votes = excluded.votes, stars_sum = excluded.stars_sum;
DELETE FROM item_stars WHERE item = 'palahi-tossa-full';
UPDATE run_files SET item = 'pool-tossa-sant-feliu' WHERE item = 'palahi-tossa-full';
