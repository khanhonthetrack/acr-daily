-- A Steam account with an email address too (17 Dec 2026, src/emaillogin.js /auth/email/add): the Steam account a code was asked
-- for, to be added to. NULL: a sign-in. The one kind's code is no good for the other.
ALTER TABLE email_logins ADD COLUMN adds TEXT;
