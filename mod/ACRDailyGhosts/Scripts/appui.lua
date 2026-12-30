-- ACR DAILY inside the game (0.2, private build): the app's pages drawn by the game (part of the ACR Daily mod:
-- main.lua runs M.tick every frame).
--
-- The app (client/acr_daily/ingameapp.py) stays the brain: the server, the save, the timing. It writes what its pages
-- show to %APPDATA%\ACR Daily\ingame-app.txt, as a tree of boxes, words, pictures and buttons; this draws that tree with
-- the game's own widgets (hudkit.lua) and tells the app what was clicked. In the game's main menu, MULTIPLAYER gets an
-- ACR DAILY tile (the game's own tile, WB_MainMenuListButton): clicking it puts the game's menu away and shows the
-- app's pages in its place; Esc (or BACK TO THE GAME) brings the game's menu back.
--
--   ACRAPP 1 <seq> <rev>          seq: each write (the app is alive while it changes); rev: what the pages say (only a
--   <json>                        new rev is read and drawn again)
--   end <seq>
--
--   json: {"tile": {"label", "img"}, "open": true|false (the app asks for its pages, e.g. after DRIVE),
--          "page": <node>, "dialog": <node> | null}
--   node: {"t": "col"|"row"|"stack"|"box"|"txt"|"img"|"btn"|"scroll"|"size"|"sp", ...}, its place in its parent:
--         "fill" (a share of what's left), "al"/"va" (l c r f / t c b f), "pad" [l, t, r, b]
--
-- Back to the app, %APPDATA%\ACR Daily\ingame-app-events.txt: "ACRAPP <session>.<n> <what> [<id>]" (what: open,
-- close, click).
local UEHelpers = require("UEHelpers")
-- DRIVE in the running game: drive.lua, loaded from this file's own folder (not require: UE4SS kept the first copy
-- loaded past a dev reload, 20 Nov 2026); hudkit.lua too (its game pictures: 21 Nov 2026)
local HERE = (debug.getinfo(1, "S").source or ""):match("^@(.*[/\\])")
local ok_kit, K = pcall(function() return HERE and dofile(HERE .. "hudkit.lua") or require("hudkit") end)
if not ok_kit or type(K) ~= "table" then K = require("hudkit") end
local ok_drive, drive = pcall(function() return HERE and dofile(HERE .. "drive.lua") or require("drive") end)
if not ok_drive or type(drive) ~= "table" then
    print("[ACRDailyApp] no drive.lua: " .. tostring(drive) .. "\n")
    drive = nil
end
-- the driver's own driving aids held as an event asks, and put back after (aids.lua)
local ok_aids, aids_mod = pcall(function() return HERE and dofile(HERE .. "aids.lua") or require("aids") end)
if not ok_aids or type(aids_mod) ~= "table" then
    print("[ACRDailyApp] no aids.lua: " .. tostring(aids_mod) .. "\n")
    aids_mod = nil
end
-- the school's FREE ROAM drawn in the world (world.lua: the game's rally props, marks for hud.lua)
local ok_world, world_mod = pcall(function() return HERE and dofile(HERE .. "world.lua") or require("world") end)
if not ok_world or type(world_mod) ~= "table" then
    print("[ACRDailyApp] no world.lua: " .. tostring(world_mod) .. "\n")
    world_mod = nil
end

local M = {}
local TAG = "[ACRDailyApp] "
local DIR = (os.getenv("APPDATA") or ".") .. "\\ACR Daily\\"
local FILE = DIR .. "ingame-app.txt"
local EVENTS = DIR .. "ingame-app-events.txt"
local ALIVE_S = 4.0              -- the app's file not written for this long: the app is gone (tile and pages away; on a
                                 -- stage of ours, said a little later: GONE)
local Z = 400                    -- over the game's menus and our other displays

local function log(fmt, ...) print(TAG .. string.format(fmt, ...) .. "\n") end
log("loaded")
local DEV_LOG = false             -- (testing, app-dev.on: why each page was drawn again, in the log)
do
    local f = io.open(DIR .. "app-dev.on", "r")
    if f then f:close() DEV_LOG = true end
end
-- Linux only (the app's proton.py writes the file, never on Windows): Proton can't start the game while the app is open in
-- its prefix, so the game opens the app. Once a game; the app there already just goes away again by itself.
if not rawget(_G, "ACRDAILY_APP_OPENED") then
    _G.ACRDAILY_APP_OPENED = true
    local f = io.open(DIR .. "proton-start.txt", "r")
    if f then
        local exe = (f:read("l") or ""):gsub("%s+$", "")
        f:close()
        local there = exe:match("^%a:\\[^\"%%&|<>^]+%.exe$") and io.open(exe, "rb")
        if there then
            there:close()
            local ok, e = pcall(os.execute, 'start "" "' .. exe .. '" --with-game')
            log("Linux: ACR Daily opened (%s %s)", tostring(ok), tostring(e))
        end
    end
end

-- ---------------------------------------------------------------------- a new page, read a little each frame
-- The app sends its whole page again for one new number in it (DAILIES: 83 KB, who is on the stage and each new time).
-- Read, and compared with the one drawn, in one go it held the game up for 45 ms each time (measured 29 Dec 2026; issue
-- #131: "regular, heavy hitches" with DAILIES open). So that work is a coroutine's, SHARE.MS of each frame; at once
-- after a click or a key (SHARE.ASKED_S): a page asked for is not kept waiting. Only Lua's own tables in it: nothing of
-- the game's is touched between two frames.
local SHARE = {MS = 4.0, ASKED_S = 1.0, stop = nil, n = 0, told = -1e9}
function SHARE.rest()                                -- (called often by that work: waits for the next frame when it's time)
    SHARE.n = SHARE.n + 1
    if SHARE.stop and SHARE.n % 32 == 0 and os.clock() >= SHARE.stop then coroutine.yield() end
end

-- ---------------------------------------------------------------------- JSON (the app's pages)
local json_decode
do
    local esc = {['"'] = '"', ['\\'] = '\\', ['/'] = '/', b = '\b', f = '\f', n = '\n', r = '\r', t = '\t'}
    local function utf8_of(cp)
        if cp < 0x80 then return string.char(cp) end
        if cp < 0x800 then return string.char(0xC0 | (cp >> 6), 0x80 | (cp & 0x3F)) end
        return string.char(0xE0 | (cp >> 12), 0x80 | ((cp >> 6) & 0x3F), 0x80 | (cp & 0x3F))
    end
    local function ws(s, i)
        return s:find("[^ \t\r\n]", i) or #s + 1
    end
    local value
    local function str(s, i)                -- s:sub(i, i) == '"'
        local plain, after = s:match('^"([^"\\]*)"()', i)
        if plain then return plain, after end
        local out, j = {}, i + 1
        while true do
            local k = s:find('["\\]', j)
            if not k then error("unfinished string") end
            out[#out + 1] = s:sub(j, k - 1)
            if s:sub(k, k) == '"' then return table.concat(out), k + 1 end
            local c = s:sub(k + 1, k + 1)
            if c == "u" then
                out[#out + 1] = utf8_of(tonumber(s:sub(k + 2, k + 5), 16) or 63)
                j = k + 6
            else
                out[#out + 1] = esc[c] or c
                j = k + 2
            end
        end
    end
    function value(s, i)
        i = ws(s, i)
        local c = s:sub(i, i)
        if c == "{" then
            SHARE.rest()
            local t = {}
            i = ws(s, i + 1)
            if s:sub(i, i) == "}" then return t, i + 1 end
            while true do
                local key
                key, i = str(s, ws(s, i))
                i = ws(s, i)
                if s:sub(i, i) ~= ":" then error("':' expected at " .. i) end
                t[key], i = value(s, i + 1)
                i = ws(s, i)
                local d = s:sub(i, i)
                if d == "}" then return t, i + 1 end
                if d ~= "," then error("',' expected at " .. i) end
                i = i + 1
            end
        elseif c == "[" then
            local t = {}
            i = ws(s, i + 1)
            if s:sub(i, i) == "]" then return t, i + 1 end
            while true do
                t[#t + 1], i = value(s, i)
                i = ws(s, i)
                local d = s:sub(i, i)
                if d == "]" then return t, i + 1 end
                if d ~= "," then error("',' expected at " .. i) end
                i = i + 1
            end
        elseif c == '"' then
            return str(s, i)
        elseif s:sub(i, i + 3) == "true" then return true, i + 4
        elseif s:sub(i, i + 4) == "false" then return false, i + 5
        elseif s:sub(i, i + 3) == "null" then return nil, i + 4
        end
        local num = s:match("^-?%d+%.?%d*[eE]?[-+]?%d*", i)
        if not num or num == "" then error("bad value at " .. i) end
        return tonumber(num), i + #num
    end
    function json_decode(s)
        local ok, v = pcall(value, s, 1)
        if ok then return v end
        log("bad pages from the app: %s", tostring(v))
        return nil
    end
end
M.json_decode = json_decode            -- (tests)

-- ---------------------------------------------------------------------- the app's file
local pages_file = require("appfile").open(FILE, "pages", 40, 1)        -- (read beside the game: no frame waits for it)
local frame = 0
local state = {seq = nil, seq_t = nil, rev = nil, data = nil}
local reading = nil        -- {co, rev, kb}: a new page being read (SHARE)
local prepare              -- (json -> its data, and what redraw() compares: below, with what it uses)

local function note(what, t0)                       -- (main.lua's slow-frame log: what took time in this frame)
    local slow = rawget(_G, "SLOW")
    if slow and slow.note then slow.note(what, (os.clock() - t0) * 1000) end
end

local function read_on()
    local r = reading
    local t0 = os.clock()
    SHARE.stop = t0 - SHARE.told >= SHARE.ASKED_S and t0 + SHARE.MS / 1000 or nil
    local ok, data, ready = coroutine.resume(r.co)
    SHARE.stop = nil
    note(string.format("pages decoded (%d KB)", r.kb), t0)
    if ok and coroutine.status(r.co) ~= "dead" then return end          -- (the rest of it in the next frame)
    reading = nil
    if not ok then log("a page from the app not read: %s", tostring(data)) end
    if ok and data then
        state.rev, state.data, state.ready = r.rev, data, ready
        state.changed = true
    end
end

local function poll_file(t)
    if reading then return end                           -- (that one first; the next is still there after it)
    local t0 = os.clock()
    local head = pages_file:head(t)                              -- (nil: nothing new)
    note("pages file read", t0)
    local seq, rev, at = (head or ""):match("^ACRAPP 1 (%d+) (%S+)\r?\n()")
    if not seq then return end
    if seq ~= state.seq then
        if state.seq ~= nil then state.seq_t = t end         -- (the first one seen: maybe left by an app now closed)
        state.seq = seq
    end
    if rev ~= state.rev then
        reading = {rev = rev, kb = (pages_file.n or 0) // 1024, co = coroutine.create(function()
            local all = pages_file:all(SHARE.rest)
            local stop, tail = all:match("()\r?\nend (%d+)", (all:find("\nend ", at, true) or #all + 1) - 1)
            if tail ~= seq then return nil end           -- (read in the middle of a write: next time)
            return prepare(all:sub(at, stop - 1))
        end)}
        read_on()
    end
end

local function app_alive(t)
    return state.seq_t ~= nil and t - state.seq_t < ALIVE_S and state.data ~= nil
end

-- ---------------------------------------------------------------------- back to the app
-- The last KEEP events, oldest first, then "end <session>.<n>" (the app takes each new one in order: two in one frame,
-- words typed then OK clicked, are both read). Overwritten in place, what's left of a longer one blanked.
local ev_f, ev_n, ev_size = nil, 0, 0
local ev_lines = {}
local KEEP = 20
local SESSION = tostring(os.time())
local function tell(what, id)
    SHARE.told = os.clock()                              -- (its answer is read at once)
    if not ev_f then ev_f = io.open(EVENTS, "w") end
    if not ev_f then return end
    ev_n = ev_n + 1
    ev_lines[#ev_lines + 1] = string.format("ACRAPP %s.%d %s %s", SESSION, ev_n, what,
                                            (tostring(id or ""):gsub("[\r\n]+", " ")))
    while #ev_lines > KEEP do           -- (the last "open" kept: an app started again meanwhile reads there what this mod can do)
        local first, second = ev_lines[1], ev_lines[2]
        table.remove(ev_lines, first:find("^%S+ %S+ open ") and not second:find("^%S+ %S+ open ") and 2 or 1)
    end
    local body = table.concat(ev_lines, "\n") .. string.format("\nend %s.%d\n", SESSION, ev_n)
    ev_f:seek("set", 0)
    ev_f:write(body .. string.rep(" ", math.max(0, ev_size - #body)))
    ev_f:flush()
    ev_size = #body
end

-- ---------------------------------------------------------------------- keys
-- (once for the game's life; the press only noted here, done on the next frame on the game thread)
if not rawget(_G, "ACRDAILY_APPKEYS") and type(RegisterKeyBind) == "function" and Key then
    _G.ACRDAILY_APPKEYS = true
    for _, k in ipairs({"ESCAPE", "RETURN", "Q", "E"}) do
        pcall(RegisterKeyBind, Key[k], function() _G.ACRDAILY_APPKEY = k end)
    end
end
if not rawget(_G, "ACRDAILY_APPKEYS2") and type(RegisterKeyBind) == "function" and Key then
    _G.ACRDAILY_APPKEYS2 = true                         -- (Left / Right, 21 Nov 2026: across a page's columns)
    for _, k in ipairs({"LEFT_ARROW", "RIGHT_ARROW", "UP_ARROW", "DOWN_ARROW"}) do
        pcall(RegisterKeyBind, Key[k], function() _G.ACRDAILY_APPKEY = k end)
    end
end
if not rawget(_G, "ACRDAILY_APPKEYS3") and type(RegisterKeyBind) == "function" and Key then
    _G.ACRDAILY_APPKEYS3 = true                         -- (RANKED's chat on the stage, 22 Nov 2026: chat_tick)
    for _, k in ipairs({"T", "PAGE_UP", "PAGE_DOWN"}) do
        pcall(RegisterKeyBind, Key[k], function() _G.ACRDAILY_APPKEY = k end)
    end
end
if not rawget(_G, "ACRDAILY_APPKEYS4") and type(RegisterKeyBind) == "function" and Key then
    _G.ACRDAILY_APPKEYS4 = true                         -- (WATCH: F, its free camera, 16 Dec 2026)
    pcall(RegisterKeyBind, Key["F"], function() _G.ACRDAILY_APPKEY = "F" end)
end
if not rawget(_G, "ACRDAILY_APPCLICK_ON") and type(RegisterKeyBind) == "function" and Key and Key.LEFT_MOUSE_BUTTON then
    _G.ACRDAILY_APPCLICK_ON = true                      -- (a click on RANKED's chat on the stage, 28 Nov 2026: chat_hit)
    pcall(RegisterKeyBind, Key.LEFT_MOUSE_BUTTON, function() _G.ACRDAILY_APPCLICK = true end)
end

-- ---------------------------------------------------------------------- the game's menu: MULTIPLAYER's tile
local PANEL = nil
local CONTENT = nil
local function find(root, name)
    PANEL = PANEL or StaticFindObject("/Script/UMG.PanelWidget")
    CONTENT = CONTENT or StaticFindObject("/Script/UMG.ContentWidget")
    local hit
    local function walk(w, d)
        if hit or d > 12 or not (w and w:IsValid()) then return end
        if w:GetFName():ToString() == name then hit = w return end
        if w:IsA(PANEL) then
            for i = 0, w:GetChildrenCount() - 1 do walk(w:GetChildAt(i), d + 1) end
        elseif w:IsA(CONTENT) then
            local ok, ch = pcall(function() return w:GetContent() end)
            if ok then walk(ch, d + 1) end
        end
    end
    walk(root, 0)
    return hit
end

local menu = {}          -- {main (WB_MainMenu), page (its MULTIPLAYER layout), tile, sb (the slot it is in)}
local TILE_CLASS = "/Game/Data/UI/Widgets_Buttons/WB_MainMenuListButton.WB_MainMenuListButton_C"
local TILE_W, TILE_H = 532.0, 175.0       -- (the game's own small tile: CREATE LOBBY's size)
local TILE_SLOT = "FreePracticeContainer" -- MULTIPLAYER's third place, empty in the game (hidden): ACR DAILY's

local function live(class)
    -- the live one of a menu widget class (FindFirstOf can give the blueprint's own template: no use)
    for _, x in ipairs(FindAllOf(class) or {}) do
        if x:IsValid() and x:GetFullName():find("/Engine/Transient", 1, true) then return x end
    end
    return nil
end

local function main_menu()
    -- the game's main menu on screen: the game makes a new one when it comes back from a mode's own screens, the old
    -- one still there a while, off the screen (the tile went on that one and was never seen: the user, 22 Nov 2026).
    -- The menu itself never says it is in the viewport (the game shows it through its root layout's MenuLayer), so it
    -- is told by its root layout (WB_RootGameLayout, the menu's outer's outer): only the live one is in the viewport. The
    -- first one found was taken before, and after a level change that could be the old level's, still there until the
    -- engine cleared it: the tile went on it, unseen (the user, 25 Nov 2026: "go back - then there is no ACR Daily tile").
    -- Coming back from SEARCH LOBBIES (the same level, no new world): the old menu and a new one can both be in the
    -- viewport through the one root layout, so "in the viewport" was true of both and the first found was taken: the
    -- tile went on the old one, and the new one (on screen) had none (the user, 26 Nov 2026, the third time). The one on
    -- screen is the one the game has ACTIVE (a CommonUI screen: only the top one is), then the one visible.
    local cands, top = {}, -1
    for _, x in ipairs(FindAllOf("WB_MainMenu_C") or {}) do
        if x:IsValid() and x:GetFullName():find("/Engine/Transient", 1, true) then
            local s = 0
            pcall(function() if x:IsActivated() then s = s + 4 end end)
            pcall(function()
                local on = x:IsInViewport()
                if not on then
                    local tree = x:GetOuter()
                    local root = tree and tree:IsValid() and tree:GetOuter()
                    on = root ~= nil and root:IsValid() and root:IsInViewport()
                end
                if on then s = s + 2 end
            end)
            pcall(function() if x:IsVisible() then s = s + 1 end end)
            cands[#cands + 1] = {x = x, s = s}
            if s > top then top = s end
        end
    end
    menu.n_menus = #cands
    local tops = {}
    for _, c in ipairs(cands) do
        if c.s == top then tops[#tops + 1] = c.x end
    end
    if #tops == 1 then return tops[1] end
    -- (several as good as each other: the one the tile is on stays, else none taken until it's clear)
    if menu.main and menu.main:IsValid() then
        for _, x in ipairs(tops) do
            local ok, same = pcall(function() return x:GetAddress() == menu.main:GetAddress() end)
            if ok and same then return x end
        end
    end
    return nil
end

local function multiplayer_layout()
    -- the game's main menu and its MULTIPLAYER page (the third page of its switcher: HOME, RACING, MULTIPLAYER,
    -- PROFILE, SETTINGS; SEARCH LOBBIES and CREATE LOBBY on it), or nil (not in the main menu)
    local main = main_menu()
    if not main then return nil end
    local sel = nil                                  -- (its own switcher: the one inside this main menu)
    local mname = main:GetFullName():match("([^%.]+)$") or ""
    for _, x in ipairs(FindAllOf("WB_SelectWidget_C") or {}) do
        if x:IsValid() and x:GetFullName():find(mname .. ".", 1, true) then sel = x break end
    end
    sel = sel or live("WB_SelectWidget_C")
    if not sel then return nil end
    local sw = find(sel.WidgetTree.RootWidget, "OptionSwitcher")
    if not sw or sw:GetChildrenCount() < 3 then return nil end
    local page = sw:GetChildAt(2)
    if not (page and page:IsValid() and page:GetClass():GetFName():ToString():find("RaceLayout")) then return nil end
    return main, page, sel
end

local function to_multiplayer()
    -- the game's menu on its MULTIPLAYER tab (the tile's): ACR DAILY closed after a stage left the game on HOME, the
    -- focus sent to the tile landing in HOME's third place (GARAGE), where the wheel's next OK went (25 Nov 2026)
    local sel = menu.sel
    if not (sel and sel:IsValid()) then return end
    local id = sel:GetTabIdAtIndex(2)
    if sel:GetSelectedTabId():ToString() ~= id:ToString() then sel:SelectTabByID(id, true) end
end

local function make_tile(t)
    local main, page, sel = multiplayer_layout()
    if not main then return false end
    local sb = find(page.WidgetTree.RootWidget, TILE_SLOT)
    if not sb then return false end
    -- one made already (this file loaded again): taken over
    local ok, inner = pcall(function() return sb:GetContent() end)
    local id = ""
    if ok and inner and inner:IsValid() then pcall(function() id = inner.MenuButtonId:ToString() end) end
    local tile = id == "ACRDaily" and inner or nil
    if not tile then
        local WBL = StaticFindObject("/Script/UMG.Default__WidgetBlueprintLibrary")
        tile = WBL:Create(UEHelpers.GetWorld(), StaticFindObject(TILE_CLASS), UEHelpers.GetPlayerController())
        if not (tile and tile:IsValid()) then return false end
        tile.MenuButtonId = FName("ACRDaily")
        sb:SetContent(tile)                  -- (in the game's own place for a third tile, its size and spot kept)
        log("ACR DAILY tile on MULTIPLAYER")
    end
    menu.main, menu.page, menu.tile, menu.sb, menu.sel = main, page, tile, sb, sel
    menu.made_t, menu.dressed = t, nil
    return true
end

local function dress_tile(td)
    -- its words and picture: set after the game has built it (its own set-up puts its default ones in)
    local tile = menu.tile
    local label = td and td.label or "ACR DAILY"
    local img = td and td.img or nil
    local key = label .. "|" .. tostring(img)
    if menu.dressed == key then return end
    pcall(function() tile:SetButtonText(FText(label)) end)
    pcall(function() tile.TextBlock:SetText(FText(label)) end)
    local tex = K.texture(img)
    if tex then
        local bi = tile.ButtonImage
        bi:SetBrushFromTexture(tex, false)
        local b = bi.Brush
        b.ImageSize = {X = TILE_W, Y = TILE_H}
        bi:SetBrush(b)
        bi:SetColorAndOpacity(K.lin("FFFFFF"))
    end
    -- its label as the game's unselected tiles have it: the game colours a tile's label box (TextBorder) red while the
    -- tile is selected and a dark see-through grey otherwise, as focus moves; a tile made new starts red (its
    -- designer's look) until focus first leaves it. Given the grey of a sibling that is not selected (the game's own
    -- colour) once made; from then on the game's focus handling colours it as its own (checked 20 Nov 2026).
    local focused = false
    pcall(function() focused = tile:HasAnyUserFocus() or tile:IsHovered() end)
    if not focused then
        pcall(function()
            local grey = {R = 0.006, G = 0.001, B = 0.006, A = 0.35}   -- (measured: CREATE LOBBY's, not selected)
            local root = menu.page.WidgetTree.RootWidget
            for _, n in ipairs({"RallyContainer", "TimeAttackContainer"}) do
                local sb = find(root, n)
                local t = sb and sb:GetContent()
                if t and t:IsValid() and t:GetClass():GetFName():ToString():find("Border") then t = t:GetContent() end
                local tb = t and t:IsValid() and find(t.WidgetTree.RootWidget, "TextBorder")
                local c = tb and tb.BrushColor
                if c and c.A < 0.9 then grey = {R = c.R, G = c.G, B = c.B, A = c.A} end
            end
            local mine = find(tile.WidgetTree.RootWidget, "TextBorder")
            if mine then mine:SetBrushColor(grey) end
        end)
    end
    menu.dressed = key
end

local function tile_ok()
    if not (menu.tile and menu.tile:IsValid() and menu.sb and menu.sb:IsValid() and menu.page and menu.page:IsValid()) then
        return false
    end
    -- (still in its place: the game can fill that place again when it builds the page anew)
    local ok, inner = pcall(function() return menu.sb:GetContent() end)
    return ok and inner ~= nil and inner:IsValid() and inner:GetAddress() == menu.tile:GetAddress()
end

local function tile_heal(t)
    -- The tile is where the game's menu shows MULTIPLAYER NOW, not where it once was made (the user, 26 Nov 2026, the
    -- third time: the tile, BACK, SEARCH LOBBIES, BACK, and the tile was gone: the game had a menu or a page of its own
    -- again and the tile still sat on the old one, "in its place" by the old checks). Every half second, in the game's
    -- main menu: the live menu's MULTIPLAYER page and its slot are looked up anew and the tile made there when it
    -- isn't the very one in that very slot. (Looked at twice a second: FindAllOf goes through every object.)
    local main, page, sel = multiplayer_layout()
    if not main then
        if menu.tile and t - (menu.lost_note or -1e9) > 10 then
            menu.lost_note = t
            log("tile: the MULTIPLAYER page not found (main menus: %s)", tostring(menu.n_menus))
        end
        return
    end
    local sb = find(page.WidgetTree.RootWidget, TILE_SLOT)
    if not sb then return end
    local why = nil
    if not (menu.tile and menu.tile:IsValid() and menu.main and menu.main:IsValid() and menu.page and menu.page:IsValid()
            and menu.sb and menu.sb:IsValid()) then
        why = "none"
    elseif menu.main:GetAddress() ~= main:GetAddress() then
        why = "another menu"
    elseif menu.page:GetAddress() ~= page:GetAddress() then
        why = "another page"
    elseif menu.sb:GetAddress() ~= sb:GetAddress() then
        why = "another slot"
    elseif not tile_ok() then
        why = "slot refilled"
    end
    if not why then return end
    menu.tile = nil
    local ok = make_tile(t)
    log("tile: made again (%s): %s", why, ok and "ok" or "failed")
end

-- the tile clicked (the mouse): the game's buttons all go through this
if not rawget(_G, "ACRDAILY_TILEHOOK") then
    _G.ACRDAILY_TILEHOOK = true
    pcall(RegisterHook, "/Script/CommonUI.CommonButtonBase:HandleButtonClicked", function(self)
        local ok, b = pcall(function() return self:get() end)
        if ok and b and b:IsValid() then
            local id = ""
            pcall(function() id = b.MenuButtonId:ToString() end)
            if id == "ACRDaily" then _G.ACRDAILY_TILE_CLICKED = true end
        end
    end)
end

-- ---------------------------------------------------------------------- the pages
local page = nil         -- {w, tree, canvas, buttons = {...}, scrolls = {id -> ScrollBox}, rev}
local shown = false        -- the pages on screen (the game's menu put away)

local function align(x, default)
    -- 'l' 'c' 'r' 'f' / 't' 'c' 'b' 'f' -> EHorizontalAlignment / EVerticalAlignment (0 fill, 1 left/top, 2 centre, 3)
    if x == "l" or x == "t" then return 1 end
    if x == "c" then return 2 end
    if x == "r" or x == "b" then return 3 end
    if x == "f" then return 0 end
    return default
end

local function padding(p)
    if type(p) == "number" then return K.pad(p) end
    if type(p) == "table" then return K.pad(p[1] or 0, p[2] or p[1] or 0, p[3] or p[1] or 0, p[4] or p[2] or p[1] or 0) end
    return nil
end

local build
local function place(parent_kind, parent, child, n)
    -- child into parent, its slot from n's fill / al / va / pad
    local s
    if parent_kind == "col" or parent_kind == "row" then
        s = parent_kind == "col" and parent:AddChildToVerticalBox(child) or parent:AddChildToHorizontalBox(child)
        if n.fill then s:SetSize({SizeRule = 1, Value = (n.fill == true and 1 or n.fill) + 0.0}) end
    elseif parent_kind == "stack" then
        s = parent:AddChildToOverlay(child)
    elseif parent_kind == "scroll" then
        s = parent:AddChild(child)
    else
        return
    end
    local p = padding(n.pad)
    if p then s:SetPadding(p) end
    local h = align(n.al, nil)
    local v = align(n.va, nil)
    if n.t == "btn" and n.s and not n.fill then         -- (a button with words: its own size, not stretched to the
        if not h and (parent_kind == "col" or parent_kind == "scroll") then h = 1 end   -- room: left in a column,
        if not v and parent_kind == "row" then v = 2 end                                 -- in the middle of a row)
    end
    if h then s:SetHorizontalAlignment(h) end
    if v then pcall(function() s:SetVerticalAlignment(v) end) end
end

local function text_widget(P, n, of)              -- (of: the button whose words they are)
    local tb = K.text(P.tree, {size = n.sz or 16, face = n.f or "semi", colour = n.fg or "F4F4F5", spacing = n.sp,
                              shadow = n.sh == true, wrap = n.wrap, justify = n.j, text = n.s or ""})
    if n.max then pcall(function() tb:SetWrapTextAt(n.max + 0.0) end) end
    P.texts[#P.texts + 1] = {w = tb, s = n.s or "", n = of or n}      -- (in the order texts_of walks: words changed in place)
    return tb
end

-- What a page is made of, its words left out: two trees alike but for their words are drawn once, and the words then
-- set in place (a clock ticking on RANKED redrew the whole page every second: the user, 20 Nov 2026). texts_of walks
-- the tree in the order build() makes the words.
local function by_name(a, b)
    if type(a) == "string" and type(b) == "string" then return a < b end
    return tostring(a) < tostring(b)
end
local function shape(n, out)
    if type(n) ~= "table" then
        out[#out + 1] = tostring(n)
        return out
    end
    SHARE.rest()
    local keys = {}
    if n[1] ~= nil and next(n, #n) == nil then           -- (a list: in its order, nothing to sort)
        for i = 1, #n do keys[i] = i end
    else
        for k in pairs(n) do keys[#keys + 1] = k end
        table.sort(keys, by_name)
    end
    local words = n.t == "txt" or (n.t == "btn" and n.s ~= nil)
    local inplace = SET_IN_PLACE[n.t]
    out[#out + 1] = "{"
    for _, k in ipairs(keys) do
        if not (words and k == "s") and not (n.lv and LIVE_KEYS[k]) and not (inplace and inplace[k]) then
            out[#out + 1] = tostring(k) .. "="
            shape(n[k], out)
            out[#out + 1] = ","
        end
    end
    out[#out + 1] = "}"
    return out
end

-- A node marked lv (live: WATCH's broadcast, a speedometer's bars, 21 Nov 2026): its size, colours and alpha left out
-- of its shape too, and set in place (P.lives, in the order lives_of walks the tree: as build() makes them)
LIVE_KEYS = {w = true, h = true, bg = true, fg = true, a = true, src = true}   -- (src: a picture swapped, the gauge's arcs)
-- ...and on every node, marked or not, what can be set in place without making the page again: a box's colour, a
-- word's colour, a picture, a size's width and height (WATCH's progress bars made the whole page again every two
-- seconds, a flicker: the user, 29 Nov 2026)
SET_IN_PLACE = {box = {bg = true, a = true}, txt = {fg = true}, img = {src = true}, size = {w = true, h = true},
                sp = {w = true, h = true}}
local function lives_of(n, out)
    if type(n) ~= "table" then return out end
    SHARE.rest()
    local t = n.t
    if t == "box" or t == "size" or t == "sp" or t == "txt" or t == "img" then out[#out + 1] = n end
    if t == "col" or t == "row" or t == "stack" or t == "scroll" then
        for _, c in ipairs(n.c or {}) do lives_of(c, out) end
    elseif t == "box" or t == "size" or t == "sp" or (t == "btn" and not n.s) then
        lives_of(n.c, out)
    end
    return out
end

local function set_lives(P, node, now)
    now = now or lives_of(node, {})
    if #now ~= #P.lives then return false end
    for i, n in ipairs(now) do
        local x = P.lives[i]
        if x.t == "box" then
            local none_now, none_was = n.bg == nil or n.bg == "-", x.bg == nil or x.bg == "-"
            if none_now ~= none_was then return false end     -- (a box drawn with no brush at all: made again)
            if n.bg ~= x.bg or n.a ~= x.a then
                x.bg, x.a = n.bg, n.a
                pcall(function() x.w:SetBrushColor(K.lin(n.bg or "-", n.a)) end)
            end
        elseif x.t == "img" then
            if (n.src == nil) ~= (x.src == nil) then return false end
            if n.src ~= x.src then
                x.src = n.src
                pcall(K.picture, x.pic, x.state, n.src)
            end
        elseif x.t == "txt" then
            if n.fg ~= x.fg then
                x.fg = n.fg
                pcall(function() x.w:SetColorAndOpacity(K.slate(K.lin(n.fg or "F4F4F5"))) end)
            end
        else
            if n.w ~= x.w_ then             -- (none: as wide as it holds again, not 0)
                x.w_ = n.w
                pcall(function() if n.w then x.w:SetWidthOverride(n.w + 0.0) else x.w:ClearWidthOverride() end end)
            end
            if n.h ~= x.h_ then
                x.h_ = n.h
                pcall(function() if n.h then x.w:SetHeightOverride(n.h + 0.0) else x.w:ClearHeightOverride() end end)
            end
        end
    end
    return true
end

local function texts_of(n, out)
    if type(n) ~= "table" then return out end
    SHARE.rest()
    local t = n.t
    if t == "txt" then
        out[#out + 1] = n.s or ""
    elseif t == "btn" then
        if n.s then out[#out + 1] = n.s else texts_of(n.c, out) end
    elseif t == "col" or t == "row" or t == "stack" or t == "scroll" then
        for _, c in ipairs(n.c or {}) do texts_of(c, out) end
    elseif t == "box" or t == "size" or t == "sp" then
        texts_of(n.c, out)
    end
    return out
end

local function shape_of(data)
    -- (a list of short strings: one of all of it, 200 KB, made Lua clear its memory up in that one frame)
    local all, out = shape({page = data.page, dialog = data.dialog or false}, {}), {}
    for i = 1, #all, 64 do
        out[#out + 1] = table.concat(all, "", i, math.min(i + 63, #all))
        SHARE.rest()
    end
    return out
end
local function same_shape(a, b)
    if not (a and b and #a == #b) then return false end
    for i = 1, #a do if a[i] ~= b[i] then return false end end
    return true
end

function prepare(json)
    local data = json_decode(json)
    if type(data) ~= "table" then return data end
    local words = texts_of(data.page, {})
    texts_of(data.dialog, words)
    return data, {shape = shape_of(data), words = words, lives = lives_of(data.page, {})}
end
M._prepare, M._share = prepare, SHARE                    -- (tests: test_mod_pages.lua)

-- Moving parts (CAREER's STORE: a pack dropping in, shaking, bursting; its cards flying out and turned over: the user,
-- 17 Dec 2026, "Otherwise the packs look lame"). A node's an = {id, d, loop, pv, k = {{at, {x, y, s, sx, sy, a, o}, ease}...}}:
-- keyframes at seconds from its start (d later): x / y moved, s scaled (sx / sy one way), a turned (degrees), o its
-- opacity; each property goes from one key that has it to the next. It starts when a page with that id is first drawn and
-- goes on where it was when the page is made again (ANIM_T0 by id), so a redraw never plays it twice.
local ANIM_T0, ANIM_N = {}, 0
local PROPS = {x = 0.0, y = 0.0, s = 1.0, sx = 1.0, sy = 1.0, a = 0.0, o = 1.0}
local EASES = {
    lin = function(u) return u end,
    out = function(u) return 1 - (1 - u) ^ 3 end,
    ["in"] = function(u) return u ^ 3 end,
    io = function(u) return u < 0.5 and 4 * u ^ 3 or 1 - (2 - 2 * u) ^ 3 / 2 end,
    back = function(u) local v = u - 1 return 1 + 2.70158 * v ^ 3 + 1.70158 * v ^ 2 end,
}
local function anim_add(P, w, n)
    local an = n.an
    if type(an) ~= "table" or type(an.k) ~= "table" then return end
    local tracks, last = {}, 0.0
    for _, k in ipairs(an.k) do
        local at = tonumber(k[1]) or 0.0
        if at > last then last = at end
        for prop, v in pairs(type(k[2]) == "table" and k[2] or {}) do
            if PROPS[prop] then
                tracks[prop] = tracks[prop] or {}
                table.insert(tracks[prop], {at, v + 0.0, EASES[k[3]] or EASES.out})
            end
        end
    end
    if type(an.pv) == "table" then                     -- (turned and scaled about this point of it: 0..1 across, down)
        pcall(function() w:SetRenderTransformPivot({X = (an.pv[1] or 0.5) + 0.0, Y = (an.pv[2] or 0.5) + 0.0}) end)
    end
    P.anims = P.anims or {}
    P.anims[#P.anims + 1] = {w = w, id = an.id, d = tonumber(an.d) or 0.0, loop = an.loop and last > 0, len = last,
                             tracks = tracks, sk = n.sk or 0.0}
end
local function anim_at(track, t)
    local prev = track[1]
    if t <= prev[1] then return prev[2] end
    for i = 2, #track do
        local k = track[i]
        if t < k[1] then return prev[2] + (k[2] - prev[2]) * k[3]((t - prev[1]) / (k[1] - prev[1])) end
        prev = k
    end
    return prev[2]
end
local function anim_tick(P, t)
    for _, m in ipairs(P and P.anims or {}) do
        if not m.done then
            local t0 = t
            if m.id then
                if not ANIM_T0[m.id] then
                    ANIM_N = ANIM_N + 1
                    if ANIM_N > 600 then ANIM_T0, ANIM_N = {}, 1 end       -- (an evening of packs: the old ones forgotten)
                    ANIM_T0[m.id] = t
                end
                t0 = ANIM_T0[m.id]
            else
                m.t0 = m.t0 or t
                t0 = m.t0
            end
            local at = t - t0 - m.d
            if m.loop and at > 0 then at = at % m.len end
            local v = {}
            for prop, rest in pairs(PROPS) do v[prop] = m.tracks[prop] and anim_at(m.tracks[prop], at) or rest end
            local ok = pcall(function()
                m.w:SetRenderTransform({Translation = {X = v.x, Y = v.y}, Scale = {X = v.s * v.sx, Y = v.s * v.sy},
                                        Shear = {X = m.sk + 0.0, Y = 0.0}, Angle = v.a})
                if m.tracks.o then m.w:SetRenderOpacity(v.o) end
            end)
            if not ok or (not m.loop and at >= m.len) then m.done = true end
        end
    end
end

-- A long list (a scroll), the part of it under the screen: made over the next frames, LATER.MS of each (issue #232: a large page
-- stood the game still for up to half a second; DAILIES' three boards have 380 rows, 24 of them to be seen: 65 % of the page). What is
-- to be seen is made at once, so a click is answered sooner too. Each later row is made and put in its list, which is on the
-- page already, within one frame: nothing of the game's is held by Lua alone between two (its garbage collector would take it).
local LATER = {MS = 5.0, ROWS = 12, SCREEN = 1080.0}
-- how tall a node is, about, never asked of the game (its layout isn't made yet)
local function pads(p) return type(p) == "table" and (p[2] or p[1] or 0) + (p[4] or p[2] or p[1] or 0) or type(p) == "number" and p * 2 or 0 end
function LATER.tall(n)
    if type(n) ~= "table" then return 0 end
    local t, h = n.t, pads(n.pad)
    if t == "txt" then return h + (n.sz or 16) * 1.3 end
    if n.h and t ~= "col" and t ~= "row" then return h + n.h end
    if t == "col" then
        for i, c in ipairs(n.c or {}) do h = h + LATER.tall(c) + (i > 1 and n.gap or 0) end
        return h
    elseif t == "row" or t == "stack" then
        local most = 0
        for _, c in ipairs(n.c or {}) do most = math.max(most, LATER.tall(c)) end
        return h + most
    elseif t == "box" or t == "btn" or t == "size" or t == "sp" then
        return h + pads(n.p) + math.max(n.minh or 0, n.s and t == "btn" and (n.sz or 18) * 1.3 or LATER.tall(n.c))
    end
    return h
end
-- the first child of a list that can wait, or nil. room: the list's own height, when the page gives it one
function LATER.cut(P, n, room)
    local kids = n.c or {}
    if not P.later or n.bottom or #kids <= LATER.ROWS then return nil end
    local y, at = 0, (P.offsets and n.id and P.offsets[n.id] or 0) * 1.5 + (room or LATER.SCREEN) * 1.3 + 200
    for i, c in ipairs(kids) do
        if y > at then return #kids - i + 1 >= LATER.ROWS and i or nil end
        y = y + LATER.tall(c)
    end
end
-- all of it there: the words, the parts set in place and the buttons in the order the page's tree has them, as if made in one go
-- (texts_of and lives_of walk it so)
function LATER.done(P)
    local of, out = {}, {}                    -- (one walk, no sorting: that took 20 ms in one frame)
    for k, l in ipairs({P.texts, P.lives, P.buttons, P.edits}) do
        of[k], out[k] = {}, {}
        for _, e in ipairs(l) do of[k][e.n] = e end
    end
    local function walk(n)
        if type(n) ~= "table" then return end
        for k = 1, 4 do
            local e = of[k][n]
            if e then
                out[k][#out[k] + 1] = e
                if k == 4 then e.after = #out[3] end
            end
        end
        local c = n.c
        if type(c) ~= "table" then return end
        if c.t == nil then for _, x in ipairs(c) do walk(x) end else walk(c) end
    end
    walk(P.of.page)
    walk(P.of.dialog)
    P.texts, P.lives, P.buttons, P.edits = out[1], out[2], out[3], out[4]
    P.later = nil
end
-- LATER.MS of it (all: to its end)
function LATER.go(P, all)
    local stop = os.clock() + LATER.MS / 1000
    while P.later and P.later[1] do
        local l = P.later[1]
        local b0 = #P.buttons
        local c = l.kids[l.i]
        P.g, P.gi = l.g, l.g and l.g.h and l.i or nil
        local cw = build(P, c)
        P.g, P.gi = nil, nil
        if cw then place("scroll", l.sc, cw, c) end
        if P.asked then                                  -- (behind a question: out of the arrows' reach, as the others)
            for i = b0 + 1, #P.buttons do pcall(function() P.buttons[i].btn:SetIsFocusable(false) end) end
        end
        l.i = l.i + 1
        if l.i > #l.kids then table.remove(P.later, 1) end
        if not all and os.clock() >= stop then break end
    end
    if P.later and not P.later[1] then LATER.done(P) end
end
M._later = LATER                                         -- (tests: test_mod_longlist.lua)

-- Which of a page's buttons the mouse or the keys can be on. Each row of a results list is a button, and the game was asked about every
-- one of them, several times every third frame: DAILIES' 850 took 4 ms of each frame and stopped it for 30-55 ms now and then (measured
-- 30 Dec 2026). Now: the page's own buttons; those of a list only while the mouse is over it, and of one whose rows are all as tall as
-- each other (a sheet's) only the ones in sight; the one with the focus; and those lit or held down until they are not.
LATER.WHEEL = 3.0                                        -- (one turn of the wheel: three rows. It was less than one: 32 units of 36)
function LATER.group(P, sc, kids, room)
    local h = #kids > 0 and type(kids[1]) == "table" and kids[1].t == "size" and kids[1].h or nil
    for _, c in ipairs(kids) do
        if h and (type(c) ~= "table" or c.t ~= "size" or c.h ~= h or c.pad) then h = nil end
    end
    local g = {sc = sc, h = h, room = room, list = {}, at = {}}
    P.groups[#P.groups + 1] = g
    return g
end
function LATER.add(P, b)
    local g = P.g or P.top
    if not g then return end
    g.list[#g.list + 1] = b
    if P.gi then b.g, b.gi = g, P.gi g.at[P.gi] = b end
end
-- the page's button with the focus, or nil: the one that had it, its neighbours (an arrow's step), then all of them
function LATER.focused(P)
    local function has(b) return b ~= nil and b.btn:IsValid() and b.btn:HasKeyboardFocus() end
    local b = P.f
    if has(b) then return b end
    if b and b.g then
        for _, d in ipairs({1, -1}) do
            if has(b.g.at[b.gi + d]) then P.f = b.g.at[b.gi + d] return P.f end
        end
    end
    for _, x in ipairs(P.buttons) do
        if has(x) then P.f = x return x end
    end
    P.f = nil
    return nil
end
function LATER.near(P)
    local out, seen = {}, {}
    local function take(b)
        if b and not seen[b] then seen[b] = true out[#out + 1] = b end
    end
    for _, g in ipairs(P.groups or {}) do
        local over = true
        if g.sc and #g.list > 8 then
            local ok, h = pcall(function() return g.sc:IsValid() and g.sc:IsHovered() end)
            over = not ok or h == true
        end
        if over then
            local ok, o = false, nil
            if g.h then ok, o = pcall(function() return g.sc:GetScrollOffset() end) end
            if ok and type(o) == "number" then
                local first = math.floor(o / g.h)
                for i = first, first + math.ceil((g.room or LATER.SCREEN) / g.h) + 2 do take(g.at[i]) end
            else
                for _, b in ipairs(g.list) do take(b) end
            end
        end
    end
    take(P.f)
    for _, b in ipairs(P.lit or {}) do take(b) end
    return out
end

local build_raw
function build(P, n)
    -- a node -> its widget (nil: nothing); sk: slanted (degrees: WATCH's broadcast's slashes); an: moving (anim_add)
    local w = build_raw(P, n)
    if w and type(n) == "table" and n.an then anim_add(P, w, n) end
    if w and type(n) == "table" and n.sk then
        pcall(function() w:SetRenderShear({X = n.sk + 0.0, Y = 0.0}) end)
    end
    return w
end

function build_raw(P, n)
    -- a node -> its widget (nil: nothing)
    if type(n) ~= "table" then return nil end
    local t = n.t
    local tree = P.tree
    if t == "col" or t == "row" or t == "stack" then
        local w = t == "col" and K.vbox(tree) or (t == "row" and K.hbox(tree) or K.new("Overlay", tree))
        for i, c in ipairs(n.c or {}) do
            local cw = build(P, c)
            if cw then
                if n.gap and i > 1 and t ~= "stack" and not c.pad then
                    c.pad = t == "col" and {0, n.gap, 0, 0} or {n.gap, 0, 0, 0}
                end
                place(t, w, cw, c)
            end
        end
        return w
    elseif t == "box" then
        local b = K.panel(tree, {fill = n.bg, alpha = n.a, radius = n.r, outline = n.ol, outline_w = n.olw,
                                 pad = type(n.p) == "table" and n.p or (n.p and {n.p, n.p, n.p, n.p}) or nil})
        if n.al then b:SetHorizontalAlignment(align(n.al, 0)) end
        if n.va then b:SetVerticalAlignment(align(n.va, 0)) end
        if P.lives then P.lives[#P.lives + 1] = {t = "box", w = b, bg = n.bg, a = n.a, n = n} end
        local cw = build(P, n.c)
        if cw then b:SetContent(cw) end
        return b
    elseif t == "txt" then
        local tb = text_widget(P, n)
        if P.lives then P.lives[#P.lives + 1] = {t = "txt", w = tb, fg = n.fg, n = n} end
        return tb
    elseif t == "img" then
        local pic = K.image(tree, n.w, n.h)
        -- (a game picture, "ue:...": cropped to fill the box; none in this game: the picture file instead, alt)
        local pst = {}
        local ok = K.picture(pic, pst, n.src)
        if P.lives then P.lives[#P.lives + 1] = {t = "img", pic = pic, state = pst, src = n.src, n = n} end
        if not ok and n.alt then K.picture(pic, {}, n.alt) end
        local fill = n.fill_crop and ok
        if n.stretch or fill then pcall(function() pic.box:GetContent():SetStretch(n.stretch or 5) end) end
        if fill then pcall(function() pic.box:SetClipping(1) end) end
        return pic.box
    elseif t == "size" or t == "sp" then
        local sb = K.size(tree, nil, n.w, n.h)
        if P.lives then P.lives[#P.lives + 1] = {t = "size", w = sb, w_ = n.w, h_ = n.h, n = n} end
        if n.clip then pcall(function() sb:SetClipping(1) end) end
        if n.minw then sb:SetMinDesiredWidth(n.minw + 0.0) end
        if n.minh then sb:SetMinDesiredHeight(n.minh + 0.0) end
        if n.maxw then sb:SetMaxDesiredWidth(n.maxw + 0.0) end
        if n.c then
            local room = P.room
            P.room = n.h or room               -- (a list in it is no taller: LATER.cut)
            local cw = build(P, n.c)
            P.room = room
            if cw then sb:SetContent(cw) end
        end
        return sb
    elseif t == "scroll" then
        local sc = K.new("ScrollBox", tree)
        pcall(function() sc:SetScrollBarVisibility(n.bar == false and 1 or 0) end)
        -- the bar always there (its room kept): a list just made doesn't know its height yet, so the engine hid the bar
        -- for its first 2-3 frames and the page shook right by the bar's width at every redraw (the user, 24 Nov 2026;
        -- seen in screen captures: 3-5 px for ~30 ms, the bar gone in exactly those frames)
        if n.bar ~= false then
            if not pcall(function() sc:SetAlwaysShowScrollbar(true) end) then
                pcall(function() sc.AlwaysShowScrollbar = true end)
            end
        end
        -- the wheel's / pad's arrows move the focus down a list: the list follows it (EScrollWhenFocusChanges
        -- InstantScroll; the user, 21 Nov 2026)
        pcall(function() sc:SetScrollWhenFocusChanges(1) end)
        if not pcall(function() sc:SetWheelScrollMultiplier(LATER.WHEEL) end) then
            pcall(function() sc.WheelScrollMultiplier = LATER.WHEEL end)
        end
        -- a thin, dark bar, not the engine's wide white one (a review, 22 Nov 2026); each part on its own: never an error
        if not pcall(function() sc:SetScrollbarThickness({X = 4.0, Y = 4.0}) end) then
            pcall(function() sc.ScrollbarThickness = {X = 4.0, Y = 4.0} end)
        end
        pcall(function()
            local bs = sc.WidgetBarStyle
            local tint = K.slate(K.lin("3A3A44"))
            for _, k in ipairs({"NormalThumbImage", "HoveredThumbImage", "DraggedThumbImage"}) do
                pcall(function() bs[k].TintColor = tint end)
            end
            sc:SetWidgetBarStyle(bs)
        end)
        local room, kids = P.room, n.c or {}
        P.room = nil
        local cut = LATER.cut(P, n, room)
        local g, gi = P.g, P.gi                          -- (the list this one is in, if any)
        P.g = P.groups and LATER.group(P, sc, kids, room) or nil
        local mine = P.g
        for i = 1, cut and cut - 1 or #kids do
            P.gi = mine and mine.h and i or nil
            local cw = build(P, kids[i])
            if cw then place("scroll", sc, cw, kids[i]) end
        end
        P.room, P.g, P.gi = room, g, gi
        if cut then P.later[#P.later + 1] = {sc = sc, kids = kids, i = cut, g = mine} end
        if n.id then P.scrolls[n.id] = sc end
        if n.bottom then                                 -- (a chat: kept at its newest line, at the bottom)
            P.bottoms = P.bottoms or {}
            P.bottoms[#P.bottoms + 1] = sc
        end
        return sc
    elseif t == "edit" then
        -- a box to type in: the game's font; its words go to the app when Enter is pressed or the box is left
        local et = K.new(n.multi and "MultiLineEditableText" or "EditableText", tree)
        pcall(function()
            local st = et.WidgetStyle
            local fi = st.Font
            local fo = StaticFindObject(K.FONT)
            if fo and fo:IsValid() then fi.FontObject = fo end
            fi.Size = n.sz or 18
            fi.TypefaceFontName = FName("Medium")
            st.ColorAndOpacity = K.slate(K.lin(n.fg or "F4F4F5"))
            et:SetFont(fi)
        end)
        pcall(function() et:SetText(FText(n.s or "")) end)
        if n.hint and n.hint ~= "" then pcall(function() et:SetHintText(FText(n.hint)) end) end
        P.edits[#P.edits + 1] = {w = et, id = n.id, had = false, after = #P.buttons, n = n}
        if n.w or n.h then return K.size(tree, et, n.w, n.h) end
        return et
    elseif t == "btn" then
        local btn = K.new("Button", tree)
        local st = btn.WidgetStyle
        for _, k in ipairs({"Normal", "Hovered", "Pressed", "Disabled"}) do st[k].DrawAs = 0 end
        st.NormalPadding = K.pad(0)
        st.PressedPadding = K.pad(0)
        btn:SetStyle(st)
        local b = K.panel(tree, {fill = n.bg or "-", alpha = n.a, radius = n.r, outline = n.ol, outline_w = n.olw,
                                 pad = type(n.p) == "table" and n.p or (n.p and {n.p, n.p, n.p, n.p}) or nil})
        -- its words in its middle; what it holds otherwise (a list's row, a tile) across all of it (cal: as asked)
        b:SetHorizontalAlignment(align(n.cal or (n.s and "c" or "f"), 2))
        b:SetVerticalAlignment(n.s and 2 or 0)
        local texts = {}
        local cw
        if n.s then                          -- (a plain button: its words)
            cw = text_widget(P, {s = n.s, sz = n.sz or 18, f = n.f or "semi", fg = n.fg or "F4F4F5", sp = n.sp}, n)
            texts[1] = cw
        else
            cw = build(P, n.c)
        end
        if cw then b:SetContent(cw) end
        -- the panel across the whole button: its place in the button (a ButtonSlot) centres it by default
        local bs = btn:SetContent(b)
        pcall(function()
            bs = (bs and bs:IsValid()) and bs or b.Slot
            bs:SetPadding(K.pad(0))
            bs:SetHorizontalAlignment(0)
            bs:SetVerticalAlignment(0)
        end)
        P.buttons[#P.buttons + 1] = {btn = btn, box = b, id = n.id, fid = n.fid, foc = n.foc, look = 0,
                                     bg = n.bg or "-", a = n.a, hov = n.hov or n.bg or "-",
                                     fg = n.fg or "F4F4F5", hfg = n.hfg, texts = texts, hover = false, pressed = false, n = n}
        LATER.add(P, P.buttons[#P.buttons])
        if n.w or n.h then return K.size(tree, btn, n.w, n.h) end
        return btn
    end
    return nil
end

local function make_page(data, offsets)            -- (offsets: how far each list is scrolled, by id)
    local gi = UEHelpers.GetGameInstance()
    if not (gi and gi:IsValid()) then return nil end
    local w = K.new("UserWidget", gi)
    local tree = K.new("WidgetTree", w)
    w.WidgetTree = tree
    local canvas = K.new("CanvasPanel", tree)
    tree.RootWidget = canvas
    w:AddToViewport(Z)
    local P = {w = w, tree = tree, canvas = canvas, buttons = {}, scrolls = {}, edits = {}, texts = {}, lives = {}, groups = {{list = {}, at = {}}},
               later = {}, of = data, offsets = offsets, asked = data.dialog ~= nil}
    P.top = P.groups[1]
    -- the backdrop: the game's scene behind, darkened and blurred
    local blur = K.new("BackgroundBlur", tree)
    pcall(function() blur:SetBlurStrength(8.0) end)
    local bs = canvas:AddChildToCanvas(blur)
    bs:SetAnchors({Minimum = {X = 0.0, Y = 0.0}, Maximum = {X = 1.0, Y = 1.0}})
    bs:SetOffsets({Left = 0.0, Top = 0.0, Right = 0.0, Bottom = 0.0})
    local dark = K.panel(tree, {fill = "07070A", alpha = 0.78})
    blur:SetContent(dark)
    -- the page, across the middle 16:9 (and no wider than 1920 units on a wide screen)
    local body = build(P, data.page)
    if body then
        local holder = K.size(tree, body, nil, nil)
        holder:SetMaxDesiredWidth(1920.0)
        local hs = canvas:AddChildToCanvas(holder)
        hs:SetAnchors({Minimum = {X = 0.5, Y = 0.0}, Maximum = {X = 0.5, Y = 1.0}})
        hs:SetAlignment({X = 0.5, Y = 0.0})
        hs:SetOffsets({Left = 0.0, Top = 40.0, Right = 1840.0, Bottom = 40.0})
    end
    -- a question over it all (DRIVE's: the game restarts into that daily)
    if data.dialog then
        -- (the page's own buttons out of the arrows' reach meanwhile: only the question's: a review, 21 Nov 2026)
        for _, b in ipairs(P.buttons) do pcall(function() b.btn:SetIsFocusable(false) end) end
        P.behind = #P.buttons
        local veil = K.panel(tree, {fill = "000000", alpha = 0.6})
        local vs = canvas:AddChildToCanvas(veil)
        vs:SetAnchors({Minimum = {X = 0.0, Y = 0.0}, Maximum = {X = 1.0, Y = 1.0}})
        vs:SetOffsets({Left = 0.0, Top = 0.0, Right = 0.0, Bottom = 0.0})
        veil:SetHorizontalAlignment(2)
        veil:SetVerticalAlignment(2)
        local dw = build(P, data.dialog)
        if dw then veil:SetContent(dw) end
    end
    w:SetVisibility(K.SELF_HIT)
    if not P.later[1] then P.later = nil end
    return P
end
M._make_page = make_page                                 -- (tests: test_mod_longlist.lua)

-- WATCH's broadcast (0.2, the app's ig_watch.py): drawn over the stage from data.overlay, never taking a click or a key,
-- no backdrop; its words set in place when only they change (a clock ticking), made again otherwise.
local ov = nil             -- {w, tree, texts, buttons, scrolls, edits, shape, k}

-- The broadcast's size for this screen: its panels are laid out in 1080-tall units, so on a narrower screen than 21:9
-- they take more of its width (the user's players at 16:9, 27 Nov 2026: "a bit too big compared to the screen").
-- Full size from 21:9 up, smaller with a narrower screen, never under 80 %. Triple screens (one picture 4:1 or wider:
-- three 4:3 / 16:10 / 16:9 / 21:9 screens) get it on the middle screen alone (a triple-screen player, 29 Nov 2026: the
-- co-driver's notes were on the right-hand screen, a 90° turn of the head away). -> k, the area's {w, h} in units, the
-- area's left edge x (0, or a third of the picture)
local WLL = nil
local function ov_scale()
    local k, w, h, x = 1.0, 1920.0, 1080.0, 0.0
    pcall(function()
        if not (WLL and WLL:IsValid()) then WLL = StaticFindObject("/Script/UMG.Default__WidgetLayoutLibrary") end
        local world = UEHelpers.GetWorld()
        local size, sc = WLL:GetViewportSize(world), WLL:GetViewportScale(world)
        if size and sc and sc > 0 and size.X > 0 and size.Y > 0 then
            w, h = size.X / sc, size.Y / sc
            if w / h >= 3.9 then x, w = w / 3.0, w / 3.0 end
            k = math.max(0.8, math.min(1.0, (w / h) / (21 / 9)))
        end
    end)
    return k, w, h, x
end

local function drop_overlay()
    if ov and ov.w and ov.w:IsValid() then ov.w:RemoveFromParent() end
    ov = nil
end

-- the screen in the overlay's units, told to the app when it changes (the school's free drive lines its clock up with
-- the game's own timer block, in the middle 16:9: ig_roam.py; the user, 17 Dec 2026)
local screen_said, screen_at = nil, -1e9
local function screen_tell(t)
    if t - screen_at < 2.0 then return end
    screen_at = t
    local k, sw, shh, sx = ov_scale()
    local s = string.format("%.0f %.0f %.3f %.0f", sw, shh, k, sx)
    if s ~= screen_said then
        screen_said = s
        tell("screen", s)
    end
end

local function overlay(node)
    if type(node) ~= "table" then
        if ov then drop_overlay() end
        return
    end
    local sh = table.concat(shape(node, {}))
    local k, sw, shh, sx = ov_scale()
    if ov and ov.shape == sh and ov.k == k and ov.sx == sx and ov.w:IsValid() and ov.w:IsInViewport() then
        local words = texts_of(node, {})
        if #words == #ov.texts and set_lives(ov, node) then
            for i, s in ipairs(words) do
                local x = ov.texts[i]
                if x.s ~= s then
                    x.s = s
                    pcall(function() x.w:SetText(FText(s)) end)
                end
            end
            return
        end
    end
    drop_overlay()
    local gi = UEHelpers.GetGameInstance()
    if not (gi and gi:IsValid()) then return end
    local w = K.new("UserWidget", gi)
    local tree = K.new("WidgetTree", w)
    w.WidgetTree = tree
    local canvas = K.new("CanvasPanel", tree)
    tree.RootWidget = canvas
    w:AddToViewport(Z - 10)
    local P = {w = w, tree = tree, canvas = canvas, buttons = {}, scrolls = {}, edits = {}, texts = {}, lives = {}}
    local body = build(P, node)
    if body then
        local s = canvas:AddChildToCanvas(body)
        if k < 1.0 or sx > 0 then
            -- laid out over a screen 1/k as big, then drawn k as big from the top left: the same layout, smaller (on
            -- triple screens: over the middle screen, from its top left)
            s:SetAnchors({Minimum = {X = 0.0, Y = 0.0}, Maximum = {X = 0.0, Y = 0.0}})
            s:SetAlignment({X = 0.0, Y = 0.0})
            s:SetPosition({X = sx + 36.0, Y = 30.0})
            s:SetSize({X = (sw - 72.0) / k, Y = (shh - 60.0) / k})
            body:SetRenderTransformPivot({X = 0.0, Y = 0.0})
            body:SetRenderScale({X = k, Y = k})
        else
            s:SetAnchors({Minimum = {X = 0.0, Y = 0.0}, Maximum = {X = 1.0, Y = 1.0}})
            s:SetOffsets({Left = 36.0, Top = 30.0, Right = 36.0, Bottom = 30.0})
        end
    end
    -- (with a button in it, RANKED's chat: the mouse reaches it; anything else over the stage never takes a click)
    w:SetVisibility(#P.buttons > 0 and K.SELF_HIT or K.NOT_HIT)
    P.shape, P.k, P.sx = sh, k, sx
    ov = P
end

local function drop_page()
    if page and page.w and page.w:IsValid() then page.w:RemoveFromParent() end
    page = nil
end

-- RANKED's chat on the stage (the app's ig_chat.py, 22 Nov 2026): T opens a box to write a line, the keyboard the
-- box's alone meanwhile (the game's input to the UI: the car isn't driven by the letters typed); Enter sends it, Esc
-- puts it away. Only while the app says the chat is on the stage (data.chat).
local chatbox = nil      -- {w, e (the EditableText), had (it had the keyboard), esc_t}

-- HOLD: a box being typed in keeps the keyboard until the driver leaves it: Enter, Esc or a click. The game takes the
-- keyboard to its own menu whenever that refreshes (the results screen, the main menu), and the box took that for "done"
-- and went, a few words typed (NemethR, 25 Dec 2026: "[F9] You write a word [F9] another word"). Taken so, it is put
-- back, the same box, its words and its cursor as they were.
local HOLD = {
    LEFT_S = 0.4,             -- (Enter / Esc / a click seen this long ago at most: the driver left it)
    LOOK_S = 0.06,            -- (the key may be seen a frame or two after the keyboard went: waited for)
    MAX = 12, IN_S = 10.0,    -- (taken this often in this long: let go, never a tug of war with the game)
    GONE_S = 2.0,             -- (the app's interview missing this long: over; less, a refresh: the box stays)
    left_t = -1e9,
}
function HOLD.left(t) HOLD.left_t = t end
-- e: the box's own table, its keyboard gone now. -> "left" (the driver's doing), "wait" (not known yet), "back" (the
-- game's: put it back)
function HOLD.why(e, t)
    if not (rawget(_G, "ACRDAILY_APPKEYS") and rawget(_G, "ACRDAILY_APPCLICK_ON")) then return "left" end   -- (no keys heard)
    if t - HOLD.left_t < HOLD.LEFT_S then e.lost_t = nil return "left" end
    if not e.lost_t then e.lost_t = t end
    if t - e.lost_t < HOLD.LOOK_S then return "wait" end
    e.lost_t = nil
    if t - (e.back_t or -1e9) > HOLD.IN_S then e.back_t, e.backs = t, 0 end
    e.backs = e.backs + 1
    return e.backs > HOLD.MAX and "left" or "back"
end
-- the interview the box writes for, up now or not: -> is the box still wanted
function HOLD.wanted(e, up, t)
    if up then e.gone_t = nil return true end
    e.gone_t = e.gone_t or t
    return t - e.gone_t < HOLD.GONE_S
end
-- (HOLD ends)
local function chat_input(pc, ui)
    pcall(function()
        local wbl = StaticFindObject("/Script/UMG.Default__WidgetBlueprintLibrary")
        if ui then
            wbl:SetInputMode_UIOnlyEx(pc, ui, 0, false)
        else
            wbl:SetInputMode_GameOnly(pc, false)
        end
    end)
end

-- The same box writes the post-race interview's line on the stage (the app's questionnaire.py, its TYPE button: the
-- user, 1 Dec 2026, "Design such a window also in the results menu"): its words go to the app as the pages' own box's
-- ("text quiz.words ..."), and are kept when the box goes for any reason (a level loading took them before).
-- (a box being typed in on a stage: %APPDATA%\ACR Daily\typing.on is there meanwhile, for other mods to leave the
-- keys alone: SAPPORO TEINE RALLY SCHOOL's Esc opened its menu as the chat's Esc put the box away, 17 Dec 2026)
local TYPING_FLAG = DIR .. "typing.on"
local function typing_flag(on)
    if on then
        local f = io.open(TYPING_FLAG, "w")
        if f then f:write("1") f:close() end
    else
        os.remove(TYPING_FLAG)
    end
end
typing_flag(false)                                     -- (one left by a game that closed while typing)

local function chat_close(t)
    typing_flag(false)
    if chatbox and chatbox.target == "quiz" then
        local ok, words = pcall(function() return chatbox.e:GetText():ToString() end)
        if ok and words then tell("text", "quiz.words " .. words) end
    end
    local was = chatbox and chatbox.target
    if chatbox and chatbox.w and chatbox.w:IsValid() then chatbox.w:RemoveFromParent() end
    chatbox = nil
    chat_input(UEHelpers.GetPlayerController(), nil)
    if was ~= "quiz" then tell("chatkey", "idle") end
end

-- at: {x, y, w} in the viewport's units, where the box goes (the interview's line: over its own row in the panel, the
-- user, 4 Dec 2026: "the typing window is far below, not inside the post race interview"); nil: the chat's place
local function chat_open(t, target, words, hint, at, up)
    local gi = UEHelpers.GetGameInstance()
    if not (gi and gi:IsValid()) then return end
    local w = K.new("UserWidget", gi)
    local tree = K.new("WidgetTree", w)
    w.WidgetTree = tree
    local canvas = K.new("CanvasPanel", tree)
    tree.RootWidget = canvas
    w:AddToViewport(Z + 20)
    local P = {w = w, tree = tree, canvas = canvas, buttons = {}, scrolls = {}, edits = {}, texts = {}, lives = {}}
    local body = build(P, {t = "box", bg = "0A1428", a = 0.94, p = {14, 10, 14, 10}, ol = "FF2D3A", olw = 2,
                           c = {t = "size", w = at and at.w or 492, c = {t = "edit", id = target or "chat", s = words or "",
                                                          sz = 17, hint = hint or "Write to the others, Enter to send"}}})
    if not body then w:RemoveFromParent() return end
    local s = canvas:AddChildToCanvas(body)
    s:SetAutoSize(true)
    if at then
        s:SetAnchors({Minimum = {X = 0.0, Y = 0.0}, Maximum = {X = 0.0, Y = 0.0}})
        s:SetAlignment({X = 0.0, Y = 0.0})
        s:SetPosition({X = at.x, Y = at.y})
    else
        s:SetAnchors({Minimum = {X = 0.0, Y = 1.0}, Maximum = {X = 0.0, Y = 1.0}})
        s:SetAlignment({X = 0.0, Y = 1.0})
        local _k, _w, _h, sx = ov_scale()                 -- (triple screens: on the middle one, as the overlay)
        s:SetPosition({X = sx + 36.0, Y = -(tonumber(up) or 250.0)})   -- (up: the app's chat_up, the school's)
    end
    local e = P.edits[1]
    if not e then w:RemoveFromParent() return end
    chatbox = {w = w, e = e.w, had = false, t = t, target = target, words = words or ""}
    HOLD.left_t = -1e9                                 -- (the click on TYPE that opened it isn't one that leaves it)
    typing_flag(true)
    pcall(function() w:SetIsFocusable(true) end)
    chat_input(UEHelpers.GetPlayerController(), e.w)
    pcall(function() e.w:SetKeyboardFocus() end)
    if target ~= "quiz" then tell("chatkey", "typing") end
end

-- Is the mouse over that widget now? (the user, 28 Nov 2026: a click on the chat didn't open it. On a stage the game
-- keeps the mouse for itself, so the button under it may never hear the click: the click is caught as a key instead)
local SBL, WLL = nil, nil
local function mouse_over(w)
    -- (the game's own word, for a widget whose root lets the mouse through to it: K.SELF_HIT. Where a widget is can't be
    -- asked: a geometry comes back empty from the game, so its place and size were 0 and nothing was ever under the mouse)
    local ok, hit = pcall(function() return w:IsHovered() end)
    return ok and hit == true
end

-- Where the interview's typed line sits in its panel, for the box over it: left of its TYPE / EDIT button (the app's
-- questionnaire.py: the line's box 400 wide, then 8, then the button; both drawn k as big) -> {x, y, w}, or nil
local function quiz_anchor()
    if not (ov and ov.w and ov.w:IsValid()) then return nil end
    for _, b in ipairs(ov.buttons or {}) do
        if b.id == "quiz:type" and b.btn and b.btn:IsValid() then
            local at = nil
            pcall(function()
                if not (SBL and SBL:IsValid()) then SBL = StaticFindObject("/Script/UMG.Default__SlateBlueprintLibrary") end
                if not (WLL and WLL:IsValid()) then WLL = StaticFindObject("/Script/UMG.Default__WidgetLayoutLibrary") end
                local p = SBL:LocalToAbsolute(b.btn:GetCachedGeometry(), {X = 0.0, Y = 0.0})
                local sc = WLL:GetViewportScale(UEHelpers.GetWorld())
                local k = ov.k or 1.0
                if p and sc and sc > 0 and p.X > 0 and p.Y > 0 then
                    at = {x = p.X / sc - 408.0 * k, y = p.Y / sc - 6.0, w = math.max(280.0, 400.0 * k - 28.0)}
                end
            end)
            return at
        end
    end
    return nil
end

-- stay: over the stage still, no page or PAUSE menu up (the interview may be missing from one state of the app's: HOLD)
local function chat_tick(t, key, on_stage, quiz_on, up, stay)
    if chatbox then
        local alive = chatbox.target ~= "quiz" and on_stage
        if chatbox.target == "quiz" then alive = stay and HOLD.wanted(chatbox, quiz_on, t) end
        if not alive or not (chatbox.w and chatbox.w:IsValid()) then chat_close(t) return end
        if key == "ESCAPE" then
            chatbox.esc_t = t
            if not chatbox.had then chat_close(t) return end
        end
        local f = false
        pcall(function() f = chatbox.e:HasKeyboardFocus() end)
        if f then
            chatbox.had, chatbox.lost_t = true, nil
            if chatbox.target == "quiz" and frame % 15 == 0 then   -- (its words, for a level loading over it: new_world)
                local ok, words = pcall(function() return chatbox.e:GetText():ToString() end)
                if ok and words then chatbox.words = words end
            end
        end
        local why = chatbox.had and not f and HOLD.why(chatbox, t) or nil
        if why == "back" then                           -- (the game took the keyboard: the box has it again)
            chat_input(UEHelpers.GetPlayerController(), chatbox.e)
            pcall(function() chatbox.e:SetKeyboardFocus() end)
        elseif why == "left" then                       -- (Enter, or the box left: sent unless Esc left it)
            if chatbox.target ~= "quiz" and not (chatbox.esc_t and t - chatbox.esc_t < 0.4) then
                local ok, words = pcall(function() return chatbox.e:GetText():ToString() end)
                if ok and words and words:gsub("%s", "") ~= "" then tell("chat", words) end
            end
            chat_close(t)                               -- (the interview's line: kept by chat_close, Esc or Enter)
        elseif not chatbox.had and t - chatbox.t > 1.0 then
            pcall(function() chatbox.e:SetKeyboardFocus() end)   -- (the keyboard not on it yet: once more)
        end
        return
    end
    if not on_stage then return end
    -- (a comment being typed in its card, hud.lua: its letters are its, T and Page Up / Down too; the user, 28 Nov 2026:
    -- a T in a comment opened the chat, which took the keyboard, and the comment went)
    if rawget(_G, "ACRDAILY_TYPING") then return end
    if key == "T" then
        chat_open(t, nil, nil, nil, nil, up)
    elseif key == "PAGE_UP" or key == "PAGE_DOWN" then
        tell("chatkey", key == "PAGE_UP" and "up" or "down")
    end
end

local function game_menu(on)
    -- the game's own menu put away while ours is on screen (none of its buttons under ours), and back
    -- (back on: the one put away, not another found meanwhile; put away: the live one, else the one the tile is on)
    local main = on and menu.hidden_main or main_menu() or (menu.main and menu.main:IsValid() and menu.main or nil)
    if main and main:IsValid() then
        if not on and not menu.main_vis then menu.main_vis = main:GetVisibility() end
        -- The game's menu is a CommonUI screen: while active, its own input (the wheel's / pad's Select, Back, tabs,
        -- and its navigation set-up) still worked under ours, hidden or not: a wheel's OK took testers to the game's
        -- own places, its tabs changed behind ours (25 Nov 2026). Deactivated while ours is up, as the game does when
        -- it covers it with a screen of its own, and active again after (checked in the game: it comes back on the
        -- same tab, the tile focused).
        if not on then pcall(function() if main:IsActivated() then main:DeactivateWidget() end end) end
        main:SetVisibility(on and (menu.main_vis or K.VISIBLE) or K.COLLAPSED)
        if on then pcall(function() if not main:IsActivated() then main:ActivateWidget() end end) end
        if on then menu.main_vis = nil end
        -- (and switched off: hidden, it still took the wheel's own presses, its Down / Select going through the game's
        -- menu behind ours: a stage loading, a leaderboard opening; the user, 22 Nov 2026)
        pcall(function() main:SetIsEnabled(on) end)
        menu.hidden_main = not on and main or nil
    end
end

-- The wheel's / pad's arrows (0.2, 21 Nov 2026): the app sends the arrow keys for them, but the wheel's own press
-- reaches the game too, and its hidden main menu takes the keyboard focus off the pages: the key then moved nothing.
-- So while the pages are on screen, the focus is put back on the last button of theirs that had it (focus_guard);
-- the wheel's Select clicks the focused button (cmd "press").
local show, focus_guard          -- (defined below: press_focused / the commands use them)
-- One press, one click: a wheel's or pad's OK can reach the pages twice, as the game's own press of the focused button
-- and as the app's cmd "press" a moment later; the second then clicked whatever the first had opened (testers, 25 Nov
-- 2026: "it moved them to some random places"). A click within ONE_PRESS_S of the last one is dropped.
local ONE_PRESS_S = 0.6
local click_t = -1e9
local function click_once(id)
    local t = os.clock()
    if t - click_t < ONE_PRESS_S then
        print("[ACRDailyApp] second click dropped: " .. tostring(id) .. "\n")
        return
    end
    click_t = t
    if id == "close" then show(false) else tell("click", id) end
end
local function press_focused()
    if not page then return end
    for _, b in ipairs(page.buttons) do
        if b.btn:IsValid() and b.btn:HasKeyboardFocus() and b.id then
            click_once(b.id)
            return
        end
    end
end

local function focus_on(id)
    -- the keyboard (and a game pad: the game's UI moves between focusable widgets) on the button with that id, or on
    -- the one the app names (data.focus: the tab on screen), or on the first -> whether one took it
    if not page then return false end
    local want = id or (state.data and state.data.focus)
    for _, e in ipairs(page.edits) do                    -- (a box to type in named: a question that wants words)
        if want and e.id == want and e.w:IsValid() then
            e.w:SetKeyboardFocus()
            return true
        end
    end
    local first = nil
    for _, b in ipairs(page.buttons) do
        if b.btn:IsValid() then
            first = first or b
            if want and (b.id == want or b.fid == want) then
                b.btn:SetKeyboardFocus()
                -- (its list scrolled to it: the app moves the wheel's focus itself now, ignav.py)
                for _, sc in pairs(page.scrolls) do
                    pcall(function() sc:ScrollWidgetIntoView(b.btn, false, 0, 24.0) end)
                end
                return true
            end
        end
    end
    if first and not id then
        first.btn:SetKeyboardFocus()
        return true
    end
    return false
end

local function focused_id()
    if not page then return nil end
    for _, b in ipairs(page.buttons) do
        if b.btn:IsValid() and b.btn:HasKeyboardFocus() then return b.id or b.fid end   -- (fid: a list's row)
    end
    return nil
end

local guard = {b = nil, page = nil, put_back = 0}
function focus_guard(t)
    -- Every frame the pages are up: the keyboard focus still on one of their buttons (or boxes)? The one that had it is
    -- looked at first (one call); lost, the others; none has it (the game's hidden menu took it: a wheel's or pad's own
    -- press reaches the game too), it is put back on the one that had it, else on what the app names.
    if guard.page ~= page then guard.b, guard.page = nil, page end
    local b = guard.b
    if b and b.btn:IsValid() and b.btn:HasKeyboardFocus() then return end
    for _, x in ipairs(page.buttons) do
        if x.btn:IsValid() and x.btn:HasKeyboardFocus() then guard.b = x return end
    end
    for _, e in ipairs(page.edits) do
        if e.w:IsValid() and e.w:HasKeyboardFocus() then return end
    end
    guard.put_back = guard.put_back + 1
    if guard.put_back <= 5 or guard.put_back % 50 == 0 then
        print(string.format("[ACRDailyApp] focus put back on the pages (%d)\n", guard.put_back))
    end
    if b and b.btn:IsValid() then
        b.btn:SetKeyboardFocus()
        if b.btn:HasKeyboardFocus() then return end
    end
    focus_on(nil)
end

function show(on)               -- (the local declared above)
    if on == shown then return end
    shown = on
    if on then
        game_menu(false)
        if page then page.w:SetVisibility(K.SELF_HIT) end
        pcall(focus_on, nil)
        tell("open", "an")                     -- (an: this mod moves what a page gives a movement to, anim_add)
    else
        if page then page.w:SetVisibility(K.COLLAPSED) end
        game_menu(true)
        local ok, e = pcall(to_multiplayer)
        if not ok then print("[ACRDailyApp] to MULTIPLAYER: " .. tostring(e) .. "\n") end
        pcall(function()
            if menu.tile and menu.tile:IsValid() then menu.tile:SetKeyboardFocus() end
        end)
        menu.refocus_t = os.clock() + 0.25           -- (and again once the tab's switch has run: tick)
        tell("close")
    end
end

local function redraw()
    -- the app's pages, made again (a new rev): where each list was scrolled to kept. Only words changed: set in place.
    local ready = state.ready or {}
    local new_shape = ready.shape or shape_of(state.data)
    if page and same_shape(page.shape, new_shape) and page.w:IsValid() then
        if page.later then pcall(LATER.go, page, true) end   -- (its last rows first: M.tick waits for them, so rarely)
        local words = ready.words
        if not words then
            words = texts_of(state.data.page, {})
            texts_of(state.data.dialog, words)
        end
        if #words == #page.texts and set_lives(page, state.data.page, ready.lives) then
            for i, s in ipairs(words) do
                local x = page.texts[i]
                if x.s ~= s then
                    x.s = s
                    pcall(function() x.w:SetText(FText(s)) end)
                end
            end
            return
        end
    end
    if page and DEV_LOG then                        -- (testing: what made a page be drawn again, app-dev.on)
        local a, b = table.concat(page.shape or {}), table.concat(new_shape)
        local i = 1
        while i <= #a and a:byte(i) == b:byte(i) do i = i + 1 end
        log("redraw: page made again; changed at %d: %s  ->  %s", i, a:sub(math.max(1, i - 80), i + 60),
            b:sub(math.max(1, i - 80), i + 60))
    end
    local offsets = {}
    if page then
        for id, sc in pairs(page.scrolls) do
            local ok, o = pcall(function() return sc:GetScrollOffset() end)
            if ok then offsets[id] = o end
        end
    end
    local had = nil
    if shown then pcall(function() had = focused_id() end) end
    drop_page()
    page = make_page(state.data, offsets)
    if not page then return end
    page.shape = new_shape
    local dialog = state.data.dialog ~= nil
    if shown then          -- (the keyboard where it was: the same button, if still there; a question come or gone: on
        pcall(function()   -- what the app names, its button or the tab)
            if had and page.later and dialog == menu.had_dialog and state.data.focus == menu.focus_hint and not focus_on(had) then
                LATER.go(page, true)                    -- (on a row further down: the list whole, as before)
            end
            if dialog ~= menu.had_dialog or state.data.focus ~= menu.focus_hint or not (had and focus_on(had)) then
                focus_on(nil)                           -- (a question come or gone, another tab: on what the app names)
            end
        end)
    end
    menu.had_dialog = dialog
    menu.focus_hint = state.data.focus
    if next(offsets) or page.bottoms then pcall(function() page.w:ForceLayoutPrepass() end) end
    for id, o in pairs(offsets) do
        local sc = page.scrolls[id]
        if sc then pcall(function() sc:SetScrollOffset(o) end) end
    end
    for _, sc in ipairs(page.bottoms or {}) do pcall(function() sc:ScrollToEnd() end) end
    -- (and again for a few frames: a list just made has no height yet, so the first set can be cut to the top, the
    -- page jumping up when a car was picked, the user 22 Nov 2026)
    if next(offsets) or page.bottoms then page.keep = {offsets = offsets, n = 6} end
    page.w:SetVisibility(shown and K.SELF_HIT or K.COLLAPSED)
    if shown and page.anims then pcall(anim_tick, page, menu.now or os.clock()) end   -- (its first look is where it starts)
end

local function keep_scrolls()
    local k = page and page.keep
    if not k then return end
    k.n = k.n - 1
    local bottom = {}
    for _, sc in ipairs(page.bottoms or {}) do
        bottom[sc] = true
        pcall(function() sc:ScrollToEnd() end)
    end
    for id, o in pairs(k.offsets) do
        local sc = page.scrolls[id]
        if sc and not bottom[sc] then
            pcall(function()
                if math.abs(sc:GetScrollOffset() - o) > 0.5 then sc:SetScrollOffset(o) end
            end)
        end
    end
    if k.n <= 0 then page.keep = nil end
end

-- One highlight at a time (the user, 22 Nov 2026: "2 highlighted tiles, one with mouse and one with controller"): the
-- mouse's hover look only while the mouse is the one in use (it moved since the keys / wheel / pad last moved the
-- focus), and the focus follows the mouse onto the button it moves over.
local WLL = nil
local function mouse_moved()
    local ok, p = pcall(function()
        if not (WLL and WLL:IsValid()) then WLL = StaticFindObject("/Script/UMG.Default__WidgetLayoutLibrary") end
        return WLL:GetMousePositionOnPlatform()
    end)
    if not (ok and p) then return false end
    local moved = menu.mx ~= nil and (math.abs(p.X - menu.mx) + math.abs(p.Y - menu.my)) > 2
    menu.mx, menu.my = p.X, p.Y
    return moved
end

local function one_highlight(near)
    if mouse_moved() then
        menu.mouse_on = true
        for _, b in ipairs(near) do                        -- (the focus onto what the mouse is over: Enter acts on it)
            if b.btn:IsValid() and b.btn:IsHovered() then
                if not b.btn:HasKeyboardFocus() then
                    pcall(function() b.btn:SetKeyboardFocus() end)
                    page.f = b
                end
                break
            end
        end
    end
    local f = LATER.focused(page)
    if f ~= menu.last_focus then
        if f and not f.btn:IsHovered() then menu.mouse_on = false end   -- (moved by the keys / wheel / pad)
        menu.last_focus = f
    end
end

local function buttons(t)
    -- hover looks and clicks: a press let go over the button (or with the keyboard on it) is a click
    if not page then return end
    local poll_all = frame % 3 == 0
    local near = page.lit or {}
    if poll_all then
        local was = LATER.focused(page)
        near = LATER.near(page)
        pcall(one_highlight, near)
        if page.f ~= was then near[#near + 1] = page.f end   -- (moved onto the one under the mouse just now)
    end
    if frame % 6 == 0 then                               -- (where the keyboard / wheel / pad is: told to the app, which
        local b = LATER.focused(page)                    -- moves it across a page's columns: ingameapp.nav_tick)
        local f = b and (b.id or b.fid) or ""
        if f ~= menu.told_focus then menu.told_focus = f tell("focus", f) end
    end
    local lit = {}
    page.lit = lit
    for _, b in ipairs(near) do
        if b.btn:IsValid() then
            if poll_all or b.hover or b.pressed then
                -- under the mouse: its hover colour; the keyboard / wheel / pad on it: its focus colour (foc: a list's
                -- row, whose hover grey is its panel's own, showed nothing as the wheel went down it: 21 Nov 2026)
                local mouse = menu.mouse_on and b.btn:IsHovered()
                local kb = not mouse and b.btn:HasKeyboardFocus()
                local h = mouse or kb
                local look = mouse and 1 or (kb and 2 or 0)
                if look ~= b.look then
                    b.look = look
                    b.hover = h
                    b.box:SetBrushColor(K.lin(mouse and b.hov or (kb and (b.foc or b.hov)) or b.bg, b.a))
                    if b.hfg then
                        for _, tb in ipairs(b.texts) do tb:SetColorAndOpacity(K.slate(K.lin(h and b.hfg or b.fg))) end
                    end
                end
                local p = b.btn:IsPressed()
                if p ~= b.pressed then
                    if p and b.btn:IsHovered() then menu.mouse_on = true end   -- (a click: the mouse in use)
                    -- (let go over it with the mouse in use, or with the focus on it: a press "under the mouse" while
                    -- the wheel / pad was the one in use is not a click: CommonUI can press where the resting cursor is)
                    if b.pressed and not p and ((menu.mouse_on and b.btn:IsHovered()) or b.btn:HasKeyboardFocus())
                            and b.id then
                        click_once(b.id)
                    end
                    b.pressed = p
                end
            end
            if b.hover or b.pressed or b.look ~= 0 then lit[#lit + 1] = b end
        end
    end
end

local typing = {on = nil, esc_t = nil}     -- the box being typed in (nothing is drawn again meanwhile: its words
                                           -- would go), and when Esc was pressed in it (not sent)
local function edits(t)
    -- a box typed in, then left (Enter, a click elsewhere, Esc): its words to the app, unless Esc left it
    if not page then return end
    local now_on = nil
    for _, e in ipairs(page.edits) do
        if e.w:IsValid() then
            local f = e.w:HasKeyboardFocus()
            if f then now_on, e.lost_t = e, nil end
            local why = nil
            if e.had and not f then
                why = "left"                             -- (one of the page's buttons has it: the driver went there)
                local ours_ = false
                for _, b in ipairs(page.buttons) do
                    if b.btn:IsValid() and b.btn:HasKeyboardFocus() then ours_ = true break end
                end
                for _, o in ipairs(page.edits) do
                    if o ~= e and o.w:IsValid() and o.w:HasKeyboardFocus() then ours_ = true break end
                end
                if not ours_ then why = HOLD.why(e, t) end
            end
            if why == "back" then pcall(function() e.w:SetKeyboardFocus() end) end
            if why == "back" or why == "wait" then       -- (still the one typed in: HOLD)
                now_on, f = e, true
            elseif why == "left" then
                if not (typing.esc_t and t - typing.esc_t < 0.4) and e.id then
                    local ok, words = pcall(function() return e.w:GetText():ToString() end)
                    tell("text", e.id .. " " .. (ok and words or ""))
                end
                -- left by Enter / Esc, the keyboard nowhere: on the button after the box (FIND, SEND, OK), so the
                -- arrows and a wheel / pad go on working (a review, 21 Nov 2026)
                local any = false
                for _, b in ipairs(page.buttons) do
                    if b.btn:IsValid() and b.btn:HasKeyboardFocus() then any = true break end
                end
                local nb = page.buttons[(e.after or 0) + 1] or page.buttons[#page.buttons]
                if not any and nb and nb.btn:IsValid() then pcall(function() nb.btn:SetKeyboardFocus() end) end
            end
            e.had = f
        end
    end
    typing.on = now_on
end

local WBL_ = nil
local function let_go_of_keys()
    -- the keyboard out of a box being typed in (Esc): to the page's root, so the next Esc closes the pages
    pcall(function()
        if page and page.w:IsValid() then
            page.w:SetIsFocusable(true)
            page.w:SetKeyboardFocus()
        end
    end)
end

--- (this file about to be loaded again, testing: its pages away, the game's menu back; the tile is kept and taken over)
function M.unload()
    if shown then show(false) end
    pcall(GONE.drop)
    pcall(strip_drop, FLASH)
    drop_page()
    drop_overlay()                                       -- (WATCH's broadcast: not left behind by a dev reload)
    if chatbox then pcall(chat_close, os.clock()) end   -- (the chat's box too: one stayed on screen after a reload)
    if ev_f then ev_f:close() ev_f = nil end
end

-- ---------------------------------------------------------------------- a few words over the stage
-- node drawn at the top in the middle, S its holder ({P, key}); the same key: left as it is
local function strip_drop(S)
    local P = S.P
    S.P, S.key = nil, nil
    if P and P.w:IsValid() then P.w:RemoveFromParent() end
end
local function strip(S, key, node, low)
    if S.P and S.key == key and S.P.w:IsValid() and S.P.w:IsInViewport() then return end
    strip_drop(S)
    local P = K.root(Z + 30)
    if not P then return end
    P.buttons, P.scrolls, P.edits, P.texts, P.lives = {}, {}, {}, {}, {}
    local body = build(P, node)
    if not body then P.w:RemoveFromParent() return end
    if #P.buttons > 0 then                               -- (the mouse reaches its button, and only that: what is under the
        P.w:SetVisibility(K.SELF_HIT)                    -- rest of it, the results' tabs, still takes its clicks)
        body:SetVisibility(K.SELF_HIT)
        for _, b in ipairs(P.buttons) do pcall(function() b.btn:SetIsFocusable(false) end) end   -- (the keys stay the game's)
    end
    local s = P.canvas:AddChildToCanvas(body)
    local _k, w, h, x = ov_scale()                       -- (triple screens: on the middle one, as the overlay)
    s:SetAutoSize(true)
    s:SetAnchors({Minimum = {X = 0.0, Y = 0.0}, Maximum = {X = 0.0, Y = 0.0}})
    s:SetAlignment({X = 0.5, Y = 0.0})
    s:SetPosition({X = x + w / 2.0, Y = h * (low and 0.78 or 0.14)})
    S.P, S.key = P, key
end
-- the app's own few words (data.flash, there for as long as they are to be seen): the ghost cars' button pressed
local FLASH = {}
-- low (data.flashLow): over the game's own page, the results or a Service Park: under their menu, which is where the others
-- are (29 Dec 2026: "Repair it in CAR SERVICE" lay over CAR SERVICE)
local function flash(words, low)
    if type(words) == "string" and words ~= "" then
        strip(FLASH, words, {t = "box", bg = "0A1428", a = 0.88, r = 6, p = {20, 8, 20, 9},
                             c = {t = "txt", s = words, sz = 20, f = "bold", fg = "F4F4F5"}}, low)
    elseif FLASH.P then
        strip_drop(FLASH)
    end
end

-- ---------------------------------------------------------------------- the app gone on one of its stages
-- ACR Daily closed (or crashed) while the driver is on a stage it took the game to: said over the stage. Nothing did, and
-- a ranked rally's SS6 was driven on untimed (Kasp3rrr's, 25 Dec 2026). The words are the app's own, sent while it runs
-- (data.gone = {title, start, run, finish}, in its language); which one depends on where the run is:
--   start   the stage clock not running: the app open again before it does, the run counts. Stays up.
--   run     the clock running: the app takes no run it didn't see start. Up for RUN_S, then out of the driver's way, and
--           again past the finish line.
--   finish  the app went KEPT_S or more after the line: it kept the run and sends it when it is open again. Stays up.
-- Its X puts it away until the app has been back or the next stage loads; over the game's replay and Photo Mode it isn't
-- there at all (the user, 27 Dec 2026: "It looks bad for replay. Or if someone wants to ignore this warning").
local GONE = {
    AFTER_S = 8.0,            -- (past ALIVE_S, counted in frames seen: a level loading, or the app busy, is not it gone)
    RUN_S = 15.0,
    KEPT_S = 4.0,             -- (it takes the clock stopped a moment for the finish: judge.py)
    for_s = 0.0, at = nil, what = nil, since = 0.0, P = nil, key = nil, off = false,
}
function GONE.drop() strip_drop(GONE) end
-- a level loaded: its widget is gone with the old one, only forgotten (new_world); the next stage may still count
function GONE.new_world()
    GONE.P, GONE.key, GONE.what, GONE.off = nil, nil, nil, false
end
-- -> which of the words to show now, or nil. line: when the finish line was crossed (nil: not yet); clock: the stage
-- clock, s (0: not running); seen: when the app was last there
function GONE.say(t, line, clock, seen)
    local what = line and (seen >= line + GONE.KEPT_S and "finish" or "over") or clock > 0 and "run" or "start"
    if what ~= GONE.what then GONE.what, GONE.since = what, t end
    if what == "run" and t - GONE.since > GONE.RUN_S then return nil end
    return what == "over" and "run" or what
end
function GONE.show(title, line)
    strip(GONE, title .. "\n" .. line, {
        t = "box", bg = "0A1428", a = 0.94, r = 6, p = {22, 12, 22, 14}, ol = "FF2D3A", olw = 2,
        c = {t = "row", gap = 16, c = {
            {t = "col", gap = 2, c = {{t = "txt", s = title, sz = 22, f = "bold", fg = "FF5A64", al = "c"},
                                      {t = "txt", s = line, sz = 18, f = "semi", fg = "F4F4F5", al = "c"}}},
            {t = "btn", id = "gone:x", s = "×", sz = 20, f = "bold", fg = "F4F4F5", bg = "FFFFFF", a = 0.12, r = 4, w = 30, h = 30, va = "t"}}}})
end
-- its X (every frame; click: the left button went down, caught as a key): clicked?
function GONE.click(click)
    for _, b in ipairs(GONE.P and GONE.P.buttons or {}) do
        if b.id == "gone:x" and b.btn:IsValid() and (b.btn:IsPressed() == true or (click and mouse_over(b.btn))) then
            GONE.off = true
            GONE.drop()
            return
        end
    end
end
-- (looked at four times a second) mine: on a stage ACR DAILY took the game to; -> is it saying so
function GONE.tick(t, alive, mine, words)
    local dt = math.min(math.max(t - (GONE.at or t), 0.0), 1.0)
    GONE.at = t
    if alive then
        GONE.for_s, GONE.what, GONE.off = 0.0, nil, false
    elseif state.seq_t then                              -- (never there in this game: nothing of ours went away)
        GONE.for_s = GONE.for_s + dt
    end
    local line = nil
    if not alive and mine and type(words) == "table" and GONE.for_s >= GONE.AFTER_S and drive and drive.race_time then
        local f = rawget(_G, "ACRDAILY_FINISH")
        line = words[GONE.say(t, type(f) == "table" and f.at or nil, drive.race_time(), state.seq_t) or ""]
    end
    local game_page = rawget(_G, "ACRDAILY_GAME_PAGE")   -- (asked only with something to say: it can search for the page)
    if type(line) == "string" and type(words.title) == "string" and not GONE.off
            and not (type(game_page) == "function" and game_page(t)) then
        GONE.show(words.title, line)
    elseif GONE.P then
        GONE.drop()
    end
end
-- (GONE ends)

-- ---------------------------------------------------------------------- every frame
local world_at, world_name = nil, nil
-- The game taken to its stages by ACR DAILY: a DRIVE or CONTINUE done here, or the game started by the app with the
-- set-up in its save (data.own: when the app started it, taken in the first main menu of a game started just after).
-- Kept until the game's main menu is back from a stage, and told to main.lua (_G.ACRDAILY_OURS: in ingame-setup.txt):
-- a stage the player got to any other way doesn't count (the user, 21 Nov 2026: a Rally Weekend set up by hand with a
-- daily's settings must do nothing).
local ours = false
local watched = false             -- (a stage the game went to for WATCH: not ours, but ACR DAILY opens after it all the same)
local LOADED = os.time()
local own_used = nil
local ours_aids = nil             -- what that event asks of the driving aids ({abs, tc, start}, aids.lua), for as long
local function set_ours(v)
    ours = v
    _G.ACRDAILY_OURS = v
    if not v then ours_aids = nil end
end
set_ours(false)
local function drive_tell(what, rest)
    if what == "drive" and type(rest) == "string" then
        if rest:match("^%d+ ok") then set_ours(true)
        elseif rest:match("^%d+ error") and not rest:match(" busy$") then ours_aids = nil end    -- (not set up: the driver's own again)
    end
    tell(what, rest)
end
local function aids_asked(x) return type(x) == "table" and next(x) ~= nil and x or nil end
-- (the app's own "aids": a ranked session followed, in the game's menus too: its rally may be resumed there by hand)
local function aids_tick(t, alive, now)
    if not aids_mod then return end
    local want, more = ours_aids, alive and type(state.data) == "table" and aids_asked(state.data.aids) or nil
    if want and more then
        want = {}
        for _, x in ipairs({ours_aids, more}) do for k, v in pairs(x) do want[k] = v end end
    end
    aids_mod.tick(t, want or more, world_name, now)
end
local function new_world()
    -- A level loaded (a stage, or back to the menu): every widget kept from the old one is gone with it, and its
    -- memory may hold other objects now (still "valid" to IsValid). They are only forgotten, never touched again: the
    -- tile is made anew on MULTIPLAYER, the pages drawn anew when opened. (Touching them crashed the game on the way
    -- back from a stage, 20 Nov 2026.)
    local cmd_n = menu.cmd_n
    menu = {cmd_n = cmd_n}
    page = nil
    GONE.new_world()
    FLASH.P, FLASH.key = nil, nil
    ov = nil                                             -- (WATCH's broadcast: gone with the old level, made anew)
    if chatbox then                                      -- (a box typed in: gone with it too, the interview's words kept)
        if chatbox.target == "quiz" then tell("text", "quiz.words " .. (chatbox.words or ""))
        else tell("chatkey", "idle") end
        chatbox = nil
        typing_flag(false)
        chat_input(UEHelpers.GetPlayerController(), nil)
    end
    if shown then
        shown = false
        tell("close")
    end
    K.forget_textures()
end

-- (testing only: while %APPDATA%\ACR Daily\app-dev.on exists, a probe.lua put next to it is run once, then deleted)
local DEV_DIR = (os.getenv("APPDATA") or ".") .. "\\ACR Daily\\"
local function dev_probe()
    local flag = io.open(DEV_DIR .. "app-dev.on", "r")
    if not flag then return end
    flag:close()
    local pf = io.open(DEV_DIR .. "probe.lua", "r")
    if not pf then return end
    pf:close()
    local ok, e = pcall(dofile, DEV_DIR .. "probe.lua")
    os.remove(DEV_DIR .. "probe.lua")
    print("[PROBE] done " .. tostring(ok) .. " " .. tostring(e) .. "\n")
end

function M.tick(t)
    frame = frame + 1
    _G.ACRDAILY_MOUSE_BUSY = nil                         -- (said again below, every frame)
    local slow = rawget(_G, "SLOW")
    if frame % 30 == 0 and (DEV_LOG or not (slow and slow.moving)) then pcall(dev_probe) end   -- (no file opened while driving)
    local okw, wa, wname = pcall(function()
        local w = UEHelpers.GetWorld()
        if not (w and w:IsValid()) then return nil, nil end
        return w:GetAddress(), w:GetFullName()
    end)
    if not okw then wa, wname = nil, nil end
    if wa ~= world_at then
        if world_at ~= nil then new_world() end
        -- back in the game's main menu from a stage (GO TO MAIN MENU, QUIT): ACR DAILY opens, not the game's own menu
        -- (the user, 20 Nov 2026: "it should go to the ACR Daily app... let's be consistent")
        -- Only after a stage ACR DAILY took the game to (its DRIVE / CONTINUE here): the game's own modes (FREE
        -- PRACTICE...) go back to the game's menu as usual (21 Nov 2026).
        local to_menu = wname and wname:find("MainMenu", 1, true) ~= nil
        if to_menu and world_name and not world_name:find("MainMenu", 1, true) then
            if ours or watched then menu.open_on_menu = t end
            set_ours(false)
            watched = false
        end
        world_at, world_name = wa, wname
    end
    if not wa then return end                            -- (between levels: nothing to touch)
    -- the car at the finish line kept (drive.lua): whether the app is there or not at that moment
    if drive and drive.finish_tick then pcall(drive.finish_tick) end
    pcall(keep_scrolls)
    menu.now = t
    if page and page.later then                          -- (a long list's rows under the screen, a few a frame)
        local t_la = os.clock()
        local ok, e = pcall(LATER.go, page)
        if not ok then
            log("the rest of a page not made: %s", tostring(e))
            page.later = nil
        end
        note("page's rest", t_la)
    end
    if shown and page and page.anims then pcall(anim_tick, page, t) end
    if reading then read_on() elseif frame % 6 == 0 then poll_file(t) end
    local alive = app_alive(t)
    -- COPILOT (the app's copilot.py): a crew's stage on, the game's own co-driver off (main.lua codriver_off)
    _G.ACRDAILY_COPILOT = alive and type(state.data) == "table" and state.data.copilot == 1 or nil
    -- a league season's team budget: the Service Park's repair time its credits buy (drive.lua service_tick; the
    -- repairs used told back even when the app went away meanwhile)
    _G.ACRDAILY_SERVICE = alive and type(state.data) == "table" and type(state.data.service) == "table" and
                          state.data.service or nil
    if drive and drive.service_tick and frame % 6 == 3 then
        local ok, e = pcall(drive.service_tick, t, tell)
        if not ok then print("[ACRDailyApp] service: " .. tostring(e) .. "\n") end
    end
    -- an event locked to interior cockpit views (rules.camera == 'cockpit'): main.lua enforces + reports camera
    _G.ACRDAILY_COCKPIT_ONLY = alive and type(state.data) == "table" and state.data.cockpitOnly == 1 or nil
    local own = alive and type(state.data) == "table" and tonumber(state.data.own)
    if own and own ~= own_used and LOADED >= own - 5 and LOADED - own < 300 and
            world_name and world_name:find("MainMenu", 1, true) then
        own_used = own
        set_ours(true)
    end
    if ours and alive and own and own == own_used and world_name and world_name:find("MainMenu", 1, true) then
        ours_aids = aids_asked(state.data.ownAids) or ours_aids      -- (that set-up's, in the save: it has no DRIVE to say it)
    end
    aids_tick(t, alive)
    local key = rawget(_G, "ACRDAILY_APPKEY")
    _G.ACRDAILY_APPKEY = nil
    if key == "RETURN" or key == "ESCAPE" or rawget(_G, "ACRDAILY_APPCLICK") == true then HOLD.left(t) end
    local clicked = rawget(_G, "ACRDAILY_TILE_CLICKED")
    _G.ACRDAILY_TILE_CLICKED = nil

    -- the tile: on MULTIPLAYER while the app runs (made again after the menu is: a stage and back)
    if frame % 30 == 0 then
        if alive and world_name and world_name:find("MainMenu", 1, true) then
            pcall(tile_heal, t)
        end
        if tile_ok() then
            menu.sb:SetVisibility(alive and K.SELF_HIT or K.COLLAPSED)
        end
    end
    if tile_ok() and alive and t - (menu.made_t or t) > 0.3 then dress_tile(state.data.tile) end
    if menu.refocus_t and t >= menu.refocus_t then       -- (ACR DAILY closed: the tile focused once its tab is on)
        menu.refocus_t = nil
        if not shown and tile_ok() then pcall(function() menu.tile:SetKeyboardFocus() end) end
    end

    if not alive then                                    -- (nothing else of ours takes a click then)
        if GONE.P then pcall(GONE.click, rawget(_G, "ACRDAILY_APPCLICK") == true) end
        _G.ACRDAILY_APPCLICK = nil
    end
    if frame % 15 == 0 then
        local ok, e = pcall(GONE.tick, t, alive, ours and world_name ~= nil and not world_name:find("MainMenu", 1, true),
                            type(state.data) == "table" and state.data.gone or nil)
        if not ok then print("[ACRDailyApp] app gone: " .. tostring(e) .. "\n") end
    end
    if not alive then
        if shown then show(false) end
        if page then drop_page() end
        pcall(flash, nil)
        return
    end
    -- (a page still being made, and the new one the same but for its words: those set once it is all there)
    local waits = page and page.later and state.ready and same_shape(page.shape, state.ready.shape)
    if state.changed and not waits and not (shown and typing.on) then      -- (not while a box is typed in: drawn once it's left)
        state.changed = false
        if state.data.page == nil then
            -- (on a stage the app sends no page: none kept either, made anew in the menus: 21 Nov 2026)
            if page and not shown then drop_page() end
        elseif page or shown then
            local t_rd = os.clock()
            redraw()
            note(string.format("page drawn (%s)", tostring(state.data.focus)), t_rd)   -- (which page: #232)
        end
        if state.data.open and not shown and state.data.page ~= nil then
            if not page then redraw() end
            show(true)
        end
    end
    -- the app's commands, each done once (data.cmd = {n, do}): "close" (B on a game pad, the app reads the pad);
    -- "drive" (DRIVE: the set-up made in the running game and the game on to the Service Park, drive.lua)
    local cmd = state.data.cmd
    if type(cmd) == "table" and cmd.n ~= menu.cmd_n then
        local first = menu.cmd_n == nil                      -- (the first one seen was for an earlier opening)
        menu.cmd_n = cmd.n
        if not first and cmd["do"] == "close" and shown then show(false) end
        if not first and cmd["do"] == "select" and not shown then menu.select_t = t end   -- (the wheel's Select: below)
        if not first and cmd["do"] == "focus" and shown and type(cmd.id) == "string" then
            local ok, on = pcall(focus_on, cmd.id)
            if ok and not on and page and page.later then    -- (a row of a long list not made yet)
                pcall(LATER.go, page, true)
                pcall(focus_on, cmd.id)
            end
        end
        if not first and cmd["do"] == "press" and shown then
            pcall(focus_guard, t)                            -- (the focus back on the pages first, if the game took it)
            local ok, e = pcall(press_focused)
            if not ok then print("[ACRDailyApp] press: " .. tostring(e) .. "\n") end
        end
        if cmd["do"] == "liveries" and drive and drive.rescan_liveries then pcall(drive.rescan_liveries) end
        -- "quit": the game closed the engine's own way (COMMUNITY: a stage installed with the game closed, then it
        -- starts again; a window's close message only opened the game's "quit?" question, and nothing happened, a
        -- driver 24 Nov 2026)
        if not first and cmd["do"] == "quit" then
            pcall(function()
                local ksl = StaticFindObject("/Script/Engine.Default__KismetSystemLibrary")
                ksl:QuitGame(UEHelpers.GetWorld(), UEHelpers.GetPlayerController(), 0, false)
            end)
        end
        -- "menu": back to the game's main menu from a stage (a crew's co-driver whose host left: the app's copilot.py)
        if not first and cmd["do"] == "menu" and drive and drive.to_menu then
            local ok, e = pcall(drive.to_menu)
            if not ok then print("[ACRDailyApp] menu: " .. tostring(e) .. "\n") end
        end
        -- "nextstage": the stage ended and NEXT STAGE pressed, the game straight on to the rally's next stage (TV's move
        -- between the dailies, a ranked event's next stage: drive.next_stage)
        if not first and cmd["do"] == "nextstage" and drive and drive.next_stage then
            local ok, e = pcall(drive.next_stage)
            if not ok then print("[ACRDailyApp] nextstage: " .. tostring(e) .. "\n") end
        end
        -- "readsetup" / "putsetup": the car's setup read from the game, or a shared one put on it (SETUPS: drive.lua
        -- read_setup / put_setup, the answer in ingame-carsetup.json)
        if not first and cmd["do"] == "readsetup" and drive and drive.read_setup then
            local ok, e = pcall(drive.read_setup, cmd.n)
            if not ok then print("[ACRDailyApp] setup: " .. tostring(e) .. "\n") end
        end
        if not first and cmd["do"] == "putsetup" and drive and drive.put_setup and type(cmd.setup) == "table" then
            local ok, e = pcall(drive.put_setup, cmd.n, cmd.setup)
            if not ok then print("[ACRDailyApp] setup: " .. tostring(e) .. "\n") end
        end
        -- "school": PRACTICE > SCHOOL (the app's school.py): the pages away and the school's own card (uzu's
        -- SapporoTeineRallySchool mod, its MenuButtonId "UZUSchool", on the game's PROFILE page) pressed as a click: its
        -- hook on HandleButtonClicked opens its entry picker, whose START takes the game to the school. Answer:
        -- "school <n> ok" / "school <n> error <why>" (no card: not installed, or not in the main menu)
        if not first and cmd["do"] == "school" then
            -- (found by its id, or by its words: its id is set in a pcall the game can refuse, and in the game 17 Dec
            -- 2026 no card had it; the school knows its card by its full name)
            local want = type(cmd.id) == "string" and cmd.id or "UZUSchool"
            local label = type(cmd.label) == "string" and cmd.label or "SAPPORO TEINE RALLY SCHOOL"
            local ok, e = pcall(function()
                local hit, seen = nil, {}
                for _, b in ipairs(FindAllOf("WB_MainMenuListButton_C") or {}) do
                    local okn, n = pcall(function() return b:GetFullName() end)
                    if okn and b:IsValid() and n:find("/Engine/Transient", 1, true) and not n:find("Default__", 1, true) then
                        local id, words = "", ""
                        pcall(function() id = b.MenuButtonId:ToString() end)
                        pcall(function() words = b.TextBlock:GetText():ToString() end)
                        seen[#seen + 1] = id .. "|" .. words
                        if id == want or (words ~= "" and words:upper() == label:upper()) then hit = b end
                    end
                end
                if not hit then error("no card (" .. table.concat(seen, ", ") .. ")") end
                if shown then show(false) end
                hit:HandleButtonClicked()
            end)
            tell("school", tostring(cmd.n) .. (ok and " ok" or (" error " .. tostring(e))))
            if not ok then print("[ACRDailyApp] school: " .. tostring(e) .. "\n") end
        end
        if not first and cmd["do"] == "drive" then
            if not drive then
                tell("drive", tostring(cmd.n) .. " error no drive.lua")
            elseif drive.start(cmd.n, cmd.setup, cmd.watch and tell or drive_tell, t) then   -- (WATCH: not ours)
                ours_aids = not cmd.watch and type(cmd.setup) == "table" and aids_asked(cmd.setup.aids) or nil
                aids_tick(t, alive, true)                    -- (now: the rally is made in the next frames)
                if shown then
                    watched = cmd.watch == true
                    show(false)                              -- (the game's own screens from here: the Service Park)
                end
            end
        end
    end
    if drive then drive.tick(t) end
    -- WATCH's broadcast over the stage: each new state from the app (not over the pages, not in the game's menus)
    local on_stage = world_name and not world_name:find("MainMenu", 1, true)
    -- the school's FREE ROAM in the world: the game's own props on its roads, the marks over them (world.lua; on a stage
    -- only, each new state from the app)
    if world_mod and (state.rev ~= menu.world_rev or not on_stage) then
        menu.world_rev = state.rev
        local okw, ew = pcall(world_mod.tick, on_stage and state.data.world or nil, world_name)
        if not okw then print("[ACRDailyApp] world: " .. tostring(ew) .. "\n") end
    end
    if on_stage and frame % 15 == 0 then                 -- (not over the game's PAUSE menu: looked at 4 times a second)
        local ok, p = pcall(function()
            return StaticFindObject("/Script/Engine.Default__GameplayStatics"):IsGamePaused(UEHelpers.GetWorld())
        end)
        menu.paused = ok and p == true
    end
    -- (the free camera leaves the mouse alone meanwhile, its arrow shown: freecam.lua)
    _G.ACRDAILY_MOUSE_BUSY = shown or menu.paused or chatbox ~= nil or rawget(_G, "ACRDAILY_TYPING") or nil
    if on_stage then pcall(screen_tell, t) end
    local want_ov = on_stage and not shown and not menu.paused and state.data.overlay or nil
    if state.rev ~= menu.ov_rev or (want_ov == nil) ~= (ov == nil) then
        menu.ov_rev = state.rev
        local t_ov = os.clock()
        pcall(overlay, want_ov)
        note("overlay", t_ov)
    end
    -- RANKED's chat on the stage: T to write, Page Up / Down to scroll back (chat_tick); or a click on it (its button
    -- "chat:open" in the overlay: the overlay then lets the mouse through to its buttons alone)
    local chat_on = on_stage and not shown and not menu.paused and state.data.chat == true
    -- (the post-race interview over the stage, after the finish: the app's data.quiz = {text, hint} while it is up)
    local quiz = on_stage and not shown and not menu.paused and type(state.data.quiz) == "table" and state.data.quiz or nil
    local click = rawget(_G, "ACRDAILY_APPCLICK") == true
    _G.ACRDAILY_APPCLICK = nil
    -- the interview's comment key (the old comment card's F9, or the one picked in the app: data.quiz.key): its box
    -- opened here, or the app told (quiz:hot: its voice message recorded / stopped). The key comes from hud.lua when no
    -- card of its took it (ACRDAILY_FREEKEY, with when: one pressed in a menu a while ago is not this interview's).
    local fk = rawget(_G, "ACRDAILY_FREEKEY")
    _G.ACRDAILY_FREEKEY = nil
    local fkey = type(fk) == "table" and os.clock() - (fk.at or 0) < 0.5 and fk.k or nil
    -- the ghost cars' key (picked in SETTINGS: data.ghostKey): the app hides them, or shows them again; data.nameKey: their names alone
    if fkey and (fkey == state.data.ghostKey or fkey == state.data.nameKey) and fkey ~= (quiz and quiz.key) and on_stage and not shown and not chatbox and
            not rawget(_G, "ACRDAILY_TYPING") then
        tell(fkey == state.data.ghostKey and "ghosts" or "names")
    end
    pcall(flash, on_stage and state.data.flash or nil, state.data and state.data.flashLow)
    if quiz and fkey and fkey == quiz.key and not chatbox and not rawget(_G, "ACRDAILY_TYPING") then
        if quiz.act == "type" then
            pcall(chat_open, t, "quiz", tostring(quiz.text or ""), tostring(quiz.hint or ""), quiz_anchor())
        else
            if quiz.act == "text" then menu.type_t = t end   -- (no voice step: the app goes to the text, then the box)
            tell("click", "quiz:hot")
        end
    end
    if menu.type_t and quiz and quiz.act == "type" and not chatbox then
        local at = quiz_anchor()                         -- (nil until the text's step has been drawn once)
        if at or t - menu.type_t > 1.5 then
            menu.type_t = nil
            pcall(chat_open, t, "quiz", tostring(quiz.text or ""), tostring(quiz.hint or ""), at)
        end
    end
    if ov and ov.w and ov.w:IsValid() and #(ov.buttons or {}) > 0 then
        for _, b in ipairs(ov.buttons) do
            local okp, p = pcall(function() return b.btn:IsPressed() end)
            p = okp and p == true
            -- (or a click caught as a key, the mouse over it: mouse_over)
            local hit = click and not p and not b.pressed and b.btn:IsValid() and mouse_over(b.btn)
            if hit then click = false end                -- (one button per click: TURN OFF is inside the panel's head)
            if (hit or (p and not b.pressed)) and quiz and type(b.id) == "string" and b.id:sub(1, 5) == "quiz:" then
                if b.id == "quiz:type" then
                    if not chatbox and not rawget(_G, "ACRDAILY_TYPING") then
                        pcall(chat_open, t, "quiz", tostring(quiz.text or ""), tostring(quiz.hint or ""), quiz_anchor())
                    end
                else
                    -- (the box still open: its words first, or SEND went without them)
                    if chatbox and chatbox.target == "quiz" then pcall(chat_close, t) end
                    tell("click", b.id)                  -- (its answers, tabs, RECORD, SEND, LATER: the app's)
                end
            end
            if hit and b.id == "chat:open" and chat_on and not chatbox and not rawget(_G, "ACRDAILY_TYPING") then
                pcall(chat_open, t)
            elseif hit and b.id == "chat:off" then
                if chatbox then pcall(chat_close, t) end
                tell("chatkey", "off")
            elseif hit and b.id == "chat:on" then        -- (its TURN ON, left where it was: 6 Dec 2026)
                tell("chatkey", "on")
            end
            if p and not b.pressed and b.id == "chat:open" and chat_on and not chatbox and not rawget(_G, "ACRDAILY_TYPING") then
                pcall(chat_open, t)
            end
            -- (its TURN OFF button, 28 Nov 2026: the app turns the chat off, the overlay goes with the next data)
            if p and not b.pressed and b.id == "chat:off" then
                if chatbox then pcall(chat_close, t) end
                tell("chatkey", "off")
            end
            if p and not b.pressed and b.id == "chat:on" then
                tell("chatkey", "on")
            end
            b.pressed = p
        end
    end
    pcall(chat_tick, t, key, chat_on, quiz ~= nil, state.data and state.data.chat_up,
          on_stage and not shown and not menu.paused)
    -- ... and its keys (the keyboard's arrows: the driver before / after, the camera; Enter: the spectator menu)
    if want_ov and not chatbox and (key == "LEFT_ARROW" or key == "RIGHT_ARROW" or key == "UP_ARROW" or
                                    key == "DOWN_ARROW" or key == "RETURN" or key == "F") then
        tell("watchkey", ({LEFT_ARROW = "left", RIGHT_ARROW = "right", UP_ARROW = "up", DOWN_ARROW = "down",
                           RETURN = "select", F = "free"})[key])
    end
    -- back from a stage: ACR DAILY opened once the game's menu (and so the tile) is up
    if menu.open_on_menu and not shown and tile_ok() and t - menu.open_on_menu > 1.0 then
        menu.open_on_menu = nil
        if not page then redraw() end
        if page then show(true) end
    end
    -- opened: the tile clicked, or Enter on it (the key, or the wheel's / pad's Select the app saw: cmd "select")
    local selected = menu.select_t ~= nil and t - menu.select_t < 0.5
    menu.select_t = nil
    local enter_on_tile = (key == "RETURN" or selected) and not shown and tile_ok() and
        (function()
            local ok, v = pcall(function() return menu.tile:HasUserFocusedDescendants(UEHelpers.GetPlayerController()) end)
            local ok2, v2 = pcall(function() return menu.tile:HasAnyUserFocus() end)
            return (ok and v) or (ok2 and v2)
        end)()
    if (clicked or enter_on_tile) and not shown then
        if not page then redraw() end
        if page then show(true) end
    end
    if shown then
        if (key == "Q" or key == "E") and not typing.on then   -- (the game's own tab keys: the tab before / after)
            tell("tab", key == "Q" and "prev" or "next")
        elseif (key == "LEFT_ARROW" or key == "RIGHT_ARROW") and not typing.on then
            tell("arrow", key == "LEFT_ARROW" and "left" or "right")   -- (across a page's columns: the app, across())
        elseif key == "ESCAPE" and typing.on then           -- (Esc in a box: out of it, its words not sent)
            typing.esc_t = t
            let_go_of_keys()
        elseif key == "ESCAPE" and state.data.dialog then
            tell("click", "cancel")                      -- (a question up: Esc answers no, as B on a pad does)
        elseif key == "ESCAPE" and state.data.prep then
            tell("back", "")                             -- (DRIVE's set-up screen: back to the tab, the app's back())
        elseif key == "ESCAPE" then
            show(false)
        else
            edits(t)                                     -- (first: words typed then OK clicked come in that order)
            buttons(t)
        end
        if page and not typing.on then pcall(focus_guard, t) end
        if page and not page.w:IsInViewport() then          -- (a level loaded: the viewport emptied)
            page = nil
            shown = false
        end
    end
end

return M
