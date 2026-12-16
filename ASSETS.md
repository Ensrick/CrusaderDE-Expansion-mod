> **Superseded 2026-12-16 by the author:** the repository is public under MIT and all created art is
> committed. Credits and third-party licences: `CREDITS.md`. The policy below is kept as history only.

# Asset policy

This mod builds Stronghold Crusader DE units from 3D models in other Firefly Stronghold titles
(Stronghold Crusader 2, Stronghold 2, Stronghold 3). The rule that governs what may be published:

> **Derived forms travel. Originals stay on the author's machine.**

**Correction 2026-09-22:** this rule is a *git hygiene* rule, not a licence. Firefly's help-centre FAQ
545 (quoted in `FIREFLY_PERMISSION.md`) requires express written permission for any use of their
assets, forbids modifying them unless authorised, and forbids monetisation. That covers the rendered
sprites (modified) and the donor audio (originals) alike.

**Release basis, decided by the author 2026-09-22 (`LEGAL-01`).** An earlier version of this section
claimed the mod released "in reliance on Firefly's Content Creator Policy". **That was wrong.** Read at
source, that policy is about video monetisation, and its mod phrase sits under **Non-Commercial**,
restricting mods to being free - it grants nothing. Asset use is governed by FAQ 545, which requires
express written permission.

So, stated plainly: **the mod releases without permission**, as a considered risk decision. It rests on
~15 years of non-enforcement against fan projects, on Firefly's stated concern in FAQ 545 being content
that "goes against our values" rather than revenue, on the request having been sent, and on a **standing
commitment to take the mod down immediately if Firefly objects**. Silence is never recorded as consent.
The repository still carries only the transformed, mod-specific output, never the extracted source it
was made from.

**Consequence for the public repositories.** Going public is a *separate* decision from releasing the
mod, and it is not satisfied by this policy. Firefly-derived art is currently **tracked**: the Ranger
atlas (`atlas.png` 11.6 MB, `atlas_m.png` 4.9 MB), seven `ui-research/Assets/*.png` including DE's own
retiled Barracks frame, and two `ui-research/DerivedSources/*.png` - about 18 MB in total. Deleting
them in a new commit would **not** be enough, because a public repository exposes all history. Only
4 of 30 commits touch those paths, so a `git filter-repo` purge is contained. **Until that purge runs,
neither remote may be made public.** The end state is a public repository of code and docs with no
donor-derived art in it or behind it - which is only useful to anyone once the generator exists.

**2026-09-24 re-inventory (`HISTORY_PURGE_PLAN.md`, plan only):** the author has decided that Firefly
assets never go in git. The art is now 33 paths in **6 of 206** commits, 19.1 MB packed (27
`ui-research/Assets/*.png` including the Hobilar GUI art). A second category was found: **74 Ghidra
listings of Firefly's `CrusaderDE.dll`** (`runtime-research/native-*.txt`), recommended for the same
purge. Measured on a throwaway mirror clone, the pack shrinks from 21.08 MiB to 1.85 MiB.

## What is in this repository

| Tracked | Why it is allowed |
|---|---|
| `output/ranger-atlas-balanced/` (`atlas.png`, `atlas_m.png`, `atlas.json`) | The rendered **2.5D sprite** form: Blender renders of a donor model posed to the native Archer frame set, then packed. A new work, not a copy of a donor file, and the mod cannot be rebuilt without it. |
| `ui-research/Assets/ranger-*.png` | Rendered 2.5D Ranger portraits/icons, plus AI-adjusted GUI variants. Derived, not original. |
| `ui-research/DerivedSources/ranger-*.png` | Derived 2.5D GUI checkpoints needed to deterministically rebuild the approved Barracks icon; these are not donor 3D models or original textures and are not installed as loose extras. |
| `ui-research/DerivedSources/barracks-hud-snapshot.json` | Recorded 14-slot Noesis layout values used only to reproduce the offline Barracks preview; no donor art or game binary data. |
| `ui-research/Assets/barracks-expanded-native.png` | The base game's own Barracks frame, cut and **retiled** to 14 arches. A modification of DE's UI art of the kind every UI mod ships, not the shipped original file. |
| All `.cs`, `.ps1`, `.py`, docs | The author's own work. |

## What never leaves the machine

| Ignored | Reason |
|---|---|
| `source-assets/`, `vendor/`, `.deps/` | Donor game extractions, donor 3D models and textures, importer plugins, vendored decompiler output. These **are** the originals. |
| `output/ranger-audio/` and every `*.wav` / `*.ogg` / `*.mp3` | The 65 Ranger voice and combat clips are **decoded originals** from the donor game. They are never committed, never released as loose files, and never attached to a release. |
| `*.gr2`, `*.blend`, `*.fbx`, `*.dds`, `*.tga`, `*.max` | Donor source geometry/texture formats, wherever they land. |
| Everything else under `output/` | Generated review sheets, previews, headless logs, backups: noise, and much of it contains intermediate donor art. |

## The audio ships with the mod

**The Ranger's 65 voice and combat clips are part of the unit and go out with every build.** A Ranger
without its voice is not the mod. Nothing here removes them; the policy is only about the *route* and
the *form* they travel in:

- **Route:** author's machine -> build -> installed plugin. Not through git. `scripts/install.ps1`
  reads the pack from the local `output/ranger-audio/` and installs it, exactly as it does today.
  Git simply never becomes a copy of the originals.
- **Form: one packed container, `RangerAudio\RangerVoices.dat`. Changed 2026-09-22 (ASSET-01).**
  The earlier decision shipped 65 loose `Ranger_*.wav`, which the author accepted as a risk. Of
  everything in the package those were the weakest item: the sprites are at least re-rendered
  from a model, a wav is a byte-identical copy of Firefly's original, sitting in a folder ready
  to drag out. The container holds raw PCM samples under a SHA-256 keystream, and
  `RangerVoicePack.cs` decodes **one clip at a time, in memory**, building a Unity `AudioClip`
  directly. **No playable audio file is installed, and none is written at runtime.**
  This works because `MyAudioManager.LoadClip(string)` is the single leaf loader for all
  speech; hooking it means the game's own channel, volume, unit-speech, pause and music-fade
  logic still run untouched, and only the clip is substituted. Loose clips stay as a runtime
  fallback so an older install keeps working, but the installer refuses to create one.
  **It is obfuscation, not security** - the key ships in the DLL and the samples are in memory
  while a line plays. The point is that the distributed package contains no audio file.
  Build with `py -3.13 scripts/build-voice-pack.py`; the container and its manifest are
  ignored by git like every other donor-derived artefact.
- `output/color-detail-review/animation_smoothness_audit.py` - the only producer of
  `ranger-smooth-visual-mapping.json`, the 1,392-entry mapping that `scripts/render-balanced.ps1`
  and every validator require.
- `output/team-color-audit/proposals/propose_cloth_texture_512.py` - produces the selected 512px
  cloth texture.

They are now tracked **in place** (see the `!output/**/*.py` rule in `.gitignore`) so their paths stay
exactly as the pipeline and its docs refer to them, while git protects them from an `output/` clean.
They still carry absolute machine paths; those must be scrubbed before this repo is ever made public.
