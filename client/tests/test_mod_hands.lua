-- hands.lua with made-up people: lua test_mod_hands.lua <hands.lua>
-- A movement lets its arms down now and then, at moments nobody tells: the stretch with both hands up is found and kept to,
-- all the parts of somebody together; what can't be measured is left to play as it is.
function FName(n) return n end
local M = dofile(arg[1])
local LEN = 12.0

-- whose hands are whose
for name, want in pairs({hand_l = "l", hand_r = "r", Hand_R = "r", CC_Base_L_Hand = "l", CC_Base_R_Hand = "r", LeftHand = "l", ["mixamorig:RightHand"] = "r", ["Bip001 L Hand"] = "l",
                         ik_hand_l = false, hand_l_socket = false, hand_twist_01_r = false, lowerarm_l = false, pelvis = false, ik_hand_gun = false, hand = false, handle_root = false}) do
    assert((M.side(name) or false) == want, name .. ": " .. tostring(M.side(name)))
end

local function part(names, height)
    local c = {pos = 0.0, rate = 1.0, sets = 0}
    function c:GetNumBones() return #names end
    function c:GetBoneName(i) return {ToString = function() return names[i + 1] end} end
    function c:GetSocketLocation(n) return {X = 0, Y = 0, Z = 500.0 + height(c.pos, n)} end
    function c:SetPosition(at) c.pos, c.sets = math.min(LEN, at), c.sets + 1 end
    function c:GetPosition() return c.pos end
    function c:SetPlayRate(r) c.rate = r end
    return c
end
local function frames(h, parts, n, each)
    for i = 1, n do
        M.tick(h, 500.0)
        for _, c in ipairs(parts) do c.pos = (c.pos + c.rate / 60) % LEN end
        if each then each(i) end
    end
end
-- up from 3 to 9 s, the left one down again for a moment at 6; half a second each way
local function ramp(t, a, b) return math.max(0, math.min(1, math.min(t - a, b - t) / 0.5)) end
local function arms(t, n) return 85 + 38 * math.max(ramp(t, 3.0, 5.6), ramp(t, 6.4, 9.0), n == "hand_r" and ramp(t, 3.0, 9.0) or 0) end

local suit, hands = part({"pelvis", "lowerarm_l"}, arms), part({"root", "ik_hand_l", "hand_l_socket", "hand_l", "hand_r"}, arms)
local both = {suit, hands}
local h = assert(M.new(both), "hands found on the part that has them")
assert(h.l == "hand_l" and h.r == "hand_r" and suit.rate == 0, "held still while it is looked for")
local n = 0
while not h.done and n < 400 do frames(h, both, 1) n = n + 1 end
assert(h.done and not h.free and n < 120, "found, and soon: " .. n .. " frames")
local lowest, sides = 999, {}
frames(h, both, 60 * 120, function()
    lowest = math.min(lowest, arms(hands.pos, "hand_l"), arms(hands.pos, "hand_r"))
    sides[hands.rate] = true
    assert(math.abs(suit.pos - hands.pos) < 1e-6, "the body and the hands together")
end)
assert(lowest > 100, "two minutes on, neither hand was ever let down: " .. lowest)
assert(sides[1.0] and sides[-1.0], "to and fro")

-- one that never lifts them: given up, and left to play on
local lazy = part({"hand_l", "hand_r"}, function() return 85 end)
h = M.new({lazy})
frames(h, {lazy}, 400)
assert(h.done and h.free and lazy.rate == 1.0, "given up")
local sets = lazy.sets
frames(h, {lazy}, 100)
assert(lazy.sets == sets, "...and let be")

-- one that always has them up: never turned
local still = part({"hand_l", "hand_r"}, function() return 122 end)
h = M.new({still})
frames(h, {still}, 60 * 30, function() if h.done then assert(still.rate == 1.0, "nothing to turn for") end end)
assert(h.done and not h.free)

-- lost all the same (somebody else moved it): put back
h.down, still.rate = 0, 1.0
local gone = true
still.GetSocketLocation = function(c) return {Z = 500.0 + (gone and 80 or 122)} end
frames(h, {still}, 80)
gone = false
frames(h, {still}, 2)
assert(h.down == 0, "up again, all is well")

-- no hands anywhere, or an engine that won't say
assert(M.new({part({"pelvis"}, arms)}) == nil and M.new({{}}) == nil, "nobody's hands to watch")
local mute = part({"hand_l", "hand_r"}, arms)
h = M.new({mute})
mute.GetSocketLocation = function() error("no") end
frames(h, {mute}, 5)
assert(h.done and h.free and mute.rate == 1.0, "left as it plays")
print("ok")
