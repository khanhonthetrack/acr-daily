-- appui.lua makes the part of a long list under the screen over the next frames (issue #232); in the end the page is the one it would
-- have been made in one go. Widgets stand-ins that remember what is in them (test_mod_longlist.py runs it). Prints "ok" or fails.
local here = arg[1]
package.path = here .. "/?.lua;" .. package.path
local function check(c, msg) if not c then error(msg, 2) end end
local any = {}
setmetatable(any, {__index = function(_, k) if type(k) == "number" then return nil end return any end,
                   __newindex = function() end, __call = function() return any end})
RegisterHook, RegisterKeyBind = function() end, function() end
StaticFindObject = function() return nil end
FindAllOf, FindFirstOf = StaticFindObject, StaticFindObject
FText, FName = function(s) return s end, function() return any end
Key = setmetatable({}, {__index = function(_, k) return k end})
package.preload["UEHelpers"] = function()
    return {GetWorld = function() return any end, GetGameInstance = function() return {IsValid = function() return true end} end,
            GetPlayerController = function() return any end}
end
-- a widget: its kind, what is in it, whether it can't be focused; every other call does nothing
local function widget(kind)
    local w = {kind = kind, kids = {}, focusable = true}
    local function add(self, c) self.kids[#self.kids + 1] = c c.parent = self return any end
    local own = {AddChild = add, SetContent = add, AddChildToCanvas = add, AddChildToVerticalBox = add, AddChildToHorizontalBox = add,
                 AddChildToOverlay = add, IsValid = function() return true end, SetIsFocusable = function(self, v) self.focusable = v end}
    return setmetatable(w, {__index = function(_, k) if k == "parent" then return nil end return own[k] or any end})
end
package.preload["hudkit"] = function()
    local K = {new = function(kind) return widget(kind) end, vbox = function() return widget("col") end, hbox = function() return widget("row") end,
               panel = function() return widget("box") end, text = function(_, o) local w = widget("txt") w.words = o.text return w end,
               image = function() return {box = widget("img")} end, picture = function() return true end,
               size = function(_, c) local w = widget("size") if c then w:SetContent(c) end return w end}
    return setmetatable(K, {__index = function() return any end})
end
for _, n in ipairs({"drive", "world"}) do package.preload[n] = function() return {} end end
package.preload["appfile"] = function() return {open = function() return {head = function() end, all = function() end} end} end
local clock = 100.0
os.clock = function() clock = clock + 0.0005 return clock end
local say = print
print = function() end
local real = dofile                                      -- (hudkit.lua is loaded by its path)
dofile = function(p) if p:find("hudkit.lua", 1, true) then return require("hudkit") end return real(p) end
local app = dofile(here .. "/appui.lua")
local later = app._later

local function rows(n, name)
    local out = {}
    for i = 1, n do
        out[i] = {t = "btn", id = name .. i, h = 36, c = {t = "row", c = {{t = "txt", s = name .. i, sz = 17}, {t = "box", bg = "111111", c = {t = "sp", w = i}}}}}
    end
    return out
end
local function data(dialog)
    return {page = {t = "col", c = {
        {t = "btn", id = "tab", s = "TAB"},
        {t = "row", c = {{t = "size", h = 400, c = {t = "scroll", id = "left", c = rows(200, "a")}},
                         {t = "scroll", id = "right", c = rows(100, "b")}, {t = "scroll", id = "short", c = rows(9, "s")},
                         {t = "scroll", id = "chat", bottom = true, c = rows(80, "c")}}},
        {t = "edit", id = "code", s = ""}, {t = "btn", id = "last", s = "LAST"}}},
        dialog = dialog and {t = "btn", id = "yes", s = "YES"} or nil}
end
local function ids(l) local o = {} for i, x in ipairs(l) do o[i] = tostring(x.id or x.s or x.t) end return table.concat(o, "|") end
local function count(w) local n = 1 for _, c in ipairs(w.kids) do n = n + count(c) end return n end
local function whole(d, offsets)
    local r = later.ROWS
    later.ROWS = 1e9
    local P = app._make_page(d, offsets)
    later.ROWS = r
    check(P.later == nil, "in one go: nothing left for later")
    return P
end

for _, dialog in ipairs({false, true}) do
    local d = data(dialog)
    local one, P = whole(d), app._make_page(d, {})
    check(P.later and #P.later == 2, "two long lists wait: " .. tostring(P.later and #P.later))
    local seen = #P.scrolls.left.kids
    check(seen >= 400 / 36 and seen < 40, "what shows in its 400 is there at once: " .. seen)
    check(#P.scrolls.right.kids >= 1080 / 36 and #P.scrolls.right.kids < 60, "and a screen of the other: " .. #P.scrolls.right.kids)
    check(#P.scrolls.short.kids == 9 and #P.scrolls.chat.kids == 80, "short ones, and a chat at its bottom, whole")
    local frames, before = 0, 0
    while P.later do
        before = count(P.canvas)
        later.go(P)
        frames = frames + 1
        check(count(P.canvas) > before or not P.later, "each one made is on the page within its frame")
        check(frames < 2000, "it ends")
    end
    check(frames > 5, "over several frames: " .. frames)
    check(count(P.canvas) == count(one.canvas), "the same page in the end")
    for _, k in ipairs({"texts", "buttons", "edits"}) do check(ids(P[k]) == ids(one[k]), k .. " in the same order") end
    check(#P.lives == #one.lives, "as many parts to set in place")
    for i, x in ipairs(one.lives) do check(P.lives[i].n == x.n and P.lives[i].t == x.t, "part " .. i) end
    check(P.edits[1].after == one.edits[1].after, "the button after a box")
    for i, c in ipairs(P.scrolls.left.kids) do check(c.kids[1] ~= nil and c.parent == P.scrolls.left, "row " .. i) end
    for i, b in ipairs(P.buttons) do check(b.btn.focusable == one.buttons[i].btn.focusable, "a question's page out of reach: " .. b.id) end
end
-- scrolled down as it is made again: what is on the screen then is there at once
local P = app._make_page(data(), {left = 3000})
check(#P.scrolls.left.kids > 3400 / 36, "down to where it was, and a screen more: " .. #P.scrolls.left.kids)
later.go(P, true)
check(P.later == nil and #P.scrolls.left.kids == 200, "all of it when asked for")
say("ok")
