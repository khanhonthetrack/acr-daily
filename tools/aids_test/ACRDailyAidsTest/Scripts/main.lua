-- ACR Daily aids test (a tester's only, never shipped with the app; tools/aids_test/README.md, GitHub #191).
-- The question: the player's own ABS and traction control changed in the game's options BEFORE a stage loads: does the car
-- really drive with them so? (Changed on the start line, in the race's copy, the game says off and the car goes on with
-- them: 29 Nov 2026, client app.py aids_to_force.)
--
-- By itself, one step after the other, each one begun in the game's main menu:
--   on    both switched on; drive
--   off   both switched off; drive
--   done  both put back as they were found; nothing is touched any more
-- A step is over once a stage was driven DRIVEN_S on its clock and the main menu is back. The options are written in the
-- main menu only, never on a stage: what the stages get is the game's own doing.
--
-- What was found is on disk before anything is changed, and written once: closed or crashed at any point, the next start of
-- the game goes on from there and still ends with the player's own.
local UEHelpers = require("UEHelpers")
local DIR = (os.getenv("APPDATA") or ".") .. "\\ACR Daily\\"
local RESULT, STATE = DIR .. "aids-test-result.txt", DIR .. "aids-test-state.txt"
local VERSION = 1
local DRIVEN_S = 20            -- driven this long on the stage clock: a step's stage
local LINE_S = 0.05            -- a line about the wheels this often while the stage clock runs
local LOOK_S = 1.0             -- everything else is looked at this often
local SEARCH_S = 5.0           -- a search through all the game's objects that found nothing: again after this long
local ERRORS_MAX = 20

-- ---------------------------------------------------------------- the file
local out, errors = nil, {}
local function say(fmt, ...)
    out = out or io.open(RESULT, "a")
    local s = string.format(fmt, ...)
    if out then
        out:write(s .. "\n")
        out:flush()                                    -- (each line on disk: the game may crash after it)
    end
    print("[ACRDailyAidsTest] " .. s .. "\n")
end
local function try(what, fn, ...)
    if (errors[what] or 0) >= ERRORS_MAX then return nil end
    local ok, a, b = pcall(fn, ...)
    if ok then return a, b end
    errors[what] = (errors[what] or 0) + 1
    if errors[what] <= 3 then say("error %s: %s", what, tostring(a)) end
    return nil
end
local function name_of(o)                              -- (no Steam id or the like in it)
    return (o:GetFullName():gsub("%d%d%d%d%d%d%d+", "#"))
end

-- ---------------------------------------------------------------- where the test is: "<step> <abs found> <tc found>"
local step, found = "new", nil
local function load_state()
    local f = io.open(STATE, "r")
    if not f then return end
    local s, a, t = (f:read("a") or ""):match("^(%a+) ([01]) ([01])")
    f:close()
    if s == "on" or s == "off" or s == "done" then step, found = s, {a == "1", t == "1"} end
end
local function save_state(s)
    local f = io.open(STATE, "w")
    if not f then return false end
    f:write(string.format("%s %d %d\n", s, found[1] and 1 or 0, found[2] and 1 or 0))
    f:close()
    step = s
    return true
end

-- ---------------------------------------------------------------- the player's own options
local missed = {}
local function search(class, want)
    local t = os.clock()
    if missed[class] and t - missed[class] < SEARCH_S then return nil end
    for _, o in ipairs(FindAllOf(class) or {}) do
        local ok, yes = pcall(function() return o:IsValid() and not o:GetFullName():find("Default__", 1, true) and (not want or want(o)) end)
        if ok and yes then
            missed[class] = nil
            return o
        end
    end
    missed[class] = t
    return nil
end
local profile = nil
local function options()
    if not (profile and profile:IsValid()) then
        profile = search("AcrPlayerProfile")
        if profile then say("profile %s", name_of(profile)) end
    end
    return profile and profile.PlayerData.GameOptions.DrivingAids or nil
end
local function read_options()
    local d = options()
    if not d then return nil end
    return {d.bABSEnabled == true, d.bTCSEnabled == true}
end
local function same(a, b) return a and b and a[1] == b[1] and a[2] == b[2] end
local function words(x) return x and string.format("abs=%d tc=%d", x[1] and 1 or 0, x[2] and 1 or 0) or "?" end
local function write_options(want)
    local d = options()
    if not d then return end
    local was = read_options()
    if same(was, want) then return end
    d.bABSEnabled = want[1]
    d.bTCSEnabled = want[2]
    say("set %s was %s reads %s", words(want), words(was), words(read_options()))
end

-- ---------------------------------------------------------------- the main menu: a step begun, or the last one over
local WANT = {on = {true, true}, off = {false, false}}
local driven = false
local function in_main_menu()
    local w = UEHelpers.GetWorld()
    if not (w and w:IsValid() and w:GetFullName():find("MainMenu", 1, true)) then return false end
    return search("WB_MainMenu_C", function(o) return o:GetFullName():find("/Engine/Transient", 1, true) or o:GetFullName():find("PersistentLevel", 1, true) end) ~= nil
end
-- (last, once everything is put back: the names of the calls the game has for its options, for the feature to come)
local function calls()
    for _, path in ipairs({"/Script/acr.AcrPlayerProfile", "/Script/acr.AcrGameOptionsSubsystem", "/Script/acr.AcrMFDSettingsWidget"}) do
        local c = StaticFindObject(path)
        if c and c:IsValid() then
            local names = {}
            c:ForEachFunction(function(f) names[#names + 1] = f:GetFName():ToString() end)
            say("calls %s: %s", path, table.concat(names, " "))
        end
    end
end
local function menu()
    local now = read_options()
    if not now then return end                         -- (not there yet)
    if step == "new" then
        found = now
        if not save_state("on") then return end        -- (what was found can't be kept: nothing is changed)
        say("found %s", words(found))
        say("step on")
    elseif driven and step == "on" then
        if save_state("off") then say("step off") end
    elseif driven and step == "off" then
        write_options(found)
        if same(read_options(), found) and save_state("done") then
            say("step done, put back %s", words(read_options()))
            try("calls", calls)
        end
    end
    driven = false
    if WANT[step] then write_options(WANT[step]) end
end

-- ---------------------------------------------------------------- a stage: what the race and the dash say, and the wheels
local stage = nil                                      -- {world, part, vm, said, n, clock}
local function race_clock(pc)
    local rs = pc.PlayerState.RaceStateData
    return rs.bRaceTimeValid and rs.RaceTime or 0
end
local function stage_look(pc, clock)
    local s = stage
    if not (s.part and s.part:IsValid()) then
        local id = pc.PlayerState.ParticipantId:ToString()
        local p = id ~= "" and search("BC_RaceParticipant_C", function(o) return o.ID:ToString() == id end)
        s.part = p and p.RaceParticipantData or nil
    end
    if not (s.vm and s.vm:IsValid()) then
        s.vm = search("ViewmodelRace", function(o) return o:GetFullName():find("UIViewmodelManager", 1, true) end)
    end
    local race, dash
    if s.part then
        local d = s.part.DrivingAids
        race = {d.bABSEnabled == true, d.bTCSEnabled == true}
    end
    if s.vm then dash = {s.vm.ABSEnabled == true, s.vm.TCSEnabled == true} end
    local line = string.format("options %s | race %s | dash %s", words(read_options()), words(race), words(dash))
    if line ~= s.said then
        s.said = line
        say("aids clock=%.1f %s", clock, line)
    end
end
local wheels = nil                                     -- {pawn, anim, raw, sum, x, y, metres, t}
local function wheel_frame(pc, clock, t)
    local pawn = pc.Pawn
    if not (pawn and pawn:IsValid()) then wheels = nil return end
    local w = wheels
    if not w or w.pawn ~= pawn:GetAddress() or not w.anim:IsValid() then
        local anim = pawn.SuspensionsMesh:GetAnimInstance()
        if not (anim and anim:IsValid()) then return end
        w = {pawn = pawn:GetAddress(), anim = anim, sum = {0, 0, 0, 0}, metres = 0, t = t}
        wheels = w
        say("car %s", pawn:GetClass():GetFName():ToString())
    end
    local r, a = {}, w.anim.WheelRotations
    if #a < 4 then return end
    for i = 1, 4 do r[i] = a[i] end
    local at = pawn:K2_GetActorLocation()
    if w.raw then
        for i = 1, 4 do
            local d = r[i] - w.raw[i]
            if d > 180 then d = d - 360 elseif d < -180 then d = d + 360 end
            w.sum[i] = w.sum[i] + math.abs(d)
        end
        w.metres = w.metres + math.sqrt((at.X - w.x) ^ 2 + (at.Y - w.y) ^ 2) / 100
    end
    w.raw, w.x, w.y = r, at.X, at.Y
    if t - w.t >= LINE_S then
        -- W <clock> <seconds since the last> <metres> <how far each wheel turned: FL FR RL RR> <their raw values>
        stage.lines[#stage.lines + 1] = string.format("W %.2f %.3f %.3f %.2f %.2f %.2f %.2f %.2f %.2f %.2f %.2f", clock, t - w.t, w.metres,
            w.sum[1], w.sum[2], w.sum[3], w.sum[4], r[1], r[2], r[3], r[4])
        w.sum, w.metres, w.t = {0, 0, 0, 0}, 0, t
    end
end
local function flush_wheels()
    if stage and #stage.lines > 0 then
        out = out or io.open(RESULT, "a")
        if out then out:write(table.concat(stage.lines, "\n") .. "\n") out:flush() end
        stage.lines = {}
    end
end

-- ---------------------------------------------------------------- 
local look_t, last_t = -10, nil
local function tick()
    if step == "done" then return end
    local t = os.clock()
    last_t = t
    local pc = UEHelpers.GetPlayerController()
    if not (pc and pc:IsValid()) then return end
    local clock = 0
    if stage then
        local ok, c = pcall(race_clock, pc)
        clock = ok and type(c) == "number" and c or 0
        if clock > 0 and pc.Pawn then try("wheels", wheel_frame, pc, clock, t) end
        if clock >= DRIVEN_S and not driven then
            driven = true
            say("driven")
        end
    end
    if t - look_t < LOOK_S then return end
    look_t = t
    flush_wheels()
    local w = UEHelpers.GetWorld()
    local world = w and w:IsValid() and w:GetFullName() or ""
    if world:find("MainMenu", 1, true) then
        if stage then stage, wheels = nil, nil say("main menu") end
        if try("in_main_menu", in_main_menu) then try("menu", menu) end
        return
    end
    -- (a stage: the player's race state is there, and a car)
    local ok, c = pcall(race_clock, pc)
    if not ok or type(c) ~= "number" then return end
    local pawn = pc.Pawn
    if not (pawn and pawn:IsValid() and pcall(function() return pawn.SuspensionsMesh:GetAddress() end)) then return end
    if not stage or stage.world ~= world or (c == 0 and stage.clock > 0) then      -- (another stage, or the same again)
        flush_wheels()
        stage, wheels = {world = world, lines = {}, clock = 0}, nil
        say("stage step=%s %s", step, name_of(w))
    end
    stage.clock = c
    try("stage", stage_look, pc, c)
end

load_state()
say("ACR Daily aids test %d: started, step=%s found=%s", VERSION, step, words(found))
local function frame()
    try("tick", tick)
    return false
end
if type(LoopInGameThreadAfterFrames) == "function" then LoopInGameThreadAfterFrames(1, frame) else LoopInGameThreadWithDelay(1, frame) end
