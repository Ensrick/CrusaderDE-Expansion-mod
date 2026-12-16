# Credits and licences

The code, documentation and art created for this project are released under the MIT licence
(see [LICENSE](LICENSE)), free of charge. The items below are other people's work. Each keeps its
own licence; the conditions listed are the only extra terms that apply to it.

Updated 2026-12-16. Add a row in the same commit as any new third-party asset.

## Third-party 3D models

| Asset | Creator | Source | Licence | Used for | Our changes |
|---|---|---|---|---|---|
| "Arming Sword 241012" | leeeck | https://sketchfab.com/3d-models/arming-sword-241012-662316616b8045ba8157146acfc217cb | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) | Men-at-Arms sheathed sword (candidate renders in `output/shc2-men-at-arms/`) | Scaled and fitted to the unit's belt, rendered to 2.5D sprite frames and review images |
| "Kite shield" (Wankel Coffin Kite medieval shields) | bucklerowe | https://www.cgtrader.com/free-3d-models/military/armor/wankel-coffin-kite-medieval-shields | [CGTrader Royalty Free License (no AI)](https://www.cgtrader.com/pages/terms-and-conditions) | Optional Men-at-Arms shield (candidate renders) | Fitted to the unit's arm and recoloured for team colours, rendered to 2.5D sprites |

Licence conditions: CC BY 4.0 requires this credit, the source and licence links and a note of changes
(above). The CGTrader licence allows use inside a game but forbids redistributing the raw model files,
so the downloaded originals (`output/shc2-men-at-arms/sword-source-v1/`, `shield-source-v1/`) are not
in this repository; only our renders are.

## Game sources

| Source | Owner | Used for |
|---|---|---|
| Stronghold Crusader 2: Ranger model, animations and voices | Firefly Studios | The Ranger unit: rendered to the 2.5D sprite atlas and portraits |
| Stronghold 2: Hobilar model and textures | Firefly Studios | The Hobilar unit: rendered to the 2.5D sprite atlas and portraits |
| Stronghold Crusader 2 and Stronghold 3: knight models (inventory only) | Firefly Studios | Planned Templar and Champion; audit renders only |
| Stronghold Crusader Definitive Edition: Barracks interface art | Firefly Studios | Cropped and retiled to fit fourteen unit slots |

Stronghold and Stronghold Crusader are trademarks of Firefly Studios. This is an unofficial fan mod,
not affiliated with or endorsed by Firefly Studios. Extracted game files are not included in this
repository.

## AI-assisted textures

The Hobilar team-colour texture `team-source-gemini-x08t5n-v1` started from an image made with Google
Gemini, then edited by the author and resampled to the native UV layout
(`scripts/prepare-hobilar-user-atlas.py`).

## Runtime libraries (referenced, not included)

| Library | Author | Licence |
|---|---|---|
| [BepInEx](https://github.com/BepInEx/BepInEx) | BepInEx team | LGPL-2.1 |
| [MonoMod](https://github.com/MonoMod/MonoMod) | 0x0ade and contributors | MIT |
| [R3](https://github.com/Cysharp/R3) | Cysharp | MIT |
| Stronghold Crusader DE Script Extender (SHCDESE, PolyHook2.NET, RedBird.Core) | Rawra | See the Script Extender's repository |
| NoesisGUI, Unity engine assemblies | Noesis Technologies, Unity Technologies | Shipped with the game |

## Tools

Renders are made with [Blender](https://www.blender.org/) (GPL; its output is not covered by the GPL),
images processed with [Pillow](https://python-pillow.org/) and [NumPy](https://numpy.org/), and game
data read with [UnityPy](https://github.com/K0lb3/UnityPy).
