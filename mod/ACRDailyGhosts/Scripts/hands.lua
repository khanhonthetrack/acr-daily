-- DON'T STOP: whoever holds up the red board keeps both hands on it (cine.lua's scenes, story.lua's stages).
--
-- The game has no movement of somebody holding a board up before them. What comes nearest is standing with folded arms: the
-- elbows out, both hands up before the chest, and the board just in front of them hides that they aren't on it. But that
-- movement also lets an arm down now and then, and at which moments isn't written anywhere. So the hands themselves are
-- looked at, by their bones: while nobody sees it, the first stretch with both of them up is found; from then on the movement
-- is kept to that stretch, to and fro, turned round as soon as a hand goes down (behind the board: it reaches lower).
--
-- new(parts) -> h or nil (no hands to be found: it is left as it plays); tick(h, feet) every frame, feet: the height they
-- stand at, cm; h.done: found, or given up.
local M = {}
local LOW, HIGH = 105.0, 150.0     -- a wrist between these over the ground is up, cm (folded arms: 121 to 126; hanging: under 95)
local STEP, FRAMES = 0.6, 3        -- looked for this far on each time, s; a place in a movement is acted a frame or two later
local ROW, TRIES = 3, 50           -- up so many times running: a stretch; so many places looked at: given up
local LOST = 90                    -- down for so many frames though turned round: put back where it was found

-- "l" / "r": a bone's name is a left or a right hand's
local function side(name)
    local n = name:lower()
    if not n:find("hand", 1, true) then return nil end
    for _, x in ipairs({"ik", "twist", "corr", "gun", "prop", "weapon", "socket", "_end"}) do if n:find(x, 1, true) then return nil end end
    if n:find("left", 1, true) or n:find("%f[%a]l%f[%A]") then return "l" end          -- (an l by itself: hand_l, CC_Base_L_Hand)
    if n:find("right", 1, true) or n:find("%f[%a]r%f[%A]") then return "r" end
    return nil
end
M.side = side

-- the two hands' bones of a component, or nil (the shortest name of each side: what else is called after a hand is longer)
local function bones(c)
    local got = {}
    for i = 0, c:GetNumBones() - 1 do
        local name = c:GetBoneName(i):ToString()
        local s = side(name)
        if s and (not got[s] or #name < #got[s]) then got[s] = name end
    end
    return got.l and got.r and got or nil
end

local function all(h, at, rate)
    for _, c in ipairs(h.parts) do
        pcall(function()
            if at then c:SetPosition(at + 0.0, false) end
            c:SetPlayRate(rate + 0.0)
        end)
    end
end

function M.new(parts)
    for _, c in ipairs(parts) do                              -- (a crew's suit may end at the wrists: its hands are a part of their own)
        local ok, b = pcall(bones, c)
        if ok and b then
            local h = {parts = parts, c = c, l = FName(b.l), r = FName(b.r), at = 0.0, n = 0, tries = 0, row = 0}
            all(h, 0.0, 0.0)
            return h
        end
    end
    return nil
end

local function let_go(h)
    h.done, h.free = true, true
    all(h, 1.0, 1.0)
end

function M.tick(h, feet)
    if h.free then return end
    local ok, up = pcall(function()
        local a, b = h.c:GetSocketLocation(h.l).Z - feet, h.c:GetSocketLocation(h.r).Z - feet
        return a > LOW and a < HIGH and b > LOW and b < HIGH
    end)
    if not ok then let_go(h) return end
    if not h.done then
        h.n = h.n + 1
        if h.n < FRAMES then return end
        h.n, h.tries, h.row = 0, h.tries + 1, up and h.row + 1 or 0
        if h.row >= ROW then
            h.done, h.found, h.rate, h.down = true, h.at - STEP, 1.0, 0
            all(h, h.found, 1.0)
        elseif h.tries >= TRIES then let_go(h)
        else
            h.at = h.at + STEP
            all(h, h.at, 0.0)
        end
        return
    end
    if up then h.down = 0 return end
    h.down = h.down + 1
    if h.down == 1 then
        local good, at = pcall(function() return h.c:GetPosition() end)
        h.rate = -h.rate
        all(h, good and type(at) == "number" and at or nil, h.rate)
    elseif h.down > LOST then
        h.rate, h.down = 1.0, 0
        all(h, h.found, 1.0)
    end
end

return M
