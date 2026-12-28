/* acrnative.dll: a few native helpers for the ACR DAILY mod's Lua (UE4SS 3, Lua 5.4.7), loaded with
 *     local f = package.loadlib(dir .. "acrnative.dll", "acr_native")
 * One function, f(op, ...), that only reads its arguments from the Lua stack and pushes integers back: it never
 * allocates a Lua object or raises a Lua error (this DLL has its own copy of Lua's code, the same version as UE4SS's,
 * and touches nothing but the stack of UE4SS's state).
 *
 *   f("base")                        -> acr.exe's address in memory
 *   f("find", "48 8B ?? 89 ...")     -> the first address in acr.exe's code with those bytes (?? any), or 0
 *   f("read", addr, size)            -> the integer at addr (size 1, 2, 4 or 8), or nil when addr isn't readable
 *   f("write", addr, value, size)    -> true, or nil when addr isn't writable
 *   f("call", fn, a1, a2, a3, a4)    -> fn(a1, a2, a3, a4)'s rax (x64: rcx, rdx, r8, r9), on the calling thread
 *   f("alloc", size) / f("free", p)  -> zeroed memory of our own (out structs for a call), and back
 *   f("same", a, b, n)               -> true when the n bytes at a and b are the same
 *   f("key", vk)                     -> 1 while that key (a Windows virtual key) is held, the game in front; else 0
 *   f("file", path, every)           -> a number for that file: from now on a thread of its own reads it every `every`
 *                                       ms (the same number when asked again); nil: no thread
 *   f("take", file)                  -> the newest copy read: its bytes, its number (another one: other words); nil: none
 *   f("text", file, at)              -> 128 bytes of the copy taken last, from `at` on, as 16 integers (little endian,
 *                                       0 past its end); nil past its end
 *   f("held", file)                  -> the longest one read of it took since last asked (ms): what the game didn't wait
 * Every address is a plain Lua integer (UE4SS: object:GetAddress()). */
#include <windows.h>
#include <mmsystem.h>
#include <string.h>
#include "lua.h"


typedef unsigned long long u64;
typedef u64 (*fn4)(u64, u64, u64, u64);

static u64 i_arg(lua_State *L, int i) {
    int ok = 0;
    lua_Integer v = lua_tointegerx(L, i, &ok);
    return ok ? (u64)v : 0;
}

/* the memory at [p, p+n) is committed and has the access asked for */
static int can(u64 p, size_t n, int write) {
    MEMORY_BASIC_INFORMATION mi;
    u64 end = p + n;
    if (!p || end < p) return 0;
    while (p < end) {
        if (!VirtualQuery((void *)p, &mi, sizeof mi) || mi.State != MEM_COMMIT) return 0;
        DWORD pr = mi.Protect & 0xff;
        if (mi.Protect & (PAGE_GUARD | PAGE_NOACCESS)) return 0;
        if (write ? !(pr & (PAGE_READWRITE | PAGE_WRITECOPY | PAGE_EXECUTE_READWRITE | PAGE_EXECUTE_WRITECOPY))
                  : !(pr & (PAGE_READONLY | PAGE_READWRITE | PAGE_WRITECOPY | PAGE_EXECUTE_READ |
                            PAGE_EXECUTE_READWRITE | PAGE_EXECUTE_WRITECOPY))) return 0;
        p = (u64)mi.BaseAddress + mi.RegionSize;
    }
    return 1;
}

static int hexval(char c) {
    if (c >= '0' && c <= '9') return c - '0';
    if (c >= 'a' && c <= 'f') return c - 'a' + 10;
    if (c >= 'A' && c <= 'F') return c - 'A' + 10;
    return -1;
}

static u64 find(const char *pat) {
    unsigned char want[256], any[256];
    int n = 0;
    for (const char *s = pat; *s && n < 256;) {
        if (*s == ' ') { s++; continue; }
        if (s[0] == '?') { any[n] = 1; want[n++] = 0; s += (s[1] == '?') ? 2 : 1; continue; }
        int h = hexval(s[0]), l = hexval(s[1]);
        if (h < 0 || l < 0) return 0;
        any[n] = 0; want[n++] = (unsigned char)(h * 16 + l); s += 2;
    }
    if (!n) return 0;
    unsigned char *base = (unsigned char *)GetModuleHandleW(NULL);
    IMAGE_NT_HEADERS *nt = (IMAGE_NT_HEADERS *)(base + ((IMAGE_DOS_HEADER *)base)->e_lfanew);
    IMAGE_SECTION_HEADER *sec = IMAGE_FIRST_SECTION(nt);
    for (int i = 0; i < nt->FileHeader.NumberOfSections; i++, sec++) {
        if (!(sec->Characteristics & IMAGE_SCN_MEM_EXECUTE)) continue;
        unsigned char *a = base + sec->VirtualAddress, *z = a + sec->Misc.VirtualSize - n;
        for (; a <= z; a++) {
            int k = 0;
            while (k < n && (any[k] || a[k] == want[k])) k++;
            if (k == n) return (u64)a;
        }
    }
    return 0;
}

/* ---- a data watch (testing): a hardware breakpoint on the game thread; each hit's call stack (acr.exe addresses,
 * unwound from the exception's context) kept for Lua to read. */
#define HITS 48
#define FRAMES 20
static volatile LONG g_hits;
static u64 g_stack[HITS][FRAMES];
static u64 g_watch;
static PVOID g_veh;

static LONG CALLBACK on_exception(EXCEPTION_POINTERS *e) {
    if (e->ExceptionRecord->ExceptionCode != EXCEPTION_SINGLE_STEP || !(e->ContextRecord->Dr6 & 0xf))
        return EXCEPTION_CONTINUE_SEARCH;
    e->ContextRecord->Dr6 = 0;
    LONG i = g_hits;
    if (i < HITS) {
        CONTEXT c = *e->ContextRecord;
        for (int f = 0; f < FRAMES; f++) {
            g_stack[i][f] = c.Rip;
            DWORD64 img = 0;
            PRUNTIME_FUNCTION rf = RtlLookupFunctionEntry(c.Rip, &img, NULL);
            if (!rf) {                                   /* a leaf: the return address is on top of the stack */
                if (!can(c.Rsp, 8, 0)) break;
                c.Rip = *(DWORD64 *)c.Rsp; c.Rsp += 8;
            } else {
                PVOID hd; DWORD64 fr;
                RtlVirtualUnwind(UNW_FLAG_NHANDLER, img, c.Rip, rf, &c, &hd, &fr, NULL);
            }
            if (!c.Rip) break;
        }
        int dup = 0;                                     /* the same 4 frames as a hit kept: one slot for each reader */
        for (LONG k = 0; k < i && !dup; k++)
            dup = !memcmp(g_stack[k], g_stack[i], 4 * sizeof(u64));
        if (!dup) g_hits = i + 1;
    }
    return EXCEPTION_CONTINUE_EXECUTION;
}

struct watch_job { DWORD tid; u64 addr; int len, rw; int ok; };

static DWORD WINAPI watch_thread(LPVOID p) {
    struct watch_job *j = (struct watch_job *)p;
    HANDLE t = OpenThread(THREAD_GET_CONTEXT | THREAD_SET_CONTEXT | THREAD_SUSPEND_RESUME, FALSE, j->tid);
    if (!t) return 0;
    if (SuspendThread(t) != (DWORD)-1) {
        CONTEXT c; memset(&c, 0, sizeof c);
        c.ContextFlags = CONTEXT_DEBUG_REGISTERS;
        if (GetThreadContext(t, &c)) {
            if (j->addr) {
                int lenbits = j->len == 8 ? 2 : j->len == 4 ? 3 : j->len == 2 ? 1 : 0;
                c.Dr0 = j->addr;
                c.Dr7 = (c.Dr7 & ~0xf0003ULL) | 1ULL | ((u64)(j->rw ? 3 : 1) << 16) | ((u64)lenbits << 18);
            } else {
                c.Dr0 = 0; c.Dr7 &= ~0xf0003ULL;
            }
            c.Dr6 = 0;
            j->ok = SetThreadContext(t, &c) ? 1 : 0;
        }
        ResumeThread(t);
    }
    CloseHandle(t);
    return 0;
}

static int set_watch(u64 addr, int len, int rw) {
    if (!g_veh) g_veh = AddVectoredExceptionHandler(1, on_exception);
    struct watch_job j = { GetCurrentThreadId(), addr, len, rw, 0 };
    HANDLE h = CreateThread(NULL, 0, watch_thread, &j, 0, NULL);
    if (!h) return 0;
    WaitForSingleObject(h, 5000);
    CloseHandle(h);
    if (j.ok) { g_watch = addr; if (addr) g_hits = 0; }
    return j.ok;
}

/* ---- the app's files, read beside the game (issue #201: a read on the game's thread that Windows held up for 3 s held
 * the game up for 3 s). Each file has a thread of its own, so one held up doesn't hold the others. Three copies go
 * round: the thread fills one, the game reads another, the third lies ready; each side only ever swaps its own with
 * that one (an exchange of one number: no lock, the game never waits). A copy with the same bytes as the last isn't
 * handed over at all. */
#define FILES 8
#define FRESH 4                                         /* `ready` hasn't been taken yet */
#define FILE_MAX (16u << 20)
#define AGAIN_MS 500                                    /* not there (or gone): looked for this often */
#define REOPEN_MS 10000                                 /* the same bytes for this long: opened again (made anew by an old app) */

struct copy { char *p; DWORD cap, n; LONG number; };
struct kept {
    char path[1024];
    DWORD every;
    struct copy c[3];
    volatile LONG ready;                                /* the copy neither side has, | FRESH */
    int mine;                                           /* the game's */
    volatile LONG held;                                 /* ms */
};
static struct kept g_files[FILES];
static int g_files_n;

/* read shared with everything (the app keeps it open and writes it; it can be replaced or deleted meanwhile) */
static HANDLE open_shared(const char *path) {
    const DWORD share = FILE_SHARE_READ | FILE_SHARE_WRITE | FILE_SHARE_DELETE;
    HANDLE h = CreateFileA(path, GENERIC_READ, share, NULL, OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL, NULL);
    WCHAR w[1024];
    if (h == INVALID_HANDLE_VALUE && MultiByteToWideChar(CP_UTF8, MB_ERR_INVALID_CHARS, path, -1, w, 1024))
        h = CreateFileW(w, GENERIC_READ, share, NULL, OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL, NULL);
    return h;
}

static int read_whole(HANDLE h, struct copy *c) {
    c->n = 0;
    for (;;) {
        if (c->n == c->cap) {
            DWORD cap = c->cap ? c->cap * 2 : 1u << 16;
            char *p = cap > FILE_MAX ? NULL : c->p ? HeapReAlloc(GetProcessHeap(), 0, c->p, cap)
                                                  : HeapAlloc(GetProcessHeap(), 0, cap);
            if (!p) return 0;
            c->p = p; c->cap = cap;
        }
        OVERLAPPED at; memset(&at, 0, sizeof at);       /* (the place to read from: the handle isn't asynchronous) */
        at.Offset = c->n;
        DWORD got = 0;
        if (!ReadFile(h, c->p + c->n, c->cap - c->n, &got, &at)) return GetLastError() == ERROR_HANDLE_EOF;
        if (!got) return 1;
        c->n += got;
    }
}

static DWORD WINAPI read_thread(LPVOID arg) {
    struct kept *k = (struct kept *)arg;
    HANDLE h = INVALID_HANDLE_VALUE;
    LARGE_INTEGER hz, a, b;
    int w = 2, last = -1;                               /* the copy being filled; the one handed over last (read only) */
    LONG number = 0;
    ULONGLONG since = GetTickCount64();
    QueryPerformanceFrequency(&hz);
    for (;;) {
        QueryPerformanceCounter(&a);
        if (h == INVALID_HANDLE_VALUE) h = open_shared(k->path);
        if (h != INVALID_HANDLE_VALUE && !read_whole(h, &k->c[w])) { CloseHandle(h); h = INVALID_HANDLE_VALUE; }
        QueryPerformanceCounter(&b);
        LONG ms = (LONG)((b.QuadPart - a.QuadPart) * 1000 / hz.QuadPart);
        if (ms > k->held) InterlockedExchange(&k->held, ms);
        if (h == INVALID_HANDLE_VALUE) { Sleep(AGAIN_MS); continue; }
        if (last < 0 || k->c[w].n != k->c[last].n || memcmp(k->c[w].p, k->c[last].p, k->c[w].n)) {
            k->c[w].number = ++number;
            last = w;
            w = InterlockedExchange(&k->ready, w | FRESH) & 3;
            since = GetTickCount64();
        } else if (GetTickCount64() - since >= REOPEN_MS) {
            CloseHandle(h); h = INVALID_HANDLE_VALUE;
            since = GetTickCount64();
            continue;
        }
        Sleep(k->every);
    }
}

/* -> its number (1..FILES), or 0 */
static int keep_file(const char *path, size_t len, u64 every) {
    static int pinned;
    if (!len || len >= sizeof g_files[0].path) return 0;
    for (int i = 0; i < g_files_n; i++)
        if (!strcmp(g_files[i].path, path)) return i + 1;   /* (the scripts loaded again) */
    if (g_files_n == FILES) return 0;
    if (!pinned) {
        /* this DLL stays loaded until the game ends: Lua lets go of it as its state closes, the threads still in it */
        HMODULE m;
        if (!GetModuleHandleExW(GET_MODULE_HANDLE_EX_FLAG_PIN | GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS,
                                (LPCWSTR)(void *)read_thread, &m)) return 0;
        timeBeginPeriod(1);                             /* (Sleep to the ms, not to 15.6) */
        pinned = 1;
    }
    struct kept *k = &g_files[g_files_n];
    memcpy(k->path, path, len + 1);
    k->every = every < 1 ? 1 : every > 1000 ? 1000 : (DWORD)every;
    k->mine = 0; k->ready = 1;
    HANDLE t = CreateThread(NULL, 0, read_thread, k, 0, NULL);
    if (!t) return 0;
    CloseHandle(t);
    return ++g_files_n;
}

static struct kept *file_arg(lua_State *L) {
    u64 i = i_arg(L, 2);
    return i >= 1 && i <= (u64)g_files_n ? &g_files[i - 1] : NULL;
}

__declspec(dllexport) int acr_native(lua_State *L) {
    size_t len = 0;
    const char *op = lua_type(L, 1) == LUA_TSTRING ? lua_tolstring(L, 1, &len) : "";
    if (!strcmp(op, "base")) {
        lua_pushinteger(L, (lua_Integer)(u64)GetModuleHandleW(NULL));
        return 1;
    }
    if (!strcmp(op, "find")) {
        const char *pat = lua_type(L, 2) == LUA_TSTRING ? lua_tolstring(L, 2, &len) : "";
        lua_pushinteger(L, (lua_Integer)find(pat));
        return 1;
    }
    if (!strcmp(op, "read")) {
        u64 a = i_arg(L, 2), n = i_arg(L, 3), v = 0;
        if (n != 1 && n != 2 && n != 4 && n != 8) n = 8;
        if (!can(a, n, 0)) { lua_pushnil(L); return 1; }
        memcpy(&v, (void *)a, n);
        lua_pushinteger(L, (lua_Integer)v);
        return 1;
    }
    if (!strcmp(op, "write")) {
        u64 a = i_arg(L, 2), v = i_arg(L, 3), n = i_arg(L, 4);
        if (n != 1 && n != 2 && n != 4 && n != 8) n = 8;
        if (!can(a, n, 1)) { lua_pushnil(L); return 1; }
        memcpy((void *)a, &v, n);
        lua_pushboolean(L, 1);
        return 1;
    }
    if (!strcmp(op, "same")) {
        u64 a = i_arg(L, 2), b = i_arg(L, 3), n = i_arg(L, 4);
        if (!n || n > (1u << 24) || !can(a, n, 0) || !can(b, n, 0)) { lua_pushnil(L); return 1; }
        lua_pushboolean(L, memcmp((void *)a, (void *)b, n) == 0);
        return 1;
    }
    if (!strcmp(op, "key")) {
        int vk = (int)i_arg(L, 2);
        DWORD pid = 0;
        GetWindowThreadProcessId(GetForegroundWindow(), &pid);
        /* (left and right swapped in Windows: the game gets them swapped, GetAsyncKeyState doesn't) */
        if ((vk == VK_LBUTTON || vk == VK_RBUTTON) && GetSystemMetrics(SM_SWAPBUTTON)) vk ^= VK_LBUTTON | VK_RBUTTON;
        lua_pushinteger(L, pid == GetCurrentProcessId() && (GetAsyncKeyState(vk) & 0x8000) ? 1 : 0);
        return 1;
    }
    if (!strcmp(op, "file")) {
        const char *path = lua_type(L, 2) == LUA_TSTRING ? lua_tolstring(L, 2, &len) : NULL;
        int i = path ? keep_file(path, len, i_arg(L, 3)) : 0;
        if (!i) { lua_pushnil(L); return 1; }
        lua_pushinteger(L, i);
        return 1;
    }
    if (!strcmp(op, "take")) {
        struct kept *k = file_arg(L);
        if (k && (k->ready & FRESH)) k->mine = InterlockedExchange(&k->ready, k->mine) & 3;
        if (!k || !k->c[k->mine].number) { lua_pushnil(L); return 1; }
        lua_pushinteger(L, k->c[k->mine].n);
        lua_pushinteger(L, k->c[k->mine].number);
        return 2;
    }
    if (!strcmp(op, "text")) {
        struct kept *k = file_arg(L);
        u64 at = i_arg(L, 3), v[16] = {0};
        if (!k || !k->c[k->mine].number || at >= k->c[k->mine].n) { lua_pushnil(L); return 1; }
        u64 n = k->c[k->mine].n - at;
        memcpy(v, k->c[k->mine].p + at, n < sizeof v ? n : sizeof v);
        for (int i = 0; i < 16; i++) lua_pushinteger(L, (lua_Integer)v[i]);   /* (Lua keeps 20 free for a C function) */
        return 16;
    }
    if (!strcmp(op, "held")) {
        struct kept *k = file_arg(L);
        lua_pushinteger(L, k ? InterlockedExchange(&k->held, 0) : 0);
        return 1;
    }
    if (!strcmp(op, "call")) {
        u64 f = i_arg(L, 2);
        if (!can(f, 16, 0)) { lua_pushnil(L); return 1; }
        u64 r = ((fn4)f)(i_arg(L, 3), i_arg(L, 4), i_arg(L, 5), i_arg(L, 6));
        lua_pushinteger(L, (lua_Integer)r);
        return 1;
    }
    if (!strcmp(op, "alloc")) {
        u64 n = i_arg(L, 2);
        void *p = (n && n <= (1u << 26)) ? VirtualAlloc(NULL, n, MEM_COMMIT | MEM_RESERVE, PAGE_READWRITE) : NULL;
        if (!p) { lua_pushnil(L); return 1; }
        lua_pushinteger(L, (lua_Integer)(u64)p);
        return 1;
    }
    if (!strcmp(op, "free")) {
        u64 p = i_arg(L, 2);
        lua_pushboolean(L, p && VirtualFree((void *)p, 0, MEM_RELEASE));
        return 1;
    }
    if (!strcmp(op, "watch")) {                     /* f("watch", addr, len, rw) / f("watch", 0): off */
        lua_pushboolean(L, set_watch(i_arg(L, 2), (int)i_arg(L, 3), (int)i_arg(L, 4)));
        return 1;
    }
    if (!strcmp(op, "hits")) { lua_pushinteger(L, g_hits); return 1; }
    if (!strcmp(op, "hit")) {                       /* f("hit", i, frame) (0-based) -> address or 0 */
        u64 i = i_arg(L, 2), f = i_arg(L, 3);
        lua_pushinteger(L, (i < HITS && f < FRAMES) ? (lua_Integer)g_stack[i][f] : 0);
        return 1;
    }
    lua_pushnil(L);
    return 1;
}

BOOL WINAPI DllMain(HINSTANCE h, DWORD why, LPVOID r) { (void)h; (void)why; (void)r; return TRUE; }
