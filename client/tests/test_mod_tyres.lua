-- The tyres a driver picked put on this race's own participant (drive.lua chosen_tyres), not the race before's, which has the
-- same name for some moments (issue #184), run outside the game with stand-ins (test_mod_tyres.py). Prints "ok" or fails.
local here = arg[1]
package.path = here .. "/?.lua;" .. package.path
local function check(c, msg) if not c then error(msg, 2) end end
RegisterHook = function() end
FName = function(s) return s end
local function name(s) return {ToString = function() return s end} end
local ROWS = {"TarmacSoft", "TarmacMedium", "TarmacHard", "TarmacWet", "TarmacWinter", "TarmacSnow"}
local GRAVEL = {"GravelSoft", "GravelMedium", "GravelHard"}
local function participant(id, rows, count, stuck)
    local n = {}
    for _, r in ipairs(rows) do n[r] = 0 end
    n[rows[1]] = count
    local map = {ForEach = function(_, fn)
        for _, r in ipairs(rows) do
            fn({get = function() return {Row = name(r)} end},
               {get = function() return n[r] end, set = function(_, v) if not stuck then n[r] = v end end})
        end
    end}
    return {n = n, IsValid = function() return true end, ID = name(id),
            RaceParticipantData = {TiresAllocation = {Count = count, Compounds = map}}}
end
local old, new, ai, event, sent
local lib = {IsValid = function() return true end, GetRaceEvent = function() return event end}
StaticFindObject = function() return lib end
FindAllOf = function(cls)
    if cls == "BC_RaceParticipant_C" then return {old, ai, new} end         -- (the race before's first, as seen in the game)
    if cls == "PlayerRaceConfigurationComponent" then
        return {{IsValid = function() return true end, GetFullName = function() return "x /Game/M.M:PersistentLevel.y" end,
                 ServerSetTiresAllocation = function() sent = sent + 1 end}}
    end
end
package.preload["UEHelpers"] = function()
    return {GetPlayerController = function() return {PlayerState = {ParticipantId = name("LOCAL_PLAYER")}} end}
end
local say, said = print, {}
print = function(s) said[#said + 1] = s end
local D = dofile(here .. "/drive.lua")
local function race(stuck, before)
    old, ai = participant("LOCAL_PLAYER", before or ROWS, 16), participant("JuliaFuchs", ROWS, 16)
    new, sent, said = participant("LOCAL_PLAYER", ROWS, 16, stuck), 0, {}
    event = {IsValid = function() return true end, Participants = {ai, new}}
end
race()
check(D._chosen_tyres({TarmacWinter = 6, TarmacSnow = 6, TarmacSoft = 4}) == nil, "taken")
check(new.n.TarmacWinter == 6 and new.n.TarmacSnow == 6 and new.n.TarmacSoft == 4 and new.n.TarmacMedium == 0, "this race's has them")
check(old.n.TarmacSoft == 16 and old.n.TarmacWinter == 0, "the race before's left alone")
check(sent == 1, "handed to the game once")
race(false, GRAVEL)                                      -- (before: "no tyres of this rally", asked of a gravel race's)
check(D._chosen_tyres({TarmacWet = 10, TarmacSoft = 6}) == nil and new.n.TarmacWet == 10, "tarmac after gravel")
race(true)
local why = D._chosen_tyres({TarmacWet = 16})
check(why and why:find("didn't take", 1, true), "not taken: said, never ok: " .. tostring(why))
race()
event = {IsValid = function() return false end}
old = ai
check(D._chosen_tyres({TarmacWet = 16}) == nil and new.n.TarmacWet == 16, "no race event: the search, as before")
print = say
print("ok")
