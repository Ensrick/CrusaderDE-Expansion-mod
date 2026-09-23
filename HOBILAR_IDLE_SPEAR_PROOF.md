# Hobilar upright idle spear — offline proof

The installed `0.8.12 GuiOnly` Hobilar has a nearly horizontal idle lance: the frozen v2 raw metadata for `lc_idle_1_d06_q000-001` records grip Z 222.34 and spear-tip Z 227.62, about 1.06° above horizontal. The author asked for the standing spear to point up. This proof changes only the rigid lance orientation about its hand grip and then re-registers the pennant. It does **not** alter the rider or horse animation, camera, lighting, PPU82 world scale, shadow, frozen atlas, or installed game.

Run from the repository root only when SHCDE is closed:

```powershell
pwsh -NoProfile -File scripts/run-hobilar-idle-spear-proof.ps1 -Name angle62-v1 -Angle 62 -Samples 16
```

The runner starts Blender `--background --factory-startup --threads 2` in a hidden BelowNormal process, checks that SHCDE is closed before starting, and stops only its own process if SHCDE starts. The Blender script independently checks before each pose. Use a fresh `-Name` for another proof; existing output is never overwritten. The source job SHA-256 is pinned to `59B3065B72016EF3E30CCA91484535C5575577BF7598AE4F22E657F9BA8DE8F8`.

The completed first proof is `output/sh2-hobilar/idle-spear-proof-angle62-v1/idle-spear-side-by-side.png`, with metrics and SHA-256 values in its `manifest.json`. It renders both installed and candidate images at the same 512-pixel canvas for exact idle phases 0, 1/2 and 11/12 in donor directions 6 and 7. The lance reaches exactly 62° in all six poses. Its hand-grip displacement is at most 0.00001 donor unit; the scaled pennant tie is within 0.00007 unit; projected geometry has at least 0.252 normalized canvas margin. The rider/horse/shield ground shadow matches the installed raw shadow triangle-for-triangle at 1,807 triangles per pose, and every candidate mask retains team selection. This establishes mechanical attachment and bounded placement, not an in-game visual approval.

The image shows a more legible idle spear; the current white pennant and short cross remain the separate flag-art issue. To put the upright spear in game, create a **new** full idle-only 96-source render and overlay candidate with all native Knight aliases validated, then use the normal scoped install and author QA process. Never edit the frozen v2 job or installed atlas in place. Attack-lance correction is a separate change.
