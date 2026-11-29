"""The function (.pdata start-end) holding each RVA, and the native UFunction name when it is one.
python funcof.py <rva hex>..."""
import sys, bisect, json, os, pefile

EXE = __import__('os').environ.get('ACR_EXE', r'D:\SteamLibrary\steamapps\common\Assetto Corsa Rally\acr\Binaries\Win64\acr.exe')
pe = pefile.PE(EXE, fast_load=True)
pe.parse_data_directories(directories=[pefile.DIRECTORY_ENTRY['IMAGE_DIRECTORY_ENTRY_EXCEPTION']])
funcs = sorted((e.struct.BeginAddress, e.struct.EndAddress) for e in pe.DIRECTORY_ENTRY_EXCEPTION)
starts = [f[0] for f in funcs]
names = {}
p = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'natives.json')
if os.path.exists(p):
    names = {int(k): v for k, v in json.load(open(p))['names'].items()}
for a in sys.argv[1:]:
    r = int(a, 16)
    i = bisect.bisect_right(starts, r) - 1
    f = funcs[i] if i >= 0 and funcs[i][0] <= r < funcs[i][1] else None
    print('%x -> %s %s' % (r, ('%x-%x' % f) if f else '?', names.get(f[0], '') if f else ''))
