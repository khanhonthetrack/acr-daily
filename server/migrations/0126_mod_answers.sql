-- What a mod's maker ticked before sending it (src/mods.js ANSWERS; the user, 31 Dec 2026: "Think about it as a conference submission system"):
-- JSON ["driven", "clear", ...]; NULL: sent before there was a list. Before the server's deploy: every read of the mods names it.
ALTER TABLE mods ADD COLUMN answers TEXT;
