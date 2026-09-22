"""Read-only native recruitment/animation investigation against the installed game DLL."""
from pathlib import Path
import struct
from capstone import Cs, CS_ARCH_X86, CS_MODE_64

binary = Path(r"C:\Program Files (x86)\Steam\steamapps\common\Stronghold Crusader Definitive Edition\Stronghold Crusader Definitive Edition_Data\Plugins\x86_64\CrusaderDE.dll")
data = binary.read_bytes()
pe = struct.unpack_from('<I', data, 0x3c)[0]
count, optional_size = struct.unpack_from('<H', data, pe + 6)[0], struct.unpack_from('<H', data, pe + 20)[0]
optional = pe + 24
base = struct.unpack_from('<Q', data, optional + 24)[0]
sections = []
for n in range(count):
    off = optional + optional_size + 40*n
    name = data[off:off+8].rstrip(b'\0').decode()
    size, rva, raw_size, raw_offset = struct.unpack_from('<IIII', data, off+8)
    sections.append((name,rva,size,raw_offset,raw_size))

def offset(rva):
    for _,v,size,raw,raw_size in sections:
        if v <= rva < v+max(size,raw_size): return raw+rva-v
    raise ValueError(hex(rva))

pdata = next(s for s in sections if s[0] == '.pdata')
functions = [struct.unpack_from('<III',data, p) for p in range(pdata[3], pdata[3]+pdata[4]-11,12)]
text = next(s for s in sections if s[0] == '.text')
code = data[text[3]:text[3]+text[4]]
patterns = {
    'eu-transition': '48 63 C7 48 69 C8 ? ? ? ? 48 03 D9',
    'mercenary-transition': '48 63 C5 48 8D 15 ? ? ? ? 48 69 F0',
}
decoder = Cs(CS_ARCH_X86, CS_MODE_64)
decoder.detail=True
report=[]
for label,pattern in patterns.items():
    parts=[int(p,16) if p!='?' else None for p in pattern.split()]
    hits=[text[1]+i for i in range(len(code)-len(parts)) if all(p is None or code[i+j]==p for j,p in enumerate(parts))]
    report.append(f'{label}: {[hex(h) for h in hits]}')
    for hit in hits:
        fn = next((f for f in functions if f[0] <= hit < f[1]), None)
        if not fn: continue
        begin,end,_=fn
        report.append(f'function RVA {begin:x}..{end:x}; hook {hit:x}; imagebase {base:x}')
        for instruction in decoder.disasm(data[offset(begin):offset(end)],begin):
            report.append(f'{instruction.address:08x}: {instruction.mnemonic:8} {instruction.op_str}')
dest=Path(__file__).with_name('native-recruitment.txt')
dest.write_text('\n'.join(report),encoding='utf8')
print(dest)
print('\n'.join(line for line in report if 'transition:' in line or 'function RVA' in line))
