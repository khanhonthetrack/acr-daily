-- story.lua with a made-up game: lua test_mod_story.lua <story.lua>
-- A figure is made out of sight, shown as the car comes near, gone at its distance; the lights go and come back; the
-- stage left, nothing stays.
local actors, now_car, ground_z = {}, {x = 0, y = 0, z = 500}, 480
-- a movement that has both hands up from 3 to 9 s of its 12, and down for the rest of it
local function wrist(pos) return pos > 3.0 and pos < 9.0 and 122.0 or 84.0 end
local function obj(t) t.IsValid = t.IsValid or function(s) return not s.dead end return t end
local function comp(a)
    return obj({SetMobility = function() end, SetStaticMesh = function(_, m) a.mesh = m.path end, SetCollisionEnabled = function(_, v) a.coll = v end,
                CreateDynamicMaterialInstance = function() return obj({SetVectorParameterValue = function(_, n, c) a.colour = c end}) end,
                K2_SetText = function(_, s) a.text = s end, SetWorldSize = function() end, SetHorizontalAlignment = function() end,
                SetVerticalAlignment = function() end, SetTextRenderColor = function() end, SetLightColor = function() end,
                SetIntensity = function(_, i) a.light = i end, SetAttenuationRadius = function() end, SetCastShadows = function() end,
                SetSkinnedAssetAndUpdate = function(_, m) a.mesh = m.path end, PlayAnimation = function(_, an) a.anim = an.path end,
                SetPosition = function(_, s) a.pos = s end, GetPosition = function() return a.pos or 0 end, SetPlayRate = function(_, r) a.rate = r end,
                GetNumBones = function() return 2 end, GetBoneName = function(_, i) return {ToString = function() return ({"hand_l", "hand_r"})[i + 1] end} end,
                GetSocketLocation = function() return {X = 0, Y = 0, Z = a.at.Z + wrist(a.pos or 0)} end, GetMaterial = function() return obj({}) end})
end
local gs = obj({BeginDeferredActorSpawnFromClass = function(_, _w, cls, t)
        local a = {cls = cls.path, at = {X = t.Translation.X, Y = t.Translation.Y, Z = t.Translation.Z}, hidden = false}
        local c = comp(a)
        a.RootComponent, a.StaticMeshComponent, a.PointLightComponent, a.TextRender, a.SkeletalMeshComponent = c, c, c, c, c
        a.SetActorEnableCollision = function(_, on) a.solid = on end
        a.SetActorHiddenInGame = function(_, h) a.hidden = h end
        a.K2_DestroyActor = function() a.dead = true end
        a.K2_GetActorLocation = function() return a.at end
        a.K2_SetActorLocation = function(_, l) a.at = l end
        actors[#actors + 1] = obj(a)
        return a
    end, FinishSpawningActor = function() end})
local pawn = obj({K2_GetActorLocation = function() return {X = now_car.x, Y = now_car.y, Z = now_car.z} end})
package.loaded.UEHelpers = {GetWorld = function() return obj({}) end, GetGameplayStatics = function() return gs end,
                            GetPlayerController = function() return obj({Pawn = pawn}) end}
function StaticFindObject(path)
    if path:find("KismetSystemLibrary") then
        return obj({LineTraceSingle = function(_, _w, from, to, _c, _x, _i, _d, out) out.OutHit = {ImpactPoint = {Z = ground_z}} return true end})
    end
    return obj({path = path})
end
function LoadAsset() end
function FName(n) return n end
function FText(s) return s end
local screen = nil
local K = {root = function(z)
        screen = {z = z, on = true, a = 0}
        screen.w = obj({IsInViewport = function() return screen.on end, SetRenderOpacity = function(_, a) screen.a = a end,
                        RemoveFromParent = function() screen.on = false end})
        screen.tree, screen.canvas = {}, {AddChildToCanvas = function() return {SetAnchors = function() end, SetOffsets = function() end} end}
        return screen
    end, panel = function(_, o) return o end}
local real = print
print = function() end
local M = dofile(arg[1])
print = real

local fig = {key = "f1", x = 30000, y = 0, show = 150, gone = 20,
             parts = {{m = "simon", x = 30000, y = 0, yaw = 90}, {m = "block", x = 29950, y = 0, up = 112, yaw = 90, s = {0.6, 0.04, 0.4}, col = "C80A12"},
                      {m = "words", x = 29945, y = 0, up = 134, yaw = 180, text = "SOS"}}, lamps = {{x = 29900, y = 0, up = 150, col = "C80A12", i = 900, r = 500, blink = 0.7}}}
local t = 100
local function run(data, on, metres, n)
    for _ = 1, n or 10 do
        t = t + 1 / 60
        now_car.x = 30000 - metres * 100
        M.tick(K, data, on, "Wales", t)
    end
end
local function alive() local n = 0 for _, a in ipairs(actors) do if not a.dead then n = n + 1 end end return n end
local function seen() local n = 0 for _, a in ipairs(actors) do if not a.dead and not a.hidden and not a.light then n = n + 1 end end return n end

run({key = "s", dark = 0, figs = {fig}}, true, 400)
assert(alive() == 0, "too far to find its ground: not made yet")
run({key = "s", dark = 0, figs = {fig}}, true, 250)
assert(alive() == 4 and seen() == 0, "made out of sight: " .. alive() .. " made, " .. seen() .. " seen")
for _, a in ipairs(actors) do assert(a.solid == false, "never solid") end
assert(actors[1].mesh:find("SK_Simon_Autumn"), "the person: " .. tostring(actors[1].mesh))
assert(actors[1].cls:find("SkeletalMeshActor") and actors[1].anim:find("AS_idle_standing"), "standing, not with their arms out")
assert(math.abs(actors[1].at.Z - ground_z) < 0.01 and math.abs(actors[2].at.Z - ground_z - 112) < 0.01, "on the ground, the board held up")
assert(actors[3].text == "SOS")
run({key = "s", dark = 0, figs = {fig}}, true, 140, 30)
assert(seen() == 3, "seen from 150 m: " .. seen())
ground_z = 455
run({key = "s", dark = 0, figs = {fig}}, true, 90)
assert(math.abs(actors[1].at.Z - 455) < 0.01, "put right on the ground once nearer")
run({key = "s", dark = 0, figs = {fig}}, true, 19)
assert(alive() == 0, "gone at 20 m")
run({key = "s", dark = 0, figs = {fig}}, true, 60)
assert(alive() == 0, "and not back")

run({key = "s", dark = 0.93, figs = {}}, true, 60, 1)
assert(screen and screen.on and screen.a == 0.93, "the lights out at once")
run({key = "s", dark = 0, figs = {}}, true, 60, 60)
assert(not screen.on, "and back on")
run({key = "s", dark = 0.86, slow = 1, figs = {}}, true, 60, 30)
assert(screen.a > 0.1 and screen.a < 0.5, "slowly, for a scene: " .. screen.a)
fig.key, fig.gone = "f2", 0
run({key = "s", dark = 0.5, figs = {fig}}, true, 100, 20)
assert(alive() == 4, "one that stays")
run(nil, true, 100, 1)
assert(alive() == 0 and not screen.on, "the story's stage over: nothing left")
-- somebody with the board: seen only with both hands up behind it, and they stay up
local held = {key = "f3", x = 30000, y = 0, show = 150, gone = 0, lamps = {}, parts = {{m = "simon", x = 30000, y = 0, yaw = 90, act = "hold"}, fig.parts[2], fig.parts[3]}}
local down, shown = 0, 0
for i = 1, 60 * 60 do
    run({key = "s", dark = 0, figs = {held}}, true, 140, 1)
    for _, a in ipairs(actors) do
        if not a.dead and a.anim and a.anim:find("ArmCrossed") then
            if not a.hidden then shown = shown + 1 if wrist(a.pos or 0) < 100 then down = down + 1 end end
            a.pos = ((a.pos or 0) + (a.rate or 1) / 60) % 12
        end
    end
end
assert(shown > 60 * 55, "seen, once the hands are found: " .. shown)
assert(down < shown * 0.02, "both hands on the board: down in " .. down .. " of " .. shown .. " frames")
run(nil, true, 100, 1)
run({key = "s", dark = 0.5, figs = {fig}}, true, 100, 20)
run({key = "s", dark = 0.5, figs = {fig}}, false, 100, 1)
assert(alive() == 0 and not screen.on, "the pages up or the menu: nothing left")
print("ok")
