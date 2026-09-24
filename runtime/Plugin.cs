using System;
using System.Collections.Generic;
using System.IO;
using BepInEx;
using R3;
using SHCDESE.API;
using SHCDESE.API.LowLevel;
using SHCDESE.EventAPI;
using SHCDESE.EventAPI.Units;
using SHCDESE.Interop;

namespace RangerPrototype
{
    [BepInPlugin(Id, PluginInfo.Name, PluginInfo.Version)]
    [BepInDependency(SHCDESE.BepInEx.Bootstrap.Plugin.PLUGIN_GUID)]
#if !RANGER_GUI_QA
    [BepInDependency("CrusaderDETweaker.ModdedUnits", BepInDependency.DependencyFlags.SoftDependency)]
#endif
    public sealed unsafe class Plugin : BaseUnityPlugin
    {
        public const string Id = "RangerPrototype";
        private readonly VariantIdentities identities = new VariantIdentities();
        private readonly VariantTransitionCleanup transitionCleanup = new VariantTransitionCleanup();
        private readonly List<IDisposable> subscriptions = new List<IDisposable>();
        private readonly System.Threading.ThreadLocal<Stack<KeyValuePair<int, int>>> buildingDeletes =
            new System.Threading.ThreadLocal<Stack<KeyValuePair<int, int>>>(() => new Stack<KeyValuePair<int, int>>());
        private readonly System.Threading.ThreadLocal<Dictionary<int, int>> unitDeletes =
            new System.Threading.ThreadLocal<Dictionary<int, int>>(() => new Dictionary<int, int>());
        private PrivateSpriteRuntime sprites;
        private RangerHudAdapter hud;
        private RangerSelectedUnitPortrait selectedPortrait;
#if !RANGER_RELEASE
        private VariantSelectedUnitDetailPortrait hobilarSelectedPortrait;
        private NativeHobilarRecruitment hobilarRecruitment;
        private HobilarStableLinkGuard hobilarStableGuard;
        private Action<int> hobilarStableGuardTick;
#endif
        private NativeRangerRecruitment recruitment;
#if !RANGER_GUI_QA
        private RangerAiAddon aiAddon;
#endif
        private NativeRangerPlacement placement;
        private readonly VariantRallyPoints rallyPoints = new VariantRallyPoints();
        private NativeVariantRally variantRally;
#if !RANGER_RELEASE
        private HeadlessNativeUnitTrace nativeTrace;
        private HeadlessTickPacingProbe pacingProbe;
        private HeadlessBatchModeGuard batchGuard;
        private HobilarSpeedRuntime hobilarSpeed;
        private HobilarCombatRuntime hobilarCombat;
#endif
        private RangerUnitBalanceRuntime balance;
        private RangerStealthRuntime stealth;
        private RangerStealthRuntime.Settings stealthSettings;
        private RangerAudioRuntime voices;
        private RangerCombatAudioRuntime combatAudio;
        private VariantMeleeSoundRuntime variantMeleeSounds;
        private RangerMeleeRecoveryRuntime meleeRecovery;
        private VariantDoubleClickRuntime doubleClick;
        private VariantSelectionBar selectionBar;
        private TeamColourIcons teamIcons;
        // AI-06/AI-08/AI-09: AI lords' own carrier purchases become variants ([AI] cfg, default off).
        private AiVariantPolicy aiPolicy;
        private List<AiRosterEdit> aiRosterEditSpecs;
        private AiCarrierConversionRuntime aiConversion;
        private AiRosterEdits aiRosterEdits;
#if !RANGER_RELEASE
        private bool hobilarSelectionArtConfigured;
        private HeadlessVoiceAudit voiceAudit;
        private HeadlessCombatAudioAudit combatAudit;
        private HeadlessVisualMotionAudit visualAudit;
#endif
        private bool initialized;
        private bool initializing;
        private bool inMap;
        private int unitPlacementDepth;
        private string assetDirectory;
        private RuntimeDriver driver;
#if !RANGER_RELEASE
        private int hobilarPlacementDepth;
        private string hobilarAtlasDirectory;
        private int hobilarGoldCost;
        private int hobilarSpeedPercent;
        private bool headlessSmoke;
        private float startedAt;
        private string smokeResult;
        private bool headlessEditor;
        private bool headlessHobilarEditor;
        private HeadlessEditorTest editorTest;
        private bool headlessRecruitment;
        private bool headlessHobilarRecruitment;
        private bool headlessNativeControl;
        private HeadlessRecruitmentTest recruitmentTest;
        private HeadlessHobilarFreebuildFixture hobilarRecruitmentTest;
        private readonly object hobilarHeadlessResultLock = new object();
        private bool hobilarHeadlessResultReady;
        private bool hobilarHeadlessResultPass;
        private string hobilarHeadlessResultDetails;
        private bool headlessAiConversion;
        private HeadlessAiConversionFixture aiConversionTest;
#else
        // REL-01: the public build compiles out every headless stage and diagnostic; this
        // constant keeps the shared code below unchanged and is never true.
        private const bool headlessSmoke = false;
#endif

        private void Awake()
        {
            UnityEngine.Object.DontDestroyOnLoad(gameObject);
#if !RANGER_RELEASE
            startedAt = UnityEngine.Time.realtimeSinceStartup;
            headlessSmoke = Array.IndexOf(Environment.GetCommandLineArgs(), "-ranger-smoke-test") >= 0;
            if (headlessSmoke && !UnityEngine.Application.isBatchMode)
                throw new InvalidOperationException("Ranger automated tests require Unity batch mode.");
            var args = Environment.GetCommandLineArgs();
            headlessEditor = Array.IndexOf(args, "-ranger-editor-test") >= 0;
            headlessHobilarEditor = Array.IndexOf(args, "-hobilar-editor-test") >= 0;
            headlessRecruitment = Array.IndexOf(args, "-ranger-recruitment-test") >= 0;
            headlessHobilarRecruitment = headlessSmoke && Array.IndexOf(args, "-hobilar-recruitment-test") >= 0;
            headlessNativeControl = headlessSmoke && Array.IndexOf(args, "-ranger-native-control") >= 0;
            headlessAiConversion = headlessSmoke && Array.IndexOf(args, HeadlessAiConversionFixture.Argument) >= 0;
            if (headlessAiConversion && (headlessEditor || headlessHobilarEditor || headlessRecruitment || headlessHobilarRecruitment || headlessNativeControl))
                throw new InvalidOperationException("AI conversion stage must run without another headless fixture.");
            if (headlessHobilarEditor && (!headlessSmoke || !UnityEngine.Application.isBatchMode))
                throw new InvalidOperationException("Hobilar editor audit requires the headless smoke driver in Unity batch mode.");
            if (headlessHobilarEditor && (headlessEditor || headlessRecruitment || headlessHobilarRecruitment || headlessNativeControl))
                throw new InvalidOperationException("Hobilar editor identity audit must run without another headless fixture.");
            if (headlessHobilarRecruitment && (headlessRecruitment || headlessEditor || headlessNativeControl))
                throw new InvalidOperationException("Hobilar horse receipt audit must run without another headless fixture.");
            int resultArg = Array.IndexOf(args, "-ranger-smoke-result");
            smokeResult = resultArg >= 0 && resultArg + 1 < args.Length ? args[resultArg + 1] : null;
#endif
            var runtimeObject = new UnityEngine.GameObject("RangerPrototype.Runtime");
            runtimeObject.hideFlags = UnityEngine.HideFlags.HideAndDontSave;
            UnityEngine.Object.DontDestroyOnLoad(runtimeObject);
            driver = runtimeObject.AddComponent<RuntimeDriver>();
            driver.Tick = Tick;
            UnityEngine.Application.quitting += DisposeRuntime;
            assetDirectory = Path.Combine(Path.GetDirectoryName(Info.Location), "RangerAtlas");
#if !RANGER_RELEASE
            hobilarAtlasDirectory = Path.Combine(Path.GetDirectoryName(Info.Location), "HobilarAtlas");
            // UNIT-05f: new key so an existing cfg holding the old 30-gold "GoldCost" is not reused.
            hobilarGoldCost = Config.Bind("Hobilar", "RecruitGoldCost", HobilarRecruitmentContract.GoldCost,
                "Hobilar gold cost (UNIT-05f default 15); also one spear and one leather armour. No Stable or horse is required or used.").Value;
            // UNIT-05o: exact-ID Hobilar movement as a percentage of an ordinary Knight (lever in HobilarSpeedRuntime).
            var hobilarSpeedEntry = Config.Bind("Hobilar", "SpeedPercentOfKnight", HobilarSpeedRuntime.DefaultPercent,
                "Hobilar movement speed as a percent of an ordinary mounted Knight (BAL-03 default 120 = 20% faster; the Horse " +
                "Archer moves exactly like a Knight). Range 100-133; 133 is the most one update per native step can give on flat " +
                "ground. Ordinary Knights are unchanged.");
            // BAL-03: 112 was the UNIT-05o default; a cfg still holding exactly that is migrated to the new default.
            if (hobilarSpeedEntry.Value == HobilarSpeedRuntime.PreviousDefaultPercent)
            {
                hobilarSpeedEntry.Value = HobilarSpeedRuntime.DefaultPercent;
                Logger.LogInfo($"Hobilar SpeedPercentOfKnight migrated {HobilarSpeedRuntime.PreviousDefaultPercent} -> {HobilarSpeedRuntime.DefaultPercent} (old default).");
            }
            hobilarSpeedPercent = hobilarSpeedEntry.Value;
            // BAL-03: exact-ID Hobilar HP, melee and missile values.
            HobilarCombatSettings.Bind(Config, Logger);
            // UNIT-05m/p: coat + pennant rolled once per exact Hobilar global ID, saved with its identity.
            HobilarAppearanceConfig.Bind(Config, identities, Logger);
#endif
            // STEALTH-01: Assassin-style concealment for exact Rangers (lever in RangerStealthRuntime).
            stealthSettings = RangerStealthRuntime.Settings.Bind(Config, Logger);
            // AI-06/AI-08/AI-09: the [AI] section (AI_LORDS.md design A), every key off by default.
            aiPolicy = AiVariantConfig.Bind(Config, Logger, out aiRosterEditSpecs);
#if !RANGER_RELEASE
            if (headlessAiConversion)
            {
                // The stage proves the mechanism whatever the author's cfg says: Richard and Rat
                // convert every second Archer purchase; no roster edits.
                aiPolicy = new AiVariantPolicy(true, false, true);
                aiPolicy.SetVariant(VariantIdentities.RangerKey, "SK_RICHARD=0.5,SK_RAT=0.5", 0, 0, AiVariantConfig.IsLordName, null);
                aiRosterEditSpecs = new List<AiRosterEdit>();
                Logger.LogInfo("AI_VARIANTS headless override: " + aiPolicy.Describe());
            }
#endif
            // SE 2.8.0 passes a load context instead of (handle, image). Its Memory is the load-time
            // snapshot of CrusaderDE.dll - the same "original mapped image" every hook fingerprint
            // in this plugin is checked against - so nothing downstream changes.
            CrusaderLibrary.Instance.LibraryLoaded += context => Initialize(context.ModuleHandle, context.Memory);
            Logger.LogInfo("Ranger prototype loaded. Separate identities; experimental singleplayer integration.");
        }
        private void Initialize(IntPtr handle, ReadOnlySpan<byte> image)
        {
            if (initialized || initializing) return;
            initializing = true;
#if !RANGER_RELEASE
            nativeTrace = HeadlessNativeUnitTrace.CreateForHeadless(Logger, handle);
            if (headlessNativeControl)
            {
                initialized = true;
                Logger.LogInfo("RANGER_NATIVE_CONTROL: no Ranger native, sprite, identity or HUD hooks installed.");
                return;
            }
#endif
            ModSaveDataAPI.Instance.RegisterModDataHandler(Id,
                context => { var data = identities.Save(); Logger.LogInfo($"Saving Ranger identities: {identities.UnitCount} units, {identities.BuildingCount} buildings"); return data; },
                (data, context) => { identities.Load(data); transitionCleanup.Reset(); Logger.LogInfo($"Loaded Ranger identities: {identities.UnitCount} units, {identities.BuildingCount} buildings"); },
                () => {
                    identities.Clear(); transitionCleanup.Reset(); inMap = false; sprites?.ClearBindings(); hud?.ResetPlacement(); recruitment?.ClearPending(); stealth?.Reset(); placement?.ClearPending(); meleeRecovery?.Reset();
                    aiConversion?.Reset();
#if !RANGER_RELEASE
                    hobilarRecruitment?.ClearPending(); hobilarStableGuard?.Reset(); hobilarSpeed?.Reset(); hobilarCombat?.Reset();
#endif
#if !RANGER_GUI_QA
                    aiAddon?.ResetSession();
#endif
                });
            subscriptions.Add(MapLoaderR3EventHooks.OnStartMap.Observable.Subscribe(args =>
            {
                if (args.Phase != EventHookPhase.Post) return;
                inMap = true;
                Logger.LogInfo("Ranger session ready. Multiplayer enabled=" + GameNetworkAPI.IsMultiplayerGame());
            }));
            subscriptions.Add(MapLoaderR3EventHooks.OnLoadSave.Observable.Subscribe(args =>
            {
                if (args.Phase != EventHookPhase.Post) return;
                inMap = true;
                Logger.LogInfo("Ranger save loaded.");
            }));
            subscriptions.Add(UnitR3EventHooks.OnUnitTransition.Observable.Subscribe(OnTransition));
            subscriptions.Add(UnitR3EventHooks.OnUnitCreate.Observable.Subscribe(args =>
            {
                if (args.Phase != EventHookPhase.Post || args.ReturnValue <= 0 ||
                    args.ReturnValue > int.MaxValue) return;
                bool rangerPlacement = unitPlacementDepth > 0 && args.UnitType == eChimps.CHIMP_TYPE_ARCHER;
#if RANGER_RELEASE
                if (!rangerPlacement) return;
#else
                bool hobilarPlacement = hobilarPlacementDepth > 0 && args.UnitType == eChimps.CHIMP_TYPE_KNIGHT;
                if (!rangerPlacement && !hobilarPlacement) return;
#endif
                int id = (int)args.ReturnValue;
                int global = GameUnitManagerAPI.Instance.GetGlobalId(id);
                if (global <= 0) return;
#if !RANGER_RELEASE
                if (hobilarPlacement)
                {
                    if (!GameUnitManagerAPI.Instance.TryGetUnitById(id, out GameUnit* unit) ||
                        unit == null || unit->r_GlobalId != global ||
                        unit->r_UnitChimp != eChimps.CHIMP_TYPE_KNIGHT) return;
                    identities.AddUnit(global, VariantIdentities.HobilarKey, 0, unit->r_ControllableForPlayerId);
                    hobilarStableGuard?.Add(id, global);
                    Logger.LogInfo($"Hobilar editor unit placed id={id} global={global} world={args.WorldTileX},{args.WorldTileY}");
                }
                else
#endif
                {
                    identities.AddUnit(global);
                    Logger.LogInfo($"Ranger editor unit placed id={id} global={global} world={args.WorldTileX},{args.WorldTileY}");
                }
            }));
            subscriptions.Add(UnitR3EventHooks.OnUnitDelete.Observable.Subscribe(args =>
            {
                int id = (int)args.UnitId;
                var pending = unitDeletes.Value;
                if (args.Phase == EventHookPhase.Pre)
                    pending[id] = GameUnitManagerAPI.Instance.GetGlobalId(id);
                else if (pending.TryGetValue(id, out int global))
                {
                    pending.Remove(id);
                    // SE permits other mods to cancel deletion, in which case no Post is raised.
                    if (global > 0 && (!GameUnitManagerAPI.Instance.TryGetUnitById(id, out GameUnit* unit) ||
                        unit->r_GlobalId != global || unit->r_AliveState == 0)) identities.RemoveUnit(global);
                }
            }));
            subscriptions.Add(BuildingR3EventHooks.OnBuildingDelete.Observable.Subscribe(args =>
            {
                var stack = buildingDeletes.Value;
                if (args.Phase == EventHookPhase.Pre)
                {
                    int global = GameBuildingManagerAPI.Instance.TryGetBuildingById(args.BuildingId, out GameBuilding* building)
                        ? (int)building->r_GlobalId : 0;
                    stack.Push(new KeyValuePair<int, int>(args.BuildingId, global));
                }
                else if (stack.Count > 0)
                {
                    var deleted = stack.Pop();
                    // Keep the tag throughout native deletion, including registry reconstruction.
                    if (deleted.Key == args.BuildingId && deleted.Value > 0 &&
                        (!GameBuildingManagerAPI.Instance.TryGetBuildingById(deleted.Key, out GameBuilding* building) ||
                         building->r_GlobalId != deleted.Value || building->r_BuildingType == eStructs.STRUCT_NULL))
                        identities.RemoveBuilding(deleted.Value);
                }
            }));
#if RANGER_RELEASE
            sprites = new PrivateSpriteRuntime(Logger, IsRanger);
#else
            sprites = new PrivateSpriteRuntime(Logger, IsRanger, IsHobilar);
            sprites.HobilarAppearance = identities.TryGetHobilarAppearance;
#endif
            // BAL-01. Movement on the game's own 0-6 scale, lower is faster. Tunable without a rebuild.
            RangerModdedUnitSettings.OverrideSpeed(Config.Bind("Balance", "Speed", 2,
                "Ranger movement on the game's own speed scale, 0-6, LOWER IS FASTER. The fastest real " +
                "ground units (Archer, Spearman, Maceman, Knight) are 1; Crossbowman and Pikeman are 2; " +
                "Swordsman is 4. Default 2 = one below the fastest.").Value);
            // BAL-02. Exact-ID Ranger projectile/incoming balance, tunable without a rebuild. Defaults are
            // the author's 2026-09-23 decisions; see RANGER_STATS.md for the per-defender numbers.
            RangerModdedUnitSettings.OverrideProjectileBalance(
                Config.Bind("Balance", "ArrowDamageMultiplier", 1.5,
                    "Ranger arrow damage as a multiple of what an ordinary Archer's arrow does to the same defender " +
                    "(after every native and Tweaker modifier). Range 0.001-100.").Value,
                Config.Bind("Balance", "ArrowHeavyArmourMultiplier", 2.0,
                    "Ranger arrow multiple against the HeavyArmourTypes list instead of ArrowDamageMultiplier. Range 0.001-100.").Value,
                Config.Bind("Balance", "HeavyArmourTypes", "CHIMP_TYPE_SWORDSMAN, CHIMP_TYPE_KNIGHT, CHIMP_TYPE_ARAB_SWORDSMAN",
                    "Native unit types that take ArrowHeavyArmourMultiplier. Comma-separated CHIMP_TYPE_ names. Native has no " +
                    "heavy-armour class; candidates with similarly low vanilla arrow damage: CHIMP_TYPE_BEDOUIN_HEAVY_CAMEL, CHIMP_TYPE_LORD.").Value,
                MigratedDouble(Config.Bind("Balance", "IncomingMissileMultiplier", 1.0,
                    "Projectile damage a Ranger takes, as a multiple of what an Archer would take from the same hit. " +
                    "1.0 = Archer (BAL-02 final: 3.1x HP = 3.1x Archer durability against ranged). Range 0.001-100."), 0.70),
                MigratedDouble(Config.Bind("Balance", "IncomingMeleeMultiplier", 1.55,
                    "Default melee damage a Ranger takes, as a multiple of what an Archer would take from the same attacker. " +
                    "1.55 with 3.1x HP = 2.0x the Archer's melee durability (BAL-02 final). Range 0.001-100."), 0.35),
                Logger);
            // BAL-02 final: the Ranger must narrowly lose 1v1 melee to a Maceman and a Pikeman.
            RangerModdedUnitSettings.OverrideMeleeScales(
                Config.Bind("Balance", "MeleeDamageVsMaceman", 0.51,
                    "Ranger melee against a Maceman as a multiple of the Swordsman row (100 -> 51), so the Maceman narrowly wins 1v1. Range 0.001-100.").Value,
                Config.Bind("Balance", "MeleeDamageVsPikeman", 0.45,
                    "Ranger melee against a Pikeman as a multiple of the Swordsman row (100 -> 45), so the Pikeman narrowly wins 1v1. Range 0.001-100.").Value,
                Logger);
            RangerModdedUnitSettings.OverrideArabianSwordsmanScale(Config.Bind("Balance", "MeleeDamageVsArabianSwordsman", 0.5,
                "Ranger melee against an Arabian Swordsman as a multiple of the Swordsman row (100 -> 50), so the Arabian " +
                "Swordsman wins 1v1 fairly easily (about 2x). Range 0.001-100.").Value, Logger);
            RangerModdedUnitSettings.OverrideAssassinScale(Config.Bind("Balance", "MeleeDamageVsAssassin", 0.46,
                "Ranger melee against an Assassin as a multiple of the Swordsman row (100 -> 46), so the Assassin wins 1v1 " +
                "but not easily (about 1.3). Range 0.001-100.").Value, Logger);
#if !RANGER_RELEASE
            // BAL-03: a Hobilar is a Knight carrier in leather; keep it out of the Ranger's heavy-armour arrow bonus.
            RangerModdedUnitSettings.HeavyArmourExcludesHobilar = Config.Bind("Balance", "HeavyArmourExcludesHobilar", true,
                "Hobilars are Knight carriers but wear leather. true = Ranger arrows use ArrowDamageMultiplier against them, " +
                "not ArrowHeavyArmourMultiplier.").Value;
#endif
            // ART-11. The one visual constant worth tuning in game: donor strides per native gait
            // cycle. 2.0 was the old fixed cadence; the author found the feet too fast. Lives in
            // BepInEx/config/RangerPrototype.cfg, read at startup.
            double rangerGaitStrides = Config.Bind("Visual", "GaitStridesPerNativeCycle", 1.5,
                "Donor walk strides shown per native 16-step gait cycle. 2.0 = the old cadence; lower slows " +
                "the Ranger's legs without changing how fast he travels. Range 0.25-4.").Value;
            sprites.GaitStridesPerNativeCycle = rangerGaitStrides;
            if (Directory.Exists(assetDirectory))
            {
#if RANGER_RELEASE
                sprites.Initialize(assetDirectory);
#else
                if (Directory.Exists(hobilarAtlasDirectory))
                {
                    try { sprites.Initialize(assetDirectory, hobilarAtlasDirectory); }
                    catch (Exception error)
                    {
                        // An incomplete experimental Knight atlas must not take down the
                        // approved Ranger route. Initialize disposes its own partial state.
                        Logger.LogError("HobilarAtlas rejected; Ranger visuals remain available: " + error);
                        sprites = new PrivateSpriteRuntime(Logger, IsRanger);
                        sprites.GaitStridesPerNativeCycle = rangerGaitStrides;
                        sprites.Initialize(assetDirectory);
                    }
                }
                else sprites.Initialize(assetDirectory);
                string traceDirectory = headlessSmoke && !string.IsNullOrEmpty(smokeResult)
                    ? Path.GetDirectoryName(smokeResult) : Path.Combine(Path.GetDirectoryName(assetDirectory), "Diagnostics");
                string traceName = headlessSmoke && !string.IsNullOrEmpty(smokeResult)
                    ? Path.GetFileNameWithoutExtension(smokeResult) + "-frames.csv" : "ranger-frames.csv";
                sprites.EnableFrameTrace(Path.Combine(traceDirectory, traceName), headlessSmoke);
#endif
            }
            else Logger.LogWarning("RangerAtlas not rendered yet; identity/recruitment tests use the carrier artwork.");
#if RANGER_RELEASE
            Logger.LogInfo("Ranger public release build: the Ranger only; AI addon, modded-unit configuration bridge, diagnostics and test stages are not compiled in.");
#elif RANGER_GUI_QA
            Logger.LogInfo("RANGER_GUI_QA: ordinary Barracks/editor GUI only; accepted Ranger balance defaults retained; AI addon and modded-unit configuration bridge inactive.");
#else
            RangerModdedUnitSettings.Initialize(Logger);
#endif
            // GUI-10: one tinter for every Ranger portrait, following native's own colour swap.
            try { teamIcons = new TeamColourIcons(Logger); }
            catch (Exception error) { Logger.LogError("Team-coloured icons unavailable; red icons retained: " + error); teamIcons = null; }
            hud = new RangerHudAdapter(Logger, IsRecruitmentBarracks, RunRecruitment, RunPlacement, CanInteract,
                RunUnitPlacement, () => CanEdit() && RangerModdedUnitSettings.Enabled,
                canRecruitRanger: id => recruitment != null && RangerModdedUnitSettings.Enabled && recruitment.CanRecruit(id),
                rangerRecruitmentIconPath: Path.Combine(Path.GetDirectoryName(Info.Location), "Assets", "ranger-recruitment-icon.png")
#if !RANGER_RELEASE
                , hobilarRoute: BuildHobilarUiRoute()
#endif
                );
            // EDITOR-01. The map editor's placement ghost is a pooled cursor sprite, not a unit,
            // so the sprite runtime cannot recognise it by unit identity the way it does every
            // spawned Ranger. These two lines are the whole contract: the runtime asks the HUD
            // whether OUR Ranger placement is armed before it repaints anything, and the HUD tells
            // the runtime to hand the cursor back the instant it disarms. Both are null-safe, so a
            // failure on either side leaves the stock ghost exactly as it is.
            if (sprites != null)
            {
                sprites.EditorGhostArmed = () => hud != null && hud.RangerGhostArmed;
#if !RANGER_RELEASE
                sprites.HobilarEditorGhostArmed = () => hud != null && hud.HobilarGhostArmed;
#endif
                hud.ReleaseEditorGhost = sprites.ReleaseEditorGhost;
                hud.EditorGhostSessionSummary = sprites.TakeEditorGhostSessionSummary;
            }
            hud.TeamIcons = teamIcons;
            hud.PlacementRequested += (mapper, x, y, player) =>
            {
                Logger.LogInfo($"Ranger placement request mapper={mapper} player={player} tile={x},{y}");
                bool accepted = placement != null && (CanEdit()
                    ? placement.PlaceEditor(x, y, player) : placement.RequestPlacement(x, y, player));
                if (!accepted)
                    Logger.LogWarning("Ranger Barracks placement request rejected; no resources were spent.");
            };
            hud.Initialize();
            // The troop-selection button needs sprites that INCLUDE the native stone shield plate
            // (built by scripts/build-ranger-troop-shield.py from the native K-series art, whose
            // single image holds plate plus figure); the ChimpPanel single-unit detail keeps the
            // plateless full-body portrait.
            selectedPortrait = new RangerSelectedUnitPortrait(Logger, IsRanger, () => CanInteract() || CanEdit(),
                Path.Combine(Path.GetDirectoryName(Info.Location), "Assets", "ranger-barracks-fullbody.png"),
                fallbackPortraitPath: Path.Combine(Path.GetDirectoryName(Info.Location), "Assets", "ranger-recruitment-icon.png"),
                shieldNormalPath: Path.Combine(Path.GetDirectoryName(Info.Location), "Assets", "ranger-troop-normal.png"),
                shieldHoverPath: Path.Combine(Path.GetDirectoryName(Info.Location), "Assets", "ranger-troop-hover.png"));
            selectedPortrait.TeamIcons = teamIcons;
#if !RANGER_RELEASE
            string uiAssets = Path.Combine(Path.GetDirectoryName(Info.Location), "Assets");
            string hobilarDetailNeutral = Path.Combine(uiAssets, "hobilar-detail-neutral.png");
            string hobilarDetailMask = Path.Combine(uiAssets, "hobilar-detail-mask.png");
            string hobilarTroopNormalNeutral = Path.Combine(uiAssets, "hobilar-troop-normal-neutral.png");
            string hobilarTroopNormalMask = Path.Combine(uiAssets, "hobilar-troop-normal-mask.png");
            string hobilarTroopHoverNeutral = Path.Combine(uiAssets, "hobilar-troop-hover-neutral.png");
            string hobilarTroopHoverMask = Path.Combine(uiAssets, "hobilar-troop-hover-mask.png");
            if (sprites?.HasHobilarAtlas == true && File.Exists(hobilarDetailNeutral) &&
                File.Exists(hobilarDetailMask))
                try
                {
                    HobilarNoesisTeamPair.Preflight(hobilarDetailNeutral, hobilarDetailMask);
                    hobilarSelectedPortrait = new VariantSelectedUnitDetailPortrait(Logger, IsHobilar,
                        () => CanInteract() || CanEdit(), eChimps.CHIMP_TYPE_KNIGHT,
                        hobilarDetailNeutral, hobilarDetailMask);
                }
                catch (Exception error)
                {
                    Logger.LogWarning("Hobilar detail neutral/mask pair rejected; recruit card remains disabled: " + error.Message);
                }
#endif
            // UNIT_FRAMEWORK.md: the Ranger is the first registered variant. Surfaces built from here
            // on read the registry rather than naming the Ranger or the Archer.
            if (UnitVariants.All.Count == 0)
                UnitVariants.Register(new UnitVariant(RangerModdedUnitSettings.UnitKey, eChimps.CHIMP_TYPE_ARCHER, IsRanger, "Rangers"));
#if !RANGER_RELEASE
            bool hasHobilarVariant = false;
            foreach (UnitVariant variant in UnitVariants.All)
                if (variant.Key == VariantIdentities.HobilarKey) hasHobilarVariant = true;
            if (sprites?.HasHobilarAtlas == true && !hasHobilarVariant)
                UnitVariants.Register(new UnitVariant(VariantIdentities.HobilarKey,
                    eChimps.CHIMP_TYPE_KNIGHT, IsHobilar, "Hobilars")
                    // UNIT-05k: the author: "they need the melee sound effects that the camel lancers have."
                    { MeleeSoundsAs = eChimps.CHIMP_TYPE_BEDOUIN_CAMEL_LANCER });
#endif
            // HUD-01/02: own group, tooltip and clicks on the selection bar. When it is active the
            // portrait helper no longer repaints the Archer's button - the Ranger has its own now.
            try
            {
                selectionBar = new VariantSelectionBar(Logger, () => CanInteract() || CanEdit());
                foreach (UnitVariant variant in UnitVariants.All)
                    if (variant.Key == RangerModdedUnitSettings.UnitKey)
                    {
                        string assets = Path.Combine(Path.GetDirectoryName(Info.Location), "Assets");
                        string team = Path.Combine(assets, "ranger-troop-team.png");
                        selectionBar.SetArt(variant,
                            new TeamIcon(Path.Combine(assets, "ranger-troop-normal.png"), Path.Combine(assets, "ranger-troop-normal-neutral.png"), team),
                            new TeamIcon(Path.Combine(assets, "ranger-troop-hover.png"), Path.Combine(assets, "ranger-troop-hover-neutral.png"), team));
                    }
#if !RANGER_RELEASE
                    else if (variant.Key == VariantIdentities.HobilarKey &&
                        File.Exists(hobilarTroopNormalNeutral) && File.Exists(hobilarTroopNormalMask) &&
                        File.Exists(hobilarTroopHoverNeutral) && File.Exists(hobilarTroopHoverMask))
                    {
                        try
                        {
                            HobilarNoesisTeamPair.Preflight(hobilarTroopNormalNeutral, hobilarTroopNormalMask);
                            HobilarNoesisTeamPair.Preflight(hobilarTroopHoverNeutral, hobilarTroopHoverMask);
                            selectionBar.SetTeamArt(variant, hobilarTroopNormalNeutral, hobilarTroopNormalMask,
                                hobilarTroopHoverNeutral, hobilarTroopHoverMask);
                            hobilarSelectionArtConfigured = true;
                        }
                        catch (Exception error)
                        {
                            Logger.LogWarning("Hobilar Knight-shield art rejected; recruit card remains disabled: " + error.Message);
                        }
                    }
#endif
                selectionBar.UseTeamColours(teamIcons);
                selectedPortrait.ManageTroopButton = false;
            }
            catch (Exception error) { Logger.LogError("Variant selection bar unavailable; native bar retained: " + error); selectionBar?.Dispose(); selectionBar = null; }
            placement = new NativeRangerPlacement(Logger, CanInteract, (id, global) => identities.AddBuilding(global), CanEdit, IsRangerBarracks,
                hasLegacyBuildingIdentity: identities.IsBuilding);
            placement.Initialize(handle, image);
            try
            {
                recruitment = new NativeRangerRecruitment(Logger, IsRecruitmentBarracks, CanInteract,
                    (unitId, unitGlobalId, buildingId, buildingGlobalId) =>
                    {
                        identities.AddUnit(unitGlobalId, buildingGlobalId);
#if !RANGER_GUI_QA
                        aiAddon?.ObserveReservation(unitId, unitGlobalId, buildingId, buildingGlobalId);
#endif
                    },
                    identities.GetOrigin, placement, canObserveUnitState: () => CanInteract() || CanEdit());
                recruitment.Initialize(handle, image);
            }
            catch (Exception error) { Logger.LogError("Native Ranger recruitment unavailable: " + error); recruitment?.Dispose(); recruitment = null; }
#if !RANGER_RELEASE
            if (sprites?.HasHobilarAtlas == true)
            {
                try
                {
                    hobilarRecruitment = new NativeHobilarRecruitment(Logger, identities,
                        IsRecruitmentBarracks, CanInteract, () => hobilarGoldCost);
                    hobilarRecruitment.Initialize(handle, image);
                    // UNIT-05f: keep stable-free Hobilars out of the Stables (Tweaker auto-link).
                    hobilarStableGuard = new HobilarStableLinkGuard(Logger);
                    hobilarRecruitment.RecruitmentReserved += receipt =>
                        hobilarStableGuard?.Add(receipt.UnitId, receipt.UnitGlobalId);
                    hobilarStableGuardTick = tick => hobilarStableGuard?.Poll();
                    GameTimeManagerAPI.Instance.OnTick += hobilarStableGuardTick;
                }
                catch (Exception error)
                {
                    Logger.LogError("Native Hobilar recruitment unavailable: " + error);
                    hobilarRecruitment?.Dispose();
                    hobilarRecruitment = null;
                }
            }
#endif
            // AI-06/AI-08/AI-09 (AI_LORDS.md design A): an AI lord's own Archer/Knight purchases become
            // Rangers/Hobilars per the [AI] policy, at the variant's real price, tagged by exact global
            // ID so every existing variant system (sprite, balance, stealth, speed, voice, per-player
            // appearance cycle) applies; the AI places and attacks with them natively. Installed AFTER
            // both player adapters: they refuse a pre-hooked entry, and their guarded calls then pass
            // through the detour untouched. [AI] Enabled=false installs nothing. Auxiliary: any
            // failure here leaves AI lords recruiting natively.
            try
            {
                aiRosterEdits = new AiRosterEdits(Logger, aiRosterEditSpecs);
                aiConversion = new AiCarrierConversionRuntime(Logger, aiPolicy, CanInteract, identities.IsUnit, verbose: headlessSmoke);
                aiConversion.AddCarrier(new AiVariantCarrier(RangerModdedUnitSettings.UnitKey, eChimps.CHIMP_TYPE_ARCHER,
                    () => RangerBalancePolicy.GoldCost, () => RangerBalancePolicy.RecruitmentGoods,
                    () => RangerModdedUnitSettings.Enabled,
                    (unitId, unitGlobalId, playerId) => identities.AddUnit(unitGlobalId)));
#if !RANGER_RELEASE
                if (hobilarRecruitment != null)
                    aiConversion.AddCarrier(new AiVariantCarrier(VariantIdentities.HobilarKey, eChimps.CHIMP_TYPE_KNIGHT,
                        () => hobilarGoldCost, () => NativeHobilarRecruitment.HobilarGoods, () => true,
                        (unitId, unitGlobalId, playerId) =>
                        {
                            // Same as a card purchase: the owner's pennant/coat cycle rolls the look, and
                            // UNIT-05f keeps the stable-free Hobilar out of the Tweaker's Stables auto-link.
                            identities.AddUnit(unitGlobalId, VariantIdentities.HobilarKey, 0, playerId);
                            hobilarStableGuard?.Add(unitId, unitGlobalId);
                        }));
#endif
                aiConversion.Initialize(handle, image);
                if (aiPolicy.Enabled && aiRosterEdits.Count > 0)
                {
                    // AI-08: after the map (and any custom lords) exist, never inside custom-lord processing.
                    subscriptions.Add(MapLoaderR3EventHooks.OnStartMap.Observable.Subscribe(args =>
                    {
                        if (args.Phase == EventHookPhase.Post && !GameNetworkAPI.IsMultiplayerGame()) aiRosterEdits?.Apply("map start");
                    }));
                    subscriptions.Add(MapLoaderR3EventHooks.OnLoadSave.Observable.Subscribe(args =>
                    {
                        if (args.Phase == EventHookPhase.Post && !GameNetworkAPI.IsMultiplayerGame()) aiRosterEdits?.Apply("save load");
                    }));
                }
            }
            catch (Exception error)
            {
                Logger.LogError("AI variant conversion unavailable; AI lords keep recruiting native units: " + error);
                aiConversion?.Dispose(); aiConversion = null;
                aiRosterEdits?.Dispose(); aiRosterEdits = null;
            }
            // RALLY-01: each registered variant owns a Barracks assembly point, distinct from its
            // carrier's, saved under its own key. Auxiliary: any failure here logs and leaves the
            // pre-0.8.30 shared carrier flag; recruitment never depends on it.
            try
            {
                variantRally = new NativeVariantRally(Logger, rallyPoints, () => UnitVariants.All, UnitVariants.Classify,
                    CanInteract, Id + ".rally");
                variantRally.Initialize(handle, image);
                if (recruitment != null) recruitment.VariantRally = variantRally;
                hud.VariantRallyAvailable = () => variantRally != null && variantRally.Active;
                hud.RallyCaptureRequested += (key, x, y, player) =>
                {
                    Logger.LogInfo($"Variant rally click: variant={key} tile={x},{y} player={player}");
                    variantRally?.ExpectCapture(key, player);
                };
                variantRally.ArmedVariantKey = () => hud?.ArmedRallyVariantKey;
            }
            catch (Exception error)
            {
#if RANGER_RELEASE
                Logger.LogError("Variant rally points unavailable; the Ranger flag button keeps moving the Archer flag: " + error);
#else
                Logger.LogError("Variant rally points unavailable; the Ranger and Hobilar flag buttons keep moving their carrier's flag: " + error);
#endif
                variantRally?.Dispose();
                variantRally = null;
            }
            balance = new RangerUnitBalanceRuntime(Logger, IsRanger, () => CanInteract() || CanEdit(), Id + ".balance");
#if !RANGER_RELEASE
            hobilarSpeed = new HobilarSpeedRuntime(Logger, IsHobilar, () => CanInteract() || CanEdit(), hobilarSpeedPercent);
#endif
            try
            {
                stealth = new RangerStealthRuntime(Logger, IsRanger, () => CanInteract() || CanEdit(), stealthSettings);
                stealth.Initialize(handle, image);
            }
            catch (Exception error) { Logger.LogError("Ranger stealth unavailable; Rangers stay visible like Archers: " + error); stealth?.Dispose(); stealth = null; }
#if !RANGER_RELEASE
            try
            {
                hobilarCombat = new HobilarCombatRuntime(Logger, IsHobilar, () => CanInteract() || CanEdit(), Id + ".hobilarbalance");
                balance.MeleeDamage.IsHobilar = IsHobilar;
                balance.RangedDamage.IsHobilar = IsHobilar;
                hobilarCombat.IsPennant = IsPennantHobilar;         // BAL-04
                balance.MeleeDamage.IsPennantHobilar = IsPennantHobilar;
            }
            catch (Exception error) { Logger.LogError("Hobilar combat balance unavailable; Knight-carrier values remain: " + error); hobilarCombat = null; }
#endif
            if (recruitment != null)
            {
#if !RANGER_GUI_QA
                aiAddon = new RangerAiAddon(Logger, recruitment, IsRanger,
                    () => CanInteract() && CrusaderDE.MainViewModel.Instance != null && !CrusaderDE.MainViewModel.Instance.IsMapEditorMode,
                    Path.Combine(Paths.ConfigPath, "CrusaderDETweaker", "CrusaderDETweaker_RangerAI.json"));
                recruitment.AiPlayerAllowed = aiAddon.IsAllowedPlayer;
                aiAddon.Initialize();
#endif
                meleeRecovery = new RangerMeleeRecoveryRuntime(Logger, recruitment, IsRanger,
#if RANGER_RELEASE
                    () => CanInteract() || CanEdit(), collectDiagnostics: false);
#else
                    () => CanInteract() || CanEdit(), collectDiagnostics: UnityEngine.Application.isBatchMode);
#endif
                try
                {
                    combatAudio = new RangerCombatAudioRuntime(Logger, recruitment, IsRanger,
                        canObserve: () => CanInteract() || CanEdit());
                    combatAudio.Initialize(handle, image);
                }
                catch (Exception error) { Logger.LogError("Ranger combat audio unavailable: " + error); combatAudio?.Dispose(); combatAudio = null; }
            }
            // UNIT-05k: registered variants with MeleeSoundsAs (the Hobilar -> Camel Lancer) attack with
            // that unit's native melee sounds. Auxiliary: a failure leaves the carrier's sounds.
            try
            {
                variantMeleeSounds = new VariantMeleeSoundRuntime(Logger, () => UnitVariants.All, UnitVariants.Classify,
                    () => CanInteract() || CanEdit());
                variantMeleeSounds.Initialize(handle, image, variantRally);
            }
            catch (Exception error) { Logger.LogError("Variant melee sounds unavailable; carriers keep their own: " + error); variantMeleeSounds?.Dispose(); variantMeleeSounds = null; }
            try
            {
                voices = new RangerAudioRuntime(Logger, IsRanger, () => CanInteract() || CanEdit(),
                    Path.Combine(Path.GetDirectoryName(Info.Location), "RangerAudio"), headlessSmoke,
                    VoiceContext);
                // UNIT-05d: the per-variant voice registry. Each registered unit variant with a
                // voice definition gets its own bank on the same speech hooks; the Ranger's is
                // built in. Only a Hobilar whose atlas registered it gets the SH2 cavalry voice.
#if !RANGER_RELEASE
                foreach (UnitVariant variant in UnitVariants.All)
                {
                    if (!string.Equals(variant.Key, VariantVoiceTable.HobilarKey, StringComparison.OrdinalIgnoreCase)) continue;
                    string hobilarRecruitClip = Config.Bind("Hobilar", "RecruitVoiceClip", VariantVoiceTable.HobilarDefaultRecruitClip,
                        "UNIT-05q hire line: any of the 52 Stronghold 2 light-cavalry clips in HobilarVoices.dat " +
                        "(Cavalry_S1-10, Cavalry_M1-10, Cavalry_ATKS1-4, Cavalry_ATKW1-4, Cavalry_Guard, Cavalry_Aggressive, " +
                        "Cavalry_battle_cry1-4, ... .wav). Default Cavalry_S5.wav, chosen by the author by ear (2026-09-23).").Value;
                    voices.AddVariant(VariantVoiceTable.Hobilar(hobilarRecruitClip), variant.Carrier, variant.Owns,
                        Path.Combine(Path.GetDirectoryName(Info.Location), "HobilarAudio"));
                }
#endif
                voices.Initialize(handle, image);
                // GUI-08: DE plays no Archer voice when a troop is hired, so there is no native
                // call to substitute - the hire line has to be raised by us. Subscribed here,
                // after both the recruiter and the voice pack exist.
                if (recruitment != null)
                    recruitment.RecruitmentCompleted += (buildingId, reserved) => voices?.PlayRecruitAcknowledgement();
#if !RANGER_RELEASE
                // UNIT-05q: the Hobilar's hire line, once per completed batch, same channel and debounce.
                if (hobilarRecruitment != null)
                    hobilarRecruitment.RecruitmentCompleted += (buildingId, reserved) =>
                        voices?.PlayRecruitAcknowledgement(VariantVoiceTable.HobilarKey);
                if (headlessSmoke && headlessRecruitment) voiceAudit = new HeadlessVoiceAudit(Logger, voices, IsRanger, handle, image);
#endif
            }
            catch (Exception error) { Logger.LogError("Ranger speech unavailable: " + error); voices?.Dispose(); voices = null; }
            // AUDIO-02. Every native unit makes a short "tic" when recruited: native DLL_GameAction's
            // MakeTroop handler (FUN_1800D5B40) plays eSFX.FX_BUILD_UNIT (181, fx\metpush15). The
            // Ranger is bought by calling the native purchase directly on the tick, which bypasses
            // that handler, so the tic never played. Raised here on its own subscription, not inside
            // the voice pack, so a missing or broken voice pack cannot also silence the tic. Uses
            // SFXManager.playUISound, which respects the player's "UI sounds" setting like native.
            if (recruitment != null) recruitment.RecruitmentCompleted += (buildingId, reserved) => PlayRecruitTic();
#if !RANGER_RELEASE
            // UNIT-05q: the Hobilar is bought through the same direct native purchase, so it misses
            // the same MakeTroop tic; one per completed batch, exactly like the Ranger.
            if (hobilarRecruitment != null) hobilarRecruitment.RecruitmentCompleted += (buildingId, reserved) => PlayRecruitTic();
#endif
            try { doubleClick = new VariantDoubleClickRuntime(Logger, () => CanInteract() || CanEdit()); }
            catch (Exception error) { Logger.LogError("Double-click variant filter unavailable: " + error); doubleClick = null; }
            initialized = true;
            Logger.LogInfo("Ranger runtime initialized; identity persistence and transition hooks installed.");
        }
        private bool loggedRecruitTic;
        private void PlayRecruitTic()
        {
            try
            {
                if (UnityEngine.Application.isBatchMode)
                {
                    if (!loggedRecruitTic) { loggedRecruitTic = true; Logger.LogInfo("RANGER_RECRUIT_TIC suppressed: batch mode is silent; would play FX_BUILD_UNIT."); }
                    return;
                }
                SFXManager.instance?.playUISound((int)Enums.eSFX.FX_BUILD_UNIT);
            }
            catch (Exception error)
            {
                if (!loggedRecruitTic) { loggedRecruitTic = true; Logger.LogWarning("Ranger recruit tic failed: " + error.Message); }
            }
        }
        /// <summary>AUDIO-03. Main-thread context for voice diagnostics; logged only on change.</summary>
        private string VoiceContext()
        {
            var view = CrusaderDE.MainViewModel.Instance;
            int local = -1;
            try { local = GamePlayerManagerAPI.Instance.GetLocalPlayerId(); } catch { }
            return $"canInteract={CanInteract()} canEdit={CanEdit()} inMap={inMap} editor={(view != null && view.IsMapEditorMode)} " +
                $"meMode={(view != null ? view.MEMode.ToString() : "-")} localPlayer={local}";
        }
        private bool CanInteract() => initialized && inMap && !GameNetworkAPI.IsMultiplayerGame();
        private bool CanEdit() => initialized && CrusaderDE.MainViewModel.Instance != null
            && CrusaderDE.MainViewModel.Instance.IsMapEditorMode
            && CrusaderDE.MainViewModel.Instance.MEMode == 1 && GameMap.instance != null
            && !GameNetworkAPI.IsMultiplayerGame();
        /// <summary>BAL-02/03: a cfg value that still equals a retired default takes the new default.</summary>
        private double MigratedDouble(BepInEx.Configuration.ConfigEntry<double> entry, double previousDefault)
        {
            double now = (double)entry.DefaultValue;
            if (Math.Abs(entry.Value - previousDefault) < 1e-9 && Math.Abs(now - previousDefault) > 1e-9)
            {
                Logger.LogInfo($"Config [{entry.Definition.Section}] {entry.Definition.Key} migrated {previousDefault} -> {now} (old default).");
                entry.Value = now;
            }
            return entry.Value;
        }
        private bool IsRanger(int id)
        {
            if (!initialized || id <= 0) return false;
            var api = GameUnitManagerAPI.Instance;
            return api.TryGetUnitById(id, out GameUnit* unit)
                && unit->r_UnitChimp == eChimps.CHIMP_TYPE_ARCHER
                && identities.IsUnit((int)unit->r_GlobalId);
        }
#if !RANGER_RELEASE
        private bool IsHobilar(int id)
        {
            if (!initialized || id <= 0) return false;
            return GameUnitManagerAPI.Instance.TryGetUnitById(id, out GameUnit* unit) &&
                unit != null && unit->r_GlobalId > 0 && unit->r_GlobalId <= int.MaxValue &&
                unit->r_UnitChimp == eChimps.CHIMP_TYPE_KNIGHT &&
                identities.IsUnit((int)unit->r_GlobalId, VariantIdentities.HobilarKey);
        }
        /// <summary>BAL-04: exact Hobilar whose saved appearance (VariantIdentities) has a pennant.</summary>
        private bool IsPennantHobilar(int id)
        {
            if (!IsHobilar(id) || !GameUnitManagerAPI.Instance.TryGetUnitById(id, out GameUnit* unit) || unit == null) return false;
            return identities.TryGetHobilarAppearance((int)unit->r_GlobalId, out byte appearance) &&
                HobilarAppearance.IsValid(appearance) && HobilarAppearance.HasPennant(appearance);
        }
        private HobilarUiRoute BuildHobilarUiRoute()
        {
            string assets = Path.Combine(Path.GetDirectoryName(Info.Location), "Assets");
            return new HobilarUiRoute
            {
                IsRuntimeReady = () => initialized && sprites?.HasHobilarAtlas == true &&
                    hobilarRecruitment != null && hobilarSelectedPortrait != null &&
                    hobilarSelectionArtConfigured && selectionBar?.Active == true &&
                    (CanInteract() || CanEdit()),
                GetGoldCost = () => hobilarGoldCost,
                CanRecruit = id => hobilarRecruitment != null && hobilarRecruitment.CanRecruit(id),
                CanEdit = () => CanEdit() && sprites?.HasHobilarAtlas == true,
                Recruit = id =>
                {
                    if (hobilarRecruitment == null || !hobilarRecruitment.RequestRecruitment(id))
                        Logger.LogWarning("Hobilar recruitment request unavailable; no resources were spent.");
                },
                RunEditorPlacement = RunHobilarEditorPlacement,
                BarracksNeutralIconPath = Path.Combine(assets, "hobilar-barracks-neutral.png"),
                BarracksTeamMaskPath = Path.Combine(assets, "hobilar-barracks-mask.png"),
                BarracksHoverNeutralIconPath = Path.Combine(assets, "hobilar-barracks-hover-neutral.png"),
                BarracksHoverTeamMaskPath = Path.Combine(assets, "hobilar-barracks-hover-mask.png"),
                EditorNeutralIconPath = Path.Combine(assets, "hobilar-editor-neutral.png"),
                EditorTeamMaskPath = Path.Combine(assets, "hobilar-editor-mask.png")
            };
        }
        private void RunHobilarEditorPlacement(Action nativePlacement)
        {
            if (!CanEdit() || sprites?.HasHobilarAtlas != true) return;
            hobilarPlacementDepth++;
            try { nativePlacement(); }
            finally { hobilarPlacementDepth--; }
        }
#endif
        private bool IsRangerBarracks(int id)
        {
            if (!initialized || id <= 0) return false;
            var api = GameBuildingManagerAPI.Instance;
            return api.TryGetBuildingById(id, out GameBuilding* building)
                && building->r_BuildingType == eStructs.STRUCT_BARRACKS_STONE
                && identities.IsBuilding((int)building->r_GlobalId);
        }
        // Recruitment eligibility is now the ordinary building type. Legacy building tags are
        // retained solely to keep old prototype maps safe; no separate build card is exposed.
        private bool IsRecruitmentBarracks(int id)
        {
            if (!initialized || id <= 0) return false;
            return GameBuildingManagerAPI.Instance.TryGetBuildingById(id, out GameBuilding* building)
                && building != null && building->r_GlobalId != 0
                && building->r_BuildingType == eStructs.STRUCT_BARRACKS_STONE;
        }
        private void RunPlacement(Action nativePlacement)
        {
            // The exact placement event handles editor and gameplay creation. The original
            // native MapAction queues an untagged duplicate, so custom clicks suppress it.
        }
        private void RunUnitPlacement(Action nativePlacement)
        {
            if (!CanEdit() || !RangerModdedUnitSettings.Enabled) return;
            unitPlacementDepth++;
            try { nativePlacement(); }
            finally { unitPlacementDepth--; }
        }
        private void RunRecruitment(Action nativeRecruitment)
        {
            int buildingId = RangerHudAdapter.SelectedBuildingId();
            if (!CanInteract() || !RangerModdedUnitSettings.Enabled || !IsRecruitmentBarracks(buildingId)) return;
            if (recruitment == null || !recruitment.RequestRecruitment(buildingId))
                Logger.LogWarning("Ranger recruitment request was unavailable; no resources were spent.");
        }
        private void OnTransition(UnitTransitionEventArgs args)
        {
            if (args.Phase != EventHookPhase.Pre || !CanInteract()) return;
            if (!GameUnitManagerAPI.Instance.TryGetUnitById(args.UnitId, out GameUnit* unit) ||
                unit == null || unit->r_GlobalId == 0 || unit->r_GlobalId > int.MaxValue) return;
            transitionCleanup.Apply(identities, args.UnitId, (int)unit->r_GlobalId,
                (int)unit->r_UnitChimp, (int)args.NextUnitType,
                (int)eChimps.CHIMP_TYPE_PEASANT, (int)eChimps.CHIMP_TYPE_ARCHER,
                (int)eChimps.CHIMP_TYPE_KNIGHT);
            // Exact Ranger/Hobilar reservation tagging occurs after the native purchase call;
            // a generic transition never creates a variant identity here.
        }
        private void Tick()
        {
#if RANGER_RELEASE
            if (initialized) hud?.Update();
            if (initialized) selectedPortrait?.Update();
            if (initialized) selectionBar?.RefreshTeamArt();
            if (initialized) voices?.Tick();
            if (initialized && (inMap || CanEdit())) sprites?.Refresh();
        }
#else
            if (headlessSmoke)
            {
                // A one-native-update visual phase can be skipped by a 30 FPS observer.
                // Raise only the disposable visual audit's render sampling, never simulation speed.
                int renderRate = visualAudit != null && Director.instance != null
                    ? Math.Max(60, Math.Min(180, 2 * Director.instance.EngineFrameRate)) : 30;
                // SE-01 pacing experiment lever; zero outside "-ranger-pacing-experiment".
                if (visualAudit == null && HeadlessTickPacingProbe.RenderRateOverride != 0)
                    renderRate = HeadlessTickPacingProbe.RenderRateOverride;
                if (UnityEngine.Application.targetFrameRate != renderRate)
                    UnityEngine.Application.targetFrameRate = renderRate;
            }
            if (headlessSmoke)
            {
                // SE-01. Batch mode has no keyboard device: the game's FPS overlay throws every frame and
                // SE 2.8.0's crash handler writes a minidump per throw (~1s each). Disable the overlay
                // before anything else runs, from the first frame, in every headless mode.
                if (batchGuard == null) batchGuard = new HeadlessBatchModeGuard(Logger);
                batchGuard.Tick();
            }
            if (headlessSmoke && initialized)
            {
                // SE-01. Counted ticks vs native updates vs frames, every five seconds, in every headless mode.
                if (pacingProbe == null)
                    pacingProbe = new HeadlessTickPacingProbe(Logger,
                        Array.IndexOf(Environment.GetCommandLineArgs(), "-ranger-pacing-experiment") >= 0);
                pacingProbe.Tick();
            }
            if (initialized) hud?.Update();
            if (initialized) selectedPortrait?.Update();
            if (initialized) hobilarSelectedPortrait?.Update();
            if (initialized) hobilarStableGuard?.Poll();
            if (initialized) selectionBar?.RefreshTeamArt();
            if (initialized) voices?.Tick();
            if (initialized && (inMap || CanEdit())) sprites?.Refresh();
            if (headlessSmoke && headlessAiConversion && initialized)
            {
                if (aiConversionTest == null)
                {
                    try
                    {
                        if (aiConversion == null || !aiConversion.Active)
                            throw new InvalidOperationException("AI carrier conversion hook is required: " + (aiConversion?.Diagnostic ?? "not created"));
                        aiConversionTest = new HeadlessAiConversionFixture(Logger, aiConversion, IsRanger, FinishAiConversionTest);
                    }
                    catch (Exception error)
                    {
                        FinishAiConversionTest(false, "AI conversion fixture setup failed: " + error);
                        return;
                    }
                }
                aiConversionTest.Tick();
                return;
            }
            if (headlessSmoke && headlessHobilarRecruitment && initialized)
            {
                if (hobilarRecruitmentTest == null)
                {
                    try
                    {
                        if (hobilarRecruitment == null || sprites?.HasHobilarAtlas != true)
                            throw new InvalidOperationException("Validated Hobilar atlas and native recruitment are required.");
                        if (string.IsNullOrWhiteSpace(smokeResult))
                            throw new InvalidOperationException("Hobilar headless result path is missing.");
                        hobilarRecruitmentTest = new HeadlessHobilarFreebuildFixture(Logger,
                            hobilarRecruitment, identities, RecordHobilarHeadlessResult,
                            Path.Combine(Path.GetDirectoryName(smokeResult), "maps"));
                    }
                    catch (Exception error)
                    {
                        FinishHobilarRecruitmentTest(false, "Hobilar fixture setup failed: " + error);
                        return;
                    }
                }
                hobilarRecruitmentTest.Tick();
                bool completed, passed;
                string details;
                lock (hobilarHeadlessResultLock)
                {
                    completed = hobilarHeadlessResultReady;
                    passed = hobilarHeadlessResultPass;
                    details = hobilarHeadlessResultDetails;
                }
                if (completed) FinishHobilarRecruitmentTest(passed, details);
                return;
            }
            if (headlessSmoke && headlessRecruitment && initialized)
            {
                if (visualAudit != null) { visualAudit.Tick(); return; }
                if (combatAudit != null) { combatAudit.Tick(); return; }
                if (recruitmentTest == null)
                    recruitmentTest = new HeadlessRecruitmentTest(Logger, hud, IsRanger, IsRangerBarracks,
                        id => recruitment != null && recruitment.RequestRecruitment(id),
                        (success, details) =>
                        {
                            if (success && !headlessNativeControl)
                            {
                                // The installed native selection-change API filters an existing
                                // selection and does not establish the native troop HUD mode. Keep
                                // this optional portrait audit separate until its batch fixture can
                                // prove a real selection; never label that unrun check as passed.
                                const string portraitLimit = "; selected-unit portrait remains manual QA: batch selection fixture unverified";
                                Logger.LogInfo("RANGER_SELECTED_PORTRAIT_MANUAL_QA: optional audit is not part of this run; " +
                                    "native troop-selection fixture did not establish the requested PlayState selection.");
                                StartCombatAndVisualAudits(details + portraitLimit);
                            }
                            else FinishRecruitmentTest(success, details);
                        }, Path.Combine(Path.GetDirectoryName(smokeResult), "maps"), recruitment, headlessNativeControl,
                        readOrdinaryBarracksId: () => placement.GetOrdinaryBarracksId(1),
                        readRangerOrigin: identities.GetOrigin, balanceRuntime: balance,
                        auditVoices: () => { if (voiceAudit == null) throw new InvalidOperationException("Voice audit unavailable."); voiceAudit.Run(); });
                recruitmentTest.Tick();
                return;
            }
            if (headlessSmoke && (headlessEditor || headlessHobilarEditor) && initialized)
            {
                if (editorTest == null)
                {
                    Func<Action<bool, string>, HeadlessEditorCombatAudit> freshCombatAudit = null;
                    if (headlessEditor)
                        freshCombatAudit = completion => new HeadlessEditorCombatAudit(Logger, hud, recruitment, combatAudio,
                            IsRanger, TagBatchFixtureRanger, CanInteract, CanEdit, completion);
                    editorTest = new HeadlessEditorTest(Logger, hud, IsRanger, IsHobilar, IsRangerBarracks,
                        FinishEditorTest, Path.Combine(Path.GetDirectoryName(smokeResult), "maps"),
                        () => placement.GetOrdinaryBarracksId(1), auditSprites: () => sprites.AuditSpriteCoverage(),
                        createFreshCombatAudit: freshCombatAudit,
                        probeEditorGhost: sprites != null ? (Func<int, int, string>)sprites.ProbeEditorGhost : null);
                }
                editorTest.Tick();
                return;
            }
            if (headlessSmoke && initialized && UnityEngine.Time.realtimeSinceStartup - startedAt > 15)
            {
                headlessSmoke = false;
                Logger.LogInfo("RANGER_HEADLESS_SMOKE_PASS: plugin survived initialization; hooks registered; batchmode=" + UnityEngine.Application.isBatchMode);
                WriteHeadlessResult(
                    "{\"pass\":true,\"batchMode\":true,\"scope\":\"initialization-only\"}");
                UnityEngine.Application.Quit();
            }
        }
        private void StartCombatAndVisualAudits(string details)
        {
            try
            {
                combatAudit = new HeadlessCombatAudioAudit(Logger, recruitment, combatAudio, IsRanger,
                    (audioSuccess, audioDetails) =>
                    {
                        string previous = details + "; " + audioDetails;
                        if (!audioSuccess) { FinishRecruitmentTest(false, previous); return; }
                        try
                        {
                            visualAudit = new HeadlessVisualMotionAudit(Logger, sprites, IsRanger,
                                (visualSuccess, visualDetails) => FinishRecruitmentTest(visualSuccess, previous + "; " + visualDetails),
                                requireSmoothAssets: Array.IndexOf(Environment.GetCommandLineArgs(), "-ranger-death-only") < 0,
                                rangerUnitId: combatAudit.OriginalRangerId, ordinaryUnitId: combatAudit.OriginalOrdinaryArcherId,
                                rangerGlobalId: combatAudit.OriginalRangerGlobal, ordinaryGlobalId: combatAudit.OriginalOrdinaryArcherGlobal,
                                recoveryRuntime: meleeRecovery);
                            visualAudit.Start();
                        }
                        catch (Exception error) { FinishRecruitmentTest(false, previous + "; visual motion setup failed: " + error); }
                    }, tagFixtureRanger: TagBatchFixtureRanger);
                combatAudit.Start();
            }
            catch (Exception error) { FinishRecruitmentTest(false, details + "; combat audio setup failed: " + error); }
        }
        private void WriteHeadlessResult(string json)
        {
            if (string.IsNullOrEmpty(smokeResult)) return;
            // Publish only complete JSON; the external runner polls this file concurrently.
            string temporary = smokeResult + ".tmp";
            File.WriteAllText(temporary, json);
            File.Move(temporary, smokeResult);
        }
        private void FinishRecruitmentTest(bool success, string details)
        {
            headlessSmoke = false;
            WriteHeadlessResult(System.Text.Json.JsonSerializer.Serialize(new
            { pass = success, batchMode = UnityEngine.Application.isBatchMode,
                scope = headlessNativeControl ? "native-recruitment-control" : "gameplay-recruitment-audio-motion", details }));
            UnityEngine.Application.Quit();
        }
        private void FinishHobilarRecruitmentTest(bool success, string details)
        {
            headlessSmoke = false;
            headlessHobilarRecruitment = false;
            Logger.LogInfo("HOBILAR_HEADLESS_" + (success ? "PASS: " : "FAIL: ") + details);
            WriteHeadlessResult(System.Text.Json.JsonSerializer.Serialize(new
            { pass = success, batchMode = UnityEngine.Application.isBatchMode,
                scope = "hobilar-stable-free-recruitment", details }));
            UnityEngine.Application.Quit();
        }
        private void FinishAiConversionTest(bool success, string details)
        {
            headlessSmoke = false;
            headlessAiConversion = false;
            Logger.LogInfo("AI_CONVERSION_HEADLESS_" + (success ? "PASS: " : "FAIL: ") + details);
            WriteHeadlessResult(System.Text.Json.JsonSerializer.Serialize(new
            { pass = success, batchMode = UnityEngine.Application.isBatchMode,
                scope = HeadlessAiConversionFixture.Scope, details }));
            UnityEngine.Application.Quit();
        }
        private void RecordHobilarHeadlessResult(bool success, string details)
        {
            // The native tick may finish the horse audit on its simulation thread. Publish
            // the JSON and quit Unity only when the plugin's main-thread Update observes it.
            lock (hobilarHeadlessResultLock)
            {
                hobilarHeadlessResultPass = success;
                hobilarHeadlessResultDetails = details;
                hobilarHeadlessResultReady = true;
            }
        }
        private void FinishEditorTest(bool success, string details)
        {
            headlessSmoke = false;
            WriteHeadlessResult(System.Text.Json.JsonSerializer.Serialize(new
            { pass = success, batchMode = UnityEngine.Application.isBatchMode,
                scope = headlessHobilarEditor ? "hobilar-editor-identity-save-load" : "editor-integration-combat", details }));
            UnityEngine.Application.Quit();
        }
        private void TagBatchFixtureRanger(int id)
        {
            if (!UnityEngine.Application.isBatchMode || id <= 0)
                throw new InvalidOperationException("Ranger fixture tagging requires a valid batch-created unit.");
            int global = GameUnitManagerAPI.Instance.GetGlobalId(id);
            if (global <= 0) throw new InvalidOperationException("Fixture unit has no global identity.");
            identities.AddUnit(global);
        }
#endif
        private void OnDestroy()
        {
            Logger.LogInfo("Ranger bootstrap component removed; persistent runtime remains active until game exit.");
        }
        private void DisposeRuntime()
        {
            driver.Tick = null;
            doubleClick?.Dispose();
            selectionBar?.Dispose();
            teamIcons?.Dispose();
#if !RANGER_RELEASE
            nativeTrace?.Dispose();
            pacingProbe?.Dispose();
            aiConversionTest?.Dispose();
            hobilarRecruitmentTest?.Dispose();
            combatAudit?.Dispose();
            visualAudit?.Dispose();
#endif
            voices?.Dispose();
            combatAudio?.Dispose();
            variantMeleeSounds?.Dispose();
            meleeRecovery?.Dispose();
            balance?.Dispose();
            stealth?.Dispose();
#if !RANGER_RELEASE
            hobilarSpeed?.Dispose();
            hobilarCombat?.Dispose();
#endif
#if !RANGER_GUI_QA
            aiAddon?.Dispose();
#endif
            aiConversion?.Dispose();
            aiRosterEdits?.Dispose();
            recruitment?.Dispose();
            variantRally?.Dispose();
#if !RANGER_RELEASE
            if (hobilarStableGuardTick != null) GameTimeManagerAPI.Instance.OnTick -= hobilarStableGuardTick;
            hobilarStableGuardTick = null;
            hobilarStableGuard = null;
            hobilarRecruitment?.Dispose();
            hobilarSelectedPortrait?.Dispose();
#endif
            placement?.Dispose();
            selectedPortrait?.Dispose();
            hud?.Dispose();
            sprites?.Dispose();
            foreach (var subscription in subscriptions) subscription.Dispose();
            buildingDeletes.Dispose();
            unitDeletes.Dispose();
            ModSaveDataAPI.Instance.UnregisterModDataHandler(Id);
        }
    }
    public sealed class RuntimeDriver : UnityEngine.MonoBehaviour
    {
        internal Action Tick;
        private void Update() { Tick?.Invoke(); }
    }
}
