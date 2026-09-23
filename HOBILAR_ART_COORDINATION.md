# Hobilar 2D/3D collaboration protocol

Updated 2026-09-23. The author assigned **Codex/Astra the 2D art and textures** and **Claude the
implementation and 3D work**. The author performs visible in-game QA. This protocol lets both
agents work in the same workspace without silently changing one another's inputs or combining
several visual changes in one installed build.

## Shared state and ownership

| Source | Owner / meaning |
| --- | --- |
| `installed.json` | Installer-owned authority for what the author has in game. Never infer installation from an offline candidate. |
| `ISSUES.md` | Shared task register. One ID per installed QA change; use the user's latest wording. |
| `HOBILAR_MOUNTED_CARRY_CLAUDE_HANDOFF.md` | Claude's immediate 3D task, `UNIT-05l`, with frozen baseline, references and acceptance checks. |
| `HOBILAR_2D_ART_PLAN.md` | Codex/Astra's offline source-art plan for `UNIT-05m` and `UNIT-05n`. |
| `HOBILAR_CLAUDE_REQUESTS_FOR_2D.md` | **Claude writes**, Codex reads. Exact requests for a texture, UV mask or 2D finishing source. |
| `HOBILAR_CODEX_2D_DELIVERIES.md` | **Codex writes**, Claude reads. Candidate paths, hashes, previews and caveats. |
| `HOBILAR_CLAUDE_HANDOFF.md`, `HOBILAR_STATUS.md`, `QA_PLAN.md` | Claude updates implementation/render status and the single installed QA target. Codex does not overwrite Claude's active edits. |

Only the named owner edits a request/delivery log. Read the other log at the start of a work
session and before using an asset. Each request or delivery gets a stable ID (`ART-HOB-001`,
etc.), an issue ID, date, status and exact paths; append a new dated note to revise an entry
instead of rewriting history. If work overlaps, write a new candidate directory and link it.
The shared checkout also has a shared Git index: stage and commit only explicitly named owned
paths (`git add -- <paths>` and `git commit --only -- <paths>`), inspect the resulting commit's
file list, and avoid `git add -A` while another agent is working. This keeps 2D delivery notes
out of unrelated implementation commits.

## Asset contract

1. Claude requests 2D work in `HOBILAR_CLAUDE_REQUESTS_FOR_2D.md` with the source game's asset
   path and UV guide, exact pixel dimensions, color space/alpha, which pieces may change, team
   mask channel and expected final use (world sprite, GUI icon or portrait). Include one or more
   reference renders and the desired viewing angle/pose when relevant.
2. Codex/Astra produces the texture or 2D art in a **new local directory** under
   `output/sh2-hobilar/2d-candidates/<issue>-<name>-vN/`, then writes a delivery card in
   `HOBILAR_CODEX_2D_DELIVERIES.md`: neutral/mask/preview paths, SHA-256 hashes, dimensions,
   source/UV guide, altered regions, team-color intent and what was visually checked. Codex
   may use image generation as an aid, but the delivered pixels must fit the actual UVs and
   cannot replace the real 3D pose, weapon or horse geometry. Do not change a delivered file
   in place; a revision is `vN+1`.
3. Claude verifies the file hashes, UV alignment and mask channels before integrating. Pin
   the selected candidate/hash in the render job manifest, report the integration in Claude's
   request log and keep the 3D bake in a new output directory. If a texture is unsuitable,
   request a revision with a preview and a specific problem; do not silently paint over it.
4. Show the author material previews when a choice is visible, and proceed with the best
   candidate within the authorized scope. The author judges **one installed change at a time**.
   Headless tests prove routing and persistence,
   not color, wind direction or sprite appearance. Update `ISSUES.md` only to `Verified` after
   the author's in-game verdict.

Per `ASSETS.md`, donor originals and modified source **textures** remain local/ignored; only
the approved rendered 2.5D outputs and code/docs may be considered for git. The request and
delivery docs are tracked, but their local PNG paths are not a remote transport mechanism.
Both agents must use this same workspace for local handoff; if one moves to another checkout,
ask the author to transfer the exact hashed local candidate before claiming integration.

## Current queue and boundaries

| ID | Current state | Owner and next action |
| --- | --- | --- |
| `UNIT-05a` | Installed **0.8.14**, visible QA pending. | Author tests current idle pennant; no other install meanwhile. |
| `UNIT-05l` | 3D mounted carry and rearward pennant, offline proof next. | Claude owns 3D proof/render/atlas. Codex does not independently alter the lance or flag geometry. |
| `UNIT-05m` | Future horse coat variants: current, black, grey, white; black mane/tail. | Codex makes UV-correct 2D coat candidates; Claude later integrates random, identity-stable variants and full sprites. No install with `UNIT-05l`. |
| `UNIT-05n` | Future darker team-colored sleeves/pants; boots/gloves brown. | Codex makes 2D clothing/mask candidates; Claude later bakes and validates all owners/poses. No install with `UNIT-05l` or `UNIT-05m`. |
| `UNIT-05j`, `UNIT-05k`, `UNIT-05d` | Attack motion, attack effect and native speech. | Claude implementation/3D/audio issues later, each separate from the carry art. |

The user may run SHCDE for Ranger tests. Neither agent controls the desktop, launches a visible
game or touches the user's process. Only `scripts/test-headless.ps1` can launch a hidden game
when no instance is running. Blender is background/hidden, two threads, BelowNormal, and should
not run while the game is active. Preserve the installed Ranger atlas/audio and the current
Hobilar candidate until the user has reviewed the active QA build.
