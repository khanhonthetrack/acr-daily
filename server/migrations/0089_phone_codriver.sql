-- A co-driver on a phone (17 Dec 2026, docs/party-mode.md): whoever scans the driver's QR and signs in on the notes page
-- (/n/<token>) sits in as their co-driver, with no game: named on the board, no voice link. 1: that seat is a phone's.
ALTER TABLE copilot_lobbies ADD COLUMN guest_phone INTEGER NOT NULL DEFAULT 0;
ALTER TABLE casual_members ADD COLUMN phone INTEGER NOT NULL DEFAULT 0;
ALTER TABLE live_signups ADD COLUMN phone INTEGER NOT NULL DEFAULT 0;
