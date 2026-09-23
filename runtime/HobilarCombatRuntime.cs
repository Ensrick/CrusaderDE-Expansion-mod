using BepInEx.Configuration;
using BepInEx.Logging;
using R3;
using SHCDESE.API;
using SHCDESE.EventAPI;
using SHCDESE.EventAPI.Units;
using SHCDESE.Interop;
using SHCDESE.Interop.Enums;
using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Reflection;

namespace RangerPrototype
{
    /// <summary>
    /// BAL-03 Hobilar combat values, all `[Hobilar]` cfg keys. Defaults come from the duel table
    /// in HOBILAR_STATS.md (native tables of CrusaderDE.dll, equal to the installed Tweaker CSVs).
    /// </summary>
    public static class HobilarCombatSettings
    {
        /// <summary>Maximum HP as a percent of the Knight carrier's own maximum (Knight 20,000 -> 16,000).</summary>
        public static int HealthPercentOfKnight { get; private set; } = 80;
        /// <summary>Scale on the Knight carrier's live melee row.</summary>
        public static double MeleeDamageMultiplier { get; private set; } = 1.0;
        /// <summary>Extra per-defender scale on top of MeleeDamageMultiplier.</summary>
        public static IReadOnlyDictionary<eChimps, double> MeleeDefenderMultipliers { get; private set; } =
            new Dictionary<eChimps, double> { [eChimps.CHIMP_TYPE_ARAB_SWORDSMAN] = 1.75 };
        /// <summary>Melee damage taken is read from this defender's column instead of the Knight's.</summary>
        public static eChimps IncomingMeleeAs { get; private set; } = eChimps.CHIMP_TYPE_BEDOUIN_CAMEL_LANCER;
        public static double IncomingMeleeMultiplier { get; private set; } = 1.25;
        /// <summary>Arrow/bolt/sling/javelin damage taken is read from this defender's row instead of the Knight's.</summary>
        public static eChimps IncomingMissileAs { get; private set; } = eChimps.CHIMP_TYPE_ARAB_HORSEMAN;
        public static double IncomingMissileMultiplier { get; private set; } = 0.6;

        public const string DefaultDefenderMultipliers = "CHIMP_TYPE_ARAB_SWORDSMAN=1.75";

        public static double DefenderMultiplier(eChimps defender) =>
            MeleeDefenderMultipliers.TryGetValue(defender, out double value) ? value : 1.0;

        internal static void Bind(ConfigFile config, ManualLogSource log)
        {
            HealthPercentOfKnight = Math.Max(10, Math.Min(500, config.Bind("Hobilar", "HealthPercentOfKnight", 80,
                "BAL-03. Hobilar maximum HP as a percent of an ordinary Knight's (Knight 20,000 base -> 80 = 16,000). " +
                "Applied once per Hobilar, preserving wounds. Range 10-500.").Value));
            MeleeDamageMultiplier = Multiplier(config.Bind("Hobilar", "MeleeDamageMultiplier", 1.0,
                "BAL-03. Hobilar melee damage as a multiple of the ordinary Knight's live melee row per defender. Range 0.001-100.").Value,
                1.0, "MeleeDamageMultiplier", log);
            MeleeDefenderMultipliers = ParseMap(config.Bind("Hobilar", "MeleeDefenderMultipliers", DefaultDefenderMultipliers,
                "BAL-03. Extra Hobilar melee scale per defender, e.g. CHIMP_TYPE_ARAB_SWORDSMAN=1.75, " +
                "CHIMP_TYPE_BEDOUIN_HEAVY_CAMEL=1.5. Empty = none.").Value, log);
            IncomingMeleeAs = Chimp(config.Bind("Hobilar", "IncomingMeleeAs", "CHIMP_TYPE_BEDOUIN_CAMEL_LANCER",
                "BAL-03. The Hobilar takes melee damage as this unit type would (native CHIMP_TYPE_ name).").Value,
                eChimps.CHIMP_TYPE_BEDOUIN_CAMEL_LANCER, "IncomingMeleeAs", log);
            IncomingMeleeMultiplier = Multiplier(config.Bind("Hobilar", "IncomingMeleeMultiplier", 1.25,
                "BAL-03. Multiple of the IncomingMeleeAs damage the Hobilar takes. Range 0.001-100.").Value,
                1.25, "IncomingMeleeMultiplier", log);
            IncomingMissileAs = Chimp(config.Bind("Hobilar", "IncomingMissileAs", "CHIMP_TYPE_ARAB_HORSEMAN",
                "BAL-03. The Hobilar takes arrow, bolt, sling and javelin damage as this unit type would.").Value,
                eChimps.CHIMP_TYPE_ARAB_HORSEMAN, "IncomingMissileAs", log);
            IncomingMissileMultiplier = Multiplier(config.Bind("Hobilar", "IncomingMissileMultiplier", 0.6,
                "BAL-03. Multiple of the IncomingMissileAs damage the Hobilar takes (0.6 x Horse Archer: arrow 750, " +
                "versus Knight 150 and Horse Archer 1,250). Range 0.001-100.").Value, 0.6, "IncomingMissileMultiplier", log);
        }

        private static double Multiplier(double value, double fallback, string key, ManualLogSource log)
        {
            if (!double.IsNaN(value) && !double.IsInfinity(value) && value >= 0.001 && value <= 100) return value;
            log.LogWarning("Hobilar [Hobilar] " + key + "=" + value + " is outside 0.001-100; using " + fallback + ".");
            return fallback;
        }

        private static bool TryChimp(string text, out eChimps chimp) =>
            Enum.TryParse((text ?? "").Trim(), false, out chimp) && Enum.IsDefined(typeof(eChimps), chimp) &&
            chimp != eChimps.CHIMP_TYPE_NULL && chimp != eChimps.CHIMP_NUM_TYPES;

        private static eChimps Chimp(string text, eChimps fallback, string key, ManualLogSource log)
        {
            if (TryChimp(text, out eChimps chimp)) return chimp;
            log.LogWarning("Hobilar [Hobilar] " + key + "='" + text + "' is not a native unit type; using " + fallback + ".");
            return fallback;
        }

        private static Dictionary<eChimps, double> ParseMap(string text, ManualLogSource log)
        {
            var map = new Dictionary<eChimps, double>();
            foreach (string item in (text ?? "").Split(new[] { ',', ';' }, StringSplitOptions.RemoveEmptyEntries))
            {
                string[] pair = item.Split('=');
                if (pair.Length == 2 && TryChimp(pair[0], out eChimps chimp) &&
                    double.TryParse(pair[1].Trim(), NumberStyles.Float, CultureInfo.InvariantCulture, out double value) &&
                    value >= 0.001 && value <= 100)
                    map[chimp] = value;
                else log.LogWarning("Hobilar [Hobilar] MeleeDefenderMultipliers: ignored '" + item.Trim() + "'.");
            }
            return map;
        }
    }

    /// <summary>
    /// BAL-03. Exact-ID Hobilar HP (once per global ID, saved) and incoming projectile damage.
    /// Melee in both directions is resolved in RangerMeleeDamageRuntime's single dispatcher.
    /// Ordinary Knights and the native Knight tables are never changed. Singleplayer only.
    /// </summary>
    public sealed unsafe class HobilarCombatRuntime : IDisposable
    {
        private const int Magic = 0x48424C31, Version = 1;
        private readonly ManualLogSource log;
        private readonly Func<int, bool> isHobilar;
        private readonly Func<bool> canMutate;
        private readonly object engineLock;
        private readonly string saveKey;
        private readonly HashSet<uint> applied = new HashSet<uint>();
        private readonly IDisposable projectileSubscription;
        private bool disposed, warned;

        public long ProjectileHits { get; private set; }

        public HobilarCombatRuntime(ManualLogSource log, Func<int, bool> isHobilar, Func<bool> canMutate, string saveKey)
        {
            this.log = log;
            this.isHobilar = isHobilar;
            this.canMutate = canMutate;
            this.saveKey = saveKey;
            engineLock = typeof(global::EngineInterface).GetField("threadLock", BindingFlags.Static | BindingFlags.NonPublic).GetValue(null);
            ModSaveDataAPI.Instance.RegisterModDataHandler(saveKey, context => Save(), (bytes, context) => Load(bytes),
                () => { lock (engineLock) applied.Clear(); });
            try
            {
                GameTimeManagerAPI.Instance.OnTick += OnTick;
                projectileSubscription = UnitR3EventHooks.OnUnitTakeProjectileDamageEx.Observable
                    .Where(args => args.Phase == EventHookPhase.Pre).Subscribe(OnProjectileDamage);
            }
            catch { Dispose(); throw; }
            log.LogInfo($"Hobilar combat (BAL-03): HP {HobilarCombatSettings.HealthPercentOfKnight}% of a Knight once, melee x" +
                $"{HobilarCombatSettings.MeleeDamageMultiplier} of the Knight row (per-defender: " +
                string.Join(", ", HobilarCombatSettings.MeleeDefenderMultipliers.Select(p => p.Key + "=" + p.Value)) +
                $"), melee taken as {HobilarCombatSettings.IncomingMeleeAs} x{HobilarCombatSettings.IncomingMeleeMultiplier}, " +
                $"missiles taken as {HobilarCombatSettings.IncomingMissileAs} x{HobilarCombatSettings.IncomingMissileMultiplier}; exact IDs, singleplayer only.");
        }

        private bool Enabled => !disposed && canMutate() && !GameNetworkAPI.IsMultiplayerGame();

        private void OnTick(int tick)
        {
            if (!Enabled) return;
            lock (engineLock)
            {
                Span<GameUnit> units = GameUnitManagerAPI.Instance.GetUnitsAsSpan();
                HashSet<uint> seen = (tick & 255) == 0 ? new HashSet<uint>() : null;
                for (int index = 0; index < units.Length; index++)
                {
                    ref GameUnit unit = ref units[index];
                    if (unit.r_AliveState == 0 || unit.r_GlobalId == 0 || unit.r_UnitChimp != eChimps.CHIMP_TYPE_KNIGHT) continue;
                    int id = index + 1; // native IDs are one-based
                    if (!isHobilar(id)) continue;
                    seen?.Add(unit.r_GlobalId);
                    if (applied.Contains(unit.r_GlobalId) || unit.r_MaxHealth == 0) continue;
                    uint original = unit.r_MaxHealth;
                    uint maximum = (uint)Math.Max(1, Math.Min(int.MaxValue, (long)original * HobilarCombatSettings.HealthPercentOfKnight / 100));
                    uint health = (uint)Math.Min(maximum, (ulong)unit.r_CurrentHealth * maximum / original);
                    unit.r_MaxHealth = maximum;
                    unit.r_CurrentHealth = health; // preserve wounds; never refill
                    applied.Add(unit.r_GlobalId);
                    log.LogInfo($"Hobilar balance applied once: unit={id}, global={unit.r_GlobalId}, maxHP={original}->{maximum}, currentHP={health}.");
                }
                if (seen != null) applied.RemoveWhere(global => !seen.Contains(global));
            }
        }

        private void OnProjectileDamage(UnitTakeDamageByProjectileExEventArgs args)
        {
            if (disposed || args.Damage <= 0) return;
            try
            {
                lock (engineLock)
                {
                    if (!Enabled || args.AttackedUnitId <= 0 || !isHobilar(args.AttackedUnitId)) return;
                    var units = GameUnitManagerAPI.Instance;
                    if (!units.TryGetUnitById(args.AttackedUnitId, out GameUnit* victim) || victim == null ||
                        victim->r_UnitChimp != eChimps.CHIMP_TYPE_KNIGHT) return;
                    if (!GameProjectileManagerAPI.Instance.TryGetProjectileById(args.ProjectileId, out GameProjectile* projectile) ||
                        projectile == null) return;
                    // Native c_game_unit_takedamage_projectile picks the table by projectile type:
                    // 1 arrow (RVA 0x192BDA), 0x26 javelin (0x192C4E), 0x21 sling (0x192C8A), bolt (0x192C94).
                    eChimps knight = eChimps.CHIMP_TYPE_KNIGHT, asType = HobilarCombatSettings.IncomingMissileAs;
                    int nativeRow, asRow;
                    switch (projectile->r_ProjectileType)
                    {
                        case ProjectileType.ArcherArrow: nativeRow = units.GetRangedArrowDamageTo(knight); asRow = units.GetRangedArrowDamageTo(asType); break;
                        case ProjectileType.CrossbowBolt: nativeRow = units.GetRangedBoltDamageTo(knight); asRow = units.GetRangedBoltDamageTo(asType); break;
                        case ProjectileType.SlingerStone: nativeRow = units.GetRangedSlingerDamageTo(knight); asRow = units.GetRangedSlingerDamageTo(asType); break;
                        case ProjectileType.BedouinLance: nativeRow = units.GetRangedJavelinDamageTo(knight); asRow = units.GetRangedJavelinDamageTo(asType); break;
                        default: return; // siege, fire and other special projectiles keep the Knight carrier's native damage
                    }
                    if (nativeRow <= 0 || asRow <= 0) return;
                    // args.Damage already carries native's owner modifier and special cases for the Knight row;
                    // swapping the row by ratio keeps them, then the Hobilar multiplier applies once.
                    args.Damage = RangerRangedDamageRuntime.Scale(args.Damage,
                        (double)asRow / nativeRow * HobilarCombatSettings.IncomingMissileMultiplier);
                    ProjectileHits++;
                }
            }
            catch (Exception error)
            {
                if (!warned) { warned = true; log.LogError("Hobilar projectile adjustment failed; native damage kept: " + error); }
            }
        }

        public void Reset() { lock (engineLock) applied.Clear(); }

        private byte[] Save()
        {
            lock (engineLock)
            using (var stream = new MemoryStream())
            using (var writer = new BinaryWriter(stream))
            {
                writer.Write(Magic); writer.Write(Version); writer.Write(applied.Count);
                foreach (uint global in applied.OrderBy(g => g)) writer.Write(global);
                return stream.ToArray();
            }
        }

        private void Load(byte[] bytes)
        {
            var loaded = new HashSet<uint>();
            using (var stream = new MemoryStream(bytes, false))
            using (var reader = new BinaryReader(stream))
            {
                if (reader.ReadInt32() != Magic || reader.ReadInt32() != Version) throw new InvalidDataException("Unsupported Hobilar balance payload.");
                int count = reader.ReadInt32();
                if (count < 0 || count > 100000) throw new InvalidDataException("Invalid Hobilar balance record count.");
                for (int i = 0; i < count; i++)
                {
                    uint global = reader.ReadUInt32();
                    if (global == 0 || !loaded.Add(global)) throw new InvalidDataException("Invalid Hobilar balance record.");
                }
                if (stream.Position != stream.Length) throw new InvalidDataException("Trailing Hobilar balance data.");
            }
            lock (engineLock) { applied.Clear(); applied.UnionWith(loaded); }
            log.LogInfo($"Loaded {loaded.Count} Hobilar balance records without reapplying health.");
        }

        public void Dispose()
        {
            if (disposed) return;
            disposed = true;
            GameTimeManagerAPI.Instance.OnTick -= OnTick;
            projectileSubscription?.Dispose();
            ModSaveDataAPI.Instance.UnregisterModDataHandler(saveKey);
        }
    }
}
