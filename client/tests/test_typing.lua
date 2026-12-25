-- appui.lua's box for the interview / RANKED's chat over a stage, its own code run with made-up widgets (test_typing.py).
-- arg[1]: appui.lua
local src = assert(io.open(arg[1], "rb")):read("a"):gsub("\r\n", "\n")
local from = assert(src:find("local chatbox = nil ", 1, true))
local to = assert(src:find("local function game_menu(on)", from, true)) - 1
local said, focus, box = {}, nil, nil
local function widget(words)
    local w = {words = words or ""}
    function w:IsValid() return not self.dead end
    function w:RemoveFromParent() self.gone = true end
    function w:AddToViewport() end
    function w:SetIsFocusable() end
    function w:HasKeyboardFocus() assert(not self.dead, "touched after its level went") return focus == self end
    function w:SetKeyboardFocus() focus = self end
    function w:GetText() local s = self.words return {ToString = function() return s end} end
    function w:AddChildToCanvas() return setmetatable({}, {__index = function() return function() end end}) end
    return w
end
local env = setmetatable({
    K = {new = function() return widget() end}, UEHelpers = {GetGameInstance = function() return widget() end,
        GetPlayerController = function() return {} end}, DIR = os.tmpname(), Z = 1, frame = 0,
    StaticFindObject = function() return {SetInputMode_UIOnlyEx = function() end, SetInputMode_GameOnly = function() end} end,
    ov_scale = function() return 1, 1920, 1080, 0 end,
    build = function(P, n) box = widget(n.c.c.s) P.edits[1] = {w = box} return widget() end,
    tell = function(what, rest) said[#said + 1] = what .. " " .. tostring(rest) end,
}, {__index = _G})
local lib = assert(load(src:sub(from, to) .. "\nreturn {open = chat_open, tick = chat_tick, close = chat_close, HOLD = HOLD, " ..
                        "up = function() return chatbox ~= nil end}", "appui", "t", env))()
_G.ACRDAILY_APPKEYS, _G.ACRDAILY_APPCLICK_ON = true, true

local t = 100.0
local function run(s, quiz, key, stay)
    for _ = 1, math.floor(s * 60) do
        t = t + 1 / 60
        env.frame = env.frame + 1
        lib.tick(t, key, false, quiz ~= false, nil, stay ~= false)
        key = nil
    end
end
local function fresh(words)
    said = {}
    lib.HOLD.left(t)                                    -- (the click on TYPE)
    lib.open(t, "quiz", words or "", "hint")
    focus = box
    run(1.0)
    assert(lib.up(), "open")
end
local function has(s) for _, x in ipairs(said) do if x == s then return true end end return false end

-- the game takes the keyboard (its results screen refreshed): the same box has it again, its words not touched
fresh()
local first = box
box.words = "Lost the rear"
for _ = 1, 5 do focus = nil run(0.5) assert(lib.up() and focus == first, "the keyboard back") run(1.0) end
assert(#said == 0, "nothing sent while typing")
-- Enter: done, the words kept
lib.HOLD.left(t) focus = nil run(0.1)
assert(not lib.up() and has("text quiz.words Lost the rear"), "Enter ends it")

-- Enter heard two frames after the keyboard went: ended too
fresh("x") focus = nil run(2 / 60) lib.HOLD.left(t) run(0.1)
assert(not lib.up(), "a late Enter")

-- the interview missing from the app's state for a moment: the box stays; for good: it goes, its words kept
fresh("abc") run(1.0, false) assert(lib.up(), "a refresh") run(1.0) assert(lib.up())
run(2.5, false) assert(not lib.up() and has("text quiz.words abc"), "over")

-- the PAUSE menu / the pages over it: away at once
fresh("p") run(0.05, true, nil, false) assert(not lib.up(), "paused")

-- a game that takes the keyboard all the time: let go in the end
fresh("q")
for _ = 1, 40 do if lib.up() then focus = nil run(0.12) end end
assert(not lib.up(), "no tug of war")

-- no keys heard (an older UE4SS): as before, the keyboard gone ends it
fresh("k") _G.ACRDAILY_APPKEYS = false focus = nil run(0.1)
assert(not lib.up(), "no keys heard")
os.remove(env.DIR) os.remove(env.DIR .. "typing.on")
print("ok")
