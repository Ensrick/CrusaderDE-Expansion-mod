"""UNIT-05j: survey every SH2 light-cavalry rider action for a real spear thrust.

Offline diagnostic only. For each of the 13 donor rider/flag pairings (with its
paired horse clip, per the pinned batch plan) this:

* samples the rigid spear densely (every donor frame) with the donor mount and NO
  ground-clearance pitch, recording grip, tip, elevation, heading relative to the
  horse front (model -Y), tip reach ahead of the grip and motion along the shaft
  (a thrust drives the tip forward ALONG its own axis while roughly level);
* renders 9 evenly spaced phases (k/8) from one camera, the right broadside
  (turntable 270 = donor direction 6, the spear flank) and optionally more.

Nothing is baked, packed or installed.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import math
import sys
from fractions import Fraction
from pathlib import Path

import bpy  # type: ignore
from mathutils import Vector  # type: ignore

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("hobilar_scene", ROOT / "scripts/hobilar_scene.py")
hs = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(hs)

ACTIONS = ("lc_idle_1", "lc_walk", "lc_canter", "lc_canter_lower_lance", "lc_canter_lance_down",
           "lc_canter_raise_lance", "lc_canter_attack", "lc_stationary_attack",
           "lc_stationary_attack_left", "lc_stationary_attack_right", "lc_walk_attack",
           "lc_rear_up", "lc_death")
FORWARD = Vector((0, -1, 0))


def arguments() -> argparse.Namespace:
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--samples", type=int, default=16)
    parser.add_argument("--actions", default=",".join(ACTIONS))
    parser.add_argument("--turntables", default="270")
    parser.add_argument("--phases", type=int, default=8, help="Render k/phases for k=0..phases")
    parser.add_argument("--no-render", action="store_true")
    parser.add_argument("--mount", choices=("installed", "native"), default="installed")
    return parser.parse_args(argv)


def spear_state(scene: "hs.HobilarScene") -> dict:
    grip, tip = scene.spear()
    axis = tip - grip
    unit = axis.normalized()
    elevation = math.degrees(math.asin(max(-1.0, min(1.0, unit.z))))
    level = Vector((unit.x, unit.y, 0))
    heading = math.degrees(math.atan2(unit.x, -unit.y)) if level.length > 1e-6 else 0.0
    hand = scene.bone_head("Bip01 R Hand")
    return {"grip": [round(v, 3) for v in grip], "tip": [round(v, 3) for v in tip],
            "hand": [round(v, 3) for v in hand],
            "elevationDegrees": round(elevation, 3),
            # 0 = straight ahead of the horse, +90 = rider's left (+X), -90 = right, 180 = rear.
            "headingDegrees": round(heading, 3),
            "tipAheadOfGrip": round((tip - grip).dot(FORWARD), 3),
            "tipAheadOfWithers": round(tip.dot(FORWARD), 3), "tipZ": round(tip.z, 3)}


def main() -> None:
    opt = arguments()
    out = opt.out.resolve()
    if not out.is_relative_to((ROOT / "output/sh2-hobilar").resolve()) or \
            not out.name.startswith("attack-survey-"):
        raise ValueError("Use output/sh2-hobilar/attack-survey-*")
    if out.exists():
        raise FileExistsError(out)
    if hs.base.game_running():
        raise RuntimeError("SHCDE is running")
    out.mkdir(parents=True)
    actions = [name.strip() for name in opt.actions.split(",") if name.strip()]
    turntables = [int(value) for value in opt.turntables.split(",")]
    report = {"schema": "hobilar-attack-survey-v1",
              "status": "offline diagnostic only; donor spear mount, no clearance pitch",
              "turntables": turntables, "mount": opt.mount, "renderPhases": opt.phases, "actions": {}}
    for name in actions:
        if hs.base.game_running():
            raise RuntimeError("SHCDE started")
        scene = hs.HobilarScene(name, opt.samples, mount=opt.mount)
        for obj in scene.flag:
            obj.hide_render = True  # unregistered donor cloth; the spear motion is the subject
        rider_range = scene.timelines["rider"]["range"]
        frames = int(round(rider_range[1] - rider_range[0]))
        repeats = 2 if name == "lc_idle_1" else 1
        dense = []
        for index in range(frames * repeats + 1):
            fraction = Fraction(index, frames * repeats)
            scene.set_phase(fraction)
            state = spear_state(scene)
            state["fraction"] = [fraction.numerator, fraction.denominator]
            dense.append(state)
        # Motion of the tip along the shaft between consecutive donor frames.
        for previous, current in zip(dense, dense[1:]):
            axis = (Vector(current["tip"]) - Vector(current["grip"])).normalized()
            current["tipAlongShaftStep"] = round((Vector(current["tip"]) - Vector(previous["tip"])).dot(axis), 3)
            current["gripStep"] = round((Vector(current["grip"]) - Vector(previous["grip"])).length, 3)
        rows = []
        for k in range(opt.phases + 1):
            fraction = Fraction(k, opt.phases)
            scene.set_phase(fraction)
            state = spear_state(scene)
            state["fraction"] = [fraction.numerator, fraction.denominator]
            state["images"] = {}
            if not opt.no_render:
                for degrees in turntables:
                    scene.orbit(degrees)
                    path = out / f"{name}-t{degrees:03d}-k{k:02d}.png"
                    hs.base.render_png(path)
                    state["images"][str(degrees)] = path.name
            rows.append(state)
            print(f"HOBILAR_ATTACK_SURVEY={name} k{k} el={state['elevationDegrees']:.1f} "
                  f"hd={state['headingDegrees']:.1f} ahead={state['tipAheadOfGrip']:.0f}", flush=True)
        steps = [row.get("tipAlongShaftStep", 0.0) for row in dense]
        report["actions"][name] = {
            "horseClip": scene.action["horseClip"], "flagClip": scene.action["flagClip"],
            "durationSeconds": scene.action["durationSeconds"], "loop": scene.action["loop"],
            "riderFrames": frames, "dense": dense, "rendered": rows,
            "summary": {
                "elevationRange": [min(r["elevationDegrees"] for r in dense),
                                   max(r["elevationDegrees"] for r in dense)],
                "headingRange": [min(r["headingDegrees"] for r in dense),
                                 max(r["headingDegrees"] for r in dense)],
                "maxTipAheadOfGrip": max(r["tipAheadOfGrip"] for r in dense),
                "minTipZ": min(r["tipZ"] for r in dense),
                "maxForwardShaftStep": max(steps), "maxBackwardShaftStep": min(steps),
                "netTipAlongShaft": round(sum(steps), 3)}}
        (out / "survey.json").write_text(json.dumps(report, indent=1) + "\n", encoding="utf-8")
    print("HOBILAR_ATTACK_SURVEY_JSON=" + str(out / "survey.json"), flush=True)


if __name__ == "__main__":
    main()
