-- RANKED's big board gives way to the small one on the game's results screen (hud.lua results_up; capkirk22, 26 Dec 2026:
-- it covered NEXT STAGE), run outside the game with stand-ins (test_mod_results.py runs it). Prints "ok" or fails.
local here = arg[1]
package.path = here .. "/?.lua;" .. package.path         -- (appfile.lua, as the game finds it)
local function check(c, msg) if not c then error(msg, 2) end end
RegisterHook = function() end
local world, race = 0x1000, 0
package.preload["UEHelpers"] = function()
    return {
        GetWorld = function() return {GetAddress = function() return world end} end,
        GetPlayerController = function()
            return {PlayerState = {RaceStateData = {bRaceTimeValid = race > 0, RaceTime = race}}}
        end,
    }
end
package.preload["hudkit"] = function()
    return setmetatable({}, {__index = function() return function() end end})
end
local up = dofile(here .. "/hud.lua")._results_up
local t = 0
local function now() t = t + 0.3 return up(t) end
local function results(ago) _G.ACRDAILY_STOPSAVE_LAST.results = os.time() - (ago or 0) end

check(now() == false, "no stopsave.lua (an older game build)")
_G.ACRDAILY_STOPSAVE_LAST = {v = 2}
race = 298.1
check(now() == false, "driving: the big board")
results(3)
check(now() == true, "the results screen up")
for _ = 1, 400 do check(now() == true, "it stays up as long as it is there") end
check(up(t + 0.1) == true, "asked 4 times a second")

world, race = 0x2000, 0                               -- NEXT STAGE: another world
check(now() == false, "the next stage")
race = 120
check(now() == false, "and it stays the big board while driving it")

results(2)
check(now() == true, "the second stage's results screen")
race = 0                                              -- a restart, or the same map again at the same address
check(now() == false, "the clock back at 0")
race = 400
check(now() == false, "not up again once that clock is past the last one")

race = 0
results(1)
check(now() == true, "a retirement before the start: no clock")
world = nil
check(now() == false, "no world: not up")

world = 0x3000
results(60)
check(now() == false, "an old one, hud.lua loaded again: not up")
print("ok")
