using System;
using System.Collections.Generic;

namespace RangerPrototype
{
    /// <summary>
    /// STEALTH-01/02 pure rules, free of BepInEx/SE types so <c>scripts/test-stealth-rules.ps1</c> can compile
    /// and run <see cref="SelfTest"/> offline (Add-Type), and the plugin logs the same result at load.
    ///
    /// Native facts (CrusaderDE.dll FBCB9319..., Ghidra 12.1.3 + capstone, 2026-09-24,
    /// runtime-research/STEALTH_NATIVE_AUDIT.md): the minimap renderers 0xF4DF0 (whole-map radar for
    /// DLL_GetSaveRadar and the save writer 0x52B0) and 0xF5A40 (live radar from DLL_RunTick, which also
    /// fills the radar's per-pixel tile grid) switch on the unit type; for 0x49 the dot is drawn when
    /// team[owner] == team[localPlayer] || +0x434 &lt; 0xA1 || +0x2BC in {106,107} ||
    /// (mode 0x8574B90 == 0 &amp;&amp; +0x440 &gt; 0x960). There is no ghost band and no reveal-all test on the
    /// minimap; the 0x49 dot colour equals the default (Archer) colour.
    /// </summary>
    public static class RangerStealthRules
    {
        public enum Band : byte { Visible, Ghost, Hidden }

        public const int NativeMinimapRange = 160;      // 0xA1 compare at the 0xF4DF0/0xF5A40 case 0x49
        public const int NativeIdleRevealTicks = 2400;  // 0x960
        public const uint ShapedFarDistance = 32000;    // what the mod writes into a shaped Ranger's +0x434

        /// <summary>The scorer 0x18C160's integer distance on world positions.</summary>
        public static uint NativeDistance(int dx, int dy)
        {
            if (dx < 0) dx = -dx;
            if (dy < 0) dy = -dy;
            if (dx < dy) return (uint)(dy + ((dx * 2) / 5 * dx) / dy);
            if (dx == 0) return 0;
            return (uint)(dx + ((dy * 2) / 5 * dy) / dx);
        }

        /// <summary>Band for a Ranger that is not in its post-attack grace.</summary>
        public static Band Classify(uint nearest, int ghostRadius, int revealRadius)
        {
            if (nearest <= (uint)Math.Max(0, ghostRadius)) return Band.Visible;
            if (nearest <= (uint)Math.Max(0, revealRadius)) return Band.Ghost;
            return Band.Hidden;
        }

        /// <summary>The native minimap predicate for a type-0x49 unit (dot drawn?).</summary>
        public static bool NativeAssassinMinimapDot(bool sameTeamAsLocal, uint nearest, ushort aiState, bool modeZero, int stealthTimer)
            => sameTeamAsLocal || nearest <= NativeMinimapRange || (ushort)(aiState - 106) < 2 ||
               (modeZero && stealthTimer > NativeIdleRevealTicks);

        /// <summary>
        /// End to end for one Ranger on the local minimap: the mod's band (hidden -> shaped as a far Assassin
        /// for the call: type 0x49, +0x434 32000, +0x440 0), then the native switch (an unshaped Ranger is
        /// an Archer, whose dot is always drawn).
        /// </summary>
        public static bool RangerMinimapDot(bool sameTeamAsLocal, uint nearest, bool revealed, ushort aiState, bool modeZero,
            int ghostRadius, int revealRadius)
        {
            bool shaped = !revealed && Classify(nearest, ghostRadius, revealRadius) == Band.Hidden;
            if (!shaped) return true;
            return NativeAssassinMinimapDot(sameTeamAsLocal, ShapedFarDistance, aiState, modeZero, 0);
        }

        /// <summary>Radii exactly as RangerStealthRuntime.ApplyRadii derives them.</summary>
        public static void Radii(int nativeReveal, int nativeGhost, double multiplier, out int reveal, out int ghost)
        {
            reveal = Math.Max(1, (int)Math.Round(nativeReveal * multiplier));
            ghost = Math.Max(0, Math.Min(reveal, (int)Math.Round(nativeGhost * multiplier)));
        }

        /// <summary>One bounded line: "RANGER_STEALTH selftest PASS n/n ..." or the first failures.</summary>
        public static string SelfTest()
        {
            int total = 0;
            var failures = new List<string>();
            void Check(bool ok, string what) { total++; if (!ok && failures.Count < 3) failures.Add(what); }

            Check(NativeDistance(0, 0) == 0, "dist(0,0)");
            Check(NativeDistance(10, 0) == 10, "dist(10,0)");
            Check(NativeDistance(-10, -10) == 14, "dist(-10,-10)");
            Check(NativeDistance(3, 4) == 4, "dist(3,4)");

            Radii(160, 120, 2.0, out int reveal, out int ghost);
            Check(reveal == 320 && ghost == 240, "radii 2x");
            const ushort idle = 1, melee = 106;
            // Enemy Ranger (not the local player's team).
            Check(!RangerMinimapDot(false, 100000, false, idle, true, ghost, reveal), "enemy none hidden");
            Check(!RangerMinimapDot(false, 321, false, idle, true, ghost, reveal), "enemy 321 hidden");
            Check(RangerMinimapDot(false, 320, false, idle, true, ghost, reveal), "enemy 320 dot (ghost band)");
            Check(RangerMinimapDot(false, 240, false, idle, true, ghost, reveal), "enemy 240 dot");
            Check(RangerMinimapDot(false, 5000, true, idle, true, ghost, reveal), "enemy revealed dot");
            Check(!RangerMinimapDot(false, 5000, false, idle, true, ghost, reveal), "enemy idle mode0 no 2400 rule");
            // Owner always sees own Rangers, shaped or not.
            Check(RangerMinimapDot(true, 100000, false, idle, true, ghost, reveal), "own none dot");
            Check(RangerMinimapDot(true, 5000, false, melee, false, ghost, reveal), "own far dot");
            // Parity: a Ranger at 2n is on the minimap exactly when a native Assassin at n is.
            bool parity = true;
            for (uint n = 0; n <= 400 && parity; n++)
                parity = RangerMinimapDot(false, 2 * n, false, idle, false, ghost, reveal) ==
                         NativeAssassinMinimapDot(false, n, idle, false, 0);
            Check(parity, "2x Assassin parity 0..400");
            // Live constants: Tweaker 200/150 at 2x -> 400/300; multiplier 1.0 equals the Assassin.
            Radii(200, 150, 2.0, out int r2, out int g2);
            Check(RangerMinimapDot(false, 400, false, idle, true, g2, r2) && !RangerMinimapDot(false, 401, false, idle, true, g2, r2), "live 200 x2");
            Radii(160, 120, 1.0, out int r1, out int g1);
            Check(RangerMinimapDot(false, 160, false, idle, true, g1, r1) && !RangerMinimapDot(false, 161, false, idle, true, g1, r1), "1x equals Assassin");
            // Draw/search bands unchanged.
            Check(Classify(240, ghost, reveal) == Band.Visible && Classify(241, ghost, reveal) == Band.Ghost &&
                  Classify(320, ghost, reveal) == Band.Ghost && Classify(321, ghost, reveal) == Band.Hidden, "bands 240/320");

            string result = failures.Count == 0
                ? $"RANGER_STEALTH selftest PASS {total}/{total} (distance, bands, minimap 2x parity, owner, reveal, live radii)"
                : $"RANGER_STEALTH selftest FAIL {total - failures.Count}/{total}: {string.Join("; ", failures)}";
            return result.Length <= 200 ? result : result.Substring(0, 200);
        }
    }
}
