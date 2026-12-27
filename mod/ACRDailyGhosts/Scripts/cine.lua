-- DON'T STOP's scenes played in the game's own engine: a set built of the game's own pieces (its buildings, tents, cars), its
-- people acting on it, lights, and a camera of ours moving through it, behind the app's STORY page.
--
-- Where: in whatever level is loaded, far over it (UP), in a black box of its own: the main menu's level is there whenever
-- that page is, so a scene needs no loading. The level's own sun, sky and fog are put out meanwhile (a set is lit by its
-- lamps alone, the same on every PC and at every hour) and lit again after, and all of the set is taken away.
--
-- What is on a set, who stands where and how the camera goes is the app's (cinesets.py); this file only does it.
-- appui.lua calls tick(data.cine, world's name, now) every frame:
--   {key, parts = {{m, x, y, z, yaw, pitch, roll, s, col, glow, mat}}, people = {{id, wear = {meshes}, cols = {two colours}, anim, at, x, y, z, yaw,
--    go = {x, y, s}, play = {anim, n}}}, lamps = {{k, x, y, z, yaw, pitch, col, cd, r, cone, blink, flicker}},
--    fog = {{x, y, z, r, d}}, cam = {n, s, from = {x, y, z}, to, look, look2, fov, fov2, shake, eye}, ev}
-- lengths in metres from the set's own middle, x forward, y right, z up; or nil: no scene.
-- M.ready() says whether the set stands and is lit: until then, and wherever it can't be made, the page shows its picture.
local UEHelpers = require("UEHelpers")

local M = {}
local UP = 160000.0                -- the set this far over the menu's camera, cm
local MOVABLE = 2
local PER_FRAME, SLICE_S = 6, 0.006   -- pieces made in one frame at most; no other begun after this long
local CUBE, BALL = "/Engine/BasicShapes/Cube.Cube", "/Engine/BasicShapes/Sphere.Sphere"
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
    local sm = asset(p.m == "block" and CUBE or p.m == "ball" and BALL or p.m)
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
    return true
end

local function make_lamp(l)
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
    local a = spawn("/Script/Engine.LocalFogVolume", {f.x, f.y, f.z or 0}, nil, (f.r or 20) / 5.0)   -- (its sphere: 5 m)
    if not a then return false end
    pcall(function()
        local c = a.LocalFogVolumeVolume or a.RootComponent
        c:SetRadialFogExtinction((f.d or 0.05) + 0.0)
        c:SetHeightFogExtinction((f.h or 0.0) + 0.0)
    end)
    return true
end

-- ---------------------------------------------------------------------- the people
local function wear(p, mesh)
    local m = asset(mesh)
    if not m then return nil end
    local a = spawn("/Script/Engine.SkeletalMeshActor", {p.x, p.y, p.z or 0}, quat(0, p.yaw, 0), p.s)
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

-- the clothes' two colours (the crowd's are white, to be dyed so)
local function dye(c, cols)
    local mid = c:CreateDynamicMaterialInstance(0, c:GetMaterial(0), FName("None"))
    for i, n in ipairs({"Layer01 - BaseColorModulation", "Layer01 - BaseColorModulation2"}) do
        if cols[i] then mid:SetVectorParameterValue(FName(n), lin(cols[i])) end
    end
end

local function act(w, path, from, loop)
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
        end
    end
    if #w.parts == 0 then return false end
    act(w, p.anim, p.at, true)
    S.people[p.id] = w
    return true
end

local function move(w, x, y, z, yaw)
    if w.x == x and w.y == y and w.z == z and w.yaw == yaw then return end
    w.x, w.y, w.z, w.yaw = x, y, z, yaw
    local l = at({x, y, z})
    for _, q in ipairs(w.parts) do
        pcall(function() q.a:K2_SetActorLocationAndRotation(l, {Pitch = 0.0, Yaw = yaw + 0.0, Roll = 0.0}, false, {}, true) end)
    end
end

-- Where they are to be now: a new `go` starts a walk from where they stand; a new `anim` is acted.
local function direct(p, t)
    local w = S.people[p.id]
    if not w then return end
    if p.anim ~= w.d.anim then act(w, p.anim, p.at, true) end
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
                if c:IsValid() and c:GetFullName():find("PersistentLevel", 1, true) and c:IsVisible() then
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

local function strike()
    if not S then return end
    if S.seen then
        pcall(view, false)
        sky_back()
    end
    for _, a in ipairs(S.actors) do pcall(function() if a:IsValid() then a:K2_DestroyActor() end end) end
    S, state = nil, "off"
end

local function build(d, world)
    local pc = UEHelpers.GetPlayerController()
    local l = pc.PlayerCameraManager:GetCameraLocation()
    S = {key = d.key, world = world, o = {l.X, l.Y, l.Z + UP}, todo = {}, actors = {}, people = {}, lamps = {}, missing = 0}
    state, why = "building", nil
    S.todo[1] = {make_camera}
    for _, p in ipairs(d.parts or {}) do S.todo[#S.todo + 1] = {make_part, p} end
    for _, p in ipairs(d.people or {}) do S.todo[#S.todo + 1] = {make_person, p} end
    for _, p in ipairs(d.fog or {}) do S.todo[#S.todo + 1] = {make_fog, p} end
    for _, p in ipairs(d.lamps or {}) do S.todo[#S.todo + 1] = {make_lamp, p} end
    S.n = #S.todo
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
        local t0 = os.clock()
        for _ = 1, PER_FRAME do
            local o = os.clock() - t0 < SLICE_S and table.remove(S.todo, 1) or nil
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
            state = "on"
            film(d, t)
            S.seen = true
            sky_out()
            view(true)
            log("%s: up, %d pieces, %d missing", d.key, S.n, S.missing)
        end
        return
    end
    for _, p in ipairs(d.people or {}) do direct(p, t) end
    film(d, t)
    lights(t)
end

return M
