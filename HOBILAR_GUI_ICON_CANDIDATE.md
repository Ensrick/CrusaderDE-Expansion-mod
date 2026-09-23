# Hobilar Barracks icon candidate (offline)

This early icon exploration is historical. The installed v2 GUI art is the real 3D
front-quarter upright-spear render at
`output/sh2-hobilar/gui-icon-candidate-v2-upright-y300-p4/`; all twelve neutral/mask GUI PNGs are
in `ui-research/Assets` and installed. See `HOBILAR_STATUS.md` for QA state. The placeholder
recommendation below predates that completed portrait.

`scripts/build-hobilar-barracks-icon-candidate.py` creates normal and hover portraits from **actual Stronghold 2 3D renders** using Pillow. It never launches Blender or the game, edits the installed asset, or writes to `ui-research/Assets`. Every result and source SHA-256 is recorded in the output directory's `provenance.json`.

The current first-pass review is `output/sh2-hobilar/gui-icon-candidate-20260923-final/`. Inspect `icon-contact-sheet.png` and especially `icon-actual-1x.png`. Both candidates include the whole horse, rider, shield, pennant and spear. The front portrait measures 103×214 body pixels on the 133×220 Knight source canvas, so it displays about 26×55 logical pixels in the current 34×82 Barracks viewport. Native Knight displays 34×56. The full side-on spear forces the flank portrait to only **21 logical pixels high**. These are offline measurements, not visible game QA. Both normal/hover pairs have byte-identical alpha, and the outline uses the existing Ranger icon treatment. The candidate art is red team; the rendered front cross and shield face are selected for team color.

**Recommendation:** keep the front proof only as a readable placeholder. Its spear points nearly at the camera and is hard to identify at 1×. A dedicated GUI portrait should use the mounted **stationary-attack pose around phase 4**, with the camera at a **30–45° front quarter** and the spear raised. Keep the whole weapon tip in the canvas, with horse and rider approximately Knight-sized. The world sprite camera and atlas need no change for this UI-specific pose. After the full target bake produces an appropriate frame, run the builder against its neutral `raw/color` and paired `raw/mask` PNGs; these omit the world-sprite ground shadow:

```powershell
py -3.13 scripts/build-hobilar-barracks-icon-candidate.py --source <raw-color.png> --mask <raw-mask.png> --out-dir output/sh2-hobilar/gui-icon-candidate-attack-quarter --label attack-quarter
```

The `--mask` option checks exact color/mask alpha and mask B=0, then makes a static **approximate** red-team preview from the team's R selection while retaining rendered light and texture. If the source already contains red team colors, omit `--mask`. The output directory must be a fresh name beginning `output/sh2-hobilar/gui-icon-candidate-`; the builder refuses an existing directory. Optional `--tone-gamma` and `--unsharp-percent` permit an **icon-only** A/B. A conservative 0.82/70 A/B is in `output/sh2-hobilar/gui-icon-candidate-20260923-tone082/`; it modestly lifts the dark proof but cannot solve the nearly invisible end-on lance.

Once an icon is visually approved, wire only its chosen normal/hover pair into the Hobilar's Barracks card and detail panel in a separate dev build. Then use the repository's canonical installer/headless gate and let the user judge the visible Barracks. Do not infer game readability from an offline contact sheet.
