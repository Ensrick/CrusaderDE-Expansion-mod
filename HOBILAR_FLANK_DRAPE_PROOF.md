# Hobilar light flank cloth preview

This is an **uninstalled art experiment**, separate from the frozen Hobilar world atlas and Barracks portrait. It uses the same Stronghold 2 light-cavalry horse, rider, lance, shield, animated flag, and source job. The panels are intentionally short and centered under the saddle; they do not cover the horse's head, chest, or rump like a fully barded knight.

`scripts/render-hobilar-flank-drape-proof.py` measures the donor horse torso directly, makes one off-white panel on each side (about 74 donor units along the flank and 34 units high), and paints a cross into the center of each panel. The actual 493-vertex horse has 13–14 usable torso vertices per flank in the initial fitting window; the panels use their measured outside width of roughly 28–30 units and blend their existing skin weights. Only cross faces contribute red to the separate team-selection mask. The three beauty examples use neutral, red, and blue cross materials under the existing Hobilar key/fill lighting; red and blue are visual simulations, **not** screenshots of DE's team shader. Each panel follows the original horse armature and idle/walk/canter actions. This is a procedural accessory, not a horse replacement.

From the repo root, **after SHCDE is closed**, run the bounded headless preview:

```powershell
pwsh -NoProfile -File scripts\run-hobilar-flank-drape-proof.ps1 -Name first
```

The runner checks for SHCDE before and during the preview, launches Blender 5.2 hidden with two threads and BelowNormal priority, and stops only its own worker if the game starts. Output must be a fresh `output/sh2-hobilar/flank-drape-proof-*` directory. `manifest.json` records source-job hash, source actions, panel geometry/skin transfer, flag contact, and PNG hashes. It writes four 512 px images for each of three bounded frames: neutral, red example, blue example, and raw team mask. Idle and walk show one three-quarter side; canter shows the opposite side.

Review the two flanks for floating cloth, saddle overlap, excessive coverage, cross scale, edge/cross continuity, and motion through walk/canter. This small proof cannot establish collision-free movement through all 944 world poses, correct team tint in-game, or final sprite readability at PPU82. A reviewed result would need a **new** candidate job, complete eight-facing/944-pose validation, strict pack, and a separate installed change before it could replace the current atlas. Do not modify or resume the frozen v2 job for this experiment.
