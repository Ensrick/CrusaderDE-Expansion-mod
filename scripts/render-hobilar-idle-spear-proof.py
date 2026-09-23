"""Offline Hobilar idle-lance proofs against the frozen v2 raw frames.

The bounded proof has six poses; ReviewGrid has 30. Only the rigid spear
and pennant are changed. Rider, horse, shield, camera, light and world scale
come from the frozen v2 job. The optional full overlay is pinned to the
installed 0.8.13 pennant recipe; no game files are written here.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import math
import shutil
import site
import sys
from fractions import Fraction
from pathlib import Path

import bpy  # type: ignore
from bpy_extras.object_utils import world_to_camera_view  # type: ignore
from mathutils import Matrix, Vector  # type: ignore


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
spec = importlib.util.spec_from_file_location(
    "hobilar_idle_target_helpers", ROOT / "scripts/render-hobilar-knight-target-v2.py")
target = importlib.util.module_from_spec(spec)
spec.loader.exec_module(target)
base, proof, sample, motion, art = target.base, target.proof, target.sample, target.motion, target.art
import hobilar_mount  # noqa: E402
from hobilar_flag_mount import FlagRegistration, mount_lance_forward  # noqa: E402


FROZEN_JOB_SHA256 = "59B3065B72016EF3E30CCA91484535C5575577BF7598AE4F22E657F9BA8DE8F8"
JOB = ROOT / "output/sh2-hobilar/candidates/hobilar-knight-target-v2-20260923/job.json"
PHASES = (Fraction(0), Fraction(1, 2), Fraction(11, 12))
DIRECTIONS = (6, 7)
TIP_LOCAL = Vector((0, 0, 286.79254))
FLAG_EDGE_LOWER = 0
FLAG_EDGE_UPPER = 4
EDGE_ANCHOR_Z = 200.0
SHAFT_EDGES = {"baseline": (17, 4), "opposite-surface": (15, 6),
               "opposite-silhouette": (15, 6)}


def arguments() -> argparse.Namespace:
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--angle", type=float, default=62.0,
                        help="Lance elevation above horizontal, 55..70 degrees")
    parser.add_argument("--samples", type=int, default=16)
    parser.add_argument("--all-idle", action="store_true",
                        help="Render all 96 exact native idle sources as raw overlay input")
    parser.add_argument("--review-grid", action="store_true",
                        help="Render 8 facings at phase 0 plus all 12 phases of d06/d07 (30 images)")
    parser.add_argument("--edge-attached", action="store_true",
                        help="Attach the entire pennant root edge to the rear shaft below spearhead")
    parser.add_argument("--flag-gravity-blend", type=float, default=0.2,
                        help="Gravity bias after edge alignment, 0..1 (edge-attached mode only)")
    parser.add_argument("--cloth-drape", type=float, default=0.0,
                        help="Bend only free fabric toward vertical, 0..1; root edge stays pinned")
    parser.add_argument("--flag-roll-degrees", type=float, default=0.0,
                        help="Additional roll about attached shaft edge, -45..45 degrees")
    parser.add_argument("--flag-side", choices=tuple(SHAFT_EDGES), default="baseline",
                        help="Bounded proof only: baseline, opposite wood surface, or opposite visible cloth")
    parser.add_argument("--silhouette-roll-degrees", type=float, default=0.0,
                        help="Bounded opposite-silhouette proof: extra shaft-axis roll after gravity bias")
    return parser.parse_args(argv)


def pitch_spear(lance: list[bpy.types.Object], angle_degrees: float) -> dict:
    """Rotate only the rigid prop about its grip, preserving its original azimuth."""
    meshes = [obj for obj in lance if obj.type == "MESH"]
    if len(meshes) != 1:
        raise RuntimeError("Expected a single SH2 lance mesh")
    mesh = meshes[0]
    grip = mesh.matrix_world @ Vector((0, 0, 0))
    tip = mesh.matrix_world @ TIP_LOCAL
    axis = tip - grip
    heading = Vector((axis.x, axis.y, 0))
    if heading.length < 1e-5:
        raise RuntimeError("Cannot preserve the azimuth of a vertical donor spear")
    heading.normalize()
    radians = math.radians(angle_degrees)
    desired = axis.length * (heading * math.cos(radians) + Vector((0, 0, math.sin(radians))))
    rotation = axis.rotation_difference(desired)
    delta = Matrix.Translation(grip) @ rotation.to_matrix().to_4x4() @ Matrix.Translation(-grip)
    for obj in meshes:
        obj.matrix_world = delta @ obj.matrix_world
    bpy.context.view_layer.update()
    after_grip, after_tip = mesh.matrix_world @ Vector((0, 0, 0)), mesh.matrix_world @ TIP_LOCAL
    after_axis = after_tip - after_grip
    final_angle = math.degrees(math.atan2(after_axis.z, math.hypot(after_axis.x, after_axis.y)))
    hand_error = (after_grip - grip).length
    if hand_error > 0.05 or abs(final_angle - angle_degrees) > 0.05 or after_tip.z < 0:
        raise RuntimeError(f"Upright spear moved its grip or missed its angle: {hand_error}, {final_angle}")
    return {"angleBeforeDegrees": round(math.degrees(math.atan2(axis.z, math.hypot(axis.x, axis.y))), 5),
            "angleAfterDegrees": round(final_angle, 5),
            "rotationDegrees": round(math.degrees(rotation.angle), 5),
            "grip": [round(v, 5) for v in grip],
            "tipBefore": [round(v, 5) for v in tip],
            "tipAfter": [round(v, 5) for v in after_tip],
            "handError": round(hand_error, 5)}


def flag_root_edge(registration: FlagRegistration) -> tuple[Vector, Vector]:
    """Evaluate the donor's actual short cloth root edge at the current phase."""
    deps = bpy.context.evaluated_depsgraph_get()
    obj = registration.flag_mesh.evaluated_get(deps)
    mesh = obj.to_mesh()
    try:
        if len(mesh.vertices) != 22:
            raise RuntimeError("Changed donor pennant vertex count")
        return (obj.matrix_world @ mesh.vertices[FLAG_EDGE_LOWER].co,
                obj.matrix_world @ mesh.vertices[FLAG_EDGE_UPPER].co)
    finally:
        obj.to_mesh_clear()


def shaft_edge_anchor(lance: list[bpy.types.Object], side: str = "baseline") -> Vector:
    """Use a measured spear surface strip, not a floating centerline point."""
    mesh = next(obj for obj in lance if obj.type == "MESH")
    lower, upper = (mesh.data.vertices[index].co for index in SHAFT_EDGES[side])
    t = (EDGE_ANCHOR_Z - lower.z) / (upper.z - lower.z)
    if not 0 <= t <= 1:
        raise RuntimeError("Rear shaft edge does not span the flag tie position")
    surface = lower.lerp(upper, t)
    expected_y = (3.5, 5.5) if side == "baseline" else (-5.0, -2.0)
    if not (7.0 <= surface.x <= 8.5 and expected_y[0] <= surface.y <= expected_y[1]):
        raise RuntimeError(f"Unexpected rear-shaft surface: {list(surface)}")
    return surface


def shaft_surface_strip(registration: FlagRegistration,
                        side: str = "baseline") -> tuple[Vector, Vector, Vector]:
    """Actual rendered wood-shaft edge on the chosen side of the donor spear."""
    mesh = registration.lance_mesh
    edge_indices = SHAFT_EDGES[side]
    if not any(set(edge.vertices) == set(edge_indices) for edge in mesh.data.edges):
        raise RuntimeError(f"Donor {edge_indices} points no longer form a real wood-shaft mesh edge")
    lower, upper = (mesh.matrix_world @ mesh.data.vertices[index].co for index in edge_indices)
    strip = upper - lower
    if strip.length < 300:
        raise RuntimeError(f"Donor {edge_indices} wood-shaft surface strip changed")
    return lower, upper, strip.normalized()


def align_flag_edge(registration: FlagRegistration, flag: list[bpy.types.Object],
                    side: str = "baseline") -> dict:
    """Pin both ends of the fabric's 0→4 edge along the tilted spear shaft.

    FlagRegistration first translates its edge midpoint to the measured rear
    shaft surface. This rotates the edge about that midpoint to the spear axis,
    preserving the donor cloth deformation and letting the lengthwise fabric
    extend out from its attached edge.
    """
    lower, upper = flag_root_edge(registration)
    midpoint = (lower + upper) / 2
    edge = upper - lower
    _, _, shaft_axis = shaft_surface_strip(registration, side)
    rotation = edge.normalized().rotation_difference(shaft_axis)
    delta = Matrix.Translation(midpoint) @ rotation.to_matrix().to_4x4() @ Matrix.Translation(-midpoint)
    for obj in flag:
        obj.matrix_world = delta @ obj.matrix_world
    bpy.context.view_layer.update()
    after_lower, after_upper = flag_root_edge(registration)
    target = registration.lance_mesh.matrix_world @ registration.anchor_local
    edge_length = (after_upper - after_lower).length
    expected_lower = target - shaft_axis * edge_length / 2
    expected_upper = target + shaft_axis * edge_length / 2
    errors = ((after_lower - expected_lower).length, (after_upper - expected_upper).length)
    # The unscaled cloth edge is longer than the wood section remaining above
    # the tie. It is reduced to 65% next; segment bounds are checked after
    # that final scale in edge_contact_after_scale().
    if max(errors) > 0.05:
        raise RuntimeError(f"Cloth edge lost two-point shaft contact: {errors}")
    return {"rootEdgeLengthBeforeScale": edge_length,
            "rootEdgeAlignDegrees": math.degrees(rotation.angle),
            "clothEndpointErrorsBeforeScale": list(errors),
            "anchorLocal": list(registration.anchor_local)}


def edge_contact_after_scale(registration: FlagRegistration, require_wood_span: bool = True,
                             side: str = "baseline") -> dict:
    lower, upper = flag_root_edge(registration)
    strip_lower, strip_upper, axis = shaft_surface_strip(registration, side)
    target = registration.lance_mesh.matrix_world @ registration.anchor_local
    length = (upper - lower).length
    shaft_lower, shaft_upper = target - axis * length / 2, target + axis * length / 2
    errors = ((lower - shaft_lower).length, (upper - shaft_upper).length)
    if max(errors) > 0.05 or (require_wood_span and
                            ((shaft_lower - strip_lower).dot(axis) < 0 or
                             (strip_upper - shaft_upper).dot(axis) < 0)):
        raise RuntimeError(f"Scaled cloth edge detached from spear: {errors}")
    return {"clothLower": list(lower), "clothUpper": list(upper),
            "shaftLower": list(shaft_lower), "shaftUpper": list(shaft_upper),
            "endpointErrors": list(errors), "edgeLength": length,
            "woodStripLower": list(strip_lower), "woodStripUpper": list(strip_upper),
            "anchorWorld": list(target)}


def roll_flag_gravity(registration: FlagRegistration, flag: list[bpy.types.Object],
                      blend: float, extra_degrees: float,
                      side: str = "baseline", silhouette_roll_degrees: float = 0.0) -> dict:
    """Bias fabric toward gravity by rolling around the shaft, never peeling off its edge."""
    root, tip = registration._flag_root_tip()
    _, _, axis = shaft_surface_strip(registration, side)
    trailing = tip - root
    radial = trailing - axis * trailing.dot(axis)
    gravity = Vector((0, 0, -1))
    gravity_radial = gravity - axis * gravity.dot(axis)
    if radial.length < 1e-5 or gravity_radial.length < 1e-5:
        raise RuntimeError("Cannot determine cloth roll about the upright spear")
    radial.normalize()
    gravity_radial.normalize()
    desired = (radial * (1 - blend) + gravity_radial * blend).normalized()
    angle = math.atan2(axis.dot(radial.cross(desired)), radial.dot(desired))
    angle += math.radians(extra_degrees)
    if side == "opposite-silhouette":
        angle += math.radians(silhouette_roll_degrees)
    delta = Matrix.Translation(root) @ Matrix.Rotation(angle, 4, axis) @ Matrix.Translation(-root)
    for obj in flag:
        obj.matrix_world = delta @ obj.matrix_world
    bpy.context.view_layer.update()
    contact = edge_contact_after_scale(registration, require_wood_span=False, side=side)
    return {"gravityBlend": blend, "extraDegrees": extra_degrees,
            "oppositeSilhouetteRollDegrees": silhouette_roll_degrees if side == "opposite-silhouette" else 0,
            "rollDegrees": math.degrees(angle),
            "endpointErrors": contact["endpointErrors"]}


def bake_draped_flag(registration: FlagRegistration, amount: float,
                     side: str = "baseline") -> tuple[bpy.types.Object, dict]:
    """Bake donor skinned flutter, then bend only the free cloth toward gravity.

    Donor mesh columns at rest Y≈4,48,89,129 give a reliable longitudinal
    coordinate independent of phase. Smoothstep weighting is exactly zero at
    both front and back root-edge duplicates (0/4 and 20/19), so attachment
    and UV topology survive. The free edge reaches a same-length downward
    vector; intermediate columns preserve their animation residuals.
    """
    original = registration.flag_mesh
    deps = bpy.context.evaluated_depsgraph_get()
    evaluated = original.evaluated_get(deps)
    mesh = bpy.data.meshes.new_from_object(evaluated, preserve_all_data_layers=True, depsgraph=deps)
    if len(mesh.vertices) != 22 or len(mesh.polygons) != 18 or mesh.uv_layers.active is None:
        raise RuntimeError("Evaluated donor pennant topology/UV changed")
    baked = bpy.data.objects.new("HobilarIdleDrapedPennant", mesh)
    bpy.context.collection.objects.link(baked)
    baked.matrix_world = original.matrix_world.copy()
    before = [baked.matrix_world @ vertex.co for vertex in mesh.vertices]
    root = (before[0] + before[4]) / 2
    tip = (before[1] + before[3]) / 2
    current = tip - root
    length = current.length
    if length < 40:
        raise RuntimeError("Donor idle pennant free length unexpectedly short")
    target_direction = (current.normalized() * (1 - amount) +
                        Vector((0, 0, -1)) * amount).normalized()
    displacement = target_direction * length - current
    source_y = [vertex.co.y for vertex in original.data.vertices]
    root_y = (source_y[0] + source_y[4]) / 2
    tip_y = (source_y[1] + source_y[3]) / 2
    if not 115 <= tip_y - root_y <= 135:
        raise RuntimeError("Unexpected donor pennant rest-length columns")
    fixed = {0, 4, 19, 20}
    inverse = baked.matrix_world.inverted()
    for index, vertex in enumerate(mesh.vertices):
        t = min(1.0, max(0.0, (source_y[index] - root_y) / (tip_y - root_y)))
        weight = 0.0 if index in fixed else t * t * (3 - 2 * t)
        vertex.co = inverse @ (before[index] + displacement * weight)
    mesh.update()
    after = [baked.matrix_world @ vertex.co for vertex in mesh.vertices]
    area_ratios = []
    normal_dots = []
    for polygon in mesh.polygons:
        if len(polygon.vertices) != 3:
            raise RuntimeError("Pennant triangulation changed")
        indices = list(polygon.vertices)
        old_cross = (before[indices[1]] - before[indices[0]]).cross(
            before[indices[2]] - before[indices[0]])
        new_cross = (after[indices[1]] - after[indices[0]]).cross(
            after[indices[2]] - after[indices[0]])
        if old_cross.length < 1e-4 or new_cross.length < 1e-4:
            raise RuntimeError("Draped pennant contains a collapsed triangle")
        area_ratios.append(new_cross.length / old_cross.length)
        normal_dots.append(old_cross.normalized().dot(new_cross.normalized()))
    edge_ratios = []
    for edge in mesh.edges:
        a, b = edge.vertices
        old_length = (before[a] - before[b]).length
        new_length = (after[a] - after[b]).length
        if old_length > 1e-4:
            edge_ratios.append(new_length / old_length)
    pinned_error = max((after[index] - before[index]).length for index in fixed)
    duplicate_error = max((after[a] - after[b]).length for a, b in ((0, 20), (4, 19)))
    contact = edge_contact_after_scale(registration, side=side)
    shaft_error = max((after[index] - Vector(contact[target])).length
                      for index, target in ((0, "shaftLower"), (20, "shaftLower"),
                                            (4, "shaftUpper"), (19, "shaftUpper")))
    if pinned_error > 0.0001 or duplicate_error > 0.0001 or shaft_error > 0.05:
        raise RuntimeError(f"Draped cloth lost front/back root pin: {pinned_error}, "
                           f"{duplicate_error}, {shaft_error}")
    if min(point.z for point in after) < -0.05:
        raise RuntimeError("Draped pennant passes below ground")
    original.hide_render = True
    return baked, {"amount": amount, "currentTip": list(tip),
                   "drapedTip": list((after[1] + after[3]) / 2),
                   "root": list(root), "rootEdgePinnedVertexIds": sorted(fixed),
                   "maxPinnedVertexDisplacement": pinned_error,
                   "maxFrontBackRootDuplicateError": duplicate_error,
                   "maxActualShaftContactError": shaft_error,
                   "triangleAreaRatioRange": [min(area_ratios), max(area_ratios)],
                   "faceNormalDotRange": [min(normal_dots), max(normal_dots)],
                   "edgeLengthRatioRange": [min(edge_ratios), max(edge_ratios)],
                   "vertices": len(mesh.vertices), "faces": len(mesh.polygons),
                   "uvLoopCount": len(mesh.uv_layers.active.data)}


def flag_outward_side_metric(registration: FlagRegistration, baked_flag: bpy.types.Object,
                             side: str) -> dict:
    """Measure hanging cloth against the chosen actual wood face, not camera pixels."""
    opposite = "baseline" if side != "baseline" else "opposite-surface"
    current_local = shaft_edge_anchor([registration.lance_mesh], side)
    opposite_local = shaft_edge_anchor([registration.lance_mesh], opposite)
    current = registration.lance_mesh.matrix_world @ current_local
    other = registration.lance_mesh.matrix_world @ opposite_local
    shaft_center = (current + other) / 2
    outward = (current - shaft_center).normalized()
    _, _, axis = shaft_surface_strip(registration, side)
    root = sum((baked_flag.matrix_world @ baked_flag.data.vertices[i].co
                for i in (0, 4)), Vector()) / 2
    tip = sum((baked_flag.matrix_world @ baked_flag.data.vertices[i].co
               for i in (1, 3)), Vector()) / 2
    free = tip - root
    radial = free - axis * free.dot(axis)
    signed = radial.dot(outward)
    if side == "opposite-surface" and signed <= 0.5:
        raise RuntimeError(f"Cloth does not hang outward from {side} wood face: {signed}")
    return {"shaftCenterWorld": list(shaft_center), "outwardWorld": list(outward),
            "freeClothWorld": list(free), "radialOutwardDot": signed,
            "radialOutwardNormalized": signed / max(radial.length, 1e-7)}


def verify_sources() -> tuple[dict, dict, dict]:
    if target.sha256(JOB).lower() != FROZEN_JOB_SHA256.lower():
        raise ValueError("Frozen v2 job changed")
    job = json.loads(JOB.read_text(encoding="utf-8"))
    if job.get("schema") != "hobilar-knight-target-job-v1" or job.get("targetSlots") != 2080:
        raise ValueError("Unexpected v2 job")
    for name, digest in job["codeHashes"].items():
        if target.sha256(ROOT / name).lower() != digest.lower():
            raise ValueError(f"Frozen renderer changed: {name}")
    for name, entry in job["sourceHashes"].items():
        if target.sha256(Path(entry["path"])).lower() != entry["sha256"].lower():
            raise ValueError(f"Frozen source changed: {name}")
    plan = json.loads(Path(job["plan"]).read_text(encoding="utf-8"))
    if len(plan["records"]) != 2080 or plan.get("schema") != "hobilar-knight-target-plan-v1":
        raise ValueError("Unexpected exact Knight target plan")
    batch = json.loads(Path(plan["sourcePaths"]["donorBatchPlan"]).read_text(encoding="utf-8"))
    action = next(row for row in batch["actions"] if row["name"] == "lc_idle_1")
    return job, plan, action


def compose_sheet(out: Path, rows: list[dict]) -> tuple[Path, list[dict]]:
    user_site = site.getusersitepackages()
    if user_site not in sys.path:
        sys.path.append(user_site)
    from PIL import Image, ImageDraw, ImageFont  # type: ignore

    images = []
    for row in rows:
        installed = Image.open(Path(row["installedColor"])).convert("RGBA")
        changed = Image.open(out / row["candidateColor"]).convert("RGBA")
        mask = Image.open(out / row["candidateMask"]).convert("RGBA")
        ibox, cbox, mbox = (image.getchannel("A").getbbox() for image in (installed, changed, mask))
        if not ibox or not cbox or not mbox:
            raise RuntimeError(f"Blank installed/candidate/mask image: {row['renderKey']}")
        mask_pixels = sum(1 for value in mask.getchannel("R").getdata() if value >= 100)
        if mask_pixels < 100:
            raise RuntimeError(f"Missing Hobilar team-mask pixels: {row['renderKey']}")
        row["candidateMaskRedPixels"] = mask_pixels
        row["installedAlphaBox"] = list(ibox)
        row["candidateAlphaBox"] = list(cbox)
        images.append((installed, changed))
    all_boxes = [box for row in rows for box in (row["installedAlphaBox"], row["candidateAlphaBox"])]
    crop = (max(0, min(box[0] for box in all_boxes) - 8),
            max(0, min(box[1] for box in all_boxes) - 8),
            min(512, max(box[2] for box in all_boxes) + 8),
            min(512, max(box[3] for box in all_boxes) + 8))
    cell_w, cell_h = crop[2] - crop[0], crop[3] - crop[1]
    pad_x, pad_y = 28, 32
    sheet = Image.new("RGB", (pad_x + 3 * cell_w, pad_y + 4 * (cell_h + 22)), (50, 52, 55))
    draw = ImageDraw.Draw(sheet)
    font = ImageFont.load_default()
    for index, (row, pair) in enumerate(zip(rows, images)):
        direction_index = DIRECTIONS.index(row["direction"])
        phase_index = PHASES.index(Fraction(*row["phase"]))
        for variant_index, image in enumerate(pair):
            x = pad_x + phase_index * cell_w
            y = pad_y + (direction_index * 2 + variant_index) * (cell_h + 22)
            tile = Image.new("RGBA", (cell_w, cell_h), (75, 77, 80, 255))
            tile.alpha_composite(image.crop(crop))
            sheet.paste(tile.convert("RGB"), (x, y + 22))
            label = "installed" if variant_index == 0 else f"upright {row['angleAfterDegrees']:.0f}°"
            draw.text((x + 4, y + 3), f"d{row['direction']:02d}  {label}", fill="white", font=font)
    for index, phase in enumerate(PHASES):
        draw.text((pad_x + index * cell_w + 4, 6), f"exact idle phase {phase}", fill="white", font=font)
    path = out / "idle-spear-side-by-side.png"
    sheet.save(path)
    return path, rows


def compose_flag_closeup(out: Path, rows: list[dict], markers: bool) -> Path:
    """Mark both *measured* cloth-edge/shaft endpoint pairs for human review."""
    user_site = site.getusersitepackages()
    if user_site not in sys.path:
        sys.path.append(user_site)
    from PIL import Image, ImageDraw, ImageFont  # type: ignore

    selected = [next(row for row in rows if row["direction"] == direction and
                     Fraction(*row["phase"]) == 0) for direction in DIRECTIONS]
    magnification = 4
    tiles = []
    for row in selected:
        points = row["flagContactPixels"]
        flag_bounds = row["flagProjectedBoundsPixels"]
        all_x = [point[0] for point in points.values()] + [flag_bounds[0], flag_bounds[2]]
        all_y = [point[1] for point in points.values()] + [flag_bounds[1], flag_bounds[3]]
        crop = (max(0, math.floor(min(all_x) - 18)),
                max(0, math.floor(min(all_y) - 18)),
                min(512, math.ceil(max(all_x) + 18)),
                min(512, math.ceil(max(all_y) + 18)))
        image = Image.open(out / row["candidateColor"]).convert("RGBA")
        zoom = image.crop(crop).resize(((crop[2] - crop[0]) * magnification,
                                        (crop[3] - crop[1]) * magnification),
                                       Image.Resampling.NEAREST)
        tile = Image.new("RGBA", zoom.size, (71, 73, 77, 255))
        tile.alpha_composite(zoom)
        if markers:
            draw = ImageDraw.Draw(tile)
            for name, color, radius in (("shaftLower", (255, 204, 36), 10),
                                         ("shaftUpper", (255, 204, 36), 10),
                                         ("clothLower", (48, 236, 230), 4),
                                         ("clothUpper", (48, 236, 230), 4)):
                x = round((points[name][0] - crop[0]) * magnification)
                y = round((points[name][1] - crop[1]) * magnification)
                draw.ellipse((x - radius, y - radius, x + radius, y + radius),
                             outline=color, width=3)
        tiles.append(tile.convert("RGB"))
    width = max(tile.width for tile in tiles)
    height = max(tile.height for tile in tiles)
    sheet = Image.new("RGB", (width * 2 + 20, height + 54), (46, 48, 51))
    draw = ImageDraw.Draw(sheet)
    font = ImageFont.load_default()
    if markers:
        draw.text((8, 6), "Gold: rear shaft contact | Cyan: actual cloth edge verts 0/4",
                  fill="white", font=font)
        draw.text((8, 21), "Both endpoint pairs overlap by < 0.05 donor units; 4x nearest-neighbor zoom",
                  fill="white", font=font)
    else:
        draw.text((8, 6), "Unmarked pennant silhouette, exact donor idle phase 0",
                  fill="white", font=font)
        draw.text((8, 21), "4x nearest-neighbor zoom; original white cloth and cross mask",
                  fill="white", font=font)
    for index, tile in enumerate(tiles):
        x = 10 + index * width
        sheet.paste(tile, (x, 50))
        draw.text((x + 4, 37), f"d{selected[index]['direction']:02d}, exact idle phase 0",
                  fill="white", font=font)
    path = out / ("flag-edge-contact-closeup.png" if markers else
                  "flag-silhouette-closeup.png")
    sheet.save(path)
    return path


def compose_review_grids(out: Path, rows: list[dict]) -> tuple[Path, Path, Path]:
    user_site = site.getusersitepackages()
    if user_site not in sys.path:
        sys.path.append(user_site)
    from PIL import Image, ImageDraw, ImageFont  # type: ignore

    font = ImageFont.load_default()
    facing = [next(row for row in rows if row["direction"] == direction and
                   Fraction(*row["phase"]) == 0) for direction in range(8)]
    phase_strips = {
        direction: sorted((row for row in rows if row["direction"] == direction),
                          key=lambda row: Fraction(*row["phase"]))
        for direction in (6, 7)}
    if any(len(strip) != 12 for strip in phase_strips.values()) or len(rows) != 30:
        raise RuntimeError("Review grid must be eight facings plus 12 d06/d07 phases")

    def build(selected: list[dict], columns: int, name: str, heading: str) -> Path:
        images = [Image.open(out / row["candidateColor"]).convert("RGBA") for row in selected]
        boxes = [image.getchannel("A").getbbox() for image in images]
        if any(box is None for box in boxes):
            raise RuntimeError("Blank pose in review grid")
        crop = (max(0, min(box[0] for box in boxes) - 10),
                max(0, min(box[1] for box in boxes) - 10),
                min(512, max(box[2] for box in boxes) + 10),
                min(512, max(box[3] for box in boxes) + 10))
        width, height = crop[2] - crop[0], crop[3] - crop[1]
        count_rows = math.ceil(len(selected) / columns)
        sheet = Image.new("RGB", (columns * width + 20, count_rows * (height + 22) + 32),
                          (47, 49, 52))
        draw = ImageDraw.Draw(sheet)
        draw.text((10, 8), heading, fill="white", font=font)
        for index, (row, image) in enumerate(zip(selected, images)):
            x, y = 10 + (index % columns) * width, 32 + (index // columns) * (height + 22)
            tile = Image.new("RGBA", (width, height), (73, 75, 78, 255))
            tile.alpha_composite(image.crop(crop))
            sheet.paste(tile.convert("RGB"), (x, y + 22))
            draw.text((x + 3, y + 3), f"d{row['direction']:02d}  p{Fraction(*row['phase'])}",
                      fill="white", font=font)
        path = out / name
        sheet.save(path)
        return path

    return (build(facing, 4, "idle-eight-facing.png", "Upright Hobilar idle, all 8 world facings"),
            build(phase_strips[6], 4, "idle-d06-twelve-phase.png", "d06 exact native idle loop"),
            build(phase_strips[7], 4, "idle-d07-twelve-phase.png", "d07 exact native idle loop"))


def compose_team_closeup(out: Path, rows: list[dict]) -> Path:
    """Diagnostic red/blue team tint on the real raw mask, clearly labeled approximate."""
    user_site = site.getusersitepackages()
    if user_site not in sys.path:
        sys.path.append(user_site)
    from PIL import Image, ImageDraw, ImageFont  # type: ignore
    import numpy as np  # type: ignore

    chosen = [next(row for row in rows if row["direction"] == direction and
                   Fraction(*row["phase"]) == 0) for direction in (6, 7)]
    panels = []
    for row in chosen:
        bounds = row["flagProjectedBoundsPixels"]
        crop = (max(0, math.floor(bounds[0] - 12)), max(0, math.floor(bounds[1] - 12)),
                min(512, math.ceil(bounds[2] + 12)), min(512, math.ceil(bounds[3] + 12)))
        neutral = Image.open(out / row["candidateColor"]).convert("RGBA").crop(crop)
        team_mask = Image.open(out / row["candidateMask"]).convert("RGBA").crop(crop)
        base_pixels = np.array(neutral, dtype=np.float32)
        selected = np.array(team_mask, dtype=np.float32)[:, :, 0:1] / 255.0
        for label, shade in (("neutral", None), ("red approx", (0.90, 0.28, 0.24)),
                             ("blue approx", (0.29, 0.49, 0.90))):
            if shade is None:
                result = neutral
            else:
                tinted = base_pixels.copy()
                colored = base_pixels[:, :, :3] * np.array(shade, dtype=np.float32)
                tinted[:, :, :3] = base_pixels[:, :, :3] * (1 - selected) + colored * selected
                result = Image.fromarray(np.clip(np.rint(tinted), 0, 255).astype(np.uint8), "RGBA")
            panels.append((row["direction"], label,
                           result.resize((result.width * 5, result.height * 5),
                                         Image.Resampling.NEAREST)))
    width = max(panel.width for _, _, panel in panels)
    height = max(panel.height for _, _, panel in panels)
    sheet = Image.new("RGB", (3 * width + 20, 2 * (height + 20) + 46), (47, 49, 52))
    draw = ImageDraw.Draw(sheet)
    font = ImageFont.load_default()
    draw.text((8, 8), "Real neutral art/mask; red/blue are approximate DE team-color previews",
              fill="white", font=font)
    for index, (direction, label, panel) in enumerate(panels):
        x, y = 10 + (index % 3) * width, 46 + (index // 3) * (height + 20)
        tile = Image.new("RGBA", panel.size, (73, 75, 78, 255))
        tile.alpha_composite(panel)
        sheet.paste(tile.convert("RGB"), (x, y + 20))
        draw.text((x + 3, y + 3), f"d{direction:02d} {label}", fill="white", font=font)
    path = out / "flag-team-closeup.png"
    sheet.save(path)
    return path


def main() -> None:
    opt = arguments()
    out = opt.out.resolve()
    allowed = (ROOT / "output/sh2-hobilar").resolve()
    if opt.all_idle and opt.review_grid:
        raise ValueError("Choose full overlay or bounded review grid, not both")
    prefix = ("idle-spear-overlay-" if opt.all_idle else
              "idle-spear-grid-" if opt.review_grid else "idle-spear-proof-")
    if not out.is_relative_to(allowed) or not out.name.startswith(prefix):
        raise ValueError(f"Use a fresh output/sh2-hobilar/{prefix}* directory")
    if out.exists():
        raise FileExistsError(out)
    if not 55 <= opt.angle <= 70 or not 8 <= opt.samples <= 64:
        raise ValueError("Angle must be 55..70 degrees and Cycles samples 8..64")
    if base.game_running():
        raise RuntimeError("SHCDE is running; refusing offline idle-spear render")
    job, plan, action = verify_sources()
    if not 0 <= opt.flag_gravity_blend <= 1:
        raise ValueError("Edge-attached gravity blend must be 0..1")
    if not 0 <= opt.cloth_drape <= 1 or (opt.cloth_drape > 0 and not opt.edge_attached):
        raise ValueError("Free-cloth drape must be 0..1 and requires edge attachment")
    if not -45 <= opt.flag_roll_degrees <= 45:
        raise ValueError("Additional flag roll must stay within -45..45 degrees")
    if opt.flag_side != "baseline" and not opt.edge_attached:
        raise ValueError("Opposite-side proof requires an attached real wood-shaft edge")
    if not -180 <= opt.silhouette_roll_degrees <= 180 or (opt.flag_side != "opposite-silhouette" and
                                                          opt.silhouette_roll_degrees != 0):
        raise ValueError("Silhouette roll is only for bounded opposite-silhouette proofs")
    if opt.all_idle and (opt.flag_side not in ("baseline", "opposite-surface") or
                         opt.silhouette_roll_degrees != 0 or
                         opt.angle != 62 or
                         opt.samples != job["settings"]["cyclesSamples"] or
                         not opt.edge_attached or opt.flag_gravity_blend != 0.7 or
                         opt.cloth_drape != 0.55 or opt.flag_roll_degrees != 20):
        raise ValueError("Full idle overlay is pinned to edge attachment, 62 degrees, "
                         "64 samples, gravity 0.7, drape 0.55, roll +20")
    idle_records = {record["renderKey"]: record for record in plan["records"]
                    if record["donorClip"] == "lc_idle_1"}
    if len(idle_records) != 96:
        raise RuntimeError("Frozen plan must have exactly 96 unique idle source keys")
    phases = tuple(sorted({target.exact_fraction(record) for record in idle_records.values()})) \
        if opt.all_idle or opt.review_grid else PHASES
    directions = tuple(range(8)) if opt.all_idle or opt.review_grid else DIRECTIONS
    if (opt.all_idle or opt.review_grid) and (len(phases) != 12 or any(
            sum(record["donorDirection"] == direction for record in idle_records.values()) != 12
            for direction in directions)):
        raise RuntimeError("Frozen idle phase/facing grid is not 8 × 12")
    if str(motion.ADDON) not in sys.path:
        sys.path.insert(0, str(motion.ADDON))
    import io_scene_gr2  # type: ignore
    io_scene_gr2.register()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    camera = sample.setup_camera(target.camera_settings(plan))
    proof.configure_cycles(opt.samples)
    proof.scene_lighting()
    lights = [bpy.data.objects[name] for name in ("HobilarKey", "HobilarFill")]
    bpy.context.view_layer.update()
    bases = {obj.name: obj.matrix_world.copy() for obj in [camera] + lights}
    files, geometry = plan["donorFiles"]["lc_idle_1"], plan["geometry"]
    rider = motion.import_gr2(Path(geometry["rider"]["path"]), Path(files["rider"]["path"]))
    horse = motion.import_gr2(Path(geometry["horse"]["path"]), Path(files["horse"]["path"]))
    flag = motion.import_gr2(Path(files["flag"]["path"]))
    lance = motion.import_gr2(Path(geometry["lance"]["path"]))
    shield = motion.import_gr2(Path(geometry["shield"]["path"]))
    groups = {"rider": rider, "horse": horse, "flag": flag, "lance": lance, "shield": shield}
    rig = motion.rig_of(rider, "rider")
    timelines = {"rider": sample.assign_action(rig, repeats=2),
                 "horse": sample.assign_action(motion.rig_of(horse, "horse"),
                                                freeze="freeze" in action["horseTiming"]),
                 "flag": sample.assign_action(motion.rig_of(flag, "flag"))}
    art.taper_boots(next(obj for obj in rider if obj.type == "MESH"), job["settings"]["bootScale"])
    for group in (rider, horse):
        for obj in group:
            if obj.type == "MESH":
                art.smooth_mesh(obj, job["settings"]["smoothFactor"])
    bpy.context.scene.frame_set(1)
    hobilar_mount.mount(rig, shield, "Bip01 L Forearm", "X", log=lambda _: None)
    mount_lance_forward(rig, lance)
    lance_bases = {obj.name: obj.matrix_basis.copy() for obj in lance if obj.type == "MESH"}
    edge_anchor = shaft_edge_anchor(lance, opt.flag_side) if opt.edge_attached else None
    registration = FlagRegistration(
        flag, lance, anchor_local=edge_anchor if opt.edge_attached else
        Vector(job["settings"]["flagAnchorLanceLocal"]))
    texture = Path(job["sourceHashes"]["neutralDiffuse"]["path"])
    cross = Path(job["sourceHashes"]["frontCrossUvMask"]["path"])
    proof.set_neutral_materials(groups, texture, cross)
    target.apply_shield_material_policy(groups, job, "beauty")
    art.set_white_flag(flag)
    beauty = base.snapshot_materials(groups)
    proof.set_mask_materials(groups, cross)
    target.apply_shield_material_policy(groups, job, "mask")
    art.select_flag_cross(flag, Path(job["sourceHashes"]["flagCrossUvMask"]["path"]))
    masks = base.snapshot_materials(groups)
    scene = bpy.context.scene
    out.mkdir(parents=True)
    if opt.all_idle:
        for child in ("raw/color", "raw/mask", "raw/shadow", "raw/meta"):
            (out / child).mkdir(parents=True, exist_ok=True)
    rows = []
    for direction in directions:
        orbit = Matrix.Rotation(math.radians(plan["camera"]["turntableDegrees"][direction]), 4, "Z")
        for obj in [camera] + lights:
            obj.matrix_world = orbit @ bases[obj.name]
        bpy.context.view_layer.update()
        selected_phases = phases if opt.all_idle or direction in DIRECTIONS \
            else (Fraction(0),)
        for fraction in selected_phases:
            if base.game_running():
                raise RuntimeError("SHCDE started; stopping offline idle-spear render")
            record = next((entry for entry in plan["records"]
                           if entry["donorClip"] == "lc_idle_1" and
                           entry["donorDirection"] == direction and
                           target.exact_fraction(entry) == fraction and
                           "x" not in entry["sprite"]), None)
            if record is None:
                raise RuntimeError(f"No exact native idle record for d{direction} at {fraction}")
            for obj in lance:
                if obj.type == "MESH":
                    obj.matrix_basis = lance_bases[obj.name].copy()
            timeline = Fraction(1) + 100 * fraction
            whole = timeline.numerator // timeline.denominator
            scene.frame_set(whole, subframe=float(timeline - whole))
            pitch = pitch_spear(lance, opt.angle)
            pennant = registration.align_current_frame(rotate_trailing=False)
            if pennant["rootError"] > 0.05:
                raise RuntimeError(f"Detached pennant: d{direction} {fraction}")
            edge_alignment = align_flag_edge(registration, flag, opt.flag_side) if opt.edge_attached else None
            hang = (roll_flag_gravity(registration, flag, opt.flag_gravity_blend,
                                     opt.flag_roll_degrees, opt.flag_side,
                                     opt.silhouette_roll_degrees)
                    if opt.edge_attached else
                    art.hang_flag(registration, flag, job["settings"]["flagGravityBlend"]))
            root = registration.lance_mesh.matrix_world @ registration.anchor_local
            scale = Matrix.Translation(root) @ Matrix.Scale(job["settings"]["pennantScale"], 4) @ Matrix.Translation(-root)
            for obj in flag:
                obj.matrix_world = scale @ obj.matrix_world
            bpy.context.view_layer.update()
            placed_root, _ = registration._flag_root_tip()
            root_error = (placed_root - root).length
            if root_error > 0.05:
                raise RuntimeError(f"Scaled pennant detached: d{direction} {fraction}")
            edge_contact = edge_contact_after_scale(registration, side=opt.flag_side) if opt.edge_attached else None
            baked_flag, drape = (bake_draped_flag(registration, opt.cloth_drape, opt.flag_side)
                                 if opt.cloth_drape > 0 else (None, None))
            side_metric = (flag_outward_side_metric(registration, baked_flag, opt.flag_side)
                           if baked_flag and opt.edge_attached else None)
            pivot = world_to_camera_view(scene, camera, Vector(record["groundAnchorWorld"]))
            expected = record["groundPivotBottomOriginNormalized"]
            if abs(pivot.x - expected[0]) > 1e-5 or abs(pivot.y - expected[1]) > 1e-5:
                raise RuntimeError(f"Ground pivot shifted: d{direction} {fraction}")
            visible_groups = {**groups, "flag": [baked_flag] if baked_flag else groups["flag"]}
            visible = [obj for group in visible_groups.values() for obj in group]
            projected = [world_to_camera_view(scene, camera, point)
                         for point in motion.mesh_vertices(visible)]
            limits = [[min(p.x for p in projected), min(p.y for p in projected)],
                      [max(p.x for p in projected), max(p.y for p in projected)]]
            if any(value <= 0 or value >= 1 for pair in limits for value in pair):
                raise RuntimeError(f"Canvas clipping: d{direction} {fraction}: {limits}")
            rendered_flag = [baked_flag] if baked_flag else flag
            flag_min_z = min(point.z for point in motion.mesh_vertices(rendered_flag))
            if flag_min_z < -0.05:
                raise RuntimeError(f"Pennant clips ground: d{direction} {fraction}: {flag_min_z}")
            flag_bounds_pixels = None
            flag_contact_pixels = None
            if edge_contact:
                flag_projected = [world_to_camera_view(scene, camera, point)
                                  for point in motion.mesh_vertices(rendered_flag)]
                flag_bounds_pixels = [min(point.x for point in flag_projected) * 512,
                                      (1 - max(point.y for point in flag_projected)) * 512,
                                      max(point.x for point in flag_projected) * 512,
                                      (1 - min(point.y for point in flag_projected)) * 512]
                flag_contact_pixels = {}
                for name in ("clothLower", "clothUpper", "shaftLower", "shaftUpper"):
                    point = world_to_camera_view(scene, camera, Vector(edge_contact[name]))
                    flag_contact_pixels[name] = [point.x * 512, (1 - point.y) * 512]
            key = record["renderKey"]
            raw = JOB.parent / "raw"
            meta = json.loads((raw / "meta" / f"{key}.json").read_text(encoding="utf-8"))
            original_shadow = json.loads((raw / "shadow" / f"{key}.json").read_text(encoding="utf-8"))
            shadow = base.projected_shadow_triangles(groups, camera, plan["camera"]["canvasPixels"], direction)
            if shadow != original_shadow["triangles"]:
                raise RuntimeError(f"Unchanged rider/horse/shield shadow differs: {key}")
            if opt.all_idle:
                color = out / "raw/color" / f"{key}.png"
                mask = out / "raw/mask" / f"{key}_m.png"
            else:
                color, mask = out / f"{key}-upright.png", out / f"{key}-upright-mask.png"
            base.restore_materials(groups, beauty)
            if baked_flag:
                baked_flag.data.materials.clear()
                baked_flag.data.materials.append(beauty[registration.flag_mesh.name][0][0])
                for polygon in baked_flag.data.polygons:
                    polygon.material_index = 0
            scene.view_settings.view_transform, scene.view_settings.look = "Standard", job["settings"]["look"]
            base.render_png(color)
            base.restore_materials(groups, masks)
            if baked_flag:
                baked_flag.data.materials.clear()
                baked_flag.data.materials.append(masks[registration.flag_mesh.name][0][0])
            scene.view_settings.view_transform, scene.view_settings.look = "Raw", "None"
            base.render_png(mask)
            if baked_flag:
                registration.flag_mesh.hide_render = False
                mesh = baked_flag.data
                bpy.data.objects.remove(baked_flag, do_unlink=True)
                bpy.data.meshes.remove(mesh)
            row = {"renderKey": key, "nativeSprite": record["sprite"],
                         "direction": direction, "phase": [fraction.numerator, fraction.denominator],
                         "installedColor": str(raw / meta["outputs"]["color"]["file"]),
                         "installedColorSha256": meta["outputs"]["color"]["sha256"],
                         "candidateColor": str(color.relative_to(out)),
                         "candidateColorSha256": target.sha256(color),
                         "candidateMask": str(mask.relative_to(out)),
                         "candidateMaskSha256": target.sha256(mask),
                         "angleAfterDegrees": pitch["angleAfterDegrees"],
                         "spear": pitch, "pennantRootError": root_error,
                         "flagMinWorldZ": flag_min_z, "projectedBounds": limits,
                         "pivot": [pivot.x, pivot.y],
                         "shadowTrianglesUnchanged": len(shadow),
                         "flagHang": hang, "flagEdgeAlignment": edge_alignment,
                         "flagEdgeContact": edge_contact,
                         "freeClothDrape": drape,
                         "flagOutwardSide": side_metric,
                         "flagProjectedBoundsPixels": flag_bounds_pixels,
                         "flagContactPixels": flag_contact_pixels}
            rows.append(row)
            if opt.all_idle:
                frozen_shadow = raw / "shadow" / f"{key}.json"
                shadow_path = out / "raw/shadow" / f"{key}.json"
                shutil.copyfile(frozen_shadow, shadow_path)
                if target.sha256(shadow_path) != meta["outputs"]["shadow"]["sha256"]:
                    raise RuntimeError(f"Frozen shadow SHA changed during copy: {key}")
                aliases = [item["sprite"] for item in plan["records"] if item["renderKey"] == key]
                raw_meta = {"schema": "hobilar-idle-spear-raw-v1", "key": key,
                            "sourceKey": key, "baseJobSha256": FROZEN_JOB_SHA256.lower(),
                            "pixelsPerUnit": job["settings"]["pixelsPerUnit"],
                            "nativeAliases": aliases, "donorClip": "lc_idle_1",
                            "donorDirection": direction,
                            "targetPhaseFraction": record["targetPhaseFraction"],
                            "sourceFrames": record["sourceFrames"],
                            "pivotBottomOrigin": [pivot.x, pivot.y],
                            "shadowGroups": ["rider", "horse", "shield"],
                            "shadowTriangleCount": len(shadow),
                            "spear": pitch, "pennantRootError": root_error,
                            "flagEdgeContact": edge_contact,
                            "freeClothDrape": drape,
                            "flagOutwardSide": side_metric,
                            "flagMinWorldZ": flag_min_z, "projectedBounds": limits,
                            "frozenRawMetaSha256": target.sha256(raw / "meta" / f"{key}.json"),
                            "outputs": {
                                "color": {"file": str(color.relative_to(out / "raw")),
                                          "sha256": target.sha256(color)},
                                "mask": {"file": str(mask.relative_to(out / "raw")),
                                         "sha256": target.sha256(mask)},
                                "shadow": {"file": str(shadow_path.relative_to(out / "raw")),
                                           "sha256": target.sha256(shadow_path)}}}
                (out / "raw/meta" / f"{key}.json").write_text(
                    json.dumps(raw_meta, indent=2) + "\n", encoding="utf-8")
            print(f"HOBILAR_IDLE_SPEAR_PROOF={key}", flush=True)
    phase_sheets: list[Path] = []
    if opt.all_idle:
        if len(rows) != 96 or len({row["renderKey"] for row in rows}) != 96:
            raise RuntimeError("Full idle source count changed")
        sheet_rows = [row for row in rows if row["direction"] in DIRECTIONS and
                      Fraction(*row["phase"]) in PHASES]
        sheet, _ = compose_sheet(out, sheet_rows)
    elif opt.review_grid:
        sheet, *phase_sheets = compose_review_grids(out, rows)
    else:
        sheet, rows = compose_sheet(out, rows)
    closeup = compose_flag_closeup(out, rows, True) if opt.edge_attached else None
    silhouette = compose_flag_closeup(out, rows, False) if opt.edge_attached else None
    team_closeup = compose_team_closeup(out, rows) if opt.edge_attached else None
    manifest = {"schema": "hobilar-idle-spear-proof-v1",
                "status": "offline candidate only; no world atlas, runtime or game change",
                "frozenJob": str(JOB), "frozenJobSha256": FROZEN_JOB_SHA256,
                "angleDegrees": opt.angle, "samples": opt.samples,
                "edgeAttached": opt.edge_attached,
                "flagSide": opt.flag_side,
                "silhouetteRollDegrees": opt.silhouette_roll_degrees,
                "flagGravityBlend": opt.flag_gravity_blend if opt.edge_attached else
                job["settings"]["flagGravityBlend"],
                "clothDrape": opt.cloth_drape,
                "flagRollDegrees": opt.flag_roll_degrees,
                "cameraElevationDegrees": plan["camera"]["cameraElevationDegrees"],
                "pixelsPerUnit": job["settings"]["pixelsPerUnit"],
                "allIdle": opt.all_idle, "reviewGrid": opt.review_grid,
                "directions": list(directions),
                "phases": [[p.numerator, p.denominator] for p in phases],
                "contactSheet": sheet.name, "contactSheetSha256": target.sha256(sheet),
                "flagContactCloseup": closeup.name if closeup else None,
                "flagContactCloseupSha256": target.sha256(closeup) if closeup else None,
                "flagSilhouetteCloseup": silhouette.name if silhouette else None,
                "flagSilhouetteCloseupSha256": target.sha256(silhouette) if silhouette else None,
                "flagTeamCloseup": team_closeup.name if team_closeup else None,
                "flagTeamCloseupSha256": target.sha256(team_closeup) if team_closeup else None,
                "phaseSheets": [{"file": path.name, "sha256": target.sha256(path)}
                                for path in phase_sheets],
                "rows": rows}
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print("HOBILAR_IDLE_SPEAR_SHEET=" + str(sheet), flush=True)


if __name__ == "__main__":
    main()
