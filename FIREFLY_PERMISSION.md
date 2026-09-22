# Firefly Studios permission

Status: **request drafted 2026-09-22, not yet sent.** Tracked as `LEGAL-01` in ISSUES.md. Until Firefly
answers in writing, a public release (Workshop, Nexus, GitHub release) is blocked. Private testing on the
author's machines is unaffected.

## What Firefly's published policy says (verified 2026-09-22)

Source: Firefly help centre FAQ "Can I use Firefly game assets to make my own games?"
<https://firefly-studios.helpshift.com/hc/en/3-firefly-studios/faq/545-can-i-use-firefly-game-assets-to-make-my-own-games/>

Quoted conditions:

1. "All projects requesting the use of Firefly game assets must be expressly given permission from
   Firefly Studios. A full explanation of the project will be required including details on exactly how
   the game assets are going to be used within the project."
2. "Firefly game assets cannot be modified in any way, shape or form unless authorised by Firefly Studios."
3. "Projects containing our assets cannot be monetised in any form."
4. "Permission is only granted for the specific project. Subsequent projects will require further permissions."
5. "Private projects, such as school or university projects, are the most likely to be approved."
6. "Firefly can revoke permission at any time and for any reason they see fit."

Content Creator Policy <https://fireflyworlds.com/youtube-policy/>: "game modifications (mods) which may
only be used for educational purposes or released for free."

Firefly terms of use (Kingdoms wording, mirrored on the DE/IT pages): reverse engineering, decompiling or
disassembling the game is prohibited except where applicable law permits. Asset extraction from SC2/SH2/SH3
is only clearly covered once Firefly authorises the project.

### Consequence for this mod

The published policy does **not** permit, by default, either thing ASSETS.md assumed was tolerated:

| Asset | Form shipped | Policy status without written permission |
|---|---|---|
| Donor 3D models -> 2.5D sprite renders, portraits, icons | derived / modified | Prohibited (condition 2: no modification unless authorised) |
| Donor voice + combat clips (`RangerAudio\*.wav`) | unmodified originals | Prohibited (condition 1: any use needs express permission) |
| DE's own Barracks frame, retiled | modified DE art | Same rule; the Workshop update and Firefly's silence on UI mods make this the least exposed item |

The earlier ASSETS.md line "Firefly has not objected to reuse across their own games" described the
absence of enforcement, not a policy. It has been corrected to point here.

What works in our favour: the FAQ explicitly invites fan projects to write in; the mod is free, credits
Firefly, uses only Firefly-owned titles, and asks for one project-wide permission. Precedent: Stone
Kingdoms (free, open source, public) ships original Stronghold artwork "with permission from Firefly".
Risk: the FAQ says private projects are the most likely to be approved, so a public Workshop mod may be
declined or granted with conditions (for example, sprites yes, audio no).

## Contact routes

| Route | Source | Use |
|---|---|---|
| **pr@fireflyworlds.com** | Firefly's own press sheet for Crusader DE (fireflyworlds.com/press) | Primary: the email draft below |
| Official Stronghold Discord, discord.gg/strongholdofficial | fireflyworlds.com/contact | Follow-up if no reply in ~2 weeks; Firefly staff are present |
| X @fireflyworlds | Content Creator Policy names it for policy questions | Nudge |
| firefly-studios.helpshift.com | fireflyworlds.com/contact | Support ticket as a last resort; it is a support queue, not a licensing one |

## The request (Gmail draft created 2026-09-22, to pr@fireflyworlds.com)

Subject: Permission request: free fan mod bringing Stronghold Crusader 2 / Stronghold 2 / Stronghold 3
units into Stronghold Crusader: Definitive Edition

> Hello Firefly team,
>
> I'm Dan Gerber, who mods as "Ensrick" (author of the free Crusader DE Tweaker mod,
> github.com/Ensrick/crusader-de-tweaker). I have read your help-centre guidelines on using Firefly game
> assets in fan projects, and this is the full explanation they ask for. I am requesting written permission
> for one specific, free, non-commercial project.
>
> THE PROJECT
>
> "CrusaderDE Expansion" is a mod for Stronghold Crusader: Definitive Edition that adds new recruitable
> units taken from your other Stronghold games, redrawn in DE's own 2.5D sprite style so they sit alongside
> the original roster. The first unit, the Ranger from Stronghold Crusader 2, is already working in-game.
> The planned roster comes only from Firefly titles:
>
> - Stronghold Crusader 2: Ranger, Conscript, Men-at-Arms, Sergeant-at-Arms, Templar, Slave Driver,
>   Whirling Dervish, Sassanid Knight (renamed "Cataphract")
> - Stronghold 2: Hobilar (light cavalry), Horse Archer
> - Stronghold 3: two-handed-sword Knight (renamed "Champion"), Outlaw (as "Brigand"), Maceman, Ranger
>
> If the unit work goes well I would like to bring across a few SC2 buildings and SC2 AI lords the same
> way, still within this one project.
>
> EXACTLY HOW YOUR ASSETS ARE USED
>
> 1. 3D unit models, textures and animations from my own Steam copies of SC2, SH2 and SH3 are extracted on
>    my machine and rendered in Blender into 8-direction 2.5D sprite sheets that match DE's own animation
>    frame sets. Only these rendered sprite sheets, plus small portrait and icon images rendered the same
>    way, are distributed. The original models, textures and animation files are never redistributed.
> 2. The units' voice and combat sound clips from the same games (for example the SC2 Ranger's 65 lines)
>    are included unmodified as WAV files inside the mod package, so each unit speaks as it does in its
>    home game.
> 3. A few pieces of DE's own UI art (the Barracks frame) are re-tiled to make room for the new units.
>
> DISTRIBUTION AND CONDITIONS
>
> - Released free of charge on the Steam Workshop for Stronghold Crusader: Definitive Edition (possibly
>   mirrored on GitHub or Nexus Mods later). It runs on the community Script Extender and BepInEx and
>   requires the player to own DE.
> - No monetisation of any kind: no paywall, no ads, no donation links on the mod.
> - Firefly will be credited as the owner of the artwork and audio in the mod description and in-game, in
>   whatever wording you prefer.
> - I understand permission is for this project only, can be revoked at any time, and I will take the mod
>   down or remove any asset promptly if asked.
>
> This is similar in spirit to the permission you gave the free Stone Kingdoms project for the original
> Stronghold artwork.
>
> Could you confirm in writing that Firefly permits (a) creating and distributing the derived 2.5D sprite
> renders and (b) redistributing the unmodified voice and sound clips, for the games and units listed,
> within this one project? If it helps, I can send a build, a short video of the Ranger in-game, or the
> exact list of files used.
>
> Thank you for Crusader DE and for supporting the modding community around it.
>
> Dan Gerber ("Ensrick")

## Commitments the letter makes (binding on the mod once sent)

- No donation link, Buy Me a Coffee button or similar anywhere on this mod's Workshop, Nexus or GitHub
  pages. Firefly's condition 3 is "monetised in any form".
- Firefly credited on the Workshop page and in-game.
- Originals never redistributed; only rendered sprites, portraits and icons. The WAV clips are the one
  exception and are explicitly asked for.
- Takedown or asset removal on request.

## Log

| Date | Event |
|---|---|
| 2026-09-22 | Policy located and quoted; Gmail draft created to pr@fireflyworlds.com; `LEGAL-01` opened as the public-release gate. Not sent yet. |
