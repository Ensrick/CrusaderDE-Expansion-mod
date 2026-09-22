"""Make anchored sprite review sheets/GIFs from a completed Ranger frame export.

This never renders a model, launches the game, or edits input assets. GIFs are
illustrative offline sequences, not captured game playback. Default timing is
100ms/sample; optional native-counter timing requires an explicitly assumed Hz
and, for walking, a constant assumed movement-step interval.
"""
from pathlib import Path
import argparse
import hashlib
import json
import math
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent
BACKGROUND = (104, 110, 89)
RED = (.8, .109, .219)  # Measured native palette; mask red controls team tint.
TRACKS = ("melee_smooth_primary", "melee_smooth_alternate", "walk_smooth", "death_native")
EXPECTED = {"melee_smooth_primary": 24, "melee_smooth_alternate": 24, "walk_smooth": 16, "death_native": 24}
UPDATES = {"melee_smooth_primary": [2] * 24, "melee_smooth_alternate": [1] * 24,
           "death_native": [3] * 23 + [12]}


def font(size, bold=False):
    path = Path("C:/Windows/Fonts") / ("segoeuib.ttf" if bold else "segoeui.ttf")
    return ImageFont.truetype(str(path), size) if path.exists() else ImageFont.load_default()


def native_updates(track, walk_step_updates=None, alternate_recovery='carrier'):
    """Audited action clocks; walking is an explicitly supplied constant-step model."""
    if track == "walk_smooth":
        if walk_step_updates is None or walk_step_updates < 2 or int(walk_step_updates) != walk_step_updates:
            raise ValueError("Native walk review requires an integer assumed step interval >=2 updates to show both subposes.")
        # Runtime changes subpose when elapsed*2 >= interval. For an odd
        # interval, the first subpose therefore holds one update longer.
        return [math.ceil(walk_step_updates / 2), math.floor(walk_step_updates / 2)] * 8
    if track == 'melee_smooth_alternate' and alternate_recovery == 'extended':
        return [1] * 16 + [4] * 8
    if track == 'melee_smooth_alternate' and alternate_recovery == 'resampled':
        return [2] * 24
    return UPDATES[track]


def durations(track, mode, rate, frame_ms, walk_step_updates=None, alternate_recovery='carrier'):
    """Round cumulative times, not each frame, to the GIF's10ms clock."""
    desired = ([1000 * updates / rate for updates in native_updates(track, walk_step_updates, alternate_recovery)]
               if mode == "native" else [frame_ms] * EXPECTED[track])
    elapsed = 0.0
    previous = 0
    result = []
    for duration in desired:
        elapsed += duration
        stop = round(elapsed / 10) * 10
        result.append(stop - previous)
        previous = stop
    if min(result) < 10:
        raise ValueError("Requested timing exceeds this review export's10ms GIF resolution.")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=ROOT / "output/ranger-final-frames")
    parser.add_argument("--contract", type=Path, default=ROOT / "output/color-detail-review/ranger-smooth-track-contract.json")
    parser.add_argument("--output", type=Path, default=ROOT / "output/ranger-final-animation-review")
    parser.add_argument("--directions", type=int, nargs="+", default=[0, 3],
                        help="Donor/render headings0..7; native heading=(3-donor)%%8.")
    parser.add_argument("--tracks", nargs="+", choices=TRACKS, default=list(TRACKS),
                        help="Optional bounded review of fully rendered tracks.")
    parser.add_argument("--world-pixels-per-unit", type=float, default=128,
                        help="128 shows sprites at2x native64PPU scale; never normalizes body bounds.")
    parser.add_argument("--team", choices=["neutral", "red"], default="neutral")
    parser.add_argument("--timing", choices=["sequence", "native"], default="sequence")
    parser.add_argument("--frame-ms", type=int, default=100, help="Illustrative sample delay for sequence mode.")
    parser.add_argument("--simulation-rate", type=float,
                        help="Required for native timing, e.g.30. Explicitly labeled assumed, not measured.")
    parser.add_argument("--alternate-recovery", choices=('carrier','extended','resampled'), default='carrier',
                        help="Carrier24 updates; extended48 with old hitSample16; resampled48 with hitSample8 and two-update poses.")
    parser.add_argument("--walk-step-updates", type=int,
                        help="Required when native timing includes walking: assumed constant updates per movement step (>=2). Actual intervals vary with speed/terrain.")
    args = parser.parse_args()
    if args.timing == "native" and (not args.simulation_rate or not math.isfinite(args.simulation_rate) or args.simulation_rate <= 0):
        parser.error("--timing native requires an explicit positive --simulation-rate, e.g.30")
    if args.timing == "native" and "walk_smooth" in args.tracks and (args.walk_step_updates is None or args.walk_step_updates < 2):
        parser.error("Native walk timing requires --walk-step-updates >=2; no universal interval is assumed.")
    if args.frame_ms < 10 or args.world_pixels_per_unit <= 0:
        parser.error("Frame delay must be>=10ms and world pixel scale must be positive.")
    if not args.directions or len(set(args.directions)) != len(args.directions) or any(d < 0 or d > 7 for d in args.directions):
        parser.error("Use distinct donor/render directions from0 through7.")
    manifest_path = args.input / "frames.json"
    if not manifest_path.is_file():
        parser.error("Completed frame export is missing: " + str(manifest_path))
    manifest = json.loads(manifest_path.read_text())
    if args.alternate_recovery == 'resampled' and manifest.get('animationTiming',{}).get('alternateMeleeHitSample') != 8:
        parser.error('Resampled timing requires the matching hitSample8 frame export.')
    contract = json.loads(args.contract.read_text())
    tracks = {track["key"]: track for track in contract["tracks"]}
    for key in TRACKS[:3]:
        if tracks[key]["samples"] != EXPECTED[key]:
            raise ValueError("Unexpected contract sample count: " + key)
    frames = {frame["key"]: frame for frame in manifest["frames"]}
    if len(frames) != len(manifest["frames"]):
        raise ValueError("Duplicate frame keys in input manifest.")
    groups = {}
    prepared = {}
    extents = []
    for track in args.tracks:
        for direction in args.directions:
            sequence = []
            for sample in range(EXPECTED[track]):
                key = f"{track}_d{direction:02d}_f{sample:02d}"
                if key not in frames:
                    raise ValueError("Incomplete export; required review frame is absent: " + key)
                record = frames[key]
                if record["sample"] != sample or record["direction"] != direction:
                    raise ValueError("Frame key and sample/direction metadata disagree: " + key)
                image = Image.open(args.input / record["image"]).convert("RGBA")
                if args.team == "red":
                    mask = Image.open(args.input / record["mask"]).convert("RGBA")
                    if image.size != mask.size:
                        raise ValueError("Color/mask dimensions differ: " + key)
                    import numpy as np
                    rgba = np.asarray(image).copy()
                    amount = np.asarray(mask)[:, :, 0, None].astype(float) / 255
                    rgba[:, :, :3] = np.rint(rgba[:, :, :3] * ((1 - amount) + amount * np.array(RED))).clip(0, 255).astype("uint8")
                    image = Image.fromarray(rgba)
                ppu = float(record["pixels_per_unit"])
                if ppu <= 0:
                    raise ValueError("Invalid pixels_per_unit: " + key)
                scale = args.world_pixels_per_unit / ppu
                size = (round(image.width * scale), round(image.height * scale))
                image = image.resize(size, Image.Resampling.NEAREST)
                pivot = record["ground_pivot"]
                # The renderer stores a normalized bottom-left ground pivot.
                anchor = (pivot[0] * size[0], (1 - pivot[1]) * size[1])
                bbox = image.getchannel("A").getbbox()
                if not bbox:
                    raise ValueError("Empty review frame: " + key)
                extents.append((bbox[0] - anchor[0], bbox[1] - anchor[1], bbox[2] - anchor[0], bbox[3] - anchor[1]))
                prepared[key] = (image, anchor, bbox)
                sequence.append(record)
            groups[(track, direction)] = sequence
            if track in tracks and tracks[track].get("hitSample") is not None:
                hit = tracks[track]["hitSample"]
                if abs(sequence[hit]["seconds"] - tracks[track]["hitSeconds"]) > 1e-5:
                    raise ValueError("Hit sample does not match the declared contract: " + track)

    # One canvas and one world ground anchor for EVERY track/facing/frame.
    # Bounding boxes size this shared canvas only; they never recenter a pose.
    left = math.floor(min(b[0] for b in extents)) - 14
    top = math.floor(min(b[1] for b in extents)) - 14
    right = math.ceil(max(b[2] for b in extents)) + 14
    bottom = math.ceil(max(b[3] for b in extents)) + 14
    header, footer = 58, 38
    width = max(340, right - left)
    height = header + bottom - top + footer
    ground = (-left + (width - (right - left)) // 2, header - top)
    small, label_font = font(12), font(14)
    timing_label = (f"Assumed {args.simulation_rate:g} native updates/s; not game capture"
                    if args.timing == "native" else f"Illustrative {args.frame_ms}ms/sample; not game capture")
    def track_timing_label(track):
        if args.timing == "native" and track == "walk_smooth":
            return f"Assumed {args.simulation_rate:g}Hz, {args.walk_step_updates} updates/step; not game capture"
        if args.timing == 'native' and track == 'melee_smooth_alternate':
            return f"Assumed {args.simulation_rate:g}Hz; {args.alternate_recovery} recovery; offline"
        return timing_label
    args.output.mkdir(parents=True, exist_ok=True)

    def panel(track, direction, record, phase_label=None):
        image, anchor, bbox = prepared[record["key"]]
        result = Image.new("RGBA", (width, height), BACKGROUND + (255,))
        position = (round(ground[0] - anchor[0]), round(ground[1] - anchor[1]))
        actual = [position[0] + bbox[0], position[1] + bbox[1], position[0] + bbox[2], position[1] + bbox[3]]
        if actual[0] < 0 or actual[1] < header or actual[2] > width or actual[3] > height - footer:
            raise ValueError("Review canvas clipped a pose: " + record["key"])
        # Composite finished straight-alpha body+shadow together exactly once.
        result.alpha_composite(image, position)
        draw = ImageDraw.Draw(result)
        draw.text((8, 6), track.replace("_smooth", "").replace("_native", ""), font=label_font, fill="white")
        draw.text((8, 25), f"Donor {direction} / native {(3-direction)%8}; sample {record['sample']:02d}" + ("; " + phase_label if phase_label else ""), font=small, fill="white")
        draw.line((ground[0]-3, ground[1], ground[0]+3, ground[1]), fill=(65,225,240), width=1)
        draw.line((ground[0], ground[1]-3, ground[0], ground[1]+3), fill=(65,225,240), width=1)
        draw.text((8, height-32), track_timing_label(track), font=small, fill="white")
        draw.text((8, height-16), f"Fixed anchor; {args.world_pixels_per_unit:g} pixels/world unit; {args.team}", font=small, fill="white")
        return result.convert("RGB")

    report = {"input": str(manifest_path), "inputManifestSHA256": hashlib.sha256(manifest_path.read_bytes()).hexdigest(),
              "contract": str(args.contract), "illustrativeOnly": True, "timing": timing_label,
              "timingMode": args.timing, "assumedSimulationRate": args.simulation_rate if args.timing == "native" else None,
              "alternateRecoveryModel": args.alternate_recovery,
              "assumedConstantWalkStepUpdates": args.walk_step_updates if args.timing == "native" and "walk_smooth" in args.tracks else None,
              "walkTimingNote": "Actual intervals vary with CurrentSpeed2, signed bonus, terrain/path delay and Ranger slowdown. A constant-step review is an assumption, not measured gameplay.",
              "worldPixelsPerUnit": args.world_pixels_per_unit, "team": args.team,
              "canvas": [width, height], "groundAnchor": list(ground), "sequences": []}
    overview_rows = []
    for (track, direction), sequence in groups.items():
        hit = tracks.get(track, {}).get("hitSample")
        rendered = [panel(track, direction, record, "hit" if record["sample"] == hit else None) for record in sequence]
        delays = durations(track, args.timing, args.simulation_rate, args.frame_ms, args.walk_step_updates, args.alternate_recovery)
        stem = f"{track}_d{direction:02d}_{args.team}"
        # Shared palette from all poses prevents per-frame quantization flicker.
        swatches = Image.new("RGB", (64 * len(rendered), 64), BACKGROUND)
        for index, image in enumerate(rendered):
            swatches.paste(image.resize((64,64), Image.Resampling.BOX), (64*index,0))
        palette = swatches.quantize(colors=256, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
        indexed = [image.quantize(palette=palette, dither=Image.Dither.NONE) for image in rendered]
        gif = args.output / (stem + ".gif")
        indexed[0].save(gif, save_all=True, append_images=indexed[1:], duration=delays, loop=0, optimize=False, disposal=2)
        # GIF encoder verification includes every labeled frame and total timing.
        with Image.open(gif) as check:
            if check.n_frames != len(sequence):
                raise ValueError("GIF lost frames: " + stem)
            stored = []
            for index in range(check.n_frames):
                check.seek(index)
                stored.append(check.info.get("duration", 0))
            if stored != delays:
                raise ValueError("GIF timing changed while encoding: " + stem)
        columns = 6
        contact = Image.new("RGB", (width * columns, height * math.ceil(len(rendered)/columns)), BACKGROUND)
        for index, image in enumerate(rendered):
            contact.paste(image, ((index % columns)*width, (index // columns)*height))
        contact.save(args.output / (stem + "-contact.png"))
        if hit is not None:
            selected = [(0,"start"),(hit,"hit"),((hit+len(sequence)-1)//2,"recovery"),(len(sequence)-1,"end")]
        elif track == "death_native":
            selected = [(0,"standing"),(8,"fall start"),(16,"fall"),(23,"final corpse")]
        else:
            selected = [(0,"start"),(4,"quarter cycle"),(8,"half cycle"),(15,"loop end")]
        overview_rows.append([panel(track, direction, sequence[index], note) for index,note in selected])
        report["sequences"].append({"track":track,"donorDirection":direction,"nativeDirection":(3-direction)%8,
            "frames":len(sequence),"sampleKeys":[r["key"] for r in sequence],"hitSample":hit,
            "durationsMs":delays,"totalDurationMs":sum(delays),
            "timingLabel":track_timing_label(track),
            "modeledUpdateHolds":native_updates(track,args.walk_step_updates,args.alternate_recovery) if args.timing=="native" else None,
            "nativeUpdateCount":sum(native_updates(track,args.walk_step_updates,args.alternate_recovery)) if args.timing=="native" else None,
            "gif":gif.name,"contact":stem+"-contact.png","gifFramesAndTimingVerified":True})
    overview = Image.new("RGB", (width*4, height*len(overview_rows)), BACKGROUND)
    for row, images in enumerate(overview_rows):
        for column, image in enumerate(images):
            overview.paste(image,(column*width,row*height))
    overview.save(args.output / "animation-overview.png")
    report["overview"] = "animation-overview.png"
    report["allFramesInsideSharedCanvas"] = True
    (args.output / "review-manifest.json").write_text(json.dumps(report, indent=2))
    (args.output / "README.md").write_text(
        "# Ranger offline animation review\n\n"
        + timing_label + ". GIF timing is illustrative, not measured game playback.\n\n"
        "Every sequence uses one shared canvas, the same world scale, and a fixed cyan ground anchor. "
        "Bodies and shadows retain their original RGBA composition; no per-frame bounding-box centering or size normalization is used. "
        "PNG contact sheets retain full color; GIFs use one shared palette per sequence.\n\n"
        "The overview shows melee start/hit/recovery/end, four walk samples, and the complete fall through the final corpse. "
        "Each track/facing also has a full numbered contact sheet and GIF. The optional counter model maps primary melee to 48 updates "
        "(12 native counters held 4 updates), alternate melee to 24 for carrier recovery or 48 for extended recovery "
        "(the same16-update wind-up followed by32 recovery updates), and standard death to 81 "
        "((23 single table entries plus 4 final-pose entries) held 3 updates each). The final death pose therefore holds 12 updates. "
        f"The supplied updates-per-second rate remains an assumption. Selected alternate recovery model: {args.alternate_recovery}.\n\n"
        "The resampled alternate model also uses48 updates, but redistributes the same24 poses into8 wind-up plus16 recovery poses, "
        "each held2 updates. It requires the matching hitSample8 export and contract.\n\n"
        "Native-mode walking requires --walk-step-updates: 16 visual samples span 8 native movement steps, with 2 subposes per step. "
        "The first subpose holds ceil(stepUpdates/2), the second floor(stepUpdates/2); total duration is 8*stepUpdates. "
        "Actual intervals depend on active speed, signed bonus, terrain/path delay and the Ranger slowdown scheduler, so a single constant interval "
        "does not reproduce alternating real movement clocks. The default 100ms/sample mode does not use these native-counter assumptions.\n")
    print(json.dumps({"output":str(args.output),"sequences":len(report["sequences"]),"canvas":[width,height],
                      "timing":timing_label,"overview":str(args.output/"animation-overview.png")}, indent=2))


if __name__ == "__main__":
    main()
