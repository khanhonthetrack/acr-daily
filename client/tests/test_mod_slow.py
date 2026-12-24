"""main.lua's slow-frame log (SLOW): every 10 s on a stage one line with the game's frames and the mod's share of them,
and each part of the mod's frame timed, so a driver's "freezes" report says whose frames were long (players' reports,
Dec 2026). Run on main.lua's own SLOW block with a Lua interpreter, when one is at hand."""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from acr_daily import modinstall  # noqa: E402

HERE = os.path.dirname(__file__)
SCRIPTS = os.path.join(HERE, '..', '..', 'mod', 'ACRDailyGhosts', 'Scripts')
LUA = next((x for x in (shutil.which('lua'), shutil.which('lua5.4'), shutil.which('texlua'),
                        r'D:\MiKTeX\miktex\bin\x64\texlua.exe') if x and os.path.exists(x)), None)

HARNESS = r'''
local src = io.open(arg[1]):read("a")
local a = src:find("SLOW = {", 1, true)
local b = src:find("-- This mod's clock", a, true)
local lines = {}
local now = 0
os.clock = function() return now end                      -- (the frames' times made up)
local chunk = assert(load("local log, UEHelpers = ...\n" .. src:sub(a, b - 1), "slow", "t", _ENV))
chunk(function(fmt, ...) lines[#lines + 1] = string.format(fmt, ...) end, {})
-- a stage: 300 frames to settle, then 50 a second; one frame of the game's 300 ms long, one of the mod's 30 ms
SLOW.stage_frames = 301
local function frame(game_ms, mod_ms, note)
    now = now + game_ms / 1000
    local t0 = now
    SLOW.in_step = true
    if note then SLOW.run(note, function() now = now + mod_ms / 1000 end) else now = now + mod_ms / 1000 end
    SLOW.frame(t0, {{"ghost cars", mod_ms}, {"displays", 0}, {"pages", 0}})
end
for i = 1, 200 do frame(19, 1) end
frame(300, 1)
frame(19, 30, "ghosts file")
for i = 1, 900 do frame(19, 1) end
for _, l in ipairs(lines) do print(l) end
'''

# the player's controller and "is your car driving?", main.lua's own blocks with UE4SS's own UEHelpers (from the zip the app
# installs) and a made-up game that counts the walks through every object
MINE_HARNESS = r'''
local src = io.open(arg[1]):read("a")
local walks = 0
local function obj(at) return {IsValid = function(o) return not o.gone end, GetAddress = function() return at end} end
local none = {IsValid = function() return false end, GetAddress = function() return 0 end}
CreateInvalidObject = function() return none end
local pc
FindAllOf = function(cls) walks = walks + 1 return cls == "PlayerController" and pc and {pc} or nil end
FindFirstOf = function() walks = walks + 1 return none end
local H = dofile(arg[2])
local a = src:find("SLOW = {", 1, true)
local b = src:find("-- This mod's clock", a, true)
local said = {}
local chunk = assert(load("local log, UEHelpers = ...\n" .. src:sub(a, b - 1), "mine", "t", _ENV))
local function check(c, m) if not c then error(m, 2) end end
local function controller(at, player)
    local c = obj(at)
    c.IsPlayerController = function() return true end
    c.GetWorld = function() return obj(at + 1) end
    c.Player = player or none
    if player then player.PlayerController = c end
    return c
end
local function frames(n) walks = 0 for _ = 1, n do H.GetPlayerController() H.GetWorld() H.GetWorld() end return walks end
local me = obj(1)
pc = controller(100, me)
check(frames(600) == 1800, "UEHelpers as it comes: a walk each time")
chunk(function(fmt, ...) said[#said + 1] = string.format(fmt, ...) end, H)
check(frames(600) <= 1, "one walk at most in 600 frames: " .. walks)
check(H.GetPlayerController() == pc and H.GetWorld():GetAddress() == 101, "the right one")
-- a new level: another controller, the old one's object still there
local old = pc
pc = controller(200, me)
check(frames(10) == 0 and H.GetPlayerController() == pc and pc ~= old, "the new level's, at once")
-- between two levels: none; then the next
me.PlayerController, pc = none, nil
check(not H.GetPlayerController():IsValid(), "none between two levels")
pc = controller(300, me)
check(H.GetPlayerController() == pc and frames(10) == 0, "and the next")
-- the player itself gone, and one whose controller can't be read: searched for, as before
me.gone = true
pc = controller(400, nil)
check(H.GetPlayerController() == pc and frames(10) == 30, "searched for when it can't be read")
check(#said == 2 and said[1]:find("own player", 1, true) and said[2]:find("each time", 1, true), "said once each: " .. #said)
-- driving or not, by where the car is
SLOW.at(10.0, 0, 0, 0)
check(SLOW.moving == false, "the first place says nothing")
SLOW.at(10.25, 500, 0, 0)
check(SLOW.moving == true, "20 m/s")
SLOW.at(10.5, 510, 0, 0)
check(SLOW.moving == false, "0.4 m/s: standing")
print("ok")
'''


@unittest.skipUnless(LUA, 'no Lua interpreter')
class SlowFrames(unittest.TestCase):

    def run_lua(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, 'h.lua')
            with open(p, 'w') as f:
                f.write(HARNESS)
            r = subprocess.run([LUA, p, os.path.join(SCRIPTS, 'main.lua')], capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return r.stdout.splitlines()

    def test_whose_frames_were_long(self):
        out = self.run_lua()
        self.assertTrue(any(l.startswith("slow: game frame 300 ms (this mod's frame before it: 1 ms)") for l in out), out)
        self.assertTrue(any(l.startswith('slow frame 30 ms (ghost cars 30): ghosts file 30 ms') for l in out), out)
        sums = [l for l in out if l.startswith('frames: ')]
        self.assertGreaterEqual(len(sums), 2, out)
        # (whole frames, start to start: the game's 300 ms and the mod's 1 after it; 19 + 30 the 33+ one)
        self.assertIn('longest 301 ms, 2 of 33+ ms, 1 of 50+, 1 of 100+', sums[0])
        self.assertIn('this mod:', sums[0])
        self.assertIn('longest 30.0 (ghost cars 30.0, 1.06 a frame; displays 0.0, 0.00 a frame; pages 0.0, 0.00 a frame)', sums[0])
        self.assertIn('0 of 100+', sums[-1])                       # (the next 10 s: none)

    def test_no_walk_through_every_object_each_frame(self):
        """(UEHelpers' GetPlayerController and GetWorld each make one every time: several a frame, all stage long, ghost
        cars off too: up to a quarter of each frame in drivers' logs, 24 Dec 2026)"""
        with tempfile.TemporaryDirectory() as d:
            p, u = os.path.join(d, 'h.lua'), os.path.join(d, 'UEHelpers.lua')
            with open(p, 'w', encoding='utf-8') as f:
                f.write(MINE_HARNESS)
            with zipfile.ZipFile(os.path.join(HERE, '..', '..', 'mod', 'ue4ss', modinstall.UE4SS_ZIP)) as z, open(u, 'wb') as f:
                f.write(z.read('ue4ss/Mods/shared/UEHelpers/UEHelpers.lua'))
            r = subprocess.run([LUA, p, os.path.join(SCRIPTS, 'main.lua'), u], capture_output=True, text=True, timeout=60)
        self.assertEqual(r.stdout.strip().splitlines()[-1:], ['ok'], r.stdout + r.stderr)

    def test_the_mod_still_compiles(self):
        """(main.lua's main chunk is at Lua's 200 locals: one more and the game has no mod at all)"""
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, 'c.lua')
            with open(p, 'w') as f:
                f.write('for i = 1, #arg do local ok, e = loadfile(arg[i]) if not ok then print(e) os.exit(1) end end')
            files = [os.path.join(SCRIPTS, n) for n in ('main.lua', 'hud.lua', 'appui.lua')]
            r = subprocess.run([LUA, p] + files, capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)


if __name__ == '__main__':
    unittest.main()
