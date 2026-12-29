-- main.lua's COCKPIT, taken out of the file and run on a made-up car's cameras: one step of the camera a frame (#144)
local src = io.open(arg[1], "rb"):read("a"):gsub("\r\n", "\n")
local a, b = src:find("\nCOCKPIT = {look", 1, true), src:find("\nlocal function codriver_off", 1, true)
log, watching = function() end, false
FindFirstOf = function() return nil end
local hooks = 0
RegisterHook = function() hooks = hooks + 1 end
local names, at, steps = {"Bumper", "Bonnet", "Helmet", "FirstPerson", "Gauge"}, 1, 0
local cm = {IsValid = function() return true end}
function cm:GetCurrentCamera() return {IsValid = function() return true end, GetFullName = function() return names[at] end} end
function cm:CycleCamera() at, steps = at % #names + 1, steps + 1 end
assert(load(src:sub(a, b)))()
local pc = {PlayerCameraManager = cm}
COCKPIT.tick(pc, 1.0)
assert(hooks == 0 and steps == 0, "left alone where no camera is asked for")
ACRDAILY_COCKPIT_ONLY = true
local t = 2.0
for i = 1, 3 do
    COCKPIT.tick(pc, t)
    assert(steps == i, "one step a frame: " .. steps .. " after " .. i)
    t = t + 0.016
end
for _ = 1, 60 do COCKPIT.tick(pc, t) t = t + 0.016 end
assert(names[at] == "FirstPerson" and steps == 3 and cockpit_now[1] == 1 and hooks == 1, "stopped at the cockpit")
names, at, steps = {"Bumper", "Bonnet"}, 1, 0            -- (no allowed one: never more than a step a frame, and rests)
for _ = 1, 60 do local was = steps COCKPIT.tick(pc, t) assert(steps - was <= 1) t = t + 0.016 end
assert(steps >= 8 and steps < 50, "rests between: " .. steps)
print("ok")
