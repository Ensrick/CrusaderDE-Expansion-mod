"""Workspace-only structural inspection of Vision animation chunks."""
from pathlib import Path
import struct

ROOT = Path(__file__).resolve().parent

def chunks(data, start=0, end=None):
    end = len(data) if end is None else end
    pos = start
    while pos + 20 <= end:
        flag, tag, size = struct.unpack_from('<I4sI', data, pos)
        body = pos + 12
        close = body + size
        if close + 8 > end:
            raise ValueError((pos, tag, size, end))
        right_flag, right_tag = struct.unpack_from('<I4s', data, close)
        assert right_tag == tag, (pos, tag, right_tag)
        yield tag.decode('ascii'), body, close, flag, right_flag
        pos = close + 8
    if pos != end:
        print('TRAILER', pos, end, data[pos:end].hex())

if __name__ == '__main__':
    data = (ROOT/'source-assets/animations/characters/soldier_master_02.anim').read_bytes()
    for tag, start, end, *flags in chunks(data, 8):
        print(tag, start, end-start, flags)
        if tag == 'MINA':
            for tag, start, end, *flags in chunks(data, start+2, end):
                print('  ', tag, start, end-start, flags, data[start:min(end,start+100)].hex(' '))
