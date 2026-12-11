-- The mod's NEXT STAGE save on the results screen (stopsave.lua): which stage and calendar it goes by, run outside the
-- game with stand-ins for the engine's objects (test_mod_stopsave.py runs it with any Lua found). Prints "ok" or fails.
-- (issue #109, 4 Dec 2026: after a rally's last stage the game's MAIN MENU started that stage again)
package.preload["UEHelpers"] = function() return {} end
RegisterHook = function() end
local here = arg[1]
local S = dofile(here .. "/stopsave.lua")
local function check(c, msg) if not c then error(msg, 2) end end

local next_at = 0x1000
local function obj(t, outer)
    next_at = next_at + 0x100
    local a = next_at
    t = t or {}
    function t:IsValid() return true end
    function t:GetAddress() return a end
    function t:GetOuter() return outer end
    return t
end
local function calendar(n, outer)
    local subs = {}
    for k = 1, n do subs[k] = {} end
    return obj({RallyWeekendCalendar = {RallyWeekendSubEvents = subs}}, outer)
end
-- a stage of a rally of n stages, the k-th (1-based): the race event, its own components, the game's library
local function stage(n, k)
    local ev = obj()
    local w = {ev = ev, pc = obj(), cal = calendar(n, ev), idx = k - 1,
               data = obj({RaceSubEventIndex = k - 1}, ev), evsnap = obj({}, ev), others = {}}
    w.L = {GetRaceEventRaceSettingsRallyWeekendComponent = function(_, pc) return w.cal end,
           GetRallyWeekendSubEventIndex = function(_, pc) return w.idx end}
    w.find = function(cls)
        local out = {}
        for _, x in ipairs(w.others[cls] or {}) do out[#out + 1] = x end   -- (found first: older objects)
        if cls == "RaceEventRallyWeekendDataComponent" then out[#out + 1] = w.data end
        if cls == "RaceEventSnapshotComponent" then out[#out + 1] = w.evsnap end
        return out
    end
    return w
end
local function pick(w) return S.pick(w.ev, w.L, w.pc, w.find) end

-- SS2 of 3: saved, with the stage's own components
local w = stage(3, 2)
local p, why = pick(w)
check(p and p.data == w.data and p.evsnap == w.evsnap and p.idx == 1 and p.n == 3, "SS2 of 3: " .. tostring(why))

-- the last stage: never saved (the game ends the rally there)
w = stage(3, 3)
p, why = pick(w)
check(p == nil and why:find("last stage", 1, true), "SS3 of 3 saved: " .. tostring(why))
check(pick(stage(1, 1)) == nil, "a one-stage rally (a daily, a one-stage leg) saved")

-- the last stage with another rally's data and calendar found first (a template, a rally before, with more stages):
-- still the last stage, as the game's library and the race event say (it was saved past its end: issue #109)
w = stage(3, 3)
local other = obj()
w.others["RaceEventRallyWeekendDataComponent"] = {obj({RaceSubEventIndex = 0}, other), obj({RaceSubEventIndex = 1})}
w.others["RaceEventSnapshotComponent"] = {obj({}, other)}
p, why = pick(w)
check(p == nil and why:find("last stage", 1, true), "SS3 of 3 with others found first saved: " .. tostring(why))
-- and on SS2 the stage's own are the ones saved, not the first found
w.idx, w.data.RaceSubEventIndex = 1, 1
p = pick(w)
check(p and p.data == w.data and p.evsnap == w.evsnap, "SS2: not the stage's own components")

-- a calendar that isn't the race event's: nothing saved
w = stage(3, 1)
w.cal = calendar(3, obj())
check(pick(w) == nil, "another race event's calendar")

-- the data's index not the game's (a stale copy of the same race event's): nothing saved
w = stage(3, 2)
w.data.RaceSubEventIndex = 0
check(pick(w) == nil, "the data's index not the game's")

-- two of the race event's own data components: can't tell which, nothing saved
w = stage(3, 1)
w.others["RaceEventRallyWeekendDataComponent"] = {obj({RaceSubEventIndex = 0}, w.ev)}
check(pick(w) == nil, "two data components of the race event")

-- no race event (the menus), an index past the calendar
check(S.pick(nil, w.L, w.pc, w.find) == nil, "no race event")
w = stage(3, 1)
w.idx = 5
check(pick(w) == nil, "an index past the calendar")
print("ok")
