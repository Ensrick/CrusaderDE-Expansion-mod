"""Read-only xrefs to the European recruit AI state and MapAction gates."""
from pathlib import Path
from capstone.x86 import X86_OP_IMM

exec(Path(__file__).with_name('probe_native_recruitment.py').read_text().split('report=[]')[0])
instructions = []
for begin,end,_ in functions:
    if begin < text[1] or end > text[1]+text[4]: continue
    segment=data[offset(begin):offset(end)]
    if b'\x6d' not in segment: continue
    instructions.extend(decoder.disasm(segment,begin))
report=[]
for index, ins in enumerate(instructions):
    if ins.mnemonic not in ('cmp','mov') or not any(op.type == X86_OP_IMM and op.imm == 109 for op in ins.operands):
        continue
    fn=next((f for f in functions if f[0] <= ins.address < f[1]),None)
    report.append(f'\nFSM109: {ins.address:x} function={fn}')
    for i in instructions[max(0,index-6):index+8]:
        report.append(f'{i.address:08x}: {i.mnemonic:8} {i.op_str}')
dest=Path(__file__).with_name('native-route-xrefs.txt')
dest.write_text('\n'.join(report),encoding='utf8')
print(dest)
print('\n'.join(r for r in report if 'FSM109' in r))
