"""main.lua's slow-frame log (SLOW): every 10 s on a stage one line with the game's frames and the mod's share of them,
and each part of the mod's frame timed, so a driver's "freezes" report says whose frames were long (players' reports,
Dec 2026). Run on main.lua's own SLOW block with a Lua interpreter, when one is at hand."""
import os
import shutil
import subprocess
import tempfile
import unittest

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
local chunk = assert(load("local log = ...\n" .. src:sub(a, b - 1), "slow", "t", _ENV))
chunk(function(fmt, ...) lines[#lines + 1] = string.format(fmt, ...) end)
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
        self.assertIn('longest 30.0 (ghost cars 30.0, displays 0.0, pages 0.0)', sums[0])
        self.assertIn('0 of 100+', sums[-1])                       # (the next 10 s: none)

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
