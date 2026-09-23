# Hobilar donor motion proof

This is a headless **diagnostic**, not a DE sprite atlas or an installed unit. It samples all 13
Stronghold 2 light-cavalry rider actions, their 13 action-specific pennant meshes with embedded
animations, and the appropriate horse actions. It records the original donor frame ranges and
durations, five evaluated skin poses per action, rider hand/prop-socket positions, component
bounds, and pennant distance to the prop socket. Four actions also get three small Workbench
render frames each (idle, walk, stationary attack, death). It touches no game files.

Run from the repository root in PowerShell:

```powershell
.\scripts\run-hobilar-motion-proof.ps1
```

The wrapper starts Blender 5.2 with `--background --factory-startup --threads 2`, hidden and
at BelowNormal priority. It writes a new ignored `output/sh2-hobilar/motion-proof-<timestamp>/`
directory with `motion-proof.json`, `motion-proof-sheet.png`, source frames, and Blender logs.
It refuses to overwrite an existing output directory. The local pinned GR2 importer and
installed Stronghold 2 files are required, as described in `HOBILAR_PREVIEW.md`.

## First run, 2026-09-22

Evidence: `output/sh2-hobilar/motion-proof-20260922-222322/`. Thirteen triplets imported and
sampled successfully; Blender printed no error. All rider and flag clips other than idle have
matching donor durations. The idle rider action is **0.6333 seconds** (frames 1–39), while the
pennant idle is **1.3000 seconds** (frames 1–79). That suggests an intended 2:1 rider repeat,
but the proof script deliberately maps them both to a normalized diagnostic phase. Production
timing must choose and verify the loop rule. The horse idle clip chosen here is 1.0667 seconds.

The rendered death row reveals a serious attachment gap: at the end of the fall the horse and
rider are on the ground while the pennant remains suspended above them. The source pennant
mesh's top Z stays near **208.7 donor units** across the death samples, while the rider's
prop socket falls from Z **229.2** to **13.2**; nearest pennant vertex to the socket grows from
**69.6** to **173.6** units. The pennant must be attached to the moving spear/rider assembly
before baking. The standalone lance and shield are not shown in this motion sheet, so this is
not yet a full assembly proof.

All three stationary rider attack clips have no dedicated horse attack clip in the donor
inventory. The diagnostic freezes `horse_ha_idle_look` at frame 12; production must check that
the rider's weapon action fits this horse pose. Other rider/horse/flag pairs are provisional
until inspected with mounted lance and shield. The Workbench images prove pose motion only;
they do not test user texture, team color, lighting, scale, eight facings, shadows, or DE
atlas mapping. For those steps, use `HOBILAR_CLAUDE_HANDOFF.md`.
