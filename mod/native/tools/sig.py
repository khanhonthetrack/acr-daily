"""Byte signatures for functions in acr.exe: the first n bytes with rel32 call/jmp/rip displacements wildcarded, grown
until unique in the executable sections. python sig.py <rva hex>..."""
import sys, re, pefile, capstone

EXE = __import__('os').environ.get('ACR_EXE', r'D:\SteamLibrary\steamapps\common\Assetto Corsa Rally\acr\Binaries\Win64\acr.exe')
pe = pefile.PE(EXE, fast_load=True)
img = bytes(pe.get_memory_mapped_image())
base = pe.OPTIONAL_HEADER.ImageBase
texts = [(s.VirtualAddress, s.VirtualAddress + s.Misc_VirtualSize) for s in pe.sections if s.Characteristics & 0x20000000]
md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
md.detail = True


def masked(rva, n):
    out = []
    for ins in md.disasm(img[rva:rva + n + 16], base + rva):
        b = list(ins.bytes)
        mask = [False] * len(b)
        # rip-relative memory operand or rel32 branch: its displacement wildcarded
        if ins.mnemonic in ('call', 'jmp') and len(b) == 5 and b[0] in (0xE8, 0xE9):
            for k in range(1, 5): mask[k] = True
        elif 'rip' in ins.op_str:
            d = ins.disp_offset
            if d:
                for k in range(d, d + 4): mask[k] = True
        elif ins.mnemonic.startswith('j') and len(b) == 6 and b[0] == 0x0F:
            for k in range(2, 6): mask[k] = True
        out += [None if m else x for x, m in zip(b, mask)]
        if len(out) >= n:
            break
    return out[:n]


def count(pat):
    rx = re.compile(b''.join(b'.' if x is None else re.escape(bytes([x])) for x in pat), re.S)
    hits = []
    for a, z in texts:
        for m in rx.finditer(img, a, z):
            hits.append(m.start())
            if len(hits) > 3:
                return hits
    return hits


for a in sys.argv[1:]:
    rva = int(a, 16)
    for n in range(16, 97, 4):
        pat = masked(rva, n)
        hits = count(pat)
        if len(hits) == 1 and hits[0] == rva:
            print('%x %s' % (rva, ' '.join('??' if x is None else '%02X' % x for x in pat)))
            break
    else:
        print('%x NOT UNIQUE' % rva)
