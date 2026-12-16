# How our SHCDE units get the native look (Blender scene, lighting, finish)

A guide for anyone (human or AI agent) making unit sprites that should sit next to the stock
Stronghold Crusader DE units without looking pasted on. Every number here is the working value
used by the shipped Byzantine units (Hoplite, Sentinel, Vanguard, Icon Bearer, Cataphract,
Mameluk) and the Expansion's Ranger and Hobilar.

Working code, MIT:
- https://github.com/Ensrick/llm-art-pipeline : `tools/render_sprites.py` (Blender scene, lights,
  beauty + mask passes), `tools/finish_sprites.py` (shadow, mask, compositing), `tools/pack_atlas.py`,
  `examples/sprite_scene.example.json` (the config below), and `docs/SPRITES.md` (the why behind
  each knob).
- This repo: `LIGHTING.md` (how the native light direction was measured), `WORLD_GRAPHICS_PIPELINE.md`,
  `scripts/pack_ranger_atlas.py`.

## 1. Why it works: the game's shader is unlit

DE draws units with `Unlit/TeamColour`. There is no in-game lighting on a unit, so **all light and
shadow is baked into the PNG**. Matching the native look means matching three things the stock art
already has: light direction, contrast (key vs fill vs ambient), and colour management. Get those
right and the unit reads as native at any zoom.

## 2. Camera and scale (never change per frame)

| Setting | Value |
|---|---|
| Projection | Orthographic (perspective makes reaching poses change size) |
| Elevation | 30 degrees above ground, looking from -Y |
| Distance | 30 m (not load-bearing for ortho, just avoids clipping) |
| Scale | 57.37 px per metre, one value for the whole unit (fit once against native infantry height) |
| Canvas | 384 x 384 px (256 is enough for plain walks), 2 px clear margin |
| Pivot | (192, 144) from bottom-left = projected world origin at the feet, a whole pixel |
| Atlas | 64 px per Unity unit, 2048 wide, 2 px padding |

- Facings: rotate the **rig**, never the camera or lights. Native order is
  0 right-back, 1 right, 2 right-front, 3 front, 4 left-front, 5 left, 6 left-back, 7 back.
  Rig turntable = (3 - native) x 45 degrees.
- Never recentre per pose. A moving pivot is the number one cause of in-game jitter.
- If a pose clips the margin, enlarge the canvas. Never shrink the model.
- Native frame heights at 64 px/unit for comparison: Archer 109-132, Swordsman 107-122,
  Pikeman 94-171, Horse Archer horse layer 125-166, rider layer 80-92.

## 3. Render settings

| Setting | Beauty pass | Mask pass |
|---|---|---|
| Engine | Cycles, CPU, 64 samples, adaptive off, seed 0 | same |
| Denoise | **off** (a 16-sample denoised bake read soft and yellow, rejected) | off |
| Filter width | **0.75 px** (default 1.5 smears spear shafts and bowstrings) | same |
| View transform | **Standard**, Look None, exposure 0, gamma 1 | **Raw** |
| Output | RGBA PNG, straight alpha, transparent film | RGBA PNG |

GPU Cycles gives the same look; we used CPU only to keep our own PC usable. What makes the look is the lights and colour management, not the device.

Blender 4.x defaults to AgX. AgX tone-maps highlights and shifts hue; it is the single biggest
reason a render looks "off" next to stock units. Always set Standard.

## 4. Lighting: the `hoplite-b` rig

Measured fact (`LIGHTING.md`): native units are lit from the **screen's upper left, about 135
degrees** in the image plane (0 = right, 90 = up). Our first Ranger read 93 degrees (overhead) and
looked wrong; `hoplite-b` measures 135.4 degrees on the body, matching the native mean.

All lights are disk area lights aimed at a target 1.0 m above the feet (chest height):

| Light | Offset from target (m) | Size (m) | Energy |
|---|---|---|---|
| Key | (-4.6, -2.6, 4.8) | 1.6 | 380 W |
| Fill | (-0.4, -5.0, 1.4) | 4.0 | 220 W |
| World | flat colour (0.3, 0.3, 0.3) | - | strength 0.40 |

- Remove or hide every other light in the scene (saved studio lights give misleading results).
- Area lights, not a sun: they give a direction plus a softness knob.
- **Units matter.** Rigs authored in centimetres need positions and sizes x 0.01 and energies
  x 1e-4, or the "same" rig looks completely different.
- How it was chosen: render one walk frame in facings 1/3/5/7 with several candidate presets
  (key moved left/lower, key energy traded against fill and ambient), compare at true sprite size
  beside the stock Swordsman/Archer, pick by eye. `render_sprites.py --lighting-test` does this.
  hoplite-b was the flatter candidate (less key, more fill and ambient) and it is the one that
  looked right in game.

## 5. Team colour (the other half of "looks native")

The shader is a multiply, in the PNG's RGB:

`output = sprite_rgb * ((1 - maskR) + maskR * team_rgb)`

So:
- **Render team-coloured faces as neutral bright grey**, not in a real colour, or the tint
  multiplies twice and goes muddy. Grey = 0.70 x (the face's texture luminance / that texture's
  mean luminance), which keeps the texture's light/dark grain.
- The mask is a separate `_m` PNG. **Red** = team tint (full 255 on solid team fields, antialiased
  at edges; never weaken it as a brightness control, it washes the colour out). **Green** = the
  lower-sprite cutaway ramp: `G = clamp(round(189.84 + 2.23457 * (row - pivotRow)), 0, 255)`, rows
  counted from the top. Blue and alpha unused.
- In the finished mask, weight red by body alpha / final alpha so tint never bleeds onto the
  shadow.
- Native team colours to preview against (RGB 0-1): Red .800/.109/.219, Blue .058/.572/.831,
  Orange .945/.478/.121, Yellow 1/.823/.137, Purple .654/.156/.764, Black .435/.435/.435,
  Light blue .274/.992/.984, Green .301/.831/.129.
- Calibration target from the stock Archer and Spearman: neutral team pixels have a median of
  about 128/255 (10th-90th percentile 51-190). Fix a too-dark or too-bright material at its source
  albedo, never by grading the finished sprite.

## 6. Shadow and finish

- **No outline** on world sprites.
- **Shadow:** the posed mesh's own silhouette, each vertex sheared to (x + 0.035 z, y - 0.09 z) on
  the ground, rasterised at 3x, Lanczos downsampled, composited **under** the beauty render as
  black at alpha 149/255. Leave thin held props (spear, lance, pennant) and flat ground blood out of
  the shadow. This is plain arithmetic in Pillow, no extra Blender pass.
- **Thin props:** scale only the wooden shaft faces about 1.4x radially on the render copy so they
  survive at sprite size (heads, blades and ferrules keep their size; the source model is never
  edited).

## 7. Frames and timing

- The game plays a fixed number of slots per state; each slot lasts (delay + 1) updates at about
  40 updates per second, and tables often ping-pong or hold. Budget frames around the important
  events (draw, release, impact, recovery) and check playback against the game's real delays.
- Check walk cadence against the unit's real ground speed in game, or feet slide.
- Mounted units: horse and rider are separate layers, rendered with the same camera and lights.

## 8. Checklist for a new unit

1. Fit `px_per_m` once against native infantry height; keep it forever.
2. Load the config, call the real `setup_render` and `setup_lights` (don't hand-build lights).
3. Lighting test: one frame, facings 1/3/5/7, beside stock units at 1x and 4x.
4. Team test: all 8 colours on the neutral-grey render.
5. Only then render the full bank, finish, pack, and judge it **in game**. Numbers passing is
   not acceptance; the in-game look is.
