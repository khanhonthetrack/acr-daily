-- appui.lua asks the game only about the buttons the mouse or the keys can be on (30 Dec 2026: DAILIES' 850 rows, each asked about
-- several times every third frame, took 4 ms of each frame). test_mod_buttons.py runs it. Prints "ok" or fails.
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

local asked = 0
local function button(name)
    local b = {id = name, on = false, focus = false}
    b.btn = {IsValid = function() return true end, HasKeyboardFocus = function() asked = asked + 1 return b.focus end,
             IsHovered = function() asked = asked + 1 return b.on end}
    return b
end
local function page_of(sheets, n)
    local P = {buttons = {}, groups = {{list = {}, at = {}}}}
    P.top = P.groups[1]
    local function add(name) local b = button(name) P.buttons[#P.buttons + 1] = b later.add(P, b) return b end
    for i = 1, 30 do add("own" .. i) end
    for k = 1, sheets do
        local kids = {}
        for i = 1, n do kids[i] = {t = "size", h = 36} end
        local sc = {offset = 0, over = false}
        function sc:IsValid() return true end
        function sc:IsHovered() asked = asked + 1 return self.over end
        function sc:GetScrollOffset() asked = asked + 1 return self.offset end
        P.g = later.group(P, sc, kids, 288)
        for i = 1, n do P.gi = P.g.h and i or nil add(k .. "." .. i) end
        P.g, P.gi = nil, nil
        sc.group = P.groups[#P.groups]
    end
    return P
end
local function has(l, id) for _, b in ipairs(l) do if b.id == id then return true end end return false end

-- 850 rows and the mouse on none of them: the page's own buttons only
local P = page_of(3, 280)
asked = 0
local near = later.near(P)
check(#near == 30, "its own: " .. #near)
check(asked < 10, "asked " .. asked)
-- the mouse over the second list, scrolled: its rows in sight, no others
local g = P.groups[3]
g.sc.over, g.sc.offset = true, 36 * 100
near = later.near(P)
check(has(near, "2.101") and has(near, "2.108") and not has(near, "2.90") and not has(near, "2.120") and not has(near, "1.101"), "in sight")
check(#near < 45, "a few: " .. #near)
-- half a row scrolled: the one half gone and the one half there are in it
g.sc.offset = 36 * 100 + 18
near = later.near(P)
check(has(near, "2.101") and has(near, "2.109"), "half rows")
g.sc.offset = 36 * 279
check(has(later.near(P), "2.280"), "the last row")
-- lit or with the focus: in it wherever the mouse is, until they are not
g.sc.over = false
P.lit = {P.buttons[31]}
P.f = P.buttons[400]
near = later.near(P)
check(has(near, P.buttons[31].id) and has(near, P.buttons[400].id) and #near == 32, "lit and focused")
-- rows not all as tall: each of them, while the mouse is over the list
local Q = {buttons = {}, groups = {{list = {}, at = {}}}}
Q.g = later.group(Q, {IsValid = function() return true end, IsHovered = function() return true end}, {{t = "size", h = 36}, {t = "col"}}, 288)
check(Q.g.h == nil, "not a sheet")
for i = 1, 20 do later.add(Q, button("c" .. i)) end
check(#later.near(Q) == 20, "all of a list of cards")
-- a game that can't say whether the mouse is over a list: as before, all of it
Q.groups[2].sc.IsHovered = function() error("no such function") end
check(#later.near(Q) == 20, "can't be told")

-- the focus: asked of the one that had it first, then its neighbours
P.f = nil
P.buttons[400].focus = true
check(later.focused(P) == P.buttons[400], "found")
asked = 0
check(later.focused(P) == P.buttons[400] and asked == 1, "one question: " .. asked)
P.buttons[400].focus, P.buttons[401].focus = false, true
asked = 0
check(later.focused(P) == P.buttons[401] and asked <= 3, "an arrow's step: " .. asked)
P.buttons[401].focus, P.buttons[3].focus = false, true
check(later.focused(P) == P.buttons[3], "far away")
P.buttons[3].focus = false
check(later.focused(P) == nil and P.f == nil, "none")

-- a page as the game gets it: every button in one group, a sheet's rows by their place, also those made later
local function sheet(n)
    local out = {}
    for i = 1, n do out[i] = {t = "size", h = 36, c = {t = "btn", fid = "s:" .. i, c = {t = "txt", s = "r" .. i, sz = 17}}} end
    return out
end
local R = app._make_page({page = {t = "col", c = {{t = "btn", id = "tab", s = "TAB"},
    {t = "scroll", id = "main", c = {{t = "btn", id = "go", s = "GO"}, {t = "size", h = 288, c = {t = "scroll", id = "s", c = sheet(200)}}, {t = "btn", id = "end", s = "END"}}}}}}, nil)
local tries = 0
while R.later and tries < 1000 do later.go(R) tries = tries + 1 end
local total = 0
for _, x in ipairs(R.groups) do total = total + #x.list end
check(total == #R.buttons and total == 203, "each in one group: " .. total .. " of " .. #R.buttons)
check(#R.groups[1].list == 1 and #R.groups[2].list == 2 and #R.groups[3].list == 200, "whose they are")
check(R.groups[3].h == 36 and R.groups[3].room == 288 and R.groups[3].at[150].fid == "s:150", "by their place")
say("ok")
