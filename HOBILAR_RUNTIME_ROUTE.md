# Hobilar runtime route (offline audit, 2026-09-22)

This is the path from a rendered Hobilar atlas to a testable unit. It does **not** claim a Hobilar is installed. `HOBILAR_CLAUDE_HANDOFF.md` owns the art and motion acceptance criteria. This audit did not launch the game or change any Ranger runtime source.

## Verified native carrier facts

| Contract | Evidence |
| --- | --- |
| Native carrier `CHIMP_TYPE_KNIGHT = 28`; editor mapper `MAPPER_PEOPLE_KNIGHTS = 276`; body file `GM_BODY_KNIGHT = 44` | `vendor/runtime-research/Serpens66/_inspect/AssemblyCSharp/{CrusaderDE/MainViewModel.cs,Enums.cs}` and SE `Interop/Enums.cs` |
| `spriteLoader` registers `addGMFile(1823, "body_knight", GM_BODY_KNIGHT, dashFormat: true)`; this scans names `body_knight-0` through `body_knight-1823` and optional `x` alternate names. | `vendor/runtime-research/Serpens66/_inspect/AssemblyCSharp/spriteLoader.cs:295,540-609` |
| `SpriteMapping.SetBodySprite` passes `image - 1` into `GetGMSprite` for body file 44. | `vendor/runtime-research/Serpens66/_inspect/AssemblyCSharp/SpriteMapping.cs:298-309,410-466` |
| The prior extracted asset inventory reports 2,080 Knight sprite objects, versus 1,824 primary slots. The additional 256 are **likely** `x` alternates; their exact names have not been independently enumerated in this audit. | `output/color-detail-review/native-sprite-inventory.json`; source `resources.assets` |
| The installed native DLL audited by the existing tools has SHA-256 `FBCB93195FC7EFCA9BDAC5204852EFDD76F9818F59A6711750D77C9CEF2831E2`. Vtable entry 28 points to Knight update RVA `0x1493E0`, length `0x1003`, SHA-256 `7CD35585FF4B4FFCA32E90DBC03A3B07D27ECB2831CC14AF04E090E050590A98`. | Read-only `inspect_native_archer.py` PE/vtable/disassembly helper applied to entry 28 on 2026-09-22. |

The Knight update jump table at RVA `0x14A330` (selector at `0x14A368`) maps native states `0, 1, 3, 101, 105, 106, 107, 108, 109, 110, 111, 112–116, 122` to distinct branches. Its 128-byte SHA-256 is `D265AA668CA45894F874AA22B76A4CE93488F7E8A00E9539C246E09758AE4470`. Reproduce the read-only probe with `py -3.13 runtime-research/probe_native_knight.py` from the repository root. It prints JSON and makes no files. These are **verified branch addresses**, not yet verified gameplay names for every state:

| Native state | Branch RVA | Direct image formula seen there (one-based image ID) |
| --- | --- | --- |
| 1 | `0x149EF0` | `0x179 + phase×8 + facingTerm`, or `0x449 + phase×8 + facingTerm` |
| 3 | `0x149E0F` | `0x17A + phase×8 + facingTerm`, optionally `+0x2D0` |
| 106 | `0x149C42` | `0x239 + phase×8 + facingTerm`, or `0x509 + phase×8 + facingTerm` |
| 107 | `0x1498AB` | `0x239 + phase×8 + facingTerm`, optionally `+0x2D0` |
| 111 | `0x14A0D2` | `0x599 + phase×8 + facingTerm`; final fallback `0x659 + facingTerm` |
| 112–116 | `0x14A1CF` | `0x659 + phase×8 + facingTerm`; final fallback `0x719 + facingTerm` |

The relevant byte tables are RVA `0x32F400` (phases 1–12), `0x32F480` (1–13), `0x32F500` (13–24), `0x32F1F8` (1–18), `0x32F540` (1–18 with holds), and `0x32D670` (1–24). The two 24-phase branches appear to address the final 384 primary entries, but the precise cause-of-death mapping and `facingTerm` convention still require a native Knight trace or matching sprite contact sheet. **Do not assign action names to index ranges from arithmetic alone.** State 0/101/105 and helper calls also set visuals indirectly; the six formulas are not a complete atlas map.

An attempted direct `UnityPy` name enumeration failed before reading assets because `.deps/_brotli` is compiled for Python 3.12 while this workstation's `py -3.13` is the only registered Python. The existing inventory count is still usable as prior evidence; the 256 alternate-name inference remains unverified.

## Minimal implementation order

1. **Finish the atlas contract offline.** Record every actual `body_knight-N[x]` requested for native idle, walk/canter, attack, impact, death and corpse. Pair each native index with the approved SH2 rider/horse/flag pose and preserve the common ground pivot. A read-only `resources.assets` contact sheet plus a future **headless** Knight frame trace should settle direction and state labels. Validate complete normal/alternate coverage before making the card buyable.
2. **Add a typed identity, preserving saves.** `runtime/VariantIdentities.cs` v2 stores only a set of global IDs, all assumed Ranger. Extend to key per unit (for example `sh2:hobilar`) with a versioned loader that reads v1/v2 as Ranger. Keep origin building global ID. `runtime/Plugin.cs:IsRanger` and `OnTransition` currently assume Archer and remove tags on any non-Archer transition. A Knight-tagged unit must survive its carrier's valid transitions and must never tag an ordinary Knight or a reused unit slot.
3. **Reuse the audited purchase path for the Knight carrier.** `runtime-research/NativeRangerRecruitment.cs` resolves native purchase RVA `0x190CA0` against its function hash and captures an exact `OnUnitTransition` **Pre** event with `UnitTransitionSource.EuropeanBarracks`. Generalize the request to include variant key, owner, Barracks global ID and amount; inside the same engine lock temporarily set only the Knight's gold/goods costs, call native purchase with troop type 28 (`queryOnly=1` for availability, `0` to buy), then restore Knight tables in `finally`. Tag only the captured successful reservation. SE `GameUnitManagerAPI.SetUnitGoodCosts` documents `_SE_REQUIRE_HORSE` in the **fourth** goods slot; Hobilar's intended cost is spear + leather armour + horse. Verify native stable charge and exact receipt before enabling purchase. `RangerModdedUnitSettings.cs` currently rejects the horse marker and must gain a per-unit settings contract later.
4. **Route visuals by both file and identity.** `runtime-research/PrivateSpriteRuntime.cs` presently reads `RangerAtlas`, demands `body_archer-N[x]`, and intercepts only `GM_BODY_ARCHER`. Extend the one existing `SpriteMapping.SetBodySprite` hook to choose a separate `HobilarAtlas` only when file 44 belongs to an exact Hobilar global ID. Create separate `Unlit/TeamColour` materials with the Hobilar `atlas_m.png`; retain native `renderer.color` and transparency from the original call. Leave stock Knight and Ranger atlas/materials untouched. Cross is team-mask R only on the front; moving pennant fabric has team-mask R in all applicable actions; horse, spear shaft, back and shadow have R=0.
5. **Activate the already visible Barracks/editor entries only after steps 1–4.** `ui-research/EuropeanBarracksCatalog.cs` has `planned:hobilar` in the 14-slot row, but `Implemented` excludes Planned and `RangerHudAdapter.TryActivateRecruitmentEntry` rejects it. Promote that one card to a real variant, supply normal/hover/selected portraits and live cost/availability using Knight mission slot `troop_types_available[6]`. The editor uses `EditorUnitsTabActive` (`MEMode=1`, `SubMode=26`, `buildScreenID=16`); add a Hobilar button that arms native mapper 276 **and records the exact variant key**, since mapper 276 also belongs to ordinary Knights. Scope the native `OnUnitCreate` Post tag and placement ghost to that armed variant only. Keep the popup small and on the Units tab.
6. **Install a separate dev candidate.** The canonical `scripts/install.ps1` currently validates/installs RangerAtlas names only, so add Hobilar assets as an additional versioned input without changing approved Ranger files. Update version/change tracking and run `scripts/test-headless.ps1 -Editor` then `-Recruitment` after implementing matching Hobilar audit stages. The script refuses an existing game and starts Steam's app only with `-batchmode -nosound`; no other game launcher is allowed. User-visible QA remains with the user.

## Specific unresolved runtime gates

- Full Knight native action table, alternate-frame selection, facing order, and hit/recovery timing remain **unverified**. The jump table proves where to probe; it does not prove full game behavior.
- Whether a Hobilar should exactly inherit Knight attack/charge mechanics and how its lighter balance differs is a design and runtime check. No custom cavalry behavior should be inferred from the SH2 animation names.
- Horse payment can use the SE fourth-slot marker, but stable inventory release, cancellation and save/load need observed receipts. The future Templar/Champion mount/dismount feature is separate from the first mounted-only Hobilar candidate.
- The world `TeamColour` shader supports per-player tint; current Noesis GUI PNGs are static and GUI-10 tracks team-colored icons separately. A neutral GUI icon plus per-owner composition is needed for matching UI color.
