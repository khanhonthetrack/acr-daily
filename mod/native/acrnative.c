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
 * Every address is a plain Lua integer (UE4SS: object:GetAddress()). */
#include <windows.h>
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
