-- main.lua's class_for (what a ghost is made from), its own code run outside the game with stand-ins (test_mod_ghostclass.py).
-- arg[1]: main.lua. Prints "ok" or fails.
local src = assert(io.open(arg[1], "rb")):read("a"):gsub("\r\n", "\n")
local from = assert(src:find("local classes = {}", 1, true))
local to = assert(src:find("local function skinned(actor)", from, true)) - 1
local function obj(ok) return {IsValid = function() return ok end} end
local here = {}                                          -- the classes the game has loaded
local env = setmetatable({StaticFindObject = function(p) return here[p] or obj(false) end, LoadAsset = function() end, log = function() end},
                         {__index = _G})
local class_for = assert(load(src:sub(from, to) .. "\nreturn class_for", "main", "t", env))()
local mine, film = obj(true), obj(true)
local car = {SuspensionsMesh = obj(true), GetClass = function() return mine end}
local camera = {SuspensionsMesh = obj(false), GetClass = function() return film end}
here["/Game/A.A_C"] = obj(true)
assert(class_for("/Game/A.A_C", car) == here["/Game/A.A_C"] and class_for("/Game/A.A_C", camera) == here["/Game/A.A_C"], "its own car")
assert(class_for("-", car) == mine and class_for("/Game/B.B_C", car) == mine, "a car not known, or not here: as yours")
-- the stage's film: the player's pawn is its camera
assert(class_for("-", camera) == nil and class_for("/Game/B.B_C", camera) == nil, "never a second camera")
assert(class_for("-", {GetClass = function() return film end}) == nil)
assert(src:find("if not cls then return nil end\n    local a = gs:BeginDeferredActorSpawnFromClass(UEHelpers.GetWorld(), cls", 1, true), "none made then")
print("ok")
