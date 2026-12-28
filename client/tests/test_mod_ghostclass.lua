-- main.lua's class_for (what a ghost is made from), its own code run outside the game with stand-ins (test_mod_ghostclass.py).
-- arg[1]: main.lua. Prints "ok" or fails.
local src = assert(io.open(arg[1], "rb")):read("a"):gsub("\r\n", "\n")
local from = assert(src:find("local classes = {}", 1, true))
local to = assert(src:find("local function skinned(actor)", from, true)) - 1
local function obj(ok) return {IsValid = function() return ok end} end
local here = {}                                          -- the classes the game has loaded
local clock, asked, blocked, KSL = 100, {}, {}, nil
KSL = {MakeSoftClassPath = function(_, p) return p end, Conv_SoftClassPathToSoftClassRef = function(_, p) return p end,
       LoadAssetClass = function(_, _, p) asked[#asked + 1] = p end}
local env = setmetatable({StaticFindObject = function(p) return p:find("KismetSystemLibrary") and KSL or here[p] or obj(false) end,
                          LoadAsset = function(p) blocked[#blocked + 1] = p end, log = function() end, LOAD = {}, FName = tostring,
                          UEHelpers = {GetWorld = function() end, GetPlayerController = function() end},
                          os = {clock = function() return clock end}}, {__index = _G})
local class_for = assert(load(src:sub(from, to) .. "\nreturn class_for", "main", "t", env))()
local mine, film = obj(true), obj(true)
local car = {SuspensionsMesh = obj(true), GetClass = function() return mine end}
local camera = {SuspensionsMesh = obj(false), GetClass = function() return film end}
here["/Game/A.A_C"] = obj(true)
assert(class_for("/Game/A.A_C", car) == here["/Game/A.A_C"] and class_for("/Game/A.A_C", camera) == here["/Game/A.A_C"], "its own car")
assert(class_for("-", car) == mine, "a car not known: as yours")
-- a model not loaded yet: asked of the game's own loader once, no car of it meanwhile, never the blocking way
assert(class_for("/Game/D.D_C", car) == nil and class_for("/Game/D.D_C", car) == nil, "being loaded: none yet")
assert(class_for("/Game/B.B_C", car) == nil, "one at a time")
assert(#asked == 1 and asked[1] == "/Game/D.D_C" and #blocked == 0, "asked once, the game not held up")
assert(class_for("/Game/A.A_C", car) == here["/Game/A.A_C"], "one that is there: at once")
here["/Game/D.D_C"], clock = obj(true), clock + 1
assert(class_for("/Game/D.D_C", car) == nil, "found: a moment more")
clock = clock + 0.5
assert(class_for("/Game/D.D_C", car) == here["/Game/D.D_C"] and #blocked == 0, "then it")
-- one that isn't there at all: the old way once, then as yours
assert(class_for("/Game/B.B_C", car) == nil and asked[2] == "/Game/B.B_C")
clock = clock + 9
assert(class_for("/Game/B.B_C", car) == mine and #blocked == 1 and class_for("/Game/B.B_C", car) == mine and #blocked == 1, "not here: as yours")
-- the stage's film: the player's pawn is its camera
assert(class_for("-", camera) == nil and class_for("/Game/B.B_C", camera) == nil, "never a second camera")
assert(class_for("-", {GetClass = function() return film end}) == nil)
assert(src:find("if not cls then return nil end\n    local a = gs:BeginDeferredActorSpawnFromClass(UEHelpers.GetWorld(), cls", 1, true), "none made then")
print("ok")
