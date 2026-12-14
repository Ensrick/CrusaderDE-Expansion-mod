"""Render a bounded Templar/Champion native-motion pose proof in background Blender.

Only call through run-knight-donor-motion.ps1, which guards against a running game
or other Blender job. Source assets must be staged by the Knight donor scripts.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

from render_knight_donor_static import AUDIT, render_one, sha256


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--samples", type=int, default=4)
    parser.add_argument("--size", type=int, default=320)
    parser.add_argument("--turn", type=float, default=35.0)
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
    if not 2 <= args.samples <= 12 or not 256 <= args.size <= 448:
        parser.error("Motion proof is bounded to 2..12 samples and 256..448 pixels")
    if not -180 <= args.turn <= 180:
        parser.error("Turn must be within -180..180 degrees")
    plan_path = args.out / "motion-plan.json"
    if not plan_path.is_file():
        parser.error(f"Run plan-knight-motion.py first: {plan_path}")
    plan = json.loads(plan_path.read_text(encoding="utf-8"))
    if plan["geometrySmokeSha256"] != sha256(AUDIT / "geometry-smoke.json"):
        parser.error("Knight geometry probe changed since plan; regenerate the plan")
    geometry = json.loads((AUDIT / "geometry-smoke.json").read_text(encoding="utf-8"))
    segments = {(row["game"], row["label"]): row["materialSegments"]
                for row in geometry["models"]}
    jobs = []
    for game in ("SHC2", "SH3"):
        for action in ("footAttack", "mountedAttack", "mount"):
            spec = plan["games"][game]["actions"][action]
            for index, seconds in enumerate(spec["sampleSeconds"]):
                path = args.out / f"{game.lower()}-{action}-{index:02}.png"
                if path.exists():
                    parser.error(f"Refusing to overwrite existing motion frame: {path}")
                jobs.append((game, action, spec, index, seconds, path))
    records = []
    for game, action, spec, index, seconds, path in jobs:
        # SC2's actual Knight foot attack is routed to a hero.lord clip, while
        # other actions use hero.knight. The prefix only controls extraction.
        mode = "foot" if action == "footAttack" else "mounted"
        rendered = render_one(
            game, mode, path, args.samples, args.size, args.turn, segments,
            clip_override=spec["clip"], pose_seconds=seconds,
            hero_prefix="hero." if game == "SHC2" else "hero.knight",
        )
        rendered["action"] = action
        rendered["frameIndex"] = index
        records.append(rendered)
        print("KNIGHT_MOTION", game, action, index, seconds, path, flush=True)
    report = {
        "scope": "Low-sample native-motion donor proof; no game sprite atlas",
        "motionPlanSha256": sha256(plan_path),
        "knownLimitations": [
            "Only one viewing direction; eight-direction sprite coverage is not proved.",
            "The horse holds its donor idle while rider attacks and mounts; paired horse action/saddle motion needs QA.",
            "The SH3 shield is visible throughout mount frames for visibility; donor attachment timing is not reproduced.",
            "The reversed dismount row reorders mount images; transition blend and sound cues are unproved.",
            "Source material shading is approximated; source game normal/shader and team masks are not reproduced.",
        ],
        "renders": records,
    }
    (args.out / "motion-render-manifest.json").write_text(json.dumps(report, indent=2) + "\n",
                                                          encoding="utf-8")
    print("KNIGHT_MOTION_MANIFEST", args.out / "motion-render-manifest.json", flush=True)


if __name__ == "__main__":
    main()
