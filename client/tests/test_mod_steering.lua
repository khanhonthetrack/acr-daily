-- main.lua's STEERING, taken out of the file and run on made-up controls: what the car is steered with. arg[1]: main.lua
local src = io.open(arg[1], "rb"):read("a"):gsub("\r\n", "\n")
local a = src:find("\nSTEERING = {", 1, true)
local b = src:find("\nlocal function tick()", a, true)
watching = false
FName = function(s) return s end
local function str(s) return {ToString = function() return s end} end
local function yes() return true end
local mapped, value, maps = {}, {}, 0
local pc = {PlayerInput = {IsValid = yes, EnhancedActionMappings = {ForEach = function(_, fn)
    maps = maps + 1
    for i, m in ipairs(mapped) do
        fn(i, {get = function() return {Action = {GetFName = function() return str(m[1]) end}, Key = {KeyName = str(m[2])}} end})
    end
end}}}
function pc:GetInputAnalogKeyState(k) return value[k.KeyName] or 0.0 end
assert(load(src:sub(a, b)))()
local t, car = 100.0, 1
local me = {GetAddress = function() return car end}
local function go(s, fn) for i = 1, s * 60 do t = t + 1 / 60 if fn then fn(i / 60) end STEERING.tick(me, pc, t) end return steer_now end
local W = "GenericUSBController_Axis1_046D_C29A"

assert(go(2) == nil, "no steering mapped: nothing said")
mapped = {{"IA_Gas", "W"}, {"IA_SteerInputOptions", "A"}, {"IA_Steer", "Gamepad_LeftX"}, {"IA_Steer", "A"}, {"IA_Steer", "D"}, {"IA_SteerWheel", W}}
value[W] = 0.11
assert(go(6) == "-", "a wheel off its centre, never moved: not known yet")
local held = function(k) return function(s) value[k] = (s % 1 < 0.3) and 1.0 or 0.0 end end
assert(go(5, function(s) value[W] = 0.3 * math.sin(s) end) == "w046DC29A", "the wheel")
assert(go(20) == "w046DC29A", "held still down a straight: the wheel")
assert(go(4, held("A")) == "k", "the keys, the wheel plugged in")
value.A = 0.0
assert(go(8) == "k", "nothing pressed for a while: still the keys")
-- the game's forces turn the wheel while the keys drive
assert(go(6, function(s) held("D")(s) value[W] = 0.2 * math.sin(s * 5) end) == "k")
value.D = 0.0
assert(go(10, function(s) value[W] = 0.11 + 0.015 * math.sin(s * 9) end) == "k", "a wheel that only trembles")
assert(go(3, function(s) value[W] = 0.4 * math.sin(s) end):sub(1, 1) == "w", "the wheel taken again")
assert(go(3, function(s) value.Gamepad_LeftX = math.sin(s) end) == "p", "a pad's stick")
value.Gamepad_LeftX = 0.08
assert(go(3, function(s) value[W] = 0.4 * math.sin(s) end):sub(1, 1) == "w", "its stick a little off the middle: not in use")
-- another car: anew; a pad the game has no name for, bound as a wheel, comes with its numbers
car, mapped = 2, {{"IA_SteerWheel", "GenericUSBController_Axis1_054C_0CE6"}}
assert(go(1) == "-")
assert(go(2, function(s) value.GenericUSBController_Axis1_054C_0CE6 = math.sin(s * 3) end) == "w054C0CE6")
maps = 0
go(60)
assert(maps <= 3, "the game's controls gone through seldom: " .. maps)
watching = true
assert(go(1) == nil, "watching somebody: nothing said")
print("ok")
