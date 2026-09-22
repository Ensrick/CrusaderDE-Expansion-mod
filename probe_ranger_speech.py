"""Read-only native speech table and caller inspection."""
from pathlib import Path
import struct,re,json
import inspect_native_archer as n
from capstone.x86 import X86_OP_MEM,X86_REG_RIP,X86_OP_IMM
out=n.ROOT/'output/audio-routing';out.mkdir(exist_ok=True)
targets={0x20b6b0,0x20c180}
for rva in list(targets):
    for hit in re.finditer(re.escape(struct.pack('<Q',n.base+rva)),n.data):
        for _,start,size,raw,rawsize in n.sections:
            if raw<=hit.start()<raw+rawsize:targets.add(start+hit.start()-raw)
print('TARGETS',[hex(x) for x in targets])
matches=[]
for begin,end,_ in n.functions:
    if begin<n.text[1] or end>n.text[1]+n.text[4]:continue
    instructions=list(n.decoder.disasm(n.read(begin,end-begin),begin))
    hits=[]
    for i in instructions:
        for op in i.operands:
            address=(i.address+i.size+op.mem.disp if op.mem.base==X86_REG_RIP else op.mem.disp) if op.type==X86_OP_MEM else (op.imm-n.base if op.type==X86_OP_IMM else -1)
            if address in targets or 0x2ab000<=address<=0x2aeb00:hits.append(i.address)
    if hits:
        matches.append(dict(begin=hex(begin),end=hex(end),hits=[hex(x) for x in hits]))
        (out/f'speech-{begin:x}.txt').write_text('\n'.join(f'{i.address:08x}: {i.mnemonic:8} {i.op_str}' for i in instructions))
(out/'xref.json').write_text(json.dumps(matches,indent=2))
print(json.dumps(matches))
