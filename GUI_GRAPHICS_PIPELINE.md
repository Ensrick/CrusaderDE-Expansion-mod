# Barracks GUI graphics pipeline

This is the reproducible path for the **14-niche European Barracks frame** and the Ranger's **Barracks normal/hover portrait**. It is for an artist or an AI coding agent working from the repository root. It does not rebuild the world sprite atlas, editor icon, compact recruitment detail, or selected-troop shield (`scripts/build-ranger-troop-shield.py` is a separate pipeline; its hover sprite is then replaced by `scripts/build-troop-hover-glow.py`, which adds the native K-sprite glow outline to the normal shield - GUI-12). None of the offline previews is an in-game screenshot.

Read `CLAUDE.md`, `ISSUES.md`, `installed.json`, and `ASSETS.md` first. At this writing `installed.json` says **0.3.1**. Its three relevant hashes still match the art first installed with 0.2.6:

| Installed file under `BepInEx/plugins/RangerPrototype/Assets/` | SHA-256 |
|---|---|
| `barracks-expanded-native.png` | `F046F5C60DD9B255E5A1D4EFDC4D650CA798CDF520C2C054D496F0DFE24EA86F` |
| `ranger-barracks-fullbody.png` | `117103C6F103CAE8362AEE9C88DD142460BC8FA30B335BB615BA2C6C184392AE` |
| `ranger-barracks-fullbody-hover.png` | `E9B4992C639020F8E6FC5119124067527C13EB88A7A807D91E5B0BD82FFA8BD0` |

Those PNGs are tracked at `ui-research/Assets/`. The approved AI portrait, historical comparison portrait, and recorded HUD snapshot are also tracked under `ui-research/DerivedSources/`. The `output/` tree still holds ignored game extractions and review images. Byte-identical regeneration requires the same game atlas, recorded snapshot, tracked portrait sources, and compatible Pillow/NumPy versions; rerunning an image model does **not** promise the same pixels.

## Prerequisites and source inventory

- Windows, PowerShell, Python 3 with Pillow and NumPy. For **this machine**, use the bundled interpreter below; it works with the local `.deps/UnityPy` binary dependencies. The system `py -3` is Python 3.13.5 and cannot load `.deps/_brotli`, so do **not** use it for extraction here. On a clean checkout without that incompatible `.deps` directory, an independently installed `UnityPy==1.25.3` with matching Pillow/NumPy is another route. `scripts/build-native-barracks.py` also uses `C:/Windows/Fonts/segoeui.ttf` and `segoeuib.ttf` for **preview text only**.
- The checked-in `scripts/extract-native-barracks.py` extracts the native frame and all seven portrait references from the DE install's `Stronghold Crusader Definitive Edition_Data/globalgamemanagers.assets`. It does not launch the game, checks the pinned frame hash, and refuses to overwrite differing existing crops. A new game atlas should be extracted to a separate `--output-dir` for comparison; `--allow-changed-atlas` is only for deliberate inspection of a changed game version.
- Native frame source: `output/ui-capacity-review/assets/barracks-background.png`, expected 1600×390 RGBA, SHA-256 `688A6DD86BA7287B4901C5CACA4039EC216152316E41C73E7615E4C5C717C901`. This is `UI-HUD 005`, rectangle `(2,433,1600,390)` in the game's `UI-MasterAtlas` texture. The seven stock-portrait crops used for comparison are `archer.png`, `spearman.png`, `maceman.png`, `crossbowman.png`, `pikeman.png`, `swordsman.png`, `knight.png` in the same folder. Their source keys and rectangles are in `output/ui-capacity-review/reference-assets.json`; the game supplies the actual stock portraits at runtime.
- Barracks layout preview input: **tracked** `ui-research/DerivedSources/barracks-hud-snapshot.json`, SHA-256 `B1286BD96492E93F3F617F342B483EFAEDDB5877E575ABC94EE55D497A216E31`. This is an exact copy of a headless test snapshot recording real Noesis positions, costs, and availability. A different headless snapshot can be used if it has exactly 14 entries at positions 0–13 and the current roster keys; the recruitment fixture writes those snapshots. The recorded state is a preview reference, not proof of current installed UI behavior.
- AI portrait input: **tracked** `ui-research/DerivedSources/ranger-ai15-raw.png`, **1086×1448 RGBA**, SHA-256 `55BE3E2A2090E0C4F7F9EBA2FF1E4F34DED365107E950A9B011277D5945C13D3`. It is derived from the user's **896×1200** downloaded Ranger portrait, with `output/ranger-barracks-source15/ranger-front-15-red.png` as a true 15° camera reference. The approved AI result is preserved, so its deterministic postprocessing can run in a clean checkout. The exact original image-model prompt and seed were not saved; making a **new** camera edit remains a visual, nondeterministic stage. The output angle is approximate.
- Old comparison portrait: **tracked** `ui-research/DerivedSources/ranger-level-old-barracks.png`, SHA-256 `31CFD5CA670BAC24D4FAABD4A7678C6F6423BA7C6F1ECCC50B4AB5087DEEE65C`. `scripts/process-ranger-ai15-icon.py` reads it for the contact sheet only.

Check local inputs before regenerating anything:

```powershell
$python = 'C:\Users\danjo\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe'
& $python -c "import sys; sys.path.insert(0,'.deps'); import PIL, numpy, UnityPy; print(PIL.__version__, numpy.__version__, getattr(UnityPy,'__version__','unknown'))"
Get-FileHash output/ui-capacity-review/assets/barracks-background.png, ui-research/DerivedSources/ranger-ai15-raw.png, ui-research/DerivedSources/ranger-level-old-barracks.png -Algorithm SHA256
Get-FileHash ui-research/DerivedSources/barracks-hud-snapshot.json -Algorithm SHA256
```

If the ignored **native** sources are missing, run the checked-in extractor against the user's installed game. Do not substitute the retiled frame as native input. The script writes only to `output/ui-capacity-review/assets/`, records the game file and crop hashes in `native-barracks-extraction.json`, and never launches the game. It checks the expected Barracks frame hash before writing. Use a separate output directory when inspecting a game build whose atlas changed.

```powershell
& $python scripts/extract-native-barracks.py
Get-FileHash output/ui-capacity-review/assets/barracks-background.png -Algorithm SHA256
```

## Deterministic Barracks frame

`scripts/build-native-barracks.py` crops each of the seven native arches into a curved head, straight body and plinth. It halves each 156px arch to 78px, tiles **14 arches in one row**, and lengthens only the straight section. The original 1600×390 alpha, top battlements, outside stone jambs, and right-hand panel stay byte-identical. It repairs the incomplete shadow in the first lower equipment recess by copying the adjacent **native** recess interior. Source and destination rectangles, all tile coordinates, exact-preservation assertions, and hashes are written to the candidate review directory's `provenance.json`.

The script defaults to writing the tracked `ui-research/Assets/barracks-expanded-native.png`, so explicitly set all three paths below for a safe candidate build. The extracted crops are inputs; the candidate PNG and offline review artifacts remain under ignored `output/` until reviewed:

```powershell
& $python scripts/build-native-barracks.py `
  --assets-dir output/ui-capacity-review/assets `
  --snapshot ui-research/DerivedSources/barracks-hud-snapshot.json `
  --out-dir output/candidates/native-barracks-review `
  --target output/candidates/native-barracks-expanded-native.png
Get-FileHash output/candidates/native-barracks-expanded-native.png -Algorithm SHA256
```

Expected candidate frame hash with the recorded source is `F046F5C60DD9B255E5A1D4EFDC4D650CA798CDF520C2C054D496F0DFE24EA86F`. Open `output/candidates/native-barracks-review/native-expanded-preview.png` and `native-expanded-preview-logical.png` for **offline** review. The preview is generated with the recorded snapshot and can become stale when the roster or labels change; the frame hash and preservation assertions are the frame test. The current preview uses a rounded 26×48 logical Ranger icon and 3.6px foot lift, matching the runtime sizing. Only after approving the candidate and confirming the intended change should the frame be copied to the tracked runtime asset:

```powershell
Copy-Item output/candidates/native-barracks-expanded-native.png ui-research/Assets/barracks-expanded-native.png
```

The runtime positions are in `ui-research/EuropeanBarracksCatalog.cs`: card `i` begins at `(11 + 39*i, 29)` and measures 36×108 logical pixels inside an 800×195 native panel. The seven stock portraits use one common scale, `34/133` logical pixels per source pixel, in a 34×82 viewport. Do not resize each stock unit independently; that would make a narrow Pikeman appear too large. The frame PNG contains stone slots and equipment art; card labels, portraits, hover logic, price and equipment bindings are supplied by Noesis/C# at runtime.

## Ranger Barracks portrait and hover

For the current portrait, the user first edited a real SHC2 Ranger donor render. Built-in ImageGen then used that downloaded portrait as the **edit target** and the true 15° 3D render only as camera guidance. A reusable edit brief is: *Lower the camera to a slightly elevated, more frontal view while keeping the same Ranger, anatomy, red team-colour cross, white clothing, sword in hand, bow in hand and visible sheath. Keep the complete figure, both boots, clear weapon geometry, realistic game-icon lighting and a transparent 3:4 canvas. Do not add equipment or alter the pose into a new action.* An image model may change anatomy, sword shape, bow, sheath or perspective; inspect those explicitly. Approval is a visual decision. The current AI edit must be treated as an approximate camera view, never as a measured 15° render.

The approved **RGBA 1086×1448** result is already in `ui-research/DerivedSources/ranger-ai15-raw.png`. From that tracked source, the rest is deterministic:

```powershell
& $python scripts/process-ranger-ai15-icon.py
Get-FileHash output/ranger-user-icon/ranger-ai15-barracks.png, output/ranger-user-icon/ranger-ai15-barracks-hover.png -Algorithm SHA256
```

The script asserts the current raw dimensions and alpha crop `(190,10,944,1446)`. A **new** AI render will likely fail those guards; inspect its alpha and silhouette, then update the assertions and source provenance deliberately instead of weakening them silently. `clean_alpha()` removes alpha below 16 to clear coloured edge speckles. Shared `native_icon()` in `scripts/process-ranger-user-icon.py` crops only transparent padding, scales the full figure to 106px body width, applies restrained detail sharpening on opaque pixels, adds a warm-dark silhouette stroke behind the figure (RGB 30/27/19, 72% opacity, about 1.33 source pixels), and makes a 1.19× RGB hover variant with **identical alpha**. The approved normal/hover PNGs are 112×208. The script also saves a 1086×1448 cleaned transparent master, a 896×1200 match to the user's downloaded image, a checkerboard review, a smoothly enlarged comparison, a true 1× comparison, and `ranger-ai15-provenance.json` with SHA-256 for every output.

Expected current output hashes are `117103C6F103CAE8362AEE9C88DD142460BC8FA30B335BB615BA2C6C184392AE` (normal) and `E9B4992C639020F8E6FC5119124067527C13EB88A7A807D91E5B0BD82FFA8BD0` (hover). Copy the approved pair to the tracked runtime asset paths only after reviewing both:

```powershell
Copy-Item output/ranger-user-icon/ranger-ai15-barracks.png ui-research/Assets/ranger-barracks-fullbody.png
Copy-Item output/ranger-user-icon/ranger-ai15-barracks-hover.png ui-research/Assets/ranger-barracks-fullbody-hover.png
```

Inspect `output/ranger-user-icon/ranger-ai15-checker-review.png` at full size for halos, transparent holes, a complete bow and sword, correct hand attachment, sheath clipping, feet and cross. Inspect `ranger-ai15-actual-1x.png` for readability; `ranger-ai15-native-comparison.png` is smoothly enlarged **5×** for judgment, not nearest-neighbour pixels. Compare normal and hover alpha (the script asserts exact equality). The comparison script uses a **26×48 logical display box** for the Ranger and shows its **3.6px foot lift**, matching the rounded current runtime dimensions of about **25.8×47.9** (`EuropeanBarracksCatalog.PortraitDimensions` and `RangerFootLift`). This display box does not resize the 112×208 source icon or alter its normal/hover hashes. Real game-scale QA belongs to the user. The selected-unit troop shield is now a separate 100×190 plate composite; changing this Barracks portrait does not automatically rebuild that shield.

## Install and QA without desktop interference

The current canonical installer is `scripts/install.ps1`. **Do not use** the historical `install-ranger-ai15-icon.ps1`, `install-ranger-icon-choice.ps1`, or `install-barracks-gui-qa.ps1`; their version guards and file sets predate 0.3.1. Merely rebuilding an image or showing a preview does not change the installed game.

For one user-approved GUI change, follow the one-issue/one-build loop in `CLAUDE.md`: bump `runtime/PluginInfo.cs`, add a `CHANGELOG.md` entry, make only the chosen art/code change, then use the canonical installer while the game is closed. It audits the release build and approved atlas/audio, backs up changed installed files, copies and verifies hashes, and writes `installed.json`. `-DryRun` avoids copying into the game but still **stamps** `runtime/info.json`; use it knowingly.

```powershell
.\scripts\install.ps1 -DryRun
.\scripts\install.ps1 -Change "<ISSUE-ID>: <one concise GUI-art change>"
.\scripts\test-headless.ps1 -Recruitment
```

Only `scripts/test-headless.ps1` may launch the game for automation; it runs hidden and refuses an existing process. Never focus, move, minimise, stop, or attach to the user's game. For a GUI change, inspect the result JSON for Barracks layout/hover and paid-purchase stages. The trailing visual-motion audit can fail in batch mode because **both Ranger and native Archer lack a bound renderer there**; that is not a visual pass or a reason to open a window. The user performs visible QA on frame alignment, icon scale, outline, hover brightness, equipment highlights and selected-unit presentation. Record their verdict in `ISSUES.md`; do not mark art verified from an offline sheet or headless Noesis measurements alone.
