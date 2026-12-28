-- What the ghost cars cost the game, kept down (issue #207: "with live ghosts on, 10-15 fps in a rally driven together").
-- Measured in the game on 28 Dec 2026 (Wales, an RX 5700 XT at 2560x1080, ten different cars on the road ahead):
--   day:         62 frames a second without them, 47 with them
--   night, rain: 64 and 41. Of the card's 8.5 ms more a frame: 3.7 the "SSS" component each car carries (the game's fine
--                screen shadows for YOUR headlights: a pass over the whole screen for every car there is), 1.6 their
--                headlights, 1.5 their bodies, the rest their ~125 other parts (one level of detail each: a car 400 m off
--                is drawn as fully as one at your bumper). By day their shadows cost 1.8.
--   the game's own thread: 6 ms, all of it this mod moving them (2.0 the engine's own moves, about 200 parts a car; 2.7
--                rays for the ground under the wheels, four a car; 0.7 the wheels' places)
-- So: that pass never for a ghost, the lights inside a car never, headlights and shadows for the nearest few, small parts
-- near only; fewer rays, a car standing still left alone, one far behind you moved less often; and when the frame rate
-- still drops with ghosts there, fewer of them (the limiter below).
--
-- This file: the rules, no engine calls (client/tests/test_mod_ghostload.lua runs them); main.lua does what they say.
local M = {
    -- which part is what, by its name
    SHADOW_M = 40, SHADOW_OUT_M = 55, SHADOW_CARS = 4,     -- a ghost casts its shadow this near, the nearest few only
    LIGHT_M = 120, LIGHT_OUT_M = 150, LIGHT_CARS = 3,      -- its headlights light the road (its lamps are lit anyway)
    GLASS_CARS = 3,                                        -- see-through up close (main.lua SEE): this many at once
    WHEELS_M = 40, WHEELS_CARS = 4,                        -- two of its wheels looked for the ground a frame; else one
    BEHIND_M = 60,                                         -- behind the camera and further than this: moved every 3rd frame
    STILL_CM = 0.05, STILL_N = 45,                         -- not moved more than this for so many frames: left standing
    STICK = 5000,                                          -- cm nearer a car already shown counts, when only some are
    -- the limiter
    SLOW_MS = 25.0,          -- slower than this (40 frames a second) with ghosts there: too slow
    AWFUL_MS = 50.0,         -- ... than this: acted on sooner
    HELPS = 0.93,            -- fewer cars must bring a frame under this share of what it took, or it isn't them
    WIN_S = 1.0,             -- a look: the frames of one second (its longest left out: a hitch isn't the frame rate)
    BACK_S = 15,             -- this long well under SLOW_MS before more are shown again; twice that each time it was wrong
    BACK_MAX_S = 240,
    HOLD_S = 60,             -- not tried again for this long when it wasn't them; twice that each time
    HOLD_MAX_S = 600,
    ALL = 10,                -- (the app sends ten at most)
}

function M.casts(name)       -- a part whose shadow is the car's shape; the others' are lost in it
    return name:find("^Body") or name:find("^Door") or name:find("^Hood") or name:find("^Boot") or name:find("^Bumper")
        or name:find("^Fender") or name:find("^Roof") or name:find("^TyreMesh") or name:find("^RimMesh") or false
end
function M.small(name)       -- a part nobody sees from further off (drawn with the car's inside: main.lua detail)
    return name:find("^Disc_") or name:find("^Caliper_") or name:find("Blur_") or name:find("^Internal")
        or name:find("Seat") or name:find("Wiper") or name:find("Antenna") or name:find("GlassParticles") or false
end
function M.headlight(name)   -- a light that lights the road
    return name:find("^Front") or name:find("^Aux") or name:find("^Additional") or false
end
function M.outside(name)     -- ... or can be seen from outside at all (the others: gauges, reading lights, number plates)
    return M.headlight(name) or name:find("^Rearlight") or name:find("[Bb]rake") or name:find("[Rr]everse")
        or false
end

-- What car c gets: d (metres from the camera), rank (1: the nearest), tight (the limiter is on), full (WATCH's own car:
-- everything). Remembers what it had: a little further out before it goes again.
function M.tier(had, d, rank, tight, full)
    if full then return {shadow = true, light = true, wheels = true, full = true} end
    local function near(on, m, out, n) return rank <= n and d < (on and out or m) end
    return {shadow = not tight and near(had and had.shadow, M.SHADOW_M, M.SHADOW_OUT_M, M.SHADOW_CARS),
            light = near(had and had.light, M.LIGHT_M, M.LIGHT_OUT_M, tight and 1 or M.LIGHT_CARS),
            wheels = d < M.WHEELS_M and rank <= M.WHEELS_CARS, full = false}
end

-- Does wheel i (1-4: front left, front right, rear left, rear right) look for the ground on this turn (1-4)?
function M.looks(near, i, turn) return turn == i or (near and (turn + 1) % 4 + 1 == i) end

-- Has car c, now at pose p (carried on to this frame), stood still long enough to be left as it is drawn?
function M.still(c, p)
    local l = c.last
    c.last = p
    if not l then c.stood = 0 return false end
    for i = 1, 6 do
        if math.abs(p[i] - l[i]) > M.STILL_CM then c.stood = 0 return false end
    end
    c.stood = (c.stood or 0) + 1
    return c.stood > M.STILL_N
end

-- Is it far behind the camera (at X, Y, Z in cm, looking along Yw degrees)?
function M.behind(cam, p)
    local dx, dy = p[1] - cam.X, p[2] - cam.Y
    local yaw = math.rad(cam.Yw)
    return dx * math.cos(yaw) + dy * math.sin(yaw) < 0 and dx * dx + dy * dy > (M.BEHIND_M * 100) ^ 2
end

-- The nearest `max` of the app's cars ({id -> {X, Y, Z, ...}}) to `at` {X, Y, Z}; shown: those there now ({id -> ...})
function M.pick(ghosts, max, at, shown)
    local list = {}
    for id, g in pairs(ghosts) do
        local d = math.sqrt((g[1] - at.X) ^ 2 + (g[2] - at.Y) ^ 2 + (g[3] - at.Z) ^ 2)
        list[#list + 1] = {d - (shown[id] and M.STICK or 0), id, g}
    end
    if #list <= max then return ghosts end
    table.sort(list, function(a, b) if a[1] ~= b[1] then return a[1] < b[1] end return a[2] < b[2] end)
    local out = {}
    for i = 1, max do out[list[i][2]] = list[i][3] end
    return out
end

-- The limiter: M.frame(s, t, n) on every frame on a stage, n ghosts drawn at t (seconds). s.max: the most to show, nil
-- for all of them. Slow with ghosts there: half of them go (the nearest stay), and it looks whether that helped. It
-- did: again, while it is still slow. It didn't: they all come back, it's something else. Fast again for a while, with
-- room for what more of them would cost: more of them.
function M.new()
    return {max = nil, slow = 0, ok = 0, quiet = -1e9, back = M.BACK_S, hold = M.HOLD_S, cuts = 0}
end

local function window(t, n, fresh) return {t = t, n = n, k = 0, worst = 0, last = t, fresh = fresh} end

function M.frame(s, t, n)
    local w = s.w
    if not w or t - w.last > 1.0 or t < w.last then       -- (the first; or the game stood still: loading, a menu)
        s.w, s.slow = window(t, n, true), 0
        return
    end
    if w.n ~= n then                                       -- (cars came or went: one second to settle first)
        s.w = window(t, n, true)
        return
    end
    local gap = t - w.last
    w.last, w.k = t, w.k + 1
    if gap > w.worst then w.worst = gap end
    if t - w.t < M.WIN_S or w.k < 4 then return end
    local ms = (t - w.t - w.worst) / (w.k - 1) * 1000
    s.w = window(t, n, false)
    if not w.fresh then M.judge(s, t, n, ms) end
end

function M.judge(s, t, n, ms)
    s.ms = ms
    if n == 0 then s.free = s.free and s.free * 0.7 + ms * 0.3 or ms end    -- (what a frame takes without any)
    local y = s.try
    if y then                                              -- fewer were just shown: did it help?
        s.try = nil
        if n < y.n then
            if ms > y.ms * M.HELPS then
                s.max, s.quiet, s.hold = y.max, t + s.hold, math.min(s.hold * 2, M.HOLD_MAX_S)
                s.slow = 0
                return
            end
            s.per = (y.ms - ms) / (y.n - n)                 -- (what one costs, ms a frame)
        end
    end
    if n > 0 and ms > M.SLOW_MS and t >= s.quiet and not (s.free and ms < s.free * 1.15) then
        s.slow, s.ok = s.slow + (ms > M.AWFUL_MS and 2 or 1), 0
        if s.slow >= 3 then
            if s.raised and t - s.raised < 20 then s.back = math.min(s.back * 2, M.BACK_MAX_S) end
            s.try, s.max, s.slow, s.raised, s.old = {ms = ms, n = n, max = s.max}, math.floor(n / 2), 0, nil, 0
            s.cuts = s.cuts + 1
        end
        return
    end
    s.slow = 0
    if not s.max then return end
    local add = math.max(1, s.max)
    if ms + (s.per or 2.0) * add < M.SLOW_MS * 0.9 then
        s.ok = s.ok + 1
        if s.ok * M.WIN_S >= s.back then
            s.max, s.ok, s.raised = s.max + add, 0, t
            if s.max >= M.ALL then s.max = nil end
        end
    else
        s.ok = 0
        -- (what one costs was seen in a crowd; spread over the stage they cost less: believed less and less, so they
        -- do come back; too soon, and the next wait is twice as long)
        s.old = (ms < M.SLOW_MS * 0.9) and (s.old or 0) + 1 or 0
        if s.old * M.WIN_S >= s.back then s.per, s.old = (s.per or 2.0) * 0.6, 0 end
    end
end

return M
