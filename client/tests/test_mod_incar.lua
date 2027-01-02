-- main.lua's W.steadied (the car the in-car shots of WATCH are drawn on), taken out of the file and driven on made-up roads
local src = io.open(arg[1], "rb"):read("a"):gsub("\r\n", "\n")
local a = src:find("\nfunction W.steadied", 1, true)
local b = select(2, src:find("\nend\n", a, true))
W = {}
angle = function(d) return (d + 180) % 360 - 180 end
assert(load(src:sub(a, b)))()
local STEPS = {0.017, 0.016, 0.018, 0.016, 0.024, 0.010, 0.017, 0.016}     -- (a game's uneven frames)

-- a drive: speed(t) in cm/s along X for so many seconds -> the worst step off the car's own, the furthest off it
local function drive(speed, seconds, ic, id, x)
    local t, off, far, n = 0, 0, 0, 0
    x = x or 0
    while t < seconds do
        n = n + 1
        local dt = STEPS[n % #STEPS + 1]
        t = t + dt
        local v = speed(t)
        x = x + v * dt
        local was = ic and ic.car == id and ic.p[1]
        ic = W.steadied(ic, id, {x, 0, 0, 0, 90, 0}, {v, 0, 0, 0, 0, 0}, dt)
        if was then off = math.max(off, math.abs(ic.p[1] - was - v * dt)) end
        far = math.max(far, math.abs(x - ic.p[1]))
    end
    return off, far, ic, x
end

for _, kmh in ipairs({50, 95, 130, 200}) do                -- (over 95 it snapped 4 m, several times a second)
    local off, far = drive(function() return kmh / 0.036 end, 8, nil, "a")
    assert(off < 1 and far < 1, kmh .. " km/h: off by " .. off .. " cm a frame, " .. far .. " cm away")
end
-- away from the line, then hard on the brakes: near the car, and no snap
local off, far = drive(function(t) return t < 6 and 800 * t or math.max(0, 4800 - 1200 * (t - 6)) end, 10, nil, "a")
assert(off < 20 and far < 300, "speeding up and braking: " .. off .. " " .. far)
-- another driver, at speed: on their car at once, and smooth from there
local _, _, ic, x = drive(function() return 4000 end, 2, nil, "a")
off, far, ic, x = drive(function() return 5000 end, 4, ic, "b", 90000)
assert(off < 1 and far < 1, "another driver: " .. off .. " " .. far)
-- put back on the road 60 m off, and a freeze of the game (the car 30 m on, the step of time cut at 0.1 s): there at once
ic = W.steadied(ic, "b", {x + 6000, 0, 0, 0, 90, 0}, {0, 0, 0, 0, 0, 0}, 0.017)
assert(ic.p[1] == x + 6000 and ic.v[1] == 0, "a reset")
ic = W.steadied(ic, "b", {x + 9000, 0, 0, 0, 90, 0}, {4000, 0, 0, 0, 0, 0}, 0.1)
assert(ic.p[1] == x + 9000 and ic.v[1] == 4000, "a freeze")
off = drive(function() return 4000 end, 3, ic, "b", x + 9000)
assert(off < 1, "after a freeze: " .. off)
-- a reset the path draws as one quick slide (60 m in 0.1 s): with the car again right after
local y = x + 9000
for _ = 1, 6 do y = y + 1000 ic = W.steadied(ic, "b", {y, 0, 0, 0, 90, 0}, {60000, 0, 0, 0, 0, 0}, 0.0167) end
for _ = 1, 30 do ic = W.steadied(ic, "b", {y, 0, 0, 0, 90, 0}, {0, 0, 0, 0, 0, 0}, 0.0167) end
assert(math.abs(ic.p[1] - y) < 400, "after a slide: " .. ic.p[1] - y)
ic = W.steadied(nil, "c", {1, 2, 3, 4, 5, 6}, nil, 0.017)
assert(ic.v[1] == 0 and ic.p[6] == 6, "no speed known")
print("ok")
