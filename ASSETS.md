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
- **Form: loose `RangerAudio\*.wav` beside the DLL. Decided 2026-09-21 by the author**, who judged
  the exposure acceptable: "we'll have to risk loose audio files. It's not like loose wav voice
  files are going to cause a stir." `ASSET-01` is closed as an accepted risk, **not** a release
  gate.

  The alternative was embedding the clips as assembly resources. It was investigated and would not
  have delivered what it promises: the engine's `MyAudioManager.PlaySpeech` takes a **file path**,
  so embedded clips would still have to be unpacked to a cache directory at runtime. That moves the
  loose files rather than removing them, in exchange for real risk of silencing the unit. Revisit
  only if Firefly or a distribution platform actually objects.

  This does not loosen the rule above it: the **route** is unchanged. The clips still travel from
  the author's machine into the build, never through git, and are never attached to a release as a
  standalone download.

## Consequence: a fresh clone cannot complete an install

Because the pack is local-only, a clone builds and passes the audits but cannot finish an install
until `output/ranger-audio/` is present. That is intentional, and it only affects a clone on another
machine - the author's working copy has it.

**Correction (2026-09-21).** An earlier version of this section claimed "the pipeline scripts that
produce it are tracked (`extract_ranger_audio.py` and the `*.py` render/pack chain)". That was
wrong. `extract_ranger_audio.py` and the root-level render/pack chain are tracked, but a reproducibility
audit found **27 further generator scripts living inside the gitignored `output/` tree**, two of which
the documented world-sprite bake cannot run without:

- `output/color-detail-review/animation_smoothness_audit.py` - the only producer of
  `ranger-smooth-visual-mapping.json`, the 1,392-entry mapping that `scripts/render-balanced.ps1`
  and every validator require.
- `output/team-color-audit/proposals/propose_cloth_texture_512.py` - produces the selected 512px
  cloth texture.

They are now tracked **in place** (see the `!output/**/*.py` rule in `.gitignore`) so their paths stay
exactly as the pipeline and its docs refer to them, while git protects them from an `output/` clean.
They still carry absolute machine paths; those must be scrubbed before this repo is ever made public.
