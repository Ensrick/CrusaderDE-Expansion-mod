# Hobilar white-tabard candidate: headless handoff

This is a **3D review render**, not an installed unit or a finished DE sprite set. It uses the actual Stronghold 2 light-cavalry rider and horse GR2s. The rider's brown leather coat and skirt are recoloured ivory with preserved folds, and a separate UV mask selects the cross for simulated team colour. The source DDS alpha remains untouched because it stores **specular data**, not team selection or opacity. No generated character art is involved.

For the current red-team review, open [the neutral-background sheet](output/sh2-hobilar/candidates/hobilar-coat-v2-exposure0-review.png). Transparent mounted and close-front PNGs are beside it. Blue-team proof is `output/sh2-hobilar/candidates/mounted-blue-v2-20260922-blue.png`; it uses the same diffuse texture and a different shader tint through the same mask.

## Local prerequisites and provenance

- Stronghold 2 installed at `C:\Program Files (x86)\Steam\steamapps\common\Stronghold 2`; donor models and textures stay local/ignored per `ASSETS.md`.
- Blender **5.2** at `C:\Program Files\Blender Foundation\Blender 5.2\blender.exe`. Run only `--background --factory-startup --threads 2` with BelowNormal priority. Do not open its UI.
- Python 3.13 with Pillow and NumPy for `scripts/build-hobilar-white-teamcross-v2.py` and `scripts/compose-hobilar-review.py`.
- Native GR2 addon clone in ignored `output/hobilar-gr2-importer/`, pinned to `aec91bbd8e244d82277d1f5435dc20feff3086f9` from `https://github.com/Rasetsuu/blendergranny.git`. The preview script adds this local clone to Blender's Python path; it does not install the addon globally. The clone is an explicit prerequisite on another machine.

Donor inputs are `meshes/units/models/light_cavalry.high.GR2`, `light_cavalry_lance.GR2`, `light_cavalry_shield.GR2`, and `light_cavalry.dds`; `meshes/units/animals/horse_light_cavalry.GR2` and `.dds`; `meshes/units/animations/soldier/lc_idle_1.GR2`; and `meshes/units/animals/horse_ha_idle_look.GR2`. The horse and rider idle clips are imported at **frame 12**. This proves a still can be composed from genuine donor geometry and animations; synchronized action timing and hand attachments are not established.

## Recreate the reviewed candidate

From the repository root in PowerShell, build the UV texture and independent cross mask:

```powershell
py -3.13 scripts\build-hobilar-white-teamcross-v2.py
```

The script writes ignored review files under `output/sh2-hobilar/`. Its JSON manifest records source and output hashes. The two inputs for Blender are `light_cavalry-white-teamcross-v2.png` and `light_cavalry-white-teamcross-v2-mask.png`. The **default importer V flip must remain enabled**. Our no-flip diagnostic wrongly mapped coat art onto helmet/boots and lost the chest cross. In Blender, `Image.alpha_mode = 'CHANNEL_PACKED'` is essential: otherwise the coat's specular-alpha zero premultiplies white RGB to black. Team colour comes solely from the separate mask, not diffuse alpha.

Render a red mounted candidate without touching the installed game or approved Ranger files:

```powershell
$candidateDir = Join-Path (Get-Location) 'output\sh2-hobilar\candidates'
New-Item -ItemType Directory -Force -Path $candidateDir | Out-Null
$blenderPath = 'C:\Program Files\Blender Foundation\Blender 5.2\blender.exe'
$renderArgs = @(
  '--background','--factory-startup','--threads','2',
  '--python','scripts\preview-hobilar.py','--',
  '--name','hobilar-v2-mounted-yourname',
  '--texture','output/sh2-hobilar/light_cavalry-white-teamcross-v2.png',
  '--mask','output/sh2-hobilar/light_cavalry-white-teamcross-v2-mask.png',
  '--team','red','--rotation','20','--exposure','0'
)
$process = Start-Process -FilePath $blenderPath -ArgumentList $renderArgs `
  -WorkingDirectory (Get-Location).Path -WindowStyle Hidden -PassThru `
  -RedirectStandardOutput (Join-Path $candidateDir 'hobilar-v2-mounted-yourname.log') `
  -RedirectStandardError (Join-Path $candidateDir 'hobilar-v2-mounted-yourname.err')
$process.PriorityClass = 'BelowNormal'
$process.WaitForExit()
if ($process.ExitCode -ne 0) { throw 'Headless Hobilar render failed; read the candidate logs.' }
```

The transparent result is `output/sh2-hobilar/candidates/hobilar-v2-mounted-yourname-red.png`; the script refuses to overwrite an existing render. For the front rider-only inspection, use a new `--name`, plus `--rider-only --rotation 0`. For blue, use a new `--name` and `--team blue`. `scripts/compose-hobilar-review.py --mounted <red-mounted.png> --front <red-front.png> --out <review.png>` builds the neutral-background two-panel review sheet.

## Camera, light, and what the image establishes

The camera is orthographic, **30° above the ground** and aimed from negative Y. The rider/horse turntable rotates **20°** for the mounted three-quarter image and **0°** for front inspection. The preview starts from the Ranger balanced key/fill positions and energies, scaled to this donor's bounds, with white AREA/DISK lights, 64 Cycles CPU samples, no denoising, transparent film, Standard colour transform and zero exposure for the final sheet. It **re-aims the fill** and uses a Medium High Contrast look, so this is a readable Hobilar material preview, **not** a byte-identical implementation of the approved Ranger `balanced-v6` light rig. See `WORLD_GRAPHICS_PIPELINE.md` before building final eight-facing world sprites.

The white cloth and red/blue cross visibly follow the rider mesh in the headless still. Team tint here is a **shader simulation** using palette red `(0.800, 0.109, 0.219)` or blue `(0.058, 0.572, 0.831)`; the future DE sprite pass must put the selection into mask R and verify it in-game. The horse texture remains native. Lance and shield meshes import, but their donor origins are detached from the rider's hands; `scripts/preview-hobilar.py` hides them by default. Hand-bone mounting, timed rider/horse motion, all eight directions, shadow reconstruction, final sprite packing and game behaviour remain separate work. Do not install this still as a unit.

## Front-only cross on the user-edited atlas

The latest user-edited Hobilar atlas (`Gemini_Generated_Image_x08t5nx08t5nx08t.png`, 1024×1024) was downsampled to the native 256×256 UV layout with `scripts/prepare-hobilar-user-atlas.py`; original SH2 specular alpha was restored. Imported GR2 front and back torso faces reuse the same UV island, so erasing the cross in this single image removes it from both sides.

For a **preview only**, `scripts/preview-hobilar.py --team neutral --back-crossless-preview` assigns a separate material to 44 back-facing torso triangles (normal Y > 0.05, torso UV island). That material neutralizes saturated red while retaining most cloth fold shading. The front uses the unchanged artist texture. A 768 px, 24-sample front comparison changed only 9 pixels by at most one channel value; the back render has no visible red cross. The relevant files are `output/sh2-hobilar/candidates/hobilar-gemini-front-nocross-test1-neutral.png` and `hobilar-gemini-back-nocross-test1-neutral.png`.

The artist's red paint is a placement guide, **not** the final team-colored diffuse. For production, derive a neutral front diffuse plus a cross selection mask, assign that mask only to front torso faces, and render a zero mask on back torso faces. Apply the split to every animation and direction before the DE sprite atlas is built. The procedural no-cross preview alone does not implement or validate the in-game mask.

The reviewed sheet SHA-256 is `DF863367B8D0BF58B7F86C8F7420FDA934303849C611D2CDEAFBA85BFC20423F`. Its transparent red mounted/front sources are `18512B39FB5F31E7F551D8AF8D4E305D634A5F0BA90E77665776E09781AD38C1` and `8527EE324A6CB472C5994516044FE758237E0E6659BBEAE614DD157511B00E3A`. The blue mounted proof is `CD3BFC9124E5A26DBA4C0A6DB1B754588FE3E826289C417AEA5FF9EA3A56EF6C`.
