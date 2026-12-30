-- Semetín (Albert Palahí) is ACR Launcher's to install (the user, 30 Dec 2026: "Semetin from acr launcher has priority. So, we should remove
-- our semetin and put theirs"): its library's Barum Rally Zlín, v0.9, in the pool (src/poolmods.js), read every hour like the others. Its two
-- stages have the names our card had. Until SEMETIN_FROM (src/community.js, 7 January 2027, 07:00 UTC) our own entry is there and this one is
-- left out; from then on it is the other way round, and the first cron run brings its roads (0117) and our entry's stars
-- (src/routesnext.js). Apply just before or after the server's deploy, before that moment. Safe to apply twice.
INSERT INTO pool_mods (ref, source, kind, title, author, author_url, version, sha256, location, surface, paks, stages, car, image, about, status, looked, created, updated) VALUES
  ('barum-rally-zlin', 'acrlauncher', 'track', 'Barum Rally Zlín', 'Albert Palahí', 'https://www.patreon.com/AlbertPalahi', '0.9',
   'de20db3e18eb2a9d5d191b794f8b08714265cf821a5377cf9e6a5565ca4bf828', 'Barum Rally Zlín', 'Tarmac', '["semetin_30_P","tramosmenu_41_P"]',
   '[{"stageId":"SemetinFull","name":"Semetín"},{"stageId":"SemetinBack","name":"Semetín (zpět)"}]',
   NULL, 'https://raw.githubusercontent.com/VictorLab75/AssettoCorsaRally-Launcher/main/catalog/images/barum-rally-zlin-aaa54dfd.jpg',
   'One of the most iconic tarmac stages from the Barum Rally and a long-time favorite in Richard Burns Rally (RBR), rebuilt for Assetto Corsa Rally.', 'listed',
   'de20db3e18eb2a9d5d191b794f8b08714265cf821a5377cf9e6a5565ca4bf828', 1798632000000, 1798632000000)
  ON CONFLICT (ref) DO NOTHING;
