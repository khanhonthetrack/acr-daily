-- The driver's own Driving Assists held as an event asks and put back after (aids.lua), run outside the game with stand-ins
-- (test_mod_aids.py runs it). Prints "ok" or fails. The game here: its options (memory), its save (disk: written after a stage
-- and as Driving Assists is left), the race's copy, taken as a stage's level loads.
local here = arg[1]
local function check(c, msg) if not c then error(msg, 2) end end
local src
do local f = io.open(here .. "/main.lua", "rb") src = f:read("a"):gsub("\r\n", "\n") f:close() end
local made = 0
local function object(t)
    made = made + 1
    local at = made
    t.IsValid = function() return true end
    t.GetAddress = t.GetAddress or function() return at end
    t.GetFullName = t.GetFullName or function() return "Thing /Engine/Transient.Thing" end
    return t
end
-- a null object, as the game gives one: anything asked of it but IsValid crashes the game, past any pcall
local crashed = nil
local NULL = setmetatable({IsValid = function() return false end}, {__index = function(_, k) crashed = k end})
local function name(s) return {ToString = function() return s end} end

-- the file with what the driver had
local file, readonly = nil, false
os.getenv = function() return "X:" end
os.remove = function() file = nil end
io.open = function(_, mode)
    if mode == "w" then
        if readonly then return nil end
        local got = ""
        return {write = function(f, s) got = got .. s return f end, close = function() file = got return true end}
    end
    if not file then return nil end
    return {read = function() return file end, close = function() end}
end

local MENU, STAGE = "World /Game/Maps/MainMenu.MainMenu", "World /Game/Maps/Wales.Wales"
local disk, opt, race, world, up, pawn, told
local function aids(abs, tc, start)
    return {bABSEnabled = abs, bTCSEnabled = tc, bHandbrakeStartingHelp = true, bAutomaticClutch = true, Transmission = 1,
            StartSequenceOptions = {StartSequenceType = start}}
end
local function copy(d) return aids(d.bABSEnabled, d.bTCSEnabled, d.StartSequenceOptions.StartSequenceType) end
local function said(d)
    return (d.bABSEnabled and "1" or "0") .. (d.bTCSEnabled and "1" or "0") .. d.StartSequenceOptions.StartSequenceType
end
local searches = 0
FindAllOf = function(class)
    searches = searches + 1
    if class == "AcrPlayerProfile" then
        return {object({GetFullName = function() return "AcrPlayerProfile /Script/acr.Default__AcrPlayerProfile" end}),
                object({PlayerData = {GameOptions = setmetatable({}, {__index = function(_, k)
                    return k == "DrivingAids" and opt or nil end})}})}
    elseif class == "WB_MainMenu_C" then
        return up and {object({GetFullName = function() return "WB_MainMenu_C /Engine/Transient.GameEngine.Menu" end})} or {}
    elseif class == "BC_RaceParticipant_C" and race then
        local function part(id, d)
            return object({ID = name(id), RaceParticipantData = object({DrivingAids = d,
                                                                       OnRep_DrivingAids = function() told = told + 1 end})})
        end
        return {part("AI_1", aids(true, true, 0)), part("LOCAL_PLAYER", race)}
    end
end
package.preload["UEHelpers"] = function()
    return {GetPlayerController = function()
        return object({PlayerState = pawn == "no player" and NULL or object({ParticipantId = name("LOCAL_PLAYER")}),
                       Pawn = pawn and object({GetAddress = function() return pawn end, GetClass = function()
                           return {GetFName = function() return name(pawn == "no player" and "BP_ServicePark_C" or pawn) end} end})
                           or NULL})
    end}
end
local A, t = nil, 0
local quiet = print
local function game()                                    -- the game started: its title screen, the options not read yet
    A = dofile(here .. "/aids.lua")
    opt, race, pawn, up, world = aids(true, true, 1), nil, nil, false, MENU
end
local function menu() up, world, race, pawn = true, MENU, nil, nil end
local function save_read() opt = copy(disk) menu() end   -- (a button pressed at the title screen)
local function level() up, world, race, pawn, told = false, STAGE, copy(opt), "BP_ServicePark_C", 0 end
local function car() pawn = "BP_Fabia_C" end
local function stage_over() disk = copy(opt) end
local function confirm(d) opt = d disk = copy(d) if race then race = copy(d) end end      -- (Driving Assists left)
local function look(want, now) t = t + 1 A.tick(t, want, world, now) end
print = function() end

-- an event without aids, with the Complete start: DRIVE, two stages, back
local OFF = {abs = 0, tc = 0, start = 1}
disk = aids(true, false, 0)
game() look(nil) save_read() look(nil)
check(said(opt) == "100" and not file, "nothing asked: nothing touched")
look(OFF, true)
check(said(opt) == "001", "as the event asks")
check(file == "abs 1\nstart 0\n", "what the driver had is on disk, only what was changed: " .. tostring(file))
check(opt.bHandbrakeStartingHelp and opt.bAutomaticClutch and opt.Transmission == 1, "the rest is the driver's")
level() look(OFF)
check(said(race) == "001" and told == 0, "the race took them")
car() confirm(copy(opt)) look(OFF)
check(said(race) == "001", "Driving Assists opened and left in the pause menu: still so")
confirm(aids(true, false, 1)) look(OFF)
check(said(opt) == "001" and said(race) == "101", "switched on during the stage: that is the driver's doing (the app sees it)")
stage_over() level() look(OFF)
check(said(race) == "001", "the next stage is right again")
stage_over() menu() look(nil)
check(said(opt) == "100", "back in the menu: the driver's own")
check(file, "remembered until the game's save has them")
look(nil)
check(said(opt) == "100" and file, "and nothing more to do")

-- the game closed there: its save still holds the event's
check(said(disk) == "001", "(the save after the last stage)")
game() look(nil)
check(said(opt) == "111" and file, "the title screen: the options aren't the driver's yet")
save_read() look(nil)
check(said(opt) == "100" and file, "put back after a restart too")
stage_over() game() save_read() look(nil)                -- (a stage of their own driven, saved)
check(said(opt) == "100" and not file, "their save has them: forgotten")
local n = searches
for _ = 1, 50 do look(nil) end
check(searches == n, "nothing to do: the game isn't searched")

-- a crash on a stage, then the driver's own change
look(OFF, true) level() car() stage_over()
game() save_read()
check(said(opt) == "001", "(as the crash left the save)")
look(nil)
check(said(opt) == "100" and file, "put back after a crash")
confirm(aids(false, false, 0)) look(nil)
check(said(opt) == "000" and file == "start 0\n", "ABS switched off by the driver after: that stays")
look({start = 1}, true)
check(said(opt) == "001" and file == "start 0\n", "another event: their own first one kept")
menu() look(nil)
check(said(opt) == "000", "and put back")

-- a ranked session followed after a crash: held, not put back in between
stage_over() game() save_read()
look({start = 1})
check(said(opt) == "001" and file == "start 0\n", "held in the menu, for a RESUME by hand")
look(nil)
check(said(opt) == "000", "over: the driver's own")

-- a rally got to without us: the race's own copy put right on the Service Park, not once the car is there
stage_over() game() save_read() look(nil) check(not file, "clean")
opt = aids(true, true, 0) disk = copy(opt)
level() look(OFF)
check(said(race) == "001" and told == 1 and said(opt) == "001", "on the Service Park")
look(OFF) check(told == 1, "once")
menu() look(nil) level() car() look(OFF)
check(said(race) == "110" and told == 0 and said(opt) == "001", "on the start line the race's copy is left: the car is made")
menu() look(nil) check(said(opt) == "110", "put back")

-- not to be written down: nothing changed (the start line's check says so)
stage_over() game() save_read() look(nil) check(not file, "clean again")
readonly = true
look(OFF, true) check(said(opt) == "110", "what can't be remembered isn't changed")
readonly = false
look(OFF) check(said(opt) == "001" and file == "abs 1\ntc 1\nstart 0\n", "and is as soon as it can be")

-- a level just loaded: no car, no player yet
menu() look(nil) level() pawn = nil look(OFF) pawn = "no player" look(OFF)
check(not crashed, "asked of a null object: " .. tostring(crashed))
pawn = "BP_ServicePark_C" t = t + 5 look(OFF) check(said(race) == "001", "and then the Service Park")

-- between two levels, and with the game's objects gone: no error, nothing done
world = "World /Temp/Untitled_1.Untitled" look(nil) check(said(opt) == "001", "not between two levels")

-- main.lua's reading of them for the app: the start sequence the car was put on the stage with, not a later change of it
opt, race, world, pawn = aids(true, false, 0), aids(true, false, 0), MENU, nil
local from, to = src:find("local aid_part, aid_event", 1, true), src:find("local aids_now, dash_now", 1, true)
local read = assert(load("local UEHelpers, may_search, search_missed = ... " .. src:sub(from, to - 1) .. " return read_aids"))(
    require("UEHelpers"), function() return true end, function() end)
local ev = object({GetOuter = function() return {GetAddress = function() return 7 end} end})
local find = FindAllOf
FindAllOf = function(class)
    local got = find(class)
    if class == "BC_RaceParticipant_C" then
        for _, o in ipairs(got or {}) do o.GetOuter = function() return {GetAddress = function() return 7 end} end end
    end
    return got
end
check(read(ev) == "110110", "gearbox, ABS, TC, handbrake, clutch, start: " .. tostring(read(ev)))
check(not crashed, "no car in the menu: asked for " .. tostring(crashed))
pawn = "BP_ServicePark_C" race.StartSequenceOptions.StartSequenceType = 1
check(read(ev) == "110111", "put right on the Service Park")
local pc = require("UEHelpers").GetPlayerController
require("UEHelpers").GetPlayerController = function()
    local c = pc()
    if pawn == "BP_Fabia_C" then c.Pawn.CarDamage = object({}) end
    return c
end
pawn = "BP_Camera_C" race.StartSequenceOptions.StartSequenceType = 0
check(read(ev) == "110110", "a camera before the car: as it is")
pawn = "BP_Fabia_C"
check(read(ev) == "110110", "the car, put on the line by the Quick start")
race.StartSequenceOptions.StartSequenceType = 1 race.bABSEnabled = false
check(read(ev) == "100110", "Complete set in the pause menu then: it was still a Quick start; ABS as it is now")
quiet("ok")
