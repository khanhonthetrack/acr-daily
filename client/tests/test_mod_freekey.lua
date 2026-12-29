-- A key pressed while none of our displays is on screen goes on to the interview (F9) and the ghost cars' key: hud.lua
-- kept it, heard by no one, until a display came up (29 Dec 2026). The whole hud.lua is run outside the game, every
-- widget a stand-in (test_mod_freekey.py runs it). Prints "ok" or fails.
local here = arg[1]
package.path = here .. "/?.lua;" .. package.path
local function check(c, msg) if not c then error(msg, 2) end end

local any = {}                                           -- (a widget: any call on it, or field of it, is one too)
local kit = {}
setmetatable(any, {__index = function(_, k)
    if k == "IsPressed" or k == "HasKeyboardFocus" then return function() return false end end
    if type(k) == "number" then return nil end
    return any
end, __newindex = function() end, __call = function() return any end})
for _, n in ipairs({"__add", "__sub", "__mul", "__div", "__unm"}) do getmetatable(any)[n] = function() return 1.0 end end
for _, n in ipairs({"__lt", "__le"}) do getmetatable(any)[n] = function() return false end end
getmetatable(any).__concat = function() return "" end
setmetatable(kit, {__index = function() return any end})
kit.root = function() return setmetatable({}, {__index = any}) end   -- (it keeps the parts hud.lua puts in it)

RegisterHook = function() end
StaticFindObject = function() return nil end
FindAllOf = function() return nil end
FindFirstOf = function() return nil end
FText = function() return any end
FName = FText
local binds = {}
Key = setmetatable({}, {__index = function(_, k) return k end})
RegisterKeyBind = function(k, f) binds[k] = f end
package.preload["UEHelpers"] = function() return any end
package.preload["hudkit"] = function() return kit end
local text
package.preload["appfile"] = function()
    return {open = function() return {text = function() local s = text text = nil return s end} end}
end

local say = print
print = function() end                                 -- (hud.lua says so as it makes its displays)
local hud = dofile(here .. "/hud.lua")
local t, seq = 100.0, 0
local function frames(n, lines)
    for _ = 1, n do
        t, seq = t + 0.016, seq + 1
        text = string.format("ACRHUD 2 %d %.3f\n%d hud on 1\n%send %d\n", seq, t, seq,
                             (lines or ""):gsub("SEQ", tostring(seq)), seq)
        hud.tick(t)
    end
end

frames(60)                                               -- (the displays made, nothing in them)
binds.F9()
frames(1)
local fk = rawget(_G, "ACRDAILY_FREEKEY")
check(fk and fk.k == "F9", "nothing of ours on screen: the key goes on in that frame")
check(rawget(_G, "ACRDAILY_KEY") == nil, "and it isn't kept for later")

_G.ACRDAILY_FREEKEY = nil
frames(30)
check(rawget(_G, "ACRDAILY_FREEKEY") == nil, "once for a press")
say("ok")
