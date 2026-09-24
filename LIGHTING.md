# Unit lighting: native DE light direction vs our Blender rigs (ART-15)

Written 2026-09-23 for the Ranger and the Hobilar. It answers the author's report: "the lighting on
units actually seems to come from up and to the right a bit. So moving the light position ... for
all frames on the Ranger and Hobilar is now necessary."

**Result, measured: the native key light comes from the screen's upper-LEFT, not the upper right.**
It is about 135° in the image plane (0° = screen right, 90° = straight up). The installed Ranger
measures 93° with the same method, which is nearly straight overhead. So matching native means
moving our light further **left**, the opposite of the reported direction. The candidate below
does that. If the author still sees "up and to the right" in game, the difference is not in the
baked sprite shading. It could be a specific unit, the in-game shadow, or the terrain. Ask which
unit and which facing before moving the light again.

## Sources

- Native sprites: `output/color-detail-review/native-military/body_<family>-0..7.png`. These are 8
  facings of walk phase 0, already extracted from the installed DE atlases by the UnityPy
  reference workflow (`output/color-detail-review/extract_military.py`). The DE shader is
  `Unlit/TeamColour`, so every bit of shading is baked into the pixels
  (`output/vanilla-style-reference/VANILLA_STYLE_FINDINGS.md`).
- Measurement: `py -3.13 scripts/measure-native-light.py`, which writes
  `output/lighting/native-light.json`.
- Crops: `output/lighting/native-vs-ranger-heads.png` (native Swordsman, Maceman and Knight
  heads/torsos beside the installed Ranger, 4x, facings 1/3/5/7).

## Method

1. **Rim shape-from-shading** (Pentland / Lee-Rosenfeld). On an outline the surface normal lies in
   the image plane. The outward outline normal comes from the smoothed alpha, and each rim pixel's
   brightness is fitted as `ambient + kx*nx + ky*ny` by robust least squares. The light's
   image-plane azimuth is `atan2(ky, kx)`. Only low-saturation pixels (cloth, mail, horse coat)
   with luminance of at least 35 are used, which keeps boots, skin and leather from
   swamping the fit.
2. **Head cue.** Heads and helmets are roughly vertical cylinders, so the lit side is the brighter
   of the left and right thirds of the top 12 body rows. For the Archer this cue fails: its top
   rows are the bow tip.
3. **Calibration against our own render, where the light is known.** The same script run on the
   installed Ranger gives 93°. Its key light alone projects to 124°, but the fill light comes
   from the screen's right (24°) and pulls the measured result toward vertical. A test with the
   rig unchanged reproduced 92.9°. Moving only the lights gave 130-144°. So the estimator
   responds in the right direction and by the right amount.

## Numbers

| Unit (8 facings) | Rim-fit azimuth | Consistency R (1 = all facings agree) | Head: left third brighter |
|---|---|---|---|
| Archer | 154.9° | 0.89 | n/a (bow tip) |
| Swordsman | 153.5° | 0.88 | 7/8 |
| Knight | 122.4° | 0.93 | 4/8 |
| Spearman | 126.7° | 0.78 | 5/8 |
| Maceman | 124.0° | 0.97 | 8/8 |
| Pikeman | 137.6° | 0.82 | 4/8 |
| **Native mean** | **135.4°** | 0.85 | |
| Installed Ranger (`ranger-archercolour-01`, balanced-v6) | 92.9° | 0.98 | 4/8 |
| Candidate rig native-v7 (trial r5) | 132.6° | 0.94 | 4/8 |

**Elevation.** The rim fit cannot recover elevation on its own. Two indicators say the native
light is higher and more frontal than ours, rather than more to the side:
- Native helmet and head tops are the brightest pixels (see the crops).
- Rim contrast relative to interior brightness is 0.138 for native units, against 0.286 for the
  installed Ranger. Softer rim contrast means more frontal light and more ambient.

Neither number converts cleanly into degrees. The candidate keeps the key light about 54° above
the ground, as before, and moves the fill light to the front.

**Cast shadow.** The native ground shadow is compact and sits under the feet. The measured
offsets swing with the stride from facing to facing and give no consistent direction. The
approved projection `(x + 0.035z, y - 0.09z)` stays unchanged: it is a separate, measured fit
(VANILLA_STYLE_FINDINGS.md), not the shading light.

## Our rigs in the sprite camera's frame

The camera looks from -Y at 30°. Screen right is +X.

| Rig | Key (screen azimuth / elevation above ground) | Fill | Measured result |
|---|---|---|---|
| balanced-v6 (approved Ranger; the Hobilar's `render-hobilar-color-mask-proof.py scene_lighting` uses the same positions and turns the lights with the camera) | (-195,-280,615), 3.25 MW: 124.0° / 55.4° | (260,-80,300), 0.7 MW: **24.0°, screen right** | 92.9° |
| **native-v7** (candidate ART-15) | (-330,-260,700), 4.6 MW: 131.6° / 54.1° | (-40,-500,260), 0.8 MW: front, slightly left, low | 132.6° |

native-v7 also raises the world ambient from 0.18 to 0.22. The key energy is raised for the
longer distance, so body luminance stays level: 99.3 against 101.1 on the same eight walk frames.
Both lights are aimed at the target. Neither the team mask pass nor the shadow projection
depends on the lights, so the palette and mask validators are unaffected.

**For the Hobilar agent:** apply the same key and fill positions relative to your target
(yours is at z=180, the Ranger's at z=120; add the 60 in Z), and keep turning the lights with the
camera as now. Then check with `scripts/measure-native-light.py --ranger <your frames dir>`,
changing the file glob if your frame names differ.

## Reproduce

```powershell
py -3.13 scripts/measure-native-light.py
.\scripts\render-balanced.ps1 -CandidateName <name> -Lighting native-v7 -KeyLocation '-330,-260,700' `
    -KeyEnergy 4600000 -FillLocation '-40,-500,260' -FillEnergy 800000 -Ambient 0.22 <other switches>
```

This is provisional until the author reviews it in game (CLAUDE.md: camera and light stay
labelled provisional).
