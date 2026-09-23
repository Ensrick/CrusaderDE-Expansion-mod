"""Offline SC2 Men-at-Arms arming-sword draw/sheath transition candidate.

`draw_transition_pose(rig, props, fraction, direction="draw")` is called after
applying the native MAA idle pose and before `maa_props_setup.update_props`.
Only the RIGHT arm and Prop1 are retargeted from the native SC2 Lord action;
the LEFT arm/Prop2 and held shield are left untouched. The single visible sword
copy changes from hip to hand at an exact common pose, with no spatial pop.

This is a first 3D proof candidate, not an approved production action. The
Men-at-Arms/hero bind skeletons are close but not identical. The spear is
hidden during draw/sheath: to avoid a visible disappearance, a review sequence
must start AFTER a real spear throw/release (right hand empty). This helper
does not rearm a spear or author a spear stow/put-away action. Use it only in
offline renders and label a standalone draw as post-throw.

Running this script with ordinary Python stages and audits the installed Hero1
donor clips WITHOUT Blender, game launch or desktop automation.
"""

from __future__ import annotations

import bisect
from functools import lru_cache
import hashlib
import json
import math
from pathlib import Path
import sys
from zipfile import ZipFile


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
HERO_ANIM = ROOT / "output/shc2-men-at-arms/props-proof-v1/hero_master.anim"
MAA_MODEL = ROOT / "output/shc2-men-at-arms/uv-guide-v1/man_of_arms-model.json"
HERO_ARCHIVE_MEMBER = "animations/characters/hero_master.anim"

DRAW_CLIP = "hero.lord.idle_weapon_out_01"
SHEATHE_CLIP = "hero.lord.idle_weapon_in_01"
DRAW_DURATION_SECONDS = 2.0
SHEATHE_DURATION_SECONDS = 1.5
# SC2 animations.xml sound events: swordpull 1.10s into draw, swordreplace
# 1.29s into sheath. The visible mesh handoff is before those sounds because
# the blade must begin moving out before the pull and finish entering before
# the replace click. Recheck against the rendered donor action.
DRAW_TRANSFER_FRACTION = 0.42
SHEATHE_TRANSFER_FRACTION = 0.86
DRAW_SOUND_FRACTION = 1.10 / DRAW_DURATION_SECONDS
SHEATHE_SOUND_FRACTION = 1.29 / SHEATHE_DURATION_SECONDS

RIGHT_BONES = (
    "Bip01 R Clavicle",
    "Bip01 R UpperArm",
    "Bip01 R Forearm",
    "Bip01 R Hand",
    "Bip01 Prop1",
)


def _stage_hero_animation() -> Path:
    if HERO_ANIM.is_file():
        return HERO_ANIM
    from maa_props_extract import ARCHIVE, XorArchive

    HERO_ANIM.parent.mkdir(parents=True, exist_ok=True)
    with XorArchive(ARCHIVE) as stream, ZipFile(stream) as archive:
        HERO_ANIM.write_bytes(archive.read(HERO_ARCHIVE_MEMBER))
    return HERO_ANIM


@lru_cache(maxsize=1)
def _sources():
    from read_ranger_animations import read_animation

    hero = read_animation(_stage_hero_animation(), prefix="hero.lord.idle_weapon_")
    maa = json.loads(MAA_MODEL.read_text(encoding="utf-8"))
    if not all(name in {bone[0] for bone in hero["bones"]} for name in RIGHT_BONES):
        raise ValueError("Hero draw donor lacks a required right-arm joint")
    if not all(name in {bone[0] for bone in maa["bones"]} for name in RIGHT_BONES):
        raise ValueError("MAA rig lacks a required right-arm joint")
    return hero, maa


def _track_sample(track, seconds):
    times = [key["time"] for key in track]
    j = bisect.bisect_right(times, seconds)
    if j <= 0:
        return track[0]["values"], track[0]["values"], 0.0
    if j >= len(track):
        return track[-1]["values"], track[-1]["values"], 0.0
    a, b = track[j - 1], track[j]
    t = (seconds - a["time"]) / (b["time"] - a["time"])
    return a["values"], b["values"], t


def _sample_hero(clip, fraction):
    """Return interpolated Vision local position/quaternion arrays."""
    from mathutils import Quaternion, Vector  # type: ignore

    seconds = max(0.0, min(1.0, fraction)) * clip["duration"]
    lp, rp, fp = _track_sample(clip["positions"], seconds)
    lq, rq, fq = _track_sample(clip["rotations"], seconds)
    if abs(fp - fq) > 1e-4:
        raise ValueError("Hero position/rotation track times differ")
    positions = [Vector(a).lerp(Vector(b), fp) for a, b in zip(lp, rp)]
    quaternions = [Quaternion((a[3], a[0], a[1], a[2])).conjugated().slerp(
        Quaternion((b[3], b[0], b[1], b[2])).conjugated(), fq)
        for a, b in zip(lq, rq)]
    return positions, quaternions


def _vision_matrix(t, q):
    from mathutils import Matrix, Quaternion, Vector  # type: ignore

    return Matrix.Translation(Vector(t)) @ Quaternion((q[3], q[0], q[1], q[2])).conjugated().to_matrix().to_4x4()


def _ease01(x):
    x = max(0.0, min(1.0, x))
    return x * x * (3 - 2 * x)


def _apply_right_arm(rig, base, donor_fraction, direction):
    import bpy  # type: ignore
    from mathutils import Matrix, Vector  # type: ignore

    hero, maa = _sources()
    clip = hero["clips"][DRAW_CLIP if direction == "draw" else SHEATHE_CLIP]
    positions, quats = _sample_hero(clip, donor_fraction)
    hero_indices = {bone[0]: i for i, bone in enumerate(hero["bones"])}
    hero_binds = {bone[0]: bone for bone in hero["bones"]}
    maa_binds = {bone[0]: bone for bone in maa["bones"]}
    # Ease into the donor from MAA idle. For sheathing, ease back to MAA idle.
    blend = _ease01(donor_fraction / 0.12) if direction == "draw" else _ease01((1 - donor_fraction) / 0.12)
    for name in RIGHT_BONES:
        j = hero_indices[name]
        hero_bind = hero_binds[name]
        maa_bind = maa_binds[name]
        # Preserve MAA limb length/rest placement; use only the donor's delta
        # away from its own rest position. Bind rotations differ 0..2.5°.
        adjusted_position = positions[j] + Vector(maa_bind[4]) - Vector(hero_bind[4])
        donor_local = Matrix.Translation(adjusted_position) @ quats[j].to_matrix().to_4x4()
        maa_rest = _vision_matrix(maa_bind[4], maa_bind[5])
        target_basis = maa_rest.inverted() @ donor_local
        b_loc, b_rot, _ = base[name].decompose()
        t_loc, t_rot, _ = target_basis.decompose()
        rig.pose.bones[name].matrix_basis = Matrix.Translation(b_loc.lerp(t_loc, blend)) @ b_rot.slerp(t_rot, blend).to_matrix().to_4x4()
    bpy.context.view_layer.update()


def _socket(rig, bone):
    return rig.matrix_world @ rig.pose.bones[bone].matrix


def _show(objs, visible):
    for obj in objs:
        obj.hide_render = not visible
        obj.hide_viewport = not visible


def draw_transition_pose(rig, props, fraction, *, direction="draw"):
    """Apply one frame-local draw or sheath transition to an idle MAA rig.

    `sample_pose(idle)` must have just populated `rig`. This samples the donor
    arm at the fixed transfer fraction to calibrate the *same* physical sword
    pose at the sheath/hand switch, restores the idle basis, then samples the
    requested fraction. Next call `maa_props_setup.update_props(props, rig)`.
    """
    import bpy  # type: ignore

    if direction not in {"draw", "sheathe"}:
        raise ValueError(direction)
    if not 0 <= fraction <= 1:
        raise ValueError("fraction must be in [0,1]")
    roots = props["_roots"]
    offsets = props["_offsets"]
    for key in ("sword", "sheathed_sword", "sheath", "shield", "spear"):
        if key not in roots:
            raise KeyError(f"Props setup lacks {key}")
    base = {name: rig.pose.bones[name].matrix_basis.copy() for name in RIGHT_BONES}
    transfer = DRAW_TRANSFER_FRACTION if direction == "draw" else SHEATHE_TRANSFER_FRACTION

    # Pose at the switch (for this exact idle starting frame) gives a stable
    # Prop1-to-sheath calibration, independent of render frame ordering.
    _apply_right_arm(rig, base, transfer, direction)
    socket_at_transfer = _socket(rig, "Bip01 Prop1")
    sheathed_root = roots["sheathed_sword"]
    sheath_bone, sheath_offset = offsets[sheathed_root.name]
    sheathed_world = _socket(rig, sheath_bone) @ sheath_offset
    grip_gap_at_transfer = (socket_at_transfer.translation - sheathed_world.translation).length
    hand_anchor = socket_at_transfer.inverted() @ sheathed_world
    for name, matrix in base.items():
        rig.pose.bones[name].matrix_basis = matrix
    bpy.context.view_layer.update()

    _apply_right_arm(rig, base, fraction, direction)
    drawn_root = roots["sword"]
    props.setdefault("_transition_original_sword_offset", offsets[drawn_root.name])
    offsets[drawn_root.name] = ("Bip01 Prop1", hand_anchor)
    # A single sword copy is visible at any instant. At the transfer frame,
    # both copies occupy the identical 3D matrix, so there is no mesh pop.
    drawn_visible = fraction >= transfer if direction == "draw" else fraction < transfer
    _show(props["sword"], drawn_visible)
    _show(props["sheathed_sword"], not drawn_visible)
    _show(props["spear"], False)
    _show(props["shield"], True)
    _show(props["sheath"], True)
    return {"direction": direction, "fraction": fraction,
            "donorClip": DRAW_CLIP if direction == "draw" else SHEATHE_CLIP,
            "durationSeconds": DRAW_DURATION_SECONDS if direction == "draw" else SHEATHE_DURATION_SECONDS,
            "transferFraction": transfer,
            "soundFraction": DRAW_SOUND_FRACTION if direction == "draw" else SHEATHE_SOUND_FRACTION,
            "gripGapAtTransferUnits": grip_gap_at_transfer,
            "needsSheathRefit": grip_gap_at_transfer > 25,
            "precondition": "post-spear-throw empty right hand; no spear stow/rearm transition",
            "drawnVisible": drawn_visible}


def reset_draw_transition(props):
    """Restore normal drawn-sword hand mounting after transition review."""
    original = props.pop("_transition_original_sword_offset", None)
    if original is not None:
        root = props["_roots"]["sword"]
        props["_offsets"][root.name] = original


def audit_draw_transition():
    """Manifest metadata; all paths are local game-derived inputs."""
    source = _stage_hero_animation()
    return {
        "donor": HERO_ARCHIVE_MEMBER,
        "donorSha256": hashlib.sha256(source.read_bytes()).hexdigest(),
        "draw": {"clip": DRAW_CLIP, "durationSeconds": DRAW_DURATION_SECONDS,
                 "transferFraction": DRAW_TRANSFER_FRACTION,
                 "nativeSwordpullSoundFraction": DRAW_SOUND_FRACTION},
        "sheathe": {"clip": SHEATHE_CLIP, "durationSeconds": SHEATHE_DURATION_SECONDS,
                    "transferFraction": SHEATHE_TRANSFER_FRACTION,
                    "nativeSwordreplaceSoundFraction": SHEATHE_SOUND_FRACTION},
        "limits": ["Unapproved right-arm retarget from Lord rig to MAA rig",
                   "Spear must already have been thrown/released before draw",
                   "No spear rearm/stow transition", "Shield clearance awaits 3D render"],
    }


def _audit_without_blender():
    from read_ranger_animations import read_animation
    from scipy.spatial.transform import Rotation

    animation = read_animation(_stage_hero_animation(), prefix="hero.lord.idle_weapon_")
    model = json.loads(MAA_MODEL.read_text(encoding="utf-8"))
    ma_names = {bone[0] for bone in model["bones"]}
    hero_names = {bone[0] for bone in animation["bones"]}
    result = {
        "source": str(HERO_ANIM), "heroBones": len(hero_names), "maaBones": len(ma_names),
        "sharedRightArm": {name: name in hero_names and name in ma_names for name in RIGHT_BONES},
        "clips": {name: {"duration": animation["clips"][name]["duration"],
                         "keys": len(animation["clips"][name]["positions"])}
                  for name in (DRAW_CLIP, SHEATHE_CLIP)},
        "handoff": {"draw": DRAW_TRANSFER_FRACTION, "sheathe": SHEATHE_TRANSFER_FRACTION},
        "soundFractions": {"draw": DRAW_SOUND_FRACTION, "sheathe": SHEATHE_SOUND_FRACTION},
        "status": "donor/key availability only; pose, grip and clearance await Blender render",
    }
    result["transitionManifest"] = audit_draw_transition()
    # World-space donor hand path is useful for selecting transfer frames. It
    # does not predict exact fit on the MAA body, whose hip/sheath differ.
    hand_samples = {}
    for direction, name, fractions in (
        ("draw", DRAW_CLIP, (0.0, 0.30, 0.42, 0.55, 0.75, 1.0)),
        ("sheathe", SHEATHE_CLIP, (0.0, 0.40, 0.70, 0.86, 1.0)),
    ):
        clip = animation["clips"][name]
        samples = []
        for fraction in fractions:
            target = fraction * clip["duration"]
            key = min(range(len(clip["positions"])), key=lambda i: abs(clip["positions"][i]["time"] - target))
            p = clip["positions"][key]["values"]
            q = clip["rotations"][key]["values"]
            world = []
            for i, (_, parent, *_rest) in enumerate(animation["bones"]):
                local_rot = Rotation.from_quat(q[i]).inv()
                if parent < 0:
                    world.append((p[i], local_rot))
                else:
                    pp, pr = world[parent]
                    world.append((list(pr.apply(p[i]) + pp), pr * local_rot))
            indices = {bone[0]: i for i, bone in enumerate(animation["bones"])}
            samples.append({"requestedFraction": fraction,
                            "keySeconds": round(clip["positions"][key]["time"], 4),
                            "rightHand": [round(v, 2) for v in world[indices["Bip01 R Hand"]][0]],
                            "prop1": [round(v, 2) for v in world[indices["Bip01 Prop1"]][0]]})
        hand_samples[direction] = samples
    result["donorHandPath"] = hand_samples
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    _audit_without_blender()
