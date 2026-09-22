"""Read-only callers of the native troop-speech dispatcher."""
import inspect_native_archer as n
from pathlib import Path
from capstone.x86 import X86_OP_IMM
out=n.ROOT/'output/audio-routing'
for begin,end,_ in n.functions:
    if begin<n.text[1] or end>n.text[1]+n.text[4]:continue
    seq=list(n.decoder.disasm(n.read(begin,end-begin),begin))
    hits=[idx for idx,i in enumerate(seq) if i.mnemonic=='call' and i.operands[0].type==X86_OP_IMM and i.operands[0].imm==0x3bc0]
    if not hits:continue
    (out/f'caller-{begin:x}.txt').write_text('\n'.join(f'{i.address:08x}: {i.mnemonic:8} {i.op_str}' for i in seq))
    for hit in hits:
        print('FUNCTION',hex(begin),'CALL',hex(seq[hit].address))
        print('\n'.join(f'{i.address:08x}: {i.mnemonic:8} {i.op_str}' for i in seq[max(0,hit-16):hit+2]))
