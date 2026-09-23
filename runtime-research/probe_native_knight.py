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


def atlas_range(native_base, phases, added=0):
    """Managed getBodyImage subtracts one from each native image ID."""
    return [native_base + min(phases) * 8 + added - 1,
            native_base + max(phases) * 8 + added + 7 - 1]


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
    raw_tables = {}
    for name, rva in TABLES.items():
        values = pe.read(rva, 128).split(b"\x00", 1)[0]
        raw_tables[name] = values
        phase_tables[name] = {
            "rva": f"0x{rva:X}", "lengthUntilZero": len(values),
            "minPhase": min(values) if values else None,
            "maxPhase": max(values) if values else None,
            "first36": list(values[:36]),
        }
    requested_ranges = {
        "state1Even": atlas_range(0x179, raw_tables["state1_branch_a"]),
        "state1Odd": atlas_range(0x449, raw_tables["state1_branch_b"]),
        "state3Even": atlas_range(0x17A, raw_tables["state3"]),
        "state3Odd": atlas_range(0x17A, raw_tables["state3"], 0x2D0),
        "state106Even": atlas_range(0x239, raw_tables["state107"]),
        "state106Odd": atlas_range(0x509, raw_tables["state106_branch_b"]),
        "state107Even": atlas_range(0x239, raw_tables["state107"]),
        "state107Odd": atlas_range(0x239, raw_tables["state107"], 0x2D0),
        "state111": atlas_range(0x599, raw_tables["states111_to_116"]),
        "states112to116": atlas_range(0x659, raw_tables["states111_to_116"]),
    }
    shared_begin, shared_end, _ = next(
        item for item in pe.functions if item[0] <= 0x184A7A < item[1])
    shared_function = pe.read(shared_begin, shared_end - shared_begin)
    result = {
        "binary": str(pe.binary), "binarySha256": hashlib.sha256(pe.data).hexdigest().upper(),
        "knightType": KNIGHT_TYPE, "knightUpdateRva": f"0x{knight_rva:X}",
        "knightUpdateLength": len(function),
        "knightUpdateSha256": hashlib.sha256(function).hexdigest().upper(),
        "jumpTableSha256": hashlib.sha256(pe.read(STATE_TARGET_RVA, 128)).hexdigest().upper(),
        "stateTargets": state_map,
        "phaseTables": phase_tables,
        "derivedAtlasRanges": requested_ranges,
        "rangeDerivation": "Static KnightUpdate formulas, 0..7 facing, managed image-1; action names are not asserted.",
        "sharedFrameAssembler": {
            "beginRva": f"0x{shared_begin:X}", "endRva": f"0x{shared_end:X}",
            "sha256": hashlib.sha256(shared_function).hexdigest().upper(),
            "movementFormulaBranches": ["0x1849F3", "0x184B32"],
            "knightOddSlotAdd720": "0x184A7A",
        },
        "instructionCount": len(instructions),
        "note": "State-to-gameplay action labels, donor clockwise sign and timing still require a headless trace.",
    }
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
