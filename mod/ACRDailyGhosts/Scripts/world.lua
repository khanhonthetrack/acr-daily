-- The app's things in the world (the user, 17 Dec 2026: "continue on drawing the world, use unreal engine stuff"): the
-- school's FREE ROAM activities (the app's roam.py / ig_roam.world) as the game's own rally props where they are: the
-- start and flying-finish signs at a timed run's lines, the timing posts at a speed trap, cones at a drift zone's ends,
-- a ring of cones round CAT AND MOUSE's circle. Each is a StaticMeshActor of the game's own mesh (/Game/Props/
-- RallyProps: the school's level has them all, its baked props), put on the ground found under it (a line trace), with
-- no collision: something to see, nothing to hit. Their names and distances float over them (hud.lua, marks).
--
-- appui.lua calls tick(data.world): {key = its version, objs = {{m = mesh key, x, y, z (cm), yaw (deg), s = scale}},
-- marks = {{x, y, z, text, colour, far}}} or nil (nothing: all taken away). The same key: nothing done again. A level
-- change takes the actors with it: made again on the next level of the same key.
local UEHelpers = require("UEHelpers")

local M = {}
local MESH = {
    start = "/Game/Props/RallyProps/Signs/SM_RaceStart.SM_RaceStart",
    finish = "/Game/Props/RallyProps/Signs/SM_RaceFlyingFinish.SM_RaceFlyingFinish",
    prefinish = "/Game/Props/RallyProps/Signs/SM_RacePreFlyingFinish.SM_RacePreFlyingFinish",
    timer = "/Game/Props/RallyProps/RaceTimer/SM_RaceTimer.SM_RaceTimer",
    cone = "/Game/Props/RallyProps/TrafficConeA/SM_TrafficConeA.SM_TrafficConeA",
    pole = "/Game/Props/RallyProps/CornerCuttingA/SM_CornerCuttingA.SM_CornerCuttingA",
    banner = "/Game/Props/RallyProps/Banners/SM_RallySponsorBannerA.SM_RallySponsorBannerA",
}
local MOVABLE = 2

local made = {}          -- the actors made
local key_now, level_now = nil, nil
local meshes = {}
local said = {}
local KSL, SMA

local function log(fmt, ...) print("[ACRDailyWorld] " .. string.format(fmt, ...) .. "\n") end

local function once(what, fmt, ...)
    if said[what] then return end
    said[what] = true
    log(fmt, ...)
end

local function mesh(m)
    local path = MESH[m]
    if not path then return nil end
    local got = meshes[m]
    if got and got:IsValid() then return got end
    got = StaticFindObject(path)
    if not (got and got:IsValid()) then
        pcall(function() LoadAsset(path) end)
        got = StaticFindObject(path)
    end
    if got and got:IsValid() then
        meshes[m] = got
        return got
    end
    once("mesh:" .. m, "no mesh %s", path)
    return nil
end

-- the ground under (x, y): looked for from 30 m above z to 30 m below; z itself when nothing is hit
local function ground(world, x, y, z)
    if not (KSL and KSL:IsValid()) then KSL = StaticFindObject("/Script/Engine.Default__KismetSystemLibrary") end
    local out = {}
    local ok, got = pcall(function()
        return KSL:LineTraceSingle(world, {X = x, Y = y, Z = z + 3000.0}, {X = x, Y = y, Z = z - 3000.0}, 0, false,
                                   {}, 0, out, true, {R = 0, G = 0, B = 0, A = 0}, {R = 0, G = 0, B = 0, A = 0}, 0.0)
    end)
    if not (ok and got) then return z end
    local hz = nil
    pcall(function() hz = out.OutHit.ImpactPoint.Z end)
    if hz == nil then pcall(function() hz = out.ImpactPoint.Z end) end
    return hz or z
end

local function clear()
    for _, a in ipairs(made) do
        pcall(function() if a:IsValid() then a:K2_DestroyActor() end end)
    end
    made = {}
end

local function spawn(world, gs, o)
    local sm = mesh(o.m)
    if not sm then return nil end
    if not (SMA and SMA:IsValid()) then SMA = StaticFindObject("/Script/Engine.StaticMeshActor") end
    local z = ground(world, o.x, o.y, o.z or 0)
    local half = math.rad(o.yaw or 0) / 2
    local s = o.s or 1.0
    local t = {Rotation = {X = 0.0, Y = 0.0, Z = math.sin(half), W = math.cos(half)},
               Translation = {X = o.x, Y = o.y, Z = z + (o.up or 0)}, Scale3D = {X = s, Y = s, Z = s}}
    local a = gs:BeginDeferredActorSpawnFromClass(world, SMA, t, 1, nil, 0)
    if not (a and a:IsValid()) then return nil end
    pcall(function() a.StaticMeshComponent:SetMobility(MOVABLE) end)    -- (a Static one's mesh can't be set at run time)
    gs:FinishSpawningActor(a, t, 0)
    local c = a.StaticMeshComponent
    pcall(function() c:SetMobility(MOVABLE) end)
    local ok = pcall(function() c:SetStaticMesh(sm) end)
    pcall(function() c:SetCollisionEnabled(0) end)                    -- (NoCollision: the cars drive through)
    pcall(function() a:SetActorEnableCollision(false) end)
    pcall(function() c:SetCastShadow(true) end)
    if not ok then
        pcall(function() a:K2_DestroyActor() end)
        return nil
    end
    return a
end

-- data: the app's world (see the top), or nil
function M.tick(data, level)
    if level ~= level_now then
        made, level_now, key_now = {}, level, nil       -- (the old level's actors went with it: never touched again)
    end
    if type(data) ~= "table" then
        if #made > 0 then clear() end
        key_now = nil
        _G.ACRDAILY_MARKS = nil
        return
    end
    _G.ACRDAILY_MARKS = {list = data.marks or {}, t = os.clock(),
                         star_on = data.stars and data.stars[1] or nil, star_off = data.stars and data.stars[2] or nil,
                         map = type(data.map) == "table" and data.map or nil}       -- (the minimap: hud.lua)
    local key = tostring(data.key or "")
    if key == key_now then return end
    clear()
    key_now = key
    local world = UEHelpers.GetWorld()
    local gs = UEHelpers.GetGameplayStatics()
    if not (world and world:IsValid() and gs and gs:IsValid()) then key_now = nil return end
    local n, bad = 0, 0
    for _, o in ipairs(data.objs or {}) do
        local ok, a = pcall(spawn, world, gs, o)
        if ok and a then
            made[#made + 1] = a
            n = n + 1
        else
            bad = bad + 1
            if not ok then once("spawn", "spawn failed: %s", tostring(a)) end
        end
    end
    log("world %s: %d props put (%d not)", key, n, bad)
end

function M.clear()
    clear()
    key_now = nil
    _G.ACRDAILY_MARKS = nil
end

return M
