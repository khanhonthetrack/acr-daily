-- WATCH's free camera (the user, 16 Dec 2026: "fly around like drone and watch people driving, seeing usernames ... In
-- the freecam you wouldnt necessarily follow any particular driver"): the mouse looks, W A S D fly the way you look,
-- E / Q up and down, the mouse wheel how fast, Shift faster, Ctrl slower, the right mouse button zooms. A pad's sticks
-- and triggers too. Every car stays where it is; the app puts the nearest ones to this camera into the game and names
-- them all (ghostui.py), the nearest driver's engine is the one heard.
-- In a file of its own: main.lua's main chunk is at Lua's 200 locals. main.lua (watch_tick) calls tick every frame.
local M = {on = false}

local SPEED = {min = 3, max = 160, start = 22}          -- (m/s; the wheel: 25 % a notch)
local LOOK = 0.9                                         -- (degrees a unit of mouse)
local FOV, ZOOM = 75, 20
local FLOOR = 130                                        -- (cm over the ground, at least)

local S = nil                                            -- {x, y, z, yaw, pitch, v = {}, speed, fov, jump, car}
local names = {}
local function key(n)
    local k = names[n]
    if not k then k = {KeyName = FName(n)} names[n] = k end
    return k
end
local function down(pc, n)
    local ok, v = pcall(function() return pc:IsInputKeyDown(key(n)) end)
    return ok and v == true
end
local function pressed(pc, n)
    local ok, v = pcall(function() return pc:WasInputKeyJustPressed(key(n)) end)
    return ok and v == true
end
local function num(out, name)                            -- (an out parameter, as this UE4SS hands it back)
    if type(out) ~= "table" then return tonumber(out) or 0 end
    return tonumber(out[name]) or tonumber(out[1]) or 0
end
local function mouse(pc)
    local dx, dy = {}, {}
    local ok, a, b = pcall(function() return pc:GetInputMouseDelta(dx, dy) end)
    if not ok then return 0, 0 end
    local x, y = num(dx, "DeltaX"), num(dy, "DeltaY")
    if x == 0 and y == 0 and type(a) == "number" then x, y = a, tonumber(b) or 0 end
    return x, y
end
local function stick(pc, which)                          -- (0 left, 1 right: EControllerAnalogStick)
    local sx, sy = {}, {}
    local ok = pcall(function() pc:GetInputAnalogStickState(which, sx, sy) end)
    if not ok then return 0, 0 end
    local x, y = num(sx, "StickX"), num(sy, "StickY")
    if math.abs(x) < 0.15 then x = 0 end
    if math.abs(y) < 0.15 then y = 0 end
    return x, y
end
local function axis(pc, n)
    local ok, v = pcall(function() return pc:GetInputAnalogKeyState(key(n)) end)
    return ok and tonumber(v) or 0
end

-- your own car, parked at the start: W A S D are its keys too
local function car_input(pc, me, on)
    if not (pc and me and pc:IsValid() and me:IsValid()) then return end
    pcall(function() if on then me:EnableInput(pc) else me:DisableInput(pc) end end)
end

function M.stop(pc, me)
    if not M.on then return end
    M.on = false
    car_input(pc, me, true)
    print("[ACRDailyGhosts] watch: free camera off\n")
end

-- h: {from = {x, y, z} and look = {Pitch, Yaw} (the camera now, or nil), home = {x, y, z} (where to begin without one),
--     floor = function(x, y, z) -> the ground's height under it or nil, frame, jump = "<n>", car = {x, y, z, yaw} or nil}
-- -> {x, y, z}, {Pitch, Yaw, Roll}, field of view
function M.tick(pc, me, t, dt, h)
    if not M.on or not S then
        local f = h.from or h.home
        S = {x = f[1], y = f[2], z = f[3], yaw = h.look and h.look.Yaw or 0, pitch = h.look and h.look.Pitch or -15,
             v = {0, 0, 0}, speed = S and S.speed or SPEED.start, fov = FOV, jump = h.jump, t = t}
        S.pitch = math.max(-60, math.min(40, S.pitch))
        M.on = true
        car_input(pc, me, false)
        print(string.format("[ACRDailyGhosts] watch: free camera on at %.0f %.0f %.0f m\n", S.x / 100, S.y / 100, S.z / 100))
    end
    if h.jump ~= S.jump then                             -- (LEFT / RIGHT: over to another driver, behind and above them)
        S.jump = h.jump
        if h.car then
            local c = h.car
            local yr = math.rad(c[4] or 0)
            S.x, S.y, S.z = c[1] - math.cos(yr) * 1400, c[2] - math.sin(yr) * 1400, c[3] + 600
            S.yaw, S.pitch, S.v = c[4] or S.yaw, -18, {0, 0, 0}
        end
    end
    -- looking
    local mx, my = mouse(pc)
    local rx, ry = stick(pc, 1)
    local zoomed = S.fov / FOV                           -- (zoomed in: the same hand turns it less)
    S.yaw = (S.yaw + mx * LOOK * zoomed + rx * 110 * dt * zoomed) % 360
    S.pitch = math.max(-89, math.min(89, S.pitch + my * LOOK * zoomed + ry * 80 * dt * zoomed))
    -- how fast
    if pressed(pc, "MouseScrollUp") then S.speed = math.min(SPEED.max, S.speed * 1.25) S.said = t end
    if pressed(pc, "MouseScrollDown") then S.speed = math.max(SPEED.min, S.speed / 1.25) S.said = t end
    local k = S.speed * 100
    if down(pc, "LeftShift") or down(pc, "Gamepad_LeftShoulder") then k = k * 3.5 end
    if down(pc, "LeftControl") then k = k * 0.3 end
    -- flying: the way it looks (a drone with its camera straight on)
    local yr, pr = math.rad(S.yaw), math.rad(S.pitch)
    local fwd = {math.cos(yr) * math.cos(pr), math.sin(yr) * math.cos(pr), math.sin(pr)}
    local right = {-math.sin(yr), math.cos(yr), 0}
    local lx, ly = stick(pc, 0)
    local f = (down(pc, "W") and 1 or 0) - (down(pc, "S") and 1 or 0) + ly
    local s = (down(pc, "D") and 1 or 0) - (down(pc, "A") and 1 or 0) + lx
    local u = ((down(pc, "E") or down(pc, "SpaceBar")) and 1 or 0) - ((down(pc, "Q") or down(pc, "C")) and 1 or 0)
        + axis(pc, "Gamepad_RightTriggerAxis") - axis(pc, "Gamepad_LeftTriggerAxis")
    local want = {fwd[1] * f + right[1] * s, fwd[2] * f + right[2] * s, fwd[3] * f + u}
    local l = math.sqrt(want[1] ^ 2 + want[2] ^ 2 + want[3] ^ 2)
    if l > 1 then for i = 1, 3 do want[i] = want[i] / l end end
    local ease = math.min(1, dt * (l > 0.01 and 5 or 4))  -- (it gathers way and drifts to a stop, never a jerk)
    for i = 1, 3 do S.v[i] = S.v[i] + (want[i] * k - S.v[i]) * ease end
    S.x, S.y, S.z = S.x + S.v[1] * dt, S.y + S.v[2] * dt, S.z + S.v[3] * dt
    -- never under the ground
    if h.frame % 3 == 0 then S.floor = h.floor(S.x, S.y, S.z) end
    if S.floor and S.z < S.floor + FLOOR then
        S.z = S.floor + FLOOR
        if S.v[3] < 0 then S.v[3] = 0 end
    end
    local zoom = down(pc, "RightMouseButton") or down(pc, "Gamepad_RightShoulder")
    S.fov = S.fov + ((zoom and ZOOM or FOV) - S.fov) * math.min(1, dt * 8)
    return {S.x, S.y, S.z}, {Pitch = S.pitch, Yaw = S.yaw, Roll = 0.0}, S.fov
end

function M.speed() return S and S.speed or SPEED.start end
-- (for the tests)
M._state = function() return S end
M._forget = function() S = nil M.on = false end

return M
