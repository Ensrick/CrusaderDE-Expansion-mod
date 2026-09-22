"""Read-only game evidence and new Ranger render plans; never renders or installs.

The observed tier fixes the actually logged resting gap and doubles only the
walk pose cadence. The extended tier adds explicit, documented approximations
for audited but not yet observed native action blocks.
"""
from pathlib import Path
import argparse
import collections
import csv
import hashlib
import json

ROOT = Path(__file__).resolve().parents[1]
GAME = Path(r"C:/Program Files (x86)/Steam/steamapps/common/Stronghold Crusader Definitive Edition")
PLUGIN = GAME / "BepInEx/plugins/RangerPrototype"
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--trace", type=Path, default=PLUGIN / "Diagnostics/ranger-frames.csv")
parser.add_argument("--atlas", type=Path, default=PLUGIN / "RangerAtlas/atlas.json")
parser.add_argument("--base-mapping", type=Path, default=ROOT / "output/ranger-native-death-mapping.json")
parser.add_argument("--output", type=Path, default=ROOT / "output/feedback-coverage")
args = parser.parse_args()
args.output.mkdir(parents=True, exist_ok=True)

trace_bytes = args.trace.read_bytes()
rows = list(csv.DictReader(trace_bytes.decode("utf-8-sig").splitlines()))
atlas = json.loads(args.atlas.read_text(encoding="utf-8"))
covered = {int(f["name"].split("-")[-1].removesuffix("x")) for f in atlas["frames"]}
missing = collections.defaultdict(set)
observed = collections.defaultdict(set)
for row in rows:
    if row["isRanger"] != "1":
        continue
    state, index = int(row["aiState"]), int(row["atlasIndex"])
    observed[state].add(index)
    if index not in covered:
        missing[state].add(index)

animations = json.loads((ROOT / "output/ranger-animations.json").read_text(encoding="utf-8"))["clips"]
def duration(clip):
    return animations["soldier.ranger." + clip]["duration"]

base = json.loads(args.base_mapping.read_text(encoding="utf-8"))
mapping = dict(base["frames"])
for index in range(128):
    native_phase, native_direction = divmod(index, 8)
    # Previously floor(phase/2): one donor gait over 16 native frames. This
    # repeats the same eight donor poses twice; native position/timers stay intact.
    mapping[f"body_archer-{index}"] = f"walk_01_d{(3-native_direction)%8:02d}_f{native_phase%8:02d}"
rest_track = {
    "key": "rest_feedback", "sourceClip": "idle_02", "directions": [0],
    "samples": [{"seconds": i * duration("idle_02") / 16, "arrow": False} for i in range(16)],
    "approximation": "Standing donor idle replaces native kneeling/sitting; no Ranger kneeling clip exists in the extracted set.",
}
for index in range(704, 720):
    mapping[f"body_archer-{index}"] = f"rest_feedback_d00_f{index-704:02d}"

baseline = {"elevationDegrees": 30, "pixelsPerUnit": 82, "donorDirection": "(3-nativeDirection)%8",
            "status": "User-approved camera/scale baseline; unchanged by this plan."}
common_notes = [
    "Native movement, attack timing, recruitment, damage, and ordinary Archer graphics are unchanged.",
    "Native walking phase p now uses donor sample p%8 instead of floor(p/2): two donor cycles per native 16-phase cycle.",
    "The frame CSV deduplicates combinations and has no timestamps; its row counts are not frame frequency or elapsed time.",
    "Supported normal frames also answer alternate requests when no separately authored alternate exists.",
]
def write_mapping(name, frames, limitations):
    (args.output / name).write_text(json.dumps({
        "provisional": True, "pixelsPerUnit": 82, "baseline": baseline,
        "frames": frames, "timingNotes": common_notes,
        "limitations": limitations,
    }, indent=2), encoding="utf-8")

write_mapping("ranger-feedback-observed-mapping.json", mapping, [rest_track["approximation"]])
(args.output / "ranger-feedback-observed-plan.json").write_text(json.dumps({
    "version": 1, "provisional": True, "baseline": baseline, "tracks": [rest_track],
    "timingNotes": common_notes,
}, indent=2), encoding="utf-8")

extended = dict(mapping)
# Exact native elevated aim: s=-1 uses448+8*(p-1)+d, p1..4;
# elevated release uses480+8*(p-1)+d, p1..8; projectile on p6.
volley_aim = {"key": "volley_aim_feedback", "sourceClip": "volley_pullback_01",
              "samples": [{"seconds": 1.1 + i*(duration("volley_pullback_01")-1.1)/3,
                           "arrow": True} for i in range(4)]}
volley_release = {"key": "volley_release_feedback", "sourceClip": "volley_release_01",
                  "samples": [{"seconds": 0, "arrow": True} for _ in range(5)] +
                             [{"seconds": .03, "arrow": False},
                              {"seconds": (.03+duration("volley_release_01"))/2, "arrow": False},
                              {"seconds": duration("volley_release_01"), "arrow": False}]}
# Native melee p1..6 is played forward and backward; native damage fires at
# animation-counter4, where table32DFF0 selects p5. Donor OnHitFX is0.4s.
melee_front = {"key": "melee_front_feedback", "sourceClip": "attack_front_01",
               "samples": [{"seconds": t, "arrow": False} for t in [0,.1,.2,.3,.4,.4666667]],
               "requires": "Correct donor sword prop/weapon visibility; bow-only render is not a finished melee action.",
               "approximation": "Native table reverses these six donor samples for recovery; donor recovery is not identical."}
melee_alternate = {"key": "melee_alternate_feedback", "sourceClip": "attack_front_02",
                   "samples": [{"seconds": t, "arrow": False} for t in [.2,.5,.6]],
                   "requires": melee_front["requires"],
                   "approximation": "Native p10,11,12,11,10 retimes the real donor clip; p11 at native damage counter4 matches donor OnHitFX0.5s."}
for start, phases, key in [(448,4,"volley_aim_feedback"),(480,8,"volley_release_feedback"),
                           (792,6,"melee_front_feedback"),(864,3,"melee_alternate_feedback")]:
    for p in range(phases):
        for d in range(8):
            extended[f"body_archer-{start+p*8+d}"] = f"{key}_d{(3-d)%8:02d}_f{p:02d}"
# No authored downward Ranger clip: use actual level-aim/release donor clips,
# explicitly approximate, without rotating the camera or altering native shots.
for p in range(4):
    for d in range(8):
        extended[f"body_archer-{544+p*8+d}"] = f"aim_native_d{(3-d)%8:02d}_f00"
for p in range(8):
    for d in range(8):
        extended[f"body_archer-{576+p*8+d}"] = f"release_native_d{(3-d)%8:02d}_f{p:02d}"
write_mapping("ranger-feedback-extended-mapping.json", extended, [
    rest_track["approximation"],
    "Downward aim/release544–639 uses level-shot donor poses because no downward Ranger clip is available.",
    melee_front["requires"], melee_front["approximation"], melee_alternate["approximation"],
    "Extended actions are statically mapped proposals and still require render inspection and gameplay validation.",
    "Native idle7 has a separately documented source-index discrepancy; this plan does not silently remap it.",
])
(args.output / "ranger-feedback-extended-plan.json").write_text(json.dumps({
    "version": 1, "provisional": True, "baseline": baseline,
    "tracks": [rest_track,volley_aim,volley_release,melee_front,melee_alternate],
    "timingNotes": common_notes + ["Native release p6 and donor volley-release sound event0.03s are aligned."],
}, indent=2), encoding="utf-8")

report = {
    "tracePath": str(args.trace), "traceSha256": hashlib.sha256(trace_bytes).hexdigest(),
    "atlasPath": str(args.atlas), "traceRows": len(rows), "installedPrimaryCoverage": len(covered),
    "observedIndicesByState": {str(k):sorted(v) for k,v in sorted(observed.items())},
    "unsupportedIndicesByState": {str(k):sorted(v) for k,v in sorted(missing.items())},
    "walkDonorDurationSeconds": duration("walk_01"),
    "walkOldSampleSequence": [p//2 for p in range(16)],
    "walkNewSampleSequence": [p%8 for p in range(16)],
    "observedPlanMappingCount": len(mapping), "extendedPlanMappingCount": len(extended),
    "observedRenderPoses": 16, "extendedRenderPoses": 184,
    "baseline": baseline,
}
(args.output / "coverage-timing-evidence.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
(args.output / "observed-ranger-frames.csv").write_bytes(trace_bytes)
print(json.dumps({k:report[k] for k in ["traceRows","installedPrimaryCoverage","unsupportedIndicesByState",
                                       "observedPlanMappingCount","extendedPlanMappingCount",
                                       "observedRenderPoses","extendedRenderPoses"]}))
