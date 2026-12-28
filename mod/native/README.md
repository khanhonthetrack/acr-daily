# acrnative.dll: native calls for the mod's Lua

UE4SS 3's C++ mod SDK needs Epic's private UE source to build, so the mod stays in Lua and loads this small DLL with
Lua's own `package.loadlib` (UE4SS keeps it on). `acrnative.c` exports one Lua C function, `acr_native(op, ...)`,
that only reads its arguments from the Lua stack and pushes integers back: it never makes a Lua object or raises a Lua
error. It has its own copy of Lua's code, the same version as UE4SS's (5.4.7), and touches nothing but the stack.

| op | what |
| --- | --- |
| `base` | acr.exe's address in memory |
| `find`, `"48 8B ?? ..."` | the first address in acr.exe's code with those bytes (`??`: any), or 0 |
| `read`, addr, size / `write`, addr, value, size | memory (1, 2, 4, 8 bytes); nil where it isn't readable / writable |
| `call`, fn, a1..a4 | `fn(a1, a2, a3, a4)` (x64: rcx, rdx, r8, r9) on the calling thread (the game thread, from a frame loop) |
| `alloc`, size / `free`, p | memory of its own, zeroed |
| `same`, a, b, n | the n bytes at a and b equal |
| `key`, vk | 1 while that key (a Windows virtual key) is held and the game is in front, else 0 |
| `file`, path, every | a number for that file, read every `every` ms from now on by a thread of its own; nil: no thread (8 files at most) |
| `take`, file / `text`, file, at / `held`, file | the newest copy's length and number; 128 of its bytes as 16 integers; the longest read since last asked (ms) |
| `watch`, addr, len, rw / `hits` / `hit`, i, frame | testing: a hardware breakpoint on the game thread, each new call stack kept |

Addresses are plain Lua integers (`object:GetAddress()`).

Build: `powershell -File mod\native\build.ps1` (Zig's C compiler, `winget install zig.zig`, no admin; it fetches
lua-5.4.7.tar.gz from lua.org and checks its hash). The DLL is committed beside the scripts
(`mod/ACRDailyGhosts/Scripts/acrnative.dll`) and installed with them (client/acr_daily/modinstall.py).

## Used by

`stopsave.lua`: the game's NEXT STAGE save made on the results screen, the car stopped (see its header). Its four game
functions are found by their bytes (`SIG`); a game update that changes any of them turns it off, nothing else.

`appfile.lua`: `file`, `take`, `text`, `held`, the app's three files read beside the game. Three copies of each go round
(one the thread fills, one the game reads, one ready between them), swapped by one interlocked exchange: the game never
waits, not even for a lock. The text goes to Lua as integers (`string.pack` puts it together), so this DLL still makes no Lua
object. The first `file` pins the DLL until the game ends: Lua lets go of it as its state closes, with the threads in it.

`freecam.lua`: `key`, whether a key the game thinks is down really is (one let go while a page's button had the
keyboard never came up for the game).

## How the game's functions were found (29 Nov 2026, build 26756580)

- An FSM action's native `Execute` is its class's vtable slot 89 (the CDO's first qword is the vtable: compare a
  class's slots with `FsmActionFlow`'s, the ones that differ are its own). `FsmActionGameSnapshot` -> the
  `RaceSnapshotComponent` store / load; `FsmActionSavePlayerData` -> the player data manager (GameInstance + 0x1e0) and
  its async save.
- What writes the rally's state into the profile: a `watch` on `RaceEventRallyWeekendDataComponent.RaceSubEventIndex`
  while NEXT STAGE ran caught `FsmActionRaceEventToPlayerConfiguration` (in `FSM_RouteNextRaceClient`, Flags 255 =
  `ERaceEventSerializableContext` settings + state) calling the manager's race-event serializer.
- Signatures: the function's first bytes, rel32 call / jump / rip displacements left out, grown until unique.

`tools/` (Python, `pip install pefile capstone`; `ACR_EXE` for another acr.exe): `sig.py <rva>...` a function's
signature, `acrdis.py <rva> [n]` its disassembly (strings and call targets named), `funcof.py <rva>...` the function
holding an address, `mem.py vt <obj>... | q <addr> <n>` the running game's memory (vtables side by side). After a game
update: find each function again from the FSM action's slot 89 (stopsave.lua's comments say which), `sig.py` it, and
put the new bytes in `SIG`.
