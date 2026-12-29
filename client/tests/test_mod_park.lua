-- drive.lua tells how long a service park was open and what repairs were taken, as it is left (test_unsaved_stage.py runs it).
-- arg[1]: the mod's Scripts. Prints "ok" or fails.
local here = arg[1]
package.path = here .. "/?.lua;" .. package.path
local function check(c, m) if not c then error(m, 2) end end
FindAllOf, RegisterHook, StaticFindObject = function() return nil end, function() end, function() return nil end
local function yes() return true end
local plan = {IsValid = yes, Costs = {Time = {Ticks = 0}}, PenaltyCosts = {Time = {Ticks = 0}}}
local function pawn(cls, at)
    return {IsValid = yes, GetAddress = function() return at end,
            GetClass = function() return {GetFName = function() return {ToString = function() return cls end} end} end}
end
local pc = {Pawn = nil, PlayerCarRepairs = {IsValid = yes, SelectedRepairsPlan = plan}}
package.preload["UEHelpers"] = function()
    return {GetPlayerController = function() return pc end, GetWorld = function() return nil end}
end
local D = dofile(here .. "/drive.lua")
local said, t = {}, 100.0
local function stay(s) for _ = 1, s * 10 do t = t + 0.1 D.service_tick(t, function(w, r) said[#said + 1] = w .. " " .. r end) end end
_G.ACRDAILY_OURS = true
pc.Pawn = pawn("BC_ServiceParkPawn_C", 1)
stay(30)
plan.Costs.Time.Ticks = 600 * 10000000                   -- (ten minutes of repairs picked)
stay(15)
check(#said == 0, "nothing while in it")
pc.Pawn = pawn("BC_SkodaFabiaRSRally2_C", 2)
stay(5)
check(#said == 1 and said[1] == "service park 45 600 0", tostring(said[1]))
_G.ACRDAILY_OURS = nil
pc.Pawn = pawn("BC_ServiceParkPawn_C", 3)
stay(5)
pc.Pawn = pawn("BC_SkodaFabiaRSRally2_C", 4)
stay(5)
check(#said == 1, "a rally of the game's own: not told")
print("ok")
