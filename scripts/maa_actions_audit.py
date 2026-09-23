"""Read-only kinematic audit of proposed SC2 Men-at-Arms animation donors.

This checks clip existence, 23-to-33-bone compatibility and the world-space travel of
the spear/right-hand and shield/left-hand sockets. It does not prove prop clearance.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from read_ranger_animations import read_animation

MODEL = ROOT / "output/shc2-men-at-arms/uv-guide-v1/man_of_arms-model.json"
ANIMATION = ROOT / "source-assets/animations/characters/soldier_master.anim"
CLIPS = (
    "soldier.man_of_arms.attack_idle_01",
    "soldier.man_of_arms.walk_01",
    "soldier.generic.attack_stab",
    "soldier.man_of_arms.attack_front_02",
    "soldier.spearman.spear_throw",
    "soldier.man_of_arms.attack_front_01",
)
SOCKETS = ("Bip01 Prop1", "Bip01 Prop2", "Bip01 Prop3", "Bip01 R Hand", "Bip01 L Hand")


def matrix(t, q):
    """Vision XYZW quaternion conjugated into the same bind convention as Blender import."""
    x, y, z, w = (-q[0], -q[1], -q[2], q[3])
    m = np.array([
        [1-2*(y*y+z*z), 2*(x*y-z*w), 2*(x*z+y*w), t[0]],
        [2*(x*y+z*w), 1-2*(x*x+z*z), 2*(y*z-x*w), t[1]],
        [2*(x*z-y*w), 2*(y*z+x*w), 1-2*(x*x+y*y), t[2]],
        [0, 0, 0, 1],
    ], dtype=float)
    return m


def socket_positions(model, animation, clip, index):
    pos = clip["positions"][index]["values"]
    rot = clip["rotations"][index]["values"]
    ai = {bone[0]: i for i, bone in enumerate(animation["bones"])}
    world = []
    for name, parent, *_ in model["bones"]:
        local = matrix(pos[ai[name]], rot[ai[name]])
        world.append(local if parent == -1 else world[parent] @ local)
    mi = {bone[0]: i for i, bone in enumerate(model["bones"])}
    return {name: [round(float(x), 3) for x in world[mi[name]][:3, 3]] for name in SOCKETS}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--output", type=Path, default=ROOT / "output/shc2-men-at-arms/action-proofs-v1-audit.json")
    args = ap.parse_args()
    model = json.loads(MODEL.read_text(encoding="utf-8"))
    animation = read_animation(ANIMATION, prefix="")
    anim_bones = {bone[0] for bone in animation["bones"]}
    missing = [bone[0] for bone in model["bones"] if bone[0] not in anim_bones]
    if missing:
        raise ValueError("Model bones absent from animation skeleton: " + ", ".join(missing))
    report = {"readOnlyKinematicAudit": True, "notRenderedClearanceProof": True,
              "modelSha256": hashlib.sha256(MODEL.read_bytes()).hexdigest(),
              "animationSha256": hashlib.sha256(ANIMATION.read_bytes()).hexdigest(),
              "modelBones": len(model["bones"]), "animationBones": len(animation["bones"]), "clips": []}
    for name in CLIPS:
        clip = animation["clips"][name]
        picks = sorted({0, len(clip["positions"])//4, len(clip["positions"])//2,
                        3*len(clip["positions"])//4, len(clip["positions"])-1})
        samples = [{"time": round(float(clip["positions"][i]["time"]), 4),
                    "sockets": socket_positions(model, animation, clip, i)} for i in picks]
        report["clips"].append({"name": name, "keys": len(clip["positions"]),
                                "durationSeconds": round(float(clip["duration"]), 4),
                                "samples": samples})
    idle = animation["clips"]["soldier.man_of_arms.attack_idle_01"]
    idle_socket = socket_positions(model, animation, idle, 0)
    transitions = []
    for name in ("soldier.generic.attack_stab", "soldier.man_of_arms.attack_front_01",
                 "soldier.man_of_arms.attack_front_02"):
        first = socket_positions(model, animation, animation["clips"][name], 0)
        transitions.append({"from": "soldier.man_of_arms.attack_idle_01", "to": name,
                            "socketGapModelUnits": {
                                socket: round(float(np.linalg.norm(np.array(first[socket]) -
                                                                   np.array(idle_socket[socket]))), 3)
                                for socket in ("Bip01 Prop1", "Bip01 Prop2")}})
    report["idleEntryGaps"] = transitions
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps({"output": str(args.output), "modelBones": report["modelBones"],
                      "animationBones": report["animationBones"],
                      "clips": [(r["name"], r["keys"]) for r in report["clips"]]}, indent=2))


if __name__ == "__main__":
    main()
