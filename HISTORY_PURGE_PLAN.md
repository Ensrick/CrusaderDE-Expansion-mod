# History purge plan (REL-01 / LEGAL-01): make the repositories public

**Status: plan only. Nothing has been rewritten or force-pushed. Every step below needs the
author's go-ahead.** Inventory measured 2026-09-24 on throwaway `--mirror` clones under
`output/purge-audit/` (git-ignored), never on the working repository.

The author's decisions this plan implements: Firefly assets never go in git; the code goes public
on GitHub and GitLab once the history is clean; the voice lines stay packed in a container
(`RangerVoices.dat`, which has never been committed).

## 1. What is in the history

Both remotes carry the same history: **206 commits**, the same commit set on both (the `rev-list
--all` outputs are identical), 5 branches (`main`, `dev`, `hobilar-balance-impl`,
`hobilar-integration-dev`, `hobilar-ui-dev`), no tags, no GitHub pull requests, no GitLab merge
requests. Both repositories are private. GitLab protects `main`; GitHub has no branch protection.

Every path that ever existed in any branch was listed with its blob versions and sizes
(`output/purge-audit/inventory.py` -> `inventory.json`, 574 paths). No `.wav`, `.ogg`, `.mp3`,
`.dat`, `.gr2`, `.fbx`, `.blend`, `.dds` or `.tga` has ever been committed.

### Category A: Firefly-derived art (must go) - 33 paths, 19.1 MB packed

| Path | Files | Commits that add or change it |
|---|---|---|
| `output/ranger-atlas-balanced/` | `atlas.png` (11.6 MB), `atlas_m.png` (4.9 MB), `atlas.json`, `validation.json` | `77b6d40` |
| `ui-research/Assets/*.png` | 27 files: `barracks-expanded-native.png` (retiled DE Barracks frame, 0.9 MB), 14 `ranger-*.png`, 12 `hobilar-*.png` | `77b6d40`, `d7c6018`, `e4f69a0`, `bc096a2`, `4a0cdba` |
| `ui-research/DerivedSources/ranger-ai15-raw.png`, `ranger-level-old-barracks.png` | 2 files (1.0 MB) | `0902cb2` |

The six commits, oldest first:

| Commit | Position | Date | Subject | Branches |
|---|---|---|---|---|
| `77b6d40` | #1 | 2026-09-21 | initial repository | all five |
| `d7c6018` | #2 | 2026-09-21 | 0.2.8: selected Ranger keeps the native shield | all five |
| `0902cb2` | #7 | 2026-09-21 | Graphics pipeline handoff docs | all five |
| `e4f69a0` | #42 | 2026-09-23 | 0.8.4 installed: GUI-10 team-colour portraits | dev, hobilar-balance-impl, hobilar-integration-dev |
| `bc096a2` | #44 | 2026-09-23 | UNIT-05c: stage owner-aware Hobilar GUI art | dev, hobilar-integration-dev |
| `4a0cdba` | #117 | 2026-09-23 | 0.8.22: GUI-12 troop-bar hover glow | dev |

This is the "~18 MB in 4 of 30 commits" from `ASSETS.md`, grown since: Hobilar GUI art and the
team-colour and hover variants added two more commits.

### Category B: decompiled Firefly code (recommended to go) - 74 paths, 0.15 MB packed

`runtime-research/native-*.txt`: 74 Ghidra decompilation listings of Firefly's `CrusaderDE.dll`
(for example `native-decomp-182b00.txt` opens with `/* FUNCTION FUN_180182b00 VA=0x180182B00 */`
and the decompiled body). All were added in `77b6d40` and are still in the tree. This is not art,
but it is Firefly's code, and the Firefly terms quoted in `FIREFLY_PERMISSION.md` prohibit reverse
engineering except where the law permits it. Publishing the listings is harder to defend than
using the RVAs they led to. The research docs and code keep the addresses and findings, so nothing
the build needs is lost.

### Category C: tracked under `output/` and kept

`git ls-files output` at dev HEAD: the four `ranger-atlas-balanced` files (category A) and **29
`*.py` generator scripts** (the `!output/**/*.py` rule). The scripts are the author's own code and
stay. Also kept: `ui-research/DerivedSources/barracks-hud-snapshot.json` (14 recorded Noesis layout
numbers, no art) and `runtime-research/Installed-BulkUnitDetours.cs.txt` (a copy of Script Extender
source, not Firefly's).

### Not Firefly, worth a look before going public (optional)

- 7 tracked docs at HEAD mention the local user path (`C:\Users\<name>\...`), for example
  `GUI_GRAPHICS_PIPELINE.md` and `MEN_AT_ARMS_ART_HANDOFF.md`. `installed.json` records local backup
  paths. Harmless, but personal. `git filter-repo --replace-text` can rewrite them in all history
  (section 4, optional step).

### The current tree

**The current `dev` tree still contains Firefly assets.** All of category A is tracked at HEAD, as
`ASSETS.md` records, and so is category B. Deleting them in a new commit would not help:
a public repository exposes all history. They go in the rewrite below. No voice audio is in the tree
or the history.

## 2. Before and after sizes

Measured on `--no-local` mirror clones of GitHub, rewritten with the built-in
`git filter-branch --index-filter 'git rm -r --cached --ignore-unmatch ...' -- --all`, then
`reflog expire --expire=now --all` and `gc --prune=now --aggressive`. `git-filter-repo` is **not
installed** on this machine and was not installed for the measurement. It will remove the same
paths, so the result should match to within packing noise.

| Clone | Pack size (`git count-objects -vH`) | Commits |
|---|---:|---:|
| GitHub mirror as cloned | 21.51 MiB (GitLab mirror: 21.72 MiB) | 206 |
| Same, after `gc --aggressive` (the fair baseline) | **21.08 MiB** | 206 |
| Category A removed | **1.99 MiB** | 206 |
| Categories A + B removed | **1.85 MiB** | 206 |

After the A+B rewrite, `git log --all --raw` lists **no** `.png`, `.wav`, `.dat` or `.jpg` path and no
`native-*.txt`. `filter-branch` keeps commits that end up empty; `filter-repo` drops them by default.
No commit here only touched these paths, so the count should stay at 206 either way.

## 3. Consequences to accept first

1. **The files stay on the author's machine, untracked.** `scripts/install.ps1` and
   `scripts/package-release.ps1` read `ui-research/Assets/*.png` and an atlas folder from the working
   directory. After the purge those files are git-ignored local files, like `output/ranger-audio/`
   already is. Keep a backup outside the repo, because git will no longer hold a copy.
2. **Every commit hash changes.** Commit hashes cited in docs (`ISSUES.md`, `CHANGELOG.md`,
   `HOBILAR_STATUS.md`) point to the old history. Headless stamps and versions are unaffected.
3. **Every clone must be replaced.** That means the main working copy, the six `ranger-sprite-prototype-*`
   worktrees (`hobilar-balance`, `hobilar-identity`, `hobilar-integration`, `hobilar-runtime`,
   `hobilar-selected-art`, `hobilar-ui`) and any other clone. Local-only branches
   (`hobilar-identity-dev`, `hobilar-runtime-dev`, `hobilar-selected-art-dev` at the time of
   writing) must be pushed before the rewrite, or they won't be rewritten.
4. **All agents stop first.** A push made on the old history after the rewrite would bring the
   assets back.

## 4. Execution (author's go-ahead required; PowerShell unless marked)

```powershell
# ---- 0. Freeze. Every worktree clean and pushed; no agent running.
Set-Location C:\Users\danjo\source\repos\ranger-sprite-prototype
git worktree list
git status --short            # in every worktree: must be empty
git push github --all; git push origin --all

# ---- 1. Back up the files that leave git (copy, never move or delete).
$bk = "C:\Users\danjo\CrusaderDE-Expansion-assets-backup-$(Get-Date -Format yyyyMMdd)"
robocopy output\ranger-atlas-balanced "$bk\output\ranger-atlas-balanced" /E
robocopy ui-research\Assets "$bk\ui-research\Assets" *.png
robocopy ui-research\DerivedSources "$bk\ui-research\DerivedSources" *.png
robocopy runtime-research "$bk\runtime-research" native-*.txt

# ---- 2. On dev, a normal commit: ignore rules so the paths can never come back.
#      .gitignore: delete the line  !output/ranger-atlas-balanced/**  and add:
#        ui-research/Assets/*.png
#        ui-research/DerivedSources/*.png
#        runtime-research/native-*.txt
git add .gitignore
git commit -m "LEGAL-01: Firefly-derived art and decompiled listings are ignored (history purge prep)"
git push github dev; git push origin dev

# ---- 3. Rewrite a FRESH mirror clone (never the working repository).
py -3 -m pip install --user git-filter-repo          # not installed today; installing is part of the go-ahead
$x = 'C:\Users\danjo\source\repos\ranger-sprite-prototype\output\purge-exec'
New-Item -ItemType Directory -Force $x | Out-Null
git clone --mirror https://github.com/Ensrick/CrusaderDE-Expansion-mod.git "$x\CrusaderDE.git"
Set-Location "$x\CrusaderDE.git"
git filter-repo --invert-paths `
    --path output/ranger-atlas-balanced/ `
    --path ui-research/Assets/ `
    --path ui-research/DerivedSources/ranger-ai15-raw.png `
    --path ui-research/DerivedSources/ranger-level-old-barracks.png `
    --path-glob 'runtime-research/native-*.txt'
# Optional, same run or a second one: scrub the local user path from all history.
#   'C:\Users\danjo==>%USERPROFILE%' in a file, then: git filter-repo --replace-text <file>

# ---- 4. Verify before any push.
git count-objects -vH                                  # expect size-pack about 1.9 MiB
git rev-list --all | Measure-Object                    # expect 206 (fewer only if empty commits were pruned)
git log --all --raw --format= | Select-String '\.(png|wav|dat|jpg)$|native-.*\.txt'   # expect nothing
git for-each-ref                                       # expect the same 5 branches

# ---- 5. Force-push both remotes (filter-repo removes the 'origin' remote on purpose).
git push --force --mirror https://github.com/Ensrick/CrusaderDE-Expansion-mod.git
#   GitLab protects main. Allow force-push on it for the push, then restore it:
glab api -X DELETE "projects/ensrick7%2FCrusaderDE-Expansion-mod/protected_branches/main"
git push --force --mirror https://gitlab.com/ensrick7/CrusaderDE-Expansion-mod.git
glab api -X POST "projects/ensrick7%2FCrusaderDE-Expansion-mod/protected_branches" -f name=main
```

**Step 6: purge the old objects on the hosts.** A force-push does not delete the old objects from
the server. Until the host garbage-collects them, anyone who knows an old commit hash can still
reach them.
- **GitLab:** Settings -> Repository -> *Repository cleanup*: upload
  `$x\CrusaderDE.git\filter-repo\commit-map`. GitLab then removes the old objects and runs
  housekeeping.
- **GitHub:** there are no pull-request refs holding old commits, but GitHub keeps unreachable
  objects until its own GC runs. Before making the repository public, either ask GitHub Support to
  garbage-collect the repository and drop cached views, or (cleaner, and only on the author's word)
  push the rewritten mirror to a **new** private repository, check it, make that one public, and
  retire the old one. The second route is the only one that fully controls what a public URL can
  still serve.

**Step 7: replace every local clone.** This avoids `reset --hard` over old history, which would
delete the now-untracked files.

```powershell
Set-Location C:\Users\danjo\source\repos
git clone https://gitlab.com/ensrick7/CrusaderDE-Expansion-mod.git ranger-sprite-prototype.clean
Set-Location ranger-sprite-prototype.clean
git remote add github https://github.com/Ensrick/CrusaderDE-Expansion-mod.git    # 'origin' = GitLab, as today
git checkout dev
# Bring back the git-ignored local state from the old copy: output\, source-assets\, vendor\, .deps\,
# ui-research\Assets\*.png, ui-research\DerivedSources\*.png, runtime-research\native-*.txt (from $bk).
robocopy ..\ranger-sprite-prototype\output output /E /XC /XN /XO
robocopy ..\ranger-sprite-prototype\source-assets source-assets /E
robocopy ..\ranger-sprite-prototype\vendor vendor /E
robocopy "$bk\ui-research" ui-research /E
robocopy "$bk\runtime-research" runtime-research native-*.txt
Set-Location ..
Rename-Item ranger-sprite-prototype ranger-sprite-prototype.bak.pre-purge     # keep, never delete
Rename-Item ranger-sprite-prototype.clean ranger-sprite-prototype
# Recreate worktrees from the new clone (git worktree add ...); rename the old ones to *.bak.pre-purge.
```

**Step 8: confirm.** `scripts\install.ps1 -DryRun` and `scripts\package-release.ps1` both run in the new
clone. `git status` stays clean, because the art is ignored. Then set the visibility to public on both
hosts, as the author decides.

## 5. Why filter-repo, why a fresh mirror

`git filter-repo` is the tool git itself recommends over `filter-branch`: it is faster, it rewrites
every ref consistently, and it writes the `commit-map` that GitLab's repository cleanup needs.
Running it on a fresh `--mirror` clone means the working repository and its worktrees stay
untouched until the new history is verified and pushed.
