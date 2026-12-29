-- The app's files as the mod reads them (ingame-ghosts.txt, ingame-hud.txt, ingame-app.txt), never waited for by the game.
--
-- Read on the game's own thread, as they were until 0.2.34, a read that Windows holds up holds the game up: 3 s in the
-- middle of a stage (issue #201, 27 and 28 Dec 2026; 140 shorter ones in 25 minutes on that PC). So acrnative.dll has a
-- thread for each that reads it into memory, and the game takes the last copy: a file held up only makes what's drawn from
-- it late. Without that DLL (not there, or an older one kept by a game that was running): read here, as before.
--
--   local f = M.open(path, name, every, look)    every: ms between two reads; look: without the DLL, a file that isn't
--                                                there is looked for each `look` frames
--   f:head(t)   the first bytes (128 at most) of what the app wrote, when it is new since the last look; else nil
--   f:all(rest) all of what head() was the start of; rest: called as it goes, may wait for the next frame (appui.lua)
--   f:text(t)   both: all of it when it's new, else nil
local M = {}
local HERE = (debug.getinfo(1, "S").source or ""):match("^@(.*[/\\])")
local HEAD = 128                                         -- (one "text" of the DLL's: 16 integers of 8 bytes)
local PACK = "<" .. ("i8"):rep(16)
local REOPEN_S = 10                                      -- (as acrnative.c's REOPEN_MS)
local TOLD_MS = 20                                       -- (a read this long is told in UE4SS.log, as main.lua's SLOW.MS)

local function native()
    local N = rawget(_G, "ACRDAILY_NATIVE")              -- (stopsave.lua's and freecam.lua's too: one for all)
    if not N then
        local ok, f = pcall(function() return HERE and package.loadlib(HERE .. "acrnative.dll", "acr_native") end)
        N = ok and f or nil
        if N then _G.ACRDAILY_NATIVE = N end
    end
    return N
end

-- ---------------------------------------------------------------------- read by the DLL's thread
local Kept = {}
Kept.__index = Kept

function Kept:head(t)
    local n, number = self.N("take", self.id)
    local ms = self.N("held", self.id) or 0
    local slow = rawget(_G, "SLOW")
    if ms >= TOLD_MS and slow and slow.say then
        slow.say("slow file %d ms: %s, the game didn't wait for it%s", ms, self.name, slow.moving and ", driving" or "")
    end
    if not n or number == self.number then return nil end
    self.number, self.n = number, n
    if n == 0 then return "" end
    return string.pack(PACK, self.N("text", self.id, 0)):sub(1, n)
end

function Kept:all(rest)
    local N, id, out = self.N, self.id, {}
    for at = 0, (self.n or 0) - 1, HEAD do
        out[#out + 1] = string.pack(PACK, N("text", id, at))
        if rest then rest() end                          -- (over several frames: the copy stays until the next head())
    end
    return table.concat(out):sub(1, self.n or 0)
end

-- ---------------------------------------------------------------------- read here, on the game's thread
-- Kept open for good: opening a file that was just changed costs the game several ms each time (Windows' virus check).
-- Opened again after REOPEN_S with nothing new (an older app made it anew each time), never while your car moves.
local Plain = {}
Plain.__index = Plain

function Plain:head(t)
    self.looks = self.looks + 1
    if not self.f then
        if (self.looks - 1) % self.look ~= 0 then return nil end
        self.f = io.open(self.path, "rb")
        if not self.f then return nil end
        self.since = t
    end
    local text = self.f:seek("set", 0) and self.f:read("a")
    local slow = rawget(_G, "SLOW")
    if not text or (text == self.last and t - self.since > REOPEN_S and not (slow and slow.moving)) then
        self.f:close()
        self.f = nil
        return nil
    end
    if text == self.last then return nil end
    self.last, self.since = text, t
    return text:sub(1, HEAD)
end

function Plain:all() return self.last or "" end

local function text(self, t)
    return self:head(t) and self:all()
end
Kept.text, Plain.text = text, text

function M.open(path, name, every, look)
    local N = native()
    local id = N and N("file", path, every)              -- (nil: an older DLL that doesn't know it, or no thread)
    M.beside = id ~= nil
    if id then return setmetatable({N = N, id = id, name = name}, Kept) end
    return setmetatable({path = path, look = look or 1, looks = 0, since = 0}, Plain)
end

return M
