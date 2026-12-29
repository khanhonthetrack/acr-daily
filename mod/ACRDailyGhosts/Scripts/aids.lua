-- The driver's own Driving Assists held as an event asks (no ABS, no traction control, the Complete start), from DRIVE until the
-- game is back in its main menu, and then put back as they were. appui.lua says what is asked (setup.aids of the DRIVE, the app's
-- "aids") and ticks this; docs/hardcore-and-assists.md has the why.
--
-- Probed in the game 28 Dec 2026, by the car's wheels under braking and where it starts:
--   the options (AcrPlayerProfile.PlayerData.GameOptions.DrivingAids) are copied into the race as each stage's level loads: right
--     before that, the car really drives so. Changed later, on the Service Park or in SS1, only the next stage's level takes them;
--   the race's own copy, changed on the Service Park, is taken too: the car isn't made yet. On the start line it is (the dash
--     says off, the car goes on with them: 29 Nov 2026);
--   leaving Driving Assists in the pause menu, nothing changed there, copies the options into the race. So they must be right all
--     along, not only the race's copy: a look at that page would switch ABS on in the middle of a stage, a DNF;
--   the game saves the options as that page is left and after every stage, whoever wrote them. So what the driver had is on disk
--     before anything is changed, and is forgotten only once the game's save has it again.
local UEHelpers = require("UEHelpers")

local A = {}
local FILE = (os.getenv("APPDATA") or ".") .. "\\ACR Daily\\own-aids.txt"
local LOOK_S = 0.5               -- looked at this often
local SEARCH_S = 5.0             -- a search through all the game's objects that found nothing: again after this long
local function log(fmt, ...) print("[ACRDailyAids] " .. string.format(fmt, ...) .. "\n") end

-- what an event may ask, each 0 or 1, by the names the app says them with
local FIELDS = {"abs", "tc", "start"}
local GET = {
    abs = function(d) return d.bABSEnabled and 1 or 0 end,
    tc = function(d) return d.bTCSEnabled and 1 or 0 end,
    start = function(d) return d.StartSequenceOptions.StartSequenceType end,     -- (Start Sequence Type: 0 Quick, 1 Complete)
}
local PUT = {
    abs = function(d, v) d.bABSEnabled = v == 1 end,
    tc = function(d, v) d.bTCSEnabled = v == 1 end,
    start = function(d, v) d.StartSequenceOptions.StartSequenceType = v end,
}

-- ---------------------------------------------------------------- what the driver had
local own = {}                   -- field -> the driver's own, while ours is (or may still be) in the game's save
local back = {}                  -- field -> true: put back since the game started (its save may still hold ours)
local function keep()            -- -> is it on disk
    local s = ""
    for _, k in ipairs(FIELDS) do
        if own[k] then s = s .. k .. " " .. own[k] .. "\n" end
    end
    if s == "" then
        os.remove(FILE)
        return true
    end
    local f = io.open(FILE, "w")
    if not f then return false end
    local ok = f:write(s)
    return f:close() and ok and true or false
end
do
    local f = io.open(FILE, "r")
    if f then
        for k, v in (f:read("a") or ""):gmatch("(%a+) ([01])%f[%D]") do
            if GET[k] then own[k] = tonumber(v) end
        end
        f:close()
    end
end

-- ---------------------------------------------------------------- the game's side
local missed = {}
local function search(class, want, t)
    if missed[class] and t - missed[class] < SEARCH_S then return nil end
    for _, o in ipairs(FindAllOf(class) or {}) do
        local ok, yes = pcall(function()
            return o:IsValid() and not o:GetFullName():find("Default__", 1, true) and (not want or want(o))
        end)
        if ok and yes then
            missed[class] = nil
            return o
        end
    end
    missed[class] = t
    return nil
end
local profile = nil
local function options(t)
    if not (profile and profile:IsValid()) then profile = search("AcrPlayerProfile", nil, t) end
    return profile and profile.PlayerData.GameOptions.DrivingAids or nil
end
-- (the title screen is in the menu's level too, the driver's options not read from the save yet: they come over whatever is there)
local function in_main_menu()
    for _, o in ipairs(FindAllOf("WB_MainMenu_C") or {}) do
        local ok, n = pcall(function() return o:IsValid() and o:GetFullName() or "" end)
        if ok and not n:find("Default__", 1, true) and
           (n:find("PersistentLevel", 1, true) or n:find("/Engine/Transient", 1, true)) then return true end
    end
    return false
end

-- the race's own copy on the Service Park: switched there by the driver, or a rally got to without us
-- (IsValid before anything else is asked of an object: a null one crashes the game, past any pcall)
local part, part_of = nil, nil
local function park(want, t)
    local pc = UEHelpers.GetPlayerController()
    local pawn = pc and pc:IsValid() and pc.Pawn
    if not (pawn and pawn:IsValid() and pawn:GetClass():GetFName():ToString():find("ServicePark", 1, true)) then
        part = nil
        return
    end
    if part_of ~= pawn:GetAddress() or not (part and part:IsValid()) then
        local ps = pc.PlayerState
        local id = ps and ps:IsValid() and ps.ParticipantId:ToString() or ""
        -- (from the race event's own list: a search finds the race before's too, of the same name, for a while: drive.lua
        -- own_participant_data. ABS and TC would be switched off there, and not in this race)
        local okp, p = pcall(function()
            local l = StaticFindObject("/Script/acr.Default__RaceEventUtilsFunctionLibrary")
            local ev = l and l:IsValid() and l:GetRaceEvent(pc) or nil
            if not (ev and ev:IsValid()) then return nil end
            local all = ev.Participants
            for i = 1, #all do
                local o = all[i]
                if o and o:IsValid() and o.ID:ToString() == id then return o end
            end
        end)
        p = id ~= "" and (okp and p or search("BC_RaceParticipant_C", function(o) return o.ID:ToString() == id end, t)) or nil
        part, part_of = p and p.RaceParticipantData or nil, pawn:GetAddress()
    end
    if not (part and part:IsValid()) then return end
    local d, changed = part.DrivingAids, false
    for _, k in ipairs(FIELDS) do
        if want[k] and GET[k](d) ~= want[k] then
            PUT[k](d, want[k])
            changed = true
            log("%s: the race's own put to %d on the Service Park", k, want[k])
        end
    end
    if changed then part:OnRep_DrivingAids() end
end

-- ---------------------------------------------------------------- each look
local function look(want, world, t)
    local menu = world:find("MainMenu", 1, true) ~= nil
    local d = options(t)
    if not d then return end
    local here = nil                                     -- (are the options the driver's by now? asked only with something to do)
    local function ready()
        if here == nil then here = not menu or in_main_menu() end
        return here
    end
    for _, k in ipairs(FIELDS) do
        local is, asked = GET[k](d), want and want[k]
        if asked then
            if is ~= asked and ready() then
                local had = own[k]
                own[k] = had or is
                if had or keep() then                    -- (not on disk: nothing is changed, the start line's check says so)
                    PUT[k](d, asked)
                    log("%s: %d for the event (the driver's own: %d)", k, asked, own[k])
                else
                    own[k] = nil
                end
            end
            back[k] = nil
        elseif own[k] and ready() then
            if back[k] and is ~= own[k] or not back[k] and is == own[k] then
                -- changed by the driver since it was put back, or the driver's own as the game read it from its save (or as the
                -- driver put it in Driving Assists): the save has it, nothing left to remember
                own[k] = nil
                keep()
                log("%s: the driver's own is saved", k)
            elseif not back[k] and menu then
                PUT[k](d, own[k])
                back[k] = true
                log("%s: put back to the driver's own, %d", k, own[k])
            end
        end
    end
    if want and not menu then park(want, t) end
end

--- Every frame (appui.lua). want: {abs, tc, start} as an event asks them (each 0 / 1, or none), nil: nothing asked; world: the
--- level's full name; now: at once, not at the next look (a DRIVE: before its rally is made).
local look_t, errors, level = -10, 0, nil
function A.tick(t, want, world, now)
    if world ~= level then                               -- (a level loaded: what was found in the old one may be gone)
        level, profile, part, missed = world, nil, nil, {}
    end
    if not (want or next(own)) or not world or world:find("/Temp/", 1, true) then return end     -- (/Temp/: between two levels)
    if not now and t - look_t < LOOK_S then return end
    look_t = t
    local ok, e = pcall(look, want, world, t)
    if not ok then
        profile, part = nil, nil
        errors = errors + 1
        if errors <= 5 then log("%s", tostring(e)) end
    end
end

return A
