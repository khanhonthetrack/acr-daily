-- ghostload.lua's rules (issue #207), run by test_mod_ghostload.py: which parts a ghost keeps, who gets a shadow and
-- headlights, which cars stay, and the limiter against a made-up PC.
local M = dofile(arg[1])
local function ok(v, what) if not v then error("FAILED: " .. what, 2) end end

-- the parts, by the names the game's cars have (read in the game, 28 Dec 2026)
for _, n in ipairs{"Body_Component", "Door_FL_Component", "Hood_Component", "Bumper_F_Component", "TyreMesh_LF", "RimMesh_RR"} do ok(M.casts(n), n) end
for _, n in ipairs{"Disc_LF", "InternalMesh", "ExternalFrontGlass", "Lights_FL_Component", "Wipers"} do ok(not M.casts(n), n) end
for _, n in ipairs{"Disc_LF", "Caliper_RR", "RimBlur_LF", "TyreBlur_RR", "InternalMesh", "CoDriverSeat", "Wipers", "SK_Antennas"} do ok(M.small(n), n) end
for _, n in ipairs{"Body_Component", "TyreMesh_LF", "RimMesh_LF", "ExternalFrontGlass", "Lights_RL_Component", "SuspensionsMesh"} do ok(not M.small(n), n) end
for _, n in ipairs{"Frontlight_L", "Frontlight_R", "AuxLight_1"} do ok(M.headlight(n) and M.outside(n), n) end
ok(M.outside("Rearlight_L") and not M.headlight("Rearlight_L"), "rear lights")
for _, n in ipairs{"GaugeRPMLight", "ReadingLightSpot", "LicensePlateLight_L", "ShiftGearIndicatorLight", "HighBeamIndicatorLight", "LowBeamIndicatorLight"} do
    ok(not M.outside(n), n)
end

-- the tiers
local a = M.tier(nil, 10, 1, false, false) ok(a.shadow and a.light and a.wheels and not a.full, "near")
a = M.tier(a, 50, 1, false, false) ok(a.shadow and not a.wheels, "a shadow kept a little further out")
a = M.tier(a, 56, 1, false, false) ok(not a.shadow and a.light, "then gone; the headlights stay")
a = M.tier(a, 50, 1, false, false) ok(not a.shadow, "back only when nearer")
ok(not M.tier(nil, 10, 5, false, false).shadow and not M.tier(nil, 10, 4, false, false).light, "the nearest few only")
a = M.tier(nil, 10, 1, true, false) ok(a.light and not a.shadow, "fewer shown: no shadows")
a = M.tier(nil, 400, 9, true, true) ok(a.shadow and a.light and a.wheels and a.full, "WATCH's own car: all")

-- the wheels that look for the ground: near, each every other frame; else each every fourth
for _, near in ipairs{true, false} do
    local n = {0, 0, 0, 0}
    for turn = 1, 4 do for i = 1, 4 do if M.looks(near, i, turn) then n[i] = n[i] + 1 end end end
    for i = 1, 4 do ok(n[i] == (near and 2 or 1), "wheel " .. i) end
end
-- a car standing still is left alone after a moment, and moved again at once
local c, still = {}, nil
for k = 1, 60 do still = M.still(c, {100, 200, 5, 0, 90, 0}) ok(still == (k > M.STILL_N + 1), "frame " .. k) end
ok(not M.still(c, {100.2, 200, 5, 0, 90, 0}), "off it goes") ok(not M.still(c, {100.2, 200, 5, 0, 90, 0}), "and a moment again")
-- behind: looking along +X
local cam = {X = 0, Y = 0, Z = 0, Yw = 0}
ok(M.behind(cam, {-9000, 0, 0}) and not M.behind(cam, {-3000, 0, 0}) and not M.behind(cam, {9000, 0, 0}), "behind")

-- the nearest of them; one already shown stays unless another is well nearer
local g = {A = {0, 1000, 0}, B = {0, 9000, 0}, C = {0, 12000, 0}, D = {0, 40000, 0}}
local function ids(t) local o = {} for k in pairs(t) do o[#o + 1] = k end table.sort(o) return table.concat(o) end
local at = {X = 0, Y = 0, Z = 0}
ok(ids(M.pick(g, 2, at, {})) == "AB", "the nearest two") ok(ids(M.pick(g, 2, at, {C = 1})) == "AC", "C was there")
ok(ids(M.pick(g, 2, at, {D = 1})) == "AB", "D too far for that") ok(ids(M.pick(g, 0, at, {})) == "", "none") ok(M.pick(g, 4, at, {}) == g, "all")

-- a made-up PC: free_ms a frame without ghosts, car_ms for each; `there` cars on the stage. Run secs seconds.
local function pc(free_ms, car_ms, hitch)
    local P = {s = M.new(), t = 100, n = 0, there = 10, free = free_ms, car = car_ms, log = {}}
    function P.run(secs)
        local stop, k = P.t + secs, 0
        while P.t < stop do
            P.n = math.min(P.there, P.s.max or 99)
            k = k + 1
            P.t = P.t + (P.free + P.car * P.n) / 1000 + ((hitch and k % 50 == 0) and 0.2 or 0)
            local had = P.s.max
            M.frame(P.s, P.t, P.n)
            if P.s.max ~= had then P.log[#P.log + 1] = tostring(P.s.max) end
        end
        return P
    end
    return P
end
local function run_of(P) return table.concat(P.log, " ") end
-- fast enough: never touched, hitches or not
ok(run_of(pc(12, 0.5).run(120)) == "", "a fast PC") ok(run_of(pc(12, 0.5, true).run(120)) == "", "with a 200 ms hitch every 50 frames")
-- #207: 60 a second without them, 12 with ten of them
local P = pc(16, 6.5).run(15)
ok(run_of(P) == "5 2 1" or run_of(P) == "5 2", "10 -> 5 -> 2: " .. run_of(P)) ok(P.free + P.car * P.n < 30, "playable within 15 s")
local cuts = P.s.cuts P.run(600) ok(P.s.cuts - cuts <= 6, "and it doesn't swing: " .. run_of(P))
-- slow whatever is there: they all come back, and it isn't tried again and again
P = pc(40, 0.1).run(12) ok(P.s.max == nil and run_of(P) == "5 nil", "not the ghosts: " .. run_of(P))
P.run(600) ok(P.s.cuts <= 5, "tried seldom: " .. P.s.cuts)
-- known to be as slow without any: not tried at all
P = pc(40, 0.1) P.there = 0 P.run(5) P.there = 10 P.run(120) ok(run_of(P) == "", "slow without them too")
-- the crowd at the start gone and the game quick again: they come back
P = pc(16, 6.5).run(20) P.car = 0.4 P.run(200) ok(P.s.max == nil, "all back: " .. run_of(P))
-- it stood still (a menu, loading): that isn't a slow frame rate
P = pc(12, 0.5).run(5) for _ = 1, 20 do P.t = P.t + 1.5 M.frame(P.s, P.t, 10) end ok(P.s.max == nil, "a standing game")
print("ok")
