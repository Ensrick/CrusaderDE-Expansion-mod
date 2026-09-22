# Ranger equipment/death and roster expansion review

2026-09-21. The approved Ranger artwork remains installed and hash-identical. These art and GUI candidates are isolated, offline previews. The only installed change from this follow-up is the previously requested Swordsman-equivalent unit melee, which passed gameplay and editor headless acceptance.

## Bow

[Animated draw/release comparison](output/ranger-bow-preview/bow-flex-preview.gif) · [Native Archer / approved Ranger / candidate](output/ranger-bow-preview/bow-comparison-d03.png)

The candidate enlarges the bow's limbs by8% and lightens the existing wood texture. The central grip and body animation remain exact. A new non-team-coloured string follows the actual arrow nock; limb bending preserves the cord length, then relaxes on release. The source bow was completely rigid and had no string geometry. Camera, character scale, selected lighting, cloth and sword treatment are retained.

The GIF uses illustrative offline timing. Before full export, the procedural deformation must be connected to the production render path and checked against the native firing phase in all8facings. The preview scene alone is not an installed animation change.

## Death and blood

[New ranged fall, facing3](output/ranger-arrow-death-preview/arrow-death-d03-neutral.gif) · [Facing0](output/ranger-arrow-death-preview/arrow-death-d00-neutral.gif) · [Contact sheet](output/ranger-arrow-death-preview/arrow-death-d03-contact.png)

This uses the real shared donor `death_arrow_2` animation: a chest reaction followed by a backward fall. The actual donor arrow is15%larger and embedded in the animated chest. It is an authored animation, not a physics simulation. Body heights and final horizontal torso alignment were checked across both preview facings; the apparent crouch in one still is foreshortening. The inherited retargeted mesh has minor ground overlap, documented in the detailed review.

Blood is an authored ground-plane pool matched to extracted native Archer/Swordsman colours and end-pose behavior. It appears in the final two poses and stays in the corpse image. A separate [blood-only comparison for the approved melee corpse](output/ranger-arrow-death-preview/melee-blood-only/melee-blood-corpse-comparison.png) preserves its body pixels, approved fall and shadow. [Native examples](output/ranger-arrow-death-preview/native-blood-reference-sheet.png) show the reference.

Both kinds of death are previewed, but runtime integration remains outstanding: bake all8facings, classify the native death cause, select the proper track and retain it through corpse/fade/save/load. The arrow must not appear during melee deaths. [Detailed provenance and validation](output/ranger-arrow-death-preview/REVIEW.md).

## Perceived sheath

The inspected back container is a quiver. Its [optional enlargement](output/ranger-bow-preview/optional-quiver-comparison.png) changes only that shell, leaving the arrows and body intact. It is labelled separately because it is not a verified sword-scabbard fix. The approved production quiver remains unchanged.

## Expanded interface and content plan

[Interactive offline GUI study](output/ui-capacity-review/index.html) · [Layout comparison](output/ui-capacity-review/layout-comparison.png) · [Source audit and implementation plan](UI_CAPACITY_RESEARCH.md)

Ten smaller cards fit one row. A two-row8×2catalog fits16entries per page in the current recruitment footprint. Retaining the native seven-unit panel on a Standard tab preserves the existing controls while a Custom catalog provides room to grow. The illustrated All view needs production routing that respects the exact selected building; extra pictures alone cannot extend the native seven handlers. Numbered entries in the review are capacity placeholders, not implemented units.

[Complete expansion roadmap](EXPANSION_ROADMAP.md) records all requested infantry/cavalry/Arabic/brigand/lord/building/AI/AIV ideas, with siege last. Men-at-Arms cost **spear+leather armour+sword**, are sturdy and more expensive, and leave Spearmen useful as cheap infantry. They use team-colour clothing and a fixed white cross. Cataphract is the requested name for the SC2 Sassanid Knight. Mounting, area effects and economic production are separate gameplay projects, not automatic effects of importing models.

SC2/SH3/SH2 donors are installed and indexed. [SH2 import research](SH2_IMPORT_RESEARCH.md) identifies actual horse/rider/lance/bow files and a promising published GR2 importer; successful conversion and animation mixing are not yet proven.

## Installed melee update

Release build: zero warnings/errors. Gameplay `20260921-144150` and editor `20260921-144341`: PASS. Tests measured actual native HP loss equal to a Swordsman across three target types, live/configured rows and downstream modifiers; natural state106 combat confirms the route too. Save/load, original-unit isolation, voices, steel clashes, movement and existing death behavior passed their current checks.

All72installed files match their sources;71are unchanged from the approved art deployment, with only the DLL changed. Full record: `output/swordsman-melee-installed-manifest.json`. [Stats and remaining limitations](RANGER_STATS.md): unit melee is updated; structure damage remains the existing Archer-carrier behavior.
