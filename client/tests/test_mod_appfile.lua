-- The app's files as the mod reads them (appfile.lua), run outside the game (test_mod_appfile.py): by the DLL's thread (a
-- stand-in for acrnative.dll's file / take / text / held) and, without it, here; then the pages' and the ghost cars'
-- own code (appui.lua poll_file, main.lua read_ghosts) on both. arg: the scripts' folder, a file to write. Prints "ok".
local here, path = arg[1], arg[2]
package.path = here .. "/?.lua;" .. package.path
local function check(c, m) if not c then error(m, 2) end end
local function put(s) local h = assert(io.open(path, "wb")) h:write(s) h:close() end
local said = {}
SLOW = {moving = false, say = function(f, ...) said[#said + 1] = string.format(f, ...) end, note = function() end}

-- the DLL's side: DLL.now is what the thread read last; a copy is only new when its bytes are
local DLL = {now = nil, number = 0, held = 0, mine = nil, copies = 0}
local function native(op, a, b)
    if op == "file" then return DLL.old ~= true and 1 or nil end
    if op == "held" then local h = DLL.held DLL.held = 0 return h end
    if op == "take" then
        if DLL.now and DLL.now ~= DLL.mine then DLL.mine, DLL.number = DLL.now, DLL.number + 1 end
        if not DLL.mine then return nil end
        return #DLL.mine, DLL.number
    end
    if op == "text" then
        DLL.copies = DLL.copies + 1
        if b >= #DLL.mine then return nil end
        return string.unpack("<" .. ("i8"):rep(16), (DLL.mine:sub(b + 1, b + 128) .. ("\0"):rep(128)):sub(1, 128))
    end
end

for _, beside in ipairs({true, false}) do
    ACRDAILY_NATIVE = native                              -- (false: an older DLL, that knows nothing of files)
    DLL.old, DLL.now, DLL.mine = not beside, nil, nil
    os.remove(path)
    local M = dofile(here .. "/appfile.lua")
    local function open(look) return M.open(path, "pages", 40, look or 1) end
    local function app(s) if beside then DLL.now = s else put(s) end end
    local how = beside and "the DLL's thread: " or "read here: "

    local f = open()
    check(M.beside == beside, how .. "which one")
    check(f:text(0) == nil, how .. "no file yet")
    app("hello")
    check(f:text(0) == "hello" and f:text(0) == nil, how .. "what's new, once")
    for _, n in ipairs({0, 1, 127, 128, 129, 256, 5000}) do
        local x = {}
        for i = 1, n do x[i] = string.char((i * 37 + n) % 256) end
        x = table.concat(x)
        app(x)
        check(f:head(0) == x:sub(1, 128) and f:all() == x, how .. "every byte as it was, " .. n)
    end

    -- the pages (appui.lua): read when the app writes, made again only when they say something else
    local src = io.open(here .. "/appui.lua", "rb"):read("a")
    local a = src:find("local pages_file = ", 1, true)
    local b = src:find("-- ---------------------------------------------------------------------- back to the app", a, true)
    local s1 = src:find("local SHARE = ", 1, true)        -- (a page read a little each frame: here at once, no SHARE.stop)
    local s2 = src:find("-- ---------------------------------------------------------------------- JSON", s1, true)
    local decoded = 0
    local chunk = assert(load("local FILE, ALIVE_S, made = ...\n" .. src:sub(s1, s2 - 1) .. src:sub(a, b - 1) ..
                              "\nprepare = made SHARE.told = 1e9\nreturn poll_file, app_alive, state", "appui", "t", _ENV))
    package.loaded["appfile"] = M
    local poll, alive, state = chunk(path, 4.0, function(j) decoded = decoded + 1 return {json = j} end)
    local function pages(seq, rev, body, tail) return string.format("ACRAPP 1 %d %s\n%s\nend %d\n", seq, rev, body, tail or seq) end
    app(pages(7, "aaaaaaaaaaaa", ("x"):rep(9000)))
    poll(10)
    check(state.rev == "aaaaaaaaaaaa" and state.data.json == ("x"):rep(9000) and decoded == 1, how .. "the pages")
    check(not alive(10), how .. "the first ones seen may be an app's now closed")
    DLL.copies = 0
    app(pages(8, "aaaaaaaaaaaa", ("x"):rep(9000)))
    poll(11)
    check(alive(11) and decoded == 1, how .. "the same pages written again: the app is there, nothing made again")
    check(not beside or DLL.copies == 1, how .. "and only their first words looked at")
    app("ACRAPP 1 9 bbbbbbbbbbbb\n" .. ("y"):rep(300) .. ("x"):rep(8000) .. "\nend 8\n")
    poll(12)
    check(state.rev == "aaaaaaaaaaaa" and decoded == 1, how .. "half written: not taken")
    app(pages(9, "bbbbbbbbbbbb", ("y"):rep(300)))
    poll(12.1)
    check(state.rev == "bbbbbbbbbbbb" and state.data.json == ("y"):rep(300), how .. "then whole")
    check(alive(15.9) and not alive(16.1), how .. "nothing written for 4 s: the app is gone")

    -- the ghost cars (main.lua)
    src = io.open(here .. "/main.lua", "rb"):read("a")
    a = src:find("local ghosts_file = ", 1, true)
    b = src:find("local function angle(a)", a, true)
    local read = assert(load("local GHOSTS_FILE = ...\n" .. src:sub(a, b - 1) .. "\nreturn read_ghosts", "main", "t", _ENV))(path)
    app("ACRDG 2 5 12.5\n77 - 1 2 3 4 5 6 10 20 30 0 0 0 5\nname 77 5 1 FF4655 Ana B\nend 5\n")
    local seq, when, cars, _, names = read(0)
    check(seq == "5" and when == 12.5 and cars["77"][3] == 3 and cars["77"].v[2] == 20 and names["77"].text == "Ana B",
          how .. "a ghost car and its name")
    check(read(0) == nil, how .. "nothing new")
    app("ACRDG 2 6 12.6\n77 - 1 2 3 4 5 6 10 20 30 0 0 0 5\nend 5\n")
    check(read(0) == nil, how .. "lines of two updates")

    if beside then
        said, DLL.held, SLOW.moving = {}, 3001, true
        f:head(0)
        check(#said == 1 and said[1] == "slow file 3001 ms: pages, the game didn't wait for it, driving", "a read held up is told: " .. tostring(said[1]))
        DLL.held = 5
        f:head(0)
        check(#said == 1, "a quick one isn't")
        SLOW.moving = false
    else
        -- made anew by an older app: opened again after 10 s with nothing new, never while the car moves
        local g, opened, real = open(), 0, io.open
        io.open = function(...) opened = opened + 1 return real(...) end
        g:text(0)
        SLOW.moving = true
        for t = 1, 60 do g:text(t) end
        check(opened == 1, how .. "kept open while driving: " .. opened)
        SLOW.moving = false
        for t = 61, 63 do g:text(t) end
        check(opened == 2, how .. "opened again standing still: " .. opened)
        -- not there: looked for each 30 frames
        os.remove(path)
        opened, g = 0, open(30)
        for t = 1, 60 do g:text(t) end
        check(opened == 2, how .. "looked for twice in 60 frames: " .. opened)
        io.open = real
    end
end
print("ok")
