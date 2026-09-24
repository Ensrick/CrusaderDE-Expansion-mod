# Native Assassin stealth audit (STEALTH-01)

Audited on CrusaderDE.dll SHA256 `FBCB93195FC7EFCA9BDAC5204852EFDD76F9818F59A6711750D77C9CEF2831E2` with Ghidra
12.1.3 headless (project `C:\Tools\ghidra_projects\shcde`, scripts `XrefDecomp.java`, `FieldRefs.java`,
`ScalarCmp.java`, `XrefList.java` in `C:\Tools\ghidra_projects\scripts`), capstone disassembly of the
installed file, SHCDE-SE 2.8.0 sources and the ILSpy dump of `Assembly-CSharp.dll`, 2026-09-23. All RVAs are
CrusaderDE.dll offsets; unit records are `manager(0x67E8400) + 0x65C + id * 0x490`.

## Unit fields

| Offset | SE name | Native meaning (verified) |
|---|---|---|
| +0x8A | `r_UnitChimp` | Type; `0x49` = `CHIMP_TYPE_ARAB_ASSASIN`, `0x51` = `CHIMP_TYPE_BEDOUIN_AMBUSHER` (second stealth type, thresholds 80/56, timer 120). |
| +0x92 | `r_ControllableForPlayerId` | Owner; every viewer check reads it as a word and indexes the team table `0x37EDF3C[player]` (dword). |
| +0x2BC | `r_AIState` | `(state - 0x6A) < 2`, i.e. 106/107 (melee attack) = "attacking" in every check. |
| +0x434 | `r_NearestEnemyWorldTiles` | Nearest-enemy distance. Written for every unit by the unit loop `0x182B00` (`0x183AC5`) from `manager+0x1C` after the target scorer `0x18C160` (`0x183A99`), but the scorer sets `manager+0x1C = 100000` at entry and lowers it **only when the scanning unit is an Assassin or Ambusher** (`(type - 0x49) & 0xFFF7 == 0`, candidate loop `0x18C4C0..0x18C5A8`), so every other type keeps 100000 (the 0.8.45 defect). Initialised to 32000 (`0x7D00`) by the type initialiser `0x19A240` (`0x19A4D5`); forced to 0 ("spotted") by the AI-lord detector `0x7B060` (`0x7B3F6`, `0x7B40C`). |
| +0x440 | `r_StealthTimer` | Assassin FSM `0x16CD70` increments it once per passive tick (cap 20000, `0x16CE93`...) and resets it to 0 in its action states (`0x16D03B`...); also reset by melee damage `0x199110` (`0x19924E`, `0x1992AB`) and projectile damage `0x192750` (`0x19313B`). |
| +0x64 | `r_IsInvisible` | Draw pass: `== 0` normal entry; `== 1` no body entry at all; `> 1` drawn and decremented per frame. Not read by any target scan. |
| +0x32A | (unnamed) | Unit transparency 0..32, copied into the draw entry (`GameMap.addUpdateChimp(_transparency)`, alpha = (32 - t) / 32 on the body and its overlays, not on the health bar). |

## The scorer's distance (mirrored by the mod for Rangers)

`0x18C160` walks the scanning unit's owner list `0x38C19E8 + owner*20000` (shorts, count at
`0x379CE58 + owner*0x583C`) and, per candidate with +0x2A0 nonzero (healer-type chimps 0x27-0x29, 0x3A-0x3D,
0x4D only while +0x3B0 >= 1), computes on the world positions `+0x70E/+0x710`:

```
dx = |cx - x|; dy = |cy - y|
d  = dx < dy ? dy + ((dx*2)/5 * dx) / dy : (dx == 0 ? 0 : dx + ((dy*2)/5 * dy) / dx)
manager+0x1C = min(manager+0x1C, d)      (only for an Assassin/Ambusher scanner)
```

The mod computes `d` to the nearest unit of another team (team table `0x37EDF3C[owner]`) for each exact
Ranger every tick (`RangerStealthRuntime.NativeDistance`).

## The visibility rule (inlined, identical at every site)

For a candidate of type `0x49`, viewer team `T`:

```
visible = team[owner] == T            (draw pass, minimap, hover: T = team[localPlayer 0x88E3D70])
       || revealAll(0x3666080) != 0   (draw pass, minimap, hover only)
       || nearest(+0x434) <= 160      (immediate at 0x43C7B; SE gAssassinDetectionRange)
       || state in {106, 107}
       || (mode(0x8574B90) == 0 && timer(+0x440) > 2400)
ghostly (draw pass only) = 120 < nearest <= 160 (immediate at 0x43CB9; SE gAssassinTransparencyThreshold),
       or attacking beyond 160 while (mode != 0 || timer <= 2400): transparency t -> 32 - (32 - t) / 2 (0x43D60).
```

Draw pass disassembly `0x43C33..0x43D76` confirms every operand (team table dword stride 4, local player
`0x88E3D70`, globals `0x3666080` / `0x8574B90`, `[rbx+rbp+0xA90]` = +0x434, `[..+0x918]` = +0x2BC,
`[..+0xA9C]` = +0x440). SE's byte patterns match only the two draw-pass immediates; the other sites carry
their own copies of 160/120.

## Sites and hook status

| Function | Size / SHA256 (function bytes) | Role | STEALTH-01 |
|---|---|---|---|
| `0x41D60` | 0x39EA / `117ea99c...7266` | Draw pass, called once per frame from `DLL_RunTick`; per-unit body entry via `0x1A13C0`. Assassin path: `0x43C33` type check, skip = `jmp 0x1800443E8` (next unit). | Hooked: hidden Ranger -> +0x64 = 1 (native no-entry path); ghost -> native halved +0x32A. Owner/team rule applied by the mod from the same globals. |
| `0x18E9A0` | 0xFEE / `033ea2a7...9e66` | Unit target search `(manager, unitId)`, 58 call sites: Archer FSM `0x13F540` (x6), Horse Archer `0x16E440`, Swordsman-family FSMs, Ambusher... Candidate check at `0x18F3BA`. | Hooked: hidden Rangers shaped as far Assassins (type 0x49, +0x434 = 32000, +0x440 = 0) for the call; the searching unit is never shaped. |
| `0xEE640` | 0x1F6 / `1d2ddb19...565d` | AI-lord "visible enemy within radius" `(ctx, player, x, y, radius, flag)`; callers `0x6C540`, `0x6FE90`, `0x7A3B0`, `0x77E60`, `0x77CF0`, `0x5CA40`, `0x60CB0`. | Hooked, same shaping. |
| `0x7B060` | 0x4B6 / `3e9479b1...afce` | AI-lord tile detector `(manager, a, player, b, mode)`, caller `0x77E60`; hidden 0x49 with mode != 2 gets +0x434 = 0 ("spotted"). | Hooked, same shaping; a native 0 written to +0x434 is kept (compare-and-restore). |
| `0x18C160` | - | Target scorer from the unit loop (also produces +0x434). Filters only the Ambusher (`0x18C674`), never the Assassin. | Not hooked (native does not hide Assassins here). |
| `0xF4DF0` | 0xC06 / `6093d433...b853` | Whole-map radar bitmap: `DLL_GetSaveRadar` (`0x842A9`) and the save writer `0x52B0` (`0x54C0`). Case 0x49 (and its copy in the second loop): dot only if own team (local `0x88E3D70`), `+0x434 < 0xA1`, 106/107, or mode 0 and `+0x440 > 0x960`. No reveal-all, no ghost band. | STEALTH-02 (0.8.50): hooked, same far-Assassin shaping. |
| `0xF5A40` | 0x139E / `f994daac...4dd2` | Live minimap from `DLL_RunTick` (`0x86B9B`, 11 args: radar map, screen centre, tiles wide/high, radar width/height/zoom); also writes the radar's per-pixel tile grid at `radar+0x70`. Same 0x49 test in both of its loops (`DAT_18366a13c` branch included). | STEALTH-02 (0.8.50): hooked, same far-Assassin shaping. |
| `0x1A13C0` | - | Draw-entry append; re-checks +0x434 for 0x49. | Unreached for a hidden Ranger (no entry). |

Minimap note (STEALTH-02): the minimap sites carry their own 0xA1 compare, which SE's byte patterns do not move; a shaped Ranger carries +0x434 = 32000, so the minimap result follows the mod's live-radius classification regardless. The 0x49 dot colour is the default colour, so shaping never recolours a dot.

Not mirrored on purpose: the `timer > 2400 -> visible` rule (an idle Assassin becomes visible after 2400
passive ticks in mode 0); Rangers use distance and attacks only.

## Why a swap and not a flag

No per-unit "hidden" state exists that the scans consult: every site tests the chimp type first. Changing
the Ranger's type permanently would change its sprite table, damage rows and FSM (dispatch table
`0x321CB0[type]`: Archer `0x13F540`, Assassin `0x16CD70`). The swap is confined to one native call on the
simulation thread and restored before returning; visible and revealed Rangers are never shaped, so they
keep Archer targeting priority in the search's scoring switch.
