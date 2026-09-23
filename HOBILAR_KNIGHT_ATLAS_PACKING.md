# Hobilar Knight atlas packing

`scripts/pack-hobilar-knight-atlas.py` is the **offline final step** after the exact-phase
target renderer has produced all 944 unique Hobilar poses and
`scripts/build-hobilar-knight-aliases.py` has emitted a complete
`native-aliases.json`. It passed against the complete v2 candidate at
`output/sh2-hobilar/candidates/hobilar-knight-atlas-v2-20260923/`; see
`HOBILAR_KNIGHT_TARGET_RENDER.md` for validation counts and hashes. It never writes to the game
or starts an application. The atlas was installed separately by `scripts/install.ps1` in 0.8.5
and remains installed in 0.8.12.

From the repository root, after full art and direction QA and a complete render:

```powershell
py -3.13 scripts\pack-hobilar-knight-atlas.py `
  output\sh2-hobilar\candidates\<complete-target-candidate> `
  --output output\sh2-hobilar\candidates\<fresh-atlas-name> `
  --audit-only
py -3.13 scripts\pack-hobilar-knight-atlas.py `
  output\sh2-hobilar\candidates\<complete-target-candidate> `
  --output output\sh2-hobilar\candidates\<fresh-atlas-name>
```

The packer refuses a partial smoke, a non-full job, stale source hashes, missing
native names, wrong direct-render aliases, altered PNGs, different color/mask
alpha, nonzero mask blue, invalid pivots or atlas dimensions. It also reruns the
complete `validate-hobilar-knight-target.py` check on the frozen candidate before
either the audit or write step; this verifies team selection, native cutaway green,
compact shadows, attachment and source hashes beyond the packer's own frame checks.
It checks all
**2,080** `body_knight-N[x]` names against the exact target plan. The **944**
distinct poses are stored once; 1,136 additional names may point at a matching
rectangle only when their donor clip, rational phase and facing are identical.
Packing uses transparent two-pixel gutters and the smallest fitting power-of-two
texture up to 8,192 px per side by default. `--max-dimension 16384` is an
explicit offline fallback if the finished horse sprites exceed that size; test
game texture limits before using it in a build.

The new ignored output directory contains `atlas.png`, `atlas_m.png`,
`atlas.json` in the existing private sprite schema (bottom-origin rect and
pivot, PPU from the target job), and `validation.json` with source and output
hashes. Nothing is copied into RangerAtlas or installed by this command. A
separate Hobilar file-44 runtime route and headless/user QA are still required.

The script passed Python syntax and a small layout calculation. A negative
call against the two-frame semantic smoke correctly refused it because no
complete Knight target alias manifest exists yet. A complete pack cannot be
validated until the target render and shield/direction art decisions are ready.
