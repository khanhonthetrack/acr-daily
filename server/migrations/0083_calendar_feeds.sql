-- MY CALENDAR (src/calendar.js): each driver's private calendar feed, /cal/<token>.ics, that Google Calendar, Outlook,
-- Apple Calendar... subscribe to. Made on the first look at the profile's calendar; a new token (the profile's NEW LINK)
-- stops the old address. (0083: 0082 is the road-to-pro branch's.)
CREATE TABLE IF NOT EXISTS calendar_feeds (
  steam_id TEXT PRIMARY KEY,
  token    TEXT NOT NULL UNIQUE,        -- 32 characters, base64url: the feed's address, its only key
  created  INTEGER NOT NULL             -- ms: when this token was made
);
