using BepInEx.Logging;
using R3;
using SHCDESE.API;
using SHCDESE.EventAPI;
using SHCDESE.EventAPI.Units;
using SHCDESE.Interop;
using System;
using System.Collections.Generic;
using System.Runtime.InteropServices;
using System.Security.Cryptography;

namespace RangerPrototype
{
    /// <summary>
    /// UNIT-05k. Gives a registered unit variant the native melee sounds of another unit type
    /// (<see cref="UnitVariant.MeleeSoundsAs"/>) instead of its carrier's: the Hobilar, a Knight
    /// carrier, attacks with the Camel Lancer's sounds. Profiles and RVAs are in
    /// <see cref="UnitVariants.MeleeSoundsOf"/>.
    ///
    /// Mechanism, the combat-audio queue readback used for the Ranger (AUDIO-01 / combat audio),
    /// generalised by variant: native queues every positional sound as a 42-byte command16 record
    /// (append 0x1A41E0 into the return queue 0xA98820: buffer +0, count +8, sound ID +6, tile
    /// +2/+4). Managed GameMap command 16 then calls SFXManager.playSound(id). Right after the
    /// carrier's own code queues a cue for an exact variant attacker, this rewrites that record's
    /// sound ID to the target profile's cue for the same role; a role the target does not have
    /// becomes 0 (FX_NULL, whose SFX row is all "Null", so playSound returns without playing).
    /// * Swing/clash: around the carrier's state-machine step (Knight 0x1493E0, via the one existing
    ///   RALLY-01 detour), only records at the attacker's tile with the carrier's swing/clash ID.
    /// * Kill/weapon hit: between SE's Pre and Post of the melee routine 0x199110 for an exact
    ///   variant attacker, only records at the attacker's or victim's tile with a kill/hit ID.
    /// No unit type, damage, timer, target or native code is changed, and SE subscribers (e.g. the
    /// Tweaker's melee multiplier) still see the carrier type. Ordinary units are never touched.
    /// Singleplayer only.
    /// </summary>
    public sealed unsafe class VariantMeleeSoundRuntime : IDisposable
    {
        private const int QueueAppendRva = 0x1A41E0, ReturnQueueRva = 0xA98820;
        private const int MeleeRoutineRva = 0x199110, MeleeRoutineAuditLength = 0x850;
        private const string MeleeRoutineSha256 = "b00d2be612a36f6808857df2ab77279cbc89a5259bd45e5012fe45af73b70802";
        private const string QueueAppendSha256 = "2df29c3f7f7c0a197b22757f3c2619db6efeb68e90b2060e65dc6d22bbcc2a82";
        private const int RecordSize = 42, MaxScan = 128;

        private readonly ManualLogSource log;
        private readonly Func<IReadOnlyList<UnitVariant>> variants;
        private readonly Func<int, UnitVariant> classify;
        private readonly Func<bool> canObserve;
        private IntPtr returnQueue;
        private IDisposable meleeSubscription;
        private NativeVariantRally observedRally;
        private PendingStrike pending;
        private bool initialized, disposed, warnedStrike;

        /// <summary>Carrier swing/clash records rewritten for an exact variant attacker.</summary>
        public long StateCuesRouted { get; private set; }
        /// <summary>Carrier kill/weapon-hit records rewritten for an exact variant attacker.</summary>
        public long StrikeCuesRouted { get; private set; }
        /// <summary>True once the Knight-step observer is attached (swing/clash routing available).</summary>
        public bool StateRoutingActive { get; private set; }
        /// <summary>Every rewrite: variant key, attacker global, original ID, routed ID.</summary>
        public event Action<string, uint, int, int> CueRouted;

        public VariantMeleeSoundRuntime(ManualLogSource log, Func<IReadOnlyList<UnitVariant>> variants,
            Func<int, UnitVariant> classify, Func<bool> canObserve)
        {
            this.log = log ?? throw new ArgumentNullException(nameof(log));
            this.variants = variants ?? throw new ArgumentNullException(nameof(variants));
            this.classify = classify ?? throw new ArgumentNullException(nameof(classify));
            this.canObserve = canObserve ?? throw new ArgumentNullException(nameof(canObserve));
        }

        /// <param name="rally">The owner of the single Knight state detour; null or inactive = no swing/clash routing.</param>
        internal void Initialize(IntPtr libraryHandle, ReadOnlySpan<byte> originalMappedImage, NativeVariantRally rally)
        {
            if (disposed) throw new ObjectDisposedException(nameof(VariantMeleeSoundRuntime));
            if (initialized) return;
            if (libraryHandle == IntPtr.Zero) throw new InvalidOperationException("Variant melee sounds: invalid module handle.");
            if ((int)eChimps.CHIMP_TYPE_KNIGHT != 28 || (int)eChimps.CHIMP_TYPE_BEDOUIN_CAMEL_LANCER != 78)
                throw new InvalidOperationException("Variant melee sounds: eChimps numbering differs from the audited table.");
            Audit(originalMappedImage, QueueAppendRva, 0x80, QueueAppendSha256, "queue append");
            Audit(originalMappedImage, MeleeRoutineRva, MeleeRoutineAuditLength, MeleeRoutineSha256, "melee routine");
            returnQueue = IntPtr.Add(libraryHandle, ReturnQueueRva);

            var routes = new List<string>();
            foreach (UnitVariant variant in variants())
            {
                if (!TryProfiles(variant, out NativeMeleeSounds from, out NativeMeleeSounds to)) continue;
                routes.Add($"{variant.Key} {from.Attacker}->{to.Attacker} (swing {from.Swing}->{to.Swing}, clash {from.Clash}->{to.Clash}, " +
                    $"kill {from.Kill}/{from.KillAlternate}->{to.Kill}/{to.KillAlternate}, weapon hit {from.WeaponHit}->{to.WeaponHit})");
            }
            if (routes.Count == 0) { log.LogInfo("Variant melee sounds: no registered variant routes its melee sounds."); initialized = true; return; }

            meleeSubscription = UnitR3EventHooks.OnUnitTakeMeleeDamage.Observable.Subscribe(OnMelee);
            if (rally != null && rally.KnightCounterIsolationActive)
            {
                rally.KnightStepObserver = ObserveKnightStep;
                observedRally = rally;
                StateRoutingActive = true;
            }
            initialized = true;
            log.LogInfo("Variant melee sounds enabled: " + string.Join("; ", routes) +
                (StateRoutingActive ? "" : ". Knight state detour unavailable: swing/clash stay the carrier's") + ".");
        }

        private bool Enabled => initialized && !disposed && canObserve() && !GameNetworkAPI.IsMultiplayerGame();

        private static bool TryProfiles(UnitVariant variant, out NativeMeleeSounds from, out NativeMeleeSounds to)
        {
            from = to = null;
            if (variant == null || variant.MeleeSoundsAs == null) return false;
            from = UnitVariants.MeleeSoundsOf(variant.Carrier);
            to = UnitVariants.MeleeSoundsOf(variant.MeleeSoundsAs.Value);
            return from != null && to != null && from.Attacker != to.Attacker;
        }

        /// <summary>Exact variant attacker whose live type is still its carrier.</summary>
        private bool TryAttacker(int unitId, out UnitVariant variant, out GameUnit* unit,
            out NativeMeleeSounds from, out NativeMeleeSounds to)
        {
            variant = null; unit = null; from = to = null;
            if (unitId <= 0 || !GameUnitManagerAPI.Instance.TryGetUnitById(unitId, out unit) || unit == null ||
                unit->r_GlobalId == 0) return false;
            variant = classify(unitId);
            return TryProfiles(variant, out from, out to) && unit->r_UnitChimp == variant.Carrier;
        }

        // ---- Swing and clash: the carrier's own state-machine step ----

        private Action ObserveKnightStep(int unitId)
        {
            if (!Enabled || !TryAttacker(unitId, out UnitVariant variant, out GameUnit* unit, out NativeMeleeSounds from, out NativeMeleeSounds to) ||
                variant.Carrier != eChimps.CHIMP_TYPE_KNIGHT) return null;
            QueueSnapshot before = Snapshot();
            if (before.Buffer == IntPtr.Zero) return null;
            uint global = unit->r_GlobalId;
            int x = unit->r_CurrentTilePositionX, y = unit->r_CurrentTilePositionY;
            return () =>
            {
                // Re-resolve: never trust a pointer across the native step.
                if (!GameUnitManagerAPI.Instance.TryGetUnitById(unitId, out GameUnit* after) || after == null || after->r_GlobalId != global) return;
                int ax = after->r_CurrentTilePositionX, ay = after->r_CurrentTilePositionY;
                Rewrite(before, variant, global, id => from.MapStateCue(id, to),
                    (rx, ry) => (rx == x && ry == y) || (rx == ax && ry == ay), counter: true);
            };
        }

        // ---- Kill and weapon hit: the melee routine, keyed by the attacker's type ----

        private void OnMelee(UnitTakeDamageByMeleeEventArgs args)
        {
            try
            {
                if (args.Phase == EventHookPhase.Pre)
                {
                    pending = default;
                    if (!Enabled || !TryAttacker(args.AttackingUnitId, out UnitVariant variant, out GameUnit* attacker, out _, out _) ||
                        !GameUnitManagerAPI.Instance.TryGetUnitById(args.DamagedUnitId, out GameUnit* victim) || victim == null) return;
                    QueueSnapshot before = Snapshot();
                    if (before.Buffer == IntPtr.Zero) return;
                    pending = new PendingStrike {
                        Active = true, AttackerId = args.AttackingUnitId, VictimId = args.DamagedUnitId, Global = attacker->r_GlobalId,
                        Variant = variant, Before = before,
                        AttackerX = attacker->r_CurrentTilePositionX, AttackerY = attacker->r_CurrentTilePositionY,
                        VictimX = victim->r_CurrentTilePositionX, VictimY = victim->r_CurrentTilePositionY
                    };
                    return;
                }
                if (args.Phase != EventHookPhase.Post || !pending.Active) return;
                PendingStrike strike = pending;
                pending = default;
                // Post carries the call's original IDs; anything else is a different call.
                if (args.AttackingUnitId != strike.AttackerId || args.DamagedUnitId != strike.VictimId || !Enabled) return;
                if (!TryProfiles(strike.Variant, out NativeMeleeSounds from, out NativeMeleeSounds to)) return;
                Rewrite(strike.Before, strike.Variant, strike.Global, id => from.MapStrikeCue(id, to),
                    (rx, ry) => (rx == strike.AttackerX && ry == strike.AttackerY) || (rx == strike.VictimX && ry == strike.VictimY),
                    counter: false);
            }
            catch (Exception error)
            {
                pending = default;
                if (warnedStrike) return;
                warnedStrike = true;
                log.LogError("Variant melee strike sound routing failed; native sounds continue: " + error);
            }
        }

        // ---- The shared readback and rewrite ----

        private void Rewrite(QueueSnapshot before, UnitVariant variant, uint global, Func<int, int> map,
            Func<int, int, bool> atTile, bool counter)
        {
            QueueSnapshot after = Snapshot();
            if (after.Buffer != before.Buffer || after.Count < before.Count || after.Count - before.Count > MaxScan) return;
            for (int i = before.Count; i < after.Count; i++)
            {
                IntPtr record = IntPtr.Add(after.Buffer, i * RecordSize);
                // Only an original positional sound record: command 16, volume/pan -1, flag 0.
                if (Marshal.ReadInt16(record) != 16 || Marshal.ReadInt16(record, 0x16) != -1 ||
                    Marshal.ReadInt16(record, 0x18) != -1 || Marshal.ReadInt16(record, 0x1A) != 0) continue;
                int soundId = (ushort)Marshal.ReadInt16(record, 6);
                int routed = map(soundId);
                if (routed == soundId || !atTile(Marshal.ReadInt16(record, 2), Marshal.ReadInt16(record, 4))) continue;
                Marshal.WriteInt16(record, 6, unchecked((short)routed));
                if (counter) StateCuesRouted++; else StrikeCuesRouted++;
                CueRouted?.Invoke(variant.Key, global, soundId, routed);
            }
        }

        private QueueSnapshot Snapshot()
        {
            var result = new QueueSnapshot { Buffer = Marshal.ReadIntPtr(returnQueue), Count = Marshal.ReadInt32(returnQueue, 8) };
            if (result.Count < 0 || result.Count > 1000000) result.Buffer = IntPtr.Zero;
            return result;
        }

        private static void Audit(ReadOnlySpan<byte> image, int rva, int length, string expected, string what)
        {
            if (image.Length < rva + length) throw new InvalidOperationException("Variant melee sounds: " + what + " is outside the image.");
            string hash;
            using (var sha = SHA256.Create()) hash = BitConverter.ToString(sha.ComputeHash(image.Slice(rva, length).ToArray())).Replace("-", "").ToLowerInvariant();
            if (hash != expected) throw new InvalidOperationException("Variant melee sounds: " + what + " differs from the audited build at 0x" + rva.ToString("X") + ": " + hash);
        }

        public void Dispose()
        {
            if (disposed) return;
            disposed = true;
            meleeSubscription?.Dispose();
            meleeSubscription = null;
            if (observedRally != null) observedRally.KnightStepObserver = null;
            observedRally = null;
            pending = default;
            CueRouted = null;
        }

        private struct QueueSnapshot { public IntPtr Buffer; public int Count; }
        private struct PendingStrike
        {
            public bool Active;
            public int AttackerId, VictimId, AttackerX, AttackerY, VictimX, VictimY;
            public uint Global;
            public UnitVariant Variant;
            public QueueSnapshot Before;
        }
    }
}
