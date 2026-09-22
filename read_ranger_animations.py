"""Decode the uncompressed Vision BANI/BPOS/BROT clips in the installed donor.

This reader was derived by inspecting the user's local VBIN files. It supports
the observed version 0 only and rejects mismatching lengths or unexpected data.
Output is for local conversion; no source game content is distributed.
"""
from pathlib import Path
import json
import math
import struct

ROOT = Path(__file__).resolve().parent


def chunks(data, start, end):
    pos = start
    while pos < end:
        if pos + 20 > end:
            raise ValueError(f'Truncated chunk at {pos}')
        left_flag, tag, size = struct.unpack_from('<I4sI', data, pos)
        body = pos + 12
        close = body + size
        if close + 8 > end:
            raise ValueError(f'Chunk {tag!r} exceeds parent at {pos}')
        right_flag, right_tag = struct.unpack_from('<I4s', data, close)
        if (right_tag, right_flag) != (tag, left_flag):
            raise ValueError(f'Chunk closing mismatch at {pos}')
        yield tag.decode('ascii'), body, close
        pos = close + 8


def skeleton(data, start, end):
    version, count = struct.unpack_from('<HH', data, start)
    if version != 0:
        raise ValueError(f'Unsupported skeleton version {version}')
    pos = start + 4
    bones = []
    for _ in range(count):
        length, = struct.unpack_from('<I', data, pos)
        pos += 4
        name = data[pos:pos+length].decode('ascii')
        pos += length
        parent, = struct.unpack_from('<h', data, pos)
        pos += 2
        inverse_t = list(struct.unpack_from('<3f', data, pos))
        inverse_q = list(struct.unpack_from('<4f', data, pos+12))
        local_t = list(struct.unpack_from('<3f', data, pos+28))
        local_q = list(struct.unpack_from('<4f', data, pos+40))
        pos += 56
        bones.append([name, parent, inverse_t, inverse_q, local_t, local_q])
    if data[pos:end] != b'\x00\x00' or len({b[0] for b in bones}) != len(bones):
        raise ValueError('Invalid skeleton record')
    return bones


def track(data, start, end, bones, width):
    count, = struct.unpack_from('<I', data, start)
    stride = 4 + bones * width * 4
    if end-start != 4 + count*stride:
        raise ValueError(f'Track size mismatch: {end-start}, {count}, {bones}, {width}')
    result = []
    for i in range(count):
        pos = start + 4 + i*stride
        time, = struct.unpack_from('<f', data, pos)
        values = [list(struct.unpack_from('<'+'f'*width, data, pos+4+j*width*4)) for j in range(bones)]
        if not all(math.isfinite(x) for row in values for x in row):
            raise ValueError('Nonfinite key value')
        if not math.isfinite(time) or (result and time <= result[-1]['time']):
            raise ValueError('Key times must be strictly increasing')
        if width == 4 and any(abs(sum(x*x for x in row)-1) > 0.001 for row in values):
            raise ValueError('Nonunit quaternion')
        result.append({'time': time, 'values': values})
    return result


def read_animation(path, prefix='soldier.ranger.'):
    data = path.read_bytes()
    if data[:8] != b'VBIN\x00\x00\x01\x00':
        raise ValueError('Unsupported VBIN header')
    if data[-4:] != b'\xff\xff\xff\xff':
        raise ValueError('Unsupported VBIN footer')
    outer = list(chunks(data, 8, len(data)-4))
    if len(outer) != 1 or outer[0][0] != 'MINA':
        raise ValueError('Expected a single ANIM chunk')
    _, start, end = outer[0]
    version, = struct.unpack_from('<H', data, start)
    if version != 0:
        raise ValueError('Unsupported ANIM version')
    records = list(chunks(data, start+2, end))
    bones = None
    clips = {}
    for tag, start, end in records:
        if tag == 'LEKS':
            bones = skeleton(data, start, end)
        elif tag == 'INAB':
            version, bone_count, length = struct.unpack_from('<IHI', data, start)
            name = data[start+10:start+10+length].decode('ascii')
            if not name.startswith(prefix):
                continue
            if version != 0 or bones is None or bone_count != len(bones):
                raise ValueError('Unsupported BANI version/bone count')
            clip = {'name': name}
            for channel, cstart, cend in chunks(data, start+10+length, end):
                if channel == 'SOPB':
                    clip['positions'] = track(data, cstart, cend, bone_count, 3)
                elif channel == 'TORB':
                    clip['rotations'] = track(data, cstart, cend, bone_count, 4)
                elif channel == 'XBSV':
                    clip['bounds'] = track(data, cstart, cend, 2, 3)
                else:
                    raise ValueError(f'Unknown BANI channel {channel}')
            if not {'positions', 'rotations', 'bounds'} <= clip.keys():
                raise ValueError(f'Missing track: {name}')
            for channel in ('positions', 'bounds'):
                if [k['time'] for k in clip[channel]] != [k['time'] for k in clip['rotations']]:
                    raise ValueError('Track times differ')
            clip['duration'] = clip['positions'][-1]['time']
            clips[name] = clip
    return {'source': path.name, 'bones': bones, 'clips': clips}


if __name__ == '__main__':
    result = read_animation(ROOT/'source-assets/animations/characters/soldier_master_02.anim')
    (ROOT/'output/ranger-animations.json').write_text(json.dumps(result), encoding='utf-8')
    print(json.dumps({'bones':len(result['bones']), 'clips':{
        name:{'keys':len(clip['positions']), 'seconds':clip['duration']} for name,clip in result['clips'].items()
    }}, indent=2))
