-- DON'T STOP, the app's story mode (story.py), on its stages: who stands on the road (storyworld.py) and the lights going
-- out. The app says what is to be there from a good way before; this file makes it out of sight and, frame by frame, shows
-- it as the car comes near and takes it away: the app's word comes ten times a second, three metres apart at speed.
--
-- The people are the game's own crowd (SkeletalMeshActors, standing as they breathe), the cars its parked ones:
-- StaticMeshActors, all without collision, as world.lua's props. The board is a plain block coloured red with SOS written on it. "The lights go"
-- is a black layer over the whole picture (the car's own lamps are left alone): under the subtitles, over the game's HUD.
--
-- appui.lua calls tick(data.story, on a stage, now) every frame: {key, dark 0..1, slow, figs = {{key, x, y, show, gone (m),
-- parts = {{m or sk (a mesh of the story's own people), x, y, up, yaw, s, col, glow, text, act, cols}}, lamps = {{x, y, up, col, i, r, blink}}}}} or nil: everything taken away.
local UEHelpers = require("UEHelpers")
local HERE = (debug.getinfo(1, "S").source or ""):match("^@(.*[/\\])")
local ok_hands, Hands = pcall(function() return HERE and dofile(HERE .. "hands.lua") or require("hands") end)
if not ok_hands or type(Hands) ~= "table" then Hands = nil end

local M = {}
local CROWD = "/Game/Characters/Crowd/"
local function person(dir, name) return CROWD .. dir .. "/" .. name .. "." .. name end
-- (its people that move: their still copies, which its own crowd is made of, stand with their arms out)
local WHO = {
    otto = person("Winter_Otto", "SK_Otto_Winter"), philip = person("Winter_Philip", "SK_Philip_Winter"),
    corey_w = person("Winter_Corey", "SK_Corey_Winter"), carla_w = person("Winter_Carla", "SK_Carla_Winter"),
    isabelle_w = person("Winter_Isabelle", "SK_Isabelle_Winter"), tori = person("Winter_Tori", "SK_Tori_Winter"),
    simon = person("Autumn_Simon", "SK_Simon_Autumn"), ryo = person("Autumn_Ryo", "SK_Ryo_Autumn"),
    corey = person("Autumn_Corey", "SK_Corey_Autumn"), christine = person("Autumn_Christine", "SK_Christine_Autumn"),
    paige = person("Autumn_Paige", "SK_Paige_Autumn"), janet = person("Autumn_Janet", "SK_Janet_Autumn"),
    james = person("Summer_James", "SK_James_Summer"), nathan = person("Summer_Nathan", "SK_Nathan_Summer"),
    amit = person("Summer_Amit", "SK_Amit_Summer"), carla = person("Summer_Carla", "SK_Carla_Summer"),
    isabelle = person("Summer_Isabelle", "SK_Isabelle_Summer"), rin = person("Summer_Rin", "SK_Rin_Summer"),
}
-- how they stand: still, arms down; or both hands up behind the board they hold (folded arms: hands.lua keeps them so)
local ACT = {stand = "/Game/Characters/Common/Shared/Animation/AS_idle_standing_male_A.AS_idle_standing_male_A",
             hold = "/Game/Characters/Crowd/Animation/Standing/Idle/AS_ArmCrossed_01.AS_ArmCrossed_01"}
local MESH = {
    wagon = "/Game/Props/NonDrivableVehicles/StationWagonA/SM_StationWagon.SM_StationWagon",
    tent = "/Game/Props/RallyProps/CanopyTent/SM_CanopyTent3mt.SM_CanopyTent3mt",
    radio = "/Game/Props/RallyProps/Signs/SM_RaceRadioPointA.SM_RaceRadioPointA",
    block = "/Engine/BasicShapes/Cube.Cube", ball = "/Engine/BasicShapes/Sphere.Sphere",
}
local PLAIN = "/Engine/BasicShapes/BasicShapeMaterial.BasicShapeMaterial"
local BRIGHT = "/Engine/EngineMaterials/EmissiveMeshMaterial.EmissiveMeshMaterial"   -- (gives its own light: a part's `glow`)
local MOVABLE = 2
local Z = 380                      -- (the subtitles are appui.lua's overlay at 390, its pages at 400)
local PER_FRAME = 2                -- actors made in one frame at most

local figs = {}                    -- key -> {def, actors, lamps, todo, shown, gone, z}
local level_now = nil
local said = {}
local black = nil                  -- {root, panel, a}
local KSL

local function log(fmt, ...) print("[ACRDailyStory] " .. string.format(fmt, ...) .. "\n") end

local function once(what, fmt, ...)
    if said[what] then return end
    said[what] = true
    log(fmt, ...)
end

-- (looked for each time, never kept: a thing nobody uses any more is cleared away by the engine, and one kept here from
-- before was a crash at its next use, the game 27 Dec 2026)
local function asset(path)
    if not path then return nil end
    local got = StaticFindObject(path)
    if not (got and got:IsValid()) then
        pcall(function() LoadAsset(path) end)
        got = StaticFindObject(path)
    end
    if got and got:IsValid() then return got end
    once("no:" .. path, "not in this game: %s", path)
    return nil
end

local function lin(hex)
    local function ch(i)
        local v = (tonumber(hex:sub(i, i + 1), 16) or 0) / 255
        return v <= 0.04045 and v / 12.92 or ((v + 0.055) / 1.055) ^ 2.4
    end
    return {R = ch(1), G = ch(3), B = ch(5), A = 1.0}
end

-- the ground under (x, y), looked for `reach` cm either side of z -> its height, or nil
local function ground(world, x, y, z, reach)
    if not (KSL and KSL:IsValid()) then KSL = StaticFindObject("/Script/Engine.Default__KismetSystemLibrary") end
    local out = {}
    local ok, got = pcall(function()
        return KSL:LineTraceSingle(world, {X = x, Y = y, Z = z + reach}, {X = x, Y = y, Z = z - reach}, 0, false,
                                   {}, 0, out, true, {R = 0, G = 0, B = 0, A = 0}, {R = 0, G = 0, B = 0, A = 0}, 0.0)
    end)
    if not (ok and got) then return nil end
    local hz = nil
    pcall(function() hz = out.OutHit.ImpactPoint.Z end)
    if hz == nil then pcall(function() hz = out.ImpactPoint.Z end) end
    return hz
end

local function turned(yaw)
    local half = math.rad(yaw or 0) / 2
    return {X = 0.0, Y = 0.0, Z = math.sin(half), W = math.cos(half)}
end

local function actor(world, gs, class, x, y, z, yaw, s)
    local cls = asset(class)
    if not cls then return nil end
    local sx, sy, sz = 1.0, 1.0, 1.0
    if type(s) == "table" then sx, sy, sz = s[1], s[2], s[3] elseif s then sx, sy, sz = s, s, s end
    local t = {Rotation = turned(yaw), Translation = {X = x + 0.0, Y = y + 0.0, Z = z + 0.0}, Scale3D = {X = sx, Y = sy, Z = sz}}
    local a = gs:BeginDeferredActorSpawnFromClass(world, cls, t, 1, nil, 0)
    if not (a and a:IsValid()) then return nil end
    pcall(function() a.RootComponent:SetMobility(MOVABLE) end)
    gs:FinishSpawningActor(a, t, 0)
    pcall(function() a:SetActorEnableCollision(false) end)
    a:SetActorHiddenInGame(true)
    return a
end

local function make_part(world, gs, p, z)
    z = z + (p.up or 0)
    if p.m == "words" then
        local a = actor(world, gs, "/Script/Engine.TextRenderActor", p.x, p.y, z, p.yaw, nil)
        if a then
            pcall(function()
                local c = a.TextRender
                c:K2_SetText(FText(p.text or ""))
                c:SetWorldSize(26.0)
                c:SetHorizontalAlignment(1)
                c:SetVerticalAlignment(1)
                c:SetTextRenderColor({R = 255, G = 255, B = 255, A = 255})
            end)
        end
        return a
    end
    local who = WHO[p.m] or p.sk and string.format("/Game/%s.%s", p.sk, p.sk:match("([^/]+)$"))
    if who then
        local sk, an = asset(who), asset(ACT[p.act or "stand"] or ACT.stand)
        local a = sk and an and actor(world, gs, "/Script/Engine.SkeletalMeshActor", p.x, p.y, z, p.yaw, p.s)
        if not a then return nil end
        local c = a.SkeletalMeshComponent
        pcall(function() c:SetMobility(MOVABLE) end)
        if not pcall(function() c:SetSkinnedAssetAndUpdate(sk, true) end) then pcall(function() c:SetSkeletalMeshAsset(sk) end) end
        pcall(function() c:SetCollisionEnabled(0) end)
        if p.cols then                                       -- (their clothes are white, to be dyed: jacket, trousers)
            pcall(function()
                local mid = c:CreateDynamicMaterialInstance(0, c:GetMaterial(0), FName("None"))
                mid:SetVectorParameterValue(FName("Layer01 - BaseColorModulation"), lin(p.cols[1]))
                mid:SetVectorParameterValue(FName("Layer01 - BaseColorModulation2"), lin(p.cols[2]))
            end)
        end
        pcall(function()
            c.VisibilityBasedAnimTickOption = 0             -- (standing right before it is shown, not arms out for a frame)
            c:PlayAnimation(an, true)
            c:SetPosition((math.abs(p.x + p.y) % 700) / 100.0, false)      -- (a row of them: not breathing as one)
        end)
        return a
    end
    local sm = asset(MESH[p.m])
    if not sm then return nil end
    local a = actor(world, gs, "/Script/Engine.StaticMeshActor", p.x, p.y, z, p.yaw, p.s)
    if not a then return nil end
    local c = a.StaticMeshComponent
    pcall(function() c:SetMobility(MOVABLE) end)
    if not pcall(function() c:SetStaticMesh(sm) end) then
        pcall(function() a:K2_DestroyActor() end)
        return nil
    end
    pcall(function() c:SetCollisionEnabled(0) end)
    if p.col then
        pcall(function()
            local mat = asset(p.glow and BRIGHT or PLAIN)
            local mid = mat and c:CreateDynamicMaterialInstance(0, mat, FName("None"))
            if mid and mid:IsValid() then
                local v, k = lin(p.col), p.glow or 1.0
                mid:SetVectorParameterValue(FName("Color"), {R = v.R * k, G = v.G * k, B = v.B * k, A = 1.0})
            end
        end)
    end
    return a
end

local function make_lamp(world, gs, l, z)
    local a = actor(world, gs, "/Script/Engine.PointLight", l.x, l.y, z + (l.up or 100), 0, nil)
    if not a then return nil end
    pcall(function()
        local c = a.PointLightComponent
        c:SetMobility(MOVABLE)
        c:SetLightColor(lin(l.col), true)
        c:SetIntensity((l.i or 1000) + 0.0)
        c:SetAttenuationRadius((l.r or 800) + 0.0)
        c:SetCastShadows(false)
    end)
    return a
end

local function drop(f)
    for _, x in ipairs(f.actors) do pcall(function() if x.a:IsValid() then x.a:K2_DestroyActor() end end) end
    f.actors, f.todo = {}, {}
end

local function hide(f, on)
    for _, x in ipairs(f.actors) do pcall(function() if x.a:IsValid() then x.a:SetActorHiddenInGame(on) end end) end
end

local function pawn_at()
    local pc = UEHelpers.GetPlayerController()
    local p = pc and pc:IsValid() and pc.Pawn or nil
    if not (p and p:IsValid()) then return nil end
    local l = p:K2_GetActorLocation()
    return l and {x = l.X, y = l.Y, z = l.Z} or nil
end

-- ---------------------------------------------------------------------- the lights
local function dark_drop()
    if black and black.root.w:IsValid() then pcall(function() black.root.w:RemoveFromParent() end) end
    black = nil
end

local function dark_tick(K, want, slow, dt)
    if want <= 0 and not black then return end
    if black and not (black.root.w:IsValid() and black.root.w:IsInViewport()) then black = nil end
    if not black then
        local r = K.root(Z)
        if not r then return end
        local p = K.panel(r.tree, {fill = "000000"})
        local s = r.canvas:AddChildToCanvas(p)
        s:SetAnchors({Minimum = {X = 0.0, Y = 0.0}, Maximum = {X = 1.0, Y = 1.0}})
        s:SetOffsets({Left = 0.0, Top = 0.0, Right = 0.0, Bottom = 0.0})
        r.w:SetRenderOpacity(0.0)
        black = {root = r, a = 0.0}
    end
    local a = black.a
    if want > a then a = slow and math.min(want, a + dt / 2.2) or want            -- (out at once, as lamps go)
    else a = math.max(want, a - dt / 0.35) end                                     -- (and back in a flicker)
    if a ~= black.a then
        black.a = a
        black.root.w:SetRenderOpacity(a)
    end
    if a <= 0 and want <= 0 then dark_drop() end
end

-- ---------------------------------------------------------------------- every frame
local last_t = nil

function M.tick(K, data, on_stage, level, t)
    local dt = last_t and math.max(0.0, math.min(0.2, t - last_t)) or 0.016
    last_t = t
    if level ~= level_now then figs, level_now, black = {}, level, nil end        -- (the old level took its actors along)
    if type(data) ~= "table" or not on_stage then
        if next(figs) then
            for _, f in pairs(figs) do drop(f) end
            figs = {}
        end
        if black then dark_drop() end
        return
    end
    dark_tick(K, tonumber(data.dark) or 0, data.slow == 1, dt)
    local want = {}
    for _, d in ipairs(data.figs or {}) do want[d.key] = d end
    for key, f in pairs(figs) do
        if not want[key] then drop(f) figs[key] = nil end
    end
    if not next(want) then return end
    local me = pawn_at()
    if not me then return end
    local world, gs = UEHelpers.GetWorld(), UEHelpers.GetGameplayStatics()
    if not (world and world:IsValid() and gs and gs:IsValid()) then return end
    local made = 0
    for key, d in pairs(want) do
        local f = figs[key]
        local m = math.sqrt((d.x - me.x) ^ 2 + (d.y - me.y) ^ 2) / 100.0
        if not f then
            f = {actors = {}, todo = {}, shown = false, gone = false}
            for _, p in ipairs(d.parts or {}) do f.todo[#f.todo + 1] = {part = p} end
            for _, l in ipairs(d.lamps or {}) do f.todo[#f.todo + 1] = {lamp = l} end
            figs[key] = f
        end
        if not f.gone then
            if f.z == nil and m < 330 then
                f.z = ground(world, d.x, d.y, me.z, 6000.0) or me.z
                f.far = m
            end
            -- (just asked for, a thing can be missing for a frame or two: the board's red is waited for, a second at most)
            f.waited = (f.waited or 0) + 1
            while f.z and made < PER_FRAME and #f.todo > 0 and (f.waited > 60 or asset(PLAIN)) do
                local o = table.remove(f.todo, 1)
                local ok, a = pcall(o.part and make_part or make_lamp, world, gs, o.part or o.lamp, f.z)
                if ok and not a and (o.tries or 0) < 20 then      -- (often only not loaded yet: at the end of the queue again)
                    o.tries = (o.tries or 0) + 1
                    f.todo[#f.todo + 1] = o
                elseif ok and a then f.actors[#f.actors + 1] = {a = a, lamp = o.lamp, up = (o.part or o.lamp).up or 0, act = o.part and o.part.act}
                elseif not ok then once("make", "not made: %s", tostring(a)) end
                if ok and a and f.shown then pcall(function() a:SetActorHiddenInGame(false) end) end
                made = made + 1
            end
            -- (nearer: the ground looked for again, the first time was from far below or above on a mountain road)
            if f.z and f.far and f.far > 100 and m < 100 then
                f.far = m
                local z = ground(world, d.x, d.y, me.z, 1800.0)
                if z and math.abs(z - f.z) > 8 then
                    for _, x in ipairs(f.actors) do
                        pcall(function()
                            local l = x.a:K2_GetActorLocation()
                            x.a:K2_SetActorLocation({X = l.X, Y = l.Y, Z = l.Z + z - f.z}, false, {}, true)
                        end)
                    end
                    f.z = z
                end
            end
            if #f.todo == 0 and f.z and Hands then           -- (who holds a board: their hands up behind it before they are seen)
                if f.hands == nil then
                    local cs = {}
                    for _, x in ipairs(f.actors) do if x.act == "hold" then cs[#cs + 1] = x.a.SkeletalMeshComponent end end
                    f.hands = #cs > 0 and Hands.new(cs) or false
                end
                if f.hands then Hands.tick(f.hands, f.z) end
            end
            if not f.shown and m <= (d.show or 170) and #f.todo == 0 and (not f.hands or f.hands.done) then
                f.shown = true
                hide(f, false)
                log("%s: shown at %.0f m (%d things)", key, m, #f.actors)
            end
            if f.shown and (d.gone or 0) > 0 and m <= d.gone then
                f.gone = true
                drop(f)
            end
            if f.shown then
                for _, x in ipairs(f.actors) do
                    if x.lamp and (x.lamp.blink or 0) > 0 then
                        local on = (t % x.lamp.blink) < x.lamp.blink / 2
                        if on ~= x.on then
                            x.on = on
                            pcall(function() x.a:SetActorHiddenInGame(not on) end)
                        end
                    end
                end
            end
        end
    end
end

return M
