"""The aids test mod (its main.lua as it is) in a made-up game, and what read_result.py makes of its file.

    pip install lupa; python -m unittest tools/aids_test/test_aids.py"""
import os
import sys
import tempfile
import unittest

try:
    from lupa import lua54
except ImportError:
    lua54 = None
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import read_result as rr  # noqa: E402

GAME = r'''
local G = {t = 100.0, menu = true, stage = 0, clock = 0, valid = false, x = 0, v = 0, rot = {0, 0, 0, 0},
           opt = {ABS0, TC0}, car = {false, false}, race = {}, dash = {}, how = HOW, spin = 1, writes = 0, addr = 1}
local function obj(class, full, t)
    t = t or {}
    G.addr = G.addr + 1
    local a = G.addr
    t.IsValid = t.IsValid or function() return true end
    t.GetFullName = function() return type(full) == "function" and full() or full end
    t.GetAddress = function() return t.addr or a end
    t.GetClass = function() return {GetFName = function() return {ToString = function() return class end} end} end
    return t
end
local function str(s) return {ToString = function() return s end} end
local aids = setmetatable({}, {
    __index = function(_, k) if k == "bABSEnabled" then return G.opt[1] elseif k == "bTCSEnabled" then return G.opt[2] end end,
    __newindex = function(_, k, v)
        assert(G.menu, "an option written on a stage")
        G.writes = G.writes + 1
        G.opt[k == "bABSEnabled" and 1 or 2] = v
    end})
local profile = obj("AcrPlayerProfile", "AcrPlayerProfile /Engine/Transient.GameEngine:P_76561198000000001", {PlayerData = {GameOptions = {DrivingAids = aids}}})
local world = obj("World", function() return G.menu and "World /Game/MainMenu.MainMenu" or "World /Game/Stages/S" .. G.stage .. ".S" .. G.stage end)
local rdata = obj("RaceParticipantDataComponent", "Data", {DrivingAids = setmetatable({}, {__index = function(_, k) return G.race[k == "bABSEnabled" and 1 or 2] end,
    __newindex = function() error("the race's copy written") end})})
local part = obj("BC_RaceParticipant_C", "BC_RaceParticipant_C S.PersistentLevel.P", {ID = str("p1"), RaceParticipantData = rdata})
local vm = obj("ViewmodelRace", "ViewmodelRace UIViewmodelManager.VM", setmetatable({}, {__index = function(_, k)
    if k == "ABSEnabled" then return G.dash[1] elseif k == "TCSEnabled" then return G.dash[2] end end}))
local anim = obj("CarSuspensionsAnimInstance", "Anim", {WheelRotations = G.rot})
local mesh = obj("Mesh", "Mesh", {GetAnimInstance = function() return anim end})
local pawn = obj("BC_Lancia037_C", "Car", {SuspensionsMesh = mesh, K2_GetActorLocation = function() return {X = G.x * 100, Y = 0, Z = 0} end})
local pc = obj("PC", "PC", {PlayerState = {ParticipantId = str("p1"), RaceStateData = setmetatable({}, {__index = function(_, k)
    if k == "bRaceTimeValid" then return G.valid elseif k == "RaceTime" then return G.clock end end})}})
package.preload["UEHelpers"] = function() return {GetWorld = function() return world end, GetPlayerController = function()
    pc.Pawn = not G.menu and pawn or nil return pc end} end
os.clock = function() return G.t end
os.getenv = function() return DIR end
print = function() end
function FindAllOf(c)
    if c == "AcrPlayerProfile" then return {obj(c, "AcrPlayerProfile Default__AcrPlayerProfile", {PlayerData = 0}), profile} end
    if c == "WB_MainMenu_C" then return G.menu and {obj(c, "WB_MainMenu_C /Engine/Transient.M")} or nil end
    if c == "BC_RaceParticipant_C" then return not G.menu and {part} or nil end
    if c == "ViewmodelRace" then return {vm} end
end
function StaticFindObject() return obj("Class", "Class", {ForEachFunction = function(_, f) f({GetFName = function() return str("ApplyOptions") end}) end}) end
function LoopInGameThreadAfterFrames(_, f) G.frame = f end
local DT = 1 / 60
local function frame() G.t = G.t + DT assert(G.frame() == false) end
function G.wait(s) for _ = 1, s / DT do frame() end end
function G.to_menu(s) G.menu, G.valid, G.clock, G.v = true, false, 0, 0 G.wait(s or 8) end
function G.drive(s)
    G.menu, G.stage, G.valid, G.clock, G.x, G.v = false, G.stage + 1, false, 0, 0, 0
    -- the race takes the options as the stage loads; "november": it says so and the car doesn't; "deaf": it never does
    G.race = G.how == "deaf" and {true, true} or {G.opt[1], G.opt[2]}
    G.dash = {G.race[1], G.race[2]}
    G.car = G.how == "works" and {G.race[1], G.race[2]} or {true, true}
    G.wait(3)
    G.valid = true
    for i = 1, s / DT do
        local at = (i * DT) % 14
        local a = at < 6 and 5 or at < 10 and 0 or -8
        G.v = math.max(0, math.min(30, G.v + a * DT))
        G.x = G.x + G.v * DT
        local braking, pulling = at >= 10 and G.v > 1 and not G.gentle, at < 6
        for w = 1, 4 do
            local k = 1.0
            if braking and w <= 2 then k = G.car[1] and (i % 8 < 2 and 0.3 or 0.9) or (at < 11.2 and 0 or 0.8) end
            if pulling and w > 2 and G.v < 20 then k = G.car[2] and 1.1 or 2.2 end
            if G.speeds then G.rot[w] = G.v * k / 0.32 else G.rot[w] = (G.rot[w] + G.v * k * DT / 0.32 * 57.2958) % 360 end
        end
        G.clock = G.clock + DT
        frame()
    end
    G.valid = false
    G.wait(3)
end
return G
'''


@unittest.skipIf(lua54 is None, 'lupa is not installed')
class Aids(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.dir = d.name
        os.mkdir(os.path.join(self.dir, 'x'))
        # (Lua's "\\ACR Daily\\" is no folder here: files named so beside it)
        self.base = os.path.join(self.dir, 'x', 'A')

    def game(self, how='works', abs_=True, tc=False):
        lua = lua54.LuaRuntime(unpack_returned_tuples=True)
        src = GAME.replace('HOW', '"%s"' % how).replace('ABS0', str(abs_).lower()).replace('TC0', str(tc).lower())
        lua.globals().DIR = self.base
        g = lua.execute(src)
        with open(os.path.join(HERE, 'ACRDailyAidsTest', 'Scripts', 'main.lua'), encoding='utf-8') as f:
            lua.execute(f.read())
        return g

    def result(self):
        with open(self.base + '\\ACR Daily\\aids-test-result.txt') as f:
            return f.read()

    def whole(self, g):
        g.to_menu()
        g.drive(45)
        g.to_menu()
        g.drive(45)
        g.drive(45)
        g.to_menu()
        return rr.report(self.result().splitlines())

    def opt(self, g):
        return [g.opt[1], g.opt[2]]

    def test_it_works(self):
        for abs_, tc in ((True, False), (False, False), (True, True)):
            self.setUp()
            g = self.game(abs_=abs_, tc=tc)
            said = self.whole(g)
            self.assertIn('ABS switched off for real: YES', said)
            self.assertIn('Traction control switched off for real: YES', said)
            self.assertIn('Stages with them off: 2\n', said)
            self.assertIn('put back: yes', said)
            self.assertEqual(self.opt(g), [abs_, tc], "the driver's own")
            self.assertNotIn('error', self.result())
            self.assertNotIn('7656', self.result(), 'no Steam id')
            n = g.writes
            g.drive(45)
            g.to_menu()
            self.assertEqual((g.writes, self.opt(g)), (n, [abs_, tc]), 'done: nothing touched any more')

    def test_november_again_is_seen(self):
        """The game says off, the car has them: never a yes."""
        for how in ('november', 'deaf'):
            self.setUp()
            said = self.whole(self.game(how))
            self.assertIn('ABS switched off for real: NO', said)
            self.assertIn('Traction control switched off for real: NO', said)

    def test_the_wheels_values_may_be_speeds(self):
        g = self.game()
        g.speeds = True
        self.assertIn('ABS switched off for real: YES', self.whole(g))

    def test_nobody_braked(self):
        g = self.game('november')
        g.gentle = True
        self.assertIn('ABS switched off for real:', self.whole(g))
        self.assertNotIn('ABS switched off for real: YES', rr.report(self.result().splitlines()))

    def test_closed_or_crashed_anywhere(self):
        g = self.game()
        g.to_menu()
        g.drive(45)
        g.to_menu()
        g.drive(45)                                   # (gone on the stage with them off, and saved so by the game)
        self.assertEqual(self.opt(g), [False, False])
        g = self.game(abs_=False, tc=False)
        g.to_menu()
        g.drive(45)
        g.to_menu()
        self.assertEqual(self.opt(g), [True, False], 'what was found the first time, not our own off')
        self.assertIn('put back: yes', rr.report(self.result().splitlines()))

    def test_a_menu_without_a_stage_driven_changes_no_step(self):
        g = self.game()
        g.to_menu()
        g.drive(5)
        g.to_menu()
        self.assertEqual(self.opt(g), [True, True])
        self.assertNotIn('step off', self.result())


if __name__ == '__main__':
    unittest.main()
