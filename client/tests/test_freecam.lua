-- freecam.lua with a made-up player controller (test_freecam.py): lua test_freecam.lua <freecam.lua>
function FName(n) return n end
local keys, hit, mx, my = {}, {}, 0, 0
local pc = {IsValid = function() return true end,
            IsInputKeyDown = function(_, k) return keys[k.KeyName] == true end,
            WasInputKeyJustPressed = function(_, k) return hit[k.KeyName] == true end,
            GetInputMouseDelta = function(_, a, b) a.DeltaX = mx b.DeltaY = my end,
            GetInputAnalogStickState = function(_, _w, a, b) a.StickX = 0 b.StickY = 0 end,
            GetInputAnalogKeyState = function() return 0 end}
local input = true
local me = {IsValid = function() return true end, DisableInput = function() input = false end, EnableInput = function() input = true end}
local real = print
print = function() end
local M = dofile(arg[1])
local floor = 1000
local h = {from = {0, 0, 5000}, look = {Pitch = 0, Yaw = 0}, home = {0, 0, 0}, frame = 0, jump = "0",
           floor = function() return floor end}
local t = 0
local function run(s)
    local p, r, f
    for _ = 1, math.floor(s * 60 + 0.5) do
        t = t + 1 / 60 h.frame = h.frame + 1
        p, r, f = M.tick(pc, me, t, 1 / 60, h)
    end
    return p, r, f
end
local function near(a, b, e, what) if math.abs(a - b) > e then error(what .. ": " .. a .. " not " .. b) end end
local p, r = run(0.5)
near(p[1], 0, 1, "stays put with no key") near(p[3], 5000, 1, "height kept")
assert(input == false, "the parked car's keys are off")
keys.W = true p = run(2) keys.W = nil
assert(p[1] > 2500 and math.abs(p[2]) < 1, "W flies forward: " .. p[1])
local x = run(2)[1]
near(run(1)[1], x, 20, "drifts to a stop")
mx = 1 p, r = run(0.5) mx = 0
assert(r.Yaw > 10 and r.Yaw < 90, "the mouse turns it: " .. r.Yaw)
my = 5 _, r = run(3) my = 0
near(r.Pitch, 89, 0.01, "never over the top")
my = -5 _, r = run(5) my = 0
keys.W = true p = run(20) keys.W = nil
near(p[3], floor + 130, 1, "never under the ground")
hit.MouseScrollUp = true run(1 / 60) hit.MouseScrollUp = nil
assert(M.speed() > 22, "the wheel: faster")
keys.RightMouseButton = true local _, _, f = run(1.5) keys.RightMouseButton = nil
assert(f < 25, "the right button zooms: " .. f)
h.jump, h.car = "1", {90000, 0, 2000, 0}
p, r = run(1 / 60)
near(p[1], 90000 - 1400, 30, "over to another driver, behind them") near(r.Yaw, 0, 0.01, "looking their way")
-- flown fast into a hill: the ground under it seen from over the hill, as the game's trace does (nothing from inside it)
do
    local hill = function(x) return x > 200000 and (x - 200000) * 0.8 or 0 end
    local was = h.floor
    h.floor = function(x, _, z, over) local g = hill(x) if z + over >= g then return g end return nil end
    h.jump, h.car = "2", {150000, 0, 0, 0}
    run(1 / 60)
    my = 1 run(0.4) my = 0
    keys.W, keys.LeftShift = true, true
    for _ = 1, 300 do
        p = run(1 / 60)
        assert(p[3] >= hill(p[1]), "under the hill at " .. p[1])
    end
    keys.W, keys.LeftShift = nil, nil
    h.floor = was
end
-- past the last solid ground (a hill that is only a picture; something far under it): the last ground goes on
do
    local was = h.floor
    h.floor = function(x) if x < 300000 then return 1000 end if x < 400000 then return nil end return -90000 end
    h.jump, h.car = "3", {250000, 0, 1000, 0}
    run(1 / 60)
    keys.W, keys.LeftShift = true, true
    p = run(40)
    keys.W, keys.LeftShift = nil, nil
    assert(p[1] > 450000, "flew on: " .. p[1])
    near(p[3], 1000 + 130, 2, "not under the last ground")
    h.floor = was
end
-- the game's count silent (the pages left the mouse free): by its pointer, put back to the middle near an edge
do
    local px, py = 960, 540
    mx, my = 0, 0
    StaticFindObject = function() return {IsValid = function() return true end,
                                         GetMousePositionOnPlatform = function() return {X = px, Y = py} end} end
    pc.GetViewportSize = function(_, a, b) a.SizeX = 1920 b.SizeY = 1080 end
    pc.GetMousePosition = function(_, a, b) a.LocationX = px b.LocationY = py return true end
    pc.SetMouseLocation = function(_, x, y) px, py = x, y end
    local _, r0 = run(0.2)
    local turned, last = 0, r0.Yaw
    for _ = 1, 400 do                                    -- (12000 pixels: six screens)
        px = px + 30
        local _, r1 = run(1 / 60)
        turned = turned + (r1.Yaw - last) % 360 last = r1.Yaw
    end
    assert(turned > 800, "turns on and on: " .. turned)
    assert(px > 400 and px < 1500, "the pointer stays on the screen: " .. px)
end
M.stop(pc, me)
assert(input == true, "the car's keys back")
real("ok")
