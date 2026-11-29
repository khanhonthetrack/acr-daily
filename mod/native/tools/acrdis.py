"""Disassemble acr.exe at RVAs (from the file), naming calls to known natives and strings.
    python dis.py <rva> [n_insns]"""
import sys, struct, pefile, capstone, functools

EXE = __import__('os').environ.get('ACR_EXE', r'D:\SteamLibrary\steamapps\common\Assetto Corsa Rally\acr\Binaries\Win64\acr.exe')


@functools.lru_cache(None)
def pe():
    p = pefile.PE(EXE, fast_load=True)
    return p, p.get_memory_mapped_image(), p.OPTIONAL_HEADER.ImageBase


def string_at(img, r):
    if not (0 < r < len(img) - 2):
        return None
    for enc, step in (('utf-16-le', 2), ('latin-1', 1)):
        end = r
        while end < r + 400 and img[end:end + step] != b'\0' * step:
            end += step
        s = img[r:end]
        try:
            t = s.decode(enc)
        except Exception:
            continue
        if len(t) >= 4 and all(32 <= ord(c) < 127 for c in t):
            return t
    return None


def dis(rva, n=80, quiet=False):
    p, img, base = pe()
    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
    md.detail = False
    code = bytes(img[rva:rva + n * 15])
    out = []
    for i, ins in enumerate(md.disasm(code, base + rva)):
        if i >= n:
            break
        note = ''
        if 'rip' in ins.op_str and '[' in ins.op_str:
            try:
                disp = int(ins.op_str.split('rip')[1].split(']')[0].replace(' ', ''), 16)
                tgt = ins.address + ins.size + disp - base
                s = string_at(img, tgt)
                note = '  ; rva %x' % tgt + (' "%s"' % s if s else '')
            except Exception:
                pass
        if ins.mnemonic in ('call', 'jmp') and ins.op_str.startswith('0x'):
            note = '  ; -> rva %x' % (int(ins.op_str, 16) - base)
        out.append('%9x  %-6s %s%s' % (ins.address - base, ins.mnemonic, ins.op_str, note))
        if ins.mnemonic in ('ret', 'int3') and i > 2:
            break
    if not quiet:
        print('\n'.join(out))
    return out


if __name__ == '__main__':
    dis(int(sys.argv[1], 16), int(sys.argv[2]) if len(sys.argv) > 2 else 80)
