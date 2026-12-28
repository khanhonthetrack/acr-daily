-- appui.lua's note over a stage once the app has gone, its own code run with made-up widgets (test_app_gone.py).
-- arg[1]: appui.lua
local src = assert(io.open(arg[1], "rb")):read("a"):gsub("\r\n", "\n")
local from = assert(src:find("local function strip_drop(S)", 1, true))
local to = assert(src:find("-- (GONE ends)", from, true)) - 1
local shown, made, clock, over, pressed = nil, 0, 0, false, false
local state = {}
local function root()
    local P = {w = {}}
    local w = P.w
    function w:IsValid() assert(not self.dead, "touched after its level went") return true end
    function w:IsInViewport() return shown == P end
    function w:RemoveFromParent() if shown == P then shown = nil end end
    function w:SetVisibility(v) P.vis = v end
    P.canvas = {AddChildToCanvas = function() return setmetatable({}, {__index = function() return function() end end}) end}
    shown, made = P, made + 1
    return P
end
local env = setmetatable({
    K = {root = root, SELF_HIT = 4}, Z = 1, state = state, drive = {race_time = function() return clock end},
    ov_scale = function() return 1, 1920, 1080, 0 end,
    build = function(P, n)
        local col = n.c.t == "row" and n.c.c[1] or nil
        P.says = col and col.c[2].s or n.c.s
        local x = n.c.t == "row" and n.c.c[2]
        if x then
            P.buttons = {{id = x.id, btn = {IsValid = function() return true end, IsPressed = function() return pressed end,
                                            SetIsFocusable = function(_, v) P.keys = v end}}}
        end
        return {SetVisibility = function(_, v) P.body_vis = v end}
    end,
    mouse_over = function() return over end,
}, {__index = _G})
local got = assert(load(src:sub(from, to) .. "\nreturn {GONE, flash, FLASH}", "appui", "t", env))()
local GONE, flash = got[1], got[2]
local words = {title = "CLOSED", start = "start", run = "run", finish = "finish"}
local t, app, mine = 100.0, true, true
local function go(s, step)
    step = step or 0.25
    local stop = t + s
    while t < stop - 1e-6 do
        t = t + step
        if app then state.seq_t = t end
        GONE.tick(t, state.seq_t ~= nil and t - state.seq_t < 4.0, mine, words)
    end
end
local function says() return shown and shown.says end
local function back() app = true go(1) assert(not says(), "the app back") end

-- never there in this game: nothing to say
app = false go(60) assert(not says(), "no app at all")
-- closed on the start line: said, and it stays until the app is back
back() app = false go(10) assert(not says(), "a moment is not gone")
go(4) assert(says() == "start") go(300) assert(says() == "start" and made == 1, "stays, made once") back()
-- the app busy, or a level that took a minute to load: not gone
app = false go(9) back() app = false go(60, 60) assert(not says(), "a loading level") back()
-- closed in a run: said for a while, away, and again past the line (the same words: it wasn't timed)
clock = 50 app = false go(13) assert(says() == "run") go(16) assert(not says(), "out of the way") go(60) assert(not says())
_G.ACRDAILY_FINISH = {at = t} go(1) assert(says() == "run") go(60) assert(says() == "run", "over") back()
-- closed just before the line or on it: nothing to send either
_G.ACRDAILY_FINISH = nil go(5) app = false go(2) _G.ACRDAILY_FINISH = {at = t} go(20) assert(says() == "run", "2 s before the line") back()
_G.ACRDAILY_FINISH = {at = t} go(1) app = false go(20) assert(says() == "run", "1 s after the line") back()
-- closed on the results screen: the app has the run
_G.ACRDAILY_FINISH = {at = t} go(10) app = false go(20) assert(says() == "finish")
-- its X: a click elsewhere is nothing; on it, away until the app is back
GONE.click(true) assert(says() == "finish", "clicked elsewhere")
over = true GONE.click(false) assert(says() == "finish", "the mouse over it, not clicked")
GONE.click(true) assert(not says(), "put away") go(60) assert(not says(), "stays away") GONE.click(true)
back() app = false go(20) assert(says() == "finish", "the app closed once more: said again")
-- over the game's replay or Photo Mode: not there, and back after it
local replay = true
_G.ACRDAILY_GAME_PAGE = function() return replay end
go(1) assert(not says(), "over a replay") replay = false go(1) assert(says() == "finish", "after it")
_G.ACRDAILY_GAME_PAGE = nil
-- (the game lets the mouse through to the X alone, and says it is over it only then; the click heard by the button itself)
assert(shown.vis == 4 and shown.body_vis == 4 and shown.keys == false, "the X takes the mouse, the rest nothing")
over, pressed = false, true GONE.click(false) assert(not says()) pressed = false
-- the next stage loaded: the old widget never touched again, and before its start the app can still be opened in time
GONE.new_world() go(1) assert(says() == "finish", "put away for that stage only")
shown.w.dead = true shown = nil GONE.new_world() _G.ACRDAILY_FINISH = nil clock = 0
go(1) assert(says() == "start") back()
-- a stage of the game's own, the menus: nothing
mine = false app = false go(60) assert(not says(), "not ours")
-- an app from before this: no words, no error
mine, words = true, nil go(5) assert(not says())
-- the app's own few words: there while it says them, drawn once
made = 0 flash("GHOST CARS OFF") flash("GHOST CARS OFF") assert(says() == "GHOST CARS OFF" and made == 1 and shown.vis == nil)
flash("GHOST CARS ON") assert(says() == "GHOST CARS ON") flash(nil) assert(not says()) flash(nil)
print("ok")
