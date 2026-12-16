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
M.stop(pc, me)
assert(input == true, "the car's keys back")
real("ok")
