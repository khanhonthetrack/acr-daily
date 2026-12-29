-- appui.lua reads a new page of the app's a little each frame (issue #131: DAILIES held the game up for 45 ms at each
-- change), at once after a click; what it reads is the same either way. Run outside the game, its widgets stand-ins
-- (test_mod_pages.py runs it). arg[1]: the mod's Scripts. Prints "ok" or fails.
local here = arg[1]
package.path = here .. "/?.lua;" .. package.path
local function check(c, msg) if not c then error(msg, 2) end end

local any = {}
setmetatable(any, {__index = function(_, k) if type(k) == "number" then return nil end return any end,
                   __newindex = function() end, __call = function() return any end})
RegisterHook, RegisterKeyBind = function() end, function() end
StaticFindObject = function() return nil end
FindAllOf, FindFirstOf = StaticFindObject, StaticFindObject
FText, FName = function() return any end, function() return any end
Key = setmetatable({}, {__index = function(_, k) return k end})
package.preload["UEHelpers"] = function()
    return {GetWorld = function()
        return {IsValid = function() return true end, GetAddress = function() return 1 end,
                GetFullName = function() return "World /Game/Levels/MainMenuWales" end}
    end, GetGameInstance = function() return nil end, GetPlayerController = function() return any end}
end
package.preload["hudkit"] = function() return setmetatable({}, {__index = function() return any end}) end
for _, n in ipairs({"drive", "world"}) do package.preload[n] = function() return {} end end
local file
package.preload["appfile"] = function()
    return {open = function()
        return {head = function() local f = file file = nil return f and f:sub(1, 128), f end,
                all = function(self) return self.whole end}
    end}
end
local opened = {}
do
    local make = package.preload["appfile"]()
    package.preload["appfile"] = function()
        return {open = function(...)
            local h = make.open(...)
            local head = h.head
            h.head = function(self) local a, whole = head() if whole then self.whole = whole end return a end
            opened[#opened + 1] = h
            return h
        end}
    end
end
local clock = 100.0                                      -- (each look at the clock takes half a millisecond)
os.clock = function() clock = clock + 0.0005 return clock end
local notes = {}
SLOW = {note = function(what) notes[#notes + 1] = what end}
local say = print
print = function(s) if s:find("rror") or s:find("not read") then say(s) end end

local app = dofile(here .. "/appui.lua")

-- what it reads
local d = app.json_decode([[{"a":"x\"y\\z\u00e9","b":[1,-2.5,3e2,true,false],"c":{},"e":[],"n":null,"s":""}]])
check(d.a == 'x"y\\zé' and d.b[2] == -2.5 and d.b[3] == 300 and d.b[4] == true and d.b[5] == false, "values")
check(next(d.c) == nil and #d.e == 0 and d.n == nil and d.s == "", "the empty ones")

local function page(name, bg, more)
    local rows = {}
    for i = 1, 400 do
        rows[#rows + 1] = string.format('{"t":"row","c":[{"t":"txt","s":"%s","fg":"FFFFFF","sz":17},{"t":"box","bg":"%s","c":{"t":"sp","w":%d}}]}',
                                        i == 200 and name or "Driver " .. i, bg, i)
    end
    return '{"page":{"t":"col","c":[' .. table.concat(rows, ",") .. (more or "") .. ']},"dialog":null}'
end
local A, B = page("Anna", "111111"), page("Bert", "222222")
local C = page("Bert", "222222", ',{"t":"txt","s":"one more"}')
local _, a = app._prepare(A)
local _, b = app._prepare(B)
local _, c = app._prepare(C)
local function same(x, y) return table.concat(x.shape) == table.concat(y.shape) end
check(same(a, b), "other words and colours: the same page, set in place")
check(not same(b, c), "a row more: another page")
check(#a.words == 400 and a.words[200] == "Anna" and b.words[200] == "Bert" and #c.words == 401, "its words")
check(#a.lives == 1200, "its parts set in place")

-- a little each frame
local function read_in_parts(json)
    local co, parts = coroutine.create(function() return app._prepare(json) end), 0
    while true do
        app._share.stop = os.clock() + 0.004
        local ok, _, ready = coroutine.resume(co)
        app._share.stop = nil
        check(ok, "no error in it")
        parts = parts + 1
        if coroutine.status(co) == "dead" then return ready, parts end
    end
end
local r, parts = read_in_parts(B)
check(parts > 3, "in parts")
check(same(r, b) and table.concat(r.words, "|") == table.concat(b.words, "|") and #r.lives == #b.lives, "and it's the same page")

-- the mod itself: frames of it, a new page from the app
local t, seq = 1000.0, 0
local function frames_of_reading(json)
    seq, notes = seq + 1, {}
    file = string.format("ACRAPP 1 %d rev%d\n%s\nend %d\n", seq, seq, json, seq)
    for _ = 1, 400 do
        t = t + 0.016
        pcall(app.tick, t)
    end
    local n = 0
    for _, w in ipairs(notes) do if w:find("pages decoded", 1, true) then n = n + 1 end end
    return n
end
clock = clock + 100
check(frames_of_reading(A) > 3, "nobody asked for it: over several frames")
app._share.told = os.clock()
check(frames_of_reading(B) == 1, "after a click: at once")
clock = clock + 100
check(frames_of_reading("{\"page\":") <= 1, "one that can't be read: left")
check(frames_of_reading(C) > 3, "and the next one is read")
say("ok")
