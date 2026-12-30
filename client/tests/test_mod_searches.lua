-- The game mod's searches through every object of the engine (FindAllOf) kept off the frames of a stage being driven (a
-- player's "brief freezes every few seconds" with everything off, 5-10 Dec 2026), run outside the game with stand-ins
-- (test_mod_searches.py runs it with any Lua found). Prints "ok" or fails.
local here = arg[1]
package.path = here .. "/?.lua;" .. package.path         -- (appfile.lua, as the game finds it)
local function check(c, msg) if not c then error(msg, 2) end end
local searches = {}
FindAllOf = function(cls)
    searches[cls] = (searches[cls] or 0) + 1
    return FOUND and FOUND[cls] or nil
end
RegisterHook = function() end
local race = 0                                        -- the stage clock (s)
local world = "World /Game/Maps/Stage1.Stage1"
local world_at = 1
local function obj(name)
    return {IsValid = function() return true end, GetFullName = function() return name end, GetAddress = function() return world_at end}
end
package.preload["UEHelpers"] = function()
    return {
        GetWorld = function()
            local w = obj(world)
            return w
        end,
        GetPlayerController = function()
            return {PlayerState = {RaceStateData = {bRaceTimeValid = race > 0, RaceTime = race}}}
        end,
    }
end
package.preload["hudkit"] = function()
    return setmetatable({}, {__index = function() return function() end end})
end
local function count(cls) return searches[cls] or 0 end
local function total() local n = 0 for _, v in pairs(searches) do n = n + v end return n end

-- hud.lua: the game's replay / Photo Mode page looked for twice a second, but not by a search while the car drives
SLOW = {moving = false}
local H = dofile(here .. "/hud.lua")
local gp = H._game_page
check(gp(0.0) == false, "no page up")
check(count("WB_ReplayPage_C") == 1, "searched once while standing")
check(gp(0.6) == false and count("WB_ReplayPage_C") == 1, "not again before SEARCH_S")
check(gp(2.1) == false and count("WB_ReplayPage_C") == 2, "again after SEARCH_S")
SLOW.moving = true
local before = total()
for i = 1, 40 do gp(3.0 + i * 0.5) end                -- (20 s of a stage: one class every 5 s, the three in turn)
check(total() - before <= 4, "hardly a search while driving: " .. (total() - before))
check(total() - before >= 3, "a replay of the car moving is still seen")
SLOW.moving = false
-- a page found is kept: asked whether it is up, not searched for again
local up = false
local page = {IsValid = function() return true end, GetFullName = function() return "photo" end, IsVisible = function() return up end,
              IsInViewport = function() return true end}
FOUND = {WB_PhotomodePage_C = {page}}
check(gp(30.0) == false, "found, not up")
local n = total()
SLOW.moving = true
up = true
check(gp(30.6) == true, "the page kept: seen up while the car is said to move")
check(total() == n, "no search for it")
up = false
check(gp(31.2) == false, "put away")
up = true
for i = 1, 200 do gp(32.0 + i * 0.6) end
check(gp(160.0) == true, "still known after two minutes of moving")
up = false
gp(161.0)
SLOW.moving = false
FOUND = nil
-- the game's replay controller: whether it plays says it, their page hidden with H too (a player's box over the replay, 28 Dec 2026)
local state, playing, asked = 0, false, 0
local rc = {IsValid = function() return true end, GetState = function() return state end, IsPlaying = function() return playing end}
FindFirstOf = function(cls) asked = asked + 1 return cls == "ReplayController" and rc or nil end
SLOW.moving = false
check(gp(200.0) == false and asked == 1, "found, no replay")
for _, s in ipairs({1, 2, 3, 4}) do                    -- (playing, paused, forwards, backwards; Photo Mode is a paused one)
    state, playing = s, true
    check(gp(200.0 + s) == true, "a replay, its page hidden: state " .. s)
end
playing = false                                        -- (as the game has it after Photo Mode: the state stays, nothing plays)
state = 2
check(gp(204.6) == false, "Photo Mode left, its state still 2: ours back")
state = 1
check(gp(205.2) == false, "and still 1 on the stage")
state = 0
SLOW.moving = true
check(gp(205.8) == false, "over")
n = total()
for i = 1, 40 do gp(206.0 + i * 0.5) end
check(total() == n and asked == 1, "the controller known: no search at all while driving")
playing = true
check(gp(230.0) == true, "a replay of the car moving")
playing = false
-- said to the app too, the displays on or not (issue #226: the clock is the replay's then)
H._say_replay(230.5)
check(ACRDAILY_REPLAY == false, "none on: said")
playing = true
H._say_replay(230.6)
check(ACRDAILY_REPLAY == false, "not asked every frame")
H._say_replay(230.8)
check(ACRDAILY_REPLAY == true, "a replay: said")
playing = false
H._say_replay(231.0 - 0.01)
H._say_replay(231.1)
check(ACRDAILY_REPLAY == false, "over: said")
rc.IsValid = function() return false end               -- (another stage loaded: looked for again, standing)
check(gp(231.7) == false and asked == 1, "gone, not looked for while driving")
SLOW.moving = false
gp(232.3) gp(232.9) gp(233.5)
check(asked == 2, "looked for again, at most every SEARCH_S")
FindFirstOf = nil

-- the car setup page (issue #205): seen while it is open, not when the game only keeps it; no search while the car drives
local sp = H._setup_page
local open, active = true, true
local fit = {IsValid = function() return true end, GetFullName = function() return "fit" end, IsVisible = function() return open end,
             IsInViewport = function() return true end, IsActivated = function() return active end}
check(sp(200.0) == false and count("AcrCarSetupPage") == 1, "no setup page")
check(sp(200.5) == false and count("AcrCarSetupPage") == 1, "not searched again at once")
FOUND = {AcrCarSetupPage = {fit}}
check(sp(202.1) == true, "open: seen")
check(sp(210.0) == true and count("AcrCarSetupPage") == 2, "kept: no search while it is up")
active = false
check(sp(211.0) == false, "closed, the game keeps it: not up")
active, open = true, false
check(sp(214.0) == false, "hidden: not up")
open = true
SLOW.moving = true
before = count("AcrCarSetupPage")
for i = 1, 40 do check(sp(220.0 + i) == false, "never while driving") end
check(count("AcrCarSetupPage") == before, "no search while driving")
SLOW.moving = false
check(sp(270.0) == true, "standing again")
fit.IsActivated = nil
check(sp(271.0) == false, "a page that can't say it is active: the displays stay")
-- a page the game may have deleted is never asked again (issue #222): closed, another level, or another object in its memory
fit.IsActivated = function() return active end
check(sp(280.0) == true, "open again")
active, FOUND = false, nil
check(sp(280.5) == false, "closed")
local touched = 0
for _, f in ipairs({"IsValid", "IsVisible", "IsInViewport", "IsActivated", "GetFullName"}) do
    local was = fit[f]
    fit[f] = function() touched = touched + 1 return was() end
end
for i = 1, 40 do sp(281.0 + i * 0.3) end
check(touched == 0, "closed: let go, asked nothing more: " .. touched)
active, FOUND = true, {AcrCarSetupPage = {fit}}
check(sp(300.0) == true, "found again by the next search")
SLOW.moving, touched = true, 0
sp(301.0)
SLOW.moving, FOUND = false, nil
check(sp(500.0) == false and touched == 0, "the start line's page, a stage later: not asked as the car stops")
FOUND = {AcrCarSetupPage = {fit}}
check(sp(510.0) == true, "up")
FOUND, touched, world_at = nil, 0, 2                   -- (the same stage loaded again: its name is the same)
check(sp(510.5) == false and touched == 0, "another level: forgotten without a question")
FOUND = {AcrCarSetupPage = {fit}}
check(sp(520.0) == true, "up")
FOUND, touched = nil, 0
fit.IsValid = function() return true end
fit.GetFullName = function() return "something else" end
fit.IsVisible = function() touched = touched + 1 return true end
check(sp(520.5) == false and touched == 0, "another object in its place: not asked")
FOUND = {WB_PhotomodePage_C = {page}}
up = true
check(gp(530.0) == true, "Photo Mode up")
FOUND, touched, world_at = nil, 0, 3
page.IsValid = function() touched = touched + 1 return true end
check(gp(531.0) == false and touched == 0, "its page forgotten with the level too")

-- drive.lua: the weather actor, not found, looked for once a second before the start, never once the clock runs
searches = {}
_G.ACRDAILY_OURS = true
local D = dofile(here .. "/drive.lua")
local wh = D._weather_hold
for i = 0, 59 do wh(100.0 + i / 60) end              -- a second of frames at the start line
check(count("BC_WeatherActor_C") == 1, "once in a second, not every frame: " .. count("BC_WeatherActor_C"))
wh(101.05)
check(count("BC_WeatherActor_C") == 2, "again a second later")
race = 3.0                                          -- the stage clock runs, still none found
for i = 0, 600 do wh(102.1 + i / 60) end
check(count("BC_WeatherActor_C") == 2, "none once the stage clock runs: " .. count("BC_WeatherActor_C"))
-- the next stage: looked for again
race = 0
world = "World /Game/Maps/Stage2.Stage2"
wh(200.0)
check(count("BC_WeatherActor_C") == 3, "the next stage's")

-- the road as the event set it until the stage clock starts, whatever it rained before (issue #128); a restart too
local function road() return {AmbientCondition = {Wetness = 0.2, AccumulatedSnow = 0.0}} end
local seq = {InitParams = {InitialWetness = 0.2, InitialAccumulatedSnow = 0.0, bDynamicWeatherEnabled = true}}
seq.IsValid = function() return true end
local here_now = {IsValid = function() return true end, CurrentWeatherData = road(), TargetWeatherData = road()}
local wa = {IsValid = function() return true end, GetFullName = function() return "BC_WeatherActor_C /Game/Maps/Stage3.Stage3:PersistentLevel.BC_WeatherActor" end,
            WeatherSequenceEvolution = seq, MainWeatherEvolution = here_now, Timeline = {TimeSpeed = 0.0, Time = 0.0}}
FOUND = {BC_WeatherActor_C = {wa}}
world = "World /Game/Maps/Stage3.Stage3"
local now, amb = 300.0, here_now.CurrentWeatherData.AmbientCondition
local function rain(s)                                -- (light rain: 20 % to 100 % in 77 s)
    for _ = 1, math.floor(s * 20) do
        now = now + 0.05
        for _, w in ipairs({here_now.CurrentWeatherData, here_now.TargetWeatherData}) do
            w.AmbientCondition.Wetness = math.min(1.0, w.AmbientCondition.Wetness + 0.0104 * 0.05)
        end
        wh(now)
    end
end
rain(90)
check(math.abs(amb.Wetness - 0.2) < 1e-3, "waiting at the start: the road as set, " .. amb.Wetness)
amb.Wetness, here_now.TargetWeatherData.AmbientCondition.Wetness = 1.0, 1.0   -- (START STAGE: the car started before)
rain(0.05)
check(math.abs(amb.Wetness - 0.2) < 1e-3, "the 120 s START STAGE adds: taken back")
race = 0.1
rain(30)
check(amb.Wetness > 0.45, "the run: it rains on, " .. amb.Wetness)
race = 0                                              -- (a misread of a moment, in the run)
rain(0.4)
race = 31.0
rain(5)
check(amb.Wetness > 0.5, "a moment's misread never dries the road of a run")
race = 0
rain(3)
check(math.abs(amb.Wetness - 0.2) < 1e-3, "a restart: as set again")
_G.ACRDAILY_OURS = nil
rain(20)
check(amb.Wetness > 0.35, "a stage of the game's own: left alone")
print("ok")
