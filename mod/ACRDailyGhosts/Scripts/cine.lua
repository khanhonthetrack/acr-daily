-- DON'T STOP's scenes played in the game's own engine: a set built of the game's own pieces (its buildings, tents, cars), its
-- people acting on it, lights, and a camera of ours moving through it, behind the app's STORY page.
--
-- Where: in whatever level is loaded, far over it (UP), in a black box of its own: the main menu's level is there whenever
-- that page is, so a scene needs no loading. The level's own sun, sky and fog are put out meanwhile (a set is lit by its
-- lamps alone, the same on every PC and at every hour) and lit again after, and all of the set is taken away.
--
-- What is on a set, who stands where and how the camera goes is the app's (cinesets.py); this file only does it.
-- appui.lua calls tick(data.cine, world's name, now) every frame:
--   {key, parts = {{m, x, y, z, yaw, pitch, roll, s, col, glow, mat, text, with}}, people = {{id, wear = {meshes}, cols = {two colours}, hair, anim, at,
--    span = {from, to}, board (they hold it up: hands.lua), x, y, z, yaw, pitch, roll, gone, go = {n, x, y, s, yaw, then}}}, lamps = {{k = "point" | "spot" | "rect" | "sun" | "sky", x, y, z, yaw, pitch, col, cd, r, cone, blink,
--    flicker}}, cars = {{id, x, y, z, yaw, roll, pitch, gone, pieces = {{m, x, y, z, yaw, anim, at}}, lamps, go = {n, x, y, s, fx, fy}}},
--    falls = {k = "rain" | "snow", n, x, y, r, h}, sky (the level's own kept), sat, fog = {{x, y, z, r, d} or {k = "mist", d, h, col, e, from}},
--    cam = {n, s, from = {x, y, z}, to, look, look2, fov, fov2, shake, eye, focus, fstop, roll, ev}, ev}
-- lengths in metres from the set's own middle, x forward, y right, z up; or nil: no scene.
-- M.ready() says whether the set stands and is lit: until then, and wherever it can't be made, the page shows its picture.
local UEHelpers = require("UEHelpers")
local HERE = (debug.getinfo(1, "S").source or ""):match("^@(.*[/\\])")
local ok_hands, Hands = pcall(function() return HERE and dofile(HERE .. "hands.lua") or require("hands") end)
if not ok_hands or type(Hands) ~= "table" then Hands = nil end

local M = {}
local UP = 160000.0                -- the set this far over the menu's camera, cm
local MOVABLE = 2
local STILL_S, STILL_MOST_S = 0.25, 12.0  -- nothing more coming into the picture for this long: it is all there (looked for this long at most)
local LOADING_MOST_S = 120.0               -- (the game's own loading picture is waited for this long at most)
local PER_FRAME, SLICE_S = 6, 0.006   -- pieces made in one frame at most, no other begun after this long (more in a slow PC's long frames)
local CUBE, BALL = "/Engine/BasicShapes/Cube.Cube", "/Engine/BasicShapes/Sphere.Sphere"
local SHAPE = {block = CUBE, ball = BALL, tube = "/Engine/BasicShapes/Cylinder.Cylinder", cone = "/Engine/BasicShapes/Cone.Cone"}
local PLAIN = "/Engine/BasicShapes/BasicShapeMaterial.BasicShapeMaterial"
local BRIGHT = "/Engine/EngineMaterials/EmissiveMeshMaterial.EmissiveMeshMaterial"      -- (gives its own light: `glow`)

local S = nil                      -- the set that stands: {key, world, o = {x, y, z}, todo, actors, people, lamps, cam, was}
local said = {}
local state, why = "off", nil      -- off / building / on / failed
local last_t = nil

local function log(fmt, ...) print("[ACRDailyCine] " .. string.format(fmt, ...) .. "\n") end

local function once(what, fmt, ...)
    if said[what] then return end
    said[what] = true
    log(fmt, ...)
end

-- (looked for each time, never kept: a thing nobody uses any more is cleared away by the engine, and one kept here from
-- before was a crash at its next use, the game 27 Dec 2026)
local function asset(path)
    if not path then return nil end
    if path:sub(1, 1) ~= "/" then path = "/Game/" .. path .. "." .. path:match("([^/]+)$") end
    local got = StaticFindObject(path)
    if not (got and got:IsValid()) then
        pcall(function() LoadAsset(path) end)
        got = StaticFindObject(path)
    end
    return got and got:IsValid() and got or nil
end

local function lin(hex)
    local function ch(i)
        local v = (tonumber(hex:sub(i, i + 1), 16) or 0) / 255
        return v <= 0.04045 and v / 12.92 or ((v + 0.055) / 1.055) ^ 2.4
    end
    return {R = ch(1), G = ch(3), B = ch(5), A = 1.0}
end

-- pitch, yaw, roll in degrees -> the engine's quaternion (FRotator::Quaternion)
local function quat(p, y, r)
    p, y, r = math.rad(p or 0) / 2, math.rad(y or 0) / 2, math.rad(r or 0) / 2
    local sp, cp, sy, cy, sr, cr = math.sin(p), math.cos(p), math.sin(y), math.cos(y), math.sin(r), math.cos(r)
    return {X = cr * sp * sy - sr * cp * cy, Y = -cr * sp * cy - sr * cp * sy, Z = cr * cp * sy - sr * sp * cy,
            W = cr * cp * cy + sr * sp * sy}
end
M.quat = quat

-- from a towards b -> pitch, yaw
local function towards(a, b)
    local dx, dy, dz = b[1] - a[1], b[2] - a[2], b[3] - a[3]
    return math.deg(math.atan(dz, math.max(1e-6, math.sqrt(dx * dx + dy * dy)))), math.deg(math.atan(dy, dx))
end
M.towards = towards

local function smooth(k) k = math.max(0.0, math.min(1.0, k)) return k * k * (3 - 2 * k) end
local function mix(a, b, k) return {a[1] + (b[1] - a[1]) * k, a[2] + (b[2] - a[2]) * k, a[3] + (b[3] - a[3]) * k} end
local function at(p) return {X = S.o[1] + p[1] * 100.0, Y = S.o[2] + p[2] * 100.0, Z = S.o[3] + p[3] * 100.0} end

local function spawn(class, p, rot, s)
    local cls = asset(class)
    if not cls then return nil end
    local gs, world = UEHelpers.GetGameplayStatics(), UEHelpers.GetWorld()
    s = type(s) == "table" and s or {s or 1.0, s or 1.0, s or 1.0}
    local t = {Rotation = rot or quat(0, 0, 0), Translation = at(p), Scale3D = {X = s[1] + 0.0, Y = s[2] + 0.0, Z = s[3] + 0.0}}
    local a = gs:BeginDeferredActorSpawnFromClass(world, cls, t, 1, nil, 0)
    if not (a and a:IsValid()) then return nil end
    pcall(function() a.RootComponent:SetMobility(MOVABLE) end)
    gs:FinishSpawningActor(a, t, 0)
    pcall(function() a:SetActorEnableCollision(false) end)
    S.actors[#S.actors + 1] = a
    return a
end

-- ---------------------------------------------------------------------- the pieces
local function coloured(c, col, glow)
    local mat = asset(glow and BRIGHT or PLAIN)
    local mid = mat and c:CreateDynamicMaterialInstance(0, mat, FName("None"))
    if mid and mid:IsValid() then
        local v = lin(col)
        if glow then v = {R = v.R * glow, G = v.G * glow, B = v.B * glow, A = 1.0} end
        mid:SetVectorParameterValue(FName("Color"), v)
    end
end

local function make_part(p)
    if p.m:sub(-2) == "_C" then                              -- (one of the game's own blueprints: its parked cars, its lamps)
        return spawn("/Game/" .. p.m, {p.x, p.y, p.z or 0}, quat(p.pitch, p.yaw, p.roll), p.s) ~= nil
    end
    if p.fx then return M.effect(p) end
    if p.text then
        local a = spawn("/Script/Engine.TextRenderActor", {p.x, p.y, p.z or 0}, quat(p.pitch, p.yaw, p.roll))
        if not a then return false end
        local c = a.TextRender
        pcall(function() c:SetMobility(MOVABLE) end)
        c:K2_SetText(FText(p.text))
        c:SetWorldSize((p.size or 0.2) * 100.0)
        c:SetHorizontalAlignment(1)
        c:SetVerticalAlignment(1)
        local v = p.col or "FFFFFF"
        c:SetTextRenderColor({R = tonumber(v:sub(1, 2), 16), G = tonumber(v:sub(3, 4), 16), B = tonumber(v:sub(5, 6), 16), A = 255})
        if p.with then S.held[#S.held + 1] = {who = p.with, a = a} end
        return true
    end
    if p.m:match("([^/]+)$"):sub(1, 3) == "SK_" then         -- (a thing of people's, lying about: a helmet, a book of notes)
        local sk = asset(p.m)
        local a = sk and spawn("/Script/Engine.SkeletalMeshActor", {p.x, p.y, p.z or 0}, quat(p.pitch, p.yaw, p.roll), p.s)
        if not a then return false end
        local c = a.SkeletalMeshComponent
        pcall(function() c:SetMobility(MOVABLE) end)
        if not pcall(function() c:SetSkinnedAssetAndUpdate(sk, true) end) then c:SetSkeletalMeshAsset(sk) end
        pcall(function() c:SetCollisionEnabled(0) end)
        return true
    end
    local sm = asset(SHAPE[p.m] or p.m)
    if not sm then return false end
    local a = spawn("/Script/Engine.StaticMeshActor", {p.x, p.y, p.z or 0}, quat(p.pitch, p.yaw, p.roll), p.s)
    if not a then return false end
    local c = a.StaticMeshComponent
    pcall(function() c:SetMobility(MOVABLE) end)
    c:SetStaticMesh(sm)
    pcall(function() c:SetCollisionEnabled(0) end)
    if p.col then pcall(coloured, c, p.col, p.glow) end
    if p.mat then
        local mat = asset(p.mat)
        if mat then pcall(function() c:SetMaterial(0, mat) end) end
    end
    if p.noshadow then pcall(function() c:SetCastShadow(false) end) end
    if p.with then S.held[#S.held + 1] = {who = p.with, a = a} end
    return true
end

local make_lamp
function make_lamp(l)
    if l.k == "sun" then                                     -- (cd: lux)
        local a = spawn("/Script/Engine.DirectionalLight", {l.x or 0, l.y or 0, l.z or 20}, quat(l.pitch, l.yaw, 0))
        if not a then return false end
        local c = a.LightComponent
        pcall(function() c:SetMobility(MOVABLE) end)
        pcall(function() c:SetLightColor(lin(l.col or "FFFFFF"), true) end)
        pcall(function() c:SetIntensity((l.cd or 3) + 0.0) end)
        pcall(function() c:SetLightSourceAngle((l.soft or 1.5) + 0.0) end)
        pcall(function() c:SetAtmosphereSunLight(false) end)
        S.own[c:GetFullName()] = true
        return true
    elseif l.k == "sky" then                                 -- (the light of the walls round the set, taken as its sky)
        local a = spawn("/Script/Engine.SkyLight", {l.x or 0, l.y or 0, l.z or 3})
        if not a then return false end
        local c = a.LightComponent
        pcall(function() c:SetMobility(MOVABLE) end)
        pcall(function() c.SkyDistanceThreshold = 100.0 end)
        pcall(function() c.bLowerHemisphereIsBlack = false end)
        pcall(function() c:SetIntensity((l.cd or 1) + 0.0) end)
        pcall(function() c:SetLightColor(lin(l.col or "FFFFFF")) end)
        pcall(function() c:SetVisibility(true, false) end)
        S.glow = {c = c, n = 0}
        S.own[c:GetFullName()] = true
        return true
    end
    local class = l.k == "spot" and "/Script/Engine.SpotLight" or l.k == "rect" and "/Script/Engine.RectLight" or "/Script/Engine.PointLight"
    local a = spawn(class, {l.x, l.y, l.z}, quat(l.pitch, l.yaw, 0))
    if not a then return false end
    local c = a.LightComponent
    pcall(function() c:SetMobility(MOVABLE) end)
    pcall(function() c:SetIntensityUnits(1) end)             -- (ELightUnits::Candelas)
    pcall(function() c:SetLightColor(lin(l.col or "FFFFFF"), true) end)
    pcall(function() c:SetIntensity((l.cd or 10) + 0.0) end)
    pcall(function() c:SetAttenuationRadius((l.r or 12) * 100.0) end)
    if l.k == "spot" then
        pcall(function() c:SetOuterConeAngle((l.cone or 35) + 0.0) end)
        pcall(function() c:SetInnerConeAngle((l.cone or 35) * 0.45) end)
    elseif l.k == "rect" then
        pcall(function() c:SetSourceWidth((l.w or 1) * 100.0) end)
        pcall(function() c:SetSourceHeight((l.h or 1) * 100.0) end)
    end
    pcall(function() c:SetSourceRadius((l.soft or 0.04) * 100.0) end)
    pcall(function() c:SetVolumetricScatteringIntensity((l.haze or 1.0) + 0.0) end)
    pcall(function() c:SetCastShadows(l.shadow ~= false) end)
    S.lamps[#S.lamps + 1] = {c = c, d = l, on = l.cd or 10}
    return true
end

local function make_fog(f)
    if f.k == "mist" then                                    -- (all over the set, thinner higher up; lamps shine in it)
        local a = spawn("/Script/Engine.ExponentialHeightFog", {f.x or 0, f.y or 0, f.z or 0})
        if not a then return false end
        local c = a.Component
        local v = lin(f.col or "2A323C")
        local e = f.e or 1.0
        pcall(function() c:SetMobility(MOVABLE) end)
        pcall(function() c:SetFogDensity((f.d or 0.05) + 0.0) end)
        pcall(function() c:SetFogHeightFalloff((f.h or 0.2) + 0.0) end)
        pcall(function() c:SetFogInscatteringColor({R = v.R * e, G = v.G * e, B = v.B * e, A = 1.0}) end)
        pcall(function() c:SetFogMaxOpacity((f.most or 0.96) + 0.0) end)
        pcall(function() c:SetStartDistance((f.from or 0.5) * 100.0) end)
        pcall(function() c:SetVolumetricFog(true) end)
        pcall(function() c:SetVolumetricFogDistance(6000.0) end)
        pcall(function() c:SetVolumetricFogExtinctionScale(1.0) end)
        S.own[c:GetFullName()] = true
        return true
    end
    local a = spawn("/Script/Engine.LocalFogVolume", {f.x, f.y, f.z or 0}, nil, (f.r or 20) / 5.0)   -- (its sphere: 5 m)
    if not a then return false end
    pcall(function()
        local c = a.LocalFogVolumeVolume or a.RootComponent
        c:SetRadialFogExtinction((f.d or 0.05) + 0.0)
        c:SetHeightFogExtinction((f.h or 0.0) + 0.0)
    end)
    return true
end

-- one of the game's particle effects (smoke, a flash)
function M.effect(p)
    local sys = asset(p.m)
    if not sys then return false end
    local a = spawn("/Script/Niagara.NiagaraActor", {p.x, p.y, p.z or 0}, quat(p.pitch, p.yaw, p.roll), p.s)
    if not a then return false end
    local c = a.NiagaraComponent
    c:SetAsset(sys, true)
    c:Activate(true)
    return true
end

-- ---------------------------------------------------------------------- rain and snow
-- A few sheets of drops falling through one another round the camera's places: real little things, lit by the set's lamps.
local FALL = {rain = {s = {0.0012, 0.0012, 0.15}, v = 9.5, col = "8E9AAC", tilt = 4}, snow = {s = {0.014, 0.014, 0.014}, v = 1.05, col = "FFFFFF", tilt = 0}}
local function make_falls(f)
    local k = FALL[f.k]
    local mesh, mat = asset(f.k == "snow" and BALL or CUBE), asset(PLAIN)
    local cls = asset("/Script/Engine.InstancedStaticMeshComponent")
    if not (mesh and mat and cls) then return false end
    local sheets = 4
    S.falls = {d = f, k = k, h = f.h or 7.0, sheets = {}}
    for i = 1, sheets do
        local a = spawn("/Script/Engine.StaticMeshActor", {f.x or 0, f.y or 0, 0})
        if not a then return false end
        local c = a:AddComponentByClass(cls, false, {Rotation = quat(0, 0, 0), Translation = {X = 0, Y = 0, Z = 0}, Scale3D = {X = 1, Y = 1, Z = 1}}, false)
        if not (c and c:IsValid()) then return false end
        c:SetStaticMesh(mesh)
        c:SetCastShadow(false)
        c:SetCollisionEnabled(0)
        local mid = c:CreateDynamicMaterialInstance(0, mat, FName("None"))
        if mid and mid:IsValid() then mid:SetVectorParameterValue(FName("Color"), lin(k.col)) end
        for j = 1, math.floor((f.n or 420) / sheets) do
            -- (the same places every time: a scene looks the same twice)
            local u, v, w = (j * 0.7548777 + i * 0.31) % 1.0, (j * 0.5698403 + i * 0.67) % 1.0, (j * 0.3819660 + i * 0.13) % 1.0
            local r = (f.r or 9.0) * 100.0
            c:AddInstance({Rotation = quat(k.tilt, 0, 0), Translation = {X = (u * 2 - 1) * r, Y = (v * 2 - 1) * r, Z = w * S.falls.h * 100.0},
                           Scale3D = {X = k.s[1], Y = k.s[2], Z = k.s[3]}}, false)
        end
        S.falls.sheets[i] = a
    end
    return true
end

local function fall(t)
    local f = S.falls
    if not f then return end
    local n = #f.sheets
    for i, a in ipairs(f.sheets) do
        local down = (t * f.k.v / f.h + (i - 1) / n) % 1.0
        local sway = f.d.k == "snow" and math.sin(t * 0.5 + i) * 0.35 or 0.0
        a:K2_SetActorLocation(at({(f.d.x or 0) + sway, (f.d.y or 0) + sway * 0.6, f.h * (0.5 - down)}), false, {}, true)
    end
end

-- the clothes' two colours (the crowd's are white, to be dyed so)
local function dye(c, cols)
    local mid = c:CreateDynamicMaterialInstance(0, c:GetMaterial(0), FName("None"))
    for i, n in ipairs({"Layer01 - BaseColorModulation", "Layer01 - BaseColorModulation2"}) do
        if cols[i] then mid:SetVectorParameterValue(FName(n), lin(cols[i])) end
    end
end

-- the hair: calmer than it is, or of another colour (its own is a dark picture, dimmed: a white one in its place, at full brightness, and the tint)
local function hair(c, col)
    local white = asset("/Engine/EngineResources/WhiteSquareTexture.WhiteSquareTexture")
    for i = 0, c:GetNumMaterials() - 1 do
        local mid = c:CreateDynamicMaterialInstance(i, c:GetMaterial(i), FName("None"))
        if mid and mid:IsValid() then
            if col then
                if white then mid:SetTextureParameterValue(FName("Base Color Map"), white) end
                mid:SetVectorParameterValue(FName("BaseColorControls"), {R = 1.0, G = 1.0, B = 1.0, A = 1.0})
                for _, n in ipairs({"BaseColorTint", "Root Color", "End Color"}) do mid:SetVectorParameterValue(FName(n), lin(col)) end
                mid:SetScalarParameterValue(FName("Base Color Multiplier"), 1.0)
            end
            if not col or lin(col).R < 0.2 then              -- (a lamp turned dark hair fair)
                mid:SetScalarParameterValue(FName("Scatter"), 0.05)
                mid:SetScalarParameterValue(FName("Specular Multiplier"), 0.03)
            end
        end
    end
end

-- ---------------------------------------------------------------------- the rally cars
-- Put together of the game's own panels, windows and wheels, each where the game hangs it (cinesets.py), with a crew sat in
-- it or none. Not its whole car blueprint: that starts sounds and paints itself, and it crashed a weak PC's driver.
-- The first piece carries the rest: a car is moved, tilted or turned over by it.
local function rotate(q, v)                                  -- a vector turned by a quaternion
    local tx, ty, tz = 2 * (q.Y * v[3] - q.Z * v[2]), 2 * (q.Z * v[1] - q.X * v[3]), 2 * (q.X * v[2] - q.Y * v[1])
    return {v[1] + q.W * tx + q.Y * tz - q.Z * ty, v[2] + q.W * ty + q.Z * tx - q.X * tz, v[3] + q.W * tz + q.X * ty - q.Y * tx}
end
local function times(a, b)                                   -- a after b
    return {X = a.W * b.X + a.X * b.W + a.Y * b.Z - a.Z * b.Y, Y = a.W * b.Y - a.X * b.Z + a.Y * b.W + a.Z * b.X,
            Z = a.W * b.Z + a.X * b.Y - a.Y * b.X + a.Z * b.W, W = a.W * b.W - a.X * b.X - a.Y * b.Y - a.Z * b.Z}
end
M.rotate, M.times = rotate, times

local act
local function make_piece(w, p)
    local q = quat(w.d.pitch, w.d.yaw, w.d.roll)
    local o = rotate(q, {(p.x or 0), (p.y or 0), (p.z or 0)})
    local pos, rot = {w.d.x + o[1], w.d.y + o[2], (w.d.z or 0) + o[3]}, times(q, quat(p.pitch, p.yaw, p.roll))
    local m = asset(p.m)
    if not m then return false end
    local bones = p.m:match("([^/]+)$"):sub(1, 3) == "SK_"
    local a = spawn(bones and "/Script/Engine.SkeletalMeshActor" or "/Script/Engine.StaticMeshActor", pos, rot, p.s)
    if not a then return false end
    local c = bones and a.SkeletalMeshComponent or a.StaticMeshComponent
    pcall(function() c:SetMobility(MOVABLE) end)
    if bones then
        if not pcall(function() c:SetSkinnedAssetAndUpdate(m, true) end) then c:SetSkeletalMeshAsset(m) end
        if p.anim then
            pcall(function() c.VisibilityBasedAnimTickOption = 0 end)
            pcall(function() c:SetForcedLOD(1) end)
            local an = asset(p.anim)
            if an then
                pcall(function() c:PlayAnimation(an, true) end)
                if p.at then pcall(function() c:SetPosition(p.at + 0.0, false) end) end
            end
        end
    else
        c:SetStaticMesh(m)
    end
    pcall(function() c:SetCollisionEnabled(0) end)
    if p.cols then pcall(dye, c, p.cols) end
    if p.m:find("_Hair", 1, true) then pcall(hair, c, p.hair) end
    w.all[#w.all + 1] = a
    if p.m:find("SK_Body", 1, true) then w.body = a end
    if not w.a then w.a = a
    else pcall(function() a:K2_AttachToActor(w.a, FName("None"), 1, 1, 1, false) end) end   -- (kept where it is, from then on along)
    return true
end

local function make_car(d)
    local w = {d = d, x = d.x, y = d.y, z = d.z or 0, yaw = d.yaw or 0, lamps = {}, all = {}}
    S.cars[d.id] = w
    for _, p in ipairs(d.pieces or {}) do S.todo[#S.todo + 1] = {function(q) return make_piece(w, q) end, p} end
    for _, l in ipairs(d.lamps or {}) do
        S.todo[#S.todo + 1] = {function(q)
            if not make_lamp(q) then return false end
            w.lamps[#w.lamps + 1] = {a = S.actors[#S.actors], d = q}
            return true
        end, l}
    end
    return true
end

local function put_car(w, x, y, z, yaw)
    w.x, w.y, w.z, w.yaw = x, y, z, yaw
    w.a:K2_SetActorLocationAndRotation(at({x, y, z}), {Pitch = (w.d.pitch or 0) + 0.0, Yaw = yaw + 0.0, Roll = (w.d.roll or 0) + 0.0}, false, {}, true)
    local r = math.rad(yaw - (w.d.yaw or 0))
    for _, l in ipairs(w.lamps) do                           -- (its lamps go with it: placed as if it stood where it began)
        local dx, dy = l.d.x - w.d.x, l.d.y - w.d.y
        l.a:K2_SetActorLocationAndRotation(at({x + dx * math.cos(r) - dy * math.sin(r), y + dx * math.sin(r) + dy * math.cos(r), l.d.z + z - (w.d.z or 0)}),
                                           {Pitch = (l.d.pitch or 0) + 0.0, Yaw = (l.d.yaw or 0) + yaw - (w.d.yaw or 0), Roll = 0.0}, false, {}, true)
    end
end

local function drive(d, t)
    local w = S.cars[d.id]
    if not (w and w.a and w.a:IsValid()) then return end
    if (d.gone == true) ~= (w.gone == true) then
        w.gone = d.gone == true
        for _, a in ipairs(w.all) do pcall(function() a:SetActorHiddenInGame(w.gone) end) end
        for _, l in ipairs(w.lamps) do pcall(function() l.a:SetActorHiddenInGame(w.gone) end) end
    end
    if not d.go then return end
    if not w.trip or w.trip.n ~= d.go.n then
        w.trip = {n = d.go.n, t = t}
        if d.go.fx then w.x, w.y = d.go.fx, d.go.fy end      -- (from there: out of the picture)
        w.trip.x, w.trip.y = w.x, w.y
    end
    local u = math.min(1.0, (t - w.trip.t) / math.max(0.1, d.go.s or 4))
    if w.trip.u == u then return end
    w.trip.u = u
    put_car(w, w.trip.x + (d.go.x - w.trip.x) * u, w.trip.y + (d.go.y - w.trip.y) * u, w.z, w.yaw)
end

-- ---------------------------------------------------------------------- the people
local function wear(p, mesh)
    local m = asset(mesh)
    if not m then return nil end
    local a = spawn("/Script/Engine.SkeletalMeshActor", {p.x, p.y, p.z or 0}, quat(p.pitch, p.yaw, p.roll), p.s)
    if not a then return nil end
    local c = a.SkeletalMeshComponent
    pcall(function() c:SetMobility(MOVABLE) end)
    if not pcall(function() c:SetSkinnedAssetAndUpdate(m, true) end) then c:SetSkeletalMeshAsset(m) end
    -- (its bones moved seen or not: a head keeps to its body, and what is just out of the picture still throws a shadow)
    pcall(function() c.VisibilityBasedAnimTickOption = 0 end)
    pcall(function() c.bEnableUpdateRateOptimizations = false end)
    pcall(function() c:SetCollisionEnabled(0) end)
    pcall(function() c:SetForcedLOD(1) end)                  -- (the finest: these are close-ups)
    return {a = a, c = c}
end

function act(w, path, from, loop)
    if not path or w.anim == path and loop then return end
    local an = asset(path)
    if not an then return end
    for _, x in ipairs(w.parts) do
        pcall(function()
            x.c:PlayAnimation(an, loop ~= false)
            if from and from > 0 then x.c:SetPosition(from + 0.0, false) end
        end)
    end
    w.anim = path
end

local function make_person(p)
    local w = {d = p, parts = {}, x = p.x, y = p.y, z = p.z or 0, yaw = p.yaw or 0}
    for _, mesh in ipairs(p.wear or {}) do
        local got = wear(p, mesh)
        if got then
            w.parts[#w.parts + 1] = got
            if #w.parts == 1 and p.cols then pcall(dye, got.c, p.cols) end
            if mesh:find("_Hair", 1, true) then pcall(hair, got.c, p.hair) end
        end
    end
    if #w.parts == 0 then return false end
    act(w, p.anim, p.at, true)
    if p.board and Hands then                                -- (both hands up behind it, whatever else the movement does)
        local cs = {}
        for _, q in ipairs(w.parts) do cs[#cs + 1] = q.c end
        w.hands = Hands.new(cs)
    end
    if p.gone then
        w.gone = true
        for _, q in ipairs(w.parts) do pcall(function() q.a:SetActorHiddenInGame(true) end) end
    end
    S.people[p.id] = w
    return true
end

local function move(w, x, y, z, yaw)
    if w.x == x and w.y == y and w.z == z and w.yaw == yaw then return end
    w.x, w.y, w.z, w.yaw = x, y, z, yaw
    local l = at({x, y, z})
    for _, q in ipairs(w.parts) do
        pcall(function() q.a:K2_SetActorLocationAndRotation(l, {Pitch = (w.d.pitch or 0) + 0.0, Yaw = yaw + 0.0, Roll = (w.d.roll or 0) + 0.0}, false, {}, true) end)
    end
end

-- a movement kept to a part of itself, to and fro (an arm that goes on waving)
local function swing(w, span)
    if not span and not w.rate then return end
    local ok, at = pcall(function() return w.parts[1].c:GetPosition() end)
    if not ok or type(at) ~= "number" then return end
    local r = not span and 1.0 or at >= span[2] and -1.0 or at <= span[1] and 1.0 or w.rate or 1.0
    if r == w.rate then return end
    w.rate = span and r or nil
    for _, q in ipairs(w.parts) do pcall(function() q.c:SetPosition(at, false) q.c:SetPlayRate(r) end) end
end

-- Where they are to be now: a new `go` starts a walk from where they stand; a new `anim` is acted.
local function direct(p, t)
    local w = S.people[p.id]
    if not w then return end
    if p.anim ~= w.d.anim then w.hands = nil act(w, p.anim, p.at, true) end
    swing(w, p.span)
    if (p.gone == true) ~= (w.gone == true) or not w.told then
        w.told, w.gone = true, p.gone == true
        for _, q in ipairs(w.parts) do pcall(function() q.a:SetActorHiddenInGame(w.gone) end) end
        for _, h in ipairs(S.held) do if h.who == p.id then pcall(function() h.a:SetActorHiddenInGame(w.gone) end) end end
    end
    if p.go and (not w.walk or w.walk.n ~= p.go.n) then
        w.walk = {n = p.go.n, t = t, s = math.max(0.1, p.go.s or 3), from = {w.x, w.y}, to = {p.go.x, p.go.y}, yaw = p.go.yaw, then_ = p.go["then"]}
    end
    w.d = p
    local k = w.walk
    if k then
        local u = math.min(1.0, (t - k.t) / k.s)
        move(w, k.from[1] + (k.to[1] - k.from[1]) * u, k.from[2] + (k.to[2] - k.from[2]) * u, w.z, u < 1.0 and p.yaw or k.yaw or p.yaw or w.yaw)
        if u >= 1.0 and k.then_ and not k.done then
            k.done = true
            act(w, k.then_, 0, true)
        end
    else
        move(w, p.x, p.y, p.z or 0, p.yaw or 0)
    end
end

-- ---------------------------------------------------------------------- the camera
-- A picture that doesn't hunt for its brightness: `ev` steps lighter (+) or darker (-), and a film's look.
local function look_of(c, d)
    local P = c.PostProcessSettings
    local function set(k, v) pcall(function() P["bOverride_" .. k] = true P[k] = v end) end
    set("AutoExposureMethod", 2)                             -- (AEM_Manual)
    set("AutoExposureApplyPhysicalCameraExposure", false)
    set("AutoExposureBias", (d.ev or 0) + 0.0)
    set("VignetteIntensity", (d.vignette or 0.75) + 0.0)
    set("FilmGrainIntensity", (d.grain or 0.35) + 0.0)
    set("BloomIntensity", (d.bloom or 0.9) + 0.0)
    set("MotionBlurAmount", 0.0)
    set("DepthOfFieldFocalDistance", (d.focus or 0) * 100.0)            -- (0: all of it sharp)
    set("DepthOfFieldFstop", (d.fstop or (d.focus and 2.0 or 22.0)) + 0.0)
    if d.sat then set("ColorSaturation", {X = d.sat, Y = d.sat, Z = d.sat, W = 1.0}) end
    pcall(function() c.PostProcessBlendWeight = 1.0 end)
end

local function make_camera()
    local a = spawn("/Script/Engine.CameraActor", {0, 0, 1.6})
    if not a then return false end
    pcall(function() a.CameraComponent:SetConstraintAspectRatio(false) end)
    pcall(function() a.CameraComponent.bConstrainAspectRatio = false end)
    S.cam = a
    -- the eye light: a small soft lamp by the camera, for the faces it is on (shot.eye, candelas)
    local e = spawn("/Script/Engine.PointLight", {0, 0, 1.6})
    if e then
        local c = e.LightComponent
        pcall(function() c:SetMobility(MOVABLE) end)
        pcall(function() c:SetIntensityUnits(1) end)
        pcall(function() c:SetLightColor(lin("FFE9D2"), true) end)
        pcall(function() c:SetIntensity(0.0) end)
        pcall(function() c:SetAttenuationRadius(450.0) end)
        pcall(function() c:SetSourceRadius(18.0) end)
        pcall(function() c:SetCastShadows(false) end)
        S.eye = {a = e, c = c}
    end
    return true
end

local function film(d, t)
    local a, k = S.cam, d.cam
    if not (a and a:IsValid() and k) then return end
    if not S.shot or S.shot.n ~= k.n then
        S.shot = {n = k.n, t = t}
        pcall(look_of, a.CameraComponent, {ev = (d.ev or 0) + (k.ev or 0), vignette = k.vignette, grain = k.grain, bloom = k.bloom, focus = k.focus,
                                           fstop = k.fstop, sat = d.sat})
        if S.eye then pcall(function() S.eye.c:SetIntensity((k.eye or 0) + 0.0) end) end
    end
    local age = t - S.shot.t
    local u = k.s and k.s > 0 and smooth(age / k.s) or 0.0
    local p, l = mix(k.from, k.to or k.from, u), mix(k.look, k.look2 or k.look, u)
    local pitch, yaw = towards(p, l)
    local h = k.shake or 0.12                                -- (held by hand: slow, never a jitter)
    pitch = pitch + h * (math.sin(age * 0.83) + 0.5 * math.sin(age * 1.91 + 1.3))
    yaw = yaw + h * (math.sin(age * 0.61 + 0.7) + 0.5 * math.sin(age * 1.47))
    a:K2_SetActorLocationAndRotation(at(p), {Pitch = pitch, Yaw = yaw, Roll = (k.roll or 0) + 0.0}, false, {}, true)
    if S.eye and (k.eye or 0) > 0 then                       -- (to the camera's left and under it, as a reflector: into the eyes)
        local w = math.rad(yaw - 90.0)
        pcall(function() S.eye.a:K2_SetActorLocation(at({p[1] + math.cos(w) * 0.5, p[2] + math.sin(w) * 0.5, p[3] - 0.35}), false, {}, true) end)
    end
    local f, f2 = k.fov or 45, k.fov2 or k.fov or 45
    a.CameraComponent:SetFieldOfView(f + (f2 - f) * u)
end

local function lights(t)
    if S.glow then                                           -- (taken once all of it stands, and once more a little after)
        S.glow.n = S.glow.n + 1
        if S.glow.n == 3 or S.glow.n == 40 then pcall(function() S.glow.c:RecaptureSky() end) end
    end
    for _, l in ipairs(S.lamps) do
        local d, v = l.d, l.d.cd or 10
        if d.blink and d.blink > 0 then v = (t % d.blink) < d.blink / 2 and v or 0.0 end
        if d.flicker and d.flicker > 0 then
            -- (a tube going: steady, then a stutter now and then)
            local w = math.sin(t * 2.1) * math.sin(t * 3.7 + 1.0) * math.sin(t * 0.9 + 2.0)
            if w > 0.45 then v = v * (1.0 - d.flicker * (math.sin(t * 61.0) > 0 and 1.0 or 0.25)) end
        end
        if math.abs(v - l.on) > 0.01 then
            l.on = v
            pcall(function() l.c:SetIntensity(v + 0.0) end)
        end
    end
end

-- ---------------------------------------------------------------------- the set, up and down
-- the level's sun, sky, clouds and fog: out while a set stands, and back exactly as they were
local SKY = {"SkyLightComponent", "DirectionalLightComponent", "ExponentialHeightFogComponent", "VolumetricCloudComponent",
             "SkyAtmosphereComponent"}

local function sky_out()
    S.sky = {}
    for _, k in ipairs(SKY) do
        for _, c in ipairs(FindAllOf(k) or {}) do
            pcall(function()
                local n = c:IsValid() and c:GetFullName() or ""
                if n:find("PersistentLevel", 1, true) and not S.own[n] and c:IsVisible() then
                    c:SetVisibility(false, false)
                    S.sky[#S.sky + 1] = c
                end
            end)
        end
    end
end

local function sky_back()
    for _, c in ipairs(S.sky or {}) do pcall(function() if c:IsValid() then c:SetVisibility(true, false) end end) end
    S.sky = nil
end

-- The menu's own cameras are a level sequence (LS_MainMenuCameras), and one that plays asks for the view again every
-- frame: ours was on for a frame at most, and the page showed the menu's ground through the set's mist (28 Dec 2026). Its
-- cuts are off while a set stands; it plays on meanwhile, and has the view again as soon as they are back.
local function cuts_out()
    S.cuts = S.cuts or {}
    for _, q in ipairs(FindAllOf("LevelSequencePlayer") or {}) do
        pcall(function()
            if q:IsValid() and q:GetFullName():find("PersistentLevel", 1, true) and not q.PlaybackSettings.bDisableCameraCuts then
                q.PlaybackSettings.bDisableCameraCuts = true
                S.cuts[#S.cuts + 1] = q
            end
        end)
    end
end

local function cuts_back()
    for _, q in ipairs(S.cuts or {}) do pcall(function() if q:IsValid() then q.PlaybackSettings.bDisableCameraCuts = false end end) end
    S.cuts = nil
end

local function view(on)
    local pc = UEHelpers.GetPlayerController()
    if not (pc and pc:IsValid()) then return end
    if on then
        if not S.was then pcall(function() S.was = pc:GetViewTarget() end) end
        pc:SetViewTargetWithBlend(S.cam, 0.0, 0, 0.0, false)
    elseif S.was and S.was:IsValid() then
        pc:SetViewTargetWithBlend(S.was, 0.0, 0, 0.0, false)
    end
end

-- still ours? (looked at every frame, a hundredth of a ms: the menu has another camera, the one round the car, that can
-- take it, and a frame of the menu's ground is seen as a flash)
local function keep_view()
    local pc = UEHelpers.GetPlayerController()
    if not (pc and pc:IsValid() and S.cam and S.cam:IsValid()) then return end
    local v = pc:GetViewTarget()
    if v and v:IsValid() and v:GetAddress() == S.cam:GetAddress() then return end
    once("view:" .. tostring(S.key), "%s: the view taken back from %s", S.key, v and v:IsValid() and v:GetFullName() or "nothing")
    cuts_out()
    pc:SetViewTargetWithBlend(S.cam, 0.0, 0, 0.0, false)
end

local function strike()
    if not S then return end
    if S.seen then
        pcall(view, false)
        cuts_back()
        sky_back()
    end
    for _, a in ipairs(S.actors) do pcall(function() if a:IsValid() then a:K2_DestroyActor() end end) end
    S, state = nil, "off"
end

local function build(d, world)
    local pc = UEHelpers.GetPlayerController()
    local l = pc.PlayerCameraManager:GetCameraLocation()
    S = {key = d.key, world = world, o = {l.X, l.Y, l.Z + UP}, todo = {}, actors = {}, people = {}, cars = {}, lamps = {}, own = {}, held = {}, keep_sky = d.sky, missing = 0}
    state, why = "building", nil
    S.todo[1] = {make_camera}
    for _, p in ipairs(d.parts or {}) do S.todo[#S.todo + 1] = {make_part, p} end
    for _, p in ipairs(d.people or {}) do S.todo[#S.todo + 1] = {make_person, p} end
    for _, p in ipairs(d.cars or {}) do S.todo[#S.todo + 1] = {make_car, p} end
    if d.falls then S.todo[#S.todo + 1] = {make_falls, d.falls} end
    for _, p in ipairs(d.fog or {}) do S.todo[#S.todo + 1] = {make_fog, p} end
    for _, p in ipairs(d.lamps or {}) do S.todo[#S.todo + 1] = {make_lamp, p} end
    S.n = #S.todo
    for _, c in ipairs(d.cars or {}) do S.n = S.n + #(c.pieces or {}) + #(c.lamps or {}) end
end

-- the hands of whoever holds the board. -> are any still being looked for? (before the set is seen; two or three seconds at most)
local function hold()
    local looking = false
    for _, w in pairs(S.people) do
        if w.hands then
            Hands.tick(w.hands, S.o[3] + w.z * 100.0)
            looking = looking or not w.hands.done
        end
    end
    return looking
end

-- Is all of it in the picture? The engine leaves a piece out until the graphics card's program for it is made: seconds, for
-- what a PC has never drawn before (r.PSOPrecache.ProxyCreationWhenPSOReady is 1 in the game: a car was its glass, its tyres
-- and two people sat in the air for 4 s, 28 Dec 2026). So the set is looked at behind the page's still picture first, until
-- nothing more comes into it and no car before the camera is without its body.
local function all_there(d, t)
    if t - S.since >= STILL_MOST_S then return true end
    if S.looked and t - S.looked < 0.08 then return false end      -- (a ms for a big set)
    S.looked = t
    for _, a in ipairs(S.actors) do
        if not S.drawn[a] then
            local ok, yes = pcall(function() return a:WasRecentlyRendered(0.2) end)
            if yes or not ok then S.drawn[a], S.last_new = true, t end
        end
    end
    local p, l = d.cam.from, d.cam.look
    for _, w in pairs(S.cars) do
        -- (one far off or behind the camera may never be: its lamps' shadows alone count some of its pieces as drawn)
        local x, y = w.x - p[1], w.y - p[2]
        local seen = x * (l[1] - p[1]) + y * (l[2] - p[2]) > 0 and x * x + y * y < 900.0
        if seen and not w.d.gone and w.body and not S.drawn[w.body] then
            for _, a in ipairs(w.all) do if S.drawn[a] then return false end end
        end
    end
    return t - math.max(S.since, S.last_new or 0.0) >= STILL_S
end

-- Is the game's own loading picture still over everything? After a stage the menu's level is there, and a set in it built
-- and drawn, some 5 s before that picture goes: the page turned clear on it, and the first words after a stage were said
-- over the game's logo (28 Dec 2026). The game says why it shows it: "bShowShouldLoadingScreen is true", then "Keeping
-- loading screen up for an additional 1.00 seconds...", and else that the reason is unknown.
local function loading()
    local ok, says = pcall(function()
        if S.loads == nil then S.loads = FindFirstOf("LoadingScreenSubsystem") or false end
        if not S.loads or not S.loads:IsValid() then return "" end
        local s = S.loads:GetDebugReasonForShowingOrHidingLoadingScreen()
        return type(s) == "string" and s or s:ToString()
    end)
    return ok and (says:find("bShow", 1, true) or says:find("Keeping loading screen", 1, true)) ~= nil
end

function M.ready() return state == "on" end

-- "off" / "building 12/40" / "on" / "failed <why>": the app is told (appui.lua), so that its page shows the picture
function M.state()
    if state == "building" and S then return string.format("building %d/%d %s", S.n - #S.todo, S.n, S.key) end
    if state == "failed" then return "failed " .. tostring(why) end
    return S and state .. " " .. S.key or state
end

function M.tick(d, world, t)
    local dt = last_t and math.max(0.0, math.min(0.2, t - last_t)) or 0.016
    last_t = t
    if S and S.world ~= world then S, state = nil, "off" end             -- (another level: it took the set along)
    if type(d) ~= "table" then
        if S then strike() end
        if state == "failed" then state = "off" end
        return
    end
    if state == "failed" then
        if why == d.key then return end
        state = "off"
    end
    if S and S.key ~= d.key then strike() end
    if not S then build(d, world) end
    if state == "building" then
        -- (just asked for, a thing can be missing for a frame or two: the colour is waited for, a second at most)
        S.waited = (S.waited or 0) + 1
        if S.waited < 60 and not asset(PLAIN) then return end
        local t0, long = os.clock(), math.max(1.0, math.min(8.0, dt / 0.025))
        for _ = 1, math.floor(PER_FRAME * long) do
            local o = os.clock() - t0 < SLICE_S * long and table.remove(S.todo, 1) or nil
            if not o then break end
            local ok, e = pcall(o[1], o[2])
            if (not ok or not e) and (o.tries or 0) < 20 then      -- (often only not loaded yet: at the end of the queue again)
                o.tries = (o.tries or 0) + 1
                S.todo[#S.todo + 1] = o
            elseif not ok or not e then
                S.missing = S.missing + 1
                once("make:" .. tostring(S.key) .. tostring(o[2] and (o[2].m or o[2].id or o[2].k)), "%s: not made: %s (%s)", S.key,
                     tostring(o[2] and (o[2].m or o[2].id or o[2].k) or "camera"), tostring(e))
            end
        end
        if #S.todo == 0 then
            if not S.cam or not next(S.people) and #(d.people or {}) > 0 or S.missing > S.n * 0.25 then
                log("%s: given up, %d of %d missing", d.key, S.missing, S.n)
                strike()
                state, why = "failed", d.key
                return
            end
            if hold() then return end
            if not S.seen then
                film(d, t)
                S.seen, S.since, S.drawn = true, t, {}
                if not S.keep_sky then sky_out() end
                cuts_out()
                view(true)
            end
            pcall(keep_view)
            film(d, t)
            lights(t)
            if t - (S.stood or t) < LOADING_MOST_S and loading() then
                S.stood = S.stood or t
                S.since = t                                  -- (nothing of it counts as seen before that is gone)
                return
            end
            if not all_there(d, t) then return end
            state = "on"
            S.shot.t = t                                     -- (its camera begins to move now that it is seen)
            log("%s: up, %d pieces, %d missing, all in the picture after %.1f s", d.key, S.n, S.missing, t - S.since)
        end
        return
    end
    for _, p in ipairs(d.people or {}) do direct(p, t) end
    hold()
    for _, p in ipairs(d.cars or {}) do drive(p, t) end
    pcall(keep_view)
    film(d, t)
    lights(t)
    fall(t)
end

return M
