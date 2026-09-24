using BepInEx.Logging;
using PolyHook2.Managed;
using R3;
using SHCDESE.API;
using SHCDESE.EventAPI;
using SHCDESE.EventAPI.Units;
using SHCDESE.Interop;
using SHCDESE.Interop.Enums;
using System;
using System.Collections.Generic;
using System.Reflection;
using System.Runtime.InteropServices;
using System.Security.Cryptography;
using System.Text;
using System.Threading;

namespace RangerPrototype
{
    /// <summary>
    /// Marks this thread's native purchase calls as the mod's own (player Barracks card, headless
    /// fixtures), so the AI conversion detour on the same entry point passes them straight through.
    /// </summary>
    internal static class NativePurchaseGuard
    {
        [ThreadStatic] private static int depth;
        internal static bool Suppressed => depth > 0;
        internal static T Run<T>(Func<T> action)
        {
            depth++;
            try { return action(); }
            finally { depth--; }
        }
    }

    /// <summary>One convertible carrier: the native type an AI lord buys and the variant it may become.</summary>
    internal sealed class AiVariantCarrier
    {
        internal AiVariantCarrier(string key, eChimps carrier, Func<int> gold, Func<UnitGoodCosts> goods,
            Func<bool> available, Action<int, int, int> tag)
        {
            Key = key ?? throw new ArgumentNullException(nameof(key));
            Carrier = carrier;
            Gold = gold ?? throw new ArgumentNullException(nameof(gold));
            Goods = goods ?? throw new ArgumentNullException(nameof(goods));
            Available = available ?? (() => true);
            Tag = tag ?? throw new ArgumentNullException(nameof(tag));
        }

        /// <summary>Variant key, e.g. shc2:ranger.</summary>
        internal string Key { get; }
        /// <summary>Native type the AI asked for (Archer, Knight).</summary>
        internal eChimps Carrier { get; }
        /// <summary>The variant's live gold price and goods table (what the player's card charges).</summary>
        internal Func<int> Gold { get; }
        internal Func<UnitGoodCosts> Goods { get; }
        /// <summary>False disables conversions for this variant (e.g. Ranger settings Enabled=false).</summary>
        internal Func<bool> Available { get; }
        /// <summary>(unitId, unitGlobalId, ownerPlayerId): store the exact identity; the variant's existing systems take it from there.</summary>
        internal Action<int, int, int> Tag { get; }
    }

    /// <summary>Exact receipt of one converted AI purchase, in the Ranger/Hobilar receipt style.</summary>
    internal sealed class AiConversionReceipt
    {
        internal int PlayerId, UnitId, UnitGlobalId, GoldBefore, GoldAfter, ExpectedGold;
        internal long Position;
        internal string Lord, VariantKey;
        internal readonly Dictionary<eGoods, int> ExpectedGoods = new Dictionary<eGoods, int>();
        internal readonly Dictionary<eGoods, int> GoodsBefore = new Dictionary<eGoods, int>();
        internal readonly Dictionary<eGoods, int> GoodsAfter = new Dictionary<eGoods, int>();

        internal bool PaidExactly
        {
            get
            {
                if (GoldBefore - GoldAfter != ExpectedGold) return false;
                foreach (KeyValuePair<eGoods, int> item in ExpectedGoods)
                    if (!GoodsBefore.TryGetValue(item.Key, out int before) || !GoodsAfter.TryGetValue(item.Key, out int after) ||
                        before - after != item.Value) return false;
                return true;
            }
        }

        internal string GoodsText()
        {
            var text = new StringBuilder();
            foreach (KeyValuePair<eGoods, int> item in ExpectedGoods)
                text.Append(text.Length == 0 ? "" : ",").Append(item.Key).Append(':').Append(item.Value);
            return text.Length == 0 ? "none" : text.ToString();
        }
    }

    /// <summary>
    /// AI-05/AI-06/AI-09 (AI_LORDS.md section 3.4, design A): purchase-level conversion. One detour on
    /// the European Barracks purchase `c_game_player_buy_eu_mercenary` (RVA 0x190CA0, 0x3AA bytes,
    /// fingerprint 8f397249..., the function both player adapters already call). Every AI recruiter
    /// ends in it: bodyguard 0x40230, economy guard 0x40430 and the main defend/raid/siege recruiter
    /// 0x40740 (decomp lines 37050, 37113, 37448; queryOnly is 0 on each). When an allowed AI player
    /// buys a registered carrier and its lord's share says so, the same native call runs under the
    /// variant's price tables (as `NativeRangerRecruitment.WithRangerCosts` does for the card), the
    /// unit is captured from SE's transition event inside that call and tagged by exact global ID.
    /// The AI then assigns role and tribe itself (0x291F0 walls, 0x29430 patrol, 0x292F0 raid,
    /// 0x294B0 siege; decomp 37470-37486), so placement and attacks are native. A refusal under the
    /// variant price retries once at the native price (the lord keeps its Archer/Knight), or, with
    /// ReportMissingGoods, is handed back so the AI's own market order for that good fires
    /// (decomp 37451-37466: reason 2 + missing good -> buy_weapons order).
    /// Not attributed: which of the three AI callers bought (no return address in a managed detour),
    /// so a share applies to defenders, raiders, siege troops, bodyguards and economy guards alike.
    /// </summary>
    internal sealed unsafe class AiCarrierConversionRuntime : IDisposable
    {
        // Audited installed CrusaderDE.dll SHA256 FBCB93195FC7EFCA9BDAC5204852EFDD76F9818F59A6711750D77C9CEF2831E2.
        private const int PurchaseRva = 0x190CA0;
        private const int PurchaseLength = 0x3AA;
        private const int PrologueLength = 21;
        private const string PurchaseSha256 = "8f397249e08a12338327322581cc17f0b9fe6507a426d2b2a29079a102471c6b";

        [UnmanagedFunctionPointer(CallingConvention.Cdecl)]
        private delegate int PurchaseDelegate(IntPtr unitManager, int troopType, int unusedBuildingId, int playerId, int queryOnly);

        private sealed class Outcome
        {
            internal bool NativeCalled;
            internal int Result;
        }

        private sealed class Scope
        {
            internal readonly int PlayerId, ThreadId;
            internal readonly eChimps Carrier;
            internal int Count, UnitId;
            internal uint GlobalId;
            internal Scope(int playerId, int threadId, eChimps carrier) { PlayerId = playerId; ThreadId = threadId; Carrier = carrier; }
        }

        private readonly ManualLogSource log;
        private readonly AiVariantPolicy policy;
        private readonly Func<bool> canMutate;
        private readonly Func<int, string, bool> isTagged;
        private readonly bool verbose;
        private readonly object engineLock;
        private readonly List<AiVariantCarrier> carriers = new List<AiVariantCarrier>();
        private readonly Dictionary<string, long> positions = new Dictionary<string, long>(StringComparer.Ordinal);
        private readonly HashSet<string> loggedOnce = new HashSet<string>(StringComparer.Ordinal);
        private X64ManagedFunctionDetour<PurchaseDelegate> detour;
        private PurchaseDelegate callback;
        private IDisposable transitionSubscription;
        private Scope activeScope;
        private bool initialized, disposed;

        /// <summary>True once the detour is installed; false = AI lords recruit natively.</summary>
        internal bool Active { get; private set; }
        internal string Diagnostic { get; private set; } = "not initialized";
        internal int ObservedCount { get; private set; }
        internal int ConvertedCount { get; private set; }
        internal int RefusedCount { get; private set; }
        internal int ShortageCount { get; private set; }
        internal int MismatchCount { get; private set; }

        /// <summary>One exact, tagged conversion (simulation thread, under the engine lock).</summary>
        internal event Action<AiConversionReceipt> ConvertedUnit;
        /// <summary>(playerId, lord, variantKey, outcome, nativeResult) for every AI carrier purchase the policy looked at.</summary>
        internal event Action<int, string, string, string, int> PurchaseObserved;

        internal AiCarrierConversionRuntime(ManualLogSource log, AiVariantPolicy policy, Func<bool> canMutate,
            Func<int, string, bool> isTagged, bool verbose)
        {
            this.log = log ?? throw new ArgumentNullException(nameof(log));
            this.policy = policy ?? throw new ArgumentNullException(nameof(policy));
            this.canMutate = canMutate ?? throw new ArgumentNullException(nameof(canMutate));
            this.isTagged = isTagged ?? throw new ArgumentNullException(nameof(isTagged));
            this.verbose = verbose;
            engineLock = typeof(global::EngineInterface).GetField("threadLock", BindingFlags.Static | BindingFlags.NonPublic)?.GetValue(null)
                ?? throw new MissingFieldException("EngineInterface.threadLock");
        }

        internal void AddCarrier(AiVariantCarrier carrier)
        {
            if (carrier == null) throw new ArgumentNullException(nameof(carrier));
            if (initialized) throw new InvalidOperationException("Carriers must be registered before Initialize.");
            foreach (AiVariantCarrier existing in carriers)
                if (existing.Carrier == carrier.Carrier || string.Equals(existing.Key, carrier.Key, StringComparison.OrdinalIgnoreCase))
                    throw new InvalidOperationException("AI carrier already registered: " + carrier.Key);
            carriers.Add(carrier);
        }

        /// <summary>
        /// Call AFTER both player recruitment adapters have initialized: they refuse a pre-hooked
        /// entry, and afterwards their (guarded, local-player) calls pass through this detour.
        /// </summary>
        internal void Initialize(IntPtr libraryHandle, ReadOnlySpan<byte> originalMappedImage)
        {
            if (disposed) throw new ObjectDisposedException(nameof(AiCarrierConversionRuntime));
            if (initialized) return;
            initialized = true;
            if (!policy.Enabled)
            {
                Diagnostic = "[AI] Enabled=false";
                log.LogInfo("AI_VARIANTS disabled: [AI] Enabled=false; no purchase hook installed, AI lords recruit natively.");
                return;
            }
            if (carriers.Count == 0)
            {
                Diagnostic = "no carriers";
                log.LogWarning("AI_VARIANTS disabled: no convertible carrier registered.");
                return;
            }
            if (libraryHandle == IntPtr.Zero || originalMappedImage.Length < PurchaseRva + PurchaseLength)
                throw new InvalidOperationException("AI variant conversion: invalid module image.");
            byte[] function = originalMappedImage.Slice(PurchaseRva, PurchaseLength).ToArray();
            string hash;
            using (SHA256 sha = SHA256.Create())
                hash = BitConverter.ToString(sha.ComputeHash(function)).Replace("-", "").ToLowerInvariant();
            if (!string.Equals(hash, PurchaseSha256, StringComparison.Ordinal))
                throw new InvalidOperationException("AI variant conversion unavailable for this game binary; purchase fingerprint differs: " + hash);
            // Fail closed if another mod (Serpens66 KnightArmorAIBuyFix targets this entry) already hooked it.
            byte[] live = new byte[PrologueLength];
            Marshal.Copy(IntPtr.Add(libraryHandle, PurchaseRva), live, 0, live.Length);
            for (int i = 0; i < live.Length; i++)
                if (live[i] != function[i])
                    throw new InvalidOperationException("AI variant conversion: the purchase entry point is already hooked by another mod; not installing on top of it.");
            // PolyHook2.NET does not retain the callback delegate; keep it rooted.
            callback = OnPurchase;
            detour = InstallDetour(libraryHandle, PurchaseRva, callback, "AI carrier purchase");
            transitionSubscription = UnitR3EventHooks.OnUnitTransition.Observable.Subscribe(OnTransition);
            Active = true;
            var text = new StringBuilder();
            foreach (AiVariantCarrier carrier in carriers)
            {
                text.Append(text.Length == 0 ? "" : ", ").Append(carrier.Key).Append('<').Append(carrier.Carrier).Append('>');
                if (!policy.HasAnyShare(carrier.Key))
                    log.LogWarning("AI_VARIANTS: no lord has a " + carrier.Key + " share; set [AI] " +
                        (carrier.Key == VariantIdentities.HobilarKey ? "HobilarShares" : "RangerShares") + " or its default.");
            }
            Diagnostic = "active; carriers " + text;
            log.LogInfo("AI_VARIANTS active: detour on RVA 0x" + PurchaseRva.ToString("X") + " (c_game_player_buy_eu_mercenary, 0x" +
                PurchaseLength.ToString("X") + " bytes, sha " + PurchaseSha256.Substring(0, 8) + "); carriers " + text +
                "; policy " + policy.Describe() + ".");
        }

        private AiVariantCarrier FindCarrier(int troopType)
        {
            foreach (AiVariantCarrier carrier in carriers)
                if ((int)carrier.Carrier == troopType) return carrier;
            return null;
        }

        private int OnPurchase(IntPtr unitManager, int troopType, int unusedBuildingId, int playerId, int queryOnly)
        {
            X64ManagedFunctionDetour<PurchaseDelegate> hook = detour;
            if (hook == null) return 0;
            PurchaseDelegate original = hook.Trampoline;
            // queryOnly=1 is the stock UI availability query; the mod's own purchases are guarded.
            if (disposed || !Active || queryOnly != 0 || NativePurchaseGuard.Suppressed)
                return original(unitManager, troopType, unusedBuildingId, playerId, queryOnly);
            AiVariantCarrier carrier = FindCarrier(troopType);
            if (carrier == null) return original(unitManager, troopType, unusedBuildingId, playerId, queryOnly);
            lock (engineLock)
            {
                var outcome = new Outcome();
                try { Decide(unitManager, troopType, unusedBuildingId, playerId, carrier, original, outcome); }
                catch (Exception error)
                {
                    log.LogError("AI_VARIANTS decision failed for player " + playerId + "; " +
                        (outcome.NativeCalled ? "returning the native result already obtained" : "the native purchase runs unchanged") + ": " + error);
                }
                // Never call the purchase twice: whatever Decide already bought is the AI's result.
                if (outcome.NativeCalled) return outcome.Result;
                return original(unitManager, troopType, unusedBuildingId, playerId, queryOnly);
            }
        }

        private void Decide(IntPtr manager, int troopType, int building, int playerId, AiVariantCarrier carrier,
            PurchaseDelegate original, Outcome outcome)
        {
            if (!policy.Enabled || !canMutate() || GameNetworkAPI.IsMultiplayerGame()) return;
            var players = GamePlayerManagerAPI.Instance;
            if (playerId < 1 || playerId > 8 || playerId == players.GetLocalPlayerId() || !players.IsAIPlayer(playerId)) return;
            if (!carrier.Available()) return;
            string lordName = ResolveLordName(playerId, players.GetAILord(playerId));
            if (lordName == null) return;
            double share = policy.ShareFor(carrier.Key, lordName);
            if (share <= AiVariantPolicy.Epsilon)
            {
                if (loggedOnce.Add("noshare:" + playerId + ":" + carrier.Key) && verbose)
                    log.LogInfo("AI_VARIANT_NATIVE player=" + playerId + " lord=" + lordName + " variant=" + carrier.Key + ": share 0, never converted.");
                return;
            }
            string counterKey = playerId + ":" + carrier.Key;
            positions.TryGetValue(counterKey, out long position);
            ObservedCount++;
            if (!policy.WantsVariant(carrier.Key, lordName, position))
            {
                Native(manager, troopType, building, playerId, carrier, lordName, original, outcome, counterKey, position, "native (cycle position " + position + ")");
                return;
            }
            int cap = policy.MaxAliveFor(carrier.Key);
            if (cap > 0)
            {
                int alive = CountAlive(playerId, carrier);
                if (alive >= cap)
                {
                    Native(manager, troopType, building, playerId, carrier, lordName, original, outcome, counterKey, position,
                        "native (MaxAlive " + cap + " reached, alive " + alive + ")");
                    return;
                }
            }

            var units = GameUnitManagerAPI.Instance;
            eChimps type = carrier.Carrier;
            UnitGoodCosts goods = carrier.Goods();
            var receipt = new AiConversionReceipt
            {
                PlayerId = playerId, Lord = lordName, VariantKey = carrier.Key, Position = position,
                ExpectedGold = carrier.Gold(), GoldBefore = players.GetPlayerGold(playerId)
            };
            foreach (eGoods32 good in new[] { goods.cost1, goods.cost2, goods.cost3, goods.cost4 })
            {
                if ((int)good <= 0) continue;
                eGoods key = (eGoods)good;
                receipt.ExpectedGoods.TryGetValue(key, out int count);
                receipt.ExpectedGoods[key] = count + 1;
                receipt.GoodsBefore[key] = players.GetGoodAmount(playerId, key);
            }
            var scope = new Scope(playerId, Thread.CurrentThread.ManagedThreadId, type);
            int unitId;
            activeScope = scope;
            outcome.NativeCalled = true;
            try
            {
                // The carrier's live price tables hold the variant's prices for exactly this one
                // native call and are restored even if the call throws (same swap as the player
                // card's WithRangerCosts / WithKnightCosts; inlined so the Release scope, which
                // compiles out HobilarRecruitmentContract, builds too).
                int ordinaryGold = units.GetUnitGoldCost(type);
                UnitGoodCosts ordinaryGoods = units.GetUnitGoodCosts(type);
                try
                {
                    units.SetUnitGoldCost(type, receipt.ExpectedGold);
                    units.SetUnitGoodCosts(type, goods);
                    unitId = original(manager, troopType, building, playerId, 0);
                }
                finally
                {
                    try { units.SetUnitGoodCosts(type, ordinaryGoods); }
                    finally { units.SetUnitGoldCost(type, ordinaryGold); }
                }
            }
            finally { activeScope = null; }
            outcome.Result = unitId;
            if (unitId > 0)
            {
                receipt.GoldAfter = players.GetPlayerGold(playerId);
                foreach (eGoods key in receipt.ExpectedGoods.Keys)
                    receipt.GoodsAfter[key] = players.GetGoodAmount(playerId, key);
                positions[counterKey] = position + 1;
                if (scope.Count != 1 || scope.UnitId != unitId || scope.GlobalId == 0 || scope.GlobalId > int.MaxValue ||
                    !units.TryGetUnitById(unitId, out GameUnit* unit) || unit == null ||
                    unit->r_GlobalId != scope.GlobalId || unit->r_ControllableForPlayerId != playerId ||
                    unit->r_TransformIntoUnitOfType != type)
                {
                    // Paid at the variant price, but the exact unit could not be proven: never guess,
                    // never delete the AI's recruit. It stays a native unit of the carrier type.
                    MismatchCount++;
                    log.LogError("AI_VARIANT_MISMATCH player=" + playerId + " lord=" + lordName + " variant=" + carrier.Key +
                        " returned=" + unitId + " captured=" + scope.UnitId + "/" + scope.GlobalId + " transitions=" + scope.Count +
                        "; paid recruit remains native.");
                    RaiseObserved(playerId, lordName, carrier.Key, "mismatch", unitId);
                    return;
                }
                receipt.UnitId = unitId;
                receipt.UnitGlobalId = unchecked((int)scope.GlobalId);
                try { carrier.Tag(unitId, receipt.UnitGlobalId, playerId); }
                catch (Exception error)
                {
                    MismatchCount++;
                    log.LogError("AI_VARIANT_MISMATCH identity could not be stored for player " + playerId + " unit " + unitId + "/" +
                        receipt.UnitGlobalId + "; paid recruit remains native: " + error);
                    RaiseObserved(playerId, lordName, carrier.Key, "tag-failed", unitId);
                    return;
                }
                ConvertedCount++;
                log.LogInfo("AI_VARIANT_CONVERTED player=" + playerId + " lord=" + lordName + " variant=" + carrier.Key +
                    " unit=" + unitId + "/" + receipt.UnitGlobalId + " gold=" + (receipt.GoldBefore - receipt.GoldAfter) + "/" + receipt.ExpectedGold +
                    " goods=" + receipt.GoodsText() + " paidExactly=" + receipt.PaidExactly + " position=" + position + ".");
                try { ConvertedUnit?.Invoke(receipt); }
                catch (Exception error) { log.LogWarning("AI conversion observer failed: " + error.Message); }
                RaiseObserved(playerId, lordName, carrier.Key, "converted", unitId);
                return;
            }

            // Refused under the variant price. Reasons (RVA 0x190CA0): 1 gold, 2 a missing good
            // (id in the next field), 3 no free peasant. Nothing was charged.
            var unitManager = (GameUnitManager*)manager;
            int reason = unitManager != null ? unitManager->r_RecruitmentResultFailureReason : -1;
            int missingGood = unitManager != null ? unitManager->r_RecruitmentResultMissingGoodId : -1;
            if (policy.ReportMissingGoods && reason == 2 && missingGood > 0 &&
                NeedsGood(goods, missingGood) && !NeedsGood(units.GetUnitGoodCosts(type), missingGood))
            {
                positions[counterKey] = position + 1;
                ShortageCount++;
                log.LogInfo("AI_VARIANT_SHORTAGE player=" + playerId + " lord=" + lordName + " variant=" + carrier.Key +
                    " missingGood=" + (eGoods)missingGood + " reported to the AI (its buy_weapons order fires); no recruit this batch.");
                RaiseObserved(playerId, lordName, carrier.Key, "shortage-reported", 0);
                outcome.Result = 0;
                return;
            }
            RefusedCount++;
            outcome.Result = original(manager, troopType, building, playerId, 0);
            if (outcome.Result > 0) positions[counterKey] = position + 1;
            log.LogInfo("AI_VARIANT_REFUSED player=" + playerId + " lord=" + lordName + " variant=" + carrier.Key +
                " reason=" + reason + " missingGood=" + missingGood + " (1=gold, 2=good, 3=no free peasant); native " +
                carrier.Carrier + " purchase result=" + outcome.Result + ".");
            RaiseObserved(playerId, lordName, carrier.Key, "refused->native", outcome.Result);
        }

        private void Native(IntPtr manager, int troopType, int building, int playerId, AiVariantCarrier carrier, string lordName,
            PurchaseDelegate original, Outcome outcome, string counterKey, long position, string why)
        {
            outcome.NativeCalled = true;
            outcome.Result = original(manager, troopType, building, playerId, 0);
            if (outcome.Result > 0) positions[counterKey] = position + 1;
            if (verbose)
                log.LogInfo("AI_VARIANT_NATIVE player=" + playerId + " lord=" + lordName + " variant=" + carrier.Key + " " + why +
                    " result=" + outcome.Result + ".");
            RaiseObserved(playerId, lordName, carrier.Key, why, outcome.Result);
        }

        private void RaiseObserved(int playerId, string lord, string key, string outcome, int result)
        {
            try { PurchaseObserved?.Invoke(playerId, lord, key, outcome, result); }
            catch (Exception error) { log.LogWarning("AI purchase observer failed: " + error.Message); }
        }

        private static bool NeedsGood(UnitGoodCosts costs, int good) =>
            (int)costs.cost1 == good || (int)costs.cost2 == good || (int)costs.cost3 == good || (int)costs.cost4 == good;

        /// <summary>
        /// The policy name of this player's lord. SK_X1..SK_X8 (custom .lordjson lords) resolve to
        /// the base personality DLL_SetExtendedLordConfig wrote into their record's extendedLordParent
        /// (+0x450; AI_LORDS.md 1.2), when the policy allows it.
        /// </summary>
        private string ResolveLordName(int playerId, global::Enums.AILords lord)
        {
            int id = (int)lord;
            if (id <= 0) return null;
            string name = Enum.GetName(typeof(global::Enums.AILords), lord);
            if (name == null) return null;
            if (name.StartsWith("SK_X", StringComparison.Ordinal))
            {
                if (!policy.CustomLordsFollowParent) return null;
                string parentName = null;
                try
                {
                    Span<InternalAIC> table = GameAIManagerAPI.Instance.GetAICArray().AsSpan();
                    if (id < table.Length)
                    {
                        int parent = table[id].extendedLordParent;
                        string candidate = Enum.GetName(typeof(global::Enums.AILords), (global::Enums.AILords)parent);
                        if (AiVariantPolicy.IsUsableLordName(candidate, _ => true)) parentName = candidate;
                    }
                }
                catch (Exception error)
                {
                    if (loggedOnce.Add("parent-error:" + playerId))
                        log.LogWarning("AI_VARIANTS: cannot read the AIC table for custom lord " + name + " (player " + playerId + "): " + error.Message);
                }
                if (loggedOnce.Add("parent:" + playerId + ":" + name + ":" + parentName))
                    log.LogInfo("AI_VARIANTS custom lord " + name + " (player " + playerId + ") -> " + (parentName ?? "no usable parent; never converted") + ".");
                return parentName;
            }
            return AiVariantPolicy.IsUsableLordName(name, _ => true) ? name : null;
        }

        private int CountAlive(int playerId, AiVariantCarrier carrier)
        {
            Span<GameUnit> units = GameUnitManagerAPI.Instance.GetUnitsAsSpan();
            int count = 0;
            for (int index = 0; index < units.Length; index++)
            {
                ref GameUnit unit = ref units[index];
                if (unit.r_AliveState != AliveState.IsAlive || unit.r_ControllableForPlayerId != playerId ||
                    unit.r_GlobalId == 0 || unit.r_GlobalId > int.MaxValue) continue;
                if (unit.r_UnitChimp != carrier.Carrier && unit.r_TransformIntoUnitOfType != carrier.Carrier) continue;
                if (isTagged((int)unit.r_GlobalId, carrier.Key)) count++;
            }
            return count;
        }

        private void OnTransition(UnitTransitionEventArgs args)
        {
            Scope scope = activeScope;
            if (scope == null || scope.ThreadId != Thread.CurrentThread.ManagedThreadId ||
                args.Phase != EventHookPhase.Pre || args.Source != UnitTransitionSource.EuropeanBarracks ||
                args.PlayerOwnerId != scope.PlayerId || args.NextUnitType != scope.Carrier || args.UnitId <= 0) return;
            scope.Count++;
            if (!GameUnitManagerAPI.Instance.TryGetUnitById(args.UnitId, out GameUnit* unit) || unit == null) return;
            scope.UnitId = args.UnitId;
            scope.GlobalId = unit->r_GlobalId;
        }

        /// <summary>Map end / new map: cycle positions restart; counters are summarised once.</summary>
        internal void Reset()
        {
            lock (engineLock)
            {
                if (ObservedCount > 0)
                    log.LogInfo("AI_VARIANTS session: observed=" + ObservedCount + " converted=" + ConvertedCount + " refused=" + RefusedCount +
                        " shortages=" + ShortageCount + " mismatches=" + MismatchCount + ".");
                positions.Clear();
                loggedOnce.Clear();
                ObservedCount = ConvertedCount = RefusedCount = ShortageCount = MismatchCount = 0;
            }
        }

        [DllImport("kernel32.dll", SetLastError = true)]
        private static extern bool VirtualProtect(IntPtr address, UIntPtr size, uint newProtect, out uint oldProtect);
        [DllImport("kernel32.dll", SetLastError = true)]
        private static extern int VirtualQuery(IntPtr address, out MemoryBasicInformation buffer, UIntPtr length);

        [StructLayout(LayoutKind.Sequential)]
        private struct MemoryBasicInformation
        {
            public IntPtr BaseAddress, AllocationBase;
            public uint AllocationProtect;
            public IntPtr RegionSize;
            public uint State, Protect, Type;
        }

        private const uint PageExecuteReadWrite = 0x40;

        // Same page re-protect + evidence-on-failure as NativeRangerRecruitment.InstallDetour (GUI-05).
        private X64ManagedFunctionDetour<T> InstallDetour<T>(IntPtr libraryHandle, int rva, T target, string what) where T : Delegate
        {
            IntPtr address = IntPtr.Add(libraryHandle, rva);
            uint previous = 0;
            bool reprotected = VirtualProtect(address, (UIntPtr)32, PageExecuteReadWrite, out previous);
            if (!reprotected)
                log.LogWarning($"{what} hook: could not raise page protection at 0x{address.ToInt64():X} " +
                    $"(win32 {Marshal.GetLastWin32Error()}); attempting the detour anyway.");
            try
            {
                var hook = new X64ManagedFunctionDetour<T>(unchecked((ulong)libraryHandle.ToInt64()) + (ulong)rva, target, true);
                if (!hook.IsHooked() || hook.Trampoline == null)
                    throw new InvalidOperationException($"{what} hook did not activate.");
                return hook;
            }
            catch (Exception)
            {
                string page = "unavailable";
                if (VirtualQuery(address, out MemoryBasicInformation info, (UIntPtr)Marshal.SizeOf(typeof(MemoryBasicInformation))) != 0)
                    page = $"base=0x{info.BaseAddress.ToInt64():X} size=0x{info.RegionSize.ToInt64():X} protect=0x{info.Protect:X} " +
                           $"allocProtect=0x{info.AllocationProtect:X} state=0x{info.State:X}";
                log.LogWarning($"{what} hook failed at 0x{address.ToInt64():X} (rva 0x{rva:X}, offset-in-page 0x{rva & 0xFFF:X}). Page: {page}. " +
                    "Our re-protect " + (reprotected ? $"succeeded (old protect 0x{previous:X})" : "failed") + ".");
                throw;
            }
        }

        public void Dispose()
        {
            if (disposed) return;
            disposed = true;
            Active = false;
            transitionSubscription?.Dispose();
            transitionSubscription = null;
            try { detour?.Dispose(); } catch (Exception error) { log.LogWarning("AI carrier purchase hook release failed: " + error.Message); }
            detour = null;
            callback = null;
            ConvertedUnit = null;
            PurchaseObserved = null;
        }
    }
}
