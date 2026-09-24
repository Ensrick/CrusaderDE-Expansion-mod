#!/usr/bin/env python3
"""Stage four SC2 Templar lord reaction videos for SHCDE custom media.

The videos and manifest remain local under output/. Nothing is installed.
Requires an FFmpeg build with Bink decoding and libvpx VP8 encoding.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess


DEFAULT_SC2 = Path(
    r"C:\Program Files (x86)\Steam\steamapps\common\Stronghold Crusader 2"
    r"\assets\videos\overlord"
)
DEFAULT_DE_EXAMPLE = Path(
    r"C:\Program Files (x86)\Steam\steamapps\common"
    r"\Stronghold Crusader Definitive Edition"
    r"\Stronghold Crusader Definitive Edition_Data"
    r"\StreamingAssets\CustomMediaExample"
)
DEFAULT_OUTPUT = Path(__file__).resolve().parents[1] / "output" / "sc2-templar-lord-media" / "video-candidate-v1"
DONOR_STEMS = ("anger", "happy", "nervous", "neutral", "sad", "taunt")
ROLES = {"angry": "anger", "happy": "happy", "neutral": "neutral", "sad": "sad"}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def run_ffmpeg(args: list[str]) -> str:
    priority = getattr(subprocess, "BELOW_NORMAL_PRIORITY_CLASS", 0) if os.name == "nt" else 0
    result = subprocess.run(args, capture_output=True, text=True, errors="replace", check=False,
                            creationflags=priority)
    if result.returncode != 0:
        raise RuntimeError(f"FFmpeg failed ({result.returncode}):\n{result.stderr[-4000:]}")
    return result.stderr or result.stdout


def inspect_media(ffmpeg: str, path: Path) -> dict[str, object]:
    # The null muxer decodes the complete clip. This catches damaged/truncated
    # media as well as checking the stream header; it never plays sound.
    log = run_ffmpeg([ffmpeg, "-hide_banner", "-nostdin", "-threads", "2", "-i", str(path),
                      "-f", "null", os.devnull])
    duration = re.search(r"Duration:\s*([0-9:.]+)", log)
    video = re.search(r"Video:\s*([^,\r\n]+).*?\b(\d+)x(\d+)\b.*?\b(\d+(?:\.\d+)?) fps", log)
    if not video:
        raise RuntimeError(f"Cannot identify video properties for {path}:\n{log[-2500:]}")
    return {
        "duration": duration.group(1) if duration else None,
        "codec": video.group(1).strip(),
        "width": int(video.group(2)),
        "height": int(video.group(3)),
        "fps": float(video.group(4)),
        "has_audio": bool(re.search(r"Stream #.*: Audio:", log)),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ffmpeg", default=shutil.which("ffmpeg"), help="FFmpeg executable path")
    parser.add_argument("--donor-dir", type=Path, default=DEFAULT_SC2)
    parser.add_argument("--de-example-dir", type=Path, default=DEFAULT_DE_EXAMPLE)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--force", action="store_true", help="Overwrite only this script's four output WebMs and manifest")
    options = parser.parse_args()
    if not options.ffmpeg:
        parser.error("FFmpeg not found; pass --ffmpeg with an FFmpeg executable")
    ffmpeg = str(Path(shutil.which(options.ffmpeg) or options.ffmpeg).resolve())
    if not Path(ffmpeg).is_file():
        parser.error(f"FFmpeg executable not found: {ffmpeg}")

    source = options.donor_dir.resolve()
    example = options.de_example_dir.resolve()
    output = options.output_dir.resolve()
    for stem in DONOR_STEMS:
        if not (source / f"te_{stem}.bik").is_file():
            parser.error(f"Missing donor: {source / f'te_{stem}.bik'}")
    for role in ROLES:
        if not (example / f"{role}.webm").is_file():
            parser.error(f"Missing DE example: {example / f'{role}.webm'}")
    existing = ([output / f"{role}.webm" for role in ROLES] +
                [output / f"preview_{role}.png" for role in ROLES] +
                [output / "manifest.json"])
    if not options.force and any(path.exists() for path in existing):
        parser.error("Target already exists; use --force to overwrite this candidate's own files")
    output.mkdir(parents=True, exist_ok=True)

    version = run_ffmpeg([ffmpeg, "-version"]).splitlines()[0]
    donors = {}
    for stem in DONOR_STEMS:
        path = source / f"te_{stem}.bik"
        donors[stem] = {"path": str(path), "sha256": sha256(path), "bytes": path.stat().st_size,
                        "media": inspect_media(ffmpeg, path)}

    examples = {}
    for role in ROLES:
        path = example / f"{role}.webm"
        examples[role] = {"path": str(path), "sha256": sha256(path), "media": inspect_media(ffmpeg, path)}

    candidates = {}
    for role, stem in ROLES.items():
        target = output / f"{role}.webm"
        # Match Firefly's installed ReadMe.txt: scale to fill, central square
        # crop, VP8/CRF23/2Mbps. These Bink videos have no audio stream, as do
        # the installed DE example WebMs, so libvorbis produces no audio track.
        run_ffmpeg([
            ffmpeg, "-hide_banner", "-nostdin", "-loglevel", "error", "-y", "-threads", "2",
            "-i", str(source / f"te_{stem}.bik"),
            "-vf", "scale=348:348:force_original_aspect_ratio=increase,crop=348:348",
            "-c:v", "libvpx", "-qmin", "0", "-qmax", "50", "-crf", "23",
            "-b:v", "2M", "-pix_fmt", "yuv420p", "-threads", "2",
            "-c:a", "libvorbis", str(target),
        ])
        media = inspect_media(ffmpeg, target)
        if media["codec"] != "vp8" or (media["width"], media["height"]) != (348, 348):
            raise RuntimeError(f"Candidate does not meet DE video contract: {role}: {media}")
        preview = output / f"preview_{role}.png"
        run_ffmpeg([ffmpeg, "-hide_banner", "-nostdin", "-loglevel", "error", "-y",
                    "-threads", "2", "-ss", "1", "-i", str(target), "-frames:v", "1", str(preview)])
        candidates[role] = {"source_stem": stem, "path": str(target),
                            "sha256": sha256(target), "bytes": target.stat().st_size, "media": media,
                            "preview_path": str(preview), "preview_sha256": sha256(preview)}

    manifest = {
        "purpose": "Offline SC2 Templar lord CustomMedia video candidates; not installed or visually approved",
        "ffmpeg": {"path": ffmpeg, "version": version},
        "format_reference": str(example / "ReadMe.txt"),
        "donors": donors,
        "de_examples": examples,
        "candidates": candidates,
    }
    (output / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({role: {"sha256": item["sha256"], "media": item["media"]}
                      for role, item in candidates.items()}, indent=2))
    print(f"Staged ignored candidate: {output}")


if __name__ == "__main__":
    main()
