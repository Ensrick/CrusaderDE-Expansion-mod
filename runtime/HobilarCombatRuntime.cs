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
        /// <summary>BAL-03 rev. Per-projectile damage the Hobilar takes, on the native projectile-table
        /// scale (replaces the Knight carrier's row). Maceman 1000/5000/500/2000, Arabian Swordsman
        /// 300/8000/200/300 (arrow/bolt/sling/javelin, RVAs 0x322990/0x322C70/0x322B00/0x322DE0).</summary>
        public static int IncomingArrowDamage { get; private set; } = 534;
        public static int IncomingBoltDamage { get; private set; } = 2000;
        public static int IncomingSlingDamage { get; private set; } = 300;
        public static int IncomingJavelinDamage { get; private set; } = 400;
        /// <summary>BAL-03 rev. Extra scale on melee an exact Ranger deals to an exact Hobilar.</summary>
        public static double IncomingMeleeMultiplierFromRanger { get; private set; } = 0.46;
        /// <summary>BAL-04 (author: "the ones with pennants do 25% more damage and have 25% more health").</summary>
        public static double PennantHealthMultiplier { get; private set; } = 1.25;
        public static double PennantDamageMultiplier { get; private set; } = 1.25;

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
            IncomingArrowDamage = Damage(config.Bind("Hobilar", "IncomingArrowDamage", 534,
                "BAL-03. Arrow damage the Hobilar takes, native table scale (Maceman 1000, Arabian Swordsman 300, Knight 150, " +
                "Horse Archer 1250). 534 = 30 Archer arrows to kill 16,000 HP. Applies to every Archer, Arabian Archer and " +
                "Horse Archer projectile. Replaces the Knight row; native and Tweaker modifiers still apply. Range 1-1000000.").Value, 534, "IncomingArrowDamage", log);
            IncomingBoltDamage = Damage(config.Bind("Hobilar", "IncomingBoltDamage", 2000,
                "BAL-03. Crossbow bolt damage the Hobilar takes (Maceman 5000, Arabian Swordsman 8000, Knight 2500). " +
                "2000 = 8 bolts to kill 16,000 HP. Range 1-1000000.").Value,
                2000, "IncomingBoltDamage", log);
            IncomingSlingDamage = Damage(config.Bind("Hobilar", "IncomingSlingDamage", 300,
                "BAL-03. Sling damage the Hobilar takes (Maceman 500, Arabian Swordsman 200, Knight 150). Range 1-1000000.").Value,
                300, "IncomingSlingDamage", log);
            IncomingJavelinDamage = Damage(config.Bind("Hobilar", "IncomingJavelinDamage", 400,
                "BAL-03. Javelin damage the Hobilar takes (Maceman 2000, Arabian Swordsman 300, Knight 200). Range 1-1000000.").Value,
                400, "IncomingJavelinDamage", log);
            var fromRanger = config.Bind("Hobilar", "IncomingMeleeMultiplierFromRanger", 0.46,
                "BAL-03. Extra scale on melee an exact Ranger deals to a Hobilar, on top of IncomingMeleeMultiplier. 0.46 makes the " +
                "Hobilar narrowly beat the BAL-02 final Ranger (3.1x HP, melee taken 1.55); see HOBILAR_STATS.md. Range 0.001-100.");
            if (Math.Abs(fromRanger.Value - 0.83) < 1e-9)
            {
                log.LogInfo("Config [Hobilar] IncomingMeleeMultiplierFromRanger migrated 0.83 -> 0.46 (old default).");
                fromRanger.Value = 0.46;
            }
            IncomingMeleeMultiplierFromRanger = Multiplier(fromRanger.Value, 0.46, "IncomingMeleeMultiplierFromRanger", log);
            PennantHealthMultiplier = Multiplier(config.Bind("Hobilar", "PennantHealthMultiplier", 1.25,
                "BAL-04. Extra maximum HP for Hobilars whose saved appearance has a pennant, applied once, preserving wounds. " +
                "Range 0.001-100.").Value, 1.25, "PennantHealthMultiplier", log);
            PennantDamageMultiplier = Multiplier(config.Bind("Hobilar", "PennantDamageMultiplier", 1.25,
                "BAL-04. Extra melee damage dealt by Hobilars whose saved appearance has a pennant. Range 0.001-100.").Value,
                1.25, "PennantDamageMultiplier", log);
        }

        private static int Damage(int value, int fallback, string key, ManualLogSource log)
        {
            if (value >= 1 && value <= 1000000) return value;
            log.LogWarning("Hobilar [Hobilar] " + key + "=" + value + " is outside 1-1000000; using " + fallback + ".");
            return fallback;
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
        private const int Magic = 0x48424C31, Version = 2; // v2 adds the BAL-04 pennant HP records
        private readonly ManualLogSource log;
        private readonly Func<int, bool> isHobilar;
        private readonly Func<bool> canMutate;
        private readonly object engineLock;
        private readonly string saveKey;
        private readonly HashSet<uint> applied = new HashSet<uint>();
        private readonly HashSet<uint> pennantApplied = new HashSet<uint>();
        /// <summary>BAL-04: true for an exact Hobilar whose saved appearance has a pennant. Set by the plugin.</summary>
        public Func<int, bool> IsPennant { get; set; }
        private readonly HashSet<int> loggedShots = new HashSet<int>();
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
                () => { lock (engineLock) { applied.Clear(); pennantApplied.Clear(); } });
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
                $"projectiles taken arrow/bolt/sling/javelin {HobilarCombatSettings.IncomingArrowDamage}/{HobilarCombatSettings.IncomingBoltDamage}/" +
                $"{HobilarCombatSettings.IncomingSlingDamage}/{HobilarCombatSettings.IncomingJavelinDamage}, Ranger melee taken x" +
                $"{HobilarCombatSettings.IncomingMeleeMultiplierFromRanger}; exact IDs, singleplayer only.");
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
                    if (unit.r_MaxHealth == 0) continue;
                    if (applied.Contains(unit.r_GlobalId))
                    {
                        ApplyPennant(ref unit, id); // BAL-04: also reaches Hobilars balanced before 0.8.41
                        continue;
                    }
                    uint original = unit.r_MaxHealth;
                    uint maximum = (uint)Math.Max(1, Math.Min(int.MaxValue, (long)original * HobilarCombatSettings.HealthPercentOfKnight / 100));
                    uint health = (uint)Math.Min(maximum, (ulong)unit.r_CurrentHealth * maximum / original);
                    unit.r_MaxHealth = maximum;
                    unit.r_CurrentHealth = health; // preserve wounds; never refill
                    applied.Add(unit.r_GlobalId);
                    log.LogInfo($"Hobilar balance applied once: unit={id}, global={unit.r_GlobalId}, maxHP={original}->{maximum}, currentHP={health}.");
                    ApplyPennant(ref unit, id);
                }
                if (seen != null)
                {
                    applied.RemoveWhere(global => !seen.Contains(global));
                    pennantApplied.RemoveWhere(global => !seen.Contains(global));
                }
            }
        }

        /// <summary>BAL-04. Pennant Hobilars: max HP x PennantHealthMultiplier once, proportional, wounds kept.</summary>
        private void ApplyPennant(ref GameUnit unit, int id)
        {
            Func<int, bool> pennant = IsPennant;
            if (pennant == null || pennantApplied.Contains(unit.r_GlobalId) || !pennant(id)) return;
            uint original = unit.r_MaxHealth;
            uint maximum = (uint)Math.Max(1, Math.Min(int.MaxValue,
                Math.Round(original * HobilarCombatSettings.PennantHealthMultiplier, MidpointRounding.AwayFromZero)));
            uint health = (uint)Math.Min(maximum, (ulong)unit.r_CurrentHealth * maximum / original);
            unit.r_MaxHealth = maximum;
            unit.r_CurrentHealth = health;
            pennantApplied.Add(unit.r_GlobalId);
            log.LogInfo($"Hobilar pennant bonus applied once: unit={id}, global={unit.r_GlobalId}, maxHP={original}->{maximum}, currentHP={health}.");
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
                    eChimps knight = eChimps.CHIMP_TYPE_KNIGHT;
                    ProjectileType type = projectile->r_ProjectileType;
                    // The shooter decides "arrow": the Arabian Archer and Horse Archer fire through native's
                    // shared helper 0x1883B0, whose projectile-type argument was not resolved from source, so
                    // their arrows are matched by shooter type rather than by ArcherArrow alone.
                    eChimps shooter = eChimps.CHIMP_TYPE_NULL;
                    if (args.AttackingUnitId > 0 && units.TryGetUnitById(args.AttackingUnitId, out GameUnit* source) && source != null)
                        shooter = source->r_UnitChimp;
                    bool archerShot = shooter == eChimps.CHIMP_TYPE_ARCHER || shooter == eChimps.CHIMP_TYPE_ARAB_BOW ||
                        shooter == eChimps.CHIMP_TYPE_ARAB_HORSEMAN;
                    if (loggedShots.Add(((int)shooter << 16) | (int)type))
                        log.LogInfo($"HOBILAR_PROJECTILE_TYPE shooter={shooter}, projectileType={type} ({(int)type}); arrow override={archerShot || type == ProjectileType.ArcherArrow}.");
                    // Native table used for the Knight row, by projectile type: 1 arrow (RVA 0x192BDA),
                    // 0x26 javelin (0x192C4E), 0x21 sling (0x192C8A), any other type the bolt table (0x192C94).
                    int nativeRow = type == ProjectileType.ArcherArrow ? units.GetRangedArrowDamageTo(knight)
                        : type == ProjectileType.SlingerStone ? units.GetRangedSlingerDamageTo(knight)
                        : type == ProjectileType.BedouinLance ? units.GetRangedJavelinDamageTo(knight)
                        : units.GetRangedBoltDamageTo(knight);
                    int hobilarRow;
                    if (archerShot || type == ProjectileType.ArcherArrow) hobilarRow = HobilarCombatSettings.IncomingArrowDamage;
                    else if (type == ProjectileType.CrossbowBolt) hobilarRow = HobilarCombatSettings.IncomingBoltDamage;
                    else if (type == ProjectileType.SlingerStone) hobilarRow = HobilarCombatSettings.IncomingSlingDamage;
                    else if (type == ProjectileType.BedouinLance) hobilarRow = HobilarCombatSettings.IncomingJavelinDamage;
                    else return; // siege, fire and other special projectiles keep the Knight carrier's native damage
                    if (nativeRow <= 0) return;
                    // args.Damage already carries native's owner modifier and special cases for the live Knight
                    // row; replacing that row by ratio keeps them (and Tweaker's ranged multiplier) once.
                    args.Damage = RangerRangedDamageRuntime.Scale(args.Damage, (double)hobilarRow / nativeRow);
                    ProjectileHits++;
                }
            }
            catch (Exception error)
            {
                if (!warned) { warned = true; log.LogError("Hobilar projectile adjustment failed; native damage kept: " + error); }
            }
        }

        public void Reset() { lock (engineLock) { applied.Clear(); pennantApplied.Clear(); } }

        private byte[] Save()
        {
            lock (engineLock)
            using (var stream = new MemoryStream())
            using (var writer = new BinaryWriter(stream))
            {
                writer.Write(Magic); writer.Write(Version); writer.Write(applied.Count);
                foreach (uint global in applied.OrderBy(g => g)) writer.Write(global);
                writer.Write(pennantApplied.Count);
                foreach (uint global in pennantApplied.OrderBy(g => g)) writer.Write(global);
                return stream.ToArray();
            }
        }

        private void Load(byte[] bytes)
        {
            var loaded = new HashSet<uint>();
            var loadedPennant = new HashSet<uint>();
            using (var stream = new MemoryStream(bytes, false))
            using (var reader = new BinaryReader(stream))
            {
                int version;
                if (reader.ReadInt32() != Magic || ((version = reader.ReadInt32()) != 1 && version != Version))
                    throw new InvalidDataException("Unsupported Hobilar balance payload.");
                ReadSet(reader, loaded);
                if (version >= 2) ReadSet(reader, loadedPennant); // v1 saves predate BAL-04: bonus applies once on load
                if (stream.Position != stream.Length) throw new InvalidDataException("Trailing Hobilar balance data.");
            }
            lock (engineLock)
            {
                applied.Clear(); applied.UnionWith(loaded);
                pennantApplied.Clear(); pennantApplied.UnionWith(loadedPennant);
            }
            log.LogInfo($"Loaded {loaded.Count} Hobilar balance records without reapplying health.");
        }

        private static void ReadSet(BinaryReader reader, HashSet<uint> into)
        {
            int count = reader.ReadInt32();
            if (count < 0 || count > 100000) throw new InvalidDataException("Invalid Hobilar balance record count.");
            for (int i = 0; i < count; i++)
            {
                uint global = reader.ReadUInt32();
                if (global == 0 || !into.Add(global)) throw new InvalidDataException("Invalid Hobilar balance record.");
            }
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
