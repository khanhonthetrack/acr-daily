-- Cockpit camera lock option for Casual lobbies (any | cockpit)
ALTER TABLE casual_lobbies ADD COLUMN camera TEXT NOT NULL DEFAULT 'any';
