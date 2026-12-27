-- cine.lua with a made-up game: lua test_mod_cine.lua <cine.lua>
-- A set is built a few pieces a frame, what isn't loaded yet asked for again; then seen: the level's sun and sky out, the
-- view on its camera, a cut by the app's word; away again, nothing stays and the level is as it was. Nothing the engine
-- may have cleared away meanwhile is used again.
local actors, views, asked, late = {}, {}, {}, {}
local age = 0                                            -- (one up each time the engine clears what nobody uses)
local function obj(t) t.IsValid = t.IsValid or function(s) return not s.dead end return t end
local function thing(path)
    local o = {path = path, born = age}
    function o:IsValid() return true end
    return o
end
local function use(o) assert(o.born == age, "used after the engine cleared it away: " .. tostring(o.path)) return o end
local function comp(a)
    local c = obj({SetMobility = function() end, SetCollisionEnabled = function(_, v) a.coll = v end, SetCastShadow = function() end,
                   SetStaticMesh = function(_, m) a.mesh = use(m).path end, SetSkinnedAssetAndUpdate = function(_, m) a.mesh = use(m).path end,
                   SetMaterial = function(_, _i, m) a.mat = use(m).path end, GetMaterial = function() return obj({}) end, SetForcedLOD = function() end,
                   CreateDynamicMaterialInstance = function() return obj({SetVectorParameterValue = function(_, n, v) a.dyed = a.dyed or {} a.dyed[n] = v end}) end,
                   PlayAnimation = function(_, an) a.anim = use(an).path end, SetPosition = function() end,
                   SetIntensityUnits = function(_, u) a.units = u end, SetIntensity = function(_, i) a.light = i end, SetLightColor = function() end,
                   SetAttenuationRadius = function() end, SetSourceRadius = function() end, SetCastShadows = function() end,
                   SetVolumetricScatteringIntensity = function() end, SetOuterConeAngle = function() end, SetInnerConeAngle = function() end,
                   SetConstraintAspectRatio = function() end, SetFieldOfView = function(_, f) a.fov = f end, PostProcessSettings = {}})
    return c
end
local gs = obj({BeginDeferredActorSpawnFromClass = function(_, _w, cls, t)
        local a = {cls = use(cls).path, at = t.Translation}
        local c = comp(a)
        for _, n in ipairs({"RootComponent", "StaticMeshComponent", "SkeletalMeshComponent", "LightComponent", "CameraComponent"}) do a[n] = c end
        a.SetActorEnableCollision = function(_, on) a.solid = on end
        a.K2_DestroyActor = function() a.dead = true end
        a.K2_SetActorLocation = function(_, l) a.at = l end
        a.K2_SetActorLocationAndRotation = function(_, l, r) a.at, a.rot = l, r end
        actors[#actors + 1] = obj(a)
        return a
    end, FinishSpawningActor = function() end})
local menu_cam = obj({name = "the menu's own camera"})
local pc = obj({PlayerCameraManager = {GetCameraLocation = function() return {X = 100, Y = 200, Z = 300} end}, view = menu_cam})
function pc:GetViewTarget() return self.view end
function pc:SetViewTargetWithBlend(v) self.view = v views[#views + 1] = v end
package.loaded.UEHelpers = {GetWorld = function() return obj({}) end, GetGameplayStatics = function() return gs end,
                            GetPlayerController = function() return pc end}
function StaticFindObject(path)
    asked[path] = (asked[path] or 0) + 1
    if late[path] and asked[path] <= late[path] then return nil end
    if path:find("NoSuch", 1, true) then return nil end
    return thing(path)
end
function LoadAsset() end
function FName(n) return n end
local sun = obj({on = true, GetFullName = function() return "DirectionalLightComponent /Game/Levels/Menu.Menu:PersistentLevel.Sky.Sun" end})
local moon = obj({on = false, GetFullName = function() return "DirectionalLightComponent /Game/Levels/Menu.Menu:PersistentLevel.Sky.Moon" end})
for _, l in ipairs({sun, moon}) do
    l.IsVisible = function(s) return s.on end
    l.SetVisibility = function(s, on) s.on = on end
end
function FindAllOf(k) return k == "DirectionalLightComponent" and {sun, moon} or nil end
local real = print
print = function() end
local M = dofile(arg[1])
print = real

local function d(key, n, extra)
    local s = {key = key, parts = {{m = "block", x = 0, y = 0, z = -0.5, s = {5, 5, 1}, mat = "Props/Snow"}, {m = "ball", x = 1, y = 0, z = 3, s = {.1, .1, .1}, col = "FFD9A0", glow = 30},
                                   {m = "Props/Tent/SM_Tent", x = 6, y = 0, z = 0}},
               people = {{id = "dan", wear = {"People/SK_Suit", "People/SK_Head"}, cols = {"24406B", "15181E"}, anim = "Anim/Stand", x = 1, y = 2, z = 0, yaw = 90}},
               lamps = {{k = "spot", x = 0, y = 0, z = 4, pitch = -30, yaw = 0, cd = 500}}, fog = {}, ev = -2,
               cam = {n = n, s = 4, from = {-5, 0, 1.6}, to = {-4, 0, 1.6}, look = {0, 0, 1.5}, look2 = {0, 0, 1.5}, fov = 40, eye = n * 10}}
    for k, v in pairs(extra or {}) do s[k] = v end
    return s
end
local t = 10
local function run(data, n) for _ = 1, n or 40 do t = t + 1 / 60 print = function() end M.tick(data, "Menu", t) print = real end end
local function alive() local k = 0 for _, a in ipairs(actors) do if not a.dead then k = k + 1 end end return k end

-- the tent and the bright ball's own material not loaded at first: waited for, not left out
late["/Game/Props/Tent/SM_Tent.SM_Tent"], late["/Engine/EngineMaterials/EmissiveMeshMaterial.EmissiveMeshMaterial"] = 3, 1
run(d("a", 1), 1)
assert(not M.ready() and pc.view == menu_cam and sun.on, "not seen before it stands")
run(d("a", 1))
assert(M.ready() and M.state() == "on a", "stands: " .. M.state())
local meshes = {}
for _, a in ipairs(actors) do if a.mesh then meshes[a.mesh] = a end assert(a.solid == false, "never solid") end
assert(meshes["/Game/Props/Tent/SM_Tent.SM_Tent"], "the tent, once loaded")
assert(meshes["/Game/People/SK_Suit.SK_Suit"].anim == "/Game/Anim/Stand.Stand" and meshes["/Game/People/SK_Head.SK_Head"].anim, "the head moves with its body")
assert(meshes["/Game/People/SK_Suit.SK_Suit"].dyed["Layer01 - BaseColorModulation"] and not meshes["/Game/People/SK_Head.SK_Head"].dyed, "the clothes dyed, not the face")
assert(meshes["/Engine/BasicShapes/Cube.Cube"].mat == "/Game/Props/Snow.Snow", "the ground of snow")
assert(math.abs(meshes["/Game/Props/Tent/SM_Tent.SM_Tent"].at.X - 700) < 0.01 and meshes["/Game/Props/Tent/SM_Tent.SM_Tent"].at.Z > 150000, "far over the menu's level")
assert(pc.view ~= menu_cam and pc.view.cls:find("CameraActor"), "the view on its camera")
assert(not sun.on and not moon.on, "the level's sun out")
-- a cut
local eye = nil
for _, a in ipairs(actors) do if a.cls:find("PointLight") then eye = a end end
assert(eye.light == 10, "the eye light of the shot")
run(d("a", 2), 1)
assert(eye.light == 20 and #views == 1, "a cut is the same camera, put elsewhere")
run(d("a", 2), 300)
assert(math.abs(pc.view.at.X - (100 - 400)) < 1, "gone where the shot goes: " .. pc.view.at.X)
-- away: nothing stays, the level as it was
run(nil, 2)
assert(alive() == 0 and M.state() == "off", "all of it away")
assert(sun.on and not moon.on and pc.view == menu_cam, "the sun back, the moon as it was, the view too")
-- the engine clears away what nobody uses; the same set again
age = age + 1
run(d("a", 3))
assert(M.ready(), "again, everything looked for anew")
-- another set takes its place
run(d("b", 4))
assert(M.state() == "on b" and not sun.on, "another one in its place: " .. M.state())
run(nil, 2)
-- one that can't be made: told, once, and the level untouched
local bad = d("c", 5, {parts = {{m = "Props/NoSuch1", x = 0, y = 0}, {m = "Props/NoSuch2", x = 0, y = 0}, {m = "Props/NoSuch3", x = 0, y = 0}}})
run(bad, 200)
assert(M.state() == "failed c" and alive() == 0 and sun.on and pc.view == menu_cam, "given up: " .. M.state())
run(nil, 2)
assert(M.state() == "off")
-- the level gone with it (a stage loading): nothing of the old one is touched
run(d("a", 6))
local n = #views
print = function() end
M.tick(nil, "Stage", t + 1)
print = real
assert(M.state() == "off" and #views == n, "another level: left alone")
print("ok")
