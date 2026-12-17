-- Signing in the PC with a phone (src/qrlogin.js): a code the phone said yes to. h: sha256 (hex) of the secret only the
-- PC knows; token: the PC's new session, until the PC has picked it up (then NULL). Kept 15 minutes, so a code is
-- approved once only.
CREATE TABLE IF NOT EXISTS qr_logins (
  h        TEXT PRIMARY KEY,
  steam_id TEXT NOT NULL,
  token    TEXT,
  created  INTEGER NOT NULL
);
