-- main.lua's pawn() and what is read from your car, taken out of the file and run on a made-up game: the main menu's camera is no car
-- (the game crashed on a return to the menu, 31 Dec 2026). arg[1]: main.lua
local src = io.open(arg[1], "rb"):read("a"):gsub("\r\n", "\n")
local function cut(from, to)
    local a = assert(src:find(from, 1, true), from)
    return src:sub(a, assert(src:find(to, a, true), to) - 1)
end
local crashed = nil
-- as UE4SS: any name asked of an object it hasn't got gives an object that isn't valid; anything asked of THAT crashes the game
local NULL = setmetatable({IsValid = function() return false end}, {__index = function(_, k) crashed = k error("the game is gone") end})
local function thing(cls, props)
    local o = props or {}
    o.IsValid = function() return true end
    o.GetAddress = function() return 1 end
    o.IsA = function(_, c) for _, n in ipairs(cls) do if n == c.path then return true end end return false end
    return setmetatable(o, {__index = function() return NULL end})
end
local known = true
StaticFindObject = function(path) return known and {path = path, IsValid = function() return true end} or NULL end
local pc = thing({})
UEHelpers = {GetPlayerController = function() return pc end}
local wrote = {}
io.open = function() return {write = function(_, s) wrote[#wrote + 1] = s end, close = function() end} end
DIR = ""
local f = assert(load(cut("PAWN = {", "\n-- the app's file, read beside the game") .. cut("local LIVERY_FILE", "\n-- Your car's damage, to ingame") ..
    "\nreturn pawn, tell_livery"))
local pawn, tell_livery = f()
local CAR, CAM = "/Script/dmphysics.CarAvatar", "/Script/acr.OrbitCameraPawnBase"

pc.Pawn = thing({"/Script/acr.OrbitCameraPawn", CAM})
assert(pawn() == nil and select(2, pawn()) == pc, "the menu's camera is no car of yours")
pc.Pawn = NULL
assert(pawn() == nil, "no pawn")
local id = {ToString = function() return "usergen_mine" end}
pc.Pawn = thing({CAR}, {LiveryCustomization = thing({}, {CurrentLivery = {ID = id}})})
assert(pawn() == pc.Pawn and PAWN.is(pc.Pawn, PAWN.CAR, true), "a car")
tell_livery(pc.Pawn, 10)
assert(wrote[1] == "usergen_mine\n", "its livery told")
pc.Pawn = thing({CAR})                                -- (a car just made: its livery's component isn't there yet)
tell_livery(pc.Pawn, 20)
assert(crashed == nil, "asked of nothing: " .. tostring(crashed))
pc.Pawn = thing({"/Script/acr.ServiceParkPawn"})
assert(pawn() == pc.Pawn and not PAWN.is(pc.Pawn, PAWN.CAR, true), "the Service Park: as before, and no car")
known, PAWN.cls = false, {}
assert(pawn() == pc.Pawn and PAWN.is(pc.Pawn, PAWN.CAR, true) == true, "classes the game no longer has: as before")

-- the penalties: found with your car on, followed under the game's own camera (after the finish), never searched for there
local searched, race = 0, nil
FindAllOf = function() searched = searched + 1 return race and {race} or {} end
may_search, search_missed, log = function() return true end, function() end, function() end
local read = assert(load(cut("penalty_now = nil                --", "\n-- Your car's livery as the game has it on now") .. "\nreturn read_penalty"))()
local there = true
pc.PlayerState = thing({}, {GetFullName = function() return "PS /Game/L.L:PersistentLevel.PS_1" end})
race = thing({}, {GetFullName = function() return "RacePenaltyPlayerData /Game/L.L:PersistentLevel.PS_1.Pen" end, PenaltyTotalTime = 5.0, bDisqualify = false})
race.IsValid = function() return there end
read(1.0)
assert(penalty_now[1] == 5000 and searched == 1, "found with the car on")
race.PenaltyTotalTime = 15.0
read(2.0, true)
assert(penalty_now[1] == 15000 and searched == 1, "one after the finish line, under a camera")
there = false                                         -- (the stage left)
read(3.0, true)
assert(penalty_now == nil and searched == 1, "the menu: none, and nothing searched for")
print("ok")
