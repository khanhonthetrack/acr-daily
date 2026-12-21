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
M._native(false)                                         -- (not this PC's own keyboard)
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
-- a key let go that the game never heard of (the keyboard on a page's button then): Windows says so, it drifts to a stop
do
    h.jump, h.car = "4", {0, 0, 500000, 0}
    run(1 / 60)
    local held = {[0x45] = 1}
    local N = function(op, vk) assert(op == "key") return held[vk] or 0 end
    M._native(N)
    keys.E = true
    local z0 = run(1 / 60)[3]
    local z1 = run(1)[3]
    assert(z1 > z0 + 1000, "E held: up " .. z1 - z0)
    held[0x45] = nil                                     -- (keys.E stays: the game still thinks it is down)
    local z2 = run(3)[3]
    near(run(2)[3], z2, 1, "let go: no longer going up")
    held[0x45] = 1
    assert(run(1)[3] > z2 + 1000, "pressed again: up again")
    M._native(function() return nil end)                 -- (an older DLL: the game's word)
    z2 = run(1 / 60)[3]
    assert(run(1)[3] > z2 + 1000, "an older DLL: as before")
    keys.E = nil
    M._native(false)
end
-- a name over its car on the screen, from the side, from above, from below, whichever way it looks
do
    local function seen(cam, x, y, z)                    -- (hud.lua's project, without roll: right, up, as a share of depth)
        local P, Y = math.rad(cam.P), math.rad(cam.Yw)
        local sp, cp, sy, cy = math.sin(P), math.cos(P), math.sin(Y), math.cos(Y)
        x, y, z = x - cam.X, y - cam.Y, z - cam.Z
        local d = x * cp * cy + y * cp * sy + z * sp
        return (-x * sy + y * cy) / d, (-x * sp * cy - y * sp * sy + z * cp) / d
    end
    local ox, oy, oz = M.over({P = 0, Yw = 30}, {5, 6, 7})
    near(ox, 5, 0.01, "level: x") near(oy, 6, 0.01, "level: y") near(oz, 177, 0.01, "level: 170 over its root")
    for _, P in ipairs({-89, -60, -30, 0, 25}) do
        for Yw = 0, 315, 45 do
            for _, off in ipairs({-12, 0, 12}) do        -- (the car in the middle of the picture, left / right of it, low / high)
                local cam = {X = 0, Y = 0, Z = 0, P = P, Yw = Yw}
                local a, b = math.rad(P + off), math.rad(Yw + off)
                local car = {2000 * math.cos(a) * math.cos(b), 2000 * math.cos(a) * math.sin(b), 2000 * math.sin(a) - 70}
                local cx, cy = seen(cam, car[1], car[2], car[3] + 70)
                local nx, ny = seen(cam, M.over(cam, car))
                near(nx, cx, 0.001, "over its middle at " .. P .. " / " .. Yw)
                assert(ny - cy > 0.04, "above it at " .. P .. " / " .. Yw .. ": " .. ny - cy)
            end
        end
    end
end
-- the mouse's arrow: out of sight while flying, whatever the game does; back, and the mouse left alone, in a menu
do
    pc.bShowMouseCursor, pc.CurrentMouseCursor = true, 1
    run(0.1)
    assert(pc.bShowMouseCursor == false and pc.CurrentMouseCursor == 0, "hidden while flying")
    ACRDAILY_MOUSE_BUSY = true
    local _, r0 = run(0.1)
    assert(pc.bShowMouseCursor == true and pc.CurrentMouseCursor == 1, "shown in a menu")
    mx = 5
    local _, r1 = run(0.5)
    mx = 0
    near(r1.Yaw, r0.Yaw, 0.001, "the mouse in a menu turns nothing")
    ACRDAILY_MOUSE_BUSY = nil
    pc.bShowMouseCursor = false                          -- (the game hid it itself, out of its menu)
    run(0.1)
    pc.bShowMouseCursor = true                           -- (... and its pause menu shows it: hidden till that is known)
    run(0.1)
    assert(pc.bShowMouseCursor == false, "hidden again")
end
M.stop(pc, me)
assert(input == true, "the car's keys back")
assert(pc.bShowMouseCursor == true and pc.CurrentMouseCursor == 1, "the arrow back as the game last wanted it")
real("ok")
