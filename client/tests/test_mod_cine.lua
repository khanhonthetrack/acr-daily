-- cine.lua with a made-up game: lua test_mod_cine.lua <cine.lua>
-- A set is built a few pieces a frame, what isn't loaded yet asked for again; then seen: the level's sun and sky out, the
-- view on its camera, a cut by the app's word; away again, nothing stays and the level is as it was. Nothing the engine
-- may have cleared away meanwhile is used again. People come and go, a car of many pieces drives with its lamps, a board has
-- its word on it and goes with who holds it, their hands up behind it all along; snow falls; the set's own sun is left on.
-- The menu's own cameras, a sequence that asks for the view again every frame, never get it while a set is seen.
local actors, views, asked, late = {}, {}, {}, {}
local frame, slow, pc, menu_cam = 0, {}, nil, nil        -- (slow: a mesh the graphics card has nothing for before that frame)
local age = 0                                            -- (one up each time the engine clears what nobody uses)
local function obj(t)
    t.IsValid = t.IsValid or function(s) return not s.dead end
    t.GetAddress = t.GetAddress or function(s) return tostring(s) end
    return t
end
local function thing(path)
    local o = {path = path, born = age}
    function o:IsValid() return true end
    return o
end
-- a movement that has both hands up from 3 to 9 s of its 12, and down for the rest of it
local function wrist(pos) return pos > 3.0 and pos < 9.0 and 122.0 or 84.0 end
local function use(o) assert(o.born == age, "used after the engine cleared it away: " .. tostring(o.path)) return o end
local function comp(a)
    local c = obj({SetMobility = function() end, SetCollisionEnabled = function(_, v) a.coll = v end, SetCastShadow = function() end,
                   SetStaticMesh = function(_, m) a.mesh = use(m).path end, SetSkinnedAssetAndUpdate = function(_, m) a.mesh = use(m).path end,
                   SetMaterial = function(_, _i, m) a.mat = use(m).path end, GetMaterial = function() return obj({}) end, GetNumMaterials = function() return 2 end, SetForcedLOD = function() end,
                   CreateDynamicMaterialInstance = function() return obj({SetVectorParameterValue = function(_, n, v) a.dyed = a.dyed or {} a.dyed[n] = v end, SetScalarParameterValue = function() end, SetTextureParameterValue = function(_, _n, x) use(x) end}) end,
                   PlayAnimation = function(_, an) a.anim = use(an).path end, SetPosition = function(_, s) a.pos = s end, GetPosition = function() return a.pos or 0 end,
                   SetPlayRate = function(_, r) a.rate = r end, GetNumBones = function() return 3 end,
                   GetBoneName = function(_, i) return {ToString = function() return ({"pelvis", "hand_l", "hand_r"})[i + 1] end} end,
                   GetSocketLocation = function() return {X = 0, Y = 0, Z = a.at.Z + (a.anim:find("Down") and 84.0 or wrist(a.pos or 0))} end,
                   SetIntensityUnits = function(_, u) a.units = u end, SetIntensity = function(_, i) a.light = i end, SetLightColor = function() end,
                   SetAttenuationRadius = function() end, SetSourceRadius = function() end, SetCastShadows = function() end,
                   SetVolumetricScatteringIntensity = function() end, SetOuterConeAngle = function() end, SetInnerConeAngle = function() end,
                   K2_SetText = function(_, s) a.text = s end, SetWorldSize = function() end, SetHorizontalAlignment = function() end,
                   SetVerticalAlignment = function() end, SetTextRenderColor = function() end, AddInstance = function() a.drops = (a.drops or 0) + 1 end,
                   GetFullName = function() return a.cls .. "Component Menu:PersistentLevel." .. tostring(a) end, IsVisible = function() return a.lit ~= false end,
                   SetVisibility = function(_, on) a.lit = on end, RecaptureSky = function() a.taken = (a.taken or 0) + 1 end,
                   SetConstraintAspectRatio = function() end, SetFieldOfView = function(_, f) a.fov = f end, PostProcessSettings = {}})
    return c
end
local gs = obj({BeginDeferredActorSpawnFromClass = function(_, _w, cls, t)
        local a = {cls = use(cls).path, at = t.Translation}
        local c = comp(a)
        for _, n in ipairs({"RootComponent", "StaticMeshComponent", "SkeletalMeshComponent", "LightComponent", "CameraComponent", "TextRender"}) do a[n] = c end
        a.SetActorHiddenInGame = function(_, on) a.hidden = on end
        a.K2_AttachToActor = function(_, to) a.on = to end
        a.AddComponentByClass = function() return c end
        a.SetActorEnableCollision = function(_, on) a.solid = on end
        a.K2_DestroyActor = function() a.dead = true end
        a.WasRecentlyRendered = function() return pc.view ~= menu_cam and frame >= (slow[a.mesh] or 0) end
        a.K2_SetActorLocation = function(_, l) a.at = l end
        a.K2_SetActorLocationAndRotation = function(_, l, r) a.at, a.rot = l, r end
        actors[#actors + 1] = obj(a)
        return a
    end, FinishSpawningActor = function() end})
menu_cam = obj({name = "the menu's own camera", GetFullName = function() return "AcrCineCameraActor Menu:PersistentLevel.Cam" end})
local orbit = obj({name = "the one round the car", GetFullName = function() return "BC_OrbitCamera_C Menu:PersistentLevel.Orbit" end})
local seq = obj({PlaybackSettings = {bDisableCameraCuts = false},
                 GetFullName = function() return "LevelSequencePlayer Menu:PersistentLevel.LevelSequenceActor_1.AnimationPlayer" end})
pc = obj({PlayerCameraManager = {GetCameraLocation = function() return {X = 100, Y = 200, Z = 300} end}, view = menu_cam})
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
function FText(s) return s end
local sun = obj({on = true, GetFullName = function() return "DirectionalLightComponent /Game/Levels/Menu.Menu:PersistentLevel.Sky.Sun" end})
local moon = obj({on = false, GetFullName = function() return "DirectionalLightComponent /Game/Levels/Menu.Menu:PersistentLevel.Sky.Moon" end})
for _, l in ipairs({sun, moon}) do
    l.IsVisible = function(s) return s.on end
    l.SetVisibility = function(s, on) s.on = on end
end
function FindAllOf(k)
    if k == "LevelSequencePlayer" then return {seq} end
    if k ~= "DirectionalLightComponent" then return nil end
    local all = {sun, moon}
    for _, a in ipairs(actors) do if not a.dead and a.cls:find("DirectionalLight") then all[#all + 1] = a.LightComponent end end
    return all
end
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
-- (after the mod's turn the menu's sequence has its own, every frame, as in the game: the view on its camera, if it may)
local function run(data, n)
    for _ = 1, n or 40 do
        t, frame = t + 1 / 60, frame + 1
        print = function() end
        M.tick(data, "Menu", t)
        print = real
        if not seq.PlaybackSettings.bDisableCameraCuts then pc.view = menu_cam end
    end
end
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
-- another of the menu's cameras takes the view: had back in the same frame, and by one more call only
pc.view = orbit
run(d("a", 2), 1)
assert(pc.view ~= orbit and pc.view.cls and pc.view.cls:find("CameraActor") and #views == 2, "the view taken back")
run(d("a", 2), 30)
assert(#views == 2, "asked for once, not every frame: " .. #views)
-- away: nothing stays, the level as it was
run(nil, 2)
assert(seq.PlaybackSettings.bDisableCameraCuts == false, "the menu's sequence has its cameras back")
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
-- everything a scene can have
local function rich(n, cue)
    local p = {id = "signe", hair = "CFCBC2", wear = {"People/SK_Coat", "People/SK_Marshal_Hair_1"}, anim = "Anim/Stand", x = 0, y = 0, z = 0, yaw = 0, gone = not cue or nil,
               go = cue and {n = 1, x = 3, y = 0, s = 1, yaw = 90, ["then"] = "Anim/Talk"} or nil}
    if cue then p.anim = "Anim/Walk" end
    return d("rich", n, {people = {p}, falls = {k = "snow", n = 40, x = 0, y = 0, r = 5},
        cars = {{id = "car", x = 2, y = 0, z = 0, yaw = 90, pieces = {{m = "Cars/SK_Body"}, {m = "Cars/SM_Wheel", x = 1, y = 0, z = 0}},
                 lamps = {{k = "spot", x = 2, y = 1, z = 0.7, yaw = 180, pitch = 0, cd = 50}}, go = cue and {n = 1, fx = 0, fy = 0, x = 10, y = 0, s = 1} or nil, gone = cue == "off" or nil}},
        parts = {{m = "block", x = 0, y = 0.5, z = 1.3, s = {.02, .6, .4}, col = "B00E12", with = "signe"}, {m = "text", text = "SOS", x = 0, y = 0.52, z = 1.3, with = "signe"}},
        lamps = {{k = "sun", pitch = -40, yaw = 0, cd = 60}, {k = "sky", cd = 1}}})
end
run(rich(7), 60)
assert(M.ready(), "stands: " .. M.state())
local by = {}
for _, a in ipairs(actors) do if not a.dead then by[a.mesh or a.text or a.cls:match("([^.]+)$")] = a end end
local coat, body, wheel, word = by["/Game/People/SK_Coat.SK_Coat"], by["/Game/Cars/SK_Body.SK_Body"], by["/Game/Cars/SM_Wheel.SM_Wheel"], by.SOS
assert(coat.hidden and word.hidden and by["/Engine/BasicShapes/Cube.Cube"].hidden, "not there yet, nor the board she holds")
assert(by.DirectionalLight.lit ~= false and not sun.on, "the set's own sun is left on, the level's is out")
assert(by.SkyLight.taken == 2, "the sky's light taken once all of it stands, and once more: " .. tostring(by.SkyLight.taken))
assert(wheel.on == body and math.abs(wheel.at.Y - 300) < 0.01 and math.abs(wheel.at.X - 300) < 0.01, "a wheel where the car's turn puts it, and carried by it")
local hair = by["/Game/People/SK_Marshal_Hair_1.SK_Marshal_Hair_1"]
assert(hair.dyed["Root Color"] and hair.dyed["End Color"] and not coat.dyed, "the hair gone grey, the coat not")
local drops = 0
for _, a in ipairs(actors) do if not a.dead then drops = drops + (a.drops or 0) end end
assert(drops == 40, "forty flakes: " .. drops)
run(rich(7, "on"), 10)
assert(not coat.hidden and not word.hidden and coat.anim == "/Game/Anim/Walk.Walk", "she comes, walking")
local lamp = by.SpotLight
run(rich(7, "on"), 80)
assert(math.abs(coat.at.X - 400) < 0.01 and coat.anim == "/Game/Anim/Talk.Talk" and coat.rot.Yaw == 90, "there, turned, talking")
assert(math.abs(body.at.X - 1100) < 0.01 and math.abs(lamp.at.X - 1100) < 0.01 and math.abs(lamp.at.Y - 300) < 0.01, "the car driven past, its lamps with it")
-- an arm that goes on waving: to and fro in a part of its movement
local w = rich(7, "on")
w.people[1].span = {1, 2}
for _, s in ipairs({{0.5, 1}, {1.5, 1}, {2.1, -1}, {1.5, -1}, {0.9, 1}}) do
    coat.pos = s[1]
    run(w, 1)
    assert(coat.rate == s[2] and hair.rate == s[2], "at " .. s[1] .. ": " .. tostring(coat.rate))
end
run(rich(7, "on"), 1)
assert(coat.rate == 1, "on as ever after")
run(rich(7, "off"), 2)
assert(body.hidden and wheel.hidden and lamp.hidden, "the car gone, its lamps too")
run(nil, 2)
assert(alive() == 0 and sun.on, "all of it away again")
-- who holds the board: not seen before both hands are up behind it, and they stay up, whatever else that movement does
local holder = {people = {{id = "signe", wear = {"People/SK_Coat", "People/SK_Head"}, anim = "Anim/Folded", at = 0, x = 0, y = 0, z = 0.2, yaw = 0, board = true}}}
local function acted(data, n)
    local low = 0
    for _ = 1, n do
        run(data, 1)
        for _, a in ipairs(actors) do
            if not a.dead and a.anim == "/Game/Anim/Folded.Folded" then
                if M.ready() and wrist(a.pos or 0) < 100 then low = low + 1 end
                a.pos = ((a.pos or 0) + (a.rate or 1) / 60) % 12
            end
        end
    end
    return low
end
acted(d("board", 8, holder), 12)
assert(not M.ready() and M.state():find("building", 1, true), "the hands are still being looked for: " .. M.state())
local low = acted(d("board", 8, holder), 200)
assert(M.ready(), "stands, the hands found: " .. M.state())
low = low + acted(d("board", 8, holder), 60 * 60)
assert(low < 60 * 60 * 0.02, "a minute on, up all the time but for the frame they are turned round in: " .. low)
run(nil, 2)
-- (somebody whose hands can't be found: the set stands all the same)
run(d("board2", 9, {people = {{id = "x", wear = {"People/SK_Coat"}, anim = "Anim/Down", x = 0, y = 0, z = 0, yaw = 0, board = true}}}), 400)
assert(M.ready(), "never up: given up, and seen: " .. M.state())
run(nil, 2)
-- a car whose body the graphics card has nothing for yet: the set is not told to stand before the body is in the picture
-- too, nor waited for longer than it takes; and never for a car the camera has behind it
local function with_car(key, n, x)
    return d(key, n, {cars = {{id = "car", x = x, y = 0, z = 0, yaw = 0, pieces = {{m = "Cars/SK_Body"}, {m = "Cars/SM_Wheel", x = 1, y = 0, z = 0}}}}})
end
slow["/Game/Cars/SK_Body.SK_Body"] = frame + 240
run(with_car("late", 20, 2), 200)
assert(not M.ready() and pc.view ~= menu_cam, "looked at, and not told to stand without the car's body: " .. M.state())
run(with_car("late", 20, 2), 80)
assert(M.ready(), "the body there: " .. M.state())
run(nil, 2)
slow["/Game/Cars/SK_Body.SK_Body"] = math.huge
run(with_car("behind", 21, -46), 60)
assert(M.ready(), "a car behind the camera is not waited for: " .. M.state())
run(nil, 2)
run(with_car("never", 22, 2), 60 * 11)
assert(not M.ready(), "still waited for")
run(with_car("never", 22, 2), 60 * 2)
assert(M.ready(), "and not for ever: " .. M.state())
run(nil, 2)
-- after a stage the game's own loading picture is over the menu's level for some seconds more: whatever stands behind it
-- is not seen, and the app is not told that it is
local reason = "bShowShouldLoadingScreen is true"
local subsystem = obj({GetDebugReasonForShowingOrHidingLoadingScreen = function() return {ToString = function() return reason end} end})
function FindFirstOf(k) return k == "LoadingScreenSubsystem" and subsystem or nil end
run(d("after", 23), 60 * 20)
assert(M.state():find("building", 1, true), "the game is still loading: " .. M.state())
reason = "Keeping loading screen up for an additional 1.00 seconds to allow texture streaming"
run(d("after", 23), 60)
assert(M.state():find("building", 1, true), "its picture not gone yet: " .. M.state())
reason = "Reason for Showing/Hiding LoadingScreen is unknown!"
run(d("after", 23), 10)
assert(not M.ready(), "gone, and what is behind it is looked at from now on: " .. M.state())
run(d("after", 23), 20)
assert(M.ready(), "seen: " .. M.state())
run(nil, 2)
subsystem.dead = true                                    -- (a game without one, or with another: as if nothing were over it)
run(d("after2", 24), 60)
assert(M.ready(), "nothing to ask: " .. M.state())
run(nil, 2)
FindFirstOf = nil
assert(sun.on and pc.view == menu_cam and alive() == 0, "all of it away once more")
-- the level gone with it (a stage loading): nothing of the old one is touched
run(d("a", 6))
local n = #views
print = function() end
M.tick(nil, "Stage", t + 1)
print = real
assert(M.state() == "off" and #views == n, "another level: left alone")
print("ok")
