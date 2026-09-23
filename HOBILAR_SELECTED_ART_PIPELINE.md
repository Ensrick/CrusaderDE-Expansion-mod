# Hobilar selected-unit art from the 3D portrait

`scripts/build-hobilar-selected-art.py` builds the six image files expected by
`VariantSelectedUnitDetailPortrait` and `VariantSelectionBar`. It does not launch
the game or Blender, install files, or edit the 3D source. It uses a **paired**
neutral-color/selection-mask render from the actual Stronghold 2 Hobilar rig.
Use a newly rendered pair after the spear pennant is corrected; the baseline
pair below is only an offline pipeline proof.

## Input provenance

The native Knight's troop-selection button in `HUD_Troops.xaml` uses
`UI-Buttons K027` for normal and `K028` for hover/pressed. Both are 100×190
sprites displayed in a 45×86 logical button, with the rider and stone plate
baked into the same image. Run the existing read-only extractor against your
own installed Crusader DE files:

```powershell
py -3.13 scripts/extract-native-troop-shields.py
```

It writes `output/native-troop-shields/knight-{normal,hover}.png` and
`measurements.json`. The latter records the atlas keys, SourceRects, image
sizes, and hashes. To recover the normal and hover *bare stone plates* from
all 34 native unit sprites, run:

```powershell
py -3.13 scripts/build-ranger-troop-shield.py
```

This writes `output/ranger-troop-shield/plate-{normal,hover}.png` and
`provenance.json`. Both commands read game assets; neither starts the game or
changes the installed mod. They require Pillow, NumPy, UnityPy, and the repo's
existing game extraction paths. `UNITYPY_DEPS` can point to the local UnityPy
dependencies when the current Python environment lacks them. Native images
and source 3D renders remain ignored and must not be committed.

The builder verifies the measured K027/K028 hashes and recovered plate hashes
against those manifests. It also verifies the portrait against its render
manifest when present. On the 2026-09-23 local extraction, the verified inputs
were:

| Input | SHA-256 |
|---|---|
| `knight-normal.png`, K027 | `296C22CEEDC3C7C5F4ABE4ED4186ED20E2E234470ADDEE680EDF5CC6D9646BE6` |
| `knight-hover.png`, K028 | `65B1B91DD06645BCA92DD4886DE79580C9474CE256E859349C9912C8B55DC199` |
| `plate-normal.png` | `37C417A000C0FFA2A15623AD099F95B39CA9114C1067F6A52B26546A06DA5CC4` |
| `plate-hover.png` | `E23E093B3F2794366B6D5867BD90AA65C1E1D3097D489F4C988740B75509DFF3` |
| baseline `neutral-color.png` | `345CBE20FFE7D93F8C33AB8868286EF178FDF0CD688EDCD4FDE5F6836D17031D` |
| baseline `team-mask.png` | `B486E9A08D7FD1F2B51E343015EFB353177352CD6D3935D0A7F79CBD81E5242F` |

These hashes describe the tested inputs, not a permanent lock on a future
game update or corrected Hobilar render. Every run records its actual input
hashes in `provenance.json`.

## Rebuild

After making a corrected 3D portrait pair with `neutral-color.png` and
`team-mask.png`, run from the repository root:

```powershell
py -3.13 scripts/build-hobilar-selected-art.py `
  --portrait-dir output/sh2-hobilar/portrait-pose-<candidate> `
  --native-dir output/native-troop-shields `
  --plate-dir output/ranger-troop-shield `
  --out-dir output/sh2-hobilar/selected-art-<fresh-candidate>
```

Use a fresh output folder on each attempt. The script refuses to overwrite an
earlier candidate. For an isolated worktree, pass absolute paths to the three
input folders in the checkout that owns the ignored extraction; the output
stays in the isolated worktree.

It produces:

| Output | UI use |
|---|---|
| `hobilar-detail-neutral.png`, `hobilar-detail-mask.png` | Plateless 133×220 single-unit detail image |
| `hobilar-troop-normal-neutral.png`, `hobilar-troop-normal-mask.png` | Complete 100×190 Knight-size stone-shield normal image |
| `hobilar-troop-hover-neutral.png`, `hobilar-troop-hover-mask.png` | Complete 100×190 stone-shield hover/pressed image |

The detail uses the same measured crop, warm-dark outline, and fixed-alpha
portrait transform as `build-hobilar-barracks-icon-candidate.py`. The Knight
figure footprint is measured by differencing K027 from the recovered plate.
On the tested extraction this is `(6, 11, 86, 147)` in source pixels. The
complete Hobilar silhouette is fit within that footprint and its feet share
the Knight's baseline; the spear tip is not cropped. This is deliberate: the
native unit and Hobilar keep comparable scale in the same 45×86 button.

Every neutral image is paired with a mask of **identical alpha**. The mask has
selection in R only; G and B are zero. The stone plate contributes zero team
selection. At antialiased edges, the figure's R selection is reduced by the
figure's share of the final composite alpha, so the underlying stone is not
tinted. The Noesis compositor applies the native owner's palette to these
neutral/mask pairs; red and blue images in the contact sheet are approximate
offline simulations, not captured game output.

The builder validates the decoded PNGs, writes input/output SHA-256 hashes and
placement measurements to `provenance.json`, and writes
`selected-art-contact-sheet.png` with native Knight and Hobilar side by side at
literal 45×86 logical pixels. Inspect both the 1× row and the enlarged row.
Once the corrected pennant render is available, regenerate all six files from
that pair, then let the user judge the selection group and single-unit detail
in-game. The baseline proof is not final art approval.

## Troop hover glow (GUI-12)

The builder's `hobilar-troop-hover-*` pair is NOT the installed hover art. After copying the
normal pair into `ui-research/Assets`, run `py -3 scripts/build-troop-hover-glow.py --write`: it
makes the hover pair from the normal pair plus the native `K028`-style glow outline (the
recovered hover plate carries glow residue and must not be used), and gives the hover mask the
hover alpha that `HobilarTeamIconComposer` requires.
