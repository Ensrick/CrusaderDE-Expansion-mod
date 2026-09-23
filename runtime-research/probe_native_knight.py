"""Read-only KnightUpdate state-table probe for the locally installed SHCDE DLL.

Run from any directory with: py -3.13 runtime-research/probe_native_knight.py
Prints JSON to stdout; never launches the game or writes to disk.
"""

import hashlib
import json
from pathlib import Path
import struct
import sys


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import inspect_native_archer as pe  # noqa: E402 - shared read-only PE parser


KNIGHT_TYPE = 28
STATE_SELECTOR_RVA = 0x14A368
STATE_TARGET_RVA = 0x14A330
TABLES = {
    "state1_branch_a": 0x32F400,
    "state1_branch_b": 0x32F480,
    "state3": 0x32F500,
    "state107": 0x32F1F8,
    "state106_branch_b": 0x32F540,
    "states111_to_116": 0x32D670,
}


def main():
    knight_rva = struct.unpack("<Q", pe.read(pe.vtable + KNIGHT_TYPE * 8, 8))[0] - pe.base
    (begin, end, _), instructions = pe.disasm_function(knight_rva)
    if begin != knight_rva:
        raise ValueError(f"Knight vtable target is not a function entry: {knight_rva:#x}")
    function = pe.read(begin, end - begin)
    selectors = pe.read(STATE_SELECTOR_RVA, 123)
    targets = [struct.unpack("<i", pe.read(STATE_TARGET_RVA + i * 4, 4))[0]
               for i in range(max(selectors) + 1)]
    state_map = {str(state): f"0x{targets[selector]:X}"
                 for state, selector in enumerate(selectors) if selector != max(selectors)}
    phase_tables = {}
    for name, rva in TABLES.items():
        values = pe.read(rva, 128).split(b"\x00", 1)[0]
        phase_tables[name] = {
            "rva": f"0x{rva:X}", "lengthUntilZero": len(values),
            "minPhase": min(values) if values else None,
            "maxPhase": max(values) if values else None,
            "first36": list(values[:36]),
        }
    result = {
        "binary": str(pe.binary), "binarySha256": hashlib.sha256(pe.data).hexdigest().upper(),
        "knightType": KNIGHT_TYPE, "knightUpdateRva": f"0x{knight_rva:X}",
        "knightUpdateLength": len(function),
        "knightUpdateSha256": hashlib.sha256(function).hexdigest().upper(),
        "jumpTableSha256": hashlib.sha256(pe.read(STATE_TARGET_RVA, 128)).hexdigest().upper(),
        "stateTargets": state_map,
        "phaseTables": phase_tables,
        "instructionCount": len(instructions),
        "note": "State-to-action names and facing order require sprite comparison or a headless trace.",
    }
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
