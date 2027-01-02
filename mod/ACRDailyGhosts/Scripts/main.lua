-- ACR Daily ghost cars, in the game (a UE4SS Lua mod).
--
-- The ACR Daily app writes where the other drivers' cars are (live) to %APPDATA%\ACR Daily\ingame-ghosts.txt about
-- 60 times a second; this mod puts a real car there for each: the driver's own car model (its physics off, nothing
-- to hit), moved every frame, its wheels set where that car's wheels sit at rest (wheels.lua). It also writes the
-- game's camera to %APPDATA%\ACR Daily\ingame-camera.txt, so the app can put the names above the cars exactly.
--
-- ingame-ghosts.txt:   ACRDG 2 <seq> [<when>]
--                      <id> <class> <X> <Y> <Z> <Pitch> <Yaw> <Roll> [<VX> <VY> <VZ> <VPitch> <VYaw> <VRoll> [<seq>]]
--                      end [<seq>]
--   the game's units: cm, degrees (one line per car); <class>: the driver's own car ('/Game/Data/Vehicles/.../
--   BC_X.BC_X_C'), or '-' (unknown: your car's). <when>: the app's clock (s) at that pose; V..: how it moves, per
--   second. With them the car is moved on every frame between the app's updates, from where the app said it was at
--   <when> (the app's clock mapped onto this one), and a small difference when the next update comes is eased out
--   instead of jumped: smooth at any frame rate. Without them (an older app): placed where it says, when read.
--   The update's <seq> again at the end of each line and after "end": the app overwrites the file in place, so a read
--   in the middle of a write (lines of two updates) is told and skipped.
--                      warm <class> <how many> <seq>   (the models of the drivers on the stage: made ahead of time)
--                      name <id> <seq> <shown> <colour> <the name>   (the driver's name, drawn over their car by the
--                      game: hud.lua; shown 0: out of sight behind trees or a hill, as the app works it out)
-- ingame-camera.txt:   CAM <seq> <X> <Y> <Z> <Pitch> <Yaw> <Roll> <horizontal fov> <seq> M <mode> <seq> [N 1 <seq>]
--                      [S ... <seq>] [A ... <seq>] [V ... <seq>] [K <ok><id> <seq>] [H <id>... <seq>]
--                      (padded to 240 characters: the app reads up to 280; M: the game's mode, race_mode; N: the game
--                      draws the names, hud.lua, the app's window then doesn't; S / A / V: the race's settings and the
--                      player's driving aids, read_settings / read_aids; K: the driving camera, COCKPIT.tick (ok 1: an
--                      interior view); H: the cars hidden while in yours, near_hide: no name over them)
--
-- Both files are kept open for the game's whole life, and overwritten in place: opening a file that was just changed
-- costs the game several ms each time (Windows' virus check: the game thread went from 5 to 10 ms a frame with the
-- app's 60 updates a second, measured 2026-11-10); read and written through the open files, about 0.1 ms. The app's is
-- read by a thread of its own, so a read that Windows holds up doesn't hold the game up (appfile.lua, issue #201).
local UEHelpers = require("UEHelpers")

local TAG = "[ACRDailyGhosts] "
local DIR = (os.getenv("APPDATA") or ".") .. "\\ACR Daily\\"
local GHOSTS_FILE = DIR .. "ingame-ghosts.txt"
local CAMERA_FILE = DIR .. "ingame-camera.txt"
local TRACE_FLAG = DIR .. "ghost-trace.on"   -- (for testing: while it exists, each frame's cars go to ghost-trace.txt)
local STALE_S = 1.5              -- the app's file not changing for this long: ghosts hidden
local GONE_S = 0.5               -- a ghost missing from the file this long: removed
local AHEAD_S = 0.25             -- carried on at its speed at most this long past the app's last word
local EASE_S = 0.06              -- a difference between where a car was carried and the app's next word: eased out
local SNAP_CM = 300              -- a bigger one (a reset onto the road): jumped

local cars = {}                  -- id -> {actor, leader, cls, base, vel, t, err, err_t, seen_t}
local ghost_names = {}           -- id -> {text, shown, colour}: the drivers' names, from the app's file
local names_by_game = false      -- hud.lua loaded: it draws the names over the cars (camera line: N)
local NAME_UP = 170              -- a name this far over its car's root (cm)
local trace = nil                -- (testing: ghost-trace.txt open while ghost-trace.on exists)
local last_seq, last_new_t = nil, nil
local frame = 0
local cam_seq = 0
local spawned_this_frame = false
-- No car is made for a ghost until your own car has been on the stage SETTLE.S seconds. The game sets the race up
-- (FSM_PlayerRaceClient InitRace: FsmActionWaitCars, FlowExecutePlayers) after your car is in the world, and a car of
-- ours made meanwhile is one it takes for a driver of its race: EXCEPTION_ACCESS_VIOLATION reading 0x8, every time it
-- happened. Seen in the school's free drive, where other drivers are always there as it loads (the user's 17 Dec 2026
-- evening test with friends, twice; Doktor.cz and others on 0.2.24, 19 Dec 2026: crash stack DEB2C927...). Driving alone
-- there never crashed. (A global table: main.lua is at Lua's 200-locals limit.)
SETTLE = {S = 10, leader = nil, t = 0}
LOAD = require("ghostload")      -- (what the ghosts cost the game, kept down: its rules. A global: the same limit)
LOAD.s = LOAD.new()

local function log(fmt, ...) print(TAG .. string.format(fmt, ...) .. "\n") end
log("loaded")
-- Lua's own memory, cleared up a little at a time: at its usual pace (100) one page read ran nearly a whole round of it,
-- 17 MB, in ONE frame: 20 to 30 ms (measured 29 Dec 2026 in the menus with DAILIES open, issue #131). At 4 that round
-- takes many frames, and still goes faster than memory is used. All the mod's scripts share it.
pcall(collectgarbage, "incremental", 0, 4, 0)

-- Slow frames, in UE4SS.log (a player, 5 Dec 2026: "brief freezes every few seconds" in big events, ghost cars off too).
-- A frame of this mod's that took MS or more is one line: its parts (ghost cars, displays, pages) and what in it took
-- time (each FindAllOf, which walks every object of the engine, timed here for all the mod's scripts; each car made).
-- A game frame that took GAP_MS or more while this mod's own frames stayed quick is a line too: the freeze is not this
-- mod's. At most LINES a minute. moving: your car is driving (searches that found nothing wait for it to stop: may_search).
-- A global (main.lua is at Lua's 200 locals).
SLOW = {MS = 20, GAP_MS = 150, LINES = 30, minute = -1, said = 0, held = 0, list = {}, in_step = false,
        last = nil, mod_ms = 0, stage_frames = 0, moving = false, miss = {}}
function SLOW.say(fmt, ...)
    local m = math.floor(os.clock() / 60)
    if m ~= SLOW.minute then
        if SLOW.held > 0 then log("slow: %d more lines that minute not written", SLOW.held) end
        SLOW.minute, SLOW.said, SLOW.held = m, 0, 0
    end
    if SLOW.said >= SLOW.LINES then
        SLOW.held = SLOW.held + 1
        return
    end
    SLOW.said = SLOW.said + 1
    log(fmt, ...)
end
function SLOW.note(what, ms)                     -- (something in this frame that took time)
    if SLOW.in_step then
        local l = SLOW.list
        if #l < 40 then l[#l + 1] = {what, ms} end
    elseif ms >= SLOW.MS then
        SLOW.say("slow: %s %.0f ms (outside the frame loop)", what, ms)
    end
end
function SLOW.run(what, fn, ...)                -- (a part of the frame, timed: SLOW.note)
    local t0 = os.clock()
    local ok, e = pcall(fn, ...)
    SLOW.note(what, (os.clock() - t0) * 1000)
    return ok, e
end
function SLOW.missed(what)                       -- (a search that found nothing: told, not every time)
    local n = (SLOW.miss[what] or 0) + 1
    SLOW.miss[what] = n
    if n == 1 or n % 10 == 0 then
        SLOW.say("search for %s found nothing (miss %d on this stage)%s", what, n, SLOW.moving and ", driving" or "")
    end
end
if type(FindAllOf) == "function" then
    SLOW.find = FindAllOf
    FindAllOf = function(cls)
        local t0 = os.clock()
        local r = SLOW.find(cls)
        SLOW.note("search " .. tostring(cls), (os.clock() - t0) * 1000)
        return r
    end
end
function SLOW.frame(t0, parts)
    -- end of a frame of this mod's (t0: when it began; parts: {name, ms}...): told if slow; and the game's frame before
    -- it, if that was long while this mod's was not
    local t1 = os.clock()
    local ms = (t1 - t0) * 1000
    if SLOW.last and SLOW.stage_frames > 300 then
        local gap = (t0 - SLOW.last) * 1000
        if gap >= SLOW.GAP_MS and SLOW.mod_ms < SLOW.MS then
            SLOW.say("slow: game frame %.0f ms (this mod's frame before it: %.0f ms)%s", gap, SLOW.mod_ms,
                SLOW.moving and ", driving" or "")
        end
    end
    if ms >= SLOW.MS then
        local p, w = {}, {}
        for _, x in ipairs(parts) do
            if x[2] >= 1 then p[#p + 1] = string.format("%s %.0f", x[1], x[2]) end
        end
        for _, x in ipairs(SLOW.list) do
            if x[2] >= 1 then w[#w + 1] = string.format("%s %.0f ms", x[1], x[2]) end
        end
        SLOW.say("slow frame %.0f ms (%s)%s%s", ms, table.concat(p, ", "), #w > 0 and ": " .. table.concat(w, "; ") or "",
            SLOW.moving and ", driving" or "")
    end
    SLOW.last, SLOW.mod_ms, SLOW.list, SLOW.in_step = t1, ms, {}, false
    SLOW.sum(t0, ms, parts)
end
-- Every SUM_S on a stage, one line: the game's frames (how many, the long ones), this mod's share of them (its average
-- and its longest, each part's longest). A freeze report then says whether it was the mod's own frames or not.
SLOW.SUM_S = 10
-- Is your car driving? By where it was a moment ago (x, y, z in cm, at t), more than 2 m/s. Not by its GetVelocity: the
-- game moves a car itself and that says 0 at any speed (never once "driving" in 587 summaries of 10 s of stages being
-- driven, 0.2.25 to 0.2.28), so all that waits for the car to stop never did.
function SLOW.at(t, x, y, z)
    local p = SLOW.was
    if p and t > p[1] then
        SLOW.moving = math.sqrt((x - p[2]) ^ 2 + (y - p[3]) ^ 2 + (z - p[4]) ^ 2) / (t - p[1]) > 200
    end
    SLOW.was = {t, x, y, z}
end
function SLOW.sum(t0, ms, parts)
    local s = SLOW.win
    if not s or SLOW.stage_frames <= 300 then
        SLOW.win = {t = t0, n = 0, mod = 0, mod_max = 0, gap_max = 0, g33 = 0, g50 = 0, g100 = 0, parts = {}, sums = {}, last = t0}
        return
    end
    local gap = (t0 - s.last) * 1000
    s.last = t0
    s.n, s.mod = s.n + 1, s.mod + ms
    if ms > s.mod_max then s.mod_max = ms end
    if gap > s.gap_max then s.gap_max = gap end
    if gap >= 33 then s.g33 = s.g33 + 1 end
    if gap >= 50 then s.g50 = s.g50 + 1 end
    if gap >= 100 then s.g100 = s.g100 + 1 end
    for _, x in ipairs(parts) do
        if x[2] > (s.parts[x[1]] or 0) then s.parts[x[1]] = x[2] end
        s.sums[x[1]] = (s.sums[x[1]] or 0) + x[2]
    end
    if t0 - s.t >= SLOW.SUM_S then
        local p = {}
        for _, x in ipairs(parts) do
            p[#p + 1] = string.format("%s %.1f, %.2f a frame", x[1], s.parts[x[1]] or 0, (s.sums[x[1]] or 0) / math.max(1, s.n))
        end
        SLOW.say("frames: %d in %.0f s (%.0f a second), longest %.0f ms, %d of 33+ ms, %d of 50+, %d of 100+; this mod: " ..
                 "%.2f ms a frame, longest %.1f (%s)%s", s.n, t0 - s.t, s.n / (t0 - s.t), s.gap_max, s.g33, s.g50, s.g100,
                 s.mod / math.max(1, s.n), s.mod_max, table.concat(p, "; "), SLOW.moving and ", driving" or "")
        SLOW.win = {t = t0, n = 0, mod = 0, mod_max = 0, gap_max = 0, g33 = 0, g50 = 0, g100 = 0, parts = {}, sums = {}, last = t0}
    end
end

-- The player's controller without a search. UEHelpers' own GetPlayerController (UE4SS's, version 3) walks every object of
-- the engine each time it is asked, and its GetWorld asks it too: this mod asks both, on every frame (pawn, the pages,
-- drive.lua, hud.lua), so each frame of a stage paid several walks, ghost cars off too. In 10 drivers' logs of stages
-- driven (0.2.25 to 0.2.28, read 24 Dec 2026) the mod took 1 to 5.4 ms a frame, 7 to 27 % of it, and a walk was the
-- longest thing in half of its slow frames (24 ms the middle one, up to 232).
-- The game's own player (a LocalPlayer, there for the game's whole life) says which controller is its own now: a level
-- loaded, a restart, another car, always the one of the moment. Not to be read (between two levels, a game that changed):
-- searched for, as before. UEHelpers' table is this mod's own copy (each mod has its own Lua), so all its scripts get it.
MINE = {player = nil, said = nil}                -- (a global: main.lua is at Lua's 200 locals)
function MINE.install(H)
    local search = H.GetPlayerController
    H.GetPlayerController = function()
        if MINE.player then
            local ok, pc = pcall(function()
                local c = MINE.player:IsValid() and MINE.player.PlayerController or nil
                return c and c:IsValid() and c or nil
            end)
            if ok and pc then return pc end
        end
        local pc = search()
        local ok, p = pcall(function()
            if not pc:IsValid() then return nil end
            local x = pc.Player
            return x:IsValid() and x.PlayerController:GetAddress() == pc:GetAddress() and x or false
        end)
        MINE.player = ok and p or nil
        if not ok or p ~= nil then                       -- (a controller found: is its player to be read? said once)
            local how = MINE.player and "from the game's own player" or "searched for each time"
            if how ~= MINE.said then
                MINE.said = how
                log("the player's controller: %s", how)
            end
        end
        return pc
    end
end
MINE.install(UEHelpers)

-- This mod's clock (seconds, wall time since the game started: the C library's clock() on Windows), and the app's
-- clock mapped onto it: the app writes a file at most a frame or so before it is read here, so the smallest
-- (read here - written there) seen is the gap between the two clocks (it creeps up 1 ms a second, in case).
local now = os.clock
-- The cars are moved by the frame's own time (the game's frame length added up, kept to the wall clock): os.clock()
-- counts whole milliseconds, so at 100+ frames a second each frame's step was off by up to 15 %, a judder on a car the
-- camera follows (the user, 22 Nov 2026: "the car still stutters when broadcasting").
-- (Not the game's frame length: this mod runs at the start of a frame, before the game has measured it, so it read the
-- one before: on the game's uneven frames, 30 ms then 10 ms, the car moved by the wrong one and shook, measured on a
-- live driver, 22 Nov 2026. The wall clock as this frame starts: right but for its whole milliseconds.)
-- WATCH's last step, on disk as it happens (ghost-crumbs.txt): the game crashed while watching (22 Nov 2026) in a call
-- into the game no error catches; the next crash says which step it was in.
local crumbs_f = nil
function crumb(what)
    if not crumbs_f then
        crumbs_f = io.open(DIR .. "ghost-crumbs.txt", "w")
        if not crumbs_f then return end
    end
    crumbs_f:seek("set", 0)
    crumbs_f:write(string.format("%s %d %-40s\n", os.date("%H:%M:%S"), frame, what))
    crumbs_f:flush()
end
local fc_t = nil
local last_delta = 0                                   -- (the game's last frame length: kept for the trace only)
local GS = nil
local function frame_clock(ctx)
    local raw = os.clock()
    if fc_t and raw <= fc_t then raw = fc_t + 0.0002 end   -- (never the same moment twice)
    fc_t = raw
    if trace and ctx then                              -- (testing: the game's own frame length beside it)
        pcall(function()
            if not GS or not GS:IsValid() then GS = UEHelpers.GetGameplayStatics() end
            last_delta = GS:GetWorldDeltaSeconds(ctx)
        end)
    end
    return raw
end
local offset, offset_t = nil, nil
local function app_to_here(app_t, t)
    local d = t - app_t
    if offset == nil or d < offset + (t - offset_t) * 0.001 then
        offset, offset_t = d, t
    else
        offset, offset_t = offset + (t - offset_t) * 0.001, t
    end
    return app_t + offset
end

-- What the player's pawn is, by the game's own classes. (Never by asking it for a name only a car has: UE4SS answers any name with an
-- object that is there and not valid, so the main menu's camera went for a car of yours, its livery was asked for every 2 s, and what
-- that read now and then crashed the game, past any pcall: a return to the menu, 31 Dec 2026.) Global: main is at Lua's 200 locals.
PAWN = {CAR = "/Script/dmphysics.CarAvatar", MENU = "/Script/acr.OrbitCameraPawnBase", cls = {}}
function PAWN.is(p, path, unknown)
    local c = PAWN.cls[path]
    if not (c and c:IsValid()) then
        c = StaticFindObject(path)
        if not (c and c:IsValid()) then return unknown end          -- (another version of the game: as before)
        PAWN.cls[path] = c
    end
    return p:IsA(c)
end
local function pawn()
    local pc = UEHelpers.GetPlayerController()
    if pc and pc:IsValid() then
        local p = pc.Pawn
        if p and p:IsValid() and not PAWN.is(p, PAWN.MENU, false) then return p, pc end
        return nil, pc
    end
end

-- the app's file, read beside the game (appfile.lua: every 4 ms by a thread of acrnative.dll, no frame waits for it)
local ghosts_file = require("appfile").open(GHOSTS_FILE, "ghost cars", 4, 30)

local function read_ghosts(t)
    -- -> seq, the app's clock at it (or nil), {id -> {X, Y, Z, Pitch, Yaw, Roll, cls = , v = {per second} or nil}};
    -- nil when there is nothing new, or no whole update (being written: the next frame)
    local text = ghosts_file:text(t)
    if not text then return nil end
    local seq, when = text:match("^ACRDG 2 (%d+) ?([%d%.]*)")
    if not seq then return nil end
    local stop, tail = text:match("()\nend ?(%d*)")
    if not stop or (tail ~= "" and tail ~= seq) then return nil end     -- (no end yet, or another update's)
    local out, warm_now, names_now = {}, {}, {}
    for line in text:sub(1, stop):gmatch("\n([^\n]+)") do               -- (up to the end: never what lies after it)
        local w = {}
        for x in line:gmatch("%S+") do w[#w + 1] = x end
        if w[1] == "name" then                                           -- name <id> <seq> <shown> <colour> <the name>
            if w[3] ~= seq then return nil end
            local words = line:match("^name %S+ %S+ %S+ %S+ (.+)$")
            if words then names_now[w[2]] = {text = words, shown = w[4] == "1", colour = w[5]} end
        elseif w[1] == "flag" then                                       -- flag <id> <seq> <path>
            if w[3] ~= seq then return nil end
            local path = line:match("^flag %S+ %S+ (.+)$")
            if path then names_now["\0flag:" .. w[2]] = path end
        elseif w[1] == "mic" then                                        -- mic <id> <seq> <path>: they talk now
            if w[3] ~= seq then return nil end
            local path = line:match("^mic %S+ %S+ (.+)$")
            if path then names_now["\0mic:" .. w[2]] = path end
        elseif w[1] == "path" and #w >= 10 then                          -- path <id> <seq> <dt ms> X Y Z P Yw R ...
            if w[3] ~= seq then return nil end
            local poses = {}
            for i = 5, #w - 5, 6 do
                local p = {}
                for k = 0, 5 do p[k + 1] = tonumber(w[i + k]) end
                if p[6] then poses[#poses + 1] = p end
            end
            if #poses >= 2 then names_now["\0path:" .. w[2]] = {dt = (tonumber(w[4]) or 100) / 1000, poses = poses} end
        elseif w[1] == "path2" and #w >= 11 then                         -- path2 <id> <seq> <dt ms> <their clock ms> X Y Z P Yw R ...
            if w[3] ~= seq then return nil end
            local poses = {}
            for i = 6, #w - 5, 6 do
                local p = {}
                for k = 0, 5 do p[k + 1] = tonumber(w[i + k]) end
                if p[6] then poses[#poses + 1] = p end
            end
            local c0 = tonumber(w[5])
            if #poses >= 2 and c0 then
                names_now["\0path:" .. w[2]] = {dt = (tonumber(w[4]) or 100) / 1000, c0 = c0 / 1000, poses = poses}
            end
        elseif w[1] == "path3" and #w >= 12 then                         -- path3 <id> <seq> <dt ms> <clock at the first pose> <clock now> X Y Z P Yw R ...
            if w[3] ~= seq then return nil end
            local poses = {}
            for i = 7, #w - 5, 6 do
                local p = {}
                for k = 0, 5 do p[k + 1] = tonumber(w[i + k]) end
                if p[6] then poses[#poses + 1] = p end
            end
            local c0, cn = tonumber(w[5]), tonumber(w[6])
            if #poses >= 2 and c0 and cn then
                names_now["\0path:" .. w[2]] = {dt = (tonumber(w[4]) or 100) / 1000, c0 = c0 / 1000, now = cn / 1000,
                                                poses = poses}
            end
        elseif w[1] == "wlivery" then                                   -- wlivery <seq> <livery name...> (WATCH)
            if w[2] ~= seq then return nil end
            names_now["\0wlivery"] = line:match("^wlivery %S+ (.+)$")
        elseif w[1] == "wlook" then                                     -- wlook <seq> <look...> (a REPLAY: the car's damage now)
            if w[2] ~= seq then return nil end
            names_now["\0wlook"] = line:match("^wlook %S+ (.*)$") or ""
        elseif w[1] == "glass" and #w >= 3 then                        -- glass <1 / 0> <seq> (SEE on or off: the player's setting)
            if w[3] ~= seq then return nil end
            names_now["\0glass"] = w[2] ~= "0"
        elseif w[1] == "wrate" and #w >= 3 then                        -- wrate <rate> <seq> (a REPLAY played faster / slower / paused)
            if w[3] ~= seq then return nil end
            names_now["\0wrate"] = tonumber(w[2])
        elseif w[1] == "wdash" and #w >= 5 then                        -- wdash <rpm> <throttle> <gear> <seq> (WATCH: its sound)
            if w[5] ~= seq then return nil end
            names_now["\0wdash"] = {rpm = tonumber(w[2]) or 0, load = tonumber(w[3]) or 0, gear = tonumber(w[4]) or 1}
        elseif w[1] == "route" then                                      -- route <seq> <X> <Y>... (WATCH: the road ahead)
            if w[2] ~= seq then return nil end
            local pts = {}
            for i = 3, #w - 1, 2 do
                local x, y = tonumber(w[i]), tonumber(w[i + 1])
                if x and y then pts[#pts + 1] = {x, y} end
            end
            names_now["\0route"] = pts
        elseif w[1] == "aerial" then                                     -- aerial <seq> <X> <Y>... (WATCH, nobody on: the whole stage)
            if w[2] ~= seq then return nil end
            local pts = {}
            for i = 3, #w - 1, 2 do
                local x, y = tonumber(w[i]), tonumber(w[i + 1])
                if x and y then pts[#pts + 1] = {x, y} end
            end
            names_now["\0aerial"] = pts
        elseif #w >= 15 and w[15] ~= seq then return nil                 -- (a line of another update)
        elseif w[1] == "warm" and #w >= 4 then                           -- warm <class> <how many> <seq>
            if w[4] ~= seq then return nil end
            warm_now[w[2]] = tonumber(w[3]) or 0
        elseif w[1] == "watch" and #w >= 4 then                          -- watch <id> <camera> <seq> (WATCH)
            if w[4] ~= seq then return nil end
            names_now["\0watch"] = {id = w[2], cam = w[3]}
        elseif #w >= 8 then
            local g = {cls = w[2]}
            for i = 1, 6 do g[i] = tonumber(w[i + 2]) end
            if #w >= 14 then
                g.v = {}
                for i = 1, 6 do g.v[i] = tonumber(w[i + 8]) or 0 end
            end
            if g[1] and g[2] and g[3] and g[4] and g[5] and g[6] then out[w[1]] = g end
        end
    end
    for id, g in pairs(out) do                         -- (each car's path ahead on it, WATCH: on_path)
        local key = "\0path:" .. id
        if names_now[key] then g.path = names_now[key] end
    end
    for k in pairs(names_now) do
        if type(k) == "string" and k:sub(1, 6) == "\0path:" then names_now[k] = nil end
    end
    return seq, tonumber(when), out, warm_now, names_now
end

local function angle(a)            -- degrees, to -180..180
    return (a + 180) % 360 - 180
end

local watch_rate = 1                             -- a REPLAY's speed (the app's "wrate" line: 0 paused, 0.5, 2...; else 1)

local function carried_raw(c, t)
    -- where car c is at this mod's clock t: the app's last pose, moved on at its speed (at most AHEAD_S); a REPLAY
    -- standing (paused, or held at its end, the finish line) not moved on: carried on past the line between two
    -- updates and back each time, it stuttered there (the user, 26 Nov 2026)
    local b, v = c.base, c.vel
    if watch_rate == 0 then v = nil end
    local dt = math.max(0, math.min(AHEAD_S, t - c.t))
    local p = {}
    for i = 1, 6 do p[i] = b[i] + (v and v[i] or 0) * dt end
    return p
end

-- WATCH: the path ahead of a car (the app's "path" line: its poses every dt from t0 on, as it will be drawn: the
-- drivers are played back 1.5 s late, so the app knows where they go next). Drawn from it, on the mod's own clock,
-- through a smooth curve (Catmull-Rom): the app's updates may come late (its thread busy 25 ms at a time, once 150 ms+:
-- a stop-and-jump, the user's "laggy", 22 Nov 2026) without the car feeling it. nil past its end: carried as before.
-- Their stage clock is kept here too ("path2": each path says the clock at its first pose): it runs at the frame's
-- pace, nudged at most PLAY_WARP towards where the app says it is, so the app's updates (each placed by when it wrote
-- them, a millisecond or two either way, and its own clock eased 5 % at most) never step the car back or on.
local PLAY_WARP, PLAY_SNAP = 0.06, 0.5           -- (a little over the app's own 5 %: it always keeps up)
local function play_clock(c, t)
    local P = c.path
    local r = watch_rate or 1
    -- (the app sends one pose before now: their clock now is the second pose's. Taken as the first, the car was
    -- drawn a pose early, where the curve has no pose behind it, its speed swinging: the shake left, seen live on
    -- Bughuul 23 Nov 2026)
    -- (path3: the app says their clock now outright; its poses on a fixed grid of their clock, the same in every path)
    local target = (P.now or (P.c0 + P.dt)) + (t - P.t0) * r
    if not c.pc or not c.pc_t or math.abs(target - (c.pc + (t - c.pc_t) * r)) > PLAY_SNAP * math.max(1, r) then
        c.pc, c.pc_t = target, t
        return target
    end
    local dt = t - c.pc_t
    if dt > 0 then
        local err = target - (c.pc + dt * r)
        c.pc = c.pc + dt * r * (1 + math.max(-PLAY_WARP, math.min(PLAY_WARP, err)))
        c.pc_t = t
    end
    return c.pc
end

local function on_path(c, t)
    local P = c.path
    if not P or not P.t0 then return nil end
    local u
    if P.c0 then
        -- (drawn where the curve has a pose on each side: its first segment, with none before it, sped up and slowed
        -- down within every update, a judder; the app sends one pose before now for it, and a moment behind it the
        -- path before is used)
        local clock = play_clock(c, t)
        u = (clock - P.c0) / P.dt
        local Q = c.prev_path
        if u < 1 and Q and Q.c0 then
            local uq = (clock - Q.c0) / Q.dt
            if (uq >= 1 and uq <= #Q.poses - 3) or u < 0 then P, u = Q, uq end
        end
    else
        u = (t - P.t0) / P.dt
    end
    local n = #P.poses
    -- (a REPLAY standing at its path's last pose, its end: held there, not off the path and carried on)
    if watch_rate == 0 and n >= 1 and u > n - 1 and u < n + 1 then u = n - 1 end
    if u < 0 or u > n - 1 then return nil end
    local i = math.floor(u)
    local f = u - i
    local function at(k) return P.poses[math.max(1, math.min(n, k + 1))] end
    local p0, p1, p2, p3 = at(i - 1), at(i), at(i + 1), at(i + 2)
    local f2, f3 = f * f, f * f * f
    local out, vel = {}, {}
    for k = 1, 6 do
        local a0, a1, a2, a3 = p0[k], p1[k], p2[k], p3[k]
        if k >= 4 then                                 -- (angles: unwrapped round the second)
            a0 = a1 + angle(a0 - a1); a2 = a1 + angle(a2 - a1); a3 = a2 + angle(a3 - a2)
        end
        out[k] = 0.5 * ((2 * a1) + (-a0 + a2) * f + (2 * a0 - 5 * a1 + 4 * a2 - a3) * f2 + (-a0 + 3 * a1 - 3 * a2 + a3) * f3)
        vel[k] = 0.5 * ((-a0 + a2) + 2 * (2 * a0 - 5 * a1 + 4 * a2 - a3) * f + 3 * (-a0 + 3 * a1 - 3 * a2 + a3) * f2) / P.dt
    end
    return out, vel
end

local function carried(c, t)
    -- ... plus what is left of the difference being eased out (on a path: from it, the app's word only its fallback)
    local pp, pv = on_path(c, t)
    if pp then
        if watch_rate == 0 then pv = {0, 0, 0, 0, 0, 0} end     -- (a REPLAY standing: still)
        c.vel = pv
        c.base, c.t, c.err = pp, t, nil                -- (off its end: carried on from here, no jump)
        return pp
    end
    local p = carried_raw(c, t)
    if c.err then
        local k = math.exp(-(t - c.err_t) / EASE_S)
        if k < 0.005 then
            c.err = nil
        else
            for i = 1, 6 do p[i] = p[i] + c.err[i] * k end
        end
    end
    return p
end

local function took(c, g, t_pose, t)
    -- the app's new word on car c (pose g at this mod's clock t_pose), seen at t: from it on, the difference from
    -- where the car was being carried eased out (a reset: jumped)
    if g.path then                                     -- (WATCH: its path ahead, from now on: on_path)
        c.prev_path = c.path
        c.path = {t0 = t_pose, c0 = g.path.c0, now = g.path.now, dt = g.path.dt, poses = g.path.poses}
        if on_path(c, t) then
            -- (a car made while its paths were already coming had no base pose: never drawn, so WATCH went off and
            -- never came back on it; seen live, VBR_PAUL_MARTIN starting a new run, 24 Nov 2026)
            if not c.base then c.base, c.vel, c.t = g, g.v, t_pose end
            return
        end
    else
        c.path, c.prev_path, c.pc = nil, nil, nil
    end
    local before = c.base and carried(c, t)
    c.base, c.vel, c.t = g, g.v, t_pose
    if before then
        local after = carried_raw(c, t)
        local e = {before[1] - after[1], before[2] - after[2], before[3] - after[3],
                   angle(before[4] - after[4]), angle(before[5] - after[5]), angle(before[6] - after[6])}
        if math.abs(e[1]) + math.abs(e[2]) + math.abs(e[3]) < SNAP_CM then
            c.err, c.err_t = e, t
        else
            c.err = nil
        end
    end
end

local classes = {}               -- class path -> UClass (or false: could not load it)

-- A car model the game has not loaded yet, asked of its own loader, which reads it beside the game: LoadAsset holds the
-- game up for it, 190 to 360 ms a model (measured 28 Dec 2026: a freeze as a driver in another car joined your stage);
-- so, about a second, and no frame over 28 ms. -> the class, nil (being loaded: ask again), false (it can't be, or
-- not in LOAD.WAIT_S: LoadAsset's turn). One at a time.
LOAD.WAIT_S, LOAD.REST_S = 8, 0.3
function LOAD.fetch(path, t)
    local f = LOAD.fetching
    if f and f.path ~= path then
        if t - f.t < LOAD.WAIT_S then return nil end           -- (another one first)
        f = nil
    end
    if not f then
        f = {path = path, t = t}
        LOAD.fetching = f
        local ok, e = pcall(function()
            local K = StaticFindObject("/Script/Engine.Default__KismetSystemLibrary")
            LOAD.uuid = (LOAD.uuid or 41000) + 1
            K:LoadAssetClass(UEHelpers.GetWorld(), K:Conv_SoftClassPathToSoftClassRef(K:MakeSoftClassPath(path)), nil,
                {Linkage = 0, UUID = LOAD.uuid, ExecutionFunction = FName("None"), CallbackTarget = UEHelpers.GetPlayerController()})
        end)
        if not ok then
            log("loading %s beside the game: %s", path, tostring(e))
            LOAD.fetching = nil
            return false
        end
        return nil
    end
    local c = StaticFindObject(path)
    if c and c:IsValid() then
        f.seen = f.seen or t                                    -- (whole when it is found; a moment more all the same)
        if t - f.seen < LOAD.REST_S then return nil end
        log("%s loaded beside the game in %.1f s", path:match("([^/%.]+)_C$") or path, f.seen - f.t)
        LOAD.fetching = nil
        return c
    end
    if t - f.t < LOAD.WAIT_S then return nil end
    log("%s not loaded in %d s", path, LOAD.WAIT_S)
    LOAD.fetching = nil
    return false
end

local function class_for(path, me)   -- (nil: none to make now)
    -- your car's, for a car not known or not here: only once it is one. While a stage's film plays the player's pawn is
    -- the film's camera; a second one of those took the game down (28 Dec 2026)
    local function yours()
        local ok, car = pcall(function() return me.SuspensionsMesh:IsValid() end)
        return ok and car == true and me:GetClass() or nil
    end
    if path == "-" then return yours() end
    local c = classes[path]
    -- (a class only the mod loaded is the game's to free once no car of it is left: the pool emptied after 2 min, or
    -- the level gone. Kept here unchecked, the next car spawned from it would come from freed memory, a crash pcall
    -- can't catch; no ghost was made on the next stage, 21 Nov 2026. classes is also emptied in the menus: tick)
    if c and not c:IsValid() then c = nil end
    if c == nil then
        c = StaticFindObject(path)
        if not (c and c:IsValid()) or (LOAD.fetching and LOAD.fetching.path == path) then   -- (LOAD.fetch says when)
            c = LOAD.fetch(path, os.clock())
            if c == nil then return nil end
        end
        if not (c and c:IsValid()) then
            local ok, got = pcall(LoadAsset, path)
            c = StaticFindObject(path)
            if not (c and c:IsValid()) and ok and got and got.IsValid and got:IsValid() then c = got end
        end
        if not (c and c:IsValid()) then
            log("can't load %s: your car instead", path)
            c = false
        end
        classes[path] = c
    end
    return c or yours()
end

local function skinned(actor)
    local out = {}
    local cls = StaticFindObject("/Script/Engine.SkinnedMeshComponent")
    local comps = actor:K2_GetComponentsByClass(cls)
    local function add(c)
        if c and c.IsValid and c:IsValid() then out[c:GetFName():ToString()] = c end
    end
    if type(comps) == "table" then
        for _, c in pairs(comps) do add(c.get and c:get() or c) end
    else
        comps:ForEach(function(_, e) add(e:get()) end)
    end
    return out
end

-- The body keeps its own shape: never your car's pose (another car's bones opened its doors; and the game hides parts
-- of your car in some views, the bumper camera its rear panels, which a copy of your pose hid on the ghost too). The
-- crew: the same car as yours seats it like yours; another car's is hidden (seated like yours, their heads came
-- through a low roof: Stratos, Alpine, Fiat 124). The suspension never follows yours either (your car's wheels would
-- stick out of a narrower car): place_wheels() sets it.
local function crew(name)   -- Driver, CoDriver, HelmetCoDriver, SuitCodriver, ..., Pacenotes (the co-driver's book)
    return name:find("[Dd]river") ~= nil or name:find("Pacenote") ~= nil
end

local function follow_pose(ghost, me)
    local same = ghost:GetClass():GetFullName() == me:GetClass():GetFullName()
    local mine = skinned(me)
    for name, c in pairs(skinned(ghost)) do
        if crew(name) then
            if same and mine[name] then
                c:SetLeaderPoseComponent(mine[name], true, false)
            else
                c:SetVisibility(false, true)
            end
        end
    end
end

-- The wheels. A car without physics never moves its wheels itself: the game's suspension animation keeps the four
-- wheel positions (world, from when the car appeared) until something sets them, so a moving ghost left its wheels
-- behind. Each frame they are set from where the car is, at the car's resting wheel positions (wheels.lua: measured
-- in the game with each car as your own); a car not measured keeps where its model has them.
local BONES = {"EXT_FL_Tire", "EXT_FR_Tire", "EXT_RL_Tire", "EXT_RR_Tire"}   -- (the animation's wheel order)
local ok_rest, REST = pcall(require, "wheels")
if not ok_rest or type(REST) ~= "table" then
    log("no wheels.lua (%s): wheels where the models have them", tostring(REST))
    REST = {}
end

local function wheels_of(a)
    local r = REST[a:GetClass():GetFName():ToString()]
    if r then return r end
    local sm, out, size = a.SuspensionsMesh, {}, 0
    for i, b in ipairs(BONES) do
        local t = sm:GetSocketTransform(FName(b), 2)            -- (the car's own space, cm)
        out[i] = {t.Translation.X, t.Translation.Y, t.Translation.Z}
        size = size + math.abs(t.Translation.X) + math.abs(t.Translation.Y)
    end
    if size < 100 then return nil end                          -- (no pose yet: left as the game has them)
    return out
end

local function rotation(p, y, r)
    -- Unreal's rotator -> its axes (X, Y, Z in the world) and quaternion
    local sp, cp = math.sin(math.rad(p)), math.cos(math.rad(p))
    local sy, cy = math.sin(math.rad(y)), math.cos(math.rad(y))
    local sr, cr = math.sin(math.rad(r)), math.cos(math.rad(r))
    local ax = {cp * cy, cp * sy, sp}
    local ay = {sr * sp * cy - cr * sy, sr * sp * sy + cr * cy, -sr * cp}
    local az = {-(cr * sp * cy + sr * sy), cy * sr - cr * sp * sy, cr * cp}
    local hsp, hcp = math.sin(math.rad(p) / 2), math.cos(math.rad(p) / 2)
    local hsy, hcy = math.sin(math.rad(y) / 2), math.cos(math.rad(y) / 2)
    local hsr, hcr = math.sin(math.rad(r) / 2), math.cos(math.rad(r) / 2)
    local q = {X = hcr * hsp * hsy - hsr * hcp * hcy, Y = -hcr * hsp * hcy - hsr * hcp * hsy,
               Z = hcr * hcp * hsy - hsr * hsp * hcy, W = hcr * hcp * hcy + hsr * hsp * hsy}
    return ax, ay, az, q
end

-- quaternions (X, Y, Z, W): a * b (b turned first, in a's own axes), and a turn of `rad` about the car's own axis
local function qmul(a, b)
    return {X = a.W * b.X + a.X * b.W + a.Y * b.Z - a.Z * b.Y, Y = a.W * b.Y - a.X * b.Z + a.Y * b.W + a.Z * b.X,
            Z = a.W * b.Z + a.X * b.Y - a.Y * b.X + a.Z * b.W, W = a.W * b.W - a.X * b.X - a.Y * b.Y - a.Z * b.Z}
end
local function qaxis(x, y, z, rad)
    local s = math.sin(rad / 2)
    return {X = x * s, Y = y * s, Z = z * s, W = math.cos(rad / 2)}
end

-- The ground under each wheel (0.2, the user, 21 Nov 2026: "sometimes cars are levitating", "wheels are not moving"):
-- a ray straight down at each wheel, for the cars near the camera (c.close: detail()), a few times... every frame.
-- Each wheel then sits on it (within SUSP_CM of where it rests), the body follows the ground under its four wheels
-- (c.lift: eased, while the car is near the ground; in the air, the driver's own height), the wheels roll with the
-- car's speed and the front ones steer with how it turns.
local KSL = nil
local SUSP_CM = 14                 -- a wheel up or down this far from where it rests, at most
local LIFT_MAX = 45                -- the body moved this far at most to sit on the ground (more: in the air, left be)
local HIT = nil
local function ground(world, x, y, z, ignore)
    if not (KSL and KSL:IsValid()) then KSL = StaticFindObject("/Script/Engine.Default__KismetSystemLibrary") end
    local out = {}
    local ok, got = pcall(function()
        return KSL:LineTraceSingle(world, {X = x, Y = y, Z = z + 90.0}, {X = x, Y = y, Z = z - 160.0}, 0, false,
                                   ignore, 0, out, true, {R = 0, G = 0, B = 0, A = 0}, {R = 0, G = 0, B = 0, A = 0}, 0.0)
    end)
    if HIT == nil then                                  -- (once: how the game answers, in UE4SS.log)
        HIT = ok
        log("ground under the ghosts: %s %s", tostring(ok), ok and tostring(got) or tostring(got))
    end
    if not (ok and got) then return nil end
    local hz = nil
    pcall(function() hz = out.OutHit.ImpactPoint.Z end)
    if hz == nil then pcall(function() hz = out.ImpactPoint.Z end) end
    if hz == nil then pcall(function() hz = out.OutHit.Location.Z end) end
    return hz
end

local function place_wheels(c, g, t)
    if not c.wheels then return g end
    local ai = c.anim
    if not (ai and ai:IsValid()) then
        ai = c.actor.SuspensionsMesh:GetAnimInstance()
        if not (ai and ai:IsValid()) then return g end
        c.anim = ai
    end
    local ax, ay, az, q = rotation(g[4], g[5], g[6])
    local dt = c.wt and math.min(0.1, math.max(0, t - c.wt)) or 0
    c.wt = t
    -- how fast it goes along its own forward (the car's +Y), how fast it turns: from how the app says it moves
    local v = c.vel or {0, 0, 0, 0, 0, 0}
    local fwd = v[1] * ay[1] + v[2] * ay[2] + v[3] * ay[3]                          -- cm/s
    local radius = math.max(20, c.wheels[1][3])
    -- (about +X, the car's left: a positive turn takes the wheel's top backwards, so rolling forward is negative)
    c.spin = ((c.spin or 0) - fwd * dt / radius) % (2 * math.pi)
    local base = c.wheels[1][2] - c.wheels[3][2]
    local want = 0
    if math.abs(fwd) > 300 then
        want = math.atan(base * math.rad(v[5] or 0) / fwd)
        want = math.max(-0.55, math.min(0.55, want))
    end
    c.steer = (c.steer or 0) + (want - (c.steer or 0)) * math.min(1, dt * 8)
    -- the ground under each wheel (near the camera only): two wheels a frame for the nearest cars, one for the others, in
    -- turn, the rest as last found (a ray is 0.07 ms: four for each of ten cars were 2.7 ms a frame)
    local world = c.close and UEHelpers.GetWorld() or nil
    local at, offs, n, sum = {}, c.offs or {}, 0, 0
    if not world then offs = {} end
    c.offs, c.turn = offs, (c.turn or 0) % 4 + 1
    for i = 1, 4 do
        local l = c.wheels[i]
        at[i] = {X = g[1] + ax[1] * l[1] + ay[1] * l[2] + az[1] * l[3],
                 Y = g[2] + ax[2] * l[1] + ay[2] * l[2] + az[2] * l[3],
                 Z = g[3] + ax[3] * l[1] + ay[3] * l[2] + az[3] * l[3]}
        if world and (offs[i] == nil or LOAD.looks(c.nearest, i, c.turn)) then
            local gz = ground(world, at[i].X, at[i].Y, at[i].Z, {c.actor})
            offs[i] = gz and gz + l[3] - at[i].Z or false    -- (+: the wheel should be higher: in the ground now)
        end
        if offs[i] then n, sum = n + 1, sum + offs[i] end
    end
    local target = 0
    if n >= 3 and math.abs(sum / n) < LIFT_MAX then target = sum / n end
    c.lift = (c.lift or 0) + (target - (c.lift or 0)) * math.min(1, dt * 6)
    c.wd = c.wd or {}
    for i = 1, 4 do                                            -- (each wheel up / down from where it rests, cm)
        c.wd[i] = offs[i] and math.max(-SUSP_CM, math.min(SUSP_CM, offs[i] - c.lift)) or 0
    end
    local body = c.lift ~= 0 and {g[1], g[2], g[3] + c.lift, g[4], g[5], g[6]} or g
    wheels_under(c, body)
    return body
end

-- The wheels and their suspension (world transforms, in the animation) put under the body where it is drawn: `body`
-- (the car's root as drawn, lifted onto the ground). Again for WATCH's inside shots, which draw the body on a steadier
-- copy of its pose: the wheels left on the other one slid about outside the car, seen from the cockpit and the
-- passenger seat (the user, 27 Nov 2026).
function wheels_under(c, body)
    local ai = c.anim
    if not (c.wheels and ai and ai:IsValid()) then return end
    local ax, ay, az, q = rotation(body[4], body[5], body[6])
    local wt, st = ai.WheelTransforms, ai.SuspensionTransforms
    local qs = qmul(q, qaxis(0, 0, 1, c.steer or 0))           -- (front: turned about the car's up)
    for i = 1, 4 do
        local l = c.wheels[i]
        local d = (c.wd and c.wd[i]) or 0
        local p = {X = body[1] + ax[1] * l[1] + ay[1] * l[2] + az[1] * l[3],
                   Y = body[2] + ax[2] * l[1] + ay[2] * l[2] + az[2] * l[3],
                   Z = body[3] + ax[3] * l[1] + ay[3] * l[2] + az[3] * l[3] + d}
        local turn = i <= 2 and qs or q
        local w, s = wt[i], st[i]
        w.Translation, w.Rotation = p, qmul(turn, qaxis(1, 0, 0, c.spin or 0))   -- (rolling about its axle: the car's X)
        s.Translation, s.Rotation = p, turn
    end
end

local function transform(g)
    local half = math.rad(g[5]) / 2
    return {Rotation = {X = 0.0, Y = 0.0, Z = math.sin(half), W = math.cos(half)},
            Translation = {X = g[1], Y = g[2], Z = g[3]}, Scale3D = {X = 1.0, Y = 1.0, Z = 1.0}}
end

-- The ghost's dash screens (GaugeComponent: the gear screen on the dash) are stopped: while a ghost's one ticked,
-- YOUR car's went black (the same car as yours, the Skoda's gear screen, seen in the game 2026-11-10; it came back as
-- soon as the ghost's stopped ticking). Checked again now and then (quiet_gauges), in case the game starts it again.
local function gauges(a)
    local out = {}
    local comps = a:K2_GetComponentsByClass(StaticFindObject("/Script/Engine.ActorComponent"))
    local function add(c)
        if c and c.IsValid and c:IsValid() and c:GetClass():GetFName():ToString():find("Gauge") then
            out[#out + 1] = c
        end
    end
    if type(comps) == "table" then
        for _, c in pairs(comps) do add(c.get and c:get() or c) end
    else
        comps:ForEach(function(_, e) add(e:get()) end)
    end
    return out
end

local function quiet_gauges(c)
    for _, g in ipairs(c.gauges or {}) do
        if g:IsValid() and g:IsComponentTickEnabled() then g:SetComponentTickEnabled(false) end
    end
end

-- A ghost is a picture of a car: all that makes a car a car is stopped on it (its own update, its sound, dust and
-- smoke, damage, crew animations, the dash screens, and the update of each of its ~40 models); only its lights (night
-- stages) and its suspension (it places the wheels) go on. Its crew and its inside are drawn only when it is near
-- (NEAR_M, hidden again past FAR_M). Measured with 10 ghosts moving round in front of you (2026-11-10): the game
-- thread's time a frame went from 23 ms (5 without them) to about 9, the draw calls from 8600 to about 5000.
local KEEP_TICK = {SuspensionsMesh = true}
local KEEP_TICK_CLASS = {CarLightsComponent = true}
local NEAR_M, FAR_M = 40, 50
local GROUND_M = 150             -- the cars this near the camera sit on the ground (four rays down each, place_wheels)

local function trim(a, c)
    -- -> its crew's parts, its inside's (and the small parts: LOAD.small); on c: heads (the lights that light the road),
    -- casts (the parts that cast its shadow), mute (those that never do), dark (the lights nobody sees from outside),
    -- keeper (the game's own light switch, and in it the pass over the whole screen: LOAD_sss)
    a:SetActorTickEnabled(false)
    local scene = StaticFindObject("/Script/Engine.SceneComponent")
    local prim, lamp = StaticFindObject("/Script/Engine.PrimitiveComponent"), StaticFindObject("/Script/Engine.LightComponent")
    local crew_parts, inside = {}, {}
    c.heads, c.casts, c.mute, c.dark = {}, {}, {}, {}
    local comps = a:K2_GetComponentsByClass(StaticFindObject("/Script/Engine.ActorComponent"))
    local list = {}
    if type(comps) == "table" then
        for _, c in pairs(comps) do list[#list + 1] = c.get and c:get() or c end
    else
        comps:ForEach(function(_, e) list[#list + 1] = e:get() end)
    end
    for _, x in ipairs(list) do
        if x and x.IsValid and x:IsValid() then
            local cls, name = x:GetClass():GetFName():ToString(), x:GetFName():ToString()
            if cls == "CarLightsComponent" then c.keeper = x end
            if not KEEP_TICK[name] and not KEEP_TICK_CLASS[cls] and x:IsComponentTickEnabled() then
                x:SetComponentTickEnabled(false)
                if cls == "NiagaraComponent" or cls == "CarAudioComponent" then x:Deactivate() end
            end
            if x:IsA(scene) then
                if x:IsA(lamp) then
                    if LOAD.headlight(name) then
                        c.heads[#c.heads + 1] = x
                        x:SetCastShadows(false)
                    elseif not LOAD.outside(name) then
                        c.dark[#c.dark + 1] = x
                        x:SetHiddenInGame(true, false)
                    end
                elseif crew(name) then
                    crew_parts[#crew_parts + 1] = x
                elseif LOAD.small(name) and x:IsVisible() then
                    inside[#inside + 1] = x
                end
                if x:IsA(prim) and x.CastShadow then
                    if LOAD.casts(name) then
                        c.casts[#c.casts + 1] = x
                    else
                        c.mute[#c.mute + 1] = x
                        x:SetCastShadow(false)
                    end
                end
            end
        end
    end
    return crew_parts, inside
end

-- What the car gets by how near it is (LOAD.tier): its headlights on the road, its shadow; WATCH's own car: all of it,
-- its inside lights and the game's fine shadows too. Hidden with HiddenInGame, not SetVisibility: the game's light
-- switch sets that one back on every update of its own.
function LOAD.set(c, d, full)
    local was = c.tier
    local now = LOAD.tier(was, d, c.rank or 99, LOAD.s.max ~= nil, full)
    c.tier = now
    local function each(list, f) for _, x in ipairs(list or {}) do if x:IsValid() then f(x) end end end
    if not was or was.light ~= now.light then each(c.heads, function(x) x:SetHiddenInGame(not now.light, false) end) end
    if not was or was.shadow ~= now.shadow then each(c.casts, function(x) x:SetCastShadow(now.shadow) end) end
    if was and was.full ~= now.full then
        each(c.dark, function(x) x:SetHiddenInGame(not now.full, false) end)
        each(c.mute, function(x) x:SetCastShadow(now.full) end)
        c.keep_t, c.sss_off = nil, nil
    end
end
-- The game's own light switch on a ghost (its lamps on by night, off by day): let run for its first second, then for a
-- moment every 3 s, not on every frame (0.1 ms a car). The pass over the whole screen it brings: put out as soon as it
-- is there (made on its first update).
function LOAD.keep(c, t)
    local k = c.keeper
    if not (k and k:IsValid()) then return end
    if not c.sss_off then
        local s = k.SSSComponent
        if s and s:IsValid() then
            s:SetHiddenInGame(not (c.tier and c.tier.full), false)
            c.sss_off = true
        end
    end
    c.keep_t = c.keep_t or t
    local on = (c.tier and c.tier.full) or t - c.keep_t < 1 or (t - c.keep_t) % 3 < 0.05
    if on ~= c.keep_on then
        c.keep_on = on
        k:SetComponentTickEnabled(on)
    end
end
function LOAD.rank(here)                                   -- (c.rank: 1 the nearest to `here`; c.d: metres)
    local list = {}
    for _, c in pairs(cars) do
        local p = c.shown
        if p then
            c.d = math.sqrt((p[1] - here.X) ^ 2 + (p[2] - here.Y) ^ 2 + (p[3] - here.Z) ^ 2) / 100
            list[#list + 1] = c
        end
    end
    table.sort(list, function(a, b) return a.d < b.d end)
    for i, c in ipairs(list) do c.rank = i end
end

local function detail(c, me_loc, full)
    -- the crew (if it is shown at all: the same car as yours) and the inside, near only
    local d = c.d
    if not d then return end
    LOAD.set(c, d, full)
    c.close, c.nearest = d < GROUND_M, c.tier.wheels             -- (its wheels on the ground: place_wheels)
    local want = d < NEAR_M or (c.detail and d < FAR_M)
    if want == c.detail then return end
    c.detail = want
    for _, part in ipairs(c.inside) do
        if part:IsValid() then part:SetVisibility(want, false) end
    end
    if c.crew_shown then
        for _, part in ipairs(c.crew) do
            if part:IsValid() then part:SetVisibility(want, true) end
        end
        -- (WATCH's cockpit shot keeps its driver away: shown again here, the camera was inside their head, 22 Nov 2026)
        if c.driver_hidden and driver_visible then pcall(driver_visible, c, false) end
        if c.codriver_hidden and driver_visible then pcall(driver_visible, c, false, true) end   -- (the passenger-seat shot's)
    end
end

-- A ghost is hidden only while it is IN your car (its name stays: the app draws it): one driving through you filled the
-- screen. Close racing stays: a car side by side with you, or a few metres ahead or behind, is shown. "In your car":
-- its middle within OVERLAP_FWD of yours lengthways and OVERLAP_SIDE sideways (cars are 4.1-4.3 m long, 1.8 m wide:
-- wheels.lua), in your car's own axes (x = left, y = forward). In a chase view also within CAM_M of the camera (behind
-- your car: one passing through it). Shown again only a little further out (no blinking at the edge).
local OVERLAP_FWD, OVERLAP_SIDE, OVERLAP_UP = 400, 170, 300      -- cm
local CAM_M = 250
local CAM_OUT = 300                                              -- cm: the camera further from your car's middle: a chase view
local OUT = 60                                                   -- cm more to be shown again

local function near_hide(c, cam, me)
    local p = c.shown
    local was = c.near == true
    local m = was and OUT or 0
    local dx, dy, dz = p[1] - me.X, p[2] - me.Y, p[3] - me.Z
    local fwd = math.abs(-dx * me.sy + dy * me.cy)
    local side = math.abs(dx * me.cy + dy * me.sy)
    local inside = fwd < OVERLAP_FWD + m and side < OVERLAP_SIDE + m and math.abs(dz) < OVERLAP_UP + m
    local at_cam = me.cam_out and ((p[1] - cam.X) ^ 2 + (p[2] - cam.Y) ^ 2 + (p[3] - cam.Z) ^ 2) < (CAM_M + m) ^ 2
    local want = inside or at_cam == true                        -- (always true or false, never nil)
    if want == was then return end
    c.near = want
    c.actor:SetActorHiddenInGame(want)
end

-- A ghost makes no sound of its own, and must not START any either: the game's sound events are limited in how many
-- play at once (the tyres', FME_Wheel: 3), and a new one stops the oldest for good - YOUR car's, there first. A car
-- starts all its events as it comes into the world (before trim can stop them), so one ghost was enough: no tyre
-- sound for the rest of the stage, and in its replay (the user, 5 Dec 2026: "no tires sounds ... most noticable on
-- tarmac"; probed: one car made the mod's way and the tyres were gone). The events come from the car's sound
-- component's template (<car class>:CarAudio_GEN_VARIABLE): emptied while a ghost is made, put back right after, so
-- the ghost's component has none to start. The engine's and exhaust's are kept on the ghost (c.snd) for WATCH.
GHOST_SND_EVENTS = {"EngineEvent", "RadiatorEvent", "ExhaustEvent", "TransmissionEvent", "Turbo1Event", "Turbo2Event",
                    "WheelsEvent", "CollisionEvent", "DraggedCollisionEvent", "SuspensionEvent", "BumpstopEvent",
                    "AeroEvent", "WallReverbEvent", "RainEvent", "GearshiftEvent", "HandbrakeEvent", "DoorSlamEvent"}
local function spawn(me, g)
    local gs = UEHelpers.GetGameplayStatics()
    local t = transform(g)
    local cls = class_for(g.cls, me)
    if not cls then return nil end
    local a = gs:BeginDeferredActorSpawnFromClass(UEHelpers.GetWorld(), cls, t, 1, nil, 0)
    if not a or not a:IsValid() then return nil end
    a.bInitializePhysics = false                      -- a picture of a car: no physics, nothing to drive
    local emptied, snd = {}, {}                       -- {template, {field = event}}; the engine's and exhaust's
    pcall(function()
        local k = cls
        for _ = 1, 3 do                               -- (the car's own blueprint, then the ones it is made from)
            if not (k and k:IsValid()) then break end
            local tm = StaticFindObject(k:GetFullName():match("%s(.+)$") .. ":CarAudio_GEN_VARIABLE")
            if tm and tm:IsValid() then
                local kept = {}
                for _, f in ipairs(GHOST_SND_EVENTS) do
                    local ev = tm[f]
                    if ev and ev:IsValid() then
                        kept[f] = ev
                        if snd[f] == nil then snd[f] = ev end
                        tm[f] = nil
                    end
                end
                emptied[#emptied + 1] = {tm, kept}
            end
            k = k:GetSuperStruct()
        end
    end)
    local ok, e = pcall(function() gs:FinishSpawningActor(a, t, 0) end)
    for _, x in ipairs(emptied) do                    -- (always put back: the next car of yours needs them)
        for f, ev in pairs(x[2]) do pcall(function() x[1][f] = ev end) end
    end
    if not ok then error(e) end
    a:SetActorEnableCollision(false)
    -- (never SetInputEnabled(false) on it: the cars share one input set-up, and that switched off YOUR car's
    -- throttle and steering, for good, the first time a ghost came: seen in the game 2026-11-05)
    follow_pose(a, me)
    return a, snd
end

-- A car's damage as its meshes draw it (probed 27 Nov 2026): its destruction anim instance's deformation controls (the
-- dents: 15 on an i20, 0-1 each), its pieces' controls (a panel come off: bDetached) and its FX zones' damages
-- (scratches, 34). Read from your car as you drive (ingame-carlook.txt: the app keeps it with the replay); written on a
-- replay's car as its clock goes (the app's "wlook" line), the same numbers: a car the mod makes (no physics) takes them
-- and keeps them. As one line of words: "D <control>=<0-1>... P <piece>,<piece>... Z <zone>=<0-1>..." (only what isn't
-- as new; an empty look: a car as new).
watch_look = nil
local LOOK = {file = DIR .. "ingame-carlook.txt", every = 0.5, seq = 0, t = -1e9}   -- (one local: main's are at the limit)
function LOOK.anim(actor)
    -- (the destruction graph is linked into the car mesh's own anim instance, by the tag its CarDestruction names;
    -- looked up once per car: the scan below goes through every object)
    LOOK.cls = LOOK.cls or StaticFindObject("/Script/acr.CarDestructionAnimInstance")
    local ok, ai = pcall(function()
        local mesh, dest = actor.DeformableCollider, actor.CarDestruction
        if not (mesh and mesh:IsValid() and dest and dest:IsValid()) then return nil end
        return mesh:GetLinkedAnimGraphInstanceByTag(dest.LinkedAnimInstanceTag)
    end)
    if ok and ai and ai.IsValid and ai:IsValid() and LOOK.cls and ai:IsA(LOOK.cls) then return ai end
    -- (the scan: never while your car drives, and not again for 5 s after one found nothing: LOOK.write asks twice a
    -- second, WATCH's car each frame, and a car without it made the scan over and over, a freeze each time)
    if SLOW.moving or os.clock() - (LOOK.miss_t or -1e9) < 5 then return nil end
    for _, x in ipairs(FindAllOf("CarDestructionAnimInstance") or {}) do
        local oko, owner = pcall(function() return x:GetOwningActor() end)
        if oko and owner and owner:IsValid() and owner:GetAddress() == actor:GetAddress() then return x end
    end
    LOOK.miss_t = os.clock()
    SLOW.missed("look")
    return nil
end
function LOOK.read(actor, ai)
    ai = ai or LOOK.anim(actor)
    if not ai then return nil end
    local d, p, z = {}, {}, {}
    local dc, pc = ai.DeformationControls, ai.CarPieceControls
    for j = 1, #dc do
        local v = dc[j].DeformationPercentage
        if v > 0.005 then d[#d + 1] = string.format("%s=%.2f", dc[j].ControlName:ToString(), v) end
    end
    for j = 1, #pc do
        if pc[j].bDetached then p[#p + 1] = pc[j].ControlName:ToString() end
    end
    pcall(function()
        local zs = actor.CarFX.ZonesData
        for j = 1, #zs do
            local v = zs[j].Damages
            if v > 0.005 then z[#z + 1] = string.format("%d=%.2f", j, v) end
        end
    end)
    return string.format("D %s P %s Z %s", table.concat(d, " "), table.concat(p, ","), table.concat(z, " "))
end
function LOOK.put(actor, look, ai)
    ai = ai or LOOK.anim(actor)
    if not ai then return false end
    local d, p, z = {}, {}, {}
    local ds, ps, zs = (look or ""):match("^D (.-) P (.-) Z (.*)$")
    for k, v in (ds or ""):gmatch("(%S+)=([%d%.]+)") do d[k] = tonumber(v) end
    for k in (ps or ""):gmatch("[^,%s]+") do p[k] = true end
    for k, v in (zs or ""):gmatch("(%d+)=([%d%.]+)") do z[tonumber(k)] = tonumber(v) end
    local dc, pc = ai.DeformationControls, ai.CarPieceControls
    for j = 1, #dc do dc[j].DeformationPercentage = (d[dc[j].ControlName:ToString()] or 0) + 0.0 end
    for j = 1, #pc do pc[j].bDetached = p[pc[j].ControlName:ToString()] == true end
    pcall(function()
        local zl = actor.CarFX.ZonesData
        for j = 1, #zl do zl[j].Damages = (z[j] or 0) + 0.0 end
    end)
    return true
end

-- the replay's look on the car followed, as its clock goes (only when it changes); a car the look was put on goes back
-- to new before it is kept for another driver (park)
function LOOK.tick(c)
    local look = watch_look
    if look == nil or look == c.look then return end
    if not c.look_ai or not c.look_ai:IsValid() then c.look_ai = LOOK.anim(c.actor) end
    if c.look_ai and LOOK.put(c.actor, look, c.look_ai) then c.look = look end
end

-- See-through ghosts (players, 4 Dec 2026: "the ghost isn't transparent the closer you are to it"): a ghost within
-- SEE.NEAR_M of your car is drawn in its own window glass (its external glass: translucent, and made for the car's
-- meshes; the engine's own translucent materials can't be drawn on a skeletal mesh, the body came out plain grey), back
-- in its own materials past SEE.FAR_M. Those are kept meanwhile on its empty, never drawn "Mass" mesh: a reference the
-- game's garbage collector sees (a Lua one isn't: putting back a freed material crashed the game, livery_restore).
-- Driving only (WATCH: the camera is on the cars), never a car in another's paint (WATCH's), one car a check (8-13 ms
-- each way, 259-330 materials a car: probed in the game 4 Dec 2026). A global (main.lua is at Lua's 200 locals).
-- Players can switch it off (SETTINGS, "See-through up close": frames lost to the glass, 6 Dec 2026): SEE.on_ false,
-- each car's own materials back and no glass after.
SEE = {NEAR_M = 20, FAR_M = 26, frame = -1, on_ = true}
function SEE.parts(a)
    local list, mass = {}, nil
    local comps = a:K2_GetComponentsByClass(StaticFindObject("/Script/Engine.MeshComponent"))
    local function add(x)
        if x and x.IsValid and x:IsValid() then
            if x:GetFName():ToString() == "Mass" then mass = x else list[#list + 1] = x end
        end
    end
    if type(comps) == "table" then
        for _, x in pairs(comps) do add(x.get and x:get() or x) end
    else
        comps:ForEach(function(_, e) add(e:get()) end)
    end
    return list, mass
end
function SEE.glass(list)
    for _, x in ipairs(list) do
        for i = 0, x:GetNumMaterials() - 1 do
            local m = x:GetMaterial(i)
            local n = m and m:IsValid() and m:GetFName():ToString() or ""
            if n:find("Window") and not (n:find("FX") or n:find("Sticker") or n:find("Internal")) then return m end
        end
    end
    return nil
end
function SEE.on(c)
    local list, mass = SEE.parts(c.actor)
    local glass = mass and SEE.glass(list)
    if not glass then
        c.see_none = true                                  -- (a car without either: never tried again)
        return
    end
    local kept, k = {}, 0
    for _, x in ipairs(list) do
        for i = 0, x:GetNumMaterials() - 1 do
            mass:SetMaterial(k, x:GetMaterial(i))           -- (kept first, then swapped)
            kept[#kept + 1] = {x, i, k}
            k = k + 1
            x:SetMaterial(i, glass)
        end
    end
    c.see = {mass = mass, kept = kept}
end
function SEE.off(c)
    local s = c.see
    if not s then return end
    c.see = nil
    if not (c.actor:IsValid() and s.mass:IsValid()) then return end
    for _, e in ipairs(s.kept) do
        if e[1]:IsValid() then e[1]:SetMaterial(e[2], s.mass:GetMaterial(e[3])) end
    end
    for k = #s.kept - 1, 0, -1 do s.mass:SetMaterial(k, nil) end
end
function SEE.tick(c, me_loc, watching_now)
    -- (the nearest LOAD.GLASS_CARS only, and none while fewer cars are shown for the frame rate: a whole car of glass
    -- costs the card more than one in its paint, 1.5 to 2 ms a frame for ten of them round you)
    local may = SEE.on_ and not LOAD.s.max
    if c.see and (watching_now or c.painted or not may) then
        pcall(SEE.off, c)
        return
    end
    if watching_now or c.painted or not may or c.see_none or not c.shown or SEE.frame == frame then return end
    local p = c.shown
    local d = math.sqrt((p[1] - me_loc.X) ^ 2 + (p[2] - me_loc.Y) ^ 2 + (p[3] - me_loc.Z) ^ 2) / 100
    if not c.see and d < SEE.NEAR_M and (c.rank or 99) <= LOAD.GLASS_CARS then
        SEE.frame = frame
        local ok, e = pcall(SEE.on, c)
        if not ok then
            c.see_none = true
            log("see-through: %s", tostring(e))
        end
    elseif c.see and d > SEE.FAR_M then
        SEE.frame = frame
        pcall(SEE.off, c)
    end
end

-- Kept cars. Making a ghost costs the game about 45 ms (a hitch of a frame and a half at 30 frames a second, measured
-- 2026-11-11); hiding one and showing it again, under 1 ms. So a ghost that goes (out of range, or the app stops
-- telling) is hidden and kept for the next car of its model (POOL_MAX at most, POOL_KEEP_S each); and while your car
-- stands still (waiting at the start), the cars the app says are on the stage ("warm" lines) are made ahead of time,
-- one every WARM_S, so that none is made while you drive. 30 drivers setting off past you, 2 s apart: 30 frames of
-- 66-75 ms before, 0 after (all made while waiting).
local POOL_MAX = 10
local POOL_KEEP_S = 120
local WARM_S = 0.5
local pool = {}                  -- class path -> {car, ...}: hidden, trimmed, ready
local pooled = 0
local pool_leader = nil          -- (whose crew they follow: your car; another car of yours: they go)
local warm, warm_t = {}, -1e9

local function make(me, g, me_at)
    local t0 = os.clock()
    local a, snd = spawn(me, g)
    if not a then return nil end
    local c = {actor = a, leader = me_at, cls = g.cls, wheels = wheels_of(a), gauges = gauges(a), detail = true, snd = snd,
               crew_shown = a:GetClass():GetFullName() == me:GetClass():GetFullName()}
    c.crew, c.inside = trim(a, c)
    quiet_gauges(c)
    SLOW.note("car made " .. (tostring(g.cls):match("([^/%.]+)_C$") or tostring(g.cls)), (os.clock() - t0) * 1000)
    if trace then trace:write(string.format("# spawn %d %s\n", frame, g.cls)) end
    return c
end

local function destroy(c)
    if c.actor and c.actor:IsValid() then c.actor:K2_DestroyActor() end
end

local function park(c, t)
    if pooled >= POOL_MAX or c.painted or not c.actor:IsValid() then
        destroy(c)
        return
    end
    pcall(SEE.off, c)                                      -- (its own materials back: as new for the next driver)
    c.actor:SetActorHiddenInGame(true)
    if c.look and c.look ~= "D  P  Z " then                -- (a replay's damage on it: as new for the next driver)
        pcall(LOOK.put, c.actor, "", c.look_ai)
    end
    c.look = nil
    c.base, c.vel, c.err, c.shown, c.parked_t = nil, nil, nil, nil, t
    c.offs, c.d, c.rank, c.last = nil, nil, nil, nil
    pcall(function()                                       -- (a kept car's last two updates stopped as well)
        if c.keeper and c.keeper:IsValid() then c.keeper:SetComponentTickEnabled(false) end
        c.actor.SuspensionsMesh:SetComponentTickEnabled(false)
    end)
    c.keep_on, c.keep_t = false, nil
    pool[c.cls] = pool[c.cls] or {}
    table.insert(pool[c.cls], c)
    pooled = pooled + 1
end

local function take(cls, me_at)
    local list = pool[cls]
    while list and #list > 0 do
        local c = table.remove(list)
        pooled = pooled - 1
        if c.actor:IsValid() and c.leader == me_at then
            c.actor:SetActorHiddenInGame(false)
            c.actor.SuspensionsMesh:SetComponentTickEnabled(true)
            c.near = false                             -- (shown: near_hide hides it again if it comes back close)
            return c
        end
        destroy(c)
    end
    return nil
end

local function empty_pool(keep_s, t)
    -- the kept cars removed: all (keep_s nil), or those unused for longer than keep_s (a held one: after a minute, or
    -- WATCH off)
    for id, c in pairs(held_cars) do
        if not keep_s or not watching or t - c.held_t > 60 or not c.actor:IsValid() then
            held_cars[id] = nil
            destroy(c)
        end
    end
    for _, list in pairs(pool) do
        for i = #list, 1, -1 do
            local c = list[i]
            if not keep_s or t - c.parked_t > keep_s or not c.actor:IsValid() then
                table.remove(list, i)
                pooled = pooled - 1
                destroy(c)
            end
        end
    end
end

-- (WATCH: the car followed, in its driver's paint, is kept hidden for that driver alone (a global: main.lua is at Lua's
-- 200 locals). TV's replay takes the live car off for a few seconds and puts it back; destroyed as it went, it was made
-- and painted again at each cut back, a hitch there: the user, 1 Dec 2026, "The TV replay scene change is a bit lagging")
held_cars = {}                   -- id -> car: painted, hidden, for the same driver's return
local function remove(id, t, gone)
    -- a ghost goes: kept for the next of its model (gone: removed for good)
    local c = cars[id]
    cars[id] = nil
    if not c then return end
    if gone then destroy(c) return end
    if c.painted and watching and c.actor:IsValid() then
        c.actor:SetActorHiddenInGame(true)
        c.held_t = t
        held_cars[id] = c
        return
    end
    park(c, t)
end

local function warm_up(me, me_at, t)
    -- (while you stand still) one more car made ahead of time, of a model the app says may come and short of
    if spawned_this_frame or t - warm_t < WARM_S or pooled >= POOL_MAX then return end
    if SLOW.moving then return end
    for cls, want in pairs(warm) do
        local have = #(pool[cls] or {})
        for _, c in pairs(cars) do
            if c.cls == cls then have = have + 1 end
        end
        if have < want then
            local l, r = me:K2_GetActorLocation(), me:K2_GetActorRotation()
            local c = make(me, {l.X, l.Y, l.Z - 2000, 0, r.Yaw, 0, cls = cls}, me_at)   -- (made out of sight)
            spawned_this_frame, warm_t = true, t
            if c then park(c, t) end
            return
        end
    end
end

local cam_f = nil                              -- (the camera file, kept open)

-- The game's mode on the loaded stage: the race event the game made for it (its game state's RaceEventManagerComponent
-- .RaceEvent; checked in the game 2026-11-19): a Rally Weekend's (BC_RaceEventRally_C) has a
-- RaceEventRaceSettingsRallyWeekendComponent, a Single Rally Stage's is BC_RaceEventSingleEvent_C, Free Practice's
-- BC_RaceEventFreePractice_C, Time Attack's BC_RaceEventTimeAttack_C. -> 'weekend', 'single', 'practice', 'timeattack',
-- 'championship', 'other' (a race event, none of those), 'none' (no race event: the menus), 'unknown' (can't be told:
-- the game changed). The app counts a daily's or a time trial's run only in 'weekend' (app.py game_mode); the
-- game's save can't tell it before the finish (it writes the Rally Weekend once the stage is over).
local RW_SETTINGS = nil
local mode_now, mode_event, mode_frame = "none", nil, -1000

-- The race's settings on the loaded stage, as the game runs it (its race event's settings component: the fields of
-- RaceEventRaceSettingsComponent, probed in the game 2026-11-19, docs/hardcore-and-assists.md): manual respawn (0 off,
-- 1 full, 2 realistic), damage on (0 / 1), collisions, wear, mechanical failures (0 off, 1 light, 2 severe, 3
-- realistic), penalties (0 off, 1 light, 2 realistic), Hardcore (0 / 1), tyre damage (0 off, 1 light, 2 realistic, 3
-- severe) -> "rdcwfpht", one digit each, for the camera line (one word: a value can't be taken for the line's <seq>,
-- which ends each group); nil without a race event. The app checks them against the event's
-- rules on the start line (app.py settings_changed): a change in the game's menus is told before the run, not after.
-- (Only plain fields are read: reading every kind of field of the race event crashed the game in the probe.)
local settings_comp, settings_event, settings_now = nil, nil, nil
-- A search through every object of the engine (FindAllOf) that found nothing is not made again for MISS_S: such
-- searches, two to four times a second on the game's thread while a level loads (the race event there, the things
-- searched for not yet), slowed its loading screens to minutes (seen 24 Nov 2026).
local MISS_S = 5.0
local missed_at = {}
local function may_search(what)
    -- (while your car is driving, only every 30 s: one walk through every object froze the game for a moment, in the
    -- middle of a stage, every MISS_S, a player's "brief freezes every few seconds", 5 Dec 2026. Not never: what is
    -- first there on the move, the penalties, is still found)
    local t = os.clock()
    local at = missed_at[what]
    if at and t - at < (SLOW.moving and 30.0 or MISS_S) then return false end
    missed_at[what] = nil
    return true
end
local function search_missed(what)
    missed_at[what] = os.clock()
    SLOW.missed(what)
end
local SETTINGS_LIB = nil
local function game_settings_comp(ev)
    -- the race's settings component as the game itself gets it (what DRIVE writes, drive.lua), if it is this race
    -- event's. A search by owner alone can find another settings component of the same race event (a stage restarted,
    -- 25 Nov 2026: read as all Off, a DNF the stewards cancelled)
    if not (SETTINGS_LIB and SETTINGS_LIB:IsValid()) then
        SETTINGS_LIB = StaticFindObject("/Script/acr.Default__RaceEventUtilsFunctionLibrary")
    end
    local c = SETTINGS_LIB:GetRaceEventRaceSettingsComponent(UEHelpers.GetPlayerController())
    if c and c:IsValid() and c:GetOuter():GetAddress() == ev:GetAddress() then return c end
    return nil
end
local rules_comp, rules_event = nil, nil         -- (game_settings_comp's, for the values; settings_comp: the calendar too)
local function read_settings(ev)
    local at = ev:GetAddress()
    if rules_event ~= at or not (rules_comp and rules_comp:IsValid()) then
        local ok, c = pcall(game_settings_comp, ev)
        rules_comp, rules_event = ok and c or nil, at
    end
    if (settings_event ~= at or not (settings_comp and settings_comp:IsValid())) and
            (settings_event ~= at or may_search("settings")) then
        settings_comp, settings_event = nil, at
        for _, o in ipairs(FindAllOf("RaceEventRaceSettingsComponent") or {}) do
            local ok, mine = pcall(function()
                local outer = o:GetOuter()
                return outer and outer:IsValid() and outer:GetAddress() == at
            end)
            if ok and mine then settings_comp = o end
        end
        if not settings_comp then search_missed("settings") end
    end
    local s = (rules_comp and rules_comp:IsValid()) and rules_comp or settings_comp
    if not s then return nil end
    local o = s.RaceOptions
    local d = o.CarDamage
    local function b(x) return x and 1 or 0 end
    return string.format("%d%d%d%d%d%d%d%d", o.Respawn.ManualRespawn, b(d.bDamagesEnabled), d.Collisions, d.Wear,
        d.MechanicalFailures, s.RacePenaltyOptions.RacePenalty, b(s.HardCoreOptions.bHardCore),
        o.TyreManagement.TyresDamage)
end

-- The player's driving aids (probed 2026-11-19, docs/hardcore-and-assists.md): their race participant (the
-- BC_RaceParticipant_C whose ID is the player state's ParticipantId, LOCAL_PLAYER; in this level), its
-- RaceParticipantData.DrivingAids as the race applies them: gearbox (0 manual, 1 automatic), ABS, TC, starting handbrake
-- assist, clutch (0 manual, 1 automatic), start sequence (0 quick, 1 complete) -> "gatbcs"; and the game's race
-- viewmodel (the UI's own, UIViewmodelManager: what the car's dash shows, aids switched in the car too): ABS, TC,
-- gearbox, clutch -> "atgc". The app checks them against an event without aids on the start line, and any change during
-- a stage is a DNF (app.py _watch_run). The start sequence is the one the car was put on the stage with: changed in the
-- pause menu after that it reads as changed, but the car stands where it stood (28 Dec 2026).
local aid_part, aid_event, aid_vm, aid_start = nil, nil, nil, nil
local function bit(x) return x and 1 or 0 end
local function read_aids(ev)
    local at = ev:GetAddress()
    if (aid_event ~= at or not (aid_part and aid_part:IsValid())) and (aid_event ~= at or may_search("aids")) then
        aid_part, aid_event = nil, at
        local want = UEHelpers.GetPlayerController().PlayerState.ParticipantId:ToString()
        local level = ev:GetOuter():GetAddress()
        for _, o in ipairs(FindAllOf("BC_RaceParticipant_C") or {}) do
            local ok, mine = pcall(function()
                return o.ID:ToString() == want and o:GetOuter():GetAddress() == level
            end)
            if ok and mine then aid_part = o.RaceParticipantData end
        end
        if not aid_part then search_missed("aids") end
    end
    if not (aid_vm and aid_vm:IsValid()) and may_search("viewmodel") then
        aid_vm = nil
        for _, o in ipairs(FindAllOf("ViewmodelRace") or {}) do
            local ok, n = pcall(function() return o:GetFullName() end)
            if ok and n:find("UIViewmodelManager", 1, true) then aid_vm = o end
        end
        if not aid_vm then search_missed("viewmodel") end
    elseif not (aid_vm and aid_vm:IsValid()) then
        aid_vm = nil
    end
    local a, v = nil, nil
    if aid_part and aid_part:IsValid() then
        local d = aid_part.DrivingAids
        local start = d.StartSequenceOptions.StartSequenceType
        local pawn = UEHelpers.GetPlayerController().Pawn    -- (none in the menus: anything asked of it there but IsValid
        if pawn and pawn:IsValid() then                      -- crashes the game, past any pcall: 28 Dec 2026)
            if pawn:GetClass():GetFName():ToString():find("ServicePark", 1, true) then
                aid_start = nil
            elseif not aid_start then
                local okc, c = pcall(function() return pawn.CarDamage end)
                if okc and c and c.IsValid and c:IsValid() then aid_start = start end     -- (a car, no camera)
            end
        end
        a = string.format("%d%d%d%d%d%d", d.Transmission, bit(d.bABSEnabled), bit(d.bTCSEnabled),
            bit(d.bHandbrakeStartingHelp), bit(d.bAutomaticClutch), aid_start or start)
    end
    if aid_vm then
        local ok, s = pcall(function()
            return string.format("%d%d%d%d", bit(aid_vm.ABSEnabled), bit(aid_vm.TCSEnabled), aid_vm.Transmission,
                bit(aid_vm.bAutoClutch))
        end)
        v = ok and s or nil
    end
    return a, v
end
local aids_now, dash_now = nil, nil

-- The Rally Weekend's stage being driven as the game runs it (0.2): its track, weather, start time, time speed,
-- wetness, grip, random / dynamic weather, and its place in the calendar, to %APPDATA%\ACR Daily\ingame-setup.txt
-- ("ACRSETUP <n> <track> <weather> <seconds> <speed> <wet %> <grip> <random> <dynamic> <index> <ours> <snow %>" / "ACRSETUP <n> none",
-- then "end <n>"), written when it changes. A run set up in the running game (drive.lua) is checked against it: the
-- game's save holds the set-up only once its results screen is left (it showed the one before as the screen came up,
-- 20 Nov 2026), so the app can't judge such a run from the save's first write (ingamedrive.py setup_changed).
local SETUP_FILE = DIR .. "ingame-setup.txt"
local UTIL = nil
local setup_now, setup_written, setup_f, setup_n = nil, false, nil, 0
local function read_setup(ev)
    local s = settings_comp                              -- (read_settings': this race event's settings)
    if not (s and s:IsValid()) then return nil end
    if not (UTIL and UTIL:IsValid()) then UTIL = StaticFindObject("/Script/acr.Default__RaceEventUtilsFunctionLibrary") end
    local i = UTIL:GetRallyWeekendSubEventIndex(UEHelpers.GetPlayerController())
    local sub = s.RallyWeekendCalendar.RallyWeekendSubEvents[i + 1]
    if not sub then return nil end
    local w = sub.WeatherOptions
    -- (last: did ACR DAILY take the game here? appui.lua's _G.ACRDAILY_OURS: 1 / 0, "-" with no appui)
    local o = rawget(_G, "ACRDAILY_OURS")
    return string.format("%s %d %d %d %d %d %d %d %d %s %d", sub.TrackId:ToString(), w.Preset.WeatherType,
        math.floor(w.StartingTime.TimeSeconds + 0.5), w.TimeSpeed, math.floor(w.StartingWetness * 100 + 0.5),
        w.StartingGripLevel, w.Preset.bRandom and 1 or 0, w.bDynamicWeather and 1 or 0, i,
        o == nil and "-" or (o and "1" or "0"), math.floor((w.StartingAccumulatedSnow or 0) * 100 + 0.5))
end
local function write_setup()
    local line = setup_now or "none"
    if line == setup_written then return end
    if not setup_f then setup_f = io.open(SETUP_FILE, "w") end
    if not setup_f then return end
    setup_n = setup_n + 1
    local body = string.format("ACRSETUP %d %s\nend %d\n", setup_n, line, setup_n)
    setup_f:seek("set", 0)
    setup_f:write(body .. string.rep(" ", 120 - #body))
    setup_f:flush()
    setup_written = line
end

local function race_mode()
    if frame - mode_frame < 30 then return mode_now end   -- (twice a second is enough: it changes with a level)
    mode_frame = frame
    settings_now, aids_now, dash_now = nil, nil, nil
    setup_now = nil                                     -- (read again below for a Rally Weekend's race event)
    local ok, m = pcall(function()
        local world = UEHelpers.GetWorld()
        if not (world and world:IsValid()) then return "none" end
        local gs = world.GameState
        if not (gs and gs:IsValid()) then return "none" end
        local rem = gs.RaceEventManagerComponent
        if not (rem and rem.IsValid and rem:IsValid()) then return "none" end
        local ev = rem.RaceEvent
        if not (ev and ev.IsValid and ev:IsValid()) then return "none" end
        local sok, s = pcall(read_settings, ev)
        settings_now = sok and s or nil
        if mode_now == "weekend" and mode_event == ev:GetAddress() then
            local wok, w = pcall(read_setup, ev)
            setup_now = wok and w or nil
        end
        local aok, a, v = pcall(read_aids, ev)
        if aok then aids_now, dash_now = a, v end
        local at = ev:GetAddress()
        if at == mode_event and mode_now ~= "unknown" and mode_now ~= "none" then return mode_now end
        mode_event = at
        if not (RW_SETTINGS and RW_SETTINGS:IsValid()) then
            RW_SETTINGS = StaticFindObject("/Script/acr.RaceEventRaceSettingsRallyWeekendComponent")
        end
        if not (RW_SETTINGS and RW_SETTINGS:IsValid()) then return "unknown" end
        local comps = ev:K2_GetComponentsByClass(RW_SETTINGS)
        if comps and #comps > 0 then return "weekend" end
        local cn = ev:GetClass():GetFName():ToString():lower()
        if cn:find("singleevent", 1, true) then return "single" end
        if cn:find("practice", 1, true) then return "practice" end       -- (BC_RaceEventFreePractice_C)
        if cn:find("timeattack", 1, true) then return "timeattack" end   -- (BC_RaceEventTimeAttack_C)
        if cn:find("championship", 1, true) then return "championship" end
        return "other"
    end)
    if not ok then log("mode: %s", tostring(m)) end
    pcall(write_setup)
    local was = mode_now
    mode_now = ok and m or "unknown"
    if mode_now == "none" then aid_start = nil end       -- (between two stages, the menus)
    if mode_now ~= was then log("mode: %s", mode_now) end
    return mode_now
end

-- The penalties on the stage so far, as the game keeps them while it runs (RacePenaltyPlayerData: PenaltyTotalTime in
-- seconds, bDisqualify; probed 22 Nov 2026). The stage clock stops at the finish line, so the clock plus these is the
-- time with penalties there, before the results screen and the loading after it (the game hangs on that loading, often
-- on Turini, and saves nothing: the user, 22 Nov 2026). The app keeps what it read at the finish and uses it only if the
-- game never saves the run's result.
penalty_now = nil                -- {ms, disqualified 0/1}, or nil (no stage, none found)
local pen_obj, pen_name, pen_look, penalty_seen = nil, nil, -1e9, nil
local function read_penalty(t, held)      -- (held: no car of yours on, so only the one already found, while it is there)
    if t - pen_look < 0.25 then return end
    pen_look = t
    local ok_s, same = pcall(function() return pen_obj and pen_obj:IsValid() and pen_obj:GetFullName() == pen_name end)
    if not (ok_s and same) and (held or not may_search("penalty")) then
        pen_obj, penalty_now = nil, nil
        return
    end
    if not (ok_s and same) then
        -- yours: the one on your player state (the stage's other cars, the game's AI, have their own: 22 Nov 2026)
        pen_obj, pen_name = nil, nil
        local mine = nil
        pcall(function()
            local ps = UEHelpers.GetPlayerController().PlayerState
            if ps and ps:IsValid() then mine = ps:GetFullName():match("^%S+%s+(.+)$") end
        end)
        if mine then
            for _, x in ipairs(FindAllOf("RacePenaltyPlayerData") or {}) do
                local okn, n = pcall(function() return x:GetFullName() end)
                if okn and x:IsValid() and n:find(mine .. ".", 1, true) then
                    pen_obj, pen_name = x, n
                    break
                end
            end
        end
        if not pen_obj then search_missed("penalty") end
        if pen_name ~= penalty_seen then
            penalty_seen = pen_name
            log("penalties read from %s", tostring(pen_name))
        end
    end
    if not pen_obj then
        penalty_now = nil
        return
    end
    local ok, ms, dq = pcall(function()
        return math.floor((pen_obj.PenaltyTotalTime or 0) * 1000 + 0.5), pen_obj.bDisqualify and 1 or 0
    end)
    penalty_now = ok and {ms, dq} or nil
end

-- Your car's livery as the game has it on now (its AcrLivery ID: the official row, or "usergen_<folder>": probed 22 Nov
-- 2026), to ingame-livery.txt when it changes: the app sends it with your car, and those watching you see it.
local LIVERY_FILE = DIR .. "ingame-livery.txt"
local livery_said, livery_look = nil, -1e9
local function tell_livery(me, t)
    if t - livery_look < 2.0 then return end
    livery_look = t
    if rawget(_G, "watching") then return end          -- (WATCH paints your car in theirs: not yours)
    local ok, id = pcall(function()
        local c = me.LiveryCustomization                 -- (IsValid before anything is asked of it: a car just made has none yet)
        return c and c:IsValid() and c.CurrentLivery.ID:ToString() or nil
    end)
    if not ok or not id or id == "" or id == "None" or id == livery_said then return end
    local f = io.open(LIVERY_FILE, "w")
    if f then
        f:write(id .. "\n")
        f:close()
        livery_said = id
    end
end

-- Your car's damage, to ingame-damage.txt 4 times a second while you have a car (the app keeps what it says at the
-- finish line and sends it with the stage: after a crash of the game past the line, the next stage starts with the car
-- as it finished, drive.lua; the user, 24 Nov 2026). Each damageable part's life points (100: intact), as the game keeps
-- them on the car's CarDamageComponent (NamedParts), only those below 100:
--   ACRDMG <seq> <part>=<life points> ... end <seq>      (or "ACRDMG <seq> none end <seq>": no car of yours)
-- (kept open and written over in place, padded, as the camera file: probed in the game 24 Nov 2026)
local DAMAGE_FILE = DIR .. "ingame-damage.txt"
local dmg_f, dmg_seq, dmg_comp, dmg_of, dmg_look = nil, 0, nil, nil, -1e9
local function car_damage_comp(car)
    -- the car's own CarDamage component (a property of the game's car blueprint), looked up once per car. Never by
    -- FindAllOf: walking every object of the engine 4 times a second slowed the game's loading screens from 1 minute to
    -- 6 and more (seen 24 Nov 2026, while there was no car to find)
    local at = car:GetAddress()
    if dmg_of == at then
        if dmg_comp == false then return nil end
        local ok, valid = pcall(function() return dmg_comp:IsValid() end)
        if ok and valid then return dmg_comp end
    end
    dmg_comp, dmg_of = false, at
    local ok, c = pcall(function() return car.CarDamage end)
    if ok and c and c.IsValid and c:IsValid() then dmg_comp = c end
    return dmg_comp or nil
end
function car_parts(car)
    -- {part = life points} of a car's damageable parts (every part), or nil
    local comp = car and car_damage_comp(car)
    if not comp then return nil end
    local out = {}
    comp.NamedParts:ForEach(function(k, v)
        local p = v:get()
        out[k:get():ToString()] = p.LifePoints
    end)
    return out
end
local function write_damage(me, t)
    if t - dmg_look < 0.25 then return end
    dmg_look = t
    if not dmg_f then
        dmg_f = io.open(DAMAGE_FILE, "w")
        if not dmg_f then return end
    end
    dmg_seq = dmg_seq + 1
    local words = {}
    -- past the finish line: the car as it crossed it (drive.lua keeps it, ACRDAILY_FINISH), not what came after
    local fin = rawget(_G, "ACRDAILY_FINISH")
    local parts = fin and fin.parts or (me and car_parts(me))
    if parts then
        for k, lp in pairs(parts) do
            if type(lp) == "number" and lp < 99.95 then words[#words + 1] = string.format("%s=%.1f", k, lp) end
        end
        table.sort(words)
    else
        words[1] = "none"
    end
    local line = string.format("ACRDMG %d %s end %d", dmg_seq, table.concat(words, " "), dmg_seq)
    dmg_f:seek("set", 0)
    dmg_f:write(line .. string.rep(" ", math.max(0, 1500 - #line)) .. "\n")
    dmg_f:flush()
end

-- Your car's damage as its meshes draw it (LOOK.read above), for the app's replay of the run (so a replay shows its
-- dents and panels as they came): ingame-carlook.txt, written over in place every LOOK_S while it changes,
--   ACRLOOK <seq> <look> end <seq>        ("ACRLOOK <seq> none end <seq>": no car of yours)
function LOOK.write(me, t)
    local L = LOOK
    if t - L.t < L.every then return end
    L.t = t
    local look = nil
    if me then
        local at = me:GetAddress()
        if L.of ~= at or not (L.ai and L.ai:IsValid()) then L.of, L.ai = at, L.anim(me) end
        if L.ai then look = L.read(me, L.ai) end
    end
    look = look or "none"
    if look == L.last and L.f then return end
    L.last = look
    if not L.f then
        L.f = io.open(L.file, "w")
        if not L.f then return end
    end
    L.seq = L.seq + 1
    local line = string.format("ACRLOOK %d %s end %d", L.seq, look, L.seq)
    L.f:seek("set", 0)
    L.f:write(line .. string.rep(" ", math.max(0, 1500 - #line)) .. "\n")
    L.f:flush()
end

-- The car you sit in, as its files name it (BC_<name>_C), or nil: for a replay in a mod's car. (Its name in the telemetry isn't its
-- id, and the game's save has the car before: written only as a stage is left, seen 31 Dec 2026.) Asked once a car.
function LOOK.car(pc)
    local p = pc.Pawn
    if not (p and p:IsValid()) then return nil end
    local at = p:GetAddress()
    if LOOK.car_of ~= at then
        LOOK.car_of = at
        local name = p:GetClass():GetFName():ToString():match("^BC_(%w+)_C$")
        LOOK.car_name = name and #name <= 40 and not name:find("ServicePark", 1, true) and name or nil
    end
    return LOOK.car_name
end

local function write_camera(pc)
    local cm = pc and pc.PlayerCameraManager
    if not (cm and cm:IsValid()) then return end
    if not cam_f then
        cam_f = io.open(CAMERA_FILE, "w")          -- (made once; then overwritten in place)
        if not cam_f then return end
    end
    local l, r = cm:GetCameraLocation(), cm:GetCameraRotation()
    cam_seq = cam_seq + 1
    local line = string.format("CAM %d %.2f %.2f %.2f %.4f %.4f %.4f %.4f %d", cam_seq, l.X, l.Y, l.Z, r.Pitch, r.Yaw,
        r.Roll, cm:GetFOVAngle(), cam_seq)
    -- the game's mode (race_mode): "M <mode> <seq>"; the race's settings (read_settings): "S <rdcwfpht> <seq>"
    line = line .. string.format(" M %s %d", race_mode(), cam_seq)
    if names_by_game then line = line .. string.format(" N 1 %d", cam_seq) end
    if settings_now then line = line .. string.format(" S %s %d", settings_now, cam_seq) end
    -- the player's driving aids (read_aids): "A <gatbc> <seq>", the car's as its dash shows them: "V <atgc> <seq>"
    if aids_now then line = line .. string.format(" A %s %d", aids_now, cam_seq) end
    if dash_now then line = line .. string.format(" V %s %d", dash_now, cam_seq) end
    -- WATCH: the camera shot on now (tv, onboard, heli...): "W <shot> <seq>" (the app's broadcast shows it)
    -- the penalties the game has given on this stage so far: "P <ms> <disqualified 0/1> <seq>" (read_penalty)
    if penalty_now then line = line .. string.format(" P %d %d %d", penalty_now[1], penalty_now[2], cam_seq) end
    -- COPILOT: the game's own co-driver off (codriver_off): "C <1/0> <seq>"
    if codriver_now then line = line .. string.format(" C %d %d", codriver_now, cam_seq) end
    -- COCKPIT: active driving camera status (cockpit_tick): "K <ok 0/1><cam_id 0-9> <seq>"
    if cockpit_now then line = line .. string.format(" K %d%d %d", cockpit_now[1], cockpit_now[2], cam_seq) end
    -- STEERING: what the car is steered with: "T <- | k | p | w<vendor><product>> <seq>" (STEERING.tick)
    if steer_now then line = line .. string.format(" T %s %d", steer_now, cam_seq) end
    -- the ghost cars shown at most, while there are fewer for the frame rate's sake: "G <n> <seq>" (LOAD)
    if LOAD.s.max then line = line .. string.format(" G %d %d", LOAD.s.max, cam_seq) end
    -- the game's own replay or Photo Mode on screen (hud.lua say_replay): "R 1 <seq>". The clock is the replay's then (#226)
    if rawget(_G, "ACRDAILY_REPLAY") then line = line .. string.format(" R 1 %d", cam_seq) end
    -- the car you sit in: "B <name> <seq>" (LOOK.car)
    local okb, mine = pcall(LOOK.car, pc)
    if okb and mine and #line < 200 then line = line .. string.format(" B %s %d", mine, cam_seq) end
    local shot = rawget(_G, "ACRDAILY_SHOT")
    if shot then line = line .. string.format(" W %s %d", shot, cam_seq) end
    -- the cars hidden in your car (near_hide, last frame): "H <id>... <seq>", so the app draws no name over them either
    -- (an older app reads the line up to the first <seq> only)
    local hidden = {}
    for id, c in pairs(cars) do
        if c.near then hidden[#hidden + 1] = id end
    end
    if #hidden > 0 then
        local tail = string.format(" %d", cam_seq)
        local add = " H"
        for _, id in ipairs(hidden) do
            if #line + #add + #id + 1 + #tail > 259 then break end   -- (the line stays 260 characters at most: the app reads 280)
            add = add .. " " .. id
        end
        line = line .. add .. tail
    end
    cam_f:seek("set", 0)                            -- (always 260 characters: a shorter line leaves nothing of the last)
    cam_f:write(line .. string.rep(" ", math.max(0, 259 - #line)) .. "\n")
    cam_f:flush()
    -- (where the camera is: near_hide; and which way it looks: the names over the cars, hud.lua)
    return {X = l.X, Y = l.Y, Z = l.Z, P = r.Pitch, Yw = r.Yaw, R = r.Roll, fov = cm:GetFOVAngle()}
end

local trace_check = -1

local function trace_frame(t)
    if frame - trace_check >= 120 and not SLOW.moving then   -- (looked for every 120 frames; no file opened while driving)
        trace_check = frame
        local on = io.open(TRACE_FLAG, "r")
        if on then on:close() end
        if on and not trace then
            trace = io.open(DIR .. "ghost-trace.txt", "w")
        elseif not on and trace then
            trace:close()
            trace = nil
        end
    end
    if not trace then return end
    if frame % 120 == 0 and offset then trace:write(string.format("# offset %.4f\n", offset)) end
    for id, c in pairs(cars) do
        if c.shown then
            local p = c.shown
            -- (then the game's own frame length and, on a path, the driver's clock it is drawn at: testing)
            trace:write(string.format("%d %.4f %s %.1f %.1f %.1f %.3f %.4f %.4f\n", frame, t, id, p[1], p[2], p[3], p[5],
                                      last_delta or 0, c.pc or 0))
        end
    end
end

-- WATCH (0.2, the app's watch.py): the game's camera on another driver's car, the one the app names in ingame-ghosts.txt
-- ("watch <id> <camera>"): a camera of our own (a CameraActor), placed every frame round that car, the player's view
-- set to it (SetViewTargetWithBlend); back on the player's car when the app stops naming one.
-- As a rally's TV broadcast (the user, 21 Nov 2026: "the camera should be like TV, sometimes TV sometimes cockpit"):
--   tv       a camera by the road ahead of the car (the app's "route" line: the road's next few hundred metres), still,
--            turning and zooming to keep the car framed as it comes and goes past; the next one when it has gone
--   onboard  on the roof, looking down the road; bonnet: on the bonnet; wheel: on its right flank, by the rear wheel
--   heli     high and far, drifting after it; chase / far / high / side / front: round it, following its heading
--   auto     the director: cuts between them (a TV camera most, onboards, the helicopter...), each held a few seconds
watching = nil                   -- {id, cam} from the app's file, or nil
watch_route = nil                -- the road ahead of the followed car: {{X, Y}...} (the app's "route" line), or nil
watch_aerial = nil               -- WATCH with nobody to follow: the whole stage's road {{X, Y}...} ("aerial"), or nil
local W = {cam = nil, world = nil, on = false, yaw = nil, t = nil, loc = nil, set_t = -1e9, shot = nil, last = nil,
           aim = nil, fov = nil, heli = nil,
           ROAD_HALF = 750, OFF_MAX = 900}

-- A TV camera's sight a -> b over the road (route R, {{X, Y}...}): the longest stretch of it (cm) further than ROAD_HALF
-- from the road's centre line; the camera's own few metres by the road and the car's end not counted. Leaves and
-- bushes have no collision, so the sight traces went through them (the user's TV, 2 Dec 2026: the car hidden in trees,
-- seen across the inside of a bend): a camera that looks along the road, not across the woods beside it, sees the car.
function W.off_road(R, a, b)
    local dx, dy = b[1] - a[1], b[2] - a[2]
    local len = math.sqrt(dx * dx + dy * dy)
    if not R or #R < 2 or len < 1 then return 0 end
    local n = math.max(1, math.floor(len / 200))
    local half2 = W.ROAD_HALF * W.ROAD_HALF
    local run, worst = 0, 0
    for k = 0, n do
        local along = len * k / n
        local off = false
        if along > 600 and len - along > 300 then
            local px, py = a[1] + dx * k / n, a[2] + dy * k / n
            off = true
            for i = 1, #R - 1 do
                local ax, ay = R[i][1], R[i][2]
                local sx, sy = R[i + 1][1] - ax, R[i + 1][2] - ay
                local l2 = sx * sx + sy * sy
                local u = l2 > 0 and math.max(0, math.min(1, ((px - ax) * sx + (py - ay) * sy) / l2)) or 0
                local ex, ey = ax + sx * u - px, ay + sy * u - py
                if ex * ex + ey * ey <= half2 then off = false break end
            end
        end
        if off then
            run = run + len / n
            if run > worst then worst = run end
        else
            run = 0
        end
    end
    return worst
end
local VIEWS = {chase = {-650, 0, 210, 70}, far = {-1250, 0, 420, 60}, high = {-700, 0, 1250, 60},
               side = {80, 620, 140, 55}, front = {760, 0, 150, 55}}       -- along, across, up (cm), field of view
-- on the car (cm from its root, on the ground under its middle): forward, left, up; pitch (down -), yaw (degrees), fov
local MOUNTS = {onboard = {35, 0, 152, -7, 0, 80}, bonnet = {170, 0, 98, -3, 0, 84}, wheel = {-60, -112, 52, -2, -5, 86}}
-- the director's choices: how often, how long (s)
local AUTO = {{"tv", 5}, {"incar", 2.0}, {"onboard", 1.6}, {"chase", 1.6}, {"cockpit", 1.0}, {"heli", 0.8},
              {"wheel", 1.0}, {"bonnet", 0.8}, {"side", 0.6}}
local HOLD = {onboard = {7, 11}, bonnet = {5, 8}, wheel = {4, 6}, chase = {5, 8}, heli = {6, 9}, side = {4, 6},
              far = {5, 8}, high = {5, 8}, front = {4, 6}, incar = {6, 10}, cockpit = {6, 10}, seat = {6, 10}}
-- inside the car: the game's own camera points on it (AcrCameraComponents: the driver's eyes, between the two
-- crew's heads as the TV's in-car shot; 22 Nov 2026: "is there no cockpit view?")
-- seat: the passenger seat (the user, 25 Nov 2026: the co-driver "is basically in the backseat", next to the driver):
-- the driver's eye point mirrored across the car's centre line, looking where it looks
local CAR_CAMS = {cockpit = "FirstPerson", incar = "BetweenHeads", seat = "FirstPerson"}

local function watch_camera()
    local world = UEHelpers.GetWorld()
    if W.cam and W.cam:IsValid() and W.world == world:GetAddress() then return W.cam end
    local gs = UEHelpers.GetGameplayStatics()
    local tr = {Rotation = {X = 0.0, Y = 0.0, Z = 0.0, W = 1.0}, Translation = {X = 0.0, Y = 0.0, Z = 0.0},
                Scale3D = {X = 1.0, Y = 1.0, Z = 1.0}}
    local a = gs:BeginDeferredActorSpawnFromClass(world, StaticFindObject("/Script/Engine.CameraActor"), tr, 1, nil, 0)
    if not (a and a:IsValid()) then return nil end
    gs:FinishSpawningActor(a, tr, 0)
    -- (the whole screen, not 16:9 with black bars at its sides on a wider one)
    pcall(function() a.CameraComponent:SetConstraintAspectRatio(false) end)
    pcall(function() a.CameraComponent.bConstrainAspectRatio = false end)
    W.cam, W.world = a, world:GetAddress()
    return a
end

-- the game's race display (its timer, gaps, speedometer: the player's car's) put away while watching, and back
local hud_was = nil
function game_hud(on)
    for _, w in ipairs(FindAllOf("WB_MainGameHUD_C") or {}) do
        local ok, n = pcall(function() return w:GetFullName() end)
        if ok and w:IsValid() and n:find("/Engine/Transient", 1, true) then
            if not on then
                if hud_was == nil then hud_was = w:GetVisibility() end
                if w:GetVisibility() ~= 1 then w:SetVisibility(1) end      -- (ESlateVisibility::Collapsed)
            elseif hud_was ~= nil then
                w:SetVisibility(hud_was)
            end
        end
    end
    if on then hud_was = nil end
end

-- The car followed heard (the user, 22 Nov 2026: "Do ghosts support sound? It's pretty quiet"): a ghost's own sound is
-- off (trim: it follows the car's physics, which a ghost has none of), so its engine and exhaust (the game's FMOD
-- events, CarAudio.EngineEvent / ExhaustEvent, its bank loaded) are played on it by the mod, fed the revs and throttle
-- the app sends (wdash: their dash, or worked out from how the car moves). The event parameters are the game's own
-- (in acr.exe: "Engine.rpmEngine", "Exhaust.loadEngine", ...). Heard from where the camera is: near on an onboard, far
-- on a TV camera.
watch_dash = nil                 -- {rpm, load, gear} from the app's file, or nil
local SND = {car = nil, parts = {}, rpm = nil, gear = nil, shift_t = nil}
local FMODS = nil
local function sound_off()
    for _, s in ipairs(SND.parts) do
        if s and s:IsValid() then
            pcall(function() s:Stop() end)
            pcall(function() s:K2_DestroyComponent(s) end)
        end
    end
    SND.parts, SND.car, SND.rpm, SND.gear = {}, nil, nil, nil
    if SND.cabin then                                  -- (the game's own camera sets it again from here)
        SND.cabin = nil
        pcall(function() FMODS:SetGlobalParameterByName(FName("cabinFilter"), 0.0, false) end)
    end
end
local function sound_on(c)
    if not (FMODS and FMODS:IsValid()) then FMODS = StaticFindObject("/Script/FMODStudio.Default__FMODBlueprintStatics") end
    if not (FMODS and FMODS:IsValid()) then return end
    local ca = c.actor.CarAudio
    if not (ca and ca:IsValid()) then return end
    pcall(function() if ca.CarBank and ca.CarBank:IsValid() then FMODS:LoadBank(ca.CarBank, true, true) end end)
    local snd = c.snd or {}                            -- (the ghost's own are emptied: spawn)
    for _, ev in ipairs({snd.EngineEvent or ca.EngineEvent, snd.ExhaustEvent or ca.ExhaustEvent}) do
        if ev and ev:IsValid() then
            local ok, s = pcall(function()
                return FMODS:PlayEventAttached(ev, c.actor.RootComponent, FName("None"), {X = 0.0, Y = 0.0, Z = 0.0}, 0,
                                               true, true, false)
            end)
            if ok and s and s:IsValid() then
                pcall(function() s:SetParameter(FName("engineTurnOn"), 1.0) end)
                SND.parts[#SND.parts + 1] = s
            end
        end
    end
    log("watch: sound on (%d parts)", #SND.parts)
end
local function sound_tick(c, id, t, dt)
    local d = watch_dash
    -- (an update of the app's without their dash, a moment's gap in their data: the sound kept on the last one, not
    -- stopped and started again; a few seconds of the car not heard under the commentary, the user 1 Dec 2026)
    if d then
        SND.last_d, SND.last_t = d, t
    elseif SND.car == id and SND.last_d and t - (SND.last_t or -1e9) < 2.5 then
        d = SND.last_d
    end
    if not d then
        if SND.car then sound_off() end
        SND.last_d = nil
        return
    end
    if SND.car ~= id or (SND.parts[1] and not SND.parts[1]:IsValid()) then
        sound_off()
        SND.car = id
        pcall(sound_on, c)
    end
    -- (the revs eased between the app's updates: no steps in the engine's note)
    SND.rpm = SND.rpm and SND.rpm + (d.rpm - SND.rpm) * math.min(1, dt * 10) or d.rpm
    SND.load = SND.load and SND.load + (d.load - SND.load) * math.min(1, dt * 8) or d.load
    local up = SND.gear and d.gear > SND.gear
    SND.gear = d.gear
    for _, s in ipairs(SND.parts) do
        if s:IsValid() then
            pcall(function()
                s:SetParameter(FName("rpmEngine"), SND.rpm + 0.0)
                s:SetParameter(FName("loadEngine"), SND.load + 0.0)
                if up then s:SetParameter(FName("triggerGearUp"), 1.0) SND.shift_t = t end
                if SND.shift_t and t - SND.shift_t > 0.1 then s:SetParameter(FName("triggerGearUp"), 0.0) end
            end)
        end
    end
    if SND.shift_t and t - SND.shift_t > 0.1 then SND.shift_t = nil end
    -- heard as from where the camera is: the sound's place and distance follow the camera by themselves (it is the
    -- player's view: the listener); inside the car the game muffles the engine with its global "cabinFilter" (in its
    -- sound banks: camera/cabinFilter), set by its own camera, not WATCH's: set here by the shot (the user, 22 Nov 2026:
    -- "the sound of the car changes according to the camera's view?")
    local inside = (W.shot and (W.shot.name == "cockpit" or W.shot.name == "incar" or W.shot.name == "seat")) and 1.0 or 0.0
    if inside ~= SND.cabin or frame % 30 == 0 then
        SND.cabin = inside
        pcall(function() FMODS:SetGlobalParameterByName(FName("cabinFilter"), inside, false) end)
    end
end

-- The car followed in its driver's own livery (the user, 22 Nov 2026: "we should be able to see THEIR LIVERY"). The game
-- paints only the player's car (PlayerCustomization:ApplyLivery; aimed at a ghost it did nothing: probed 22 Nov 2026), so
-- your car, out of sight while watching, is painted in it, and its finished paint (its meshes' materials) put on the
-- ghost; the ghost's own put back when another car is followed or WATCH ends. One at a time: the paint is shared, your
-- car's next painting repaints the ghost too (seen 22 Nov 2026).
watch_livery = nil               -- the livery name the app gives for the car followed ("usergen_<folder>" or a row)
local LIV = {car = nil, name = nil, saved = nil, copy_at = nil, ghost = nil}
local LIVERY_BAKE_S = 3.0
local function mesh_comps(a)
    local out = {}
    local list = a:K2_GetComponentsByClass(StaticFindObject("/Script/Engine.MeshComponent"))
    local function add(c) if c and c.IsValid and c:IsValid() then out[c:GetFName():ToString()] = c end end
    if type(list) == "table" then for _, c in pairs(list) do add(c.get and c:get() or c) end
    else list:ForEach(function(_, e) add(e:get()) end) end
    return out
end
-- The ghost's own paint is NOT put back: once swapped for yours nothing in the game holds its old materials (a Lua
-- reference doesn't keep a UObject alive), the game frees them, and SetMaterial with one CRASHED the game (null + 0x38
-- in SetMaterial, the user's game 22 Nov 22:28 and 24 Nov 08:47, both as the car followed finished: WATCH off put the
-- paint back). A painted ghost keeps that paint and is never kept for another driver (park: removed when it goes);
-- not removed here either (the game's pace notes pointed at it then, before #174, and a removed car there was the same
-- kind of crash).
local function livery_restore()
    LIV.ghost, LIV.saved, LIV.copy_at = nil, nil, nil
end
local function livery_tick(c, me, t)
    local name = watch_livery
    if name == "-" then name = nil end
    if LIV.ghost ~= c or LIV.name ~= name then
        local worn = LIV.worn                          -- (your car in this paint already, copied from: "<name>@<car>")
        livery_restore()
        LIV.ghost, LIV.name = c, name
        if not name or not (me and me:IsValid()) then return end
        -- (TV's replay of the same driver, and back: this car in it already, or your car wearing it: copied at once,
        -- nothing painted again; painting again was a hitch and the car unpainted for LIVERY_BAKE_S, 1 Dec 2026)
        if c.painted == name then return end
        local here = name .. "@" .. tostring(me:GetAddress())
        if worn == here then
            LIV.worn, LIV.copy_at = worn, t
            return
        end
        LIV.worn = nil
        local pcc = nil
        for _, x in ipairs(FindAllOf("PlayerCustomizationComponent") or {}) do
            local n = x:GetFullName()
            if n:find("PersistentLevel", 1, true) and n:find("RacePlayerController", 1, true) then pcc = x end
        end
        if not pcc then return end
        if name:sub(1, 8) == "usergen_" then pcall(function() FindFirstOf("LiveryCustomizationSubsystem"):OnDbInited() end) end
        local ok = pcall(function() pcc:ApplyLivery(FName(name)) end)
        LIV.copy_at = ok and t + LIVERY_BAKE_S or nil
        log("watch: livery %s for the car followed: %s", name, ok and "painting" or "failed")
        return
    end
    if LIV.copy_at and t >= LIV.copy_at and c.actor:IsValid() and me and me:IsValid() then
        LIV.copy_at = nil
        local mine, theirs, saved, n = mesh_comps(me), mesh_comps(c.actor), {}, 0
        for cname, mc in pairs(mine) do
            local gc = theirs[cname]
            if gc then
                local k = 0
                pcall(function() k = mc:GetNumMaterials() end)
                for i = 0, k - 1 do
                    pcall(function()
                        local m = mc:GetMaterial(i)
                        if m and m:IsValid() then
                            saved[cname] = true          -- (painted: never pooled, park)
                            gc:SetMaterial(i, m)
                            n = n + 1
                        end
                    end)
                end
            end
        end
        LIV.saved = n > 0 and saved or nil
        if n > 0 then                                     -- (never kept for another driver: park)
            c.painted = LIV.name
            LIV.worn = LIV.name .. "@" .. tostring(me:GetAddress())
        end
        log("watch: livery on the car followed (%d paints)", n)
    end
end

-- the driver's parts of a ghost (not the co-driver's): Driver, HelmetDriver, HansDriver, SuitDriver, GlovesDriver...
function driver_visible(c, on, co)       -- (co: the co-driver's figure instead: hidden on the passenger-seat shot)
    for _, part in ipairs(c.crew or {}) do
        local ok, n = pcall(function() return part:GetFName():ToString() end)
        local is_co = ok and n:lower():find("codriver", 1, true) ~= nil
        if ok and part:IsValid() and n:find("river", 1, true) and (co and is_co or (not co and not is_co and n:find("Driver", 1, true))) then
            part:SetVisibility(on and c.crew_shown and c.detail ~= false, false)
        end
    end
end

-- COPILOT (the app's copilot.py; appui.lua sets _G.ACRDAILY_COPILOT while a COPILOT stage is on): the game's own co-driver
-- off, for the crew's driver (their co-driver reads the notes over voice) and for their co-driver (watching the driver's
-- car: no game voice to repeat). Its notes stop moving on (PacenoteStateComponent and PacenoteAudioComponent: their tick
-- off, the voice's component deactivated) and its notes on screen are collapsed (the pacenote widgets). On the camera
-- line: "C <1/0> <seq>": 1 = its components found and every one off, 0 = not (copilot.py: the driver's run then doesn't
-- count). Looked for again every 2 s (FindAllOf costs: never more often), kept off every 0.25 s. (Classes from the game's
-- .usmap, 24 Nov 2026; not yet seen in the game.)
local CODRIVER = {look = -1e9, found_t = -1e9, world = nil, objs = {}, said = nil}
codriver_now = nil

-- COCKPIT (rules.camera == 'cockpit'; appui.lua sets _G.ACRDAILY_COCKPIT_ONLY while a cockpit-only stage is active):
-- Stored in a global table (0 top-level locals: main.lua is near Lua's 200-local chunk limit).
-- Method A: hook CarPlayerCameraManager:CycleCamera + periodic guard on GetCurrentCamera() so only the two interior
-- cockpit views (Gauge / dashboard without wheel, FirstPerson / cockpit with wheel) can be selected while driving.
-- Method C: report the active camera status on the camera line ("K <ok 0/1><id 0-9> <seq>") so the app can verify it
-- on the start line and disqualify (DNF) if a forbidden view is used during the stage.
COCKPIT = {look = -1e9, enforce_t = -1e9, hooked = false, cycling = false, pending = false, lock_was = nil, seen = {}, replay_t = -1e9, replay_ctrl = nil}
cockpit_now = nil

function COCKPIT.is_replay(t)
    if t - COCKPIT.replay_t > 2.0 then
        COCKPIT.replay_t = t
        local ok, rc = pcall(FindFirstOf, "ReplayController")
        COCKPIT.replay_ctrl = (ok and rc and rc:IsValid()) and rc or nil
    end
    local rc = COCKPIT.replay_ctrl
    if not (rc and rc:IsValid()) then return false end
    local ok, playing = pcall(function() return rc:IsPlaying() end)
    return ok and playing == true
end

-- Classify the active camera from CarPlayerCameraManager:GetCurrentCamera().
-- Verified in-game (UE4SS.log):
--   AcrCameraComponent ...Gauge       -> ok=1, id=2 (cockpit without wheel)
--   AcrCameraComponent ...FirstPerson -> ok=1, id=3 (cockpit with wheel)
--   AcrCameraComponent ...Bumper      -> ok=0, id=0
--   AcrCameraComponent ...Bonnet      -> ok=0, id=1
--   AcrCameraComponent ...Helmet      -> ok=0, id=4
--   AcrCameraComponent ...ThirdNear   -> ok=0, id=5
--   AcrCameraComponent ...ThirdFar    -> ok=0, id=6
--   AcrCineCameraComponent            -> ok=1, id=8 (menu / countdown flyby / cutscene: never cycle, no false DNF)
function COCKPIT.classify(cm)
    if not (cm and cm:IsValid()) then return nil, nil, nil end
    local okc, comp = pcall(function() return cm:GetCurrentCamera() end)
    if not (okc and comp and comp:IsValid()) then return nil, nil, nil end
    local okn, full = pcall(function() return comp:GetFullName() end)
    if not (okn and type(full) == "string" and #full > 0) then return nil, nil, nil end
    local low = full:lower()
    local allowed, cid = nil, 9
    if low:find("acrcinecamera", 1, true) then
        allowed, cid = 1, 8
    elseif low:find("firstperson", 1, true) then
        allowed, cid = 1, 3
    elseif low:find("gauge", 1, true) or low:find("dash", 1, true) then
        allowed, cid = 1, 2
    elseif low:find("helmet", 1, true) then
        allowed, cid = 0, 4
    elseif low:find("bumper", 1, true) then
        allowed, cid = 0, 0
    elseif low:find("bonnet", 1, true) or low:find("hood", 1, true) then
        allowed, cid = 0, 1
    elseif low:find("thirdnear", 1, true) or low:find("chasenear", 1, true) then
        allowed, cid = 0, 5
    elseif low:find("thirdfar", 1, true) or low:find("chasefar", 1, true) or low:find("third", 1, true) or low:find("chase", 1, true) then
        allowed, cid = 0, 6
    elseif low:find("gopro", 1, true) or low:find("replay", 1, true) or low:find("tvcamera", 1, true) or low:find("external", 1, true) or low:find("cinematic", 1, true) or low:find("debug", 1, true) then
        allowed, cid = 0, 7
    elseif low:find("cockpit", 1, true) or low:find("interior", 1, true) then
        allowed, cid = 1, 3
    else
        -- Unrecognized camera component: log once for diagnostics, treat as disallowed (0, 9) so anti-cheat never fails open
        allowed, cid = 0, 9
    end
    if not COCKPIT.seen[full] then
        COCKPIT.seen[full] = true
        log("cockpit: seen camera %s -> ok=%d id=%d", full, allowed, cid)
    end
    return allowed, cid, full
end

function COCKPIT.ensure(cm)
    if COCKPIT.cycling or not (cm and cm:IsValid()) then return end
    local allowed, cid = COCKPIT.classify(cm)
    if allowed == nil or allowed == 1 then
        if allowed ~= nil then cockpit_now = {allowed, cid} end
        return
    end
    -- one step a frame (eight in one frame before: the game's camera objects changed under it, a suspect in the crash of
    -- issue #144): the next frame looks again (pending) until an allowed one is there, 8 steps at most in a row
    COCKPIT.cycling = true
    pcall(function() cm:CycleCamera() end)
    COCKPIT.cycling = false
    COCKPIT.steps = (COCKPIT.steps or 0) + 1
    if COCKPIT.steps < 8 then COCKPIT.pending = true else COCKPIT.steps = 0 end
end

function COCKPIT.hook()
    if COCKPIT.hooked or type(RegisterHook) ~= "function" then return end
    local ok = pcall(RegisterHook, "/Script/acr.CarPlayerCameraManager:CycleCamera", function()
        if COCKPIT.cycling or not rawget(_G, "ACRDAILY_COCKPIT_ONLY") or watching then return end
        -- Schedule enforcement on the very next game-thread frame AFTER native CycleCamera completes
        COCKPIT.pending = true
    end)
    if ok then
        COCKPIT.hooked = true
        log("cockpit: hooked /Script/acr.CarPlayerCameraManager:CycleCamera")
    end
end

function COCKPIT.tick(pc, t)
    local cm = pc and pc.PlayerCameraManager
    if not (cm and cm:IsValid()) then
        cockpit_now = nil
        return
    end
    local locked = rawget(_G, "ACRDAILY_COCKPIT_ONLY") and not watching
    if locked and not COCKPIT.hooked then COCKPIT.hook() end    -- (only where a camera is asked for, #144)
    if locked ~= COCKPIT.lock_was then
        COCKPIT.lock_was = locked
        log("cockpit: lock %s", locked and "ON" or "OFF")
    end
    local urgent = COCKPIT.pending
    if not urgent and t - COCKPIT.look < 0.1 then return end
    COCKPIT.pending = false
    COCKPIT.look = t
    local allowed, cid = COCKPIT.classify(cm)
    if allowed == nil then
        cockpit_now = nil
        return
    end
    cockpit_now = {allowed, cid}
    if allowed == 1 then COCKPIT.steps = 0 end
    if locked and allowed == 0 and not COCKPIT.is_replay(t) then
        if urgent or t - COCKPIT.enforce_t >= 0.2 then
            COCKPIT.enforce_t = t
            COCKPIT.ensure(cm)
        end
    end
end
local function codriver_off(t)
    if not rawget(_G, "ACRDAILY_COPILOT") then
        codriver_now = nil
        if CODRIVER.said ~= nil then CODRIVER.said = nil log("copilot: the game's co-driver left as it is") end
        return
    end
    if t - CODRIVER.look < 0.25 then return end
    CODRIVER.look = t
    local world = UEHelpers.GetWorld()
    local wa = world and world:IsValid() and world:GetAddress() or nil
    if CODRIVER.world ~= wa then CODRIVER.objs, CODRIVER.world, CODRIVER.found_t = {}, wa, -1e9 end
    if t - CODRIVER.found_t > 2.0 then
        CODRIVER.found_t = t
        local list = {}
        for _, cls in ipairs({"PacenoteStateComponent", "PacenoteAudioComponent", "PacenoteCanvasWidget", "PacenoteMainWidget"}) do
            for _, x in ipairs(FindAllOf(cls) or {}) do
                local okn, n = pcall(function() return x:GetFullName() end)
                if okn and not n:find("Default__", 1, true) then
                    list[#list + 1] = {o = x, widget = cls:find("Widget", 1, true) ~= nil, audio = cls == "PacenoteAudioComponent"}
                end
            end
        end
        CODRIVER.objs = list
    end
    local comps, off = 0, 0
    for _, e in ipairs(CODRIVER.objs) do
        pcall(function()
            if not e.o:IsValid() then return end
            if e.widget then
                if e.o:GetVisibility() ~= 1 then e.o:SetVisibility(1) end      -- (ESlateVisibility::Collapsed)
                return
            end
            comps = comps + 1
            if e.o:IsComponentTickEnabled() then e.o:SetComponentTickEnabled(false) end
            if e.audio and not e.deactivated then
                e.o:Deactivate()
                e.deactivated = true
            end
            if not e.o:IsComponentTickEnabled() then off = off + 1 end
        end)
    end
    codriver_now = (comps > 0 and off == comps) and 1 or 0
    local said = string.format("%d of %d off", off, comps)
    if said ~= CODRIVER.said then
        CODRIVER.said = said
        log("copilot: the game's co-driver: %s", said)
    end
end

function watch_off(pc, me)
    if W.hidden then                                     -- (your own car back in sight: see watch_tick)
        local h = W.hidden
        W.hidden, W.hidden_addr = nil, nil
        pcall(function() if h:IsValid() then h:SetActorHiddenInGame(false) end end)
    end
    if W.drv_car and W.drv_car.driver_hidden then
        pcall(driver_visible, W.drv_car, true)
        W.drv_car.driver_hidden = false
    end
    if W.drv_car and W.drv_car.codriver_hidden then          -- (the passenger-seat shot hid the co-driver's figure)
        pcall(driver_visible, W.drv_car, true, true)
        W.drv_car.codriver_hidden = false
    end
    W.drv_car = nil
    pcall(livery_restore)
    LIV.name = nil
    if not watching then LIV.worn = nil end             -- (WATCH over: the game may paint your car its own again)
    sound_off()
    if not W.on then return end
    W.on, W.yaw, W.loc, W.shot, W.aim, W.fov, W.heli, W.fp = false, nil, nil, nil, nil, nil, nil, nil
    W.miss_t = nil
    _G.ACRDAILY_SHOT = nil
    if pc and pc:IsValid() and me and me:IsValid() then
        pcall(function() pc:SetViewTargetWithBlend(me, 0.5, 0, 0.0, false) end)   -- (5 parameters, not 6)
    end
    if not watching then game_hud(true) end              -- (WATCH still on, nobody to follow: kept away)
    log("watch: off")
end

-- ---- a few sums (vectors as {x, y, z})
local function vadd(a, b, k) k = k or 1 return {a[1] + b[1] * k, a[2] + b[2] * k, a[3] + b[3] * k} end
local function vlen(a) return math.sqrt(a[1] * a[1] + a[2] * a[2] + a[3] * a[3]) end
local function vnorm(a) local l = vlen(a) if l < 1e-6 then return {1, 0, 0} end return {a[1] / l, a[2] / l, a[3] / l} end
local function look_rot(from, to)
    local dx, dy, dz = to[1] - from[1], to[2] - from[2], to[3] - from[3]
    return {Pitch = math.deg(math.atan(dz, math.sqrt(dx * dx + dy * dy))), Yaw = math.deg(math.atan(dy, dx)), Roll = 0.0}
end
local function axes_rot(f, u)
    -- the rotator whose forward is f and whose up is u (as near as it can be)
    local yaw = math.atan(f[2], f[1])
    local pitch = math.asin(math.max(-1, math.min(1, f[3])))
    local sy, cy, sp, cp = math.sin(yaw), math.cos(yaw), math.sin(pitch), math.cos(pitch)
    local y0 = {-sy, cy, 0}
    local z0 = {-sp * cy, -sp * sy, cp}
    local roll = math.atan(u[1] * y0[1] + u[2] * y0[2] + u[3] * y0[3], u[1] * z0[1] + u[2] * z0[2] + u[3] * z0[3])
    return {Pitch = math.deg(pitch), Yaw = math.deg(yaw), Roll = math.deg(roll)}
end

-- the ground at (x, y), looked for from well above to well below z (a TV camera's foot, the road under it)
local function ground_far(world, x, y, z, ignore)
    if not (KSL and KSL:IsValid()) then KSL = StaticFindObject("/Script/Engine.Default__KismetSystemLibrary") end
    local out = {}
    local ok, got = pcall(function()
        return KSL:LineTraceSingle(world, {X = x, Y = y, Z = z + 6000.0}, {X = x, Y = y, Z = z - 8000.0}, 0, false,
                                   ignore, 0, out, true, {R = 0, G = 0, B = 0, A = 0}, {R = 0, G = 0, B = 0, A = 0}, 0.0)
    end)
    if not (ok and got) then return nil end
    local hz = nil
    pcall(function() hz = out.OutHit.ImpactPoint.Z end)
    if hz == nil then pcall(function() hz = out.ImpactPoint.Z end) end
    return hz
end

-- can a camera at a see b? (nothing in the way but within `near` cm of b)
local function clear(world, a, b, ignore, near)
    if not (KSL and KSL:IsValid()) then KSL = StaticFindObject("/Script/Engine.Default__KismetSystemLibrary") end
    local out = {}
    local ok, got = pcall(function()
        return KSL:LineTraceSingle(world, {X = a[1], Y = a[2], Z = a[3]}, {X = b[1], Y = b[2], Z = b[3]}, 0, false,
                                   ignore, 0, out, true, {R = 0, G = 0, B = 0, A = 0}, {R = 0, G = 0, B = 0, A = 0}, 0.0)
    end)
    local function blocked(okk, gott, o)
        if not okk or not gott then return false end
        local hit = nil
        pcall(function() local q = o.OutHit.ImpactPoint hit = {q.X, q.Y, q.Z} end)
        if hit == nil then pcall(function() local q = o.ImpactPoint hit = {q.X, q.Y, q.Z} end) end
        if hit == nil then return true end
        return vlen({b[1] - hit[1], b[2] - hit[2], b[3] - hit[3]}) >= (near or 300)
    end
    if blocked(ok, got, out) then return false end
    -- (and the solid things in the world: trees' trunks have collision for the cars but not for sight, 22 Nov 2026:
    -- "for many cameras you just see trees")
    local out2 = {}
    local ok2, got2 = pcall(function()
        return KSL:LineTraceSingleForObjects(world, {X = a[1], Y = a[2], Z = a[3]}, {X = b[1], Y = b[2], Z = b[3]},
                                            {0, 1}, false, ignore, 0, out2, true, {R = 0, G = 0, B = 0, A = 0},
                                            {R = 0, G = 0, B = 0, A = 0}, 0.0)
    end)
    return not blocked(ok2, got2, out2)
end

-- a TV camera by the road ahead of the car, or nil (no road known, nowhere it sees the road from)
local function tv_place(c, world)
    local R = watch_route
    if not R or #R < 6 then return nil end
    local p = c.shown
    local bi, best = 1, 1e18
    for i, q in ipairs(R) do
        local d = (q[1] - p[1]) ^ 2 + (q[2] - p[2]) ^ 2
        if d < best then bi, best = i, d end
    end
    local function along_to(i)                            -- route index i: how far ahead of the car (cm)
        local s = 0
        for k = bi + 1, i do s = s + math.sqrt((R[k][1] - R[k - 1][1]) ^ 2 + (R[k][2] - R[k - 1][2]) ^ 2) end
        return s
    end
    local wants = {math.random(140, 230) * 100, math.random(90, 140) * 100, math.random(230, 320) * 100}
    for _, want in ipairs(wants) do
        local ai = nil
        for i = bi + 1, #R - 1 do
            if along_to(i) >= want then ai = i break end
        end
        if ai and ai > 1 then
            local dir = vnorm({R[ai + 1][1] - R[ai - 1][1], R[ai + 1][2] - R[ai - 1][2], 0})
            local perp = {-dir[2], dir[1], 0}
            local gz_a = ground_far(world, R[ai][1], R[ai][2], p[3], {c.actor}) or p[3]
            local road = {R[ai][1], R[ai][2], gz_a + 110}
            local sides = math.random() < 0.5 and {1, -1} or {-1, 1}
            for _, s in ipairs(sides) do
                -- (at the road's edge: the road itself is clear; further out it stood in trees and bushes, which the
                -- sight checks don't all see, 21-22 Nov 2026)
                local off = math.random(300, 420)
                local back = math.random(-300, 900)          -- (a little past the bend, or before it)
                local x = R[ai][1] + perp[1] * s * off + dir[1] * back
                local y = R[ai][2] + perp[2] * s * off + dir[2] * back
                local gz = ground_far(world, x, y, gz_a, {c.actor})
                if gz and math.abs(gz - gz_a) < 2500 then
                    local cam = {x, y, gz + math.random(130, 230)}
                    -- it sees the road there, and three places on the road the car comes along
                    local sees = clear(world, cam, road, {c.actor}) and W.off_road(R, cam, road) <= W.OFF_MAX
                    local wait = nil                     -- (where the car comes into its view: looked at till then)
                    for _, back_i in ipairs({2, 4, 7}) do
                        if not sees then break end
                        local q = R[math.max(bi + 1, ai - back_i)]
                        local gz_q = ground_far(world, q[1], q[2], gz_a, {c.actor}) or gz_a
                        wait = {q[1], q[2], gz_q + 110}
                        sees = clear(world, cam, wait, {c.actor}, 500) and W.off_road(R, cam, wait) <= W.OFF_MAX
                    end
                    if sees then return {pos = cam, road = road, wait = wait} end
                end
            end
        end
    end
    return nil
end

local function pick_shot(mode, t)
    if mode ~= "auto" then return mode end
    local total = 0
    for _, s in ipairs(AUTO) do
        if s[1] ~= W.last and (s[1] ~= "tv" or (watch_route and #watch_route >= 6)) then total = total + s[2] end
    end
    local r = math.random() * total
    for _, s in ipairs(AUTO) do
        if s[1] ~= W.last and (s[1] ~= "tv" or (watch_route and #watch_route >= 6)) then
            r = r - s[2]
            if r <= 0 then return s[1] end
        end
    end
    return "chase"
end

local function new_shot(name, t, c, world)
    local s = {name = name, t0 = t}
    if name == "tv" then
        local at = tv_place(c, world)
        if not at then return nil end
        s.pos, s.min_d, s.blocked, s.wait, s.seen = at.pos, 1e18, nil, at.wait, false
        s.ends = t + 18
    else
        local h = HOLD[name] or {5, 8}
        s.ends = t + h[1] + math.random() * (h[2] - h[1])
    end
    W.aim, W.fov, W.heli = nil, nil, nil
    return s
end

-- WATCH with nobody on the stage (the user, 30 Nov 2026: "instead of returning to my game, can it show some aerial view
-- of the stage? looks better"): the camera flies over the stage's road (the app's "aerial" line: all of it, every few
-- tens of metres) as a TV broadcast's fill between cars. Shots of 10-16 s each, cut to another stretch:
--   drone   35-60 m over the road, behind a point moving along it at ~80 km/h, looking down the road ahead
--   high    120-160 m up, off to one side, the point moving slowly: the road winding through the country below
--   orbit   circling a point on the road at ~70 m, 55 m up
-- Your own car (left standing at the start) out of sight meanwhile; the first car to come is followed straight from it.
-- (all in one table: the main chunk is near Lua's 200 locals)
local AR = {key = nil, cum = nil, z = nil, gz_t = -1e9, cz = nil,
            SHOTS = {{"drone", 4}, {"high", 3}, {"orbit", 2}},
            V = {drone = 2200, high = 900, orbit = 250}}          -- (cm a second along the road)

-- the first thing under (x, y) seen from far above (the ground, or the trees' tops on it: what a camera must clear);
-- a stretch of the stage cut to may be hundreds of metres higher or lower than the last
function AR.ground_top(world, x, y, ignore)
    if not (KSL and KSL:IsValid()) then KSL = StaticFindObject("/Script/Engine.Default__KismetSystemLibrary") end
    local out = {}
    local ok, got = pcall(function()
        return KSL:LineTraceSingle(world, {X = x, Y = y, Z = 400000.0}, {X = x, Y = y, Z = -400000.0}, 0, false,
                                   ignore, 0, out, true, {R = 0, G = 0, B = 0, A = 0}, {R = 0, G = 0, B = 0, A = 0}, 0.0)
    end)
    if not (ok and got) then return nil end
    local hz = nil
    pcall(function() hz = out.OutHit.ImpactPoint.Z end)
    if hz == nil then pcall(function() hz = out.ImpactPoint.Z end) end
    return hz
end

-- the first thing under a point (x, y, z), or nil (nothing: the point is under the ground)
function AR.ground_down(world, x, y, z, ignore)
    if not (KSL and KSL:IsValid()) then KSL = StaticFindObject("/Script/Engine.Default__KismetSystemLibrary") end
    local out = {}
    local ok, got = pcall(function()
        return KSL:LineTraceSingle(world, {X = x, Y = y, Z = z}, {X = x, Y = y, Z = z - 200000.0}, 0, false,
                                   ignore, 0, out, true, {R = 0, G = 0, B = 0, A = 0}, {R = 0, G = 0, B = 0, A = 0}, 0.0)
    end)
    if not (ok and got) then return nil end
    local hz = nil
    pcall(function() hz = out.OutHit.ImpactPoint.Z end)
    if hz == nil then pcall(function() hz = out.ImpactPoint.Z end) end
    return hz
end

function AR.cum_of(R)
    local key = string.format("%d %.0f %.0f %.0f %.0f", #R, R[1][1], R[1][2], R[#R][1], R[#R][2])
    if AR.key ~= key then
        local cum, s = {0}, 0
        for i = 2, #R do
            s = s + math.sqrt((R[i][1] - R[i - 1][1]) ^ 2 + (R[i][2] - R[i - 1][2]) ^ 2)
            cum[i] = s
        end
        AR.key, AR.cum = key, cum
    end
    return AR.cum
end

function AR.at(R, cum, s)                               -- -> x, y, and the road's way there (dx, dy) at s cm along it
    local n = #R
    s = math.max(0, math.min(cum[n], s))
    local lo, hi = 1, n
    while hi - lo > 1 do
        local mid = (lo + hi) // 2
        if cum[mid] <= s then lo = mid else hi = mid end
    end
    local seg = math.max(1e-6, cum[hi] - cum[lo])
    local k = (s - cum[lo]) / seg
    local x = R[lo][1] + (R[hi][1] - R[lo][1]) * k
    local y = R[lo][2] + (R[hi][2] - R[lo][2]) * k
    local a, b = R[math.max(1, lo - 2)], R[math.min(n, hi + 2)]
    local d = vnorm({b[1] - a[1], b[2] - a[2], 0})
    return x, y, d[1], d[2]
end

function AR.car_away(me)                                 -- (yours, standing at the start: out of sight; watch_off brings it back)
    if me and me:IsValid() then
        local okad, addr = pcall(function() return me:GetAddress() end)
        if okad and W.hidden_addr ~= addr and pcall(function() me:SetActorHiddenInGame(true) end) then
            W.hidden, W.hidden_addr = me, addr
            log("watch: your own car out of sight")
        end
    end
end

function AR.view_on(pc, cam, t)                          -- the view on our camera: once, and again now and then
    if not W.on or t - W.set_t > 1.0 then
        local ok, vt = pcall(function() return pc:GetViewTarget() end)
        if not W.on or not (ok and vt and vt:IsValid() and vt:GetAddress() == cam:GetAddress()) then
            local ok_set, why = pcall(function() pc:SetViewTargetWithBlend(cam, W.on and 0.0 or 0.6, 0, 0.0, false) end)
            if not ok_set then log("watch: view not set: %s", tostring(why)) end
        end
        game_hud(false)
        W.on, W.set_t = true, t
    end
end

function aerial_tick(pc, me, t)
    local R = watch_aerial
    local cam = watch_camera()
    if not cam then return false end
    local world = UEHelpers.GetWorld()
    local cum = AR.cum_of(R)
    local L = cum[#R]
    if L < 2000 then return false end
    local dt = W.t and math.min(0.1, math.max(0, t - W.t)) or 0
    W.t = t
    if AR.z == nil then                                  -- (until the ground is found: your car's height, at the start)
        local okl, l = pcall(function() return me:K2_GetActorLocation() end)
        AR.z = okl and l and l.Z or 0
    end
    local s = W.shot
    if not (s and s.aerial) or t >= s.ends then
        if not (s and s.aerial) then
            log("watch: aerial (nobody on the stage), road %.1f km", L / 100000)
            pcall(sound_off)                             -- (the last car's engine: not heard over the empty stage)
        end
        local total, last = 0, s and s.aerial and s.name
        for _, a in ipairs(AR.SHOTS) do if a[1] ~= last then total = total + a[2] end end
        local r, name = math.random() * total, "drone"
        for _, a in ipairs(AR.SHOTS) do
            if a[1] ~= last then
                r = r - a[2]
                if r <= 0 then name = a[1] break end
            end
        end
        s = {aerial = true, name = name, t0 = t, ends = t + 10 + math.random() * 6,
             at = L * (0.03 + math.random() * 0.85), side = math.random() < 0.5 and 1 or -1,
             ang = math.random() * 2 * math.pi, lift = 0}
        W.shot, W.last, W.heli, W.aim, W.fov = s, name, nil, nil, nil
        AR.gz_t, AR.cz, AR.hid = -1e9, nil, nil
        log("watch: aerial %s at %.1f km", name, s.at / 100000)
    end
    s.at = s.at + (AR.V[s.name] or 1000) * dt
    if s.at >= L - 500 then s.ends = t end               -- (the finish reached: the next shot, elsewhere)
    local x, y, dx, dy = AR.at(R, cum, s.at)
    -- the ground under the point, a few times a second (eased within a shot: a tree's top under it is no bump)
    if t - AR.gz_t > 0.25 then
        local first = AR.gz_t < 0
        AR.gz_t = t
        local gz = AR.ground_top(world, x, y, {me})
        if gz then AR.z = first and gz or AR.z + (gz - AR.z) * 0.35 end
    end
    local gz = AR.z
    local target, want, fov
    -- (the angles of a TV's fill shots, not a map's: first try 30 Nov 2026 looked down too steeply)
    if s.name == "drone" then                            -- low over the road, looking far down it
        local bx, by = AR.at(R, cum, s.at - 4000)
        local ax, ay = AR.at(R, cum, s.at + 14000)
        want = {bx, by, gz + 2800 + s.lift}
        target = {ax, ay, gz + 300}
        fov = 68
    elseif s.name == "high" then                         -- the helicopter: 200 m out to one side, 90 m up
        local px, py = -dy * s.side, dx * s.side
        want = {x + px * 17000 - dx * 9000, y + py * 17000 - dy * 9000, gz + 9000 + s.lift}
        target = {x + dx * 4000, y + dy * 4000, gz + 200}
        fov = 45
    else                                                 -- circling a point on the road: 90 m out, 45 m up
        s.ang = s.ang + dt * 0.12
        want = {x + math.cos(s.ang) * 9000, y + math.sin(s.ang) * 9000, gz + 4500 + s.lift}
        target = {x, y, gz + 200}
        fov = 55
    end
    -- never in the hillside or the trees: the first thing under the camera (the trees' tops too) kept 18 m below it;
    -- the road out of sight 1.5 s on end (a hill in the way; not the trees by it, which hide a road seen low): up 10 m,
    -- 60 m at most (first try in the game, 30 Nov 2026: every shot ended up looking straight down)
    if frame % 10 == 0 then
        local cz = AR.ground_top(world, want[1], want[2], {me})
        if cz then AR.cz = cz end
        if clear(world, want, {target[1], target[2], target[3] + 1200}, {me}, 2500) then AR.hid = nil
        elseif not AR.hid then AR.hid = t
        elseif t - AR.hid > 1.5 then
            s.lift, AR.hid = math.min(s.lift + 1000, 6000), t
        end
    end
    if AR.cz and want[3] < AR.cz + 1800 then want[3] = AR.cz + 1800 end
    if not s.told and t - s.t0 > 2 then                  -- (what it chose: heights in m, for the log)
        s.told = true
        log("watch: aerial %s road %.0f m, floor %.0f m, camera %.0f m, lift %d m", s.name, gz / 100,
            (AR.cz or 0) / 100, want[3] / 100, s.lift // 100)
    end
    -- (eased: a helicopter's drift, never a jump within a shot)
    local k = math.min(1, dt * 1.6)
    W.heli = W.heli and vadd(W.heli, {want[1] - W.heli[1], want[2] - W.heli[2], want[3] - W.heli[3]}, k) or want
    W.aim = W.aim and vadd(W.aim, {target[1] - W.aim[1], target[2] - W.aim[2], target[3] - W.aim[3]}, k) or target
    local loc = W.heli
    cam:K2_SetActorLocationAndRotation({X = loc[1], Y = loc[2], Z = loc[3]}, look_rot(loc, W.aim), false, {}, false)
    pcall(function() cam.CameraComponent:SetFieldOfView(fov + 0.0) end)
    W.loc = {X = loc[1], Y = loc[2], Z = loc[3]}
    _G.ACRDAILY_SHOT = "aerial"
    AR.car_away(me)
    AR.view_on(pc, cam, t)
    return true
end

-- WATCH's free camera (freecam.lua): flown with the mouse and W A S D, on nobody. The app's camera word is "free", or
-- "free:<n>" (n moves on: over to the driver it names now). The nearest driver's car is the one `watching` names: its
-- engine is heard, from where it is. -> whether it has the view
function W.free_tick(pc, me, t)
    if not (pc and pc:IsValid() and me and me:IsValid()) then return false end
    if W.free == nil then
        local ok, m = pcall(require, "freecam")
        W.free = ok and type(m) == "table" and m or false
        if not W.free then log("no freecam.lua (%s)", tostring(m)) end
    end
    if not W.free then return false end
    local cam = watch_camera()
    if not cam then return false end
    local world = UEHelpers.GetWorld()
    local dt = W.t and math.min(0.1, math.max(0, t - W.t)) or 0
    W.t = t
    local c = cars[watching.id]
    if not (c and c.shown and c.actor:IsValid()) then c = nil end
    local h = {frame = frame, jump = watching.cam:match("^free:(%d+)"),
               floor = function(x, y, z, over)           -- (from just over the camera down: under a tree's top, not on it)
                   local g = AR.ground_down(world, x, y, z + (over or 300), {me})
                   return g or AR.ground_top(world, x, y, {me})
               end}
    if c then
        local v = c.vel or {0, 0, 0}
        local yaw = (v[1] * v[1] + v[2] * v[2]) > 300 * 300 and math.deg(math.atan(v[2], v[1])) or W.yaw or c.shown[5]
        h.car = {c.shown[1], c.shown[2], c.shown[3], yaw}
    end
    if not W.free.on then
        if W.on and W.loc and W.loc.X then               -- (from the camera on now, looking where it looks)
            local okr, r = pcall(function() return cam:K2_GetActorRotation() end)
            h.from, h.look = {W.loc.X, W.loc.Y, W.loc.Z}, okr and r and {Pitch = r.Pitch, Yaw = r.Yaw} or nil
            if W.shot and (CAR_CAMS[W.shot.name] or MOUNTS[W.shot.name]) then h.from[3] = h.from[3] + 400 end
        end
        local okl, l = pcall(function() return me:K2_GetActorLocation() end)
        h.home = okl and l and {l.X, l.Y, l.Z + 1200} or {0, 0, 0}
        if W.drv_car and W.drv_car.driver_hidden then pcall(driver_visible, W.drv_car, true) W.drv_car.driver_hidden = false end
        if W.drv_car and W.drv_car.codriver_hidden then
            pcall(driver_visible, W.drv_car, true, true)
            W.drv_car.codriver_hidden = false
        end
    end
    local loc, rot, fov = W.free.tick(pc, me, t, dt, h)
    cam:K2_SetActorLocationAndRotation({X = loc[1], Y = loc[2], Z = loc[3]}, rot, false, {}, false)
    pcall(function() cam.CameraComponent:SetFieldOfView(fov + 0.0) end)
    W.loc = {X = loc[1], Y = loc[2], Z = loc[3]}
    W.free_was = W.free_cam
    W.free_cam = {X = loc[1], Y = loc[2], Z = loc[3], P = rot.Pitch, Yw = rot.Yaw, R = 0.0, fov = fov}
    W.shot, W.last, W.aim, W.fov, W.heli, W.miss_t = nil, nil, nil, nil, nil, nil
    _G.ACRDAILY_SHOT = "free"
    if c then pcall(sound_tick, c, watching.id, t, dt) else pcall(sound_off) end
    AR.car_away(me)
    AR.view_on(pc, cam, t)
    return true
end

function W.free_off(pc, me)
    if W.free and W.free.on then
        W.free.stop(pc, me)
        W.free_cam, W.free_was = nil, nil
        W.heli, W.aim, W.yaw = nil, nil, nil
    end
end

-- The copy of the car the in-car shots are drawn on (watch_tick): ic (nil: none yet) moved on by dt towards raw, where the
-- car of driver id is drawn, moving at vel a second. Taken at once, at the car's own speed, for another car and when the
-- car itself jumps (a reset, a freeze). Until 2 January 2027 it began at speed 0 and a jump was "4 m from the copy": over
-- about 95 km/h the copy fell 4 m behind before it was up to speed, was put on the car at speed 0 again, and so on: the
-- view snapped 3 to 10 times a second until the car slowed down (the user: "the in-car views pretty laggy").
function W.steadied(ic, id, raw, vel, dt)
    local v = vel or {0, 0, 0}
    local jump = not ic or ic.car ~= id
    if not jump then
        local d, far = 0, 0                            -- (off where its speed takes it; off the copy)
        for i = 1, 3 do
            d, far = d + (raw[i] - ic.last[i] - (v[i] or 0) * dt) ^ 2, far + (raw[i] - ic.p[i]) ^ 2
        end
        jump = d > 400 ^ 2 or far > 400 ^ 2
    end
    if jump then
        return {car = id, p = {raw[1], raw[2], raw[3], raw[4], raw[5], raw[6]}, v = {v[1] or 0, v[2] or 0, v[3] or 0},
                last = {raw[1], raw[2], raw[3]}}
    end
    if dt > 0 then
        local kv, kp, ka = math.min(1, dt * 3), math.min(1, dt * 2), math.min(1, dt * 10)
        for i = 1, 3 do
            ic.v[i] = ic.v[i] + ((raw[i] - ic.last[i]) / dt - ic.v[i]) * kv
            ic.p[i] = ic.p[i] + ic.v[i] * dt
            ic.p[i] = ic.p[i] + (raw[i] - ic.p[i]) * kp
            ic.last[i] = raw[i]
        end
        for i = 4, 6 do ic.p[i] = ic.p[i] + angle(raw[i] - ic.p[i]) * ka end
    end
    return ic
end

function watch_tick(pc, me, t)
    if watching and watching.cam and watching.cam:sub(1, 4) == "free" then
        local okf, shown = pcall(W.free_tick, pc, me, t)
        if okf and shown then return end
        if not okf then
            W.free_err = (W.free_err or 0) + 1
            if W.free_err <= 3 then log("watch: free camera failed: %s", tostring(shown)) end
        end
    else
        W.free_off(pc, me)
    end
    if not watching then                                 -- (no WATCH: the race display back, if it was put away)
        watch_off(pc, me)
        if hud_was ~= nil then game_hud(true) end
        return
    end
    local c = watching and cars[watching.id]
    if not (c and c.shown and c.actor:IsValid() and pc and pc:IsValid()) then
        -- nobody to follow: the flyover over the stage's road (aerial_tick), else your car as before
        if watching and watch_aerial and #watch_aerial >= 6 and pc and pc:IsValid() and me and me:IsValid() then
            local oka, shown = pcall(aerial_tick, pc, me, t)
            if oka and shown then return end
            if not oka then log("watch: aerial failed: %s", tostring(shown)) end
        end
        -- a car named but not drawn yet (TV gone to another driver, their car still being made; a moment's gap on its
        -- path): the camera held where it is up to 2 s, not cut to your car and back (30 Nov 2026: 9 such 0.3 s cuts
        -- in half an hour of TV, each at a change of driver)
        if W.on and pc and pc:IsValid() then
            W.miss_t = W.miss_t or t
            if t - W.miss_t < 2.0 then return end
        end
        watch_off(pc, me)
        if watching and last_new_t and t - last_new_t < STALE_S then game_hud(false) end   -- (WATCH, nobody yet)
        return
    end
    W.miss_t = nil
    local cam = watch_camera()
    if not cam then return end
    local world = UEHelpers.GetWorld()
    local dt = W.t and math.min(0.1, math.max(0, t - W.t)) or 0
    W.t = t
    -- The cameras follow a steadied copy of the car (the user, 21 Nov 2026: "it is still laggy"): carried on at the
    -- car's own speed every frame, then drawn a little towards where it is drawn; the small jumps between the app's
    -- updates are ironed out, a real change of course followed within a fraction of a second. A jump (a reset, another
    -- car): taken at once.
    local raw = c.shown
    if W.fp_car ~= watching.id then
        -- another car (TV's replay and back, another driver): a cut, every eased part of the shot starting there; the
        -- way it goes, the helicopter, the aim and the zoom eased over from the last car swung the camera across for a
        -- second or two (the user, 1 Dec 2026: "The TV replay scene change is a bit lagging")
        W.yaw, W.heli, W.aim, W.fov = nil, nil, nil, nil
    end
    local fp = W.fp
    if not fp or W.fp_car ~= watching.id or (raw[1] - fp[1]) ^ 2 + (raw[2] - fp[2]) ^ 2 + (raw[3] - fp[3]) ^ 2 > 400 ^ 2 then
        fp = {raw[1], raw[2], raw[3], raw[4], raw[5], raw[6]}
    else
        local v = c.vel or {0, 0, 0, 0, 0, 0}
        local k, ka = math.min(1, dt * 9), math.min(1, dt * 7)
        for i = 1, 3 do fp[i] = fp[i] + v[i] * dt fp[i] = fp[i] + (raw[i] - fp[i]) * k end
        for i = 4, 6 do fp[i] = fp[i] + (v[i] or 0) * dt fp[i] = fp[i] + angle(raw[i] - fp[i]) * ka end
    end
    W.fp, W.fp_car = fp, watching.id
    -- Inside the car (seat, cockpit, in-car) a steadier copy still: its speed averaged over about a third of a second,
    -- then only gently pulled to where the car is drawn. The playback's speed pulses with each batch from the app (+-20 %
    -- from one frame to the next, 26 Nov 2026), which the outside cameras' copy fp still carries; from inside the car
    -- every pulse moved the whole world.
    W.ic = W.steadied(W.ic, watching.id, raw, c.vel, dt)
    local p = fp
    -- (which way it goes: from how it moves, not its yaw, whose 0 isn't the model's front on every car: the camera sat
    -- beside the car, 21 Nov 2026; standing still: the last way kept)
    local v = c.vel
    local want = W.yaw
    if v and (v[1] * v[1] + v[2] * v[2]) > 300 * 300 then want = math.deg(math.atan(v[2], v[1])) end
    want = want or p[5]
    W.yaw = W.yaw and W.yaw + angle(want - W.yaw) * math.min(1, dt * 2.5) or want
    -- the shot: kept until its time is up (a TV camera: until the car has gone past), then the director's next
    local mode = watching.cam or "auto"
    local s = W.shot
    -- (another car: its first shot not the roadside camera, which waits for the car to come; back from TV's replay that
    -- was an empty road for seconds, the TV test of 1 Dec 2026)
    local other_car = s ~= nil and s.car ~= watching.id
    if s and (s.mode ~= mode or s.car ~= watching.id) then s = nil end
    if s and t >= s.ends then s = nil end
    if not s then
        for _ = 1, 3 do
            local name = pick_shot(mode, t)
            if other_car and name == "tv" then name = "chase" end
            s = new_shot(name, t, c, world)
            if s then break end
            if mode ~= "auto" then break end
        end
        s = s or new_shot("chase", t, c, world)
        s.mode, s.car = mode, watching.id
        W.last, W.shot = s.name, s
    end
    local loc, rot, fov
    local target = {p[1], p[2], p[3] + 80}
    if s.name == "tv" then
        loc = s.pos
        local d = vlen({target[1] - loc[1], target[2] - loc[2], target[3] - loc[3]})
        if d < s.min_d then s.min_d = d end
        -- gone past (further than its nearest by 30 m), or hidden from it a while: the next shot
        if d > s.min_d + 3000 and s.min_d < 8000 then s.ends = math.min(s.ends, t + 0.2) end
        if frame % 5 == 0 and d < 16000 then
            local sees = clear(world, loc, target, {c.actor}, 350)
            -- (coming: its sight along the road too; gone past, the road behind it is no longer in the route)
            if sees and d <= s.min_d + 200 and watch_route then
                sees = W.off_road(watch_route, loc, target) <= W.OFF_MAX
            end
            if sees then s.blocked, s.seen = nil, true
            elseif not s.blocked then s.blocked = t
            elseif s.seen and t - s.blocked > 1.0 then s.ends = t end  -- (lost behind something once seen: cut)
        end
        if t - s.t0 > 9 and s.min_d > 9000 then s.ends = t end       -- (it isn't coming: the road went elsewhere)
        if not s.seen and t - s.t0 > 8 then s.ends = t end            -- (never in its view: no more waiting)
        -- till the car is in its view the camera looks where it will come (not at trees or the ground between,
        -- the user's TV, 2 Dec 2026); then it turns after the car a little late, and zooms to keep it about the same size
        local look = (s.seen or not s.wait) and target or s.wait
        local dl = vlen({look[1] - loc[1], look[2] - loc[2], look[3] - loc[3]})
        W.aim = W.aim and vadd(W.aim, {look[1] - W.aim[1], look[2] - W.aim[2], look[3] - W.aim[3]}, math.min(1, dt * 7)) or look
        rot = look_rot(loc, W.aim)
        local f = math.max(7, math.min(62, math.deg(2 * math.atan(1150 / math.max(1, s.seen and d or dl)))))
        W.fov = W.fov and W.fov + (f - W.fov) * math.min(1, dt * 3) or f
        fov = W.fov
    elseif CAR_CAMS[s.name] and (function()
        local okc, comp = pcall(function() return c.actor[CAR_CAMS[s.name]] end)
        if not (okc and comp and comp:IsValid()) then return false end
        -- Inside the car the camera goes with it, so the car itself is drawn on the in-car copy (W.ic, above).
        local q = W.ic.p
        c.shown = {q[1], q[2], q[3], q[4], q[5], q[6]}
        pcall(function()
            c.actor:K2_SetActorLocationAndRotation({X = q[1], Y = q[2], Z = q[3]}, {Pitch = q[4], Yaw = q[5], Roll = q[6]},
                                                   false, {}, false)
        end)
        pcall(wheels_under, c, c.shown)                     -- (the wheels and suspension with it: not left on the raw pose)
        local l, r = comp:K2_GetComponentLocation(), comp:K2_GetComponentRotation()
        loc, rot = {l.X, l.Y, l.Z}, {Pitch = r.Pitch, Yaw = r.Yaw, Roll = r.Roll}
        if s.name == "seat" then
            -- The passenger seat (the user, 26 Nov 2026: "the screen/car shakes a lot"): the seat's place found once in the
            -- car's own axes (the driver's eye point mirrored across its centre line) and put each frame on the car as
            -- drawn (c.shown: mirroring about the steadied copy p slid the camera about in the cabin); the view's
            -- direction steadied as a head is (the samples' small pitch and roll moved the whole world with them).
            local raw = c.shown
            local ax, ay, az = rotation(raw[4], raw[5], raw[6])     -- (the car's left, forward, up)
            if not (W.seat and W.seat.car == c and W.seat.actor == c.actor) then
                local d = {l.X - raw[1], l.Y - raw[2], l.Z - raw[3]}
                local function dot(v, u) return v[1] * u[1] + v[2] * u[2] + v[3] * u[3] end
                -- (the camera's forward and up in the car's own axes: the car's axes are not the camera's, its pitch
                -- is the camera's roll; angles taken off each other tilted the view to the roof, 26 Nov 2026)
                local cf, _cr, cu = rotation(r.Pitch, r.Yaw, r.Roll)
                W.seat = {car = c, actor = c.actor, off = {-dot(d, ax), dot(d, ay), dot(d, az)},
                          f = {dot(cf, ax), dot(cf, ay), dot(cf, az)}, u = {dot(cu, ax), dot(cu, ay), dot(cu, az)},
                          head = {raw[4], raw[5], raw[6]}}
            end
            local o, h = W.seat.off, W.seat.head
            loc = {raw[1] + ax[1] * o[1] + ay[1] * o[2] + az[1] * o[3],
                   raw[2] + ax[2] * o[1] + ay[2] * o[2] + az[2] * o[3],
                   raw[3] + ax[3] * o[1] + ay[3] * o[2] + az[3] * o[3]}
            local kp, ky = math.min(1, dt * 6), math.min(1, dt * 14)  -- (pitch and roll eased more than the heading)
            h[1] = h[1] + angle(raw[4] - h[1]) * kp
            h[2] = h[2] + angle(raw[5] - h[2]) * ky
            h[3] = h[3] + angle(raw[6] - h[3]) * kp
            local sx, sy, sz = rotation(h[1], h[2], h[3])             -- (the car's axes, steadied as a head)
            local f, u = W.seat.f, W.seat.u
            rot = axes_rot(vnorm({sx[1] * f[1] + sy[1] * f[2] + sz[1] * f[3], sx[2] * f[1] + sy[2] * f[2] + sz[2] * f[3],
                                  sx[3] * f[1] + sy[3] * f[2] + sz[3] * f[3]}),
                           vnorm({sx[1] * u[1] + sy[1] * u[2] + sz[1] * u[3], sx[2] * u[1] + sy[2] * u[2] + sz[2] * u[3],
                                  sx[3] * u[1] + sy[3] * u[2] + sz[3] * u[3]}))
            if rawget(_G, "ACRDAILY_SEAT_LOG") then                -- (a probe's: the camera against the car, each frame)
                print(string.format("[SEAT] %.4f car %.2f %.2f %.2f cam %.2f %.2f %.2f pos %.1f %.1f %.1f\n", t,
                    raw[4], raw[5], raw[6], rot.Pitch, rot.Yaw, rot.Roll, loc[1], loc[2], loc[3]))
            end
        end
        local okf, f = pcall(function() return comp.FieldOfView end)
        fov = (okf and type(f) == "number" and f > 20 and f < 120) and f or 75
        return true
    end)() then
        -- (placed above: the car's own camera point, moving with the car as drawn)
    elseif MOUNTS[s.name] or CAR_CAMS[s.name] then
        local m = MOUNTS[s.name] or MOUNTS.onboard
        local ax, ay, az = rotation(p[4], p[5], p[6])          -- (the car's left, forward, up)
        loc = {p[1] + ay[1] * m[1] + ax[1] * m[2] + az[1] * m[3],
               p[2] + ay[2] * m[1] + ax[2] * m[2] + az[2] * m[3],
               p[3] + ay[3] * m[1] + ax[3] * m[2] + az[3] * m[3]}
        local pt, yw = math.rad(m[4]), math.rad(m[5])
        local f = vadd({ay[1] * math.cos(pt), ay[2] * math.cos(pt), ay[3] * math.cos(pt)}, az, math.sin(pt))
        f = vnorm(vadd({f[1] * math.cos(yw), f[2] * math.cos(yw), f[3] * math.cos(yw)}, ax, math.sin(yw)))
        local u = vnorm(vadd({az[1] * math.cos(pt), az[2] * math.cos(pt), az[3] * math.cos(pt)}, ay, -math.sin(pt)))
        rot = axes_rot(f, u)
        fov = m[6]
    elseif s.name == "heli" then
        -- high and far behind to one side, drifting after the car (a helicopter can't keep up exactly)
        local yr = math.rad(W.yaw)
        local fx, fy = math.cos(yr), math.sin(yr)
        s.side = s.side or (math.random() < 0.5 and 1 or -1)
        local want_at = {p[1] - fx * 2600 - fy * 1500 * s.side, p[2] - fy * 2600 + fx * 1500 * s.side, p[3] + 2300}
        W.heli = W.heli and vadd(W.heli, {want_at[1] - W.heli[1], want_at[2] - W.heli[2], want_at[3] - W.heli[3]},
                                 math.min(1, dt * 0.9)) or want_at
        loc = W.heli
        rot = look_rot(loc, target)
        fov = 38
        -- (the car under trees, the helicopter looking at the canopy: the next shot, the user's TV, 2 Dec 2026)
        if frame % 5 == 0 then
            if clear(world, loc, target, {c.actor}, 350) then s.blocked = nil
            elseif not s.blocked then s.blocked = t
            elseif t - s.blocked > 1.0 and t - s.t0 > 1.5 then s.ends = t end
        end
    else
        local vw = VIEWS[s.name] or VIEWS.chase
        local yr = math.rad(W.yaw)
        local fx, fy = math.cos(yr), math.sin(yr)                 -- (the car's forward, in the game's X / Y)
        loc = {p[1] + fx * vw[1] - fy * vw[2], p[2] + fy * vw[1] + fx * vw[2], p[3] + vw[3]}
        rot = look_rot(loc, {p[1], p[2], p[3] + 90})              -- (looking at the car, a little above its root)
        fov = vw[4]
    end
    crumb("watch: camera " .. tostring(s.name))
    cam:K2_SetActorLocationAndRotation({X = loc[1], Y = loc[2], Z = loc[3]}, rot, false, {}, false)
    pcall(function() cam.CameraComponent:SetFieldOfView(fov + 0.0) end)
    W.loc = {X = loc[1], Y = loc[2], Z = loc[3]}
    _G.ACRDAILY_SHOT = s.name                                  -- (the camera on: the app's broadcast shows it)
    crumb("watch: sound")
    sound_tick(c, watching.id, t, dt)
    -- (its speed, as the game reads a car's: a ghost moved without physics says 0, and the pace notes' look-ahead
    -- goes by the speed along the stage)
    pcall(function()
        local v = c.vel or {0, 0, 0}
        c.actor.RootComponent.ComponentVelocity = {X = v[1] + 0.0, Y = v[2] + 0.0, Z = v[3] + 0.0}
    end)
    crumb("watch: livery")
    pcall(livery_tick, c, me, t)
    crumb("watch: damage")
    pcall(LOOK.tick, c)
    -- (the game's pace notes are left on your own car: pointed at the car followed on the in-car shots (22 Nov 2026), they
    -- were never heard on TV, and the hand-over, tried again every 15 frames after a search through every object, is
    -- the likeliest cause of replays and TV stuttering on the interior cameras only: issue #174, 24 Dec 2026)
    -- the driver's own figure away on the cockpit shot (the camera is at their eyes: it showed the inside of their
    -- helmet, 22 Nov 2026); back on any other
    local no_driver = s.name == "cockpit"
    -- the steering wheel shown in their car (the interior's bones: hidden on the stage when you drive without the
    -- game's wheel, which took it off the car watched too: "there is no wheel in the broadcast", 22 Nov 2026)
    if not c.wheel_shown and frame % 30 == 0 then
        crumb("watch: steering wheel")
        c.wheel_shown = true
        for _, part in ipairs(c.inside or {}) do
            local okn, n = pcall(function() return part:GetFName():ToString() end)
            if okn and n == "InternalMesh" and part:IsValid() then
                for _, b in ipairs({"ROOT_SteeringWheel", "SM_IntSteeringWheel", "SM_IntSteeringWheelDecals",
                                    "Bone_SteeringColumn", "Bone_SteeringShaft01", "Bone_SteeringShaft02"}) do
                    pcall(function()
                        if part:IsBoneHiddenByName(FName(b)) then
                            part:UnHideBoneByName(FName(b))
                            log("watch: steering wheel part shown: %s", b)
                        end
                    end)
                end
            end
        end
    end
    local no_co = s.name == "seat"
    if c.codriver_hidden ~= no_co then
        pcall(driver_visible, c, not no_co, true)
        c.codriver_hidden = no_co
    end
    if c.driver_hidden ~= no_driver or W.drv_car ~= c then
        if W.drv_car and W.drv_car ~= c and W.drv_car.driver_hidden then pcall(driver_visible, W.drv_car, true) end
        if W.drv_car and W.drv_car ~= c and W.drv_car.codriver_hidden then
            pcall(driver_visible, W.drv_car, true, true)
            W.drv_car.codriver_hidden = false
        end
        crumb("watch: driver figure")
        pcall(driver_visible, c, not no_driver)
        c.driver_hidden, W.drv_car = no_driver, c
    end
    -- your own car, the one WATCH set up and left standing on the start line, out of sight while another is followed:
    -- it overlapped the car followed there (two cars in one place, a livery of one over the other's: the Discord report
    -- of 26 Nov 2026). Back in sight in watch_off. (Its paint is still read from it for the livery: hidden meshes keep it.)
    if me and me:IsValid() then
        local okad, addr = pcall(function() return me:GetAddress() end)
        if okad and W.hidden_addr ~= addr and pcall(function() me:SetActorHiddenInGame(true) end) then
            W.hidden, W.hidden_addr = me, addr
            log("watch: your own car out of sight")
        end
    end
    -- the view on it: once, and again now and then (a game's own camera change may take it back)
    if not W.on or t - W.set_t > 1.0 then
        local ok, vt = pcall(function() return pc:GetViewTarget() end)
        if not W.on or not (ok and vt and vt:IsValid() and vt:GetAddress() == cam:GetAddress()) then
            crumb("watch: view target")
            local ok_set, why = pcall(function() pc:SetViewTargetWithBlend(cam, W.on and 0.0 or 0.6, 0, 0.0, false) end)
            if not ok_set then log("watch: view not set: %s", tostring(why)) end
            if not W.on then log("watch: on %s (%s)", watching.id, watching.cam) end
        end
        game_hud(false)                                       -- (its race display: your car's, not theirs)
        W.on, W.set_t = true, t
    end
end

-- STEERING: what the car is steered with, from the game's own controls (tried with a wheel and the keyboard, 29 Dec 2026). Its
-- action IA_SteerWheel is a wheel's axis ("GenericUSBController_Axis1_046D_C29A": which one, by its vendor and product), IA_Steer
-- the keyboard's two keys and a pad's stick. The one in use is the last that MOVED: a wheel left alone stays where it was, not at
-- 0 (0.11 then), and the game's forces can turn one while the car is driven with the keys, so a key or the stick held counts first
-- and for HOLD_S after. Read only. (A global table: main.lua is near Lua's 200-local limit.)
STEERING = {EVERY_S = 0.1, MOVED = 0.04, STICK = 0.15, HOLD_S = 1.0, MAP_S = 30.0, MAP_NONE_S = 5.0, t = -1e9, look = -1e9, at = {}}
steer_now = nil

function STEERING.map(pc)
    local keys = {}
    local p = pc.PlayerInput
    if not (p and p:IsValid()) then return keys end
    p.EnhancedActionMappings:ForEach(function(_, e)
        pcall(function()
            local m = e:get()
            local action = m.Action:GetFName():ToString()
            if action ~= "IA_Steer" and action ~= "IA_SteerWheel" then return end
            local key = m.Key.KeyName:ToString()
            if key == "None" then return end
            local kind = (action == "IA_SteerWheel" or key:find("^GenericUSB")) and "w" or key:find("^Gamepad") and "p" or "k"
            local v, id = key:match("_(%x%x%x%x)_(%x%x%x%x)$")
            keys[#keys + 1] = {kind = kind, id = v and (v .. id) or "", key = {KeyName = FName(key)}}
        end)
    end)
    return keys
end

function STEERING.tick(me, pc, t)
    local S = STEERING
    if watching then steer_now = nil return end
    if t - S.t < S.EVERY_S then return end
    S.t = t
    local of = me:GetAddress()
    if S.of ~= of then S.of, S.keys, S.now, S.at, S.look = of, nil, nil, {}, -1e9 end       -- (another car: another run)
    if t - S.look >= ((S.keys and #S.keys > 0) and S.MAP_S or S.MAP_NONE_S) then             -- (a key changed in the pause menu)
        S.look = t
        S.keys = S.map(pc)
    end
    for _, k in ipairs(S.keys) do
        local v = pc:GetInputAnalogKeyState(k.key)
        if k.kind == "k" then
            if v ~= 0 then S.at.k = t end
        elseif k.kind == "p" then
            if math.abs(v) > S.STICK then S.at.p = t end
        else                                             -- (a wheel: so far from where it stood within the last second)
            if not k.from or t - k.from_t >= 1.0 then k.from, k.from_t = v, t end
            if math.abs(v - k.from) >= S.MOVED then S.at.w, S.id, k.from, k.from_t = t, k.id, v, t end
        end
    end
    local function lately(x, s) return S.at[x] and t - S.at[x] < s end
    if lately("k", 0.05) then S.now = "k"
    elseif lately("p", 0.05) then S.now = "p"
    elseif lately("w", 0.05) and not lately("k", S.HOLD_S) and not lately("p", S.HOLD_S) then S.now = "w" .. S.id end
    steer_now = #S.keys > 0 and (S.now or "-") or nil
end

local function tick()
    frame = frame + 1
    spawned_this_frame = false
    local t_pawn = os.clock()
    local me, pc = pawn()
    SLOW.note("pawn", (os.clock() - t_pawn) * 1000)
    local t = frame_clock(me or pc)
    if me then                                         -- (slow frames: on a stage, and driving or not)
        SLOW.stage_frames = SLOW.stage_frames + 1
        if frame % 15 == 0 then
            local okl, l = pcall(function() return me:K2_GetActorLocation() end)
            if okl and l then SLOW.at(t, l.X, l.Y, l.Z) else SLOW.was, SLOW.moving = nil, false end
        end
    elseif SLOW.stage_frames > 0 then
        SLOW.stage_frames, SLOW.moving, SLOW.miss, SLOW.was = 0, false, {}, nil
    end
    local car = me and PAWN.is(me, PAWN.CAR, true) and me or nil       -- (not the Service Park's own, nor a camera)
    if me then
        SLOW.run("penalty", read_penalty, t)
        if car then SLOW.run("livery", tell_livery, car, t) end
        SLOW.run("co-driver", codriver_off, t)                         -- (COPILOT: the game's co-driver kept off)
        SLOW.run("cockpit", COCKPIT.tick, pc, t)                     -- (COCKPIT: enforce interior cameras + report K tag)
        SLOW.run("steering", STEERING.tick, me, pc, t)               -- (STEERING: wheel, pad or keys, the T tag)
    else
        -- (a camera of the game's on, as over a stage's results: a penalty given after the finish line still counts)
        if pc and pen_obj then SLOW.run("penalty", read_penalty, t, true) else penalty_now = nil end
        codriver_now = nil
        cockpit_now = nil
        steer_now = nil
    end
    SLOW.run("damage", write_damage, car, t)
    if not watching then SLOW.run("look", LOOK.write, car, t) end   -- (your own car only: WATCH moves other cars, not yours)
    local t_cam = os.clock()
    local cam = write_camera(pc)
    SLOW.note("camera", (os.clock() - t_cam) * 1000)
    _G.ACRDAILY_NAMES = nil                            -- (the names over the cars, for hud.lua: set again below)
    t_cam = os.clock()
    local seq, when, ghosts, warm_now, names_now = read_ghosts(t)
    SLOW.note("ghosts file", (os.clock() - t_cam) * 1000)
    local fresh = seq and seq ~= last_seq
    if fresh then
        last_seq, last_new_t, warm, ghost_names = seq, t, warm_now, names_now or {}
        watching = ghost_names["\0watch"]
        ghost_names["\0watch"] = nil
        if ghost_names["\0route"] then watch_route = ghost_names["\0route"] end   -- (kept between the app's updates)
        ghost_names["\0route"] = nil
        watch_aerial = ghost_names["\0aerial"]         -- (WATCH with nobody on the stage: its whole road, or nil)
        ghost_names["\0aerial"] = nil
        watch_dash = ghost_names["\0wdash"]
        ghost_names["\0wdash"] = nil
        watch_livery = ghost_names["\0wlivery"]
        ghost_names["\0wlivery"] = nil
        SEE.on_ = ghost_names["\0glass"] ~= false      -- (the player's "See-through up close"; an older app: on)
        ghost_names["\0glass"] = nil
        watch_rate = ghost_names["\0wrate"] or 1       -- (a REPLAY's speed; live drivers: always 1)
        ghost_names["\0wrate"] = nil
        watch_look = ghost_names["\0wlook"]            -- (a REPLAY: its car's damage at its clock; nil: none said)
        ghost_names["\0wlook"] = nil
        if not watching then watch_route = nil end
    end
    if not me then                                     -- (no car of yours: a menu, another stage loading)
        W.free_off(nil, nil)
        watch_off(nil, nil)
        hud_was = nil                                  -- (a new level: its own race display)
        for k in pairs(classes) do classes[k] = nil end   -- (the cars' classes: looked up again on the next stage)
        for id in pairs(cars) do remove(id, t, true) end
        empty_pool()
        pool_leader = nil
        return
    end
    local me_at = me:GetAddress()                      -- (Lua wrappers differ each time: compare the objects)
    if pool_leader ~= me_at then                       -- (another car of yours, a restart: the kept ones follow the old)
        empty_pool()
        pool_leader = me_at
    end
    if SETTLE.leader ~= me_at then SETTLE.leader, SETTLE.t = me_at, t end
    local settled = t - SETTLE.t >= SETTLE.S          -- (no car made while the game sets its race up: SETTLE)
    if last_new_t and t - last_new_t > STALE_S then
        W.free_off(pc, me)
        watch_off(pc, me)
        for id in pairs(cars) do remove(id, t) end     -- (the app stopped telling: kept for when it tells again)
        return
    end
    if fresh and LOAD.s.max and not watching then          -- (too slow with all of them: the nearest only, LOAD.frame)
        local l = me:K2_GetActorLocation()
        ghosts = LOAD.pick(ghosts, LOAD.s.max, {X = l.X, Y = l.Y, Z = l.Z}, cars)
    end
    if fresh then
        local t_pose = when and app_to_here(when, t) or t
        for id, g in pairs(ghosts) do
            local c = cars[id]
            if c and (not c.actor:IsValid() or c.leader ~= me_at or c.cls ~= g.cls) then
                remove(id, t, c.leader ~= me_at)       -- (your car was replaced: a restart; or they changed car)
                c = nil
            end
            if not c and held_cars[id] then            -- (back from TV's replay: their own car, painted, at once)
                local h = held_cars[id]
                held_cars[id] = nil
                if h.actor:IsValid() and h.leader == me_at and h.cls == g.cls then
                    h.actor:SetActorHiddenInGame(false)
                    h.near = false
                    c = h
                    cars[id] = c
                else
                    destroy(h)
                end
            end
            if not c then
                c = take(g.cls, me_at)                 -- (one kept: at once, no hitch)
                if not c and not spawned_this_frame and settled then
                    c = make(me, g, me_at)             -- (else one new car a frame at most: the next file brings it)
                    spawned_this_frame = true
                end
                if c then cars[id] = c end
            end
            if c then
                c.seen_t = t
                took(c, g, t_pose, t)
            end
        end
    end
    if settled then
        local t_warm = os.clock()
        warm_up(me, me_at, t)
        SLOW.note("warm up", (os.clock() - t_warm) * 1000)
    end
    if frame % 60 == 0 then empty_pool(POOL_KEEP_S, t) end
    local me_loc = frame % 15 == 0 and (W.on and W.loc or me:K2_GetActorLocation()) or nil   -- (near or far: a few
    -- times a second; WATCH: from its camera)
    local here = nil                                   -- (where your car is and which way it faces: near_hide)
    if next(cars) then
        local l, r = me:K2_GetActorLocation(), me:K2_GetActorRotation()
        local yaw = math.rad(r.Yaw)
        here = {X = l.X, Y = l.Y, Z = l.Z, cy = math.cos(yaw), sy = math.sin(yaw)}
        -- (the camera behind your car, a chase view: checked there too; bonnet, dash, helmet, bumper: it is in your car)
        here.cam_out = cam ~= nil and ((cam.X - l.X) ^ 2 + (cam.Y - l.Y) ^ 2 + (cam.Z - l.Z) ^ 2) > CAM_OUT ^ 2
    end
    if me_loc then LOAD.rank(me_loc) end
    local drawn = 0
    for id, c in pairs(cars) do
        if t - (c.seen_t or t) > GONE_S then
            remove(id, t)
        elseif c.base and c.actor:IsValid() then       -- every frame: where it is now
            -- (moved, not teleported: the picture then knows how it moves, like every other car, for the motion
            -- blur and for DLSS / TAA and frame generation, which smeared or stuttered a car that teleported each
            -- frame; it has no physics and no collision, so nothing else changes)
            -- (left as it is: one that stands still; two frames of three, one well behind the camera: LOAD)
            local g = carried(c, t)
            c.skip = (c.skip or 0) + 1
            if not c.shown or not (LOAD.still(c, g) or (cam and c.skip % 3 ~= 0 and not W.on and LOAD.behind(cam, g))) then
                local p = place_wheels(c, g, t)              -- (the wheels first: the body lifted onto them)
                c.actor:K2_SetActorLocationAndRotation({X = p[1], Y = p[2], Z = p[3]},
                    {Pitch = p[4], Yaw = p[5], Roll = p[6]}, false, {}, false)
                c.shown = p
            end
            drawn = drawn + 1
            LOAD.keep(c, t)
            if W.on and watching and watching.id == id then
                -- (WATCH: the car followed is never hidden, the camera being on it: its onboard showed no bonnet)
                if c.near then
                    c.near = false
                    c.actor:SetActorHiddenInGame(false)
                end
            elseif W.free and W.free.on then              -- (the free camera: your own car is out of sight, none hidden near it)
                if c.near then
                    c.near = false
                    c.actor:SetActorHiddenInGame(false)
                end
            elseif here then
                near_hide(c, cam, here)
            end
            if frame % 60 == 0 then quiet_gauges(c) end
            if me_loc then
                detail(c, me_loc, W.on and watching and watching.id == id or false)
                SEE.tick(c, me_loc, W.on)                   -- (near your car: see-through)
            end
        end
    end
    if watching or W.on then
        LOAD.s = LOAD.new()                            -- (WATCH: the cars are what you came for)
    else
        local had = LOAD.s.max
        LOAD.frame(LOAD.s, t, drawn)
        if LOAD.s.max ~= had then
            log("ghost cars: %s shown at most now (%.0f ms a frame with %d%s)", LOAD.s.max or "all", LOAD.s.ms or 0, drawn,
                LOAD.s.free and string.format(", %.0f without any", LOAD.s.free) or "")
        end
    end
    local t_watch = os.clock()
    watch_tick(pc, me, t)
    SLOW.note("watch", (os.clock() - t_watch) * 1000)
    -- the drivers' names over their cars, drawn by hud.lua with the game's camera (not over one hidden in your car,
    -- nor one out of sight, as the app says)
    if cam and names_by_game then
        local list = {}
        -- (the free camera: the names placed with where it is put for this frame. `cam` is the last frame's: turned or
        -- flown, every name trailed its car. Not while the view still glides over to it: `cam` is elsewhere then)
        local free = W.free and W.free.on and W.free_cam
        local was = free and W.free_was
        if was and (cam.X - was.X) ^ 2 + (cam.Y - was.Y) ^ 2 + (cam.Z - was.Z) ^ 2 < 50 ^ 2 then cam = free end
        for id, c in pairs(cars) do
            local n = ghost_names[id]
            -- (WATCH: not over the car followed: the camera is on it, so its name sat in the middle of the screen, and
            -- the broadcast's driver bar says it; the user, 28 Nov 2026)
            local followed = W.on and watching and watching.id == id and not (W.free and W.free.on)
            if n and n.shown and c.shown and not c.near and not followed then
                local x, y, z = c.shown[1], c.shown[2], c.shown[3] + NAME_UP
                if free then x, y, z = W.free.over(cam, c.shown) end
                list[#list + 1] = {x = x, y = y, z = z, text = n.text,
                                   colour = n.colour, flag = ghost_names["\0flag:" .. id],
                                   mic = ghost_names["\0mic:" .. id]}
            end
        end
        _G.ACRDAILY_NAMES = {cam = cam, list = list, t = t}
    end
    trace_frame(t)
end

-- The app's timer drawn in the game, for VR (hud.lua): when the app writes ingame-hud.txt.
local ok_hud, hud = pcall(require, "hud")
if not ok_hud or type(hud) ~= "table" then
    log("no hud.lua (%s): no timer in the game", tostring(hud))
    hud = nil
end
names_by_game = hud ~= nil                             -- (it draws the drivers' names over their cars too)

-- ACR DAILY inside the game (appui.lua, 0.2): MULTIPLAYER's ACR DAILY tile and the app's pages, while the app writes
-- ingame-app.txt. While %APPDATA%\ACR Daily\app-dev.on exists, appui.lua is loaded again when it changes on disk.
local ok_app, appui = pcall(require, "appui")
if not ok_app or type(appui) ~= "table" then
    log("no appui.lua (%s): no ACR DAILY in the game's menu", tostring(appui))
    appui = nil
end
local APP_DEV = DIR .. "app-dev.on"
local APP_HERE = (debug.getinfo(1, "S").source or ""):match("^@(.*[/\\])") or ""
local app_dev_size = nil
local function app_dev_reload()
    local flag = io.open(APP_DEV, "r")
    if not flag then return end
    flag:close()
    local size = ""
    for _, n in ipairs({"appui.lua", "drive.lua"}) do
        local h = io.open(APP_HERE .. n, "rb")
        if h then
            size = size .. tostring(h:seek("end")) .. "/"
            h:close()
        end
    end
    if app_dev_size == nil then app_dev_size = size end
    if size == app_dev_size then return end
    app_dev_size = size
    if appui and appui.unload then pcall(appui.unload) end
    package.loaded["drive"] = nil
    package.loaded["hudkit"] = nil                       -- (the pages' own copy made again: the HUD keeps its own)
    local ok, fresh = pcall(dofile, APP_HERE .. "appui.lua")
    log("dev: appui.lua loaded again: %s", ok and "ok" or tostring(fresh))
    if ok and type(fresh) == "table" then appui = fresh end
end

-- On the game thread, every frame (one loop for the mod's whole life: no callback made per frame). A UE4SS without
-- frame loops: as often as it runs delayed ones (each game frame, at most).
local errors, hud_errors, app_errors = 0, 0, 0
local function step()
    local crumbs = W.on                               -- (WATCH: each step on disk, ghost-crumbs.txt)
    if crumbs then crumb("ghost cars") end
    local t0 = os.clock()
    SLOW.in_step = true
    local ok, err = pcall(tick)
    local t1 = os.clock()
    if crumbs then crumb("hud and pages") end
    if not ok then
        errors = errors + 1
        if errors <= 3 or errors % 300 == 0 then log("error (%d): %s", errors, tostring(err)) end
    end
    if hud then
        local ok2, err2 = pcall(hud.tick, now())
        if not ok2 then
            hud_errors = hud_errors + 1
            if hud_errors <= 3 or hud_errors % 300 == 0 then log("timer error (%d): %s", hud_errors, tostring(err2)) end
        end
    end
    local t2 = os.clock()
    if frame % 60 == 0 and not SLOW.moving then pcall(app_dev_reload) end   -- (no file opened while driving)
    if appui then
        local ok3, err3 = pcall(appui.tick, now())
        if not ok3 then
            app_errors = app_errors + 1
            if app_errors <= 3 or app_errors % 300 == 0 then log("ACR DAILY pages error (%d): %s", app_errors, tostring(err3)) end
        end
    end
    pcall(SLOW.frame, t0, {{"ghost cars", (t1 - t0) * 1000}, {"displays", (t2 - t1) * 1000},
                           {"pages", (os.clock() - t2) * 1000}})
    SLOW.in_step = false
    return false
end
if type(LoopInGameThreadAfterFrames) == "function" then
    LoopInGameThreadAfterFrames(1, step)
    log("moving the cars every frame")
else
    LoopInGameThreadWithDelay(1, step)
    log("moving the cars every 1 ms at most (no frame loop in this UE4SS)")
end
