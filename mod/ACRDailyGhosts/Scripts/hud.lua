-- ACR Daily's displays, drawn by the game itself (part of the ACR Daily mod: main.lua runs M.tick every frame).
--
-- The app writes what its displays say to %APPDATA%\ACR Daily\ingame-hud.txt (client/acr_daily/ingamehud.py: its
-- words and colours, display by display); this lays them out as the game's own widgets, in the game's font and look,
-- with pictures and motion (the building blocks: hudkit.lua). Nothing sits over the game, and in VR (UEVR) they are in
-- the headset like the game's HUD:
--
--   acr     the ACR strip, docked under the game's own timer (its HUD keeps to the middle 16:9 of the screen): ACR
--           Daily's red D, whether the run counts, the place at the last split, one line (the gap to P1)
--   note    under it: what must be done now (save your time...), with a bar while the time is on its way
--   board   under it: the split's standings, its rows one after another
--   gate    RANKED's start board, top right: the series' logo, one word, the time left draining, whose turn, three of
--           the queue; off the stage (gate mini = 1), with the game paused or on its results screen, a small one in the bottom right corner
--           instead (put_mini), so the time to your turn is always in sight
--   (track, the ticks under the game's km bar for the others and the ghosts: taken out 19 Nov 2026, the user: "remove
--   this stage addon trackers altogether"; a feed that still sends it is ignored)
--
--   ACRHUD 2 <seq> <when>                 when: the app's clock at this update (s)
--   <seq> <panel> <key> <value>           a field (value: the rest of the line; a list's cells: tabs)
--   end <seq>
-- A key that comes more than once is a list. run / left: a clock in ms at <when>, moved on here every frame. A read in
-- the middle of a write (lines of two updates) is skipped; nothing new for STALE_S: everything goes.
local UEHelpers = require("UEHelpers")
local K = require("hudkit")

local M = {}
local TAG = "[ACRDailyHud] "
local DIR = (os.getenv("APPDATA") or ".") .. "\\ACR Daily\\"
local FILE = DIR .. "ingame-hud.txt"
local STALE_S = 3.0
local AHEAD_S = 0.8              -- a running clock carried on at most this long past the app's last word
local LISTS = {row = true, point = true, split = true, other = true, ghost = true, key = true, check = true}
local CHECK_ROWS = 8             -- the note's pre-start check: its rows at most (what, now, must be)

-- the look: the game's HUD is flat, dark, see-through, in Rajdhani; these follow it, with ACR Daily's red
local INK, PANEL, PANEL2, RULE = "0B0C10", "0B0C10", "17181D", "2B2B31"
local WHITE, SOFT, FG2, MUTED = "F4F4F5", "D4D4D8", "A1A1AA", "85858E"
local RED, GREEN, AMBER, ORANGE = "FF4655", "30D158", "FFD60A", "FF9F0A"
local LABEL = "D9D9DC"           -- the game's own grey label (its "SS 01", "POS.")

-- where the game's HUD is (1080p units, from the left of the screen's middle 16:9; measured in the game, 19 Nov 2026):
-- its timer block (flag, place, stage, the clock, POS.) ends at 186 down, starting DOCK.x in, and its PENALTY row (29
-- high, once there is a penalty) comes under it: the strip goes under that (it covered it); its km bar runs across the
-- top middle, BAR.w wide, BAR.y down
local DOCK = {x = 86, y = 222}
local BAR = {w = 700, y = 66}

local function log(fmt, ...) print(TAG .. string.format(fmt, ...) .. "\n") end

-- ---------------------------------------------------------------------- the app's file
local hud_file = require("appfile").open(FILE, "displays", 8, 30)       -- (read beside the game: no frame waits for it)
local last_seq, last_new_t = nil, nil
local frame = 0

local function read_file(t)                               -- -> what the app wrote, when it's new
    local t0 = os.clock()
    local text = hud_file:text(t)
    local slow = rawget(_G, "SLOW")
    if slow and slow.note then slow.note("displays file read", (os.clock() - t0) * 1000) end
    return text
end

local function split(s, sep)
    local out = {}
    for x in ((s or "") .. sep):gmatch("(.-)" .. sep) do out[#out + 1] = x end
    return out
end

local function parse(text)
    -- -> seq, when, panels {name -> {key -> value; lists -> {...}}}; nil when there is no whole update
    if not text then return nil end
    local seq, when = text:match("^ACRHUD 2 (%d+) ([%d%.]+)")
    if not seq then return nil end
    local stop, tail = text:match("()\nend (%d+)")
    if not stop or tail ~= seq then return nil end
    local panels = {}
    for line in text:sub(1, stop):gmatch("\n([^\n]+)") do
        local s, name, key, value = line:match("^(%d+) (%a+) ([%w_]+) ?(.*)$")
        if s then
            if s ~= seq then return nil end                 -- (a line of another update)
            local p = panels[name]
            if not p then
                p = {}
                for k in pairs(LISTS) do p[k] = {} end
                panels[name] = p
            end
            value = value:gsub("[\r ]+$", "")
            if LISTS[key] then p[key][#p[key] + 1] = value else p[key] = value end
        end
    end
    return seq, tonumber(when), panels
end

-- the app's clock mapped onto this one (as main.lua's ghosts): the smallest (read here - written there) is the gap
local offset, offset_t = nil, nil
local function app_to_here(app_t, t)
    local d = t - app_t
    if offset == nil or d < offset + (t - offset_t) * 0.001 then
        offset, offset_t = d, t
    else
        offset, offset_t = offset + (t - offset_t) * 0.001, t
    end
    return app_t + offset
end

-- ---------------------------------------------------------------------- the screen
-- the viewport in 1080p units, and where its middle 16:9 starts (the game's HUD keeps to it on a wider screen)
local WLL = nil
local screen = {w = 1920, h = 1080, left = 0, at = -1}
local function measure(t)
    if t - screen.at < 1.0 then return end
    screen.at = t
    pcall(function()
        if not (WLL and WLL:IsValid()) then WLL = StaticFindObject("/Script/UMG.Default__WidgetLayoutLibrary") end
        local world = UEHelpers.GetWorld()
        local size, sc = WLL:GetViewportSize(world), WLL:GetViewportScale(world)
        if size and sc and sc > 0 and size.X > 0 then
            screen.w, screen.h = size.X / sc, size.Y / sc
            screen.left = math.max(0, (screen.w - screen.h * 16 / 9) / 2)
        end
    end)
end

-- the game paused (its PAUSE menu over the stage): the displays hidden, not drawn over its menu (checked 4 times a second)
local GPS = nil
local pause = {on = false, at = -1}
local function paused(t)
    if t - pause.at < 0.25 then return pause.on end
    pause.at = t
    local ok, v = pcall(function()
        if not (GPS and GPS:IsValid()) then GPS = StaticFindObject("/Script/Engine.Default__GameplayStatics") end
        return GPS:IsGamePaused(UEHelpers.GetWorld())
    end)
    pause.on = ok and v == true
    return pause.on
end

-- the game's results screen over the stage: its NEXT STAGE, times and gaps are where the big RANKED board goes (capkirk22,
-- 26 Dec 2026: "cannot see next stage"). The stage is still loaded under it, so the app can't tell; the game's flow does
-- (stopsave.lua's `results`, the moment it came up). Up until another stage is there: another world, or the stage clock
-- back (a restart, or the next stage on the same map). Asked 4 times a second, no search.
local results = {on = false, at = -1, seen = nil, FRESH_S = 10}
local function race_now()
    local ok, world, clock = pcall(function()
        local rs = UEHelpers.GetPlayerController().PlayerState.RaceStateData
        return UEHelpers.GetWorld():GetAddress(), rs.bRaceTimeValid and rs.RaceTime or 0
    end)
    if ok then return world, clock end
end
local function results_up(t)
    if t - results.at < 0.25 then return results.on end
    results.at = t
    local last = rawget(_G, "ACRDAILY_STOPSAVE_LAST")
    local came = last and last.results
    if came and came ~= results.seen then
        results.seen = came
        results.world, results.clock = race_now()
        results.on = results.world ~= nil and os.time() - came < results.FRESH_S   -- (an old one: hud.lua loaded again)
    elseif results.on then
        local world, clock = race_now()
        results.on = world == results.world and clock > results.clock - 1.0
    end
    return results.on
end

-- the game's own replay or Photo Mode on screen: the displays hidden there unless the app says keep them (hud.replay;
-- DashimakiG's suggestion, 3 Dec 2026). Only these few page classes, twice a second; each one found is kept and only
-- asked whether it is up. A search goes through every object of the engine (three of them, twice a second, on the game's
-- thread: a player's "brief freezes every few seconds" with everything off, 5-10 Dec 2026), so none again for SEARCH_S
-- after one, and while your car moves (main.lua's SLOW.moving: driving, or a replay of it) one class every MOVING_S.
local PAGES = {"WB_ReplayPage_C", "WB_PhotomodePage_C", "WB_Photo_Page_C"}
local page = {on = false, at = -1, said = nil, kept = {}, search_at = -1e9, SEARCH_S = 2.0,
              MOVING_S = 5.0, turn = 0, rc = nil, rc_at = -1e9, say_at = -1e9}
-- A page of the game's found by a search, kept: the game may delete it any time after it is closed, and at the latest as a level
-- loads; another object can then have its memory, which IsValid() still calls valid, and asking that one crashes the game (hudkit.lua
-- textures, appui.lua new_world, 20 Nov 2026). So all are forgotten, never asked again, once the world is another, and one is
-- asked only while it is still the object it was found as (its full name). The setup page's were kept closed too (0.2.35):
-- asked for up to 2 s after the game had closed one, or loaded a level, and one of the start line again as the car stopped, a whole
-- stage later (a player's crashes in the car setup menu, issue #222: not proved to be this).
local kept_world = nil
local function name_of(w)
    local ok, n = pcall(function() return w:GetFullName() end)
    return ok and n or nil
end
local function found_as(w, cls) return {w = w, cls = cls, name = name_of(w)} end
local function still(k) return k.w:IsValid() and k.name ~= nil and name_of(k.w) == k.name end
local function another_world()
    local ok, id = pcall(function()
        local w = UEHelpers.GetWorld()
        return tostring(w:GetAddress()) .. " " .. w:GetFullName()
    end)
    id = ok and id or "none"                             -- (none, a level on its way out or in: forgotten then as well)
    if id == kept_world then return false end
    kept_world = id
    return true
end
local function shown(w)
    if not (w and w:IsValid()) then return false end
    local ok, v = pcall(function()
        if not w:IsVisible() then return false end
        if w:IsInViewport() then return true end
        local p = w:GetParent()
        return p ~= nil and p:IsValid() and p:IsVisible()
    end)
    return ok and v == true
end
-- What the game's own replay controller says (an actor of the stage's level): IsPlaying in a replay, paused too, and in Photo
-- Mode. With H (HIDE UI) their page is put away and they are still on: the displays and the "ACR DAILY IS CLOSED" box
-- came back over the picture (a player, 28 Dec 2026). Not its GetState: that stays at 1 or 2 on the stage once Photo Mode
-- was left, so nothing of ours would show there again (both seen in the game that day). -> true / false, or nil: not found
local function replaying(t, moving)
    if not (page.rc and page.rc:IsValid()) then
        page.rc = nil
        if moving or t - page.rc_at < page.SEARCH_S then return nil end
        page.rc_at = t
        local ok, rc = pcall(FindFirstOf, "ReplayController")
        if not (ok and rc and rc:IsValid()) then return nil end
        page.rc = rc
    end
    local ok, on = pcall(function() return page.rc:IsPlaying() end)
    if not (ok and type(on) == "boolean") then return nil end
    return on
end
local forget_pages
-- Said to the app at every moment, the displays on or not (main.lua's R group): the clock and the car it reads are the replay's
-- then, and it took them for a restarted run (issue #226). 4 times a second; the search for the controller is replaying's own.
local function say_replay(t)
    if t - page.say_at < 0.25 then return end
    page.say_at = t
    if another_world() then forget_pages() end
    local slow = rawget(_G, "SLOW")
    rawset(_G, "ACRDAILY_REPLAY", replaying(t, slow and slow.moving) == true)
end
local function game_page(t)
    if t - page.at < 0.5 then return page.on end
    page.at = t
    if another_world() then forget_pages() end
    local slow = rawget(_G, "SLOW")
    local moving = slow and slow.moving
    local replay = replaying(t, moving)
    local on = replay and "replay" or nil
    for _, k in ipairs(on and {} or page.kept) do
        if still(k) and shown(k.w) then on = k.cls break end
    end
    -- (the controller found: its word is enough while the car moves, no search then)
    if not on and not (moving and replay == false) and t - page.search_at >= (moving and page.MOVING_S or page.SEARCH_S) then
        page.search_at = t
        page.turn = page.turn % #PAGES + 1
        local look, kept = moving and {PAGES[page.turn]} or PAGES, {}
        for _, k in ipairs(moving and page.kept or {}) do     -- (moving: the other classes' known ones stay)
            if k.cls ~= look[1] then kept[#kept + 1] = k end
        end
        for _, cls in ipairs(look) do
            local ok, all = pcall(FindAllOf, cls)
            if ok and all then
                for _, w in ipairs(all) do
                    kept[#kept + 1] = found_as(w, cls)
                    if not on and shown(w) then on = cls end
                end
            end
        end
        page.kept = kept
    end
    if on ~= page.said then
        page.said = on
        print("[ACRDaily hud] game page: " .. tostring(on) .. "\n")
    end
    page.on = on ~= nil
    return page.on
end

-- the game's CAR SETUP page (start line, Service Park, Free Practice): the column under the game's timer lay over its FRONT LEFT
-- wheel's pressure, camber and toe (issue #205). Its native class (FindAllOf finds what is made from it; the widget's own name isn't
-- in our mappings), and only while the page says it is activated: a closed one the game keeps must not hide the column. Searched for
-- only while your car stands, and never up while it moves.
local setup = {cls = "AcrCarSetupPage", on = false, at = -1, kept = nil, search_at = -1e9, SEARCH_S = 2.0}
local function setup_open(w)
    if not shown(w) then return false end
    local ok, v = pcall(function() return w:IsActivated() end)
    return ok and v == true
end
local function setup_page(t)
    local slow = rawget(_G, "SLOW")
    if slow and slow.moving then
        setup.on, setup.kept = false, nil
        return false
    end
    if t - setup.at < 0.25 then return setup.on end
    setup.at = t
    if another_world() then forget_pages() end
    -- (only the page that is up is kept, and let go once it isn't: a closed one is the game's to delete)
    local on = setup.kept ~= nil and still(setup.kept) and setup_open(setup.kept.w)
    if not on then setup.kept = nil end
    if not on and t - setup.search_at >= setup.SEARCH_S then
        setup.search_at = t
        local ok, all = pcall(FindAllOf, setup.cls)
        for _, w in ipairs(ok and all or {}) do
            if setup_open(w) then
                on, setup.kept = true, found_as(w)
                break
            end
        end
    end
    if on ~= setup.on then print("[ACRDaily hud] car setup page: " .. tostring(on) .. "\n") end
    setup.on = on
    return on
end
function forget_pages()
    page.kept, page.rc = {}, nil
    setup.kept = nil
end
-- ---------------------------------------------------------------------- motion
-- each display comes in and goes out: v eases 0 -> 1 (in) or 1 -> 0 (out), drawn as its opacity and a slide
local function anim(dx, dy, in_s, out_s)
    return {v = 0.0, want = 0.0, dx = dx or 0, dy = dy or 0, in_s = in_s or 0.28, out_s = out_s or 0.2, shown = false}
end

local function anim_step(a, w, dt)
    if a.v ~= a.want then
        local step = dt / (a.want > a.v and a.in_s or a.out_s)
        a.v = a.want > a.v and math.min(a.want, a.v + step) or math.max(a.want, a.v - step)
    end
    local on = a.v > 0.001
    if on ~= a.shown then
        a.shown = on
        w:SetVisibility(on and K.NOT_HIT or K.COLLAPSED)
    end
    if on and a.drawn ~= a.v then
        a.drawn = a.v
        local e = a.want > 0.5 and K.out3(a.v) or a.v * a.v
        w:SetRenderOpacity(e)
        w:SetRenderTranslation({X = (1 - e) * a.dx, Y = (1 - e) * a.dy})
    end
end

-- a pop: its scale 1 + k, back to 1 over s seconds from t0 -> whether it is still moving
local function pop(w, t0, t, k, s)
    if not t0 then return false end
    local x = (t - t0) / (s or 0.35)
    local sc = x >= 1 and 1.0 or 1.0 + k * (1 - K.out3(x))
    w:SetRenderScale({X = sc, Y = sc})
    return x < 1
end

-- ---------------------------------------------------------------------- the widgets
local ui = nil                   -- every display's widgets (build); made again after a level load empties the screen
local c = {}                     -- what is set on them now (K.set: only changes are set again)

local function text(tree, size, face, colour, o)
    o = o or {}
    o.size, o.face, o.colour = size, face, colour
    return K.text(tree, o)
end

-- a label as the game's: a solid cell, its words in the middle
local function cell(tree, size, fill, colour, o)
    o = o or {}
    local b = K.panel(tree, {fill = fill, alpha = o.alpha, radius = o.radius or 2, pad = o.pad or {9, 2, 9, 2}})
    local t = text(tree, size, o.face or "bold", colour, {spacing = o.spacing or 40, shadow = o.shadow or false})
    b:SetContent(t)
    return b, t
end

-- the ACR strip, the note and the split's standings: one column, under the game's timer, COL_W wide (the card too: it
-- stood out 40 wider than the rest, a UI review 29 Nov 2026)
local COL_W = 420
local function build_column(r)
    local tree = r.tree
    local col = K.vbox(tree)
    local slot = r.canvas:AddChildToCanvas(col)
    slot:SetAutoSize(true)
    local A = {col = col, slot = slot, anim = anim(-24, 0)}

    -- the strip: [ACR Daily's logo] [● LIVE][P3 / 18] / [the line]
    local strip = K.hbox(tree)
    K.add(col, strip, {h = 1})
    A.brand = K.panel(tree, {fill = PANEL, alpha = 0.72, radius = 2, pad = {8, 5, 8, 5}})
    A.brand:SetHorizontalAlignment(2)
    A.brand:SetVerticalAlignment(2)
    K.add(strip, A.brand, {v = 0})
    local bin = K.hbox(tree)
    A.brand:SetContent(bin)
    A.brand_pic = K.image(tree, 26, 51)                         -- (the red D: as tall as the strip's two rows)
    A.brand_state = {}
    K.add(bin, A.brand_pic.box, {v = 2})
    A.brand_pic.box:SetVisibility(K.COLLAPSED)
    A.brand_t = text(tree, 17, "bold", WHITE, {spacing = 60, shadow = false, text = "ACR DAILY"})   -- (no logo file)
    K.add(bin, A.brand_t, {v = 2})
    local rows = K.vbox(tree)
    K.add(strip, rows, {pad = {3, 0, 0, 0}, v = 2})
    local row1 = K.hbox(tree)
    K.add(rows, row1, {h = 1})
    A.chip = K.panel(tree, {fill = RED, radius = 2, pad = {9, 2, 10, 2}})
    K.add(row1, A.chip, {v = 0})
    local crow = K.hbox(tree)
    A.chip:SetContent(crow)
    A.dot = K.panel(tree, {fill = WHITE, radius = 4})
    K.add(crow, K.size(tree, A.dot, 8, 8), {v = 2, pad = {0, 0, 7, 0}})
    A.chip_t = text(tree, 19, "bold", WHITE, {spacing = 60, shadow = false})
    K.add(crow, A.chip_t, {v = 2})
    A.pos, A.pos_t = cell(tree, 19, PANEL, WHITE, {alpha = 0.72, spacing = 30})
    K.add(row1, A.pos, {v = 0, pad = {3, 0, 0, 0}})
    A.mode, A.mode_t = cell(tree, 17, PANEL, GREEN, {alpha = 0.72, spacing = 60})   -- (the game's mode, as the mod tells it)
    K.add(row1, A.mode, {v = 0, pad = {3, 0, 0, 0}})
    A.line, A.line_t = cell(tree, 19, PANEL, SOFT, {alpha = 0.72, face = "semi", spacing = 10, pad = {9, 3, 10, 3}})
    -- (never wrapped: the strip is two rows, the chip and this line, however long, its box as wide as the words. Wrapped
    -- to the chip's width, "On stage · 11%" took three rows; capped, a long DNF ran past its box; the user, 29 Nov 2026)
    A.line_t:SetAutoWrapText(false)
    -- (as wide as its words: no cap, the app keeps its lines short; a cap left a long DNF running past its box)
    local lsb = K.size(tree, A.line, nil, nil)
    K.add(rows, lsb, {h = 1, pad = {0, 3, 0, 0}})
    A.clock, A.clock_t = cell(tree, 34, PANEL, WHITE, {alpha = 0.72, spacing = 0, pad = {9, 0, 12, 0}})
    K.add(rows, A.clock, {h = 1, pad = {0, 3, 0, 0}})
    A.strip = strip
    A.strip_anim = anim(-24, 0)

    -- the note
    local note = K.panel(tree, {fill = PANEL2, alpha = 0.92, radius = 3})
    K.add(col, K.size(tree, note, COL_W, nil), {pad = {0, 8, 0, 0}, h = 1})
    local nrow = K.hbox(tree)
    note:SetContent(nrow)
    A.note_edge = K.panel(tree, {fill = ORANGE})
    K.add(nrow, K.size(tree, A.note_edge, 5, nil), {v = 0})
    local nbody = K.vbox(tree)
    K.add(nrow, nbody, {pad = {14, 9, 16, 11}, fill = true})
    A.note_head = text(tree, 22, "bold", ORANGE, {wrap = true, spacing = 30})
    K.add(nbody, A.note_head)
    -- the pre-start check (app.problems_alert): a small title, then a row for each setting or driving aid not as the
    -- event says: [mark] what · now › must be. Read again twice a second: a row goes as soon as it is put right
    A.check_title = text(tree, 13, "semi", WHITE, {spacing = 120})
    K.add(nbody, A.check_title, {pad = {0, 7, 0, 1}})
    A.check_rows = {}
    for i = 1, CHECK_ROWS do
        local box = K.panel(tree, {fill = INK, alpha = 0.35, radius = 2, pad = {8, 3, 9, 3}})
        K.add(nbody, box, {pad = {0, 3, 0, 0}, h = 0})        -- (the note's width: the values in one column)
        local r = K.hbox(tree)
        box:SetContent(r)
        local mark = K.panel(tree, {fill = WHITE, radius = 1})
        K.add(r, K.size(tree, mark, 4, 16), {v = 2, pad = {0, 0, 9, 0}})
        local what = text(tree, 17, "semi", WHITE)
        K.add(r, what, {fill = true, v = 2})
        local now = text(tree, 16, "medium", SOFT)
        K.add(r, now, {v = 2, pad = {10, 0, 6, 0}})
        local arrow = text(tree, 16, "bold", SOFT, {text = "›"})
        K.add(r, arrow, {v = 2, pad = {0, 0, 6, 0}})
        local want = text(tree, 17, "bold", WHITE)
        K.add(r, want, {v = 2})
        A.check_rows[i] = {box = box, mark = mark, what = what, now = now, want = want}
    end
    A.note_lines = {}
    for i = 1, 3 do
        local lr = K.hbox(tree)
        K.add(nbody, lr, {pad = {0, 4, 0, 0}})
        local dot = K.panel(tree, {fill = ORANGE, radius = 3})
        K.add(lr, K.size(tree, dot, 6, 6), {v = 1, pad = {1, 10, 10, 0}})
        local tb = text(tree, 18, "semi", WHITE, {wrap = true})
        K.add(lr, tb, {fill = true})
        A.note_lines[i] = {row = lr, dot = dot, text = tb}
    end
    A.note_bar = K.bar(tree, 380, 5, RULE, ORANGE)
    K.add(nbody, A.note_bar.outer, {pad = {0, 9, 0, 0}, h = 1})
    A.note = note
    A.note_anim = anim(-20, 0, 0.26, 0.18)

    -- the split's standings
    local bd = K.panel(tree, {fill = PANEL, alpha = 0.84, radius = 3, pad = {14, 10, 14, 12}})
    K.add(col, K.size(tree, bd, COL_W, nil), {pad = {0, 8, 0, 0}, h = 1})
    local bbody = K.vbox(tree)
    bd:SetContent(bbody)
    local bhead = K.hbox(tree)
    K.add(bbody, bhead)
    A.b_title = text(tree, 16, "semi", FG2, {spacing = 140})
    K.add(bhead, A.b_title, {fill = true, v = 2})
    A.b_pos = text(tree, 30, "bold", WHITE)
    K.add(bhead, A.b_pos, {v = 2})
    A.b_rows = {}
    for i = 1, 4 do
        local rb = K.panel(tree, {fill = RED, alpha = 0.0, radius = 2, pad = {7, 2, 7, 2}})
        K.add(bbody, rb, {pad = {0, i == 1 and 6 or 2, 0, 0}})
        local rr = K.hbox(tree)
        rb:SetContent(rr)
        local p = text(tree, 19, "bold", MUTED)
        -- (three digits fit: P123 ran out of 34, the user 1 Dec 2026)
        K.add(rr, K.size(tree, p, 46, nil), {v = 2})
        local n = text(tree, 19, "semi", SOFT)
        K.add(rr, n, {fill = true, v = 2})
        local g = text(tree, 19, "semi", SOFT, {justify = 2})
        K.add(rr, g, {v = 2})
        A.b_rows[i] = {box = rb, pos = p, name = n, gap = g, anim = anim(-16, 0, 0.22, 0.12)}
    end
    A.b_pb = text(tree, 17, "semi", MUTED)
    K.add(bbody, A.b_pb, {pad = {0, 8, 0, 0}})
    A.board = bd
    A.board_anim = anim(-24, 0, 0.3, 0.2)

    -- a card that takes keys (the comment on a run, the next daily / time trial): its words, the comment's box, its
    -- keys ([F8] DRIVE SS2 · [F9] COMMENT · [F10] CLOSE), its time running out
    local cd = K.panel(tree, {fill = PANEL, alpha = 0.9, radius = 3, outline = RED, outline_w = 2})
    local cd_size = K.size(tree, cd, COL_W, nil)
    K.add(col, cd_size, {pad = {0, 8, 0, 0}, h = 1})
    local cbody = K.vbox(tree)
    cd:SetContent(cbody)
    A.card_size, A.cbody = cd_size, cbody
    A.c_title = text(tree, 15, "semi", FG2, {spacing = 120, wrap = true})
    K.add(cbody, A.c_title, {pad = {16, 12, 16, 0}})
    A.c_what = text(tree, 22, "bold", WHITE, {wrap = true})
    K.add(cbody, A.c_what, {pad = {16, 2, 16, 0}})
    A.c_line = text(tree, 16, "medium", FG2, {wrap = true})
    K.add(cbody, A.c_line, {pad = {16, 4, 16, 0}})
    A.c_box = K.panel(tree, {fill = "FFFFFF", alpha = 0.07, radius = 3, outline = RULE, outline_w = 1, pad = {10, 6, 10, 6}})
    -- (in a button of its own, drawn as nothing: a mouse click on the box starts writing, the user 24 Nov 2026 "press
    -- with a mouse on the chat/comment window and start writing, instead of pressing F9")
    A.c_click = K.new("Button", tree)
    pcall(function()
        local st = A.c_click.WidgetStyle
        for _, k in ipairs({"Normal", "Hovered", "Pressed", "Disabled"}) do st[k].DrawAs = 0 end
        st.NormalPadding = K.pad(0)
        st.PressedPadding = K.pad(0)
        A.c_click:SetStyle(st)
    end)
    local bslot = A.c_click:SetContent(A.c_box)
    pcall(function()
        bslot = (bslot and bslot:IsValid()) and bslot or A.c_box.Slot
        bslot:SetPadding(K.pad(0))
        bslot:SetHorizontalAlignment(0)
        bslot:SetVerticalAlignment(0)
    end)
    A.c_click:SetVisibility(K.NOT_HIT)
    K.add(cbody, A.c_click, {pad = {16, 8, 16, 0}})
    local brow = K.hbox(tree)
    A.c_box:SetContent(brow)
    A.c_text = text(tree, 18, "medium", WHITE, {wrap = true})
    K.add(brow, A.c_text, {fill = true, v = 2})
    A.c_edit = K.new("EditableText", tree)              -- (the box while typing: F9)
    K.add(brow, A.c_edit, {fill = true, v = 2})
    A.c_edit:SetVisibility(K.COLLAPSED)
    pcall(function()                                     -- (its letters as the card's: the game's font, white)
        local st = A.c_edit.WidgetStyle
        local fi = st.Font
        local fo = StaticFindObject(K.FONT)
        if fo and fo:IsValid() then fi.FontObject = fo end
        fi.Size = 18
        fi.TypefaceFontName = FName("Medium")
        st.ColorAndOpacity = K.slate(K.lin(WHITE))
        A.c_edit:SetFont(fi)
    end)
    A.c_count = text(tree, 13, "medium", MUTED)
    K.add(brow, A.c_count, {v = 2, pad = {8, 0, 0, 0}})
    A.c_note = text(tree, 13, "medium", MUTED, {wrap = true})
    K.add(cbody, A.c_note, {pad = {16, 4, 16, 0}})
    A.c_msg = text(tree, 15, "semi", WHITE, {wrap = true})
    K.add(cbody, A.c_msg, {pad = {16, 6, 16, 0}})
    -- its keys: the first (the main one: DRIVE SS2, COMMENT) on a row of its own, the others side by side under it
    -- (three rows of keys, one each, before: a UI review 29 Nov 2026)
    local krow = K.vbox(tree)
    K.add(cbody, krow, {pad = {16, 10, 16, 14}})
    local first, rest = K.hbox(tree), K.hbox(tree)
    K.add(krow, first)
    K.add(krow, rest, {pad = {0, 7, 0, 0}})
    A.c_keys, A.c_rest = {}, rest
    for i = 1, 3 do
        local r = K.hbox(tree)
        K.add(i == 1 and first or rest, r, {pad = {i > 2 and 18 or 0, 0, 0, 0}, v = 2, fill = i == 1})
        local kc, kt = cell(tree, 16, WHITE, INK, {spacing = 20, pad = {8, 1, 8, 1}})
        K.add(r, kc, {v = 2})
        local w = text(tree, 18, "bold", WHITE, {spacing = 30, wrap = i == 1})
        K.add(r, w, {v = 2, pad = {10, 0, 0, 0}, fill = i == 1})
        A.c_keys[i] = {row = r, chip = kc, key = kt, words = w}
    end
    A.c_bar = K.bar(tree, COL_W - 4, 4, PANEL2, RED)
    K.add(cbody, A.c_bar.outer, {h = 1, pad = {2, 0, 2, 2}})
    A.card = cd
    A.card_anim = anim(-24, 0, 0.3, 0.2)
    return A
end

-- RANKED's start board: the series' logo, the stage, one word, the time left draining, whose turn, the queue
local GATE_W = 620
local function build_gate(r)
    local tree = r.tree
    local box = K.panel(tree, {fill = PANEL, alpha = 0.86, radius = 6, outline = RED, outline_w = 2})
    local slot = r.canvas:AddChildToCanvas(box)
    slot:SetAutoSize(true)
    slot:SetAnchors({Minimum = {X = 0.0, Y = 0.0}, Maximum = {X = 0.0, Y = 0.0}})    -- (placed by place_gate)
    slot:SetAlignment({X = 1.0, Y = 0.0})
    slot:SetPosition({X = 1920.0 - 24.0, Y = 24.0})
    local G = {box = box, slot = slot, anim = anim(40, 0, 0.42, 0.25)}
    local body = K.vbox(tree)
    box:SetContent(K.size(tree, body, GATE_W, nil))
    -- logo | the series, the stage
    local top = K.hbox(tree)
    K.add(body, top, {pad = {20, 16, 20, 14}})
    G.logo = K.image(tree, 200, 113)
    G.logo_state = {}
    K.add(top, G.logo.box, {v = 2, pad = {0, 0, 20, 0}})
    G.logo.box:SetVisibility(K.COLLAPSED)
    local who = K.vbox(tree)
    K.add(top, who, {fill = true, v = 2})
    G.series = text(tree, 18, "semi", FG2, {spacing = 160, wrap = true})
    K.add(who, G.series)
    G.stage, G.stage_t = cell(tree, 20, LABEL, INK, {spacing = 60})
    K.add(who, G.stage, {pad = {0, 10, 0, 0}, h = 1})
    K.add(body, K.size(tree, K.panel(tree, {fill = RULE}), nil, 1), {pad = {20, 0, 20, 0}})
    -- WAIT ......... 1:20
    local mid = K.hbox(tree)
    K.add(body, mid, {pad = {20, 2, 20, 0}})
    G.head = text(tree, 72, "bold", RED, {spacing = 30})
    K.add(mid, G.head, {fill = true, v = 2})
    G.big = text(tree, 72, "bold", WHITE)
    K.add(mid, G.big, {v = 2})
    G.bar = K.bar(tree, GATE_W - 40, 8, RULE, RED)
    K.add(body, G.bar.outer, {pad = {20, 0, 20, 12}, h = 1})
    G.line = text(tree, 20, "semi", WHITE, {wrap = true})
    K.add(body, G.line, {pad = {20, 0, 20, 4}})
    -- the queue
    local q = K.vbox(tree)
    K.add(body, q, {pad = {14, 8, 14, 0}})
    G.rows = {}
    for i = 1, 3 do
        local rb = K.panel(tree, {fill = RED, alpha = 0.0, radius = 3, pad = {7, 3, 7, 3}})
        K.add(q, rb, {pad = {0, 1, 0, 1}})
        local rr = K.hbox(tree)
        rb:SetContent(rr)
        local p = text(tree, 20, "bold", MUTED)
        K.add(rr, K.size(tree, p, 46, nil), {v = 2})
        local n = text(tree, 20, "semi", SOFT)
        K.add(rr, n, {fill = true, v = 2})
        local w = text(tree, 20, "bold", SOFT, {justify = 2})
        K.add(rr, w, {v = 2})
        G.rows[i] = {box = rb, pos = p, name = n, what = w}
    end
    G.rule = text(tree, 16, "medium", MUTED, {wrap = true})
    K.add(body, G.rule, {pad = {20, 10, 20, 0}})
    -- DRIVE (the rally is out, the app not set up for it yet)
    G.drive, G.drive_t = cell(tree, 18, WHITE, INK, {spacing = 60, pad = {12, 4, 12, 4}})
    K.add(body, G.drive, {pad = {20, 12, 20, 0}, h = 1})
    K.add(body, K.size(tree, nil, nil, 16))
    return G
end


-- the other drivers' names over their ghost cars (main.lua hands them over every frame: _G.ACRDAILY_NAMES = {cam =
-- the game's camera, list = {{x, y, z (cm, over the car), text, colour}}, t}): drawn by the game, so nothing of the
-- app sits over it and they show in VR too; placed with the game's own camera as the app's window placed them
-- (ghostcars.camera_from_game), the nearest's kept in place and the others moved up out of its way
local NAME_MAX, NAME_SIZE, NAME_ROW = 12, 20, 24
local FLAG_H = NAME_SIZE
local FLAG_W = math.floor(FLAG_H * 1.5 + 0.5)
local FLAG_GAP = 6
local function build_names(r)
    local S = {}
    for i = 1, NAME_MAX do
        local box = K.hbox(r.tree)
        local flag = K.image(r.tree, FLAG_W, FLAG_H)
        flag.box:SetVisibility(K.COLLAPSED)
        K.add(box, flag.box, {v = 2, pad = {0, 0, FLAG_GAP, 0}})
        local tb = text(r.tree, NAME_SIZE, "semi", WHITE, {justify = 1})
        K.add(box, tb, {v = 2})
        -- (the school's free drive: a mic after the name while they talk, the user 17 Dec 2026)
        local mic = K.image(r.tree, FLAG_H, FLAG_H)
        mic.box:SetVisibility(K.COLLAPSED)
        K.add(box, mic.box, {v = 2, pad = {FLAG_GAP, 0, 0, 0}})
        local slot = r.canvas:AddChildToCanvas(box)
        slot:SetAutoSize(true)
        slot:SetAlignment({X = 0.5, Y = 1.0})
        box:SetVisibility(K.COLLAPSED)
        S[i] = {box = box, flag = flag, flag_state = {}, tb = tb, mic = mic, mic_state = {}, slot = slot}
    end
    return S
end

local function project(cam, x, y, z)
    -- a point of the world (cm) -> where it is on the canvas (units), its depth; nil behind the camera. Unreal's
    -- rotation: X forward, Y right, Z up; the fov across the whole width (as the app's camera_from_game)
    local P, Yw, R = math.rad(cam.P), math.rad(cam.Yw), math.rad(cam.R)
    local sp, cp, sy, cy, sr, cr = math.sin(P), math.cos(P), math.sin(Yw), math.cos(Yw), math.sin(R), math.cos(R)
    local dx, dy, dz = x - cam.X, y - cam.Y, z - cam.Z
    local d = dx * cp * cy + dy * cp * sy + dz * sp
    if d < 30 then return nil end
    local right = dx * (sr * sp * cy - cr * sy) + dy * (sr * sp * sy + cr * cy) + dz * (-sr * cp)
    local up = dx * (-(cr * sp * cy + sr * sy)) + dy * (cy * sr - cr * sp * sy) + dz * (cr * cp)
    local focal = (screen.w / 2) / math.tan(math.rad(math.max(10, math.min(170, cam.fov or 90))) / 2)
    return screen.w / 2 + focal * right / d, screen.h / 2 - focal * up / d, d
end

local function put_names(S, t)
    local N = rawget(_G, "ACRDAILY_NAMES")
    local list = {}
    if N and N.cam and N.t and t - N.t < 0.5 then
        for _, n in ipairs(N.list or {}) do
            local x, y, d = project(N.cam, n.x, n.y, n.z)
            if x and x > -300 and x < screen.w + 300 and y > -100 and y < screen.h + 100 then
                list[#list + 1] = {x = x, y = y, d = d, n = n}
            end
        end
        table.sort(list, function(a, b) return a.d < b.d end)
    end
    local placed = {}
    for i, s in ipairs(S) do
        local e = list[i]
        K.show(c, "nm.on" .. i, s.box, e ~= nil)
        if e then
            local has_flag = K.picture(s.flag, s.flag_state, e.n.flag)
            local has_mic = K.picture(s.mic, s.mic_state, e.n.mic)
            local half = 0.28 * NAME_SIZE * (utf8.len(e.n.text) or #e.n.text) + (has_flag and (FLAG_W + FLAG_GAP) / 2 or 0)
                + (has_mic and (FLAG_H + FLAG_GAP) / 2 or 0)
            local y = e.y
            local moved = true
            while moved do                             -- (out of the way of a nearer one's)
                moved = false
                for _, p in ipairs(placed) do
                    if math.abs(e.x - p.x) < half + p.half and math.abs(y - p.y) < NAME_ROW then
                        y, moved = y - NAME_ROW, true
                    end
                end
            end
            placed[#placed + 1] = {x = e.x, y = y, half = half}
            K.say(c, "nm.t" .. i, s.tb, e.n.text)
            K.tint(c, "nm.c" .. i, s.tb, e.n.colour)
            s.slot:SetPosition({X = e.x, Y = y})
        end
    end
end

-- the school's FREE ROAM over its activities (world.lua hands them over: _G.ACRDAILY_MARKS = {list = {{x, y, z (cm),
-- text, sub, img (the badge's PNG), colour, stars (0..3, -1 none), far (cm)}}}): a board as the open-world games put up
-- at theirs: its badge, its name in its colour, its stars and my best, how far; smaller the further, gone past `far`
local MARK_MAX, MARK_ICON, MARK_STAR = 16, 72, 20
local function build_marks(r)
    local S = {}
    for i = 1, MARK_MAX do
        local col = K.vbox(r.tree)
        local pic = K.image(r.tree, MARK_ICON, MARK_ICON)
        K.add(col, pic.box, {h = 2})
        local name = text(r.tree, 22, "bold", WHITE, {justify = 1, shadow = true, spacing = 60})
        K.add(col, name, {h = 2, pad = {0, 2, 0, 0}})
        local line = K.hbox(r.tree)
        local stars = {}
        for k = 1, 3 do
            local st = K.image(r.tree, MARK_STAR, MARK_STAR)
            K.add(line, st.box, {v = 2, pad = {k == 1 and 0 or 2, 0, 0, 0}})
            stars[k] = {pic = st, state = {}}
        end
        local sub = text(r.tree, 17, "semi", WHITE, {shadow = true})
        K.add(line, sub, {v = 2, pad = {8, 0, 0, 0}})
        K.add(col, line, {h = 2})
        local dist = text(r.tree, 16, "semi", "D4D4D8", {justify = 1, shadow = true})
        K.add(col, dist, {h = 2})
        local slot = r.canvas:AddChildToCanvas(col)
        slot:SetAutoSize(true)
        slot:SetAlignment({X = 0.5, Y = 1.0})
        col:SetRenderTransformPivot({X = 0.5, Y = 1.0})
        col:SetVisibility(K.COLLAPSED)
        S[i] = {col = col, pic = pic, pic_state = {}, name = name, stars = stars, line = line, sub = sub, dist = dist,
                slot = slot}
    end
    return S
end

local function put_marks(S, t)
    local N = rawget(_G, "ACRDAILY_NAMES")
    local M = rawget(_G, "ACRDAILY_MARKS")
    local list = {}
    if M and N and N.cam and N.t and t - N.t < 0.5 then
        local cam = N.cam
        for _, m in ipairs(M.list or {}) do
            local dd = math.sqrt((m.x - cam.X) ^ 2 + (m.y - cam.Y) ^ 2 + (m.z - cam.Z) ^ 2)
            if dd <= (m.far or 10000) and dd > 800 then          -- (100 m unless said: the user, 17 Dec 2026)
                local x, y = project(cam, m.x, m.y, m.z)
                if x and x > -200 and x < screen.w + 200 and y > -100 and y < screen.h + 200 then
                    list[#list + 1] = {x = x, y = y, d = dd, m = m}
                end
            end
        end
        table.sort(list, function(a, b) return a.d < b.d end)
    end
    for i, s in ipairs(S) do
        local e = list[i]
        K.show(c, "mk.on" .. i, s.col, e ~= nil)
        if e then
            local m = e.m
            K.picture(s.pic, s.pic_state, (m.img ~= "" and m.img) or nil)
            K.say(c, "mk.t" .. i, s.name, m.text)
            K.tint(c, "mk.c" .. i, s.name, m.colour)
            K.say(c, "mk.s" .. i, s.sub, m.sub or "")
            local n = tonumber(m.stars) or -1
            for k = 1, 3 do
                local st = s.stars[k]
                K.show(c, "mk.st" .. i .. "." .. k, st.pic.box, n >= 0)
                if n >= 0 then K.picture(st.pic, st.state, (k <= n) and M.star_on or M.star_off) end
            end
            K.say(c, "mk.d" .. i, s.dist, string.format("%d m", math.floor(e.d / 100 + 0.5)))
            -- (smaller the further: full size within 60 m, half at 600 m and beyond)
            local k = math.max(0.5, math.min(1.0, 1.0 - (e.d - 6000) / 108000))
            K.set(c, "mk.k" .. i, math.floor(k * 20) / 20, function(v) s.col:SetRenderScale({X = v, Y = v}) end)
            s.slot:SetPosition({X = e.x, Y = e.y})
        end
    end
end

-- the school's minimap (the user, 17 Dec 2026: "a circular map which follows where you are, shows circles of other
-- players around etc, add a nice border around the minimap"): the app's map picture (roammap.py; world.lua hands it
-- over in _G.ACRDAILY_MARKS.map = {img, x0, y0 (cm: the picture's top left), ppm (its pixels a metre), w, h, arrow,
-- dot, mouse, ring, north}) drawn as a round brush (Slate's rounded box, fully round: no material needed), only the
-- part round my car (the brush's UV region), turned so the way I look is up (the open-world games' minimaps); my arrow
-- in its middle pointing up; the others as dots where they are (on the rim, pointing their way, when further); the
-- mouse red; the ring over it all, the north badge going round it. M: the whole map.
local MAP_D, MAP_RANGE_M, MAP_DOTS = 300, 220.0, 32       -- (its width; the metres from its middle to its rim)
local MAP_RING = 332                                       -- (the ring's picture: roammap.ring_path's size)

local function set_pic(img, state, path)
    -- a picture on a plain image (its size given by its slot), only when it changed
    if state.path == path and state.tex and state.tex:IsValid() then return true end
    state.path = path
    local tex = K.texture(path)
    state.tex = tex
    if tex then pcall(function() img:SetBrushFromTexture(tex, false) end) end
    return tex ~= nil
end

local function img_in(cv, w, h, ax, ay)
    local i = K.new("Image", rawget(_G, "ACRDAILY_TREE_FOR_MAP"))
    local s = cv:AddChildToCanvas(i)
    s:SetSize({X = w, Y = h})
    s:SetAlignment({X = ax or 0.5, Y = ay or 0.5})
    return i, s
end

local function build_minimap(r)
    _G.ACRDAILY_TREE_FOR_MAP = r.tree
    local cv = K.new("CanvasPanel", r.tree)
    local slot = r.canvas:AddChildToCanvas(cv)
    slot:SetSize({X = MAP_RING, Y = MAP_RING})
    slot:SetAlignment({X = 0.0, Y = 1.0})
    local off = (MAP_RING - MAP_D) / 2
    local map, map_slot = img_in(cv, MAP_D, MAP_D, 0, 0)
    map_slot:SetPosition({X = off, Y = off})
    map:SetRenderTransformPivot({X = 0.5, Y = 0.5})
    -- today's SCHOOL DAILY's start, its badge (on the rim, its way, when further than the minimap shows); under the
    -- dots, made before them: those waiting at its start were hidden under it (game test, 20 Dec 2026)
    local daily, daily_slot = img_in(cv, 30, 30)
    daily:SetVisibility(K.COLLAPSED)
    local dots = {}
    for i = 1, MAP_DOTS do
        local d, s = img_in(cv, 18, 18)
        d:SetVisibility(K.COLLAPSED)
        dots[i] = {img = d, slot = s, state = {}}
    end
    local me, me_slot = img_in(cv, 30, 30)
    me_slot:SetPosition({X = MAP_RING / 2, Y = MAP_RING / 2})
    me:SetRenderTransformPivot({X = 0.5, Y = 0.5})
    me:SetRenderTransformAngle(-90.0)                      -- (its picture points right: up, the way I look)
    local ring, ring_slot = img_in(cv, MAP_RING, MAP_RING, 0, 0)
    ring_slot:SetPosition({X = 0, Y = 0})
    local north, north_slot = img_in(cv, 30, 30)
    local hint = text(r.tree, 14, "semi", "D4D4D8", {shadow = true, justify = 1})
    hint:SetText(FText("M  MAP"))
    local hs = cv:AddChildToCanvas(hint)
    hs:SetAutoSize(true)
    hs:SetAlignment({X = 0.5, Y = 0.0})
    hs:SetPosition({X = MAP_RING / 2, Y = -24})
    cv:SetVisibility(K.COLLAPSED)
    -- the whole map, M (the open-world games' map): the picture fitted to the screen's height, me and the others on it
    local big = K.panel(r.tree, {fill = "0A1428", alpha = 0.92, radius = 8, pad = {10, 10, 10, 10}})
    local bcol = K.vbox(r.tree)
    big:SetContent(bcol)
    local bsize = K.size(r.tree, nil, 400, 400)
    K.add(bcol, bsize)
    local bcv = K.new("CanvasPanel", r.tree)
    bsize:SetContent(bcv)
    local bmap, bmap_slot = img_in(bcv, 400, 400, 0, 0)
    local bdaily, bdaily_slot = img_in(bcv, 40, 40)        -- (under the dots, as the minimap's)
    bdaily:SetVisibility(K.COLLAPSED)
    local bdots = {}
    for i = 1, MAP_DOTS do
        local d, s = img_in(bcv, 18, 18)
        d:SetVisibility(K.COLLAPSED)
        bdots[i] = {img = d, slot = s, state = {}}
    end
    local bme, bme_slot = img_in(bcv, 34, 34)
    bme:SetRenderTransformPivot({X = 0.5, Y = 0.5})
    local bhint = text(r.tree, 16, "semi", "D4D4D8", {justify = 1})
    bhint:SetText(FText("M  CLOSE THE MAP"))
    K.add(bcol, bhint, {h = 2, pad = {0, 8, 0, 0}})
    local bslot = r.canvas:AddChildToCanvas(big)
    bslot:SetAutoSize(true)
    bslot:SetAlignment({X = 0.5, Y = 0.5})
    big:SetVisibility(K.COLLAPSED)
    return {cv = cv, slot = slot, map = map, map_state = {}, brush = nil, me = me, me_state = {}, dots = dots,
            ring = ring, ring_state = {}, north = north, north_slot = north_slot, north_state = {},
            big = big, bslot = bslot, bsize = bsize, bmap = bmap, bmap_slot = bmap_slot, bmap_state = {},
            bme = bme, bme_slot = bme_slot, bme_state = {}, bdots = bdots,
            daily = daily, daily_slot = daily_slot, daily_state = {},
            bdaily = bdaily, bdaily_slot = bdaily_slot, bdaily_state = {}}
end

-- M: the whole map on and off (only while the school's map is there: put_minimap)
if not rawget(_G, "ACRDAILY_KEYS_MAP") and type(RegisterKeyBind) == "function" and Key and Key.M then
    _G.ACRDAILY_KEYS_MAP = true
    pcall(RegisterKeyBind, Key.M, function() _G.ACRDAILY_BIGMAP = not rawget(_G, "ACRDAILY_BIGMAP") end)
end

-- the round brush: the map texture, its UV region the square round me, drawn as a fully rounded box (a circle)
local function round_brush(Mm, m, u0, v0, u1, v1)
    local ok, e = pcall(function()
        local b = Mm.map.Brush
        b.DrawAs = 4                                       -- (ESlateBrushDrawType::RoundedBox)
        b.UVRegion = {Min = {X = u0, Y = v0}, Max = {X = u1, Y = v1}, bIsValid = true}
        b.OutlineSettings.RoundingType = 1                 -- (ESlateBrushRoundingType::HalfHeightRadius: a circle)
        b.OutlineSettings.Width = 0.0
        Mm.map:SetBrush(b)
    end)
    if not ok and not Mm.said then
        Mm.said = true
        log("minimap brush: %s", tostring(e))
    end
end

local function put_bigmap(Mm, m, cam, list)
    local s = (screen.h * 0.8) / m.h
    local W, H = math.floor(m.w * s), math.floor(m.h * s)
    K.set(c, "bm.size", W .. "x" .. H, function()
        Mm.bsize:SetWidthOverride(W + 0.0)
        Mm.bsize:SetHeightOverride(H + 0.0)
        Mm.bmap_slot:SetSize({X = W, Y = H})
        Mm.bmap_slot:SetPosition({X = 0, Y = 0})
    end)
    K.set(c, "bm.at", screen.w .. "x" .. screen.h, function()
        Mm.bslot:SetPosition({X = screen.w / 2, Y = screen.h / 2})
    end)
    set_pic(Mm.bmap, Mm.bmap_state, m.img)
    local k = (m.ppm or 1) * s / 100
    if m.arrow then set_pic(Mm.bme, Mm.bme_state, m.arrow) end
    Mm.bme_slot:SetPosition({X = (cam.X - m.x0) * k, Y = (cam.Y - m.y0) * k})
    Mm.bme:SetRenderTransformAngle(cam.Yw)
    local dl = type(m.daily) == "table" and m.daily_img and m.daily_img ~= "" and m.daily or nil
    K.show(c, "bm.daily", Mm.bdaily, dl ~= nil)
    if dl then
        set_pic(Mm.bdaily, Mm.bdaily_state, m.daily_img)
        Mm.bdaily_slot:SetPosition({X = (dl.x - m.x0) * k, Y = (dl.y - m.y0) * k})
    end
    for i, d in ipairs(Mm.bdots) do
        local e = list[i]
        K.show(c, "bm.d" .. i, d.img, e ~= nil)
        if e then
            set_pic(d.img, d.state, e.pic)
            d.slot:SetPosition({X = (e.x - m.x0) * k, Y = (e.y - m.y0) * k})
        end
    end
end

local function put_minimap(Mm, t)
    local N = rawget(_G, "ACRDAILY_NAMES")
    local W = rawget(_G, "ACRDAILY_MARKS")
    local m = W and W.map
    local cam = N and N.cam and N.t and t - N.t < 0.5 and N.cam or nil
    local on = m ~= nil and cam ~= nil and m.img ~= nil
    local big = on and rawget(_G, "ACRDAILY_BIGMAP") == true
    K.show(c, "mm.on", Mm.cv, on and not big)
    K.show(c, "bm.on", Mm.big, big)
    if not on then return end
    -- the others (where their cars are drawn: the names' list), the mouse from its mark
    -- (everyone driving freely, wherever they are, when the app says: the user, 20 Dec 2026, "the map ... should show
    -- players currently freeroaming"; the name tags' list, the cars drawn near me, from an app before)
    -- (the whole map: everyone, the app's list every 2 s; the minimap: the cars drawn near me, every frame)
    local list = {}
    local everyone = big and type(m.players) == "table" and m.players or nil
    for _, n in ipairs(everyone or (N and N.list) or {}) do list[#list + 1] = {x = n.x, y = n.y, pic = m.dot} end
    for _, mk in ipairs((W and W.list) or {}) do
        if mk.text == "MOUSE" then list[#list + 1] = {x = mk.x, y = mk.y, pic = m.mouse} end
    end
    if big then
        put_bigmap(Mm, m, cam, list)
        return
    end
    K.set(c, "mm.at", screen.left .. "x" .. screen.h, function()
        -- (right of the game's own icon column at the left: under it at + 24, 17 Dec 2026)
        Mm.slot:SetPosition({X = screen.left + 110, Y = screen.h - 24})
    end)
    if m.ring then set_pic(Mm.ring, Mm.ring_state, m.ring) end
    if m.arrow then set_pic(Mm.me, Mm.me_state, m.arrow) end
    if m.north then set_pic(Mm.north, Mm.north_state, m.north) end
    if not set_pic(Mm.map, Mm.map_state, m.img) then return end
    -- the square of the picture round me, as UV (0..1), and the turn that puts the way I look up
    local ppm = m.ppm or 1
    local px, py = (cam.X - m.x0) / 100 * ppm, (cam.Y - m.y0) / 100 * ppm
    local half = MAP_RANGE_M * ppm
    round_brush(Mm, m, (px - half) / m.w, (py - half) / m.h, (px + half) / m.w, (py + half) / m.h)
    local turn = -90.0 - cam.Yw                            -- (the camera's yaw: its way, clockwise from +x, y down)
    Mm.map:SetRenderTransformAngle(turn)
    local a = math.rad(turn)
    local ca, sa = math.cos(a), math.sin(a)
    local R = MAP_D / 2
    local k = R / (MAP_RANGE_M * 100)                      -- (cm -> pixels of the circle)
    local cx, cy = MAP_RING / 2, MAP_RING / 2
    -- north: the picture's up (-y), turned, on the rim
    local na = math.rad(-90.0 + turn)
    Mm.north_slot:SetPosition({X = cx + (R + 10) * math.cos(na), Y = cy + (R + 10) * math.sin(na)})
    local dl = type(m.daily) == "table" and m.daily_img and m.daily_img ~= "" and m.daily or nil
    K.show(c, "mm.daily", Mm.daily, dl ~= nil)
    if dl then
        local dx, dy = (dl.x - cam.X) * k, (dl.y - cam.Y) * k
        local x, y = dx * ca - dy * sa, dx * sa + dy * ca
        local far = math.sqrt(x * x + y * y)
        if far > R - 14 then x, y = x / far * (R - 14), y / far * (R - 14) end
        set_pic(Mm.daily, Mm.daily_state, m.daily_img)
        Mm.daily_slot:SetPosition({X = cx + x, Y = cy + y})
    end
    for i, d in ipairs(Mm.dots) do
        local e = list[i]
        K.show(c, "mm.d" .. i, d.img, e ~= nil)
        if e then
            local dx, dy = (e.x - cam.X) * k, (e.y - cam.Y) * k
            local x, y = dx * ca - dy * sa, dx * sa + dy * ca
            local far = math.sqrt(x * x + y * y)
            if far > R - 9 then                            -- (further than the map shows: on its rim, their way)
                x, y = x / far * (R - 9), y / far * (R - 9)
            end
            set_pic(d.img, d.state, e.pic)
            d.slot:SetPosition({X = cx + x, Y = cy + y})
        end
    end
end

local function build()
    local r = K.root(50)
    if not r then return nil end
    r.col = build_column(r)
    r.gate = build_gate(r)
    r.names = build_names(r)
    r.marks = build_marks(r)
    r.minimap = build_minimap(r)
    for _, x in ipairs({r.col.col, r.col.strip, r.col.note, r.col.board, r.col.card, r.gate.box}) do
        x:SetVisibility(K.COLLAPSED)
    end
    for _, x in ipairs(r.col.b_rows) do x.box:SetVisibility(K.COLLAPSED) end
    c = {}
    _G.ACRDAILY_HUD_WIDGET = r.w                    -- (for working on it: the reload below takes it off first)
    log("displays made")
    return r
end

-- ---------------------------------------------------------------------- the displays, as the app says
local KIND = {good = GREEN, off = RULE, bad = RED, soft = WHITE}

local function num(x, d) return tonumber(x) or d end

local function place_column(A, hud)
    -- dock: under the game's timer; top / bottom: the middle of the screen (VR: where UEVR's plane is easiest to read)
    local key = hud.place .. "/" .. hud.scale .. "/" .. screen.w .. "x" .. screen.h
    K.set(c, "a.place", key, function()
        local k = K.clamp(num(hud.scale, 1.0), 0.6, 3.0)
        if hud.place == "top" or hud.place == "bottom" then
            local y = hud.place == "top" and 0.12 or 0.95
            A.slot:SetAnchors({Minimum = {X = 0.5, Y = y}, Maximum = {X = 0.5, Y = y}})
            A.slot:SetAlignment({X = 0.5, Y = hud.place == "top" and 0.0 or 1.0})
            A.slot:SetPosition({X = 0.0, Y = 0.0})
            A.col:SetRenderTransformPivot({X = 0.5, Y = hud.place == "top" and 0.0 or 1.0})
            A.anim.dx, A.anim.dy = 0, hud.place == "top" and -20 or 20
        else
            A.slot:SetAnchors({Minimum = {X = 0.0, Y = 0.0}, Maximum = {X = 0.0, Y = 0.0}})
            A.slot:SetAlignment({X = 0.0, Y = 0.0})
            A.slot:SetPosition({X = screen.left + DOCK.x, Y = DOCK.y + 0.0})
            A.col:SetRenderTransformPivot({X = 0.0, Y = 0.0})
            A.anim.dx, A.anim.dy = -24, 0
        end
        A.col:SetRenderScale({X = k, Y = k})
    end)
end

-- ---------------------------------------------------------------------- a card's keys, back to the app
-- A card's keys do its buttons: each key row says its key (F8 / F9 / F10, or the ones picked in the app's SETTINGS:
-- nextcard.KEYS) and its action. F1 to F12 are caught by UE4SS while the game has the keyboard; the press only noted
-- here (its callback may come off the game thread), done on the next frame. Said to the app in
-- %APPDATA%\ACR Daily\ingame-actions.txt: "ACRACT <session>.<n> <card id> <action> [<text>]" (ingamehud.Actions).
local ACT_FILE = DIR .. "ingame-actions.txt"
local act_f, act_n = nil, 0
local SESSION = tostring(os.time())
local typing = {on = false}

local function act(card_id, action, words)
    if not act_f then act_f = io.open(ACT_FILE, "w") end
    if not act_f then return end
    act_n = act_n + 1
    local clean = (tostring(words or ""):gsub("[\r\n]+", " "))
    local line = string.format("ACRACT %s.%d %s %s %s", SESSION, act_n, card_id, action, clean)
    act_f:seek("set", 0)
    act_f:write(line .. "\n" .. string.rep(" ", math.max(0, 1200 - #line)) .. "\n")   -- (a longer one before: blanked)
    act_f:flush()
end

-- (once for the game's life: a reload keeps them; ACRDAILY_KEYS was F8 / F9 / F10 / Esc only, before 0.1.5.49)
if not rawget(_G, "ACRDAILY_KEYS_ALL") and type(RegisterKeyBind) == "function" and Key then
    _G.ACRDAILY_KEYS_ALL = true
    local had = rawget(_G, "ACRDAILY_KEYS") and {F8 = true, F9 = true, F10 = true, ESCAPE = true} or {}
    local all = {"ESCAPE"}
    for n = 1, 12 do all[#all + 1] = "F" .. n end
    for _, k in ipairs(all) do
        if not had[k] then pcall(RegisterKeyBind, Key[k], function() _G.ACRDAILY_KEY = k end) end
    end
end
local OLD_KEYS = {F8 = "drive", F9 = "comment", F10 = "close"}   -- (an app before 0.1.5.49: rows without an action)

local WBL = nil
local function focus_game()
    pcall(function()
        if not (WBL and WBL:IsValid()) then WBL = StaticFindObject("/Script/UMG.Default__WidgetBlueprintLibrary") end
        WBL:SetFocusToGameViewport()
    end)
end

local function key_of(cd, k)
    -- -> the action of the card's row for key k ("drive", "comment", "close"), or nil
    for _, row in ipairs(cd and cd.key or {}) do
        local x = split(row, "\t")
        if x[1] == k then return (x[4] and x[4] ~= "" and x[4]) or OLD_KEYS[k] end
    end
    return nil
end

local function key_for(cd, action)
    -- -> the key of the card's row for that action, or nil
    for _, row in ipairs(cd and cd.key or {}) do
        local x = split(row, "\t")
        if ((x[4] and x[4] ~= "" and x[4]) or OLD_KEYS[x[1]]) == action then return x[1] end
    end
    return nil
end

local function open_to_keys(A, on)
    -- the box can take the keyboard only if nothing it is in is HitTestInvisible: while typing, they let it
    for _, w in ipairs({ui and ui.w, A.col, A.card, A.c_box}) do
        if w and w:IsValid() then w:SetVisibility(on and K.SELF_HIT or K.NOT_HIT) end
    end
end

-- The comment box takes a mouse click while a card with it is up: the displays' root and the column, the card, its body
-- let the click through to it (SelfHitTestInvisible), everything else of the displays stays out of the mouse's way
-- (HitTestInvisible), so the game's own buttons under them still work. Off: the root alone takes none again.
local function hit_only(panel, keep)
    pcall(function()
        local n = panel:GetChildrenCount()
        for i = 0, n - 1 do
            local ch = panel:GetChildAt(i)
            if ch and ch:IsValid() and not (keep and ch:GetAddress() == keep:GetAddress()) then
                if ch:GetVisibility() ~= K.COLLAPSED then ch:SetVisibility(K.NOT_HIT) end
            end
        end
    end)
end

local function clickable(A, on, box, t)
    local want = (on and "on" or "off") .. (box and "b" or "")
    if typing.on then return end
    -- (again every half second while clickable: the displays' own show / hide set their parts back to NOT_HIT)
    if A.click_state == want and not (on and box and t and t - (A.click_t or 0) > 0.5) then return end
    A.click_state, A.click_t = want, t
    pcall(function()
        if on and box then
            ui.w:SetVisibility(K.SELF_HIT)
            hit_only(ui.canvas, A.col)
            A.col:SetVisibility(K.SELF_HIT)
            hit_only(A.col, A.card_size)
            A.card_size:SetVisibility(K.SELF_HIT)
            A.card:SetVisibility(K.SELF_HIT)
            hit_only(A.cbody, A.c_click)
            A.cbody:SetVisibility(K.SELF_HIT)
            A.c_click:SetVisibility(K.VISIBLE)
        else
            ui.w:SetVisibility(K.NOT_HIT)
            A.c_click:SetVisibility(box and K.NOT_HIT or K.COLLAPSED)
        end
    end)
end

local function stop_typing(A)
    typing.on = false
    _G.ACRDAILY_TYPING = nil                             -- (appui.lua: RANKED's chat keys work again)
    A.c_edit:SetVisibility(K.COLLAPSED)
    A.c_text:SetVisibility(K.NOT_HIT)
    open_to_keys(A, false)
    A.click_state = nil                                  -- (the box clickable again, as the card says: clickable)
    focus_game()                                         -- (the keyboard back to the game)
end

local function start_typing(A, cd)
    typing.on, typing.id, typing.esc_t = true, cd.id, nil
    _G.ACRDAILY_TYPING = true                            -- (appui.lua: a T typed here never opens RANKED's chat, 28 Nov 2026)
    open_to_keys(A, true)
    A.c_text:SetVisibility(K.COLLAPSED)
    A.c_edit:SetVisibility(K.VISIBLE)
    A.c_edit:SetText(FText(cd.text == "-" and "" or cd.text))
    A.c_edit:SetKeyboardFocus()
    act(cd.id, "typing")
end

local function keys(A, cd, t)
    -- a key pressed since the last frame, and the comment box while it is being typed in
    local k = rawget(_G, "ACRDAILY_KEY")
    _G.ACRDAILY_KEY = nil
    if typing.on then
        if not cd or cd.id ~= typing.id then             -- (the card went meanwhile)
            stop_typing(A)
        elseif k == "ESCAPE" or (k and k == key_for(cd, "close")) then   -- (not sent)
            typing.esc_t = t
            stop_typing(A)
        elseif not A.c_edit:HasKeyboardFocus() then      -- (Enter: the box lets go of the keyboard: sent)
            if not (typing.esc_t and t - typing.esc_t < 0.3) then
                local ok, words = pcall(function() return A.c_edit:GetText():ToString() end)
                act(cd.id, "comment", ok and words or "")
            end
            stop_typing(A)
        end
        return
    end
    -- a click on the comment box: writing, as its key (clickable)
    local pressed = false
    pcall(function() pressed = cd ~= nil and cd.text ~= nil and A.c_click:IsPressed() end)
    if pressed and not A.click_was then
        A.click_was = true
        start_typing(A, cd)
        return
    end
    A.click_was = pressed
    -- (a key no card here takes: kept for the post-race interview over the stage, appui.lua: its comment key, the old
    -- card's F9, records or opens its box; the user, 2 Dec 2026)
    local what = k and cd and key_of(cd, k) or nil
    if k and not what then _G.ACRDAILY_FREEKEY = {k = k, at = os.clock()} end   -- (or the ghost cars' key: appui.lua)
    if not what then return end
    if what == "drive" then
        act(cd.id, "drive")
    elseif what == "close" then
        act(cd.id, "close")
    elseif what == "comment" and cd.text then
        start_typing(A, cd)
    end
end

local function put_card(A, cd, clock, t, dt)
    A.card_anim.want = cd and 1 or 0
    anim_step(A.card_anim, A.card, dt)
    clickable(A, cd ~= nil, cd ~= nil and cd.text ~= nil, t)
    keys(A, cd, t)
    if not cd then return end
    K.say(c, "c.title", A.c_title, cd.title)
    K.tint(c, "c.title_c", A.c_title, cd.title_c ~= "-" and cd.title_c or FG2)
    K.say(c, "c.what", A.c_what, cd.what)
    local box = cd.text ~= nil
    -- (a comment box: its line, "How did it go? One line.", in the box while it is empty, not on a row of its own)
    K.show(c, "c.line", A.c_line, cd.line ~= nil and not box)
    K.say(c, "c.line_t", A.c_line, cd.line)
    K.show(c, "c.box", A.c_box, box)
    if box then
        local words = cd.text == "-" and "" or cd.text
        if not typing.on then
            K.say(c, "c.text", A.c_text, words ~= "" and words or (cd.line or "…"))
            K.tint(c, "c.text_c", A.c_text, words ~= "" and WHITE or MUTED)
        end
        local n = typing.on and (utf8.len((A.c_edit:GetText():ToString())) or 0) or (utf8.len(words) or #words)
        K.say(c, "c.count", A.c_count, string.format("%d / %s", n, cd.max or "200"))
        K.set(c, "c.typing", typing.on, function(on)    -- (typing: the box lit, the card's edge white)
            K.outline(A.c_box, K.lin(on and WHITE or RULE), on and 2.0 or 1.0)
        end)
    end
    K.show(c, "c.note", A.c_note, cd.note ~= nil)
    K.say(c, "c.note_t", A.c_note, cd.note)
    K.show(c, "c.msg", A.c_msg, cd.msg ~= nil)
    if cd.msg then
        K.say(c, "c.msg_t", A.c_msg, cd.msg)
        K.tint(c, "c.msg_c", A.c_msg, cd.msg_c)
    end
    for i, row in ipairs(A.c_keys) do
        local x = cd.key[i] and split(cd.key[i], "\t")
        K.show(c, "c.k" .. i, row.row, x ~= nil)
        if x then
            local words = x[2]
            if typing.on and ((x[4] and x[4] ~= "" and x[4]) or OLD_KEYS[x[1]]) == "comment" then
                words = "ENTER ✓"                        -- (typing: Enter sends, the close key doesn't)
            end
            K.say(c, "c.kk" .. i, row.key, x[1])
            K.say(c, "c.kw" .. i, row.words, words)
            K.fill(c, "c.kc" .. i, row.chip, x[3] == "1" and RED or WHITE)
            K.tint(c, "c.kt" .. i, row.key, x[3] == "1" and WHITE or INK)
        end
    end
    K.show(c, "c.bar", A.c_bar.outer, cd.left ~= nil and not typing.on)
    if cd.left and clock.when then
        local left = num(cd.left, 0) - math.max(0, t - clock.here) * 1000
        K.bar_set(A.c_bar, left / num(cd.span, 1), RED)
    end
end

local function put_column(A, p, note, bd, cd, hud, clock, t, dt)
    A.anim.want = (p or note or bd or cd) and 1 or 0
    anim_step(A.anim, A.col, dt)
    if not A.anim.shown then return end
    place_column(A, hud)
    -- the strip
    A.strip_anim.want = p and 1 or 0
    anim_step(A.strip_anim, A.strip, dt)
    if p then
        local logo = K.picture(A.brand_pic, A.brand_state, p.logo)       -- ACR Daily's logo (its name without the file)
        K.show(c, "a.brand_t", A.brand_t, not logo)
        local colour = p.chip_bg ~= "-" and p.chip_bg or (KIND[p.kind] or WHITE)
        if A.chip_was ~= colour then
            A.chip_from = A.chip_col or K.lin(colour)
            A.chip_was, A.chip_t0, A.chip_done = colour, t, false
        end
        if not A.chip_done then                         -- (its colour comes in; the last frame sets it exactly, even
            local k = K.out3((t - (A.chip_t0 or t)) / 0.3)    -- when a hitch jumped the whole fade)
            A.chip_col = K.mix(A.chip_from or K.lin(colour), K.lin(colour), k)
            A.chip:SetBrushColor(A.chip_col)
            pop(A.chip, A.chip_t0, t, 0.12, 0.3)
            A.chip_done = k >= 1
        end
        K.tint(c, "a.chip_c", A.chip_t, p.chip_fg)
        K.say(c, "a.chip_t", A.chip_t, p.chip)
        K.show(c, "a.dot", A.dot, p.dot == "1")
        K.fill(c, "a.dot_c", A.dot, p.chip_fg)
        local pos = p.pos ~= nil and p.pos ~= ""
        K.show(c, "a.pos", A.pos, pos)
        if pos then K.say(c, "a.pos_t", A.pos_t, p.pos) end
        local mode = p.mode ~= nil and p.mode ~= ""
        K.show(c, "a.mode", A.mode, mode)
        if mode then
            K.say(c, "a.mode_t", A.mode_t, p.mode)
            K.tint(c, "a.mode_c", A.mode_t, p.mode_c)
        end
        local line = p.line ~= nil and p.line ~= ""
        K.show(c, "a.line", A.line, line)
        if line then
            K.say(c, "a.line_t", A.line_t, p.line)
            K.tint(c, "a.line_c", A.line_t, p.line_c)
        end
        -- the clock (only when the driver asked for ours): a running one moved on here every frame, never back
        local shown = p.time
        if p.run and clock.when then
            local ms = num(p.run, 0) + math.min(AHEAD_S, math.max(0, t - clock.here)) * 1000
            if A.run_ms and ms < A.run_ms and A.run_ms - ms < 400 then ms = A.run_ms end
            A.run_ms = ms
            shown = K.clock(ms, 1)                      -- (tenths: hundredths are a blur at a glance)
        else
            A.run_ms = nil
        end
        K.show(c, "a.clock", A.clock, shown ~= nil and shown ~= "")
        if shown then
            K.say(c, "a.clock_t", A.clock_t, shown)
            K.tint(c, "a.clock_c", A.clock_t, p.time_c)
        end
    end
    -- the note: slides in; a bar while the time is on its way
    A.note_anim.want = note and 1 or 0
    anim_step(A.note_anim, A.note, dt)
    if note then
        local edge = note.edge ~= "-" and note.edge or note.head_c
        K.fill(c, "n.edge", A.note_edge, edge)
        K.fill(c, "n.bg", A.note, note.bg, 0.94)
        K.say(c, "n.head", A.note_head, note.head)
        K.tint(c, "n.head_c", A.note_head, note.head_c)
        local checks = note.check or {}
        K.show(c, "n.ct", A.check_title, #checks > 0)
        if #checks > 0 then
            K.say(c, "n.ct_t", A.check_title, note.check_title ~= "-" and note.check_title or "")
            K.tint(c, "n.ct_c", A.check_title, note.fg)
        end
        for i, r in ipairs(A.check_rows) do
            local s = checks[i]
            K.show(c, "n.k" .. i, r.box, s ~= nil)
            if s then
                local x = split(s, "\t")
                K.say(c, "n.kw" .. i, r.what, x[1] or "")
                K.say(c, "n.kn" .. i, r.now, x[2] or "")
                K.say(c, "n.km" .. i, r.want, x[3] or "")
                K.fill(c, "n.kd" .. i, r.mark, note.dot_c)
            end
        end
        for i, l in ipairs(A.note_lines) do
            local s = note.point[i]
            K.show(c, "n.row" .. i, l.row, s ~= nil)
            if s then
                K.say(c, "n.t" .. i, l.text, s)
                K.tint(c, "n.c" .. i, l.text, note.fg)
                K.fill(c, "n.d" .. i, l.dot, note.dot_c)
            end
        end
        K.show(c, "n.bar", A.note_bar.outer, note.bar ~= nil)
        if note.bar == "wait" then                      -- (a piece going across: nothing to measure yet)
            local x = (t % 1.6) / 1.6
            K.bar_set(A.note_bar, 0.3, note.bar_c)
            A.note_bar.fill:SetRenderTranslation({X = (x * 1.3 - 0.3) * A.note_bar.w, Y = 0.0})
            A.bar_wait = true
        elseif note.bar then
            if A.bar_wait then
                A.note_bar.fill:SetRenderTranslation({X = 0.0, Y = 0.0})
                A.bar_wait = false
            end
            K.bar_set(A.note_bar, num(note.bar, 0), note.bar_c)
        end
    end
    -- the split's standings, its rows one after another
    A.board_anim.want = bd and 1 or 0
    if bd and not A.board_was then A.board_t = t end
    A.board_was = bd ~= nil
    anim_step(A.board_anim, A.board, dt)
    if bd then
        K.say(c, "b.title", A.b_title, bd.title)
        K.say(c, "b.pos", A.b_pos, bd.pos)
        K.tint(c, "b.pos_c", A.b_pos, bd.pos:match("^P1 ") and RED or WHITE)
        for i, rw in ipairs(A.b_rows) do
            local s = bd.row[i]
            rw.anim.want = (s and t - (A.board_t or t) > 0.07 * i) and 1 or 0
            anim_step(rw.anim, rw.box, dt)
            if s then
                local x = split(s, "\t")
                local me = x[4] == "1"
                K.say(c, "b.p" .. i, rw.pos, x[1])
                K.say(c, "b.n" .. i, rw.name, x[2])
                K.say(c, "b.g" .. i, rw.gap, x[3])
                K.fill(c, "b.bg" .. i, rw.box, RED, me and 0.3 or 0.0)
                K.tint(c, "b.pc" .. i, rw.pos, me and WHITE or MUTED)
                K.tint(c, "b.nc" .. i, rw.name, me and WHITE or SOFT)
                K.tint(c, "b.gc" .. i, rw.gap, me and WHITE or SOFT)
            end
        end
        local pb = bd.pb ~= nil and bd.pb ~= ""
        K.show(c, "b.pb", A.b_pb, pb)
        if pb then
            K.say(c, "b.pb_t", A.b_pb, bd.pb)
            K.tint(c, "b.pb_c", A.b_pb, bd.pb_c)
        end
    end
    put_card(A, cd, clock, t, dt)
end

local MODE = {ready = RED, wait = RED, turn = GREEN, ["break"] = AMBER, late = ORANGE}

-- WATCH on meanwhile (p.side): the board smaller at the right edge, a little under the middle, not over the broadcast's
-- driver bar or its tower (the user, 28 Nov 2026: "could be a bit smaller, on the side ... not to cover the main screen")
local GATE_SIDE = 0.6
-- On the stage (the start line, after the finish, the break): the top right corner, a little smaller. In the middle
-- under the km bar it covered the road and the game's start countdown ("I can't see shit especially if i am trying to
-- stop at the marshal", #158, 18 Dec 2026). A triple screen's (wider than 3:1): its middle one's, as the small board.
local GATE_TOP, GATE_EDGE = 0.8, 24
local function gate_right()
    return screen.w / screen.h > 3.0 and screen.w - screen.left or screen.w
end
local function place_gate(G, side)
    local right = gate_right()
    if G.side == side and (side or G.right == right) then return end
    G.side, G.right = side, right
    pcall(function()
        if side then
            G.slot:SetAnchors({Minimum = {X = 1.0, Y = 0.5}, Maximum = {X = 1.0, Y = 0.5}})
            G.slot:SetAlignment({X = 1.0, Y = 0.5})
            G.slot:SetPosition({X = -24.0, Y = 40.0})
            G.box:SetRenderTransformPivot({X = 1.0, Y = 0.5})
            G.box:SetRenderScale({X = GATE_SIDE, Y = GATE_SIDE})
            G.anim.dx, G.anim.dy = 40, 0
        else
            G.slot:SetAnchors({Minimum = {X = 0.0, Y = 0.0}, Maximum = {X = 0.0, Y = 0.0}})
            G.slot:SetAlignment({X = 1.0, Y = 0.0})
            G.slot:SetPosition({X = right - GATE_EDGE, Y = GATE_EDGE + 0.0})
            G.box:SetRenderTransformPivot({X = 1.0, Y = 0.0})
            G.box:SetRenderScale({X = GATE_TOP, Y = GATE_TOP})
            G.anim.dx, G.anim.dy = 40, 0
        end
        G.anim.drawn = nil                             -- (its slide set again from the new side)
    end)
end

local function put_gate(G, p, clock, t, dt)
    if p then place_gate(G, p.side == "1") end
    G.anim.want = p and 1 or 0
    anim_step(G.anim, G.box, dt)
    if not p then
        G.mode = nil
        return
    end
    local accent = p.accent ~= "-" and p.accent or MODE[p.mode] or RED
    -- the mode changed: its colour comes in, its word pops
    if G.mode ~= p.mode or G.accent ~= accent then
        G.from = G.colour or K.lin(accent)
        G.mode, G.accent, G.mode_t, G.col_done = p.mode, accent, t, false
    end
    local k = K.out3((t - (G.mode_t or t)) / 0.35)
    local col = K.mix(G.from or K.lin(accent), K.lin(accent), k)
    G.colour = col
    local turn = p.mode == "turn"
    if not G.col_done or turn then                     -- (the last frame of the fade sets it exactly, even after a hitch)
        local glow = turn and (0.5 + 0.5 * math.sin(t * math.pi * 2)) or 0      -- (your turn: the edge breathes)
        K.outline(G.box, col, 2.0 + 3.0 * glow)
        G.head:SetColorAndOpacity(K.slate(col))
        G.bar.fill:SetBrushColor(col)
        G.col_done = k >= 1
    elseif G.glowing then
        K.outline(G.box, col, 2.0)
    end
    G.glowing = turn
    pop(G.head, G.mode_t, t, 0.25, 0.42)
    local logo = K.picture(G.logo, G.logo_state, p.logo)
    K.show(c, "g.series", G.series, not logo)                -- (its name only without its logo: the logo says it)
    K.say(c, "g.series_t", G.series, p.series)
    K.say(c, "g.stage", G.stage_t, p.stage)
    -- one word big; a longer one (YOUR RALLY IS READY, another language's) smaller, never into the countdown
    local n = utf8.len(p.head or "") or #(p.head or "")
    K.set(c, "g.head_size", n <= 7 and 72 or (n <= 12 and 54 or 38), function(v) K.font(G.head, v, "bold", 30) end)
    K.say(c, "g.head", G.head, p.head)
    -- the time left, counted down here; its bar drains; the last five seconds each pop
    local big = p.big
    if p.left and clock.when then
        local left = num(p.left, 0) - math.max(0, t - clock.here) * 1000
        big = K.left(left)
        K.bar_set(G.bar, left / num(p.span, 1))
        local secs = math.ceil(left / 1000)
        if secs <= 5 and secs ~= G.last_sec and (p.mode == "turn" or p.mode == "wait") then G.sec_t = t end
        G.last_sec = secs
    end
    K.show(c, "g.bar", G.bar.outer, p.left ~= nil)
    K.show(c, "g.big", G.big, big ~= nil and big ~= "")
    K.say(c, "g.big_t", G.big, big)
    K.tint(c, "g.big_c", G.big, (p.mode == "turn" or p.mode == "late") and accent or WHITE)
    pop(G.big, G.sec_t, t, 0.16, 0.32)
    K.show(c, "g.line", G.line, p.line ~= nil and p.line ~= "")
    K.say(c, "g.line_t", G.line, p.line)
    for i, rw in ipairs(G.rows) do
        local s = p.row[i]
        K.show(c, "g.r" .. i, rw.box, s ~= nil)
        if s then
            local x = split(s, "\t")
            local me, state = x[5] == "1", x[4]
            K.say(c, "g.p" .. i, rw.pos, x[1])
            K.say(c, "g.n" .. i, rw.name, x[2])
            K.say(c, "g.w" .. i, rw.what, x[3])
            K.fill(c, "g.bg" .. i, rw.box, state == "turn" and GREEN or WHITE, me and 0.14 or (state == "turn" and 0.14 or 0.0))
            K.tint(c, "g.pc" .. i, rw.pos, me and WHITE or MUTED)
            K.tint(c, "g.nc" .. i, rw.name, me and WHITE or SOFT)
            K.tint(c, "g.wc" .. i, rw.what, state == "turn" and GREEN or SOFT)
        end
    end
    K.show(c, "g.rule", G.rule, p.rule ~= nil and p.rule ~= "")
    K.say(c, "g.rule_t", G.rule, p.rule)
    local drive = p.drive ~= nil and p.drive ~= ""
    K.show(c, "g.drive", G.drive, drive)
    if drive then K.say(c, "g.drive_t", G.drive_t, p.drive) end
end

-- RANKED's small board: where the big one isn't (the game's PAUSE menu over the stage, the results screen, the Service
-- Park, a stage loading: the app says mini = 1 off the stage, results_up the results screen), a small one in the bottom right corner, so the time to your
-- turn is always in sight (the user, 18 Dec 2026: "you should always see the timer and know when you're next", above
-- all with the game's automatic start, no drive from the Service Park to the line). On triple screens (wider than 3:1)
-- the bottom right of the middle screen. Its own widget, over the game's menus (z MINI_Z), so it stays up while the game
-- is paused and everything else of ours is put away. The stage, one word, the countdown, its bar, one line.
local MINI_W, MINI_Z, MINI_EDGE = 320, 60, 24
local mini = nil
local function build_mini()
    local r = K.root(MINI_Z)
    if not r then return nil end
    local tree = r.tree
    local box = K.panel(tree, {fill = PANEL, alpha = 0.9, radius = 6, outline = RED, outline_w = 2})
    local slot = r.canvas:AddChildToCanvas(box)
    slot:SetAutoSize(true)
    slot:SetAnchors({Minimum = {X = 0.0, Y = 0.0}, Maximum = {X = 0.0, Y = 0.0}})
    slot:SetAlignment({X = 1.0, Y = 1.0})
    slot:SetPosition({X = 1920.0 - MINI_EDGE, Y = 1080.0 - MINI_EDGE})
    box:SetRenderTransformPivot({X = 1.0, Y = 1.0})
    local body = K.vbox(tree)
    box:SetContent(K.size(tree, body, MINI_W, nil))
    local m = {w = r.w, box = box, slot = slot, anim = anim(30, 0, 0.3, 0.2), c = {}}
    m.stage = text(tree, 15, "semi", FG2, {spacing = 60})
    K.add(body, m.stage, {pad = {14, 10, 14, 0}})
    local mid = K.hbox(tree)
    K.add(body, mid, {pad = {14, 0, 14, 2}})
    m.head = text(tree, 38, "bold", RED, {spacing = 30})
    K.add(mid, m.head, {fill = true, v = 2})
    m.big = text(tree, 38, "bold", WHITE)
    K.add(mid, m.big, {v = 2, pad = {10, 0, 0, 0}})
    m.bar = K.bar(tree, MINI_W - 28, 4, RULE, RED)
    K.add(body, m.bar.outer, {pad = {14, 0, 14, 6}, h = 1})
    m.line = text(tree, 15, "semi", SOFT, {wrap = true})
    K.add(body, m.line, {pad = {14, 0, 14, 10}})
    box:SetVisibility(K.COLLAPSED)
    _G.ACRDAILY_MINI_WIDGET = r.w                   -- (for working on it: the reload below takes it off first)
    log("small board made")
    return m
end

local function put_mini(p, hud, clock, t, dt)
    if mini and not (mini.w:IsValid() and mini.w:IsInViewport()) then mini = nil end   -- (a level load emptied it)
    if not mini then
        if not p or frame % 15 ~= 0 then return end
        mini = build_mini()
        if not mini then return end
    end
    local m, mc = mini, mini.c
    m.anim.want = p and 1 or 0
    anim_step(m.anim, m.box, dt)
    if not p then
        m.mode = nil
        return
    end
    -- the screen's bottom right; a triple screen's (wider than 3:1): its middle one's, where the game's HUD is. (Top
    -- right, it covered the Service Park's repair times: "bottom right seems clear of info", #158, 19 Dec 2026)
    local right = gate_right()
    local sc = math.max(0.6, math.min(3.0, num(hud.scale, 1)))
    K.set(mc, "pos", string.format("%.0f/%.0f/%.2f", right, screen.h, sc), function()
        m.slot:SetPosition({X = right - MINI_EDGE, Y = screen.h - MINI_EDGE})
        m.box:SetRenderScale({X = sc, Y = sc})
    end)
    local accent = p.accent ~= "-" and p.accent or MODE[p.mode] or RED
    if m.mode ~= p.mode then m.mode, m.mode_t = p.mode, t end
    local turn = p.mode == "turn"
    local glow = turn and (0.5 + 0.5 * math.sin(t * math.pi * 2)) or 0            -- (your turn: the edge breathes)
    K.set(mc, "edge", accent .. string.format("/%.1f", glow), function()
        K.outline(m.box, K.lin(accent), 2.0 + 2.0 * glow)
    end)
    K.set(mc, "accent", accent, function(v)
        m.head:SetColorAndOpacity(K.slate(K.lin(v)))
        m.bar.fill:SetBrushColor(K.lin(v))
    end)
    pop(m.head, m.mode_t, t, 0.2, 0.4)
    K.say(mc, "stage", m.stage, p.stage)
    local n = utf8.len(p.head or "") or #(p.head or "")
    K.set(mc, "head_size", n <= 7 and 38 or (n <= 12 and 28 or 20), function(v) K.font(m.head, v, "bold", 30) end)
    K.say(mc, "head", m.head, p.head)
    local big = p.big
    if p.left and clock.when then
        local left = num(p.left, 0) - math.max(0, t - clock.here) * 1000
        big = K.left(left)
        K.bar_set(m.bar, left / num(p.span, 1))
    end
    K.show(mc, "bar", m.bar.outer, p.left ~= nil)
    K.show(mc, "big", m.big, big ~= nil and big ~= "")
    K.say(mc, "big_t", m.big, big)
    K.tint(mc, "big_c", m.big, (turn or p.mode == "late") and accent or WHITE)
    K.show(mc, "line", m.line, p.line ~= nil and p.line ~= "")
    K.say(mc, "line_t", m.line, p.line)
end

-- ---------------------------------------------------------------------- for working on it (never for players)
-- While %APPDATA%\ACR Daily\hud-dev.on exists, hud.lua and hudkit.lua are loaded again when they change on disk (their
-- widget taken off first), without restarting the game. (Not UE4SS's own hot reload: that one crashed the game.)
local DEV_FLAG = DIR .. "hud-dev.on"
local HERE = (debug.getinfo(1, "S").source or ""):match("^@(.*[/\\])") or ""
local dev = {sizes = nil, next = nil}
local DEV_COPY = rawget(_G, "ACRDAILY_HUD_COPY")  -- (this one loaded again by the first: the first one looks for changes)
_G.ACRDAILY_HUD_COPY = nil

local function dev_reload()
    if DEV_COPY then return nil end
    local flag = io.open(DEV_FLAG, "r")
    if not flag then return nil end
    flag:close()
    local sizes = ""
    for _, n in ipairs({"hud.lua", "hudkit.lua"}) do
        local h = io.open(HERE .. n, "rb")
        if h then
            sizes = sizes .. tostring(h:seek("end")) .. "/"
            h:close()
        end
    end
    if dev.sizes == nil then dev.sizes = sizes end
    if sizes == dev.sizes then return nil end
    dev.sizes = sizes
    local shown = rawget(_G, "ACRDAILY_HUD_WIDGET")         -- (the one on screen, whichever copy made it)
    if shown and shown:IsValid() then shown:RemoveFromParent() end
    _G.ACRDAILY_HUD_WIDGET = nil
    local small = rawget(_G, "ACRDAILY_MINI_WIDGET")
    if small and small:IsValid() then small:RemoveFromParent() end
    _G.ACRDAILY_MINI_WIDGET = nil
    ui = nil
    mini = nil
    package.loaded["hudkit"] = nil
    _G.ACRDAILY_HUD_COPY = true
    local ok, fresh = pcall(dofile, HERE .. "hud.lua")
    _G.ACRDAILY_HUD_COPY = nil
    log("dev: loaded again: %s", ok and "ok" or tostring(fresh))
    return ok and fresh or nil
end

-- ---------------------------------------------------------------------- every frame
local data, clock = nil, {}
local last_t = nil
local tick

function M.tick(t)
    local slow = rawget(_G, "SLOW")
    if frame % 60 == 0 and not (slow and slow.moving) then   -- (it opens a file: not on the game's thread while driving)
        local fresh = dev_reload()
        if fresh then dev.next = fresh end
    end
    if dev.next then
        frame = frame + 1
        return dev.next.tick(t)
    end
    return tick(t)
end

function tick(t)
    frame = frame + 1
    local dt = last_t and math.min(0.1, math.max(0, t - last_t)) or 0.016
    last_t = t
    say_replay(t)
    local seq, when, panels = parse(read_file(t))
    if seq and seq ~= last_seq then
        -- (the first one read is only noted: a file left by an app that has since closed must not show for STALE_S as
        -- the game starts; a running app writes again within half a second)
        if last_seq ~= nil then
            last_new_t, data = t, panels
            clock.when = when
            clock.here = app_to_here(when, t)
        end
        last_seq = seq
    end
    local fresh = last_new_t and t - last_new_t < STALE_S and data
    if fresh and (data.hud or {}).replay ~= "show" and game_page(t) then fresh = nil end
    if ui and not (ui.w:IsValid() and ui.w:IsInViewport()) then           -- (a stage loaded: the viewport emptied)
        ui = nil
    end
    -- (no card drawn: a key pressed is the interview's or the ghost cars' to take, keys(). Nothing of ours in the column
    -- is that too: put_column stops there, and the key was kept, heard by no one, until a display came up)
    if not fresh or paused(t) or not ui or not (ui.on and ui.col.anim.shown) then
        local k = rawget(_G, "ACRDAILY_KEY")
        _G.ACRDAILY_KEY = nil
        if k then _G.ACRDAILY_FREEKEY = {k = k, at = os.clock()} end
    end
    -- RANKED's board: the big one on the stage; the small one where it isn't (the app's mini, the game paused, or its
    -- results screen up; WATCH's at the side stays there)
    local gate_p = fresh and data.gate or nil
    local res = results_up(t)
    -- (the car setup page up: nothing of ours over it but that small board, the time to your start)
    local fitting = fresh and setup_page(t)
    local small = gate_p and (gate_p.mini == "1" or paused(t) or ((res or fitting) and gate_p.side ~= "1")) and gate_p or nil
    if small then measure(t) end
    put_mini(small, fresh and data.hud or {}, clock, t, dt)
    if small then gate_p = nil end
    if not fresh or paused(t) or fitting then
        if ui and ui.on then
            ui.w:SetVisibility(K.COLLAPSED)
            ui.on = false
        end
        return
    end
    if not ui then
        if frame % 15 ~= 0 then return end                                -- (tried a few times a second)
        ui = build()
        if not ui then return end
        screen.at = -1
    end
    if not ui.on then
        ui.w:SetVisibility(K.NOT_HIT)
        ui.on = true
    end
    measure(t)
    local hud = data.hud or {}
    hud.place, hud.scale = hud.place or "dock", hud.scale or "1"
    put_column(ui.col, data.acr, data.note, data.board, data.card, hud, clock, t, dt)
    put_gate(ui.gate, gate_p, clock, t, dt)
    put_names(ui.names, t)
    if ui.marks then put_marks(ui.marks, t) end
    if ui.minimap then put_minimap(ui.minimap, t) end
end

_G.ACRDAILY_GAME_PAGE = game_page                         -- (appui.lua GONE: its words off the game's replay)
M._game_page = game_page                                -- (tests: test_mod_searches.lua)
M._say_replay = say_replay
M._setup_page = setup_page                              -- (tests: test_mod_searches.lua)
M._results_up = results_up                              -- (tests: test_mod_results.lua)

return M
