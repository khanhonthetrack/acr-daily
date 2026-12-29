-- DRIVE inside the game (0.2): the app's set-up (a daily, a time trial, an event's rally) made in the running game
-- through the game's own calls, then the game goes to the Service Park: no save written, no restart, no key presses.
-- (Part of the ACR Daily mod: appui.lua starts it on the app's command and ticks it every frame.)
--
-- Probed in the game 20 Nov 2026 (docs/ingame-app.md, "DRIVE without restarting the game"):
--   PlayerRaceConfiguration:ServerSetRaceEventConfigurationId({DefaultRaceEventConfigurations, DefaultRally}) and
--   PlayerFlow:ServerExecuteFlow("FSM.Flow.SetupRaceEvent")      = RACING > RALLY > RALLY WEEKEND (its race event made)
--   RaceEventUtilsFunctionLibrary: SetRaceEventRallyWeekendCalendarPreset, AddDefaultedRallyWeekendSubEvent   calendar
--   the sub-event's own fields (Day, PreRaceZoneConfigurationId, WeatherOptions...)        written directly, read back
--   SelectRallyWeekendSubEvent(0)                                  the first stage's weather taken as the event's own
--   PlayerRaceConfiguration:ServerSetCar(id)                       the car, as the game's car pick does it
--   AutoSetTiresAllocationForLocalPlayerParticipant                J on the tyre screen
--   PlayerFlow:ServerExecuteFlow("FSM.Flow.StartRaceEvent")        CONFIRM AND START RALLY: to the Service Park
-- Never: a car id that isn't the game's (the game crashed loading the stage: 'eligible' says yes to anything), the
-- event's own WeatherOptions written (crashed once: the game copies the stage's with SelectRallyWeekendSubEvent).
--
-- setup (from the app, ingamedrive.py): {preset, car, stages = [{track, day, service, zone, weather, start, wet}],
--   rules = {respawn, damage, collisions, wear, failures, penalty, hardcore}, opponents, order,
--   tyres = {<compound row>: count} (optional: the game's own otherwise), livery = <livery name> (optional)}
-- Answers through tell("drive", "<n> ok" | "<n> error <why>" | "<n> step <what>").
local UEHelpers = require("UEHelpers")

local D = {}
local TAG = "[ACRDailyDrive] "
local function log(fmt, ...) print(TAG .. string.format(fmt, ...) .. "\n") end

local LIB = "/Script/acr.Default__RaceEventUtilsFunctionLibrary"
local WAIT_EVENT_S = 6.0          -- the Rally Weekend's race event made, at most this long after SetupRaceEvent
local WAIT_DIALOG_S = 15.0        -- the game's CONTINUE RALLY WEEKEND question up, at most this long (it loads the rally first)
-- the game's service parks a stage may have before it (DT_PreRaceZoneConfigurations; a stage's zone from the app)
local PARKS = {ServiceParkDefault = true, ServiceParkShort = true, ServiceParkLong = true}

local job = nil                   -- {n, setup, tell, step, at, t0}
local livery, livery_world, livery_at, livery_done = nil, nil, 0, 0   -- (dress(): the livery for the rally's stages)

local function lib()
    local l = StaticFindObject(LIB)
    if not (l and l:IsValid()) then error("no RaceEventUtilsFunctionLibrary") end
    return l
end

local function live(class)
    -- the live one: in a level or the engine's own objects (not a class default, not a blueprint's template)
    for _, x in ipairs(FindAllOf(class) or {}) do
        local ok, n = pcall(function() return x:GetFullName() end)
        if ok and x:IsValid() and not n:find("Default__", 1, true) and
           (n:find("PersistentLevel", 1, true) or n:find("/Engine/Transient", 1, true)) then
            return x
        end
    end
    return nil
end

local function in_main_menu()
    -- the game's main menu up (the live WB_MainMenu, in the menu's level)
    local ok, world = pcall(UEHelpers.GetWorld)
    local level = ok and world and world:IsValid() and world:GetFullName() or ""
    return live("WB_MainMenu_C") ~= nil and level:find("MainMenu", 1, true) ~= nil
end

local function fail(why)
    log("DRIVE %s: %s", tostring(job and job.n), why)
    if job then job.tell("drive", string.format("%s error %s", job.n, why)) end
    job = nil
end

local function step_said(what)
    -- (in the log too: after a crash of the game, how far the set-up had come; report #765's log said nothing of it)
    log("DRIVE %s: %s done", tostring(job and job.n), tostring(what))
    if job then job.tell("drive", string.format("%s step %s", job.n, what)) end
end

-- the steps, each run once on its own frame; one returns true when done, false to be run again next frame (waiting)
local steps = {}

steps[1] = function(t)
    if not in_main_menu() then error("not in the game's main menu") end
    local cfg = live("PlayerRaceConfigurationComponent")
    local flow = live("PlayerFlowComponent")
    if not (cfg and flow) then error("the game's menu isn't ready") end
    cfg:ServerSetRaceEventConfigurationId({Table = FName("DefaultRaceEventConfigurations"), Row = FName("DefaultRally")})
    flow:ServerExecuteFlow(FName("FSM.Flow.SetupRaceEvent"))
    step_said("rally weekend")
    return true
end

steps[2] = function(t)
    -- wait for the Rally Weekend's race event and its settings
    local L = lib()
    local pc = UEHelpers.GetPlayerController()
    local ev = L:GetRaceEvent(pc)
    local ok = ev and ev:IsValid() and L:GetRaceEventConfigurationId(pc):ToString() == "DefaultRally"
    local c = ok and L:GetRaceEventRaceSettingsRallyWeekendComponent(pc)
    if not (c and c:IsValid()) then
        if t - job.at > WAIT_EVENT_S then error("the game's Rally Weekend didn't come up") end
        return false
    end
    -- (not IsRallyInProgress: it is true for any Rally Weekend set up in the menu, a save with none in progress too,
    -- seen 20 Nov 2026. A rally of the player's in progress is the app's to see, in the save: ingamedrive.ready)
    return true
end

-- The stages of a set-up with no row in the stage table the game itself has loaded: setting a rally up on one crashes the
-- game as it picks the tyres (what report #765's crashes look like: every Continental test, 24-25 Dec 2026). The app looks
-- in the mods' files before it asks (remix.table_without); this is what the game really has, whichever container won.
-- -> the first such stage, or nil (all there, or the table can't be read: as before). Only a remixed or licence stage is
-- refused for it: their row is named as the stage's id is; any other is only noted in the log.
local VARIANTS = "/Game/Data/Database/Main/TrackSelection/DT_TracksVariants.DT_TracksVariants"
local GAME_ROW = "weless4hafrensouthfullforward"         -- (a stage of the game's own, spelled so: with it, the table is a whole one)
local function without_row(stages)
    local have, n = {}, 0
    pcall(function()
        local dt = StaticFindObject(VARIANTS)
        if not (dt and dt:IsValid()) then return end
        dt:ForEachRow(function(name)
            local nm = type(name) == "string" and name or nil
            if not nm then pcall(function() nm = name:ToString() end) end
            if nm then have[nm:lower()], n = true, n + 1 end
        end)
    end)
    if not have[GAME_ROW] then log("the game's stage table not read (%d rows)", n) return nil end
    for _, st in ipairs(stages) do
        local id = tostring(st.track)
        if not have[id:lower()] then
            log("no row for %s in the game's stage table (%d rows)", id, n)
            if id:match("^SG%d+L%d") or id:match("^SGN%x%x%x%x%x%x%x%x") then return id end
        end
    end
    return nil
end
D._without_row = without_row                             -- (tests: test_mod_snapshot.lua)

steps[3] = function(t)
    local s = job.setup
    local lost = without_row(s.stages)
    if lost then error("no stage row " .. lost, 0) end
    local L = lib()
    local pc = UEHelpers.GetPlayerController()
    L:SetRaceEventRallyWeekendCalendarPreset(pc, FName(s.preset))
    for k, st in ipairs(s.stages) do
        L:AddDefaultedRallyWeekendSubEvent(pc, FName(st.track), k == 1, not st.service, k - 1, false)
    end
    local c = L:GetRaceEventRaceSettingsRallyWeekendComponent(pc)
    local subs = c.RallyWeekendCalendar.RallyWeekendSubEvents
    if #subs ~= #s.stages then error(string.format("the calendar holds %d stages, not %d", #subs, #s.stages)) end
    for k, st in ipairs(s.stages) do
        local sub = subs[k]
        if sub.TrackId:ToString():lower() ~= st.track:lower() then
            error(string.format("stage %d is %s, not %s", k, sub.TrackId:ToString(), st.track))
        end
        sub.Day = st.day
        -- (the service park's kind, the app's rallyweekend.ZONES: Default 60 min of repairs, Short 30, Long 90)
        local park = PARKS[st.zone] and st.zone or "ServiceParkDefault"
        sub.PreRaceZoneConfigurationId = FName(st.service and park or "NoZone")
        local w = sub.WeatherOptions
        local dyn = type(st.dynamic) == "table" and st.dynamic or nil
        w.Preset.WeatherType = st.weather
        w.Preset.bRandom = false
        w.TargetPreset.WeatherType = dyn and dyn.to or st.weather
        w.TargetPreset.bRandom = false
        -- dynamic weather (an event's "turns to"): the game makes the stage's whole weather sequence from the seed as it
        -- loads (the same seed, the same sequence: probed 29 Nov 2026); it moves only with the time of day, so the time
        -- runs at 1x there, held by weather_hold until the stage clock starts
        w.bDynamicWeather = dyn ~= nil
        if dyn then
            w.Seed = math.floor(dyn.seed)
            -- (when the weather it turns to should come, seconds into the run: weather_hold; global, as the module's
            -- hooks and ticks may be a newer copy's)
            _G.ACRDAILY_WEATHER_ARRIVE = rawget(_G, "ACRDAILY_WEATHER_ARRIVE") or {}
            _G.ACRDAILY_WEATHER_ARRIVE[st.track:lower()] = tonumber(dyn.arrive) or 120
            w.TargetWeatherProbability = 2   -- (the menu's highest that was tried: 0.8 in the game's own parameters)
        end
        w.StartingTime.TimeSeconds = st.start + 0.0
        w.TimeSpeed = dyn and 1 or 0         -- time stands still: the same light for everyone (1x with dynamic weather)
        w.StartingWetness = (st.wet or 0) + 0.0
        w.StartingAccumulatedSnow = (st.snow or 0) + 0.0   -- (an event's road: 0 to 1)
        w.StartingGripLevel = 4              -- optimal
    end
    local cal = c.RallyWeekendCalendar
    cal.bIsCustomPreset = true
    -- read back
    for k, st in ipairs(s.stages) do
        local sub = c.RallyWeekendCalendar.RallyWeekendSubEvents[k]
        local w = sub.WeatherOptions
        if sub.Day ~= st.day or w.Preset.WeatherType ~= st.weather or math.abs(w.StartingTime.TimeSeconds - st.start) > 1 then
            error(string.format("stage %d didn't take its day / weather / time", k))
        end
    end
    L:SelectRallyWeekendSubEvent(pc, 0)
    if not L:IsRaceEventConsistent(pc) then error("the game says the calendar isn't consistent") end
    step_said("calendar")
    return true
end

-- the rules (the daily's / the event's) on the race event's settings in the game's menu, read back (error if they
-- didn't take). Used by DRIVE (a new rally) and by CONTINUE (a rally in progress, before RESUME: whatever was changed
-- in the game's menus since, it goes on with the event's rules; the user, 25 Nov 2026)
local function put_rules(r)
    local L = lib()
    local pc = UEHelpers.GetPlayerController()
    local set = L:GetRaceEventRaceSettingsComponent(pc)
    if not (set and set:IsValid()) then error("no race settings") end
    local o = set.RaceOptions
    o.Respawn.ManualRespawn = r.respawn
    o.CarDamage.bDamagesEnabled = r.damage == 1
    o.CarDamage.Collisions = r.collisions
    o.CarDamage.Wear = r.wear
    o.CarDamage.MechanicalFailures = r.failures
    set.RacePenaltyOptions.RacePenalty = r.penalty
    set.HardCoreOptions.bHardCore = r.hardcore == 1
    local s2 = L:GetRaceEventRaceSettingsComponent(pc)
    local o2 = s2.RaceOptions
    local d = o2.CarDamage
    local got = string.format("%d%d%d%d%d%d%d", o2.Respawn.ManualRespawn, d.bDamagesEnabled and 1 or 0, d.Collisions, d.Wear,
                              d.MechanicalFailures, s2.RacePenaltyOptions.RacePenalty, s2.HardCoreOptions.bHardCore and 1 or 0)
    local want = string.format("%d%d%d%d%d%d%d", r.respawn, r.damage, r.collisions, r.wear, r.failures, r.penalty,
                               r.hardcore == 1 and 1 or 0)
    if got ~= want then error("the rules didn't take: " .. got .. " not " .. want) end
end

steps[4] = function(t)
    local r, s = job.setup.rules or {}, job.setup
    local L = lib()
    local pc = UEHelpers.GetPlayerController()
    put_rules(r)
    L:GetRaceEventRaceSettingsComponent(pc).AIOptions.NumOfOpponents = s.opponents or 1
    local rally = L:GetRaceEventRaceSettingsRallyComponent(pc)
    rally.RunningOrderOptions.RunningOrderType = s.order_type or 1   -- custom
    rally.RunningOrderOptions.RunningOrder = s.order or 1             -- first on the road
    step_said("rules")
    return true
end

steps[5] = function(t)
    live("PlayerRaceConfigurationComponent"):ServerSetCar(FName(job.setup.car))
    step_said("car")
    -- (the livery picked, setup.livery: the car's official one's name, or "usergen_<folder>" for one in
    -- Documents\My Games\acr\Liveries\<car>: put on the car in each stage's level, dress() below. The garage's own
    -- pick for the car is left as it is)
    return true
end

-- The tyres: the game's own allocation first (J on its tyre screen: every compound the rally allows, its total), then
-- the player's counts (setup.tyres = {<compound row>: n}) written over it in place when they fit: only compounds the
-- game offers, adding up to its total (the map can't be passed from Lua: probed 21 Nov 2026). Otherwise the game's own
-- stays, and the answer says so.
local function own_participant_data()
    -- the race event's own list of who is in it. A search finds the race before's too (every one of the player's is called
    -- LOCAL_PLAYER, and the game deletes the old one some moments into the menu): the tyres picked went to that one, "ok" said,
    -- and the rally had the game's own (issue #184, winter tyres asked for in Monte Carlo; seen in the game 29 Dec 2026)
    local pc = UEHelpers.GetPlayerController()
    local want = pc.PlayerState.ParticipantId:ToString()
    local okp, mine = pcall(function()
        local ev = lib():GetRaceEvent(pc)
        if not (ev and ev:IsValid()) then return nil end
        local all = ev.Participants
        for i = 1, #all do
            local o = all[i]
            if o and o:IsValid() and o.ID:ToString() == want then return o.RaceParticipantData end
        end
    end)
    if okp and mine then return mine end
    log("the race event doesn't say who drives it (%s): searched for", okp and "not in its list" or tostring(mine))
    for _, o in ipairs(FindAllOf("BC_RaceParticipant_C") or {}) do
        local ok, id = pcall(function() return o.ID:ToString() end)
        if ok and id == want then return o.RaceParticipantData end
    end
    return nil
end

local function chosen_tyres(wanted)
    local d = own_participant_data()
    if not d then return "no participant" end
    local ta = d.TiresAllocation
    local m = ta.Compounds
    local have, total, use, missing = {}, 0, {}, {}
    m:ForEach(function(k, v) have[k:get().Row:ToString()] = true end)
    for row, n in pairs(wanted) do                  -- (a compound this rally doesn't offer: left out, the rest kept)
        if have[row] then use[row], total = n, total + n else missing[#missing + 1] = row end
    end
    if total <= 0 then return "no tyres of this rally" .. (#missing > 0 and (": " .. table.concat(missing, ", ")) or "") end
    if #missing > 0 then log("tyres: not in this rally, left out: %s", table.concat(missing, ", ")) end
    wanted = use
    -- (the app counts out of the rally's own total, 16 / 24 / 36 by its days; any other total gets the same shares,
    -- the largest remainders rounded up)
    local scaled, given, rest = {}, 0, {}
    for row, n in pairs(wanted) do
        local x = n * ta.Count / total
        scaled[row] = math.floor(x)
        given = given + scaled[row]
        rest[#rest + 1] = {row = row, r = x - scaled[row]}
    end
    table.sort(rest, function(a, b) return a.r > b.r end)
    for i = 1, ta.Count - given do scaled[rest[(i - 1) % #rest + 1].row] = scaled[rest[(i - 1) % #rest + 1].row] + 1 end
    m:ForEach(function(k, v) v:set(scaled[k:get().Row:ToString()] or 0) end)
    live("PlayerRaceConfigurationComponent"):ServerSetTiresAllocation(ta)
    -- (read back from the race: what it really has, never "ok" for what it hasn't)
    local now = own_participant_data()
    local wrong = now == nil and "no participant" or nil
    if now then
        now.TiresAllocation.Compounds:ForEach(function(k, v)
            local row, n = k:get().Row:ToString(), v:get()
            if n ~= (scaled[row] or 0) then wrong = string.format("%s is %s, not %d", row, tostring(n), scaled[row] or 0) end
        end)
    end
    return wrong and ("the tyres didn't take: " .. wrong) or nil
end
D._chosen_tyres = chosen_tyres                           -- (tests: test_mod_tyres.lua)

-- The tyres picked for an event the app set up in the game's SAVE (the game closed at DRIVE: no in-game DRIVE to give
-- them), put on as the game starts that rally (its START RALLY: the flow StartRaceEvent), as DRIVE puts them on: the
-- tyres a rally has are made from its allocation as it starts, and changed after that they don't come (probed 29 Nov
-- 2026: the allocation rewritten at the Service Park, the car kept its tyres, the tyre screen's AUTOMATIC too). The
-- app's ingame-tyres.txt (ingamedrive.pending_tyres): "ACRTYRES 1 <at> <car> <track: the rally's first stage>
-- <row>=<n> ..."; used once.
local TYRES_FILE = (os.getenv("APPDATA") or ".") .. "\\ACR Daily\\ingame-tyres.txt"
local TYRES_FRESH_S = 6 * 3600
local function pending_tyres()
    local h = io.open(TYRES_FILE, "rb")
    if not h then return end
    local text = h:read("a") or ""
    h:close()
    local at, car_, track_, rest = text:match("^ACRTYRES 1 (%d+) (%S+) (%S+)%s*(.-)%s*$")
    local p = {at = tonumber(at), car = car_, track = track_, tyres = {}}
    for row, n in (rest or ""):gmatch("([%w_]+)=(%d+)") do p.tyres[row] = tonumber(n) end
    if not at or not next(p.tyres) then os.remove(TYRES_FILE) return end
    if os.time() - p.at > TYRES_FRESH_S then os.remove(TYRES_FILE) return end
    local L, pc = lib(), UEHelpers.GetPlayerController()
    local okt, track = pcall(function()
        return L:GetRaceEventRaceSettingsRallyWeekendComponent(pc).RallyWeekendCalendar.RallyWeekendSubEvents[1].TrackId:ToString()
    end)
    local d = own_participant_data()
    local car = d and d.CarId:ToString() or ""
    if not okt or track:lower() ~= tostring(p.track or ""):lower() or car:lower() ~= tostring(p.car or ""):lower() then
        log("tyres: the rally starting (%s, %s) isn't the one they were picked for (%s, %s)", tostring(track), car,
            tostring(p.track), tostring(p.car))
        return                                      -- (kept: another rally first, theirs maybe after)
    end
    os.remove(TYRES_FILE)
    local why = chosen_tyres(p.tyres)
    log("tyres: picked ones put on at the start: %s", why or "ok")
end

-- A car that starts broken (CAREER > LICENCES: a few tests start with the car already damaged, the user 7 Dec 2026),
-- for a rally the app set up in the game's SAVE (the game closed at DRIVE) or started again from the game's menus (START
-- RALLY for another go): the app's ingame-startdamage.txt (ingamedrive.pending_damage): "ACRDAMAGE 1 <at> <car> <track:
-- the rally's first stage> <part>=<life points> ...". Not used up: every start of that rally (its car, its first stage)
-- while it is fresh gets the same broken car, put on on the start line as for a car carried over (restore_damage).
local START_DAMAGE_FILE = (os.getenv("APPDATA") or ".") .. "\\ACR Daily\\ingame-startdamage.txt"
local START_DAMAGE_FRESH_S = 12 * 3600
local function parse_start_damage(text)
    local at, car_, track_, rest = tostring(text or ""):match("^ACRDAMAGE 1 (%d+) (%S+) (%S+)%s*(.-)%s*$")
    if not at then return nil end
    -- ("park": a CAREER car's damage from its last rally, put on at SS1's Service Park where it can be repaired)
    local p = {at = tonumber(at), car = car_, track = track_, parts = {}, park = (rest or "") == "park" or (rest or ""):match("^park%s") ~= nil}
    for part, lp in (rest or ""):gmatch("([%w_]+)=([%d%.]+)") do p.parts[part] = math.max(0, math.min(100, tonumber(lp) or 100)) end
    if not next(p.parts) then return nil end
    return p
end
D._parse_start_damage = parse_start_damage               -- (tests: test_mod_snapshot.lua)
local function pending_damage()
    local h = io.open(START_DAMAGE_FILE, "rb")
    if not h then return end
    local text = h:read("a") or ""
    h:close()
    local p = parse_start_damage(text)
    if not p or os.time() - p.at > START_DAMAGE_FRESH_S then os.remove(START_DAMAGE_FILE) return end
    local L, pc = lib(), UEHelpers.GetPlayerController()
    local okt, track = pcall(function()
        return L:GetRaceEventRaceSettingsRallyWeekendComponent(pc).RallyWeekendCalendar.RallyWeekendSubEvents[1].TrackId:ToString()
    end)
    local okd, d = pcall(own_participant_data)
    local car = okd and d and d.CarId:ToString() or ""
    if car ~= "" and car:lower() ~= tostring(p.car):lower() then return end
    -- (a Single Rally Stage, CAREER > LICENCES since 11 Dec 2026, has no Rally Weekend calendar to read the stage from:
    -- its damage waits for its own level, d.world, the stage's id starting with the level's name; 12 Dec 2026, C5's
    -- engine never broken)
    local single = not okt or track:lower() ~= tostring(p.track):lower()
    if not single and car == "" then return end
    car_damage = {parts = p.parts, n = "start", at = os.clock(), index = (not single) and 0 or nil, line_only = not p.park,
                  world = single and tostring(p.track) or nil,
                  tell = function(_, line) log("damage at the start: %s", tostring(line)) end}
    log("damage at the start: the car starts broken (%s, %s)", single and (tostring(p.track) .. ", single stage") or track,
        car ~= "" and car or tostring(p.car))
end

_G.ACRDAILY_FLOW_ON = function(name)
    -- (RESTART after a finish: the car at the line is the finished run's. Left, the game's store of the new start was given
    -- it, and the restart after that one came with a wreck: seen in the game 17 Dec 2026)
    if name == "FSM.Flow.Restart" and rawget(_G, "ACRDAILY_FINISH") then
        _G.ACRDAILY_FINISH = nil
        log("restart: the car at the last finish line let go")
    end
    if name ~= "FSM.Flow.StartRaceEvent" or job then return end   -- (DRIVE puts its own on: steps[6] and 7)
    local ok, e = pcall(pending_tyres)
    if not ok then log("tyres: %s", tostring(e)) end
    local okd, ed = pcall(pending_damage)
    if not okd then log("damage at the start: %s", tostring(ed)) end
end
if not rawget(_G, "ACRDAILY_FLOW_HOOKED") then             -- (once a game: the hook calls the latest module's code)
    _G.ACRDAILY_FLOW_HOOKED = true
    local ok, e = pcall(RegisterHook, "/Script/acr.PlayerFlowComponent:ServerExecuteFlow", function(self, flow)
        local fn = rawget(_G, "ACRDAILY_FLOW_ON")
        if fn then
            local okn, name = pcall(function() return flow:get():ToString() end)
            if okn then fn(name) end
        end
    end)
    if not ok then log("tyres: no hook on the game's flows: %s", tostring(e)) end
end

steps[6] = function(t)
    local L = lib()
    local pc = UEHelpers.GetPlayerController()
    L:AutoSetTiresAllocationForLocalPlayerParticipant(pc)
    if not L:HasTiresAllocatedForLocalPlayerParticipant(pc) then error("no tyres allocated") end
    if type(job.setup.tyres) == "table" and next(job.setup.tyres) then
        local ok, why = pcall(chosen_tyres, job.setup.tyres)
        if ok and why == nil then
            step_said("tyres chosen")
        else
            L:AutoSetTiresAllocationForLocalPlayerParticipant(pc)      -- (the game's own again: whatever was half done)
            step_said("tyres auto " .. tostring(why))
        end
    end
    if not L:IsRaceEventConsistent(pc) then error("the game says the rally isn't consistent") end
    step_said("tyres")
    return true
end

steps[7] = function(t)
    live("PlayerFlowComponent"):ServerExecuteFlow(FName("FSM.Flow.StartRaceEvent"))
    log("DRIVE %s: started (%s, %s, %d stages)", tostring(job.n), job.setup.preset, job.setup.car, #job.setup.stages)
    -- (the car as it finished the stage before: restore below; whole = the whole car the mod kept at that finish line
    -- (FINISH_FILE, as the app kept it), damage = its parts' life points, all the server keeps)
    local whole = type(job.setup.whole) == "table" and type(job.setup.whole.car) == "table" and job.setup.whole or nil
    if type(job.setup.damage) == "table" or whole then
        -- (park: the calendar opens with a Service Park, the car's damage goes on there only: damage_where)
        local first = type(job.setup.stages) == "table" and job.setup.stages[1] or nil
        car_damage = {parts = type(job.setup.damage) == "table" and job.setup.damage or nil, whole = whole, n = job.n,
                      tell = job.tell, at = t, index = 0, line_only = job.setup.damageOnLine == true,
                      park = type(first) == "table" and first.service and true or nil}
    end
    -- (a setup the driver picked for this car and stage, SETUPS: put on the car once it is there, setup_preload)
    local cs = job.setup.carSetup
    -- (not with a carried car that brings the setup it finished the stage before with; one on to another surface comes
    -- without: leagues.carried_car)
    if type(cs) == "table" and type(cs.by) == "table" and not (whole and type(whole.setup) == "table") then car_setup = {data = cs, n = job.n, at = t} end
    job.tell("drive", string.format("%s ok", job.n))
    job = nil
    return true
end

-- After a crash of the game past a finish line (the stage counted from its finish-line time, the rally set up again
-- from the next stage: setup.damage), the car as it was at that line put on the next stage's car before it starts (the
-- user, 24 Nov 2026; a NEXT STAGE in the running game needs none of this: the game carries the car itself, given the
-- car at the line: "the whole car at the finish line" below). parts = {<part> = <life points>} as the app read them at
-- that finish (main.lua write_damage): every other part is put back to 100. The tyres come new (not kept by the server).
-- How (probed in the game 24 Nov 2026): each part's LifePoints written, then the player's repairs component makes its
-- plans again and applies the selected one, empty (nothing repaired, no time, no penalty): the game sets every part's
-- state from its life points, as it does at a Service Park (engine 35 -> state 3, radiator 25 -> 3, suspension 50 -> 2;
-- back to 100 -> 0). Written alone, the life points stay but the states don't. It works on the start line (no Service
-- Park needed) and at a Service Park (before the player repairs anything: their repairs then go on top). Never after
-- that Service Park (damage_where).
car_damage = nil                 -- {parts, n, tell, at, index (the calendar's stage it is for, or nil), park, park_seen}
car_setup = nil                  -- {data, n, at, seen, seen_t}: a picked setup waiting for the car (setup_preload)
local DAMAGE_WAIT_S = 2.0        -- the new car this long before it is touched (it is being made)
local DAMAGE_GIVE_UP_S = 1800    -- no next stage by then: not done
local CAR_STILL_KMH = 2.0        -- on the start line, the car still standing (before it drives to the start)

local UTIL_ = nil
local function sub_index()
    local ok, i = pcall(function()
        UTIL_ = (UTIL_ and UTIL_:IsValid()) and UTIL_ or StaticFindObject(LIB)
        return UTIL_:GetRallyWeekendSubEventIndex(UEHelpers.GetPlayerController())
    end)
    return ok and i or nil
end

local load_whole                  -- (below, "the whole car at the finish line": the game's own snapshot load)

-- A part's state (its damage level: what the Service Park's repair screen shows, "Normal condition", "Light damage",
-- "Heavy damage"..., and what its repairs cost) from its life points, as the game sets it: the part's own list of
-- states (OverriddenData.States, each with a threshold, a fraction of its full life) and its State = the place
-- (0-based) of the last one whose threshold its life fraction is at or below, compared in single precision. Checked in
-- the game 27 Nov 2026 on a Service Park reached the game's own way: Engine 35 -> 3, Radiator 25 -> 3, Bodywork 40 ->
-- 2, suspension 50 -> 2, windscreen 60 -> 2, 100 and 99.6 -> 0, all 27 parts. Written alone, life points left every
-- state at 0 and the repair screen said "Normal condition" everywhere (the user, 26 Nov 2026).
local function f32(x) return string.unpack("<f", string.pack("<f", x)) end
local function state_of(life, full, thresholds)
    local frac = f32(life / (full > 0 and full or 100))
    local s = 0
    for i, t in ipairs(thresholds) do
        if frac <= f32(t) then s = i - 1 end
    end
    return s
end
D._state_of = state_of                                   -- (tests: test_mod_snapshot.lua)

local function set_state(p)
    local od = p.OverriddenData
    local list, ts = od.States, {}
    for i = 1, #list do ts[i] = list[i].Threshold end
    if #ts == 0 then error("no states") end
    p.State = state_of(p.LifePoints, od.LifePoints, ts)
end

-- Where the carried damage may go on (issue #108, the user, 11 Dec 2026: a car repaired at the Service Park got its
-- engine and radiator damage back at the first knock on the stage after it). Life points written on a stage's car go
-- in silently, past the game's hand-over: the game acts on them at the car's next damage. So, with a Service Park
-- first (d.park) only on the park's car, before the player repairs: a stage's car reached after it is never touched
-- (the repairs made there stand; skipped, none were owed: the park could have repaired it all). Without one, only on
-- the start line, never once the stage clock runs. -> "put", "wait" or "drop" (with why)
local function damage_where(d, at_park, running)
    if at_park then
        d.park_seen = true
        return "put"
    end
    if d.park then
        if d.park_seen then return "drop", "the Service Park was left first" end
        return "wait"
    end
    if running then return "drop", "the stage had started" end
    return "put"
end
D._damage_where = damage_where                           -- (tests: test_mod_snapshot.lua)

local function stage_clock_running()
    local ok, rt = pcall(function()
        local rs = UEHelpers.GetPlayerController().PlayerState.RaceStateData
        return rs.bRaceTimeValid and rs.RaceTime or 0
    end)
    return ok and rt > 0
end

local function restore_damage(t)
    local d = car_damage
    if not d then return end
    if t - d.at > DAMAGE_GIVE_UP_S then
        car_damage = nil
        d.tell("drive", string.format("%s damage none: no next stage came", d.n))
        return
    end
    local okw, w = pcall(UEHelpers.GetWorld)
    local name = okw and w and w:IsValid() and w:GetFullName() or ""
    if name == "" or name:find("MainMenu", 1, true) then
        d.seen = nil
        return
    end
    if d.world then                                      -- (a single stage's: only on its own level)
        local lvl = name:match("([%w_]+)$") or ""
        if lvl == "" or d.world:lower():find(lvl:lower(), 1, true) ~= 1 then
            return                                       -- (another level, a loading one: wait; DAMAGE_GIVE_UP_S drops it)
        end
    end
    local pc = UEHelpers.GetPlayerController()
    local pawn = pc and pc.Pawn
    if not (pawn and pawn:IsValid()) then return end
    local at = pawn:GetAddress()
    local at_park = pawn:GetClass():GetFName():ToString():find("ServicePark", 1, true) ~= nil
    if at_park and d.line_only then                      -- (a car that starts broken: not at the park, to be repaired)
        d.seen = nil
        return
    end
    if not at_park then
        local ok, c = pcall(function() return pawn.CarDamage end)
        if not (ok and c and c.IsValid and c:IsValid()) then return end   -- (not a car: a camera, a menu)
    end
    local where, why = damage_where(d, at_park, not at_park and stage_clock_running())
    if where == "wait" then return end
    if where == "drop" then
        car_damage = nil
        log("DRIVE %s: the car's damage not put on: %s", tostring(d.n), why)
        d.tell("drive", string.format("%s damage none: %s", d.n, why))
        return
    end
    if not at_park then
        local okv, v = pcall(function() return pawn:GetVelocity() end)
        if okv and v and math.sqrt(v.X * v.X + v.Y * v.Y) * 0.036 > CAR_STILL_KMH then
            if not d.moving then
                d.moving = true
                log("DRIVE %s: the car moved before its damage was put on", tostring(d.n))
            end
            return
        end
    end
    if d.index ~= nil then                               -- (only the stage it is for)
        local i = sub_index()
        if i ~= nil and i ~= d.index then return end
    end
    -- the same pawn (the stage's car, or the Service Park's camera) this long first: the level settled, its car made.
    -- Only then are objects looked up (a lookup through every object while a level is being taken down can meet one
    -- half gone: the game crashed so, 26 Nov 2026)
    if d.seen ~= at then
        d.seen, d.seen_t = at, t
        return
    end
    if t - d.seen_t < DAMAGE_WAIT_S then return end
    local comp = nil
    if at_park then                                      -- (the Service Park: its car isn't the player's pawn)
        for _, c in ipairs(FindAllOf("CarDamageComponent") or {}) do
            local ok, n = pcall(function() return c:GetFullName() end)
            if ok and n:find("PersistentLevel", 1, true) and not n:find("Default__", 1, true) then comp = comp or c end
        end
    else
        comp = pawn.CarDamage
    end
    if not comp then return end
    local count = 0
    pcall(function() comp.NamedParts:ForEach(function() count = count + 1 end) end)
    if count < 5 then return end
    -- the whole car first, the game's own way (its snapshot of the car loaded, as the next stage of a Rally Weekend
    -- loads the one it stored: body, panels come off, scratches and dirt, lights, wear, tyres): then the parts' life
    -- points below as well, for the Service Park's repairs (its repair screen reads the park car's own parts)
    local whole = "none"
    if d.whole and load_whole then
        local okl, got = pcall(load_whole, pc, d.whole)
        whole = okl and got or ("failed " .. tostring(got))
    end
    local want = {}
    local parts = d.parts
    if not parts and d.whole then                        -- (the whole car's parts: 0-1 in the snapshot)
        parts = {}
        local by = d.whole.car.CarDamage and d.whole.car.CarDamage.PartsStates and d.whole.car.CarDamage.PartsStates.by
        for k, v in pairs(type(by) == "table" and by or {}) do
            if type(v) == "table" and type(v.LifePoints) == "number" then parts[k] = v.LifePoints * 100.0 end
        end
    end
    for k, v in pairs(parts or {}) do
        if type(k) == "string" and type(v) == "number" then want[k:lower()] = math.max(0, math.min(100, v)) end
    end
    local set, missed, staged = 0, 0, 0
    comp.NamedParts:ForEach(function(k, v)
        local id = k:get():ToString():lower()            -- (the same part's name differs in case between levels)
        local lp = want[id] or 100
        local p = v:get()
        local ok = pcall(function() p.LifePoints = lp + 0.0 end)
        if ok and math.abs(p.LifePoints - lp) < 0.05 then set = set + 1 else missed = missed + 1 end
        if pcall(set_state, p) then staged = staged + 1 end
        want[id] = nil
    end)
    for _ in pairs(want) do missed = missed + 1 end
    -- the repairs plans made again from the states (the Service Park's repair screen and its costs)
    local states = string.format("%d", staged)
    local okr = pcall(function() pc.PlayerCarRepairs:GenerateRepairsPlans() end)
    if not okr then states = states .. " plans failed" end
    car_damage = nil
    log("DRIVE %s: the car as it finished put on (%s): whole car %s; %d parts%s; states %s", tostring(d.n),
        at_park and "Service Park" or "start line", whole, set, missed > 0 and (", " .. missed .. " not") or "", states)
    -- ("<n> damage <set> <missed> <park|line> <states>" as before, then the whole car's answer: older apps read the first)
    d.tell("drive", string.format("%s damage %d %d %s %s %s", d.n, set, missed, at_park and "park" or "line", states,
                                  (tostring(whole):gsub("%s+", "_"))))
end

-- CONTINUE (a rally of the player's in progress in the game: an event's, set up before): the game's own way back into
-- it, its buttons pressed from here as the player would (probed 21 Nov 2026). The flow "ResumeRaceEvent" alone, sent
-- with no menu screen, started the default calendar instead (Wales, not the rally in progress: the menu loads the rally
-- from the save as its RALLY WEEKEND screen opens). So: the RACING page's RALLY tile, the RALLY page's RALLY WEEKEND
-- tile (its second), and the game's own question CONTINUE RALLY WEEKEND: RESUME (its first button). Buttons found by
-- their class and place, never their words (the game's language). Each pressed with HandleButtonClicked, as a click.
local function transient(class)
    local out = {}
    for _, x in ipairs(FindAllOf(class) or {}) do
        local ok, n = pcall(function() return x:GetFullName() end)
        if ok and x:IsValid() and n:find("/Engine/Transient", 1, true) and not n:find("Default__", 1, true) then
            out[#out + 1] = x
        end
    end
    return out
end

local function visible(list)
    local out = {}
    for _, b in ipairs(list) do
        local ok, v = pcall(function() return b:IsVisible() end)
        if ok and v then out[#out + 1] = b end
    end
    return out
end

local function press(b, what)
    b:HandleButtonClicked()
    step_said(what)
    return true
end

local PANEL_, CONTENT_ = nil, nil
local function find(root, name)
    PANEL_ = PANEL_ or StaticFindObject("/Script/UMG.PanelWidget")
    CONTENT_ = CONTENT_ or StaticFindObject("/Script/UMG.ContentWidget")
    local hit
    local function walk(w, d)
        if hit or d > 12 or not (w and w:IsValid()) then return end
        if w:GetFName():ToString() == name then hit = w return end
        if w:IsA(PANEL_) then
            for i = 0, w:GetChildrenCount() - 1 do walk(w:GetChildAt(i), d + 1) end
        elseif w:IsA(CONTENT_) then
            local ok, ch = pcall(function() return w:GetContent() end)
            if ok then walk(ch, d + 1) end
        end
    end
    walk(root, 0)
    return hit
end

local resume_steps = {
    function(t)                                  -- RACING's RALLY tile (the switcher's second page)
        if not in_main_menu() then error("not in the game's main menu") end
        local sel = transient("WB_SelectWidget_C")[1]
        if not sel then error("the game's menu isn't ready") end
        local sw = find(sel.WidgetTree.RootWidget, "OptionSwitcher")
        local racing = sw and sw:GetChildAt(1)
        local slot = racing and find(racing.WidgetTree.RootWidget, "RallyContainer")
        local tile = slot and slot:GetContent() and slot:GetContent():GetContent()
        if not (tile and tile:IsValid()) then error("no RALLY tile in the game's menu") end
        return press(tile, "rally")
    end,
    function(t)                                  -- the RALLY page's second tile: RALLY WEEKEND
        local subs = visible(transient("WB_SubSelectionButton_C"))
        if #subs < 2 then
            if t - job.at > WAIT_EVENT_S then error("the game's RALLY page didn't come up") end
            return false
        end
        return press(subs[2], "rally weekend")
    end,
    function(t)                                  -- its question CONTINUE RALLY WEEKEND: RESUME (its confirm button; CREATE
        local btns = visible(transient("WB_ConfirmationButton_C"))   -- NEW is another kind), or none: no rally
        local asked = #visible(transient("WB_DialogConfirm_C")) > 0
        if #btns < 1 or not asked then
            if t - job.at > WAIT_DIALOG_S then error("no rally in progress in the game") end
            return false
        end
        -- the event's rules on the rally the menu loaded (its RALLY WEEKEND screen loads it from the save), before it
        -- goes on: a setting changed in the game's menus since DRIVE doesn't carry into the stages to come
        if type(job.setup.rules) == "table" then
            local ok, e = pcall(put_rules, job.setup.rules)
            step_said(ok and "rules" or ("rules not set " .. tostring(e)))
            log("CONTINUE %s: rules %s", tostring(job.n), ok and "set" or tostring(e))
        end
        press(btns[1], "resume")
        log("CONTINUE %s: resumed", tostring(job.n))
        job.tell("drive", string.format("%s ok", job.n))
        job = nil
        return true
    end,
}
--- The app's DRIVE: n (its number), setup (above), tell (appui's). -> false when one is already being done.
function D.start(n, setup, tell, t)
    if job then
        tell("drive", string.format("%s error busy", n))
        return false
    end
    local resume = type(setup) == "table" and setup.resume == true
    if not resume and (type(setup) ~= "table" or type(setup.stages) ~= "table" or #setup.stages == 0 or not setup.car
                       or not setup.preset) then
        tell("drive", string.format("%s error bad set-up", n))
        return false
    end
    job = {n = n, setup = setup, tell = tell, step = 1, at = t, wait = 2, steps = resume and resume_steps or steps}
    -- the livery for the stages to come (or none: the game's own pick)
    livery = (type(setup.livery) == "string" and setup.livery ~= "") and setup.livery or nil
    livery_world = nil
    log("DRIVE %s: %s, %s", tostring(n), setup.preset, setup.car)
    return true
end

function D.busy() return job ~= nil end

-- Back to the game's main menu from a stage, the game's own way: its flow "Exit" (FSM_PlayerPauseServer's, as its pause
-- menu's MAIN MENU, without the question; "ExitToMain" did nothing from the stage: both tried in the game 26 Nov 2026).
-- For a crew's co-driver whose host left (the app's cmd "menu"). -> true when asked.
function D.to_menu()
    if in_main_menu() then return false end
    local flow = live("PlayerFlowComponent")
    if not flow then error("no PlayerFlowComponent") end
    flow:ServerExecuteFlow(FName("FSM.Flow.Exit"))
    log("to the main menu (Exit)")
    return true
end

-- NEXT STAGE from WATCH, never through the main menu (the user, 1 Dec 2026: "learn how to switch dailies without going
-- back to the menu"; TV's rally is the dailies' stages in turn, the app's ig_watch.tv_setup). Probed in the game 1 Dec
-- 2026, 3 stages in a row: the flow "EndSession" (what the pause menu's RETIRE sends, without its question) ends the
-- stage, the game goes Results -> SaveSessionData -> ResultsHub in ~3.5 s, the player's DNF on it (WATCH: nothing of
-- theirs counts); then the results screen's NEXT STAGE, the one visible WB_ConfirmationButton_C, pressed with
-- HandleButtonClicked: RequestNextRace -> NextRace -> the next stage loads, start line ~25 s later. Not the flow
-- RequestNextRace sent alone: that broke the game's UI (27 Nov 2026). The app's cmd "nextstage".
local next_job = nil
local NEXT_GIVE_UP_S = 30

function D.next_stage()
    if in_main_menu() or next_job then return false end
    local flow = live("PlayerFlowComponent")
    if not flow then error("no PlayerFlowComponent") end
    flow:ServerExecuteFlow(FName("FSM.Flow.EndSession"))
    next_job = {at = os.clock(), look = os.clock() + 2.5}
    log("next stage: the stage ended (EndSession)")
    return true
end

local function next_tick()
    if not next_job then return end
    local now = os.clock()
    if now - next_job.at > NEXT_GIVE_UP_S then
        log("next stage: no results screen to press NEXT STAGE on: given up")
        next_job = nil
        return
    end
    if now < next_job.look then return end
    next_job.look = now + 0.5                  -- (looked for twice a second, not every frame)
    for _, b in ipairs(FindAllOf("WB_ConfirmationButton_C") or {}) do
        local okv, vis = pcall(function() return b:IsVisible() end)
        if okv and vis then
            b:HandleButtonClicked()
            log("next stage: NEXT STAGE pressed")
            next_job = nil
            return
        end
    end
end

-- The game's list of the player's own liveries read again from Documents\My Games\acr\Liveries: one installed while it
-- runs is there at once, no restart (probed 21 Nov 2026: LiveryCustomizationSubsystem:OnDbInited, then the new
-- folder's "usergen_<name>" took on the car; without it, nothing).
function D.rescan_liveries()
    local sub = FindFirstOf("LiveryCustomizationSubsystem")
    local ok = sub and sub:IsValid() and pcall(function() sub:OnDbInited() end)
    log("liveries read again: %s", ok and "ok" or "failed")
    return ok
end

-- The livery picked, put on the car in each stage's level (the game dresses the car from its own per-car pick as a
-- level loads: the menu's OnLiveryChanged didn't reach the stage, PlayerCustomization:ApplyLivery on the stage's own
-- player did, probed 21 Nov 2026). A few times after the level came: the game dresses the car from its own pick later
-- than 6 s (it was its livery again then), and one put on at the Service Park stays to the start line and on.
local LIVERY_AT = {2.0, 6.0, 12.0, 20.0, 35.0}
local function dress(t)
    if not livery then return end
    local okw, w = pcall(UEHelpers.GetWorld)
    local name = okw and w and w:IsValid() and w:GetFullName() or ""
    if name == "" or name:find("MainMenu", 1, true) then
        livery_world = nil
        return
    end
    if livery_world ~= name then
        livery_world, livery_at, livery_done = name, t, 0
    end
    local due = LIVERY_AT[livery_done + 1]
    if not due or t - livery_at < due then return end
    livery_done = livery_done + 1
    -- the player controller's own component (its property: probed 26 Nov 2026), never a lookup through every object:
    -- the last pass (35 s) could fall while the game was leaving the Service Park for its menu, the level half taken
    -- down, and reading the name of a component being destroyed crashed the game (the user, 26 Nov 2026)
    local c = nil
    pcall(function()
        local pc = UEHelpers.GetPlayerController()
        local x = pc and pc:IsValid() and pc.PlayerCustomization
        if x and x:IsValid() then c = x end
    end)
    if c then
        if livery_done == 1 and livery:sub(1, 8) == "usergen_" then D.rescan_liveries() end   -- (one installed since)
        local ok = pcall(function() c:ApplyLivery(FName(livery)) end)
        log("livery %s on the stage's car: %s", livery, ok and "ok" or "failed")
    end
end

-- ---------------------------------------------------------------------- the whole car at the finish line
-- The car as it crossed the finish line goes on to the next stage, whatever happened past it (the user, 24 Nov 2026:
-- "the whole state of a car - including tyres"; fair for everyone, a crash after the line or not). The game carries the
-- car between a Rally Weekend's stages itself: NEXT STAGE stores a snapshot of it (FSM_NextGamePostGameGM:
-- CarRaceComponent and PlayerTiresSetupComponent ClientStoreSnapshot -> ServerSnapshotStored(struct)) and the next
-- stage loads it (ClientLoadSnapshot). Probed in the game 24 Nov 2026: the same two calls made by hand on the stage give
-- the same structs there and then, nothing else happens. So: at the finish line (PlayerRaceSectorsTracker:
-- MulticastOnLastSectorPassed) the car's and the tyres' snapshots are taken that way and kept (every field the game's
-- reflection shows); when the game stores its own after the finish, those fields are written into it. Kept: the parts'
-- life (0-1 in the snapshot), brakes' / clutch's / differentials' wear, the body's deformation and parts come off, the
-- lights' damage, dirt and body damage zones, the windscreens' cracks (their baked intensities), each tyre (tread,
-- wear: grain, blisters, marbles, flat spots; damage, deflation, puncture). Not kept (no fields the game shows): each
-- part's property bag, the windscreens' crack history. Only for a stage ACR DAILY took the game to (ACRDAILY_OURS).
local V = "v"
-- an array of the snapshot (by place, or by its entries' `key` name); `fill`: what an entry the car at the finish didn't
-- have gets (the game lists only what isn't as new: a part, a bent bone, a panel come off after the line put back as
-- new: seen 24 Nov 2026, the front lights broken past the line came along until this)
local function A(s, key, fill) return {arr = s, key = key, fill = fill} end
local WEAR = {Wear = {Value = V}}
local ATTACHED = {State = {bDetached = false, bPartiallyDetached = false}}
local SNAP_CAR = {
    CarState = {BrakesDiscsStatus = A(WEAR), BrakesPadsStatus = A(WEAR), ClutchStatus = WEAR, DifferentialsStatus = A(WEAR)},
    CarDestruction = {
        CarDeformer = {DeformableBones = A({State = {CurrentDeformation = V, DeformationRand = V}}, "Name",
            {State = {CurrentDeformation = 0.0}})},
        ConstrainedComponents = {
            ksState = {
                Components = A({State = {Constraints = A({State = {bDetached = V, bPartiallyDetached = V}}, "Name", ATTACHED)}},
                    "Name", {State = {Constraints = {all = ATTACHED}}}),
                ComponentsConstraints = A({State = {Constraint = {bDetached = V, bPartiallyDetached = V}}}, "Name",
                    {State = {Constraint = {bDetached = false, bPartiallyDetached = false}}})},
            ConstrainedComponentsState = A({State = {bPartialBreakEnabled = V, bBreakEnabled = V, bExternalReset = V}}, "Name")}},
    CarDamage = {PartsStates = A({LifePoints = V, bRepaired = V}, "ID", {LifePoints = 1.0})},
    LightsDamage = {ZoneDamages = A(V)},                 -- (by place: ZoneNames is the same list, checked below)
    CarFX = {ZonesData = A({Values = A(V), Damages = V}), GenericDirt = V},
    Windshields = {Windshields = A({BakedCracksIntensities = {X = V, Y = V, Z = V, W = V}}, "ComponentName")},
}
local SNAP_TYRES = {ProviderState = {Tires = A({MaxTread = A(V), PreviousEquippedIndex = V,
    Damage = {Wear = {Tread = A(V), Grain = V, Blister = V, Marbles = V, FlatSpot = V, Normalized = V},
              Value = V, Deflation = V, bPunctured = V}}, "ID")}}

local function snap_read(x, sch)
    if sch == V then return x end
    if sch.arr then
        local out = {n = #x, by = sch.key and {} or nil}
        for i = 1, #x do
            local e = x[i]
            local ok, v = pcall(snap_read, e, sch.arr)
            if ok then
                if sch.key then out.by[e[sch.key]:ToString()] = v else out[i] = v end
            end
        end
        return out
    end
    local out = {}
    for k, s in pairs(sch) do
        local ok, v = pcall(function() return snap_read(x[k], s) end)
        if ok then out[k] = v end
    end
    return out
end

local function snap_write(x, sch, d, st)
    -- d (snap_read's) written into x; st: {set, skipped} counts
    if sch.arr then
        if not sch.key and d.n ~= #x then st.skipped = st.skipped + 1 return end   -- (another list: left)
        for i = 1, #x do
            local e = x[i]
            local v = nil
            if sch.key then
                local okk, k = pcall(function() return e[sch.key]:ToString() end)
                v = okk and d.by and d.by[k] or nil
                if v == nil then v = d.all or sch.fill end       -- (not at the finish: as new)
            else
                v = d[i]
            end
            if v == nil then
                st.skipped = st.skipped + 1
            elseif sch.arr == V then
                if pcall(function() x[i] = v end) then st.set = st.set + 1 else st.skipped = st.skipped + 1 end
            else
                snap_write(e, sch.arr, v, st)
            end
        end
        return
    end
    for k, s in pairs(sch) do
        local v = d[k]
        if v ~= nil then
            if s == V then
                if pcall(function() x[k] = v end) then st.set = st.set + 1 else st.skipped = st.skipped + 1 end
            else
                local ok = pcall(function() snap_write(x[k], s, v, st) end)
                if not ok then st.skipped = st.skipped + 1 end
            end
        end
    end
end

-- The car at the finish line kept on disk too (FINISH_FILE, JSON): the app keeps it with the event's stage, and gives it
-- back with the next DRIVE (setup.whole) when the game lost the stage after its finish (left from its results screen, a
-- crash, a hang) or the next leg starts in a new place: then the next stage's car gets it the game's own way
-- (load_whole). Plain numbers, booleans and names only (what snap_read keeps); arrays' places as keys "1", "2"...
local FINISH_FILE = (os.getenv("APPDATA") or ".") .. "\\ACR Daily\\ingame-finishcar.json"

local function to_json(v)
    local k = type(v)
    if k == "number" then
        if v ~= v or v == math.huge or v == -math.huge then return "0" end
        if math.type and math.type(v) == "integer" then return tostring(v) end
        return string.format("%.9g", v)
    elseif k == "boolean" then
        return v and "true" or "false"
    elseif k == "string" then
        return '"' .. v:gsub('[%c"\\]', function(c) return string.format("\\u%04x", c:byte()) end) .. '"'
    elseif k == "table" then
        local out = {}
        for key, x in pairs(v) do
            local kt = type(key)
            local xt = type(x)
            if (kt == "string" or kt == "number") and (xt == "table" or xt == "number" or xt == "boolean" or xt == "string") then
                out[#out + 1] = to_json(tostring(key)) .. ":" .. to_json(x)
            end
        end
        table.sort(out)
        return "{" .. table.concat(out, ",") .. "}"
    end
    return "null"
end

local function norm(v)
    -- a snapshot back from JSON: places ("1", "2"...) as numbers again, as snap_read made them
    if type(v) ~= "table" then return v end
    local out = {}
    for key, x in pairs(v) do
        local n = type(key) == "string" and key:match("^%d+$") and tonumber(key) or nil
        out[n or key] = norm(x)
    end
    return out
end

-- The car's setup at the line too (the user, 28 Nov 2026: "make sure setups are preserved as well": a driver's own setup
-- came back as the game's "balanced" one when an event's rally was set up again after a stop between stages without a
-- Service Park). The game carries it between a Rally Weekend's stages as the car and the tyres, its component's own
-- snapshot (PlayerCarSetupComponent: SnapshotSerializableDataPlayerCarSetup.Setup, an RPCCarSetup: the setup's ID and
-- every setting as {Path, Value}, the value a string), so it is kept the same way: {id, n, by = {<path> = <value>}}.
-- Written back by path only (a setting the car at the line didn't list is left as it is); never into the game's own
-- store at NEXT STAGE (the game carries it itself there, with the player's changes at a Service Park).
local function setup_read(s)
    local st = s.Setup
    local out = {by = {}, n = 0}
    pcall(function() out.id = st.ID:ToString() end)
    local list = st.Settings
    for i = 1, #list do
        local e = list[i]
        local ok, k, v = pcall(function() return e.Path:ToString(), e.Value:ToString() end)
        if ok and k ~= "" then
            out.by[k] = v
            out.n = out.n + 1
        end
    end
    return out
end

local function setup_write(s, d, st)
    if type(d) ~= "table" or type(d.by) ~= "table" then return end
    local list = s.Setup.Settings
    for i = 1, #list do
        local e = list[i]
        local okk, k = pcall(function() return e.Path:ToString() end)
        local v = okk and d.by[k] or nil
        if type(v) == "string" then
            local ok = pcall(function() e.Value = v end)
            local okr, now = pcall(function() return e.Value:ToString() end)
            if ok and okr and now == v then st.set = st.set + 1 else st.skipped = st.skipped + 1 end
        end
    end
    if type(d.id) == "string" and d.id ~= "" and d.id ~= "None" then
        pcall(function() s.Setup.ID = FName(d.id) end)
    end
end

local function setup_comp(pc)
    for _, k in ipairs({"PlayerCarSetup", "PlayerCarSetupComponent"}) do
        local ok, c = pcall(function() return pc[k] end)
        if ok and c and c.IsValid and c:IsValid() then return c end
    end
    local c = FindFirstOf("PlayerCarSetupComponent")
    if c and c:IsValid() then return c end
    return nil
end

local function comp_of(pc, which)
    if which == "car" then return pc.CarRace end
    if which == "tyres" then return pc.PlayerTiresSetup end
    return setup_comp(pc)
end

D._snap = {read = snap_read, write = snap_write, CAR = SNAP_CAR, TYRES = SNAP_TYRES, json = to_json, norm = norm,
           setup_read = setup_read, setup_write = setup_write}   -- (tests: client/tests/test_mod_snapshot.py)

-- _G.ACRDAILY_FINISH: {world, at, pending, car (snap_read of the car's), tyres (of the tyres'), lights (zone names),
-- parts {<part> = life points 0-100} (main.lua writes these to ingame-damage.txt while it is kept), stored}
local function world_name_now()
    local ok, n = pcall(function() return UEHelpers.GetWorld():GetFullName() end)
    return ok and n or ""
end

local function on_finish(self)
    if not rawget(_G, "ACRDAILY_OURS") or rawget(_G, "watching") then return end
    local pc = UEHelpers.GetPlayerController()
    local mine = pcall(function()
        if self:get():GetOwner():GetAddress() ~= pc:GetAddress() then error("not mine") end
    end)
    if not mine then return end
    _G.ACRDAILY_FINISH = {world = world_name_now(), at = os.clock(), pending = true}
end

local function capture(f)
    -- the game's own snapshot calls, made at the finish line (the frame after it): ServerSnapshotStored is called from
    -- inside each, and on_stored keeps what it gets
    f.pending = false
    f.stamp = os.time()                                  -- (the file's "at" and the whole copy's: load_whole matches them)
    local pc = UEHelpers.GetPlayerController()
    f.capturing = true
    pcall(function() pc.CarRace:ClientStoreSnapshot() end)
    pcall(function() pc.PlayerTiresSetup:ClientStoreSnapshot() end)
    pcall(function() setup_comp(pc):ClientStoreSnapshot() end)
    f.capturing = false
    local parts = {}
    for k, v in pairs(f.car and f.car.CarDamage and f.car.CarDamage.PartsStates and f.car.CarDamage.PartsStates.by or {}) do
        if type(v.LifePoints) == "number" then parts[k] = v.LifePoints * 100.0 end
    end
    f.parts = next(parts) and parts or nil
    local nt = 0
    for _ in pairs(f.tyres and f.tyres.ProviderState and f.tyres.ProviderState.Tires and f.tyres.ProviderState.Tires.by or {}) do
        nt = nt + 1
    end
    log("finish: the car kept as it crossed the line (%s, %d tyres, setup %s; whole copy %s)", f.car and "car" or "NO car",
        nt, f.setup and (tostring(f.setup.id) .. " " .. f.setup.n) or "NOT kept", tostring(f.held))
    if f.car then                                        -- (on disk for the app: FINISH_FILE above)
        local ok, e = pcall(function()
            local h = assert(io.open(FINISH_FILE .. ".tmp", "w"))
            h:write(to_json({v = 1, at = f.stamp, world = f.world, car = f.car, tyres = f.tyres, lights = f.lights,
                             setup = f.setup}))
            h:close()
            os.remove(FINISH_FILE)
            assert(os.rename(FINISH_FILE .. ".tmp", FINISH_FILE))
        end)
        if not ok then log("finish: the car not written to disk: %s", tostring(e)) end
    end
end

-- The whole car put on the car of this level, the game's own way (probed 26 Nov 2026): the components' own snapshot
-- taken (ClientStoreSnapshot -> ServerSnapshotStored(struct)), the kept car written into that struct, and the struct
-- given back to the component's ClientLoadSnapshot, all inside the store's call (the struct lives only there). On a
-- stage's start line the car takes it at once (dents, panels off, scratches, wear); at a Service Park the park's car
-- takes the body, and the game stores it when the stage starts, so the stage's car has it all, lights too. Not kept:
-- the windscreens' cracks themselves (their history has no fields the game shows: their life points are kept, as every
-- part's) and each part's property bag: those come with the whole copy below, while the game hasn't been closed since.
-- -> "car <fields | whole> tyres <fields>"
-- The whole car also kept as the game keeps it, while the game runs: a native copy of the car's snapshot struct in an
-- object of the game's own snapshot class (SnapshotDataCarRace.Data), held by the engine (GameEngine.GameSingleton, a
-- property the game leaves empty: so the engine's garbage collection keeps it through every level change). The copy is
-- the game's own (its C++ copy of the struct), so it has what Lua can't read: the windscreens' cracks (each crack's
-- data has no fields the game shows) and every part's property bag. Probed 26 Nov 2026: copied at the line, kept
-- through the menu, loaded on a new rally's car: the same cracks. A game started again has only the file (no cracks).
local HOLD_NAME = "AcrDailyFinishCar"
local function holder(make)
    local eng = FindFirstOf("GameEngine")
    if not (eng and eng:IsValid()) then error("no GameEngine") end
    local h = eng.GameSingleton
    if h and h:IsValid() then
        if h:GetFName():ToString() ~= HOLD_NAME then error("the engine's GameSingleton is in use") end
        return h
    end
    if not make then return nil end
    h = StaticConstructObject(StaticFindObject("/Script/acr.SnapshotDataCarRace"), eng, FName(HOLD_NAME))
    eng.GameSingleton = h
    return h
end

local function hold_whole(s, stamp)
    local h = holder(true)
    h.Data = s                                           -- (the struct copied by the engine: all of it)
    _G.ACRDAILY_HELD_AT = stamp
end

local LOAD = nil                  -- {data = {car, tyres, lights}, said = {}} while load_whole runs
load_whole = function(pc, whole)
    whole = norm(whole)
    LOAD = {data = whole, said = {}}
    -- the native copy when it is this very car (the same finish: its stamp), else the fields from the file
    if whole.at ~= nil and rawget(_G, "ACRDAILY_HELD_AT") == whole.at then
        local okh, eh = pcall(function()
            local h = holder(false)
            if not h then error("none") end
            pc.CarRace:ClientLoadSnapshot(h.Data)
        end)
        LOAD.said.car = okh and "whole" or nil
        if not okh then log("finish: the whole copy not loaded: %s", tostring(eh)) end
    end
    local ok1, e1 = true, nil
    if not LOAD.said.car then
        ok1, e1 = pcall(function() pc.CarRace:ClientStoreSnapshot() end)
    end
    if type(whole.tyres) == "table" then
        pcall(function() pc.PlayerTiresSetup:ClientStoreSnapshot() end)
    end
    if type(whole.setup) == "table" then               -- (the setup as at the line: the player's own, not the default)
        local oks, es = pcall(function() setup_comp(pc):ClientStoreSnapshot() end)
        if not oks then LOAD.said.setup = "failed " .. tostring(es) end
    end
    local said = LOAD.said
    LOAD = nil
    if not ok1 then error(tostring(e1)) end
    return string.format("car %s tyres %s setup %s", said.car or "not loaded", said.tyres or "none", said.setup or "none")
end

local function on_load(which, self, s)
    -- (inside load_whole's store call: the game's struct, the kept car written in, loaded back)
    local whole = LOAD.data
    if which == "car" and LOAD.said.car then return end  -- (loaded whole already)
    local data = whole[which == "car" and "car" or which == "tyres" and "tyres" or "setup"]
    if type(data) ~= "table" then return end
    local st = {set = 0, skipped = 0}
    if which == "setup" then
        setup_write(s, data, st)
    elseif which == "car" then
        local names = {}
        pcall(function()
            local zn = s.LightsDamage.ZoneNames
            for i = 1, #zn do names[i] = zn[i]:ToString() end
        end)
        if table.concat(names, ",") ~= whole.lights then          -- (other light zones: their damage left as it is)
            local d = {}
            for k, v in pairs(data) do d[k] = v end
            d.LightsDamage = nil
            data = d
        end
        snap_write(s, SNAP_CAR, data, st)
    else
        snap_write(s, SNAP_TYRES, data, st)
    end
    self:get():ClientLoadSnapshot(s)
    LOAD.said[which] = string.format("%d/%d", st.set, st.set + st.skipped)
end

-- SETUPS (the app's COMMUNITY › SETUPS, client acr_daily/setups.py; the user, 29 Nov 2026): the car's setup read from the
-- game, or a shared one put on it, the game's own way (the setup component's snapshot: stored, read or written by path,
-- loaded back), on a stage's start line or at a Service Park. The answer goes to ingame-carsetup.json:
-- {v, n, at, what = "read" | "put", ok, why?, setup = {id, n, by} (read), set, skipped (put)}.
local SETUP_FILE = (os.getenv("APPDATA") or ".") .. "\\ACR Daily\\ingame-carsetup.json"
-- (_G.ACRDAILY_SETUP_JOB: {what, data, n, comp} while its store call runs; global, as the hooks call the newest copy of
-- this module and a dev reload or a probe may have made another since)

local function setup_answer(t)
    t.v, t.at = 1, os.time()
    pcall(function()
        local h = assert(io.open(SETUP_FILE .. ".tmp", "w"))
        h:write(to_json(t))
        h:close()
        os.remove(SETUP_FILE)
        assert(os.rename(SETUP_FILE .. ".tmp", SETUP_FILE))
    end)
end

local function setup_job(what, n, data)
    local pc = UEHelpers.GetPlayerController()
    local comp = pc and setup_comp(pc)
    if not comp then
        setup_answer({n = n, what = what, ok = false, why = "no car (on a start line or at a Service Park)"})
        return "no car"
    end
    _G.ACRDAILY_SETUP_JOB = {what = what, data = data, n = n, comp = comp:GetAddress()}
    local ok, e = pcall(function() comp:ClientStoreSnapshot() end)
    local job = _G.ACRDAILY_SETUP_JOB
    _G.ACRDAILY_SETUP_JOB = nil
    if not ok or not job.done then
        setup_answer({n = n, what = what, ok = false, why = ok and "the game gave no setup" or tostring(e)})
        return "failed"
    end
    setup_answer(job.done)
    log("setup %s: %s", what, job.done.ok and "ok" or tostring(job.done.why))
    return job.done.ok and "ok" or "failed"
end

--- the car's setup, read (the app's SHARE MY SETUP)
function D.read_setup(n) return setup_job("read", n) end
--- a setup ({id?, by = {<path> = <value>}}) put on the car (the app's USE, and DRIVE's preload)
function D.put_setup(n, data) return setup_job("put", n, data) end

local function on_setup_job(self, s)
    local job = _G.ACRDAILY_SETUP_JOB
    if self:get():GetAddress() ~= job.comp then return end
    if job.what == "read" then
        local got = setup_read(s)
        job.done = {n = job.n, what = "read", ok = got.n > 0, why = (got.n == 0) and "an empty setup" or nil, setup = got}
        return
    end
    local st = {set = 0, skipped = 0}
    setup_write(s, job.data, st)
    self:get():ClientLoadSnapshot(s)
    job.done = {n = job.n, what = "put", ok = st.set > 0, why = (st.set == 0) and "none of its settings fit this car" or nil,
                set = st.set, skipped = st.skipped}
end

local function on_stored(which, self, param)
    if which == "setup" and rawget(_G, "ACRDAILY_SETUP_JOB") then
        on_setup_job(self, param:get())
        return
    end
    if LOAD then
        local pc = UEHelpers.GetPlayerController()
        local comp = comp_of(pc, which)
        if comp and self:get():GetAddress() == comp:GetAddress() then on_load(which, self, param:get()) end
        return
    end
    local f = rawget(_G, "ACRDAILY_FINISH")
    if not f then return end
    local pc = UEHelpers.GetPlayerController()
    local comp = comp_of(pc, which)
    if not comp or self:get():GetAddress() ~= comp:GetAddress() then return end
    local s = param:get()
    if which == "setup" then                             -- (kept at the line only: the game carries it at NEXT STAGE)
        if f.capturing then f.setup = setup_read(s) end
        return
    end
    if f.capturing then
        if which == "car" then
            local okh, eh = pcall(hold_whole, s, f.stamp)
            f.held = okh and "kept" or ("not kept: " .. tostring(eh))
            f.car = snap_read(s, SNAP_CAR)
            local names = {}
            pcall(function()
                local zn = s.LightsDamage.ZoneNames
                for i = 1, #zn do names[i] = zn[i]:ToString() end
            end)
            f.lights = table.concat(names, ",")
        else
            f.tyres = snap_read(s, SNAP_TYRES)
        end
        return
    end
    -- the game's own store (NEXT STAGE, or a restart): the car as it crossed the line written into it
    if f.world ~= world_name_now() then return end
    local data = which == "car" and f.car or f.tyres
    if not data then return end
    local st = {set = 0, skipped = 0}
    if which == "car" then
        local names = {}
        pcall(function()
            local zn = s.LightsDamage.ZoneNames
            for i = 1, #zn do names[i] = zn[i]:ToString() end
        end)
        local d = data
        if table.concat(names, ",") ~= f.lights then              -- (other light zones: their damage left as it is)
            d = {}
            for k, v in pairs(data) do d[k] = v end
            d.LightsDamage = nil
        end
        snap_write(s, SNAP_CAR, d, st)
    else
        snap_write(s, SNAP_TYRES, data, st)
    end
    f.stored = (f.stored or 0) + 1
    log("finish: the game's store of the %s given the car at the finish line: %d fields, %d left", which, st.set, st.skipped)
end

_G.ACRDAILY_SNAP_ON = function(kind, self, param)
    local ok, e = pcall(function()
        if kind == "finish" then on_finish(self) else on_stored(kind, self, param) end
    end)
    if not ok then log("finish (%s): %s", kind, tostring(e)) end
end
if not rawget(_G, "ACRDAILY_SNAP_HOOKED") then              -- (once a game: the hooks call the latest module's code)
    _G.ACRDAILY_SNAP_HOOKED = true
    for _, h in ipairs({{"/Script/acr.PlayerRaceSectorsTracker:MulticastOnLastSectorPassed", "finish"},
            {"/Script/acr.CarRaceComponent:ServerSnapshotStored", "car"},
            {"/Script/acr.PlayerTiresSetupComponent:ServerSnapshotStored", "tyres"},
            {"/Script/acr.PlayerCarSetupComponent:ServerSnapshotStored", "setup"}}) do
        local kind = h[2]
        local ok, e = pcall(RegisterHook, h[1], function(self, param)
            local fn = rawget(_G, "ACRDAILY_SNAP_ON")
            if fn then fn(kind, self, param) end
        end)
        if not ok then log("finish: no hook on %s: %s", h[1], tostring(e)) end
    end
end

-- The game's NEXT STAGE save made on the results screen, the car stopped (stopsave.lua, beside this file)
local STOP = nil
do
    local dir = (debug.getinfo(1, "S").source or ""):match("^@(.*[\\/])")
    local ok, m = pcall(function() return dir and dofile(dir .. "stopsave.lua") end)
    if ok and type(m) == "table" then STOP = m else log("no stopsave.lua: %s", tostring(m)) end
end

--- every frame (appui.lua, before anything else: the app may be gone)
function D.finish_tick()
    if STOP then
        local ok, e = pcall(STOP.tick)
        if not ok then log("stop save: %s", tostring(e)) end
    end
    local f = rawget(_G, "ACRDAILY_FINISH")
    if not f then return end
    if f.pending then
        capture(f)
    elseif f.world ~= world_name_now() then                  -- (another level: the next stage, the menu)
        _G.ACRDAILY_FINISH = nil
    end
end

-- The setup the driver picked (SETUPS) put on the car DRIVE made, once it is there and has stood a moment (the Service
-- Park's or the start line's car: the setup component is the player's, either way), as the carried damage waits.
local function setup_preload(t)
    local d = car_setup
    if not d then return end
    if t - d.at > DAMAGE_GIVE_UP_S then car_setup = nil return end
    local okw, w = pcall(UEHelpers.GetWorld)
    local name = okw and w and w:IsValid() and w:GetFullName() or ""
    if name == "" or name:find("MainMenu", 1, true) then d.seen = nil return end
    local pc = UEHelpers.GetPlayerController()
    local pawn = pc and pc.Pawn
    if not (pawn and pawn:IsValid()) then return end
    local at = pawn:GetAddress()
    if d.seen ~= at then d.seen, d.seen_t = at, t return end
    if t - d.seen_t < DAMAGE_WAIT_S or car_damage then return end   -- (the carried car first: it brings its own setup)
    car_setup = nil
    log("DRIVE %s: the setup picked put on the car: %s", tostring(d.n), tostring(D.put_setup(d.n, d.data)))
end

-- Dynamic weather, the same for everyone (testers, 29 Nov 2026): the game's weather clock (BC_WeatherActor_C Timeline:
-- the time of day = StartTime + Time x TimeSpeed) starts as the stage's level loads, so a driver who waited at the start
-- line got the change sooner into their run. On a stage ACR DAILY set up with dynamic weather the clock is held at 0,
-- the time of day kept as set, until the stage clock starts, and the sequence's keyframes are moved so the weather it
-- turns to comes `arrive` seconds into the run (the app's, from the stage's length): everyone gets it at the same time
-- into their run. (Writes taken by the game: probed 29 Nov 2026.)
--
-- The road too, in any rain or snow (issue #128: "practically dry" on one run, "nearly 60% wet from the beginning" on
-- another): the game soaks it for as long as the stage is loaded, and as START STAGE is pressed for the 120 s of the car
-- started before as well. Light rain took it from its 20 % to 100 % in 77 s (measured 29 Dec 2026). So its wetness and
-- its snow are kept as the event set them until the stage clock starts; from there it rains on everybody alike.
local WEATHER_LEAD = 120.0          -- seconds into the run the weather starts to change
local WEATHER_LOOK_S = 1.0          -- the weather actor not found: looked for again this often (before the start only)
local wh = {}
local function road_hold(wa)
    -- (written only when the game has moved them: the player's own weather, what its tyres and the road's look go by)
    local ip = wa.WeatherSequenceEvolution.InitParams
    local e = wa.MainWeatherEvolution
    if not (e and e:IsValid()) then return end
    for _, w in ipairs({e.CurrentWeatherData.AmbientCondition, e.TargetWeatherData.AmbientCondition}) do
        for k, v in pairs({Wetness = ip.InitialWetness, AccumulatedSnow = ip.InitialAccumulatedSnow}) do
            if math.abs(w[k] - v) > 1e-4 then
                if not wh.road then
                    wh.road = true
                    log("weather: the road held as set (wetness %.2f, snow %.2f) until the stage clock starts",
                        ip.InitialWetness, ip.InitialAccumulatedSnow)
                end
                w[k] = v
            end
        end
    end
end
local function race_time()
    -- the stage clock (s; 0: not running): the player's RaceStateData, not the drive to the start line nor a Service Park
    local okr, rt = pcall(function()
        local rs = UEHelpers.GetPlayerController().PlayerState.RaceStateData
        return rs.bRaceTimeValid and rs.RaceTime or 0
    end)
    return okr and type(rt) == "number" and rt or 0
end
D.race_time = race_time                                -- (appui.lua: the app gone, before the start or in a run)
local function weather_hold(t)
    local okw, w = pcall(UEHelpers.GetWorld)
    local name = okw and w and w:IsValid() and w:GetFullName() or ""
    if name == "" or name:find("MainMenu", 1, true) then wh = {} return end
    if wh.world ~= name then wh = {world = name} end
    if rawget(_G, "ACRDAILY_OURS") ~= true then return end
    if wh.done then
        -- (the stage from its start again: a restart, the weather going on where the run left it, or the rally's next one
        -- on this road. The clock at 0 for WEATHER_LOOK_S on end: a misread of a moment never touches a run)
        if t - (wh.look or -1e9) < WEATHER_LOOK_S / 4 then return end
        wh.look = t
        if race_time() > 0 then wh.zero = nil return end
        wh.zero = wh.zero or t
        if t - wh.zero < WEATHER_LOOK_S then return end
        wh = {world = name, look = t - WEATHER_LOOK_S, actor = wh.actor}
    end
    if not (wh.actor and wh.actor:IsValid()) then
        -- (a search through every object: once a second at most, and never once the stage clock runs, the hold is over
        -- then; it ran every frame of a stage whose weather actor it didn't find, 11 Dec 2026)
        if t - (wh.look or -1e9) < WEATHER_LOOK_S then return end
        wh.look = t
        if race_time() > 0 then
            wh.done = true
            log("weather: no weather actor found before the stage clock started: not held")
            return
        end
        wh.actor = live("BC_WeatherActor_C")
        if not wh.actor then return end
    end
    local wa = wh.actor
    local rt = race_time()
    if rt <= 0 then
        local ok, e = pcall(road_hold, wa)
        if not ok and not wh.said then wh.said = true log("weather: the road not held: %s", tostring(e)) end
    end
    if wh.fixed then                                        -- (weather that stays: only its road to hold)
        wh.done = rt > 0
        return
    end
    if not wh.at then
        local ev = wa.WeatherSequenceEvolution
        if not (ev and ev:IsValid()) then return end
        local tl = wa.Timeline
        if not ev.InitParams.bDynamicWeatherEnabled or tl.TimeSpeed <= 0 then wh.fixed = true return end
        local keys = ev.WeatherSequence.Keyframes
        if #keys == 0 then return end                       -- (not made yet)
        -- the weather it turns to: the sequence's own last state (the game leads it to the target: Clear -> Storm went
        -- Clear, HeavyClouds, Storm... in every sequence probed), reached at its first keyframe of that state; the
        -- clock held so that it comes `arrive` seconds into the run (the app's, from the stage's length: drive.start)
        local first, target = keys[1].WeatherState.TagName:ToString(), keys[#keys].WeatherState.TagName:ToString()
        local change = nil
        for i = 2, #keys do
            if keys[i].WeatherState.TagName:ToString() == target and target ~= first then change = keys[i].TimeSeconds break end
        end
        local okt, track = pcall(function()               -- (the calendar's stage being driven: its id)
            local L, pc = lib(), UEHelpers.GetPlayerController()
            local i = L:GetRallyWeekendSubEventIndex(pc)
            return L:GetRaceEventRaceSettingsRallyWeekendComponent(pc).RallyWeekendCalendar.RallyWeekendSubEvents[i + 1].TrackId:ToString()
        end)
        local arrive = okt and (rawget(_G, "ACRDAILY_WEATHER_ARRIVE") or {})[track:lower()] or WEATHER_LEAD
        -- (the sequence's keyframes moved earlier, not the clock on: a clock moved on soaked the road at once, the
        -- surface catching up on the time skipped, probed 29 Nov 2026; the first keyframe, the start, stays)
        local shift = change and math.max(0.0, change - arrive) or 0.0
        if shift > 0 then
            local prev = 0.0
            for i = 2, #keys do
                local k = keys[i]
                local at = math.max(prev + 1.0, k.TimeSeconds - shift)
                k.TimeSeconds = at
                prev = at
            end
            ev.WeatherSequence.TotalTime = math.max(prev, ev.WeatherSequence.TotalTime - shift)
        end
        wh.at = 0.0
        wh.day = tl.StartTime                               -- (the stage's start time of day: kept while held)
        log("weather: dynamic, %s -> %s at %.0f s of the sequence, moved %.0f s earlier: %.0f s into the run",
            first, target, change or -1, shift, change and (change - shift) or -1)
    end
    if rt > 0 then
        wh.done = true
        log("weather: released at %.0f s of the sequence (the stage clock at %.1f s)", wa.Timeline.Time, rt)
        return
    end
    wa.Timeline.StartTime = wh.day - wh.at
    wa.Timeline.Time = wh.at
end

-- A team budget at the Service Park (a league season with one: server src/teambudget.js, the app's leagueui.py
-- service_state). The app says how many minutes of repairs the team's credits buy (appui.lua: the app's state
-- 'service' -> _G.ACRDAILY_SERVICE = {key = "<event>:<stage>", min = <minutes> | nil (free: the park's own time)}).
-- At the park the player's repairs component gets that as its time (Budget.Time: the repair screen's "Available Time"),
-- never more than the park's own, and no time over it (PenaltyBudget 1 s: 0 hides every repair), then its plans are
-- made again: the game itself hides every repair that doesn't fit, live as the player picks (probed 4 Dec 2026 on
-- Tossa's park: 10 minutes, engine Quick 9m11 taken -> the radiator's repairs gone). Each plan copies the budget as it
-- is made, so the plans are made again (GenerateRepairsPlans) right away, before the repair screen is opened.
-- Leaving the park (the player's pawn a car again), the repair time spent is told: tell("service", "<key> used <s>
-- <penalty s> <how>"), how = data (RaceRepairsPlayerData's costs grew by it) or plan (the selected plan's costs, read
-- last at the park).
local SVC_WAIT_S = 2.0
local SVC_POLL_S = 0.5
local svc = nil                   -- {key, at (the park's pawn), set, own, before, plan, plan_pen, t, seen_t}
local svc_last = {written = nil, own = nil}   -- (the park's own time: a budget the game keeps between parks isn't taken for it)
local TICKS = 10000000
local function ticks(ts) return tonumber(ts.Ticks) or 0 end

local function repairs_data(pc)
    local ok, d = pcall(function() return pc.PlayerCarRepairs.RepairsPlayerData:Get() end)
    if not (ok and d and d:IsValid()) then
        ok, d = pcall(function() return pc.PlayerState.RaceRepairsPlayerData end)
        if not (ok and d and d.IsValid and d:IsValid()) then return nil end
    end
    local okc, a, b = pcall(function() return ticks(d.RepairsCosts.Time), ticks(d.PenaltyCosts.Time) end)
    if not okc then return nil end
    return {time = a, pen = b}
end

local function plan_costs(r)
    local ok, a, b = pcall(function()
        local p = r.SelectedRepairsPlan
        if not (p and p:IsValid()) then return 0, 0 end
        return ticks(p.Costs.Time), ticks(p.PenaltyCosts.Time)
    end)
    if ok then return a, b end
    return nil, nil
end

-- Every park the app took the game to, whoever's: how long the driver was in it and what repairs they took, told as it is
-- left ("park <s> <repairs s> <penalty s>": a driver saw no park before SS5, and the logs couldn't say, issue #216)
local seen_park = nil             -- {at (its pawn), t, plan, pen, look}
local function park_tick(t, tell, pc, at, at_park)
    if at_park then
        if not seen_park or seen_park.at ~= at then seen_park = {at = at, t = t, plan = 0, pen = 0, look = t} end
        if t - seen_park.look >= SVC_POLL_S then
            seen_park.look = t
            local r = pc.PlayerCarRepairs
            local a, b = plan_costs(r)
            if a then seen_park.plan, seen_park.pen = a, b end
        end
        return
    end
    local p = seen_park
    if not p then return end
    seen_park = nil
    if rawget(_G, "ACRDAILY_OURS") ~= true then return end
    log("park: left after %.0f s, repairs %.0f s", t - p.t, p.plan / TICKS)
    tell("service", string.format("park %d %d %d", math.floor(t - p.t + 0.5), math.floor(p.plan / TICKS + 0.5), math.floor(p.pen / TICKS + 0.5)))
end

function D.service_tick(t, tell)
    local want = rawget(_G, "ACRDAILY_SERVICE")
    local pc = UEHelpers.GetPlayerController()
    local pawn = pc and pc.Pawn
    if not (pawn and pawn:IsValid()) then return end
    local at = pawn:GetAddress()
    local at_park = pawn:GetClass():GetFName():ToString():find("ServicePark", 1, true) ~= nil
    local okp, ep = pcall(park_tick, t, tell, pc, at, at_park)
    if not okp then seen_park = nil log("park: %s", tostring(ep)) end
    if not at_park then
        if svc and svc.set then                          -- the park left: what its repairs took
            local d = repairs_data(pc)
            local used, pen, how = nil, nil, "plan"
            if d and svc.before and d.time > svc.before.time then
                used, pen, how = (d.time - svc.before.time) / TICKS, math.max(0, d.pen - svc.before.pen) / TICKS, "data"
            else
                used, pen = (svc.plan or 0) / TICKS, (svc.plan_pen or 0) / TICKS
            end
            log("SERVICE %s: left the park, repairs %.0f s (penalty %.0f s, %s)", svc.key, used, pen, how)
            tell("service", string.format("%s used %d %d %s", svc.key, math.floor(used + 0.5), math.floor(pen + 0.5), how))
        end
        svc = nil
        return
    end
    if not (type(want) == "table" and type(want.key) == "string") then return end
    if not svc or svc.at ~= at then
        svc = {key = want.key, at = at, seen_t = t, set = false}
        return
    end
    if not svc.set then
        if t - svc.seen_t < SVC_WAIT_S then return end   -- (the park's car made first: drive.lua restore_damage waits too)
        local r = pc.PlayerCarRepairs
        if not (r and r:IsValid()) then return end
        local cur = ticks(r.Budget.Time)
        local own = cur
        if svc_last.written and math.abs(cur - svc_last.written) < TICKS and svc_last.own then own = svc_last.own end
        local budget = own
        local limited = false
        if type(want.min) == "number" then
            local can = math.max(0, math.floor(want.min)) * 60 * TICKS
            if can < own then budget, limited = can, true end
        end
        r.Budget.Time.Ticks = budget
        if limited then r.PenaltyBudget.Time.Ticks = TICKS end   -- (no time over it: 0 would hide every repair)
        r:GenerateRepairsPlans()
        svc_last.written, svc_last.own = budget, own
        svc.set, svc.key, svc.before, svc.t = true, want.key, repairs_data(pc), t
        log("SERVICE %s: the team's repair time %.0f s (the park's own %.0f s)%s", svc.key, budget / TICKS, own / TICKS,
            limited and ", nothing over it" or "")
        tell("service", string.format("%s set %d %d", svc.key, math.floor(budget / TICKS), math.floor(own / TICKS)))
        return
    end
    if t - svc.t >= SVC_POLL_S then                      -- (the repairs picked so far: what is spent if the data says nothing)
        svc.t = t
        local a, b = plan_costs(pc.PlayerCarRepairs)
        if a then svc.plan, svc.plan_pen = a, b end
    end
end
D._weather_hold = weather_hold                           -- (tests: test_mod_searches.lua)

-- The school's time of day, for SCHOOL DAILY's board (the user, 20 Dec 2026: "the current daily entries dont show
-- conditions (only -)"): the school logs "TIME hh:mm" only when a time is picked on its WEATHER & TIME page, so a run in
-- its own start time went without one. On the school's level the game's clock (the weather actor's global_day_time,
-- hours x 100) is logged as "DAYTIME hh:mm" whenever its minute changes, looked at every DAYTIME_S; the app reads it
-- with the school's own lines (school.py Lessons).
local DAYTIME_S = 5.0
local dt = {}
local function school_daytime(t)
    if t - (dt.look or -1e9) < DAYTIME_S then return end
    dt.look = t
    local okw, w = pcall(UEHelpers.GetWorld)
    local name = okw and w and w:IsValid() and w:GetFullName() or ""
    if not name:lower():find("uzuschool", 1, true) then dt = {look = t} return end
    if dt.world ~= name then dt = {look = t, world = name} end
    if not (dt.actor and dt.actor:IsValid()) then
        dt.actor = live("BC_WeatherActor_C")
        if not dt.actor then return end
    end
    local v = dt.actor.weather_data.global_day_time
    if type(v) ~= "number" or v ~= v or v < 0 then return end
    local m = math.floor(v * 0.6) % 1440                    -- (hours x 100 -> minutes from midnight)
    if m ~= dt.said then
        dt.said = m
        print(string.format("[ACRDailyGhosts] DAYTIME %02d:%02d\n", m // 60, m % 60))
    end
end
D._school_daytime = school_daytime                       -- (tests)

--- every frame (appui.lua)
function D.tick(t)
    pcall(dress, t)
    local okh, eh = pcall(weather_hold, t)
    if not okh then
        log("weather: %s", tostring(eh))
        wh.done = true
    end
    pcall(school_daytime, t)
    local oks, es = pcall(setup_preload, t)
    if not oks then
        log("setup: %s", tostring(es))
        car_setup = nil
    end
    local okd, ed = pcall(restore_damage, t)
    if not okd then
        log("damage: %s", tostring(ed))
        car_damage = nil
    end
    local okn, en = pcall(next_tick)
    if not okn then
        log("next stage: %s", tostring(en))
        next_job = nil
    end
    if not job then return end
    if job.wait > 0 then
        job.wait = job.wait - 1
        return
    end
    local f = job.steps[job.step]
    if not f then job = nil return end
    local ok, done = pcall(f, t)
    if not ok then
        fail(tostring(done):gsub("^.-:%d+: ", ""))
        return
    end
    if done and job then
        job.step = job.step + 1
        job.at = t
        job.wait = 6                     -- (a few frames between steps: the game's own calls settle)
    end
end

return D
