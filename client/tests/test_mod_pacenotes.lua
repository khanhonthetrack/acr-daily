-- pacenotes.lua (issue #174, 24 Dec 2026: replays and TV stuttering on the interior cameras only): the game's pace notes
-- handed to the car followed once, not again every 15 frames when the game's Pawn doesn't read back as it; their
-- component found once per world, not searched for four times a second. Run outside the game with stand-ins
-- (test_mod_pacenotes.py runs it with any Lua found). Prints "ok" or fails.
local here = arg[1]
local function check(c, msg) if not c then error(msg, 2) end end
local world = "Stage1"
local searches = 0
local function obj(addr, name)
    return {addr = addr, IsValid = function() return true end, GetAddress = function(self) return self.addr end,
            GetFullName = function() return name or addr end}
end
package.preload["UEHelpers"] = function()
    return {GetWorld = function() return obj(world) end}
end
local handovers, reads_back = {}, true
local st = obj("st", "PacenoteStateComponent /Game/Maps/Stage1.Stage1:PersistentLevel.Notes")
local pawn = nil
setmetatable(st, {__index = function(_, k) if k == "Pawn" then return reads_back and pawn or nil end end,
                  __newindex = function(t, k, v) if k == "Pawn" then pawn = v else rawset(t, k, v) end end})
st.OnPossessedPawnChanged = function(_, from, to) handovers[#handovers + 1] = to.addr end
local present = true
FindAllOf = function(cls)
    searches = searches + 1
    if cls == "PacenoteStateComponent" and present then
        return {obj("default", "PacenoteStateComponent /Script/acr.Default__PacenoteStateComponent"), st}
    end
    return nil
end
package.path = here .. "/?.lua;" .. package.path
local P = require("pacenotes")
local logs = {}
local function log(fmt, ...) logs[#logs + 1] = string.format(fmt, ...) end
local me, car, other = obj("me"), obj("car"), obj("other")

-- the cockpit shot: handed to the car once
check(P.follow(me, car, 10.0, log) == true, "handed over")
check(#handovers == 1 and handovers[1] == "car" and searches == 1, "once, one search")
-- the game's Pawn doesn't read back as the car (what made it hand over again every 15 frames): not again for CHECK_S,
-- and no search through every object meanwhile
reads_back = false
for i = 1, 40 do P.follow(me, car, 10.0 + i * 0.05, log) end
check(#handovers == 1, "not handed over again every time: " .. #handovers)
check(searches == 1, "the component kept, not searched for: " .. searches)
-- after CHECK_S it is asked: still not theirs -> pointed again once, and said in the log
P.follow(me, car, 10.0 + P.CHECK_S + 0.1, log)
check(#handovers == 2 and P.again == 1, "pointed again after CHECK_S")
check(logs[#logs]:find("pointed again", 1, true), "said in the log")
-- it reads back as the car: nothing to do, even after CHECK_S
reads_back = true
P.follow(me, car, 20.0, log)
check(#handovers == 2, "theirs: nothing")
-- another car followed: at once
check(P.follow(me, other, 20.1, log) == true and handovers[#handovers] == "other", "another car at once")
-- an outside shot, or WATCH over: back on your car at once
check(P.follow(me, nil, 20.2, log) == true and handovers[#handovers] == "me" and P.on == false, "back on your car")
P.follow(me, nil, 20.3, log)
check(#handovers == 4, "and left there")
-- a new stage: found again in its world
world = "Stage2"
P.follow(me, car, 30.0, log)
check(searches == 2 and handovers[#handovers] == "car", "the next stage's component")
-- a stage without pace notes: looked for at most every MISS_S
world, present, searches = "Stage3", false, 0
for i = 0, 59 do P.follow(me, car, 40.0 + i / 60, log) end
check(searches == 1, "none in this world: not searched for every time: " .. searches)
P.follow(me, car, 40.0 + P.MISS_S + 0.1, log)
check(searches == 2, "looked for again after MISS_S")
print("ok")
