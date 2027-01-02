-- The teams somebody follows on Discord (src/discordteams.js): a member's, for /results, and a channel's, for its daily post (/results-channel).
-- The bot makes the table itself as it registers the two commands; safe to apply twice, before or after the deploy.
CREATE TABLE IF NOT EXISTS discord_teams (
  scope      TEXT NOT NULL,               -- user / channel
  id         TEXT NOT NULL,               -- the member's or the channel's Discord id
  guild_id   TEXT NOT NULL DEFAULT '',    -- a channel's server
  teams      TEXT NOT NULL,               -- the teams' ids, a JSON list
  posted     TEXT,                        -- a channel's: the last day done (2027-01-01)
  created_by TEXT NOT NULL DEFAULT '',    -- a channel's: who set it up (Discord id)
  updated    INTEGER NOT NULL,
  PRIMARY KEY (scope, id)
);
