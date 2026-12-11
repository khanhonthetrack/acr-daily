-- ACR DAILY: the game's own NEXT STAGE save made as soon as the car has stopped after the finish (the user, 29 Nov 2026).
--
-- The game writes a Rally Weekend's progress and the car (its own serialized snapshot: dents, panels, cracks, tyres,
-- every part) only at NEXT STAGE, 0.3 s after the click. A game that crashes, hangs or is closed on the results screen
-- lost the stage's car (and the event went on from the app's copy, without the windscreens' cracks). Here the same
-- save is made on the results screen, with the game's own code, without leaving the stage:
--   1 the game state's snapshot stored            RaceSnapshotComponent store (native: what NEXT STAGE's
--                                                  FsmActionGameSnapshot runs; async, done in a frame)
--   2 the stage index + 1                         RaceEventRallyWeekendDataComponent.RaceSubEventIndex (as
--                                                  FsmActionSetupNextRaceSubEvent sets it)
--   3 the race event's snapshot from it           RaceEventSnapshotComponent:SetSnapshotFromGameState() (NEXT STAGE's
--                                                  FsmActionFunction)
--   4 the race event written into the profile     native: what FsmActionRaceEventToPlayerConfiguration runs as the
--                                                  game travels (Flags 255: settings + state)
--   5 the profile saved                           native: what FsmActionSavePlayerData runs (the game's async save)
--   6 the stage index back                        so NEXT STAGE does all of it again, as usual (the same result)
-- Proved in the game 29 Nov 2026 (build 26756580): the game killed on the results screen of SS1 of 3, started again,
-- CONTINUE RALLY WEEKEND: SS2 with SS1's wrecked car (its lights, bodywork, the +17 s respawn margin), the save's
-- RaceEventState byte for byte the game's own layout. Not on an event's last stage (the game ends the rally there).
-- (Its stage and calendar are the race event's on the stage, as the game gives them: pick below. Found by their class
-- alone, the first one found, the calendar could be another's (a blueprint's template, a rally before): a rally's last
-- stage read as one with stages to come, saved past its end, and the game's MAIN MENU / NEXT STAGE on its results
-- screen loaded that stage again (issue #109, 4 Dec 2026; event 315's leg end, 5 Dec 2026).)
-- The car the game stores in step 1 is the one the mod keeps from the finish line (drive.lua on_stored), as at NEXT
-- STAGE: only the moment of the save changes.
--
-- Native calls: acrnative.dll (mod/native, beside this file), the game's functions found by their bytes (SIG below):
-- a game update that changes any of them turns this off (ready = false, said in the log and in the file), nothing else.
-- The app reads ingame-stopsave.json: {v, ready, why?, at?, world?, index (the stage just finished, 0-based), done}.
local UEHelpers = require("UEHelpers")
local TAG = "[ACRDailyStopSave] "
local function log(fmt, ...) print(TAG .. string.format(fmt, ...) .. "\n") end

local S = {ready = false, why = "not loaded"}
local FILE = (os.getenv("APPDATA") or ".") .. "\\ACR Daily\\ingame-stopsave.json"

local SIG = {
    -- (each unique in acr.exe 26756580, its calls' and globals' offsets left out: tools in mod/native/README.md)
    store = "40 53 48 83 EC 20 48 8B 81 D0 00 00 00 48 8B D9 48 85 C0 74 06 80 78 28 08 75 3D E8 ?? ?? ?? ?? 48 8B D0 48 8B CB 66 C7",
    manager = "40 53 48 83 EC 20 E8 ?? ?? ?? ?? 48 8B D8 48 85 C0 74 30 E8 ?? ?? ?? ?? 48 8B 53 10 4C 8D 40 30 48 63 40 38 3B 42 38 7F 1A 48 8B C8 48 8B 42 30 4C 39 04 C8 75 0D 48 8B 83 E0 01 00 00 48 83 C4",
    to_profile = "40 55 53 56 41 54 48 8D AC 24 68 FF FF FF 48 81 EC 98 01 00 00 48 8B 05 ?? ?? ?? ?? 48 33 C4 48 89 45 70 48 8B F1 48 89 4C 24 40 48 8B CA 45 0F",
    save = "40 53 48 83 EC 50 80 B9 01 0A 00 00 00 48 8B D9 8B 81 80 16 00 00 89 81 A0 03 00 00 75 1C E8 ?? ?? ?? ?? 48 85 C0 74 0A",
}
local CTX, CTX_STATE, CTX_DONE = 0xd0, 0x28, 8     -- RaceSnapshotComponent's SnapshotContext, its State (8: done)
local ALL_CONTEXTS = 255                           -- FsmActionRaceEventToPlayerConfiguration's default Flags

local function write_file(t)
    local parts = {}
    for k, v in pairs(t) do
        local val = type(v) == "string" and string.format("%q", v) or tostring(v)
        parts[#parts + 1] = string.format("%q:%s", k, val)
    end
    pcall(function()
        local h = assert(io.open(FILE .. ".tmp", "w"))
        h:write("{" .. table.concat(parts, ",") .. "}")
        h:close()
        os.remove(FILE)
        assert(os.rename(FILE .. ".tmp", FILE))
    end)
end

local function here()
    local src = debug.getinfo(1, "S").source or ""
    return src:match("^@(.*[\\/])")
end

local function load_native()
    local dir = here()
    if not dir then return nil, "no folder" end
    local f, e = package.loadlib(dir .. "acrnative.dll", "acr_native")
    if not f then return nil, "acrnative.dll: " .. tostring(e) end
    return f
end

local function init()
    local N, e = rawget(_G, "ACRDAILY_NATIVE"), nil
    if not N then
        N, e = load_native()
        if not N then return false, e end
        _G.ACRDAILY_NATIVE = N
    end
    S.N = N
    S.fn = {}
    for k, pat in pairs(SIG) do
        local a = N("find", pat)
        if not a or a == 0 then return false, "the game's " .. k .. " not found (a game update?)" end
        S.fn[k] = a
    end
    return true
end

-- The race event on the stage (its game state's RaceEventManagerComponent.RaceEvent, as main.lua reads it) and its
-- own components: the calendar and the stage index as the game's library gives them (drive.lua, main.lua), the data
-- and snapshot components the one of each class whose outer is that race event. -> {data, cal, evsnap, idx, n}, or
-- nil and why: none of it saved. (find_all: FindAllOf, a stand-in in the tests)
local function addr(x)
    local ok, a = pcall(function() return x and x:IsValid() and x:GetAddress() end)
    return ok and a or nil
end
local function own_one(find_all, cls, at)
    local got, seen = nil, {}
    for _, x in ipairs(find_all(cls) or {}) do
        local ok, outer = pcall(function() return addr(x:GetOuter()) end)
        local a = addr(x)
        if ok and outer == at and a and not seen[a] then
            if got then return nil end              -- (two of the race event's own: can't tell which is the stage's)
            got, seen[a] = x, true
        end
    end
    return got
end
function S.pick(ev, L, pc, find_all)
    local at = addr(ev)
    if not (at and L and pc) then return nil, "not a Rally Weekend stage" end
    local okc, cal = pcall(function() return L:GetRaceEventRaceSettingsRallyWeekendComponent(pc) end)
    if not (okc and addr(cal)) then return nil, "not a Rally Weekend stage" end
    local oko, outer = pcall(function() return addr(cal:GetOuter()) end)
    if not (oko and outer == at) then return nil, "the calendar isn't the stage's race event's" end
    local oki, idx = pcall(function() return L:GetRallyWeekendSubEventIndex(pc) end)
    local okn, n = pcall(function() return #cal.RallyWeekendCalendar.RallyWeekendSubEvents end)
    if not (oki and okn and type(idx) == "number" and type(n) == "number" and n > 0) then
        return nil, "no stage index / calendar"
    end
    if idx < 0 or idx >= n then return nil, string.format("stage %d of %d?", idx + 1, n) end
    if idx + 1 >= n then return nil, string.format("the last stage (%d of %d): the game ends the rally", idx + 1, n) end
    local data = own_one(find_all, "RaceEventRallyWeekendDataComponent", at)
    local evsnap = own_one(find_all, "RaceEventSnapshotComponent", at)
    if not (data and evsnap) then return nil, "the race event's own data / snapshot not found (or two)" end
    local okd, di = pcall(function() return data.RaceSubEventIndex end)
    if not (okd and di == idx) then
        return nil, string.format("the data's stage (%s) isn't the game's (%d)", tostring(di), idx)
    end
    return {data = data, cal = cal, evsnap = evsnap, idx = idx, n = n}
end

-- (only inside the game's UE4SS, whose Lua the DLL is built for: not in a test's interpreter)
local IN_GAME = _VERSION == "Lua 5.4" and type(FindAllOf) == "function" and type(StaticFindObject) == "function"
if not IN_GAME then
    S.why = "not in the game"
    S.tick = function() end
    return S
end

do
    local ok, okinit, why = pcall(init)
    S.ready = ok and okinit or false
    S.why = not ok and tostring(okinit) or (not okinit and why) or nil
    log(S.ready and "ready" or ("off: " .. tostring(S.why)))
    write_file({v = 2, ready = S.ready, why = S.why})
end

local function world_now()
    local ok, n = pcall(function() return UEHelpers.GetWorld():GetFullName() end)
    return ok and n or ""
end

-- {world, n, data, before, ga, step}: a save under way (between the store and its end: a frame or two)
local job = nil

local function start(world)
    local pc = UEHelpers.GetPlayerController()
    local ev = nil
    pcall(function() ev = UEHelpers.GetWorld().GameState.RaceEventManagerComponent.RaceEvent end)
    local L = StaticFindObject("/Script/acr.Default__RaceEventUtilsFunctionLibrary")
    local p, why = S.pick(ev, L, pc, FindAllOf)
    if not p then return why end
    local gsnap
    for _, x in ipairs(FindAllOf("RaceSnapshotComponent") or {}) do
        local ok, n = pcall(function() return x:GetFullName() end)
        if ok and n:find("PersistentLevel", 1, true) then gsnap = x end
    end
    if not gsnap then return "not a Rally Weekend stage" end
    local N, ga = S.N, gsnap:GetAddress()
    local ctx = N("read", ga + CTX, 8)
    if ctx and ctx ~= 0 and N("read", ctx + CTX_STATE, 1) ~= CTX_DONE then return "the game's snapshot is busy" end
    N("call", S.fn.store, ga, 0, 0, 0)
    job = {world = world, frames = 0, pc = pc, data = p.data, evsnap = p.evsnap, ev = ev, before = p.idx, ga = ga}
    return nil
end

local function finish()
    local N, j = S.N, job
    job = nil
    local ctx = N("read", j.ga + CTX, 8)
    if not (ctx and ctx ~= 0 and N("read", ctx + CTX_STATE, 1) == CTX_DONE) then
        log("the game's snapshot not stored after %d frames: no save", j.frames)
        return
    end
    -- (the stage moved on meanwhile, NEXT STAGE already: its index is the game's, not put back to this one's)
    local okb, now = pcall(function() return j.data.RaceSubEventIndex end)
    if not (okb and now == j.before) then
        log("SS%d: the stage index moved on before the save (%s): no save", j.before + 1, tostring(now))
        return
    end
    local ok, e = pcall(function()
        j.data.RaceSubEventIndex = j.before + 1
        j.evsnap:SetSnapshotFromGameState()
        local mgr = N("call", S.fn.manager, j.pc:GetAddress(), 0, 0, 0)
        if not mgr or mgr == 0 then error("no player data") end
        N("call", S.fn.to_profile, mgr, j.ev:GetAddress(), ALL_CONTEXTS, 0)
        N("call", S.fn.save, mgr, 0, 0, 0)
    end)
    pcall(function() j.data.RaceSubEventIndex = j.before end)
    if ok then
        log("SS%d: the game's NEXT STAGE save made on the results screen", j.before + 1)
        local t = _G.ACRDAILY_STOPSAVE_LAST or {}
        t.v, t.ready, t.why, t.at, t.world, t.index, t.done = 2, true, nil, os.time(), j.world, j.before, j.before + 1
        write_file(t)
    else
        log("SS%d: the save failed: %s", j.before + 1, tostring(e))
    end
end

-- the results screen reached (the car stopped, the game's results saved): asked by the hook below, run in the tick
local pending = nil
-- (the file's last word kept, for the results screen's time to go with it: v 2 says the app may wait for it)
local last = {v = 2, ready = S.ready, why = S.why}
_G.ACRDAILY_STOPSAVE_LAST = _G.ACRDAILY_STOPSAVE_LAST or last
_G.ACRDAILY_STOPSAVE_FLOW = function(name)
    if name == "FSM.Flow.ResultsHub" then
        pending = world_now()
        -- every stage's results screen, the last of a rally's and a daily's too: the app's "saving your official
        -- time" shows from here, where the time is saved, not from the line (the user, 29 Nov 2026)
        local t = _G.ACRDAILY_STOPSAVE_LAST
        t.v, t.results, t.rworld = 2, os.time(), pending
        write_file(t)
    end
end
if not rawget(_G, "ACRDAILY_STOPSAVE_HOOKED") then           -- (once a game: the hook calls the latest module's code)
    _G.ACRDAILY_STOPSAVE_HOOKED = true
    local ok, e = pcall(RegisterHook, "/Script/acr.PlayerFlowComponent:ClientExecuteFlow", function(self, name)
        local fn = rawget(_G, "ACRDAILY_STOPSAVE_FLOW")
        if not fn then return end
        local n = ""
        pcall(function() n = name:get():ToString() end)
        fn(n)
    end)
    if not ok then log("no hook on the game's flows: %s", tostring(e)) end
end

local done_for = nil              -- the stage (world) saved: once each
--- every frame (drive.lua finish_tick)
function S.tick()
    if job then
        job.frames = job.frames + 1
        local ctx = S.N("read", job.ga + CTX, 8)
        if (ctx and ctx ~= 0 and S.N("read", ctx + CTX_STATE, 1) == CTX_DONE) or job.frames > 120 then finish() end
        return
    end
    if not pending then return end
    local world = pending
    pending = nil
    if not S.ready or done_for == world or world ~= world_now() then return end
    if not rawget(_G, "ACRDAILY_OURS") or rawget(_G, "watching") then return end
    done_for = world
    local ok, why = pcall(start, world)
    if not ok then log("not saved: %s", tostring(why))
    elseif why then log("not saved: %s", why) end
end

return S
