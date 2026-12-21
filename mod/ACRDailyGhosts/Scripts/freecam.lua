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
-- Really held on the keyboard? The game only knows what its own view was told: a key let go while the keyboard was on
-- one of the pages' buttons (clicked, or put there by them) never came up for it, and the camera flew on for ever (the
-- user, 17 Dec 2026: "it will get stuck going up"). So Windows is asked too (acrnative.dll "key": 1 / 0, 0 with another
-- window in front; nil from an older DLL: the game's word alone)
local VK = {W = 0x57, A = 0x41, S = 0x53, D = 0x44, E = 0x45, Q = 0x51, C = 0x43, SpaceBar = 0x20, LeftShift = 0xA0,
            LeftControl = 0xA2, RightMouseButton = 0x02}
local N = nil
local function native()
    if N == nil then
        N = rawget(_G, "ACRDAILY_NATIVE") or false       -- (stopsave.lua's, loaded before)
        if not N then
            local dir = (debug.getinfo(1, "S").source or ""):match("^@(.*[\\/])")
            local ok, f = pcall(function() return dir and package.loadlib(dir .. "acrnative.dll", "acr_native") end)
            N = ok and f or false
        end
    end
    return N
end
local function let_go(n)
    local f = VK[n] and native()
    return f and f("key", VK[n]) == 0 or false
end
local function down(pc, n)
    local ok, v = pcall(function() return pc:IsInputKeyDown(key(n)) end)
    return ok and v == true and not let_go(n)
end
local function pressed(pc, n)
    local ok, v = pcall(function() return pc:WasInputKeyJustPressed(key(n)) end)
    return ok and v == true
end
local function num(out, name)                            -- (an out parameter, as this UE4SS hands it back)
    if type(out) ~= "table" then return tonumber(out) or 0 end
    return tonumber(out[name]) or tonumber(out[1]) or 0
end
-- how far the mouse went since the last frame. The game's own count (GetInputMouseDelta) says nothing while the pages
-- left the mouse free (tried 16 Dec 2026: 0 every frame): then where its pointer is, put back to the middle of the
-- screen when it nears an edge, so that it never stops there
local WLL, at, said_by = nil, nil, nil
local function by_pointer(pc)
    if not (WLL and WLL:IsValid()) then WLL = StaticFindObject("/Script/UMG.Default__WidgetLayoutLibrary") end
    local p = WLL:GetMousePositionOnPlatform()
    local x, y = tonumber(p.X) or 0, tonumber(p.Y) or 0
    local dx, dy = 0, 0
    if at then dx, dy = x - at[1], y - at[2] end
    at = {x, y}
    if not S.view then
        local w, h = {}, {}
        pc:GetViewportSize(w, h)
        S.view = {num(w, "SizeX"), num(h, "SizeY")}
    end
    local vw, vh = S.view[1], S.view[2]
    if vw > 100 and vh > 100 then
        local px, py = {}, {}
        if pc:GetMousePosition(px, py) then
            local mx, my = num(px, "LocationX"), num(py, "LocationY")
            if mx < vw * 0.25 or mx > vw * 0.75 or my < vh * 0.25 or my > vh * 0.75 then
                pc:SetMouseLocation(math.floor(vw / 2), math.floor(vh / 2))
                at = nil                                 -- (the jump back is no look)
            end
        end
    end
    return dx * 0.12, -dy * 0.12                         -- (a pixel: as much as a unit of the game's own count)
end
local function mouse(pc)
    local dx, dy = {}, {}
    local ok = pcall(function() pc:GetInputMouseDelta(dx, dy) end)
    local x, y = 0, 0
    if ok then x, y = num(dx, "DeltaX"), num(dy, "DeltaY") end
    if x ~= 0 or y ~= 0 then
        at = nil
        if said_by ~= "count" then said_by = "count" print("[ACRDailyGhosts] watch: free camera: the mouse by the game's count\n") end
        return x, y
    end
    local okp, a, b = pcall(by_pointer, pc)
    if not okp then
        if said_by ~= "none" then said_by = "none" print("[ACRDailyGhosts] watch: free camera: no mouse: " .. tostring(a) .. "\n") end
        return 0, 0
    end
    if (a ~= 0 or b ~= 0) and said_by ~= "pointer" then
        said_by = "pointer"
        print("[ACRDailyGhosts] watch: free camera: the mouse by its pointer\n")
    end
    return a, b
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

-- The mouse's arrow out of sight while it flies (the user, 17 Dec 2026), looked at every frame: the game's menus may show
-- it again. What the game last wanted is kept and given back: in a menu, and when the free camera goes off.
local arrow = nil                                        -- {show, kind}: the game's own, while ours is hidden
local function hide_arrow(pc)
    pcall(function()
        local show, kind = pc.bShowMouseCursor, pc.CurrentMouseCursor
        if not arrow then arrow = {show = show, kind = kind} end
        if show then arrow.show = true pc.bShowMouseCursor = false end
        if kind ~= 0 then arrow.kind = kind pc.CurrentMouseCursor = 0 end      -- (EMouseCursor: 0 none, 1 the arrow)
    end)
end
local function show_arrow(pc)
    local a = arrow
    arrow = nil
    if not (a and pc and pc:IsValid()) then return end   -- (another level: its own controller, never hidden)
    pcall(function()
        pc.bShowMouseCursor = a.show
        pc.CurrentMouseCursor = a.kind == 0 and 1 or a.kind
    end)
end

-- your own car, parked at the start: W A S D are its keys too
local function car_input(pc, me, on)
    if not (pc and me and pc:IsValid() and me:IsValid()) then return end
    pcall(function() if on then me:EnableInput(pc) else me:DisableInput(pc) end end)
end

function M.stop(pc, me)
    if not M.on then return end
    M.on = false
    show_arrow(pc)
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
        at, said_by = nil, nil
        print(string.format("[ACRDailyGhosts] watch: free camera on at %.0f %.0f %.0f m\n", S.x / 100, S.y / 100, S.z / 100))
    end
    if h.jump ~= S.jump then                             -- (LEFT / RIGHT: over to another driver, behind and above them)
        S.jump = h.jump
        if h.car then
            local c = h.car
            local yr = math.rad(c[4] or 0)
            S.x, S.y, S.z = c[1] - math.cos(yr) * 1400, c[2] - math.sin(yr) * 1400, c[3] + 600
            S.yaw, S.pitch, S.v, S.seen = c[4] or S.yaw, -18, {0, 0, 0}, nil
            S.floor = nil
        end
    end
    -- looking
    -- (a menu, a page or a box to type in up, appui.lua: the mouse is theirs, its arrow shown and left where it is)
    local mx, my = 0, 0
    if rawget(_G, "ACRDAILY_MOUSE_BUSY") then
        show_arrow(pc)
        at = nil
    else
        hide_arrow(pc)
        mx, my = mouse(pc)
    end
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
    -- (looked for from over where it can have got since the last look: 3 m over the camera alone, flown fast into a hill it
    -- was inside it before the next look, and stayed there: tried on Zeli, 16 Dec 2026)
    local moved = S.seen and math.sqrt((S.x - S.seen[1]) ^ 2 + (S.y - S.seen[2]) ^ 2 + (S.z - S.seen[3]) ^ 2) or 0
    if h.frame % 3 == 0 or moved > 150 then
        -- (away from the road the hills are a picture, nothing a trace hits: none found, or far under the last, the last one
        -- goes on: never lower than the ground it came from)
        local g = h.floor(S.x, S.y, S.z, 300 + moved * 1.5)
        local none = g == nil or (S.floor and g < S.floor - 4000 - moved)
        if not none then S.floor = g end
        S.seen = {S.x, S.y, S.z}
    end
    if S.floor and S.z < S.floor + FLOOR then
        S.z = S.floor + FLOOR
        if S.v[3] < 0 then S.v[3] = 0 end
    end
    local zoom = down(pc, "RightMouseButton") or down(pc, "Gamepad_RightShoulder")
    S.fov = S.fov + ((zoom and ZOOM or FOV) - S.fov) * math.min(1, dt * 8)
    return {S.x, S.y, S.z}, {Pitch = S.pitch, Yaw = S.yaw, Roll = 0.0}, S.fov
end

-- Where a car's name goes, seen by this camera: over the car on the screen, whichever way it looks. A point over its
-- roof in the world is beside or under the car on the screen once the camera looks down on it (the user, 17 Dec 2026: "the
-- username will no longer stay above the car"): so from the car's middle up the screen, past as much of the car as is seen
-- that way (its height from the side, its length from above). Level: 170 cm over its root, as every other camera's.
-- cam {P, Yw (degrees)}, p {x, y, z (its root)} -> x, y, z
function M.over(cam, p)
    local P, Yw = math.rad(cam.P), math.rad(cam.Yw)
    local s, c = math.sin(P), math.cos(P)
    local r = 200 * math.abs(s) + 72 * math.abs(c) + 28
    return p[1] - s * math.cos(Yw) * r, p[2] - s * math.sin(Yw) * r, p[3] + 70 + c * r
end

function M.speed() return S and S.speed or SPEED.start end
-- (for the tests)
M._state = function() return S end
M._native = function(f) N = f end
M._forget = function() S = nil M.on = false end

return M
