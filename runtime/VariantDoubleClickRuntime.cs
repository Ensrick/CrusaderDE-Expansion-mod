using System;
using System.Collections.Generic;
using System.Reflection;
using BepInEx.Logging;
using MonoMod.RuntimeDetour;
using SHCDESE.API;
using SHCDESE.Interop;

namespace RangerPrototype
{
    /// <summary>
    /// HUD-01, double-click half. Double-clicking a Ranger selected every Archer on screen too, and
    /// double-clicking an Archer selected the Rangers.
    ///
    /// How native decides, traced in the installed CrusaderDE.dll: every left mouse-down, managed
    /// <c>EditorDirector</c> builds the full list of on-screen unit IDs and passes it to
    /// <c>EngineInterface.TroopSelection</c>. Native <c>DLL_TroopSelection</c> (RVA 0x879A0) flags
    /// each listed unit as on-screen, and when the same unit is clicked twice inside 500 ms,
    /// <c>FUN_180197df0</c> (RVA 0x197DF0, one caller) selects every on-screen unit with the clicked
    /// unit's <b>chimp type</b> and owner. A Ranger's chimp type is the Archer's, so native cannot tell
    /// them apart.
    ///
    /// The fix needs no native detour: that on-screen flag has exactly one reader, so handing the
    /// original a copy of the list with the <i>other</i> variant's same-carrier units removed changes
    /// what double-click selects and nothing else. The pick mirrors native's own (native mode 5 in
    /// FUN_180182810): the first unit under the cursor that is alive and owned by the local player.
    /// If that unit is not on a carrier any mod unit rides, the list is passed through untouched.
    /// A copy, never the game's own array: the caller hands over its <c>onScreenChimpsList</c> field.
    /// </summary>
    public sealed unsafe class VariantDoubleClickRuntime : IDisposable
    {
        private delegate void TroopSelectionDelegate(int mouseState, bool rightDown, bool rightUp,
            int[] selectedChimps, bool selectionOn, bool selectionEstablished, int[] underCursorChimps,
            int mousePosX, int mousePosY, bool overTopHalf, int[] onScreenChimps);

        private readonly ManualLogSource log;
        private readonly Func<bool> canMutate;
        private readonly object engineLock;
        private readonly TroopSelectionDelegate callback;
        private Hook hook;
        private TroopSelectionDelegate original;
        private bool disposed, warned, loggedFirst;

        public long FilteredClicks { get; private set; }

        public VariantDoubleClickRuntime(ManualLogSource log, Func<bool> canMutate)
        {
            this.log = log ?? throw new ArgumentNullException(nameof(log));
            this.canMutate = canMutate ?? throw new ArgumentNullException(nameof(canMutate));
            engineLock = typeof(global::EngineInterface).GetField("threadLock", BindingFlags.Static | BindingFlags.NonPublic)?.GetValue(null)
                ?? throw new MissingFieldException("EngineInterface.threadLock");
            MethodInfo method = typeof(global::EngineInterface).GetMethod("TroopSelection", BindingFlags.Public | BindingFlags.Static,
                null, new[] { typeof(int), typeof(bool), typeof(bool), typeof(int[]), typeof(bool), typeof(bool), typeof(int[]),
                              typeof(int), typeof(int), typeof(bool), typeof(int[]) }, null)
                ?? throw new MissingMethodException("EngineInterface.TroopSelection");
            callback = Detour;
            hook = new Hook(method, callback);
            original = hook.GenerateTrampoline<TroopSelectionDelegate>();
            log.LogInfo("Unit variants: double-click select-all now keeps each variant to its own kind.");
        }

        private void Detour(int mouseState, bool rightDown, bool rightUp, int[] selectedChimps, bool selectionOn,
            bool selectionEstablished, int[] underCursorChimps, int mousePosX, int mousePosY, bool overTopHalf, int[] onScreenChimps)
        {
            int[] onScreen = onScreenChimps;
            try
            {
                if (!disposed && mouseState == 1 && onScreenChimps != null && onScreenChimps.Length > 0 &&
                    underCursorChimps != null && underCursorChimps.Length > 0 && UnitVariants.All.Count > 0 &&
                    canMutate() && !GameNetworkAPI.IsMultiplayerGame())
                    onScreen = Filter(underCursorChimps, onScreenChimps);
            }
            catch (Exception error)
            {
                onScreen = onScreenChimps;
                if (!warned) { warned = true; log.LogWarning("Double-click variant filter skipped: " + error.Message); }
            }
            original(mouseState, rightDown, rightUp, selectedChimps, selectionOn, selectionEstablished,
                underCursorChimps, mousePosX, mousePosY, overTopHalf, onScreen);
        }

        private int[] Filter(int[] underCursor, int[] onScreen)
        {
            lock (engineLock)
            {
                var units = GameUnitManagerAPI.Instance;
                int localPlayer = GamePlayerManagerAPI.Instance.GetLocalPlayerId();
                // Mirror native's pick: first under-cursor unit that is alive and ours.
                GameUnit* clicked = null;
                int clickedId = 0;
                foreach (int id in underCursor)
                {
                    if (id <= 0 || !units.TryGetUnitById(id, out GameUnit* unit) || unit == null) continue;
                    if (unit->r_GlobalId == 0 || unit->r_AliveState == 0 || unit->r_ControllableForPlayerId != localPlayer) continue;
                    clicked = unit; clickedId = id;
                    break;
                }
                if (clicked == null || !UnitVariants.IsCarrier(clicked->r_UnitChimp)) return onScreen;
                eChimps carrier = clicked->r_UnitChimp;
                UnitVariant kind = UnitVariants.Classify(clickedId);

                var kept = new List<int>(onScreen.Length);
                int dropped = 0;
                foreach (int id in onScreen)
                {
                    // Anything not on this carrier is left for native to judge by type, as before.
                    if (id > 0 && units.TryGetUnitById(id, out GameUnit* unit) && unit != null &&
                        unit->r_GlobalId != 0 && unit->r_UnitChimp == carrier &&
                        !ReferenceEquals(UnitVariants.Classify(id), kind))
                    {
                        dropped++;
                        continue;
                    }
                    kept.Add(id);
                }
                if (dropped == 0) return onScreen;
                FilteredClicks++;
                if (!loggedFirst)
                {
                    loggedFirst = true;
                    log.LogInfo($"VARIANT_DOUBLECLICK clicked={(kind == null ? "native " + carrier : kind.Key)}: " +
                                $"removed {dropped} other-variant {carrier} unit(s) from the on-screen list.");
                }
                return kept.ToArray();
            }
        }

        public void Dispose()
        {
            if (disposed) return;
            disposed = true;
            hook?.Dispose();
        }
    }
}
