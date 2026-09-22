"""Read-only offline ArcherUpdate lookup/disassembly from the installed native DLL."""
from pathlib import Path
import struct,re,json,hashlib
from capstone import Cs,CS_ARCH_X86,CS_MODE_64

ROOT=Path(__file__).resolve().parent
binary=Path(r'C:/Program Files (x86)/Steam/steamapps/common/Stronghold Crusader Definitive Edition/Stronghold Crusader Definitive Edition_Data/Plugins/x86_64/CrusaderDE.dll')
data=binary.read_bytes()
pe=struct.unpack_from('<I',data,0x3c)[0]
count=struct.unpack_from('<H',data,pe+6)[0]
optional_size=struct.unpack_from('<H',data,pe+20)[0]
optional=pe+24
base=struct.unpack_from('<Q',data,optional+24)[0]
sections=[]
for index in range(count):
    p=optional+optional_size+40*index
    name=data[p:p+8].rstrip(b'\0').decode()
    size,rva,raw_size,raw=struct.unpack_from('<IIII',data,p+8)
    sections.append((name,rva,size,raw,raw_size))
def offset(rva):
    for _,v,size,raw,raw_size in sections:
        if v<=rva<v+max(size,raw_size):return raw+rva-v
    raise ValueError(hex(rva))
def read(rva,length):return data[offset(rva):offset(rva)+length]
pdata=next(s for s in sections if s[0]=='.pdata')
functions=[struct.unpack_from('<III',data,p) for p in range(pdata[3],pdata[3]+pdata[4]-11,12)]
text=next(s for s in sections if s[0]=='.text')
code=data[text[3]:text[3]+text[4]]
hits=list(re.finditer(b'\x41\xff\x94\xc6....\x8b\x15',code,re.DOTALL))
assert len(hits)==1,len(hits)
vtable=struct.unpack_from('<I',code,hits[0].start()+4)[0]
archer=struct.unpack('<Q',read(vtable+22*8,8))[0]-base
decoder=Cs(CS_ARCH_X86,CS_MODE_64)
decoder.detail=True

def disasm_function(rva):
    entry=next(f for f in functions if f[0]<=rva<f[1])
    begin,end,_=entry
    return entry,list(decoder.disasm(read(begin,end-begin),begin))

if __name__=='__main__':
    entry,instructions=disasm_function(archer)
    out=ROOT/'output/native-archer'
    out.mkdir(exist_ok=True)
    lines=[f'vtable RVA {vtable:x}; ArcherUpdate RVA {archer:x}; .pdata entry {entry}']
    lines += [f'{i.address:08x}: {i.mnemonic:8} {i.op_str}' for i in instructions]
    (out/'archer-update.txt').write_text('\n'.join(lines))
    tables={}
    for label,rva in [('draw',0x32d298),('normalAim',0x32d478),('release',0x32d860),('idleA',0x32d890),('idleB',0x32d8d0)]:
        values=[]
        for value in struct.unpack('<128b',read(rva,128)):
            if value==0:break
            values.append(value)
        tables[label]={'rva':hex(rva),'phases':values,'uniquePhases':sorted(set(values))}
    (out/'animation-table-evidence.json').write_text(json.dumps({
        'binary':str(binary),'sha256':hashlib.sha256(data).hexdigest(),'vtableRva':hex(vtable),
        'archerUpdateRva':hex(archer),'tables':tables},indent=2))
    print(lines[0]);print('instructions',len(instructions));print(out/'archer-update.txt')
