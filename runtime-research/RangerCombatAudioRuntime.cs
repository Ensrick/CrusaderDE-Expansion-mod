using BepInEx.Logging;
using PolyHook2.Managed;
using SHCDESE.API;
using SHCDESE.Interop;
using SHCDESE.Interop.Enums;
using System;
using System.Collections.Generic;
using System.Runtime.InteropServices;
using System.Security.Cryptography;

namespace RangerPrototype
{
    /// <summary>
    /// Stock positional melee effects for exact Ranger instances. A Ranger defender
    /// also receives the Swordsman's otherwise missing steel clash. Native unit types,
    /// attack timing, target pain, arrows and ordinary-versus-ordinary combat are unchanged.
    /// </summary>
    public sealed unsafe class RangerCombatAudioRuntime : IDisposable
    {
        private const int PlaySoundRva = 0x2960, SoundManagerRva = 0x64C4490;
        private const int TargetMaterialRva = 0x7F960, TileManagerRva = 0x405EDB0;
        private const int SwordsmanStateRva = 0x1483F0, CurrentUnitRva = 0x9302C4, ReturnQueueRva = 0xA98820;
        private const ulong PrimaryClangTargets = 0xA00008000001FUL;
        private readonly ManualLogSource log;
        private readonly NativeRangerRecruitment recruitment;
        private readonly Func<int, bool> isRanger;
        private readonly Func<bool> canObserve;
        private readonly Dictionary<int, Phase> previous = new Dictionary<int, Phase>();
        private readonly Dictionary<int, RecoveryClang> recoveryClangs = new Dictionary<int, RecoveryClang>();
        private const int ExtendedRecoveryDelay = 15;
        private PlaySoundDelegate playSound;
        private TargetMaterialDelegate targetMaterial;
        private StateDelegate swordsmanCallback;
        private X64ManagedFunctionDetour<StateDelegate> swordsmanHook;
        private IntPtr soundManager, tileManager, module, returnQueue;
        private bool initialized, disposed, queueWarning;

        [UnmanagedFunctionPointer(CallingConvention.Cdecl)]
        private delegate void PlaySoundDelegate(IntPtr soundManager, int tileX, int tileY, int soundId);
        [UnmanagedFunctionPointer(CallingConvention.Cdecl)]
        private delegate int TargetMaterialDelegate(IntPtr tileManager, int tileId);
        [UnmanagedFunctionPointer(CallingConvention.Cdecl)]
        private delegate void StateDelegate();

        public long SwishesQueued { get; private set; }
        public long ClashesQueued { get; private set; }
        public long BuildingHitsQueued { get; private set; }
        public long RangerDefenderClashesQueued { get; private set; }
        public long VerifiedNativeRecords { get; private set; }
        public long RecoveryClashesQueued { get; private set; }
        public event Action<int, int> EffectQueued;
        /// <summary>Exact pre-FSM context, including ordinary baseline units; read-only.</summary>
        public event Action<CombatAudioStep> StateObserved;
        /// <summary>Read back from the native 42-byte command queue, not merely an attempted call.</summary>
        public event Action<CombatAudioEvidence> NativeEffectQueued;

        public RangerCombatAudioRuntime(ManualLogSource log, NativeRangerRecruitment recruitment,
            Func<int, bool> isRanger, Func<bool> canObserve = null)
        {
            this.log = log ?? throw new ArgumentNullException(nameof(log));
            this.recruitment = recruitment ?? throw new ArgumentNullException(nameof(recruitment));
            this.isRanger = isRanger ?? throw new ArgumentNullException(nameof(isRanger));
            this.canObserve = canObserve ?? (() => Director.instance != null && Director.instance.SimRunning);
        }

        public void Initialize(IntPtr libraryHandle, ReadOnlySpan<byte> originalMappedImage)
        {
            if (disposed) throw new ObjectDisposedException(nameof(RangerCombatAudioRuntime));
            if (initialized) return;
            ValidateFunction(libraryHandle, originalMappedImage, PlaySoundRva, 48,
                "704036f91d6edd6661276b74215efe831f90a8c822473f4894340d3adeb5cf81");
            ValidateFunction(libraryHandle, originalMappedImage, TargetMaterialRva, 128,
                "02c4e2b4a380caba1df08aaed87d862d9d8597a373bcee3d61824e671ede5853");
            ValidateFunction(libraryHandle, originalMappedImage, 0x1A41E0, 128,
                "2df29c3f7f7c0a197b22757f3c2619db6efeb68e90b2060e65dc6d22bbcc2a82");
            ValidateFunction(libraryHandle, originalMappedImage, SwordsmanStateRva, 256,
                "b6cddc50da39999190c98824468e6deff433f46d3195e749baab48ef22c4fa3b");
            if (originalMappedImage.Length <= SoundManagerRva || originalMappedImage.Length <= TileManagerRva)
                throw new InvalidOperationException("Ranger combat audio: native globals are outside the loaded image.");
            playSound = Marshal.GetDelegateForFunctionPointer<PlaySoundDelegate>(IntPtr.Add(libraryHandle, PlaySoundRva));
            targetMaterial = Marshal.GetDelegateForFunctionPointer<TargetMaterialDelegate>(IntPtr.Add(libraryHandle, TargetMaterialRva));
            soundManager = IntPtr.Add(libraryHandle, SoundManagerRva);
            tileManager = IntPtr.Add(libraryHandle, TileManagerRva);
            returnQueue = IntPtr.Add(libraryHandle, ReturnQueueRva);
            module = libraryHandle;
            // PolyHook2.NET does not retain the delegate; keep this field rooted.
            swordsmanCallback = OnSwordsmanState;
            swordsmanHook = new X64ManagedFunctionDetour<StateDelegate>(
                unchecked((ulong)libraryHandle.ToInt64()) + SwordsmanStateRva, swordsmanCallback, true);
            if (!swordsmanHook.IsHooked() || swordsmanHook.Trampoline == null)
                throw new InvalidOperationException("Swordsman combat audio observer did not activate.");
            initialized = true;
            recruitment.ArcherStateExecuting += OnArcherState;
            log.LogInfo("Ranger combat audio enabled: stock positional swish145/clashes65/66, exact Ranger defenders included; editor observer supported; native queue records verified; bow/projectile audio unchanged.");
        }

        private bool Enabled => initialized && !disposed && !GameNetworkAPI.IsMultiplayerGame() && canObserve();

        private void OnArcherState(int unitId)
        {
            if (!Enabled || !TryStep(unitId, eChimps.CHIMP_TYPE_ARCHER, out CombatAudioStep step, out GameUnit* unit)) return;
            StateObserved?.Invoke(step);
            if (!isRanger(unitId)) return;
            bool advanced = NewAnimationStep(step);
            QueueRecoveryClang(step, advanced);
            if (!advanced) return;
            int soundId = 0;
            if (step.State == 106 && step.TargetId != 0)
            {
                if (step.Counter == 4) soundId = 145;
                else if (step.Counter == 5)
                {
                    // The alternate recovery helper lengthens this interval. Its
                    // clang was emitted four real native updates after phase4, at
                    // the original elapsed time, rather than waiting for phase5.
                    if (step.Variant == 1 && (step.AnimationDelay == ExtendedRecoveryDelay ||
                        (recoveryClangs.TryGetValue(unitId, out RecoveryClang emitted) && emitted.Emitted &&
                         emitted.Global == step.Global && emitted.TargetGlobal == step.TargetGlobal))) return;
                    // Identity, not carrier type, determines whether this defender
                    // carries a sword. Ordinary Archer22 remains outside the stock mask.
                    int targetType = isRanger(step.TargetId) ? 27 : step.TargetType;
                    soundId = ClangForTarget(targetType, step.Variant);
                }
            }
            else if (step.State == 107 && step.Counter == 7)
            {
                int tileId = unchecked((int)unit->r_AI_ContextTargetBuildingTileId);
                if (tileId < 0 || tileId >= 800 * 800) return;
                int material = targetMaterial(tileManager, tileId);
                soundId = material == 1 ? 164 : material == 2 ? 163 : 0;
            }
            if (soundId != 0) QueueCustom(step, soundId);
        }

        private void QueueRecoveryClang(CombatAudioStep step, bool advanced)
        {
            if (step.State != 106 || step.Variant != 1 || step.Counter < 4 || step.Counter > 5)
            { recoveryClangs.Remove(step.UnitId); return; }
            if (step.Counter != 4) return;
            if (advanced || !recoveryClangs.TryGetValue(step.UnitId, out RecoveryClang token) ||
                token.Global != step.Global || token.StartClock != step.AnimationStartClock || token.TargetGlobal != step.TargetGlobal)
            {
                token = new RecoveryClang { Global = step.Global, TargetGlobal = step.TargetGlobal, StartClock = step.AnimationStartClock };
                recoveryClangs[step.UnitId] = token;
            }
            if (token.Emitted || step.TargetId == 0 || step.AnimationDelay != ExtendedRecoveryDelay || step.AnimationElapsed != 4) return;
            int targetType = isRanger(step.TargetId) ? 27 : step.TargetType;
            if (ClangForTarget(targetType, 1) != 66) return;
            // This observes the existing unit clock; it does not advance animation,
            // issue damage, modify a timer, or schedule wall-clock work for another unit.
            token.Emitted = true;
            recoveryClangs[step.UnitId] = token;
            if (QueueCustom(step, 66, true)) RecoveryClashesQueued++;
        }

        private void OnSwordsmanState()
        {
            CombatAudioStep step = default;
            bool observed = false;
            QueueSnapshot before = default;
            try
            {
                int unitId = Marshal.ReadInt32(IntPtr.Add(module, CurrentUnitRva));
                if (Enabled && TryStep(unitId, eChimps.CHIMP_TYPE_SWORDSMAN, out step, out GameUnit* unit))
                {
                    // Read ordinary queue deltas only while a diagnostic consumer is
                    // subscribed. Normal play needs no per-Swordsman queue scanning.
                    observed = NativeEffectQueued != null;
                    StateObserved?.Invoke(step);
                    // Native Swordsman excludes Archer22 from its clang mask. Add
                    // exactly that absent sound for an exact Ranger defender only.
                    if (step.State == 106 && step.Counter == 5 && step.TargetType == 22 &&
                        isRanger(step.TargetId) && NewAnimationStep(step))
                    {
                        if (QueueCustom(step, step.Variant == 0 ? 65 : 66)) RangerDefenderClashesQueued++;
                    }
                    else NewAnimationStep(step);
                    if (observed) before = SnapshotQueue();
                }
            }
            catch (Exception error) { log.LogError("Ranger Swordsman audio pre-observer failed: " + error); }
            // The original FSM executes exactly once and sees every original field.
            swordsmanHook.Trampoline();
            if (!observed) return;
            try
            {
                QueueSnapshot after = SnapshotQueue();
                if (before.Buffer == IntPtr.Zero || before.Buffer != after.Buffer || after.Count < before.Count || after.Count - before.Count > 128) return;
                for (int i = before.Count; i < after.Count; i++)
                {
                    CombatAudioEvidence evidence = ReadEvidence(step, after.Buffer, i, false);
                    if (evidence.SoundId == 145 || evidence.SoundId == 65 || evidence.SoundId == 66 || evidence.SoundId == 163 || evidence.SoundId == 164)
                        Publish(evidence);
                }
            }
            catch (Exception error) { log.LogError("Ranger Swordsman audio queue observer failed: " + error); }
        }

        private bool TryStep(int id, eChimps type, out CombatAudioStep step, out GameUnit* unit)
        {
            step = default;
            if (!GameUnitManagerAPI.Instance.TryGetUnitById(id, out unit) || unit == null ||
                unit->r_AliveState != AliveState.IsAlive || unit->r_GlobalId == 0 || unit->r_UnitChimp != type) return false;
            int targetId = unit->r_AttackingUnitId;
            GameUnit* target = null;
            if (targetId != 0 && (!GameUnitManagerAPI.Instance.TryGetUnitById(targetId, out target) || target == null || target->r_GlobalId == 0)) targetId = 0;
            int rawVariant = *(ushort*)((byte*)unit + 0x37C);
            step = new CombatAudioStep {
                UnitId = id, Global = unit->r_GlobalId, UnitType = (int)type, State = unit->r_AIState,
                Counter = unit->r_AnimationTimer, Advanced = *(int*)((byte*)unit + 0x4C) != 0,
                Variant = type == eChimps.CHIMP_TYPE_ARCHER ? (rawVariant == 1 ? 1 : 0) : (rawVariant == 0 ? 0 : 1),
                TargetId = targetId, TargetGlobal = targetId == 0 ? 0 : target->r_GlobalId,
                TargetType = targetId == 0 ? 0 : (int)target->r_UnitChimp,
                TileX = unit->r_CurrentTilePositionX, TileY = unit->r_CurrentTilePositionY,
                AnimationStartClock = *(int*)((byte*)unit + 0x38),
                AnimationElapsed = unchecked(*(int*)((byte*)unit + 0x3C) - *(int*)((byte*)unit + 0x38)),
                AnimationDelay = *(int*)((byte*)unit + 0x40)
            };
            return true;
        }

        private bool NewAnimationStep(CombatAudioStep step)
        {
            if (!step.Advanced) return false;
            var phase = new Phase { Global = step.Global, State = step.State, Counter = step.Counter, Variant = step.Variant };
            if (previous.TryGetValue(step.UnitId, out Phase prior) && prior.Equals(phase)) return false;
            previous[step.UnitId] = phase;
            return true;
        }

        private static int ClangForTarget(int targetType, int variant)
        {
            int shift = targetType - 24;
            if (variant == 0 && shift >= 0 && shift < 52 && ((PrimaryClangTargets >> shift) & 1UL) != 0) return 65;
            if (variant == 1 && ((targetType >= 24 && targetType <= 28) || targetType == 73)) return 66;
            return 0;
        }

        private bool QueueCustom(CombatAudioStep step, int soundId, bool recoveryTiming = false)
        {
            QueueSnapshot before = SnapshotQueue();
            playSound(soundManager, step.TileX, step.TileY, soundId);
            QueueSnapshot after = SnapshotQueue();
            if (before.Buffer == IntPtr.Zero || before.Buffer != after.Buffer || after.Count != before.Count + 1)
            { WarnQueue(); return false; }
            CombatAudioEvidence evidence = ReadEvidence(step, after.Buffer, before.Count, true);
            if (evidence.SoundId != soundId || evidence.TileX != step.TileX || evidence.TileY != step.TileY)
            { WarnQueue(); return false; }
            evidence.RecoveryTiming = recoveryTiming;
            if (soundId == 145) SwishesQueued++;
            else if (soundId == 65 || soundId == 66) ClashesQueued++;
            else BuildingHitsQueued++;
            Publish(evidence);
            EffectQueued?.Invoke(unchecked((int)step.Global), soundId);
            return true;
        }

        private void WarnQueue()
        {
            if (queueWarning) return;
            queueWarning = true;
            log.LogWarning("Ranger melee sound call did not yield its expected native command16 record; diagnostic counters do not count this attempt.");
        }

        private QueueSnapshot SnapshotQueue()
        {
            var result = new QueueSnapshot { Buffer = Marshal.ReadIntPtr(returnQueue), Count = Marshal.ReadInt32(returnQueue, 8) };
            // A bounded read of the original engine-owned return buffer. No queue,
            // count, volume, pan or camera state is changed by the observer.
            if (result.Count < 0 || result.Count > 1000000) result.Buffer = IntPtr.Zero;
            return result;
        }

        private static CombatAudioEvidence ReadEvidence(CombatAudioStep step, IntPtr buffer, int index, bool custom)
        {
            IntPtr record = IntPtr.Add(buffer, checked(index * 42));
            if (Marshal.ReadInt16(record) != 16 || Marshal.ReadInt16(record, 0x16) != -1 ||
                Marshal.ReadInt16(record, 0x18) != -1 || Marshal.ReadInt16(record, 0x1A) != 0) return default;
            return new CombatAudioEvidence {
                Step = step, SoundId = (ushort)Marshal.ReadInt16(record, 6), QueueIndex = index,
                TileX = (short)Marshal.ReadInt16(record, 2), TileY = (short)Marshal.ReadInt16(record, 4), Custom = custom
            };
        }

        private void Publish(CombatAudioEvidence evidence)
        {
            VerifiedNativeRecords++;
            NativeEffectQueued?.Invoke(evidence);
        }

        private static void ValidateFunction(IntPtr libraryHandle, ReadOnlySpan<byte> image, int rva, int length, string expected)
        {
            if (libraryHandle == IntPtr.Zero || image.Length < rva + length)
                throw new InvalidOperationException("Ranger combat audio: invalid native image.");
            byte[] original = image.Slice(rva, length).ToArray();
            string hash;
            using (var sha = SHA256.Create()) hash = BitConverter.ToString(sha.ComputeHash(original)).Replace("-", "").ToLowerInvariant();
            if (hash != expected) throw new InvalidOperationException("Ranger combat audio native fingerprint differs at " + rva.ToString("X") + ": " + hash);
            byte[] live = new byte[16];
            Marshal.Copy(IntPtr.Add(libraryHandle, rva), live, 0, live.Length);
            for (int i = 0; i < live.Length; i++)
                if (live[i] != original[i]) throw new InvalidOperationException("Ranger combat audio native entry already changed at " + rva.ToString("X"));
        }

        public void Dispose()
        {
            if (disposed) return;
            disposed = true;
            if (initialized) recruitment.ArcherStateExecuting -= OnArcherState;
            swordsmanHook?.Dispose();
            previous.Clear();
            recoveryClangs.Clear();
            EffectQueued = null; StateObserved = null; NativeEffectQueued = null;
        }

        private struct RecoveryClang
        {
            public uint Global, TargetGlobal;
            public int StartClock;
            public bool Emitted;
        }
        private struct QueueSnapshot { public IntPtr Buffer; public int Count; }
        private struct Phase : IEquatable<Phase>
        {
            public uint Global, Counter;
            public int State, Variant;
            public bool Equals(Phase other) => Global == other.Global && Counter == other.Counter && State == other.State && Variant == other.Variant;
        }
    }

    public struct CombatAudioStep
    {
        public int UnitId, UnitType, State, Variant, TargetId, TargetType, TileX, TileY;
        public uint Global, Counter, TargetGlobal;
        public bool Advanced;
        public int AnimationStartClock, AnimationElapsed, AnimationDelay;
    }
    public struct CombatAudioEvidence
    {
        public CombatAudioStep Step;
        public int SoundId, QueueIndex, TileX, TileY;
        public bool Custom, RecoveryTiming;
    }
}
