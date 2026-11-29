"""Read acr.exe's memory from outside (ReadProcessMemory): vtables of objects by address.
    python mem.py vt <addr> [<addr>...]      each object's vtable (first 120 slots) as acr.exe RVAs, side by side
    python mem.py q <addr> <n>               n qwords at addr"""
import ctypes, ctypes.wintypes as W, subprocess, sys, struct

k32 = ctypes.WinDLL('kernel32', use_last_error=True)
k32.OpenProcess.restype = W.HANDLE
k32.ReadProcessMemory.argtypes = [W.HANDLE, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t, ctypes.POINTER(ctypes.c_size_t)]


def proc():
    out = subprocess.run(['powershell', '-NoProfile', '-Command',
                          '$p=Get-Process acr | Where-Object {$_.MainWindowHandle -ne 0} | Select-Object -First 1; "$($p.Id) $($p.MainModule.BaseAddress.ToInt64())"'],
                         capture_output=True, text=True).stdout.split()
    pid, base = int(out[0]), int(out[1])
    h = k32.OpenProcess(0x0010 | 0x0400, False, pid)
    return h, base


H, BASE = proc()


def read(addr, n):
    buf = ctypes.create_string_buffer(n)
    got = ctypes.c_size_t()
    if not k32.ReadProcessMemory(H, ctypes.c_void_p(addr), buf, n, ctypes.byref(got)):
        raise OSError('read %x: %d' % (addr, ctypes.get_last_error()))
    return buf.raw[:got.value]


def q(addr):
    return struct.unpack('<Q', read(addr, 8))[0]


def rva(p):
    return p - BASE if BASE <= p < BASE + 0x20000000 else None


if __name__ == '__main__':
    if sys.argv[1] == 'vt':
        objs = [int(a, 16) for a in sys.argv[2:]]
        vts = [q(o) for o in objs]
        print('base %x' % BASE, 'vtables', ['%x' % (rva(v) or v) for v in vts])
        n = int(__import__('os').environ.get('VTN','120'))
        tabs = [struct.unpack('<%dQ' % n, read(v, 8 * n)) for v in vts]
        for i in range(n):
            row = [rva(t[i]) for t in tabs]
            if any(r is None for r in row):
                print('end at', i); break
            mark = '' if len(set(row)) == 1 else '  <-- differs'
            print('%3d ' % i + ' '.join('%9x' % r for r in row) + mark)
    elif sys.argv[1] == 'q':
        a, n = int(sys.argv[2], 16), int(sys.argv[3])
        for i in range(n):
            v = q(a + 8 * i)
            print('%3x %16x %s' % (8 * i, v, ('rva %x' % rva(v)) if rva(v) else ''))

