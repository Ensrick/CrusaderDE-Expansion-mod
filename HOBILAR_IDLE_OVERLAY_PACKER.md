# Hobilar idle-only atlas overlay

`scripts/pack-hobilar-idle-overlay.py` replaces only the 96 unique mounted
`lc_idle_1` poses in the frozen Hobilar Knight-carrier v2 atlas. Those 96 poses
cover 384 native names: `body_knight-384` through `body_knight-575` and
`body_knight-1104` through `body_knight-1295`. All 1,696 other aliases retain
their decoded RGBA beauty and mask pixels, pivot, pixels-per-unit (82), names,
and source keys. The tool repacks rectangles because an upright spear can
extend beyond an old idle rectangle. It never writes to the frozen atlas or
the installed game.

The input directory must contain `idle-overlay.json` with this shape:

```json
{
  "schema": "hobilar-knight-idle-overlay-v1",
  "baseJobSha256": "59b3065b72016ef3e30cca91484535c5575577bf7598ae4f22e657f9ba8de8f8",
  "pixelsPerUnit": 82.0,
  "baseAtlasSha256": "e057a1b8ebc7622bbec96c07202dbc8c821c89d7e728ffa7221d08296606279d",
  "baseMaskSha256": "0d42e2f2ff01abc01cf4b7e5208e0a430309c062fea9bda44e47a5309354defd",
  "baseJsonSha256": "afecb6241c0483de67eb63dfc63e0ef8d864887880ababb9054f939a7e67cb41",
  "sources": [
    {
      "sourceKey": "lc_idle_1_d00_q000-001",
      "color": {"file": "color/lc_idle_1_d00_q000-001.png", "sha256": "..."},
      "mask": {"file": "mask/lc_idle_1_d00_q000-001_m.png", "sha256": "..."},
      "meta": {"file": "meta/lc_idle_1_d00_q000-001.json", "sha256": "..."}
    }
  ]
}
```

There must be exactly 96 rows, keyed by the **original** frozen `sourceKey`.
Every file must be inside the input directory and match its SHA-256. Each
source metadata JSON has schema `hobilar-knight-idle-overlay-source-v1` and
contains `sourceKey`, `baseJobSha256`, `pixelsPerUnit`, `nativeAliases` in the
same order as frozen `atlas.json`, `sourceCanvas: [512,512]`,
`cropBoundsTopOrigin: [x0,y0,x1,y1]`, `cropSize: [w,h]`,
`originalPivotBottomOrigin: [x,y]`, `croppedPivotBottomOrigin: [x,y]`,
`teamPixels`, and `outputs.color.sha256` / `outputs.mask.sha256`.

The 96 color/mask PNG pairs must already be **finished**, cropped RGBA
sprites. Rendered raw 512×512 pairs first need the existing
`finish-hobilar-production.py::finish_frame` recipe: the frozen projected
shadow geometry, 149-alpha compact shadow, native G-channel cutaway,
matching beauty/mask alpha, crop, and ground-pivot recomputation. New idle
source metadata must record those computed crop and pivot values. The packer
independently checks source hashes, native alias membership, 512-pixel source
canvas, ground-pivot preservation, crop dimensions, RGBA alpha, zero B,
visible team pixels, and the exact native G gradient. The frozen target's
job, alias manifest, and individual idle finished metadata are also pinned by
SHA-256.

Run a read-only audit, then pack to a **fresh** candidate directory:

```powershell
py -3.13 scripts/pack-hobilar-idle-overlay.py --overlay output/sh2-hobilar/idle-upright-finished --output output/sh2-hobilar/candidates/hobilar-idle-upright-v1 --audit-only
py -3.13 scripts/pack-hobilar-idle-overlay.py --overlay output/sh2-hobilar/idle-upright-finished --output output/sh2-hobilar/candidates/hobilar-idle-upright-v1
```

The output has `atlas.png`, `atlas_m.png`, `atlas.json`, and `validation.json`.
The validation retains the installer-required `hobilar-knight-atlas-pack-v1`
schema and counts, and adds `idleOverlayValidation` with frozen-source hashes,
overlay manifest hash, and exact preservation counts. The packer reopens both
written atlases and verifies every one of the 2,080 aliased decoded image
pairs against its source before writing validation. It does not install.
Review the art candidate before passing this directory to the existing
installer; only one tested change should be installed at a time.

The synthetic no-change check uses the frozen idle sources as an overlay and
asserts both repacked atlas PNGs are byte-identical to the frozen PNGs. It
also rejects a missing source and a tampered source hash:

```powershell
py -3.13 scripts/test-hobilar-idle-atlas-overlay.py
```
