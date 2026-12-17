-- Signing in by email (17 Dec 2026, src/emaillogin.js, docs/party-mode.md).
-- emails: an address and its account. key: the address folded (Gmail's dots and +words are one mailbox). Never in players:
-- an address there could end up in an answer by mistake.
CREATE TABLE IF NOT EXISTS emails (
  key      TEXT PRIMARY KEY,
  email    TEXT NOT NULL,
  steam_id TEXT NOT NULL UNIQUE,
  created  INTEGER NOT NULL
);
-- Sign-in emails sent, a day of them (the limits count them). Only hashes: id of the asking page's ticket, the code, the link.
CREATE TABLE IF NOT EXISTS email_logins (
  id      TEXT PRIMARY KEY,
  key     TEXT NOT NULL,
  email   TEXT NOT NULL,
  code    TEXT NOT NULL,
  link    TEXT NOT NULL UNIQUE,
  ip      TEXT NOT NULL,
  next    TEXT,
  tries   INTEGER NOT NULL DEFAULT 0,
  used    INTEGER,
  created INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS email_logins_key ON email_logins (key, created);
CREATE INDEX IF NOT EXISTS email_logins_ip ON email_logins (ip, created);
