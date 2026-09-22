# Military orders colour scheme - SEPARATE mod idea

Recorded 2026-09-22. **This is not part of CrusaderDE-Expansion-mod.** It is a different mod the
author may build later. Nothing here is scheduled, and no work on it belongs in a Ranger release.
It is written down only so the idea is not lost and so this mod does not paint itself into a corner.

## The idea

Replace the stock player colours (green, blue, purple, ...) with **military orders that read as
distinct factions** rather than as colour swatches. Knights Hospitaller as the first: near-black
with a **white Maltese cross**. Achieved by recolouring the existing Swordsman and Knight rather
than authoring new units.

## Why it is cheap

Team colour in this engine is a **palette remap**, not a texture swap: `SpriteMapping.remapColours`
is an array indexed by player/colour slot, used across the allies panel, merit panel, chat and
multiplayer load paths. Changing which colours exist is editing palette values.

And the cross itself needs no per-order art. Our renderer builds the team mask as
`red = 1 - diffuseAlpha`, so on one texture:

* **tabard body at alpha 0** -> takes the player's colour;
* **cross at alpha 255** -> never tinted, stays white under every player colour.

One Swordsman texture and one Knight texture then serve every order, distinguished by colour alone.
The author's refinement - team colour as the darker body, close to an inverse of the current look,
with the white cross on top - is exactly this authoring, and is the recommended starting point.

## What is NOT a toggle

Deciding that **only some players wear the cross** is not a config flag. The cross lives in the
shared diffuse, so if it is present every player's Swordsman wears it, in their own colour. Crossed
and uncrossed players would need two sprite sets chosen per player at render time. That is
achievable - the private-sprite runtime already swaps art per exact unit identity, and per-player is
the same mechanism - but it costs another full atlas per variant, and a single unit's atlas is
already 2048x8192.

Two more consequences to decide before any art is drawn:

1. Changing a palette slot recolours **everything that player owns** - peasants, banners, flags -
   not just the Swordsman and Knight. For an order that may be desirable, but it is not scoped to
   two units.
2. "Which colours the host picks" implies multiplayer. This mod is singleplayer-gated until NET-01,
   so in singleplayer it is a skirmish-setup or config choice rather than a host setting.

## What this means for CrusaderDE-Expansion-mod (the only part that touches us)

If the orders mod happens, **units from this mod must fit the scheme** - the Ranger included. The
forward-compatibility requirement is about how the Ranger's team mask is authored, not about
gameplay:

* The Ranger's team-tinted region must be a **sensible garment area**, so that when a player colour
  becomes near-black Hospitaller the Ranger reads as that order rather than as a stray green figure.
* Anything intended to stay its own colour under every order - a cross, white trim - must sit at
  **alpha 255** in the donor diffuse, exactly as the rule above.

Nothing needs changing today. The Ranger already derives its team mask from donor alpha, so the
mechanism is compatible; only the choice of which pixels are tinted would need revisiting, and that
is an art decision at that time. Recorded so it is a deliberate choice later rather than a surprise.
