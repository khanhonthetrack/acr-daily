-- The game's pace notes pointed at the car WATCH follows, on its in-car shots (cockpit, in-car, passenger seat), and back
-- at your own car otherwise (main.lua notes_follow; the user, 22 Nov 2026: "when in cockpit or in car we should be able to
-- hear the copilot giving out notes"). The game's notes follow the pawn its PacenoteStateComponent names
-- (OnPossessedPawnChanged, probed 22 Nov 2026).
--
-- Handed over only when what they should follow changes (another car, another shot, WATCH over) or the component is a
-- new one (a new stage), and looked for once per world, not by a search through every object four times a second.
-- Before (issue #174, 24 Dec 2026: replays and TV stuttering on the interior cameras only, "smooth for 2 secs, then
-- freeze/jitter/slideshow"): every 15 frames the component was searched for (FindAllOf), and handed over again
-- whenever its Pawn didn't read back as the car, which only the interior shots ask for: the game's notes made to take
-- the car again and again. If the game moves them back meanwhile, they are pointed again at most every CHECK_S, and the
-- log says so (Send diagnostics).
local UEHelpers = require("UEHelpers")

local M = {st = nil, world = nil, want = nil, check_t = -1e9, miss_t = -1e9, on = nil, again = 0}
M.CHECK_S = 3.0                  -- the game's own pawn on them read back this often, at most
M.MISS_S = 2.0                   -- no component in this world: looked for again this often, at most

local function addr(o)
    local ok, a = pcall(function() return o and o:IsValid() and o:GetAddress() or nil end)
    return ok and a or nil
end

-- the PacenoteStateComponent of the stage (the level's, not a class default), kept for its world
function M.component(now)
    local world = UEHelpers.GetWorld()
    local wa = addr(world)
    if M.world ~= wa then M.st, M.world, M.want, M.miss_t = nil, wa, nil, -1e9 end
    if M.st then
        if addr(M.st) then return M.st end
        M.st, M.want = nil, nil
    end
    if now - M.miss_t < M.MISS_S then return nil end
    M.miss_t = now
    local st = nil
    pcall(function()
        for _, x in ipairs(FindAllOf("PacenoteStateComponent") or {}) do
            local n = x:GetFullName()
            if n:find("PersistentLevel", 1, true) and not n:find("Default__", 1, true) then st = x end
        end
    end)
    M.st, M.want = st, nil
    return st
end

-- follow(me, actor, now, log): the notes on `actor` (the car followed, on an in-car shot) or, nil, on `me` (your car).
-- -> true when they were handed over this time
function M.follow(me, actor, now, log)
    now = now or os.time()
    local st = M.component(now)
    if not st then return false end
    local want = actor or me
    local wa = addr(want)
    if not wa then return false end
    local okc, cur = pcall(function() return st.Pawn end)
    local ca = okc and addr(cur) or nil
    if M.want == wa then
        -- (theirs already, as far as we know: the game's own word on it asked now and then, not every time)
        if now - M.check_t < M.CHECK_S then return false end
        M.check_t = now
        if ca == wa then return false end
        M.again = M.again + 1
        if log then log("watch: pace notes moved off the car by the game (%d): pointed again", M.again) end
    elseif ca == wa then
        M.want, M.check_t = wa, now                 -- (already on it: nothing to do)
        return false
    end
    local ok, e = pcall(function()
        st:OnPossessedPawnChanged(ca and cur or me, want)
        st.Pawn = want
    end)
    M.want, M.check_t = ok and wa or nil, now
    if M.on ~= (actor ~= nil) then
        M.on = actor ~= nil
        if log then
            log("watch: pace notes for %s: %s %s", actor and "the car followed" or "your car", ok and "ok" or "failed",
                ok and "" or tostring(e))
        end
    end
    return ok
end

return M
