"""Read-only FBX mesh bounds audit for the author's Men-at-Arms sword source.

This deliberately decodes only FBX binary v7.4 node headers and numeric vertex
arrays. Blender remains the authoritative importer for UVs, materials and poses.
"""

from __future__ import annotations

import json
import struct
import zlib
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
FBX = ROOT / "output/shc2-men-at-arms/sword-source-v1/source/arming sword 241012.fbx"


def read_prop(payload: bytes, at: int):
    kind = chr(payload[at])
    at += 1
    scalar = {"Y": "h", "C": "?", "I": "i", "F": "f", "D": "d", "L": "q"}
    arrays = {"f": "f", "d": "d", "l": "q", "i": "i", "b": "b"}
    if kind in scalar:
        fmt = "<" + scalar[kind]
        size = struct.calcsize(fmt)
        return struct.unpack_from(fmt, payload, at)[0], at + size
    if kind in {"R", "S"}:
        size = struct.unpack_from("<I", payload, at)[0]
        at += 4
        value = payload[at:at + size]
        return (value.decode("utf-8", "replace") if kind == "S" else value), at + size
    if kind in arrays:
        length, encoding, byte_count = struct.unpack_from("<III", payload, at)
        at += 12
        raw = payload[at:at + byte_count]
        if encoding == 1:
            raw = zlib.decompress(raw)
        elif encoding != 0:
            raise ValueError(f"Unsupported FBX array compression {encoding}")
        fmt = "<" + str(length) + arrays[kind]
        return struct.unpack(fmt, raw), at + byte_count
    raise ValueError(f"Unknown FBX property {kind}")


def nodes(payload: bytes, start: int, stop: int):
    at = start
    while at + 13 <= stop:
        end, prop_count, prop_size, name_len = struct.unpack_from("<IIIB", payload, at)
        if end == 0:
            break
        name = payload[at + 13:at + 13 + name_len].decode("utf-8", "replace")
        prop_at = at + 13 + name_len
        props = []
        for _ in range(prop_count):
            value, prop_at = read_prop(payload, prop_at)
            props.append(value)
        if prop_at != at + 13 + name_len + prop_size:
            raise ValueError(f"FBX {name}: property list length mismatch")
        child_stop = end - 13
        children = list(nodes(payload, prop_at, child_stop)) if prop_at < child_stop else []
        yield name, props, children
        at = end


def descend(node, name):
    for candidate in node[2]:
        if candidate[0] == name:
            return candidate
    return None


def main():
    payload = FBX.read_bytes()
    if not payload.startswith(b"Kaydara FBX Binary"):
        raise ValueError("Expected FBX binary")
    version = struct.unpack_from("<I", payload, 23)[0]
    if version >= 7500:
        raise ValueError("This small audit supports only FBX v7.4/32-bit headers")
    tree = list(nodes(payload, 27, len(payload)))
    objects = next(node for node in tree if node[0] == "Objects")
    report = []
    for child in objects[2]:
        if child[0] != "Geometry":
            continue
        vertices = descend(child, "Vertices")
        if vertices is None:
            continue
        values = vertices[1][0]
        if len(values) % 3:
            raise ValueError("FBX vertex array is not xyz triples")
        points = list(zip(values[0::3], values[1::3], values[2::3]))
        lo = [min(p[i] for p in points) for i in range(3)]
        hi = [max(p[i] for p in points) for i in range(3)]
        report.append({"name": child[1][1], "points": len(points), "min": lo, "max": hi})
    print(json.dumps({"path": str(FBX), "fbxVersion": version, "geometry": report}, indent=2))


if __name__ == "__main__":
    main()
