using RangerPrototype;

static void Check(bool condition, string message)
{
    if (!condition) throw new Exception("FAIL: " + message);
}

Check(EuropeanBarracksCatalog.Rows == 1 && EuropeanBarracksCatalog.Columns == 14 &&
    EuropeanBarracksCatalog.Entries.Count == 14, "one row with fourteen named slots");
Check(HobilarUiPolicy.RangerOnlyPopupWidth == 64 && HobilarUiPolicy.WithHobilarPopupWidth == 124 &&
    HobilarUiPolicy.PopupHeight == 65, "editor popup stays compact in both modes");
Check(EuropeanBarracksCatalog.Entries.Select(e => e.Key).Distinct().Count() == 14,
    "catalog keys are unique");
Check(EuropeanBarracksCatalog.Find("planned:hobilar") == null &&
    EuropeanBarracksCatalog.Find(EuropeanBarracksCatalog.HobilarKey)?.Kind == BarracksEntryKind.Hobilar,
    "Hobilar has a typed key, not a planned/native Knight command");

var prices = new Dictionary<string, BarracksEntryPrice>();
int rank = 1;
foreach (var entry in EuropeanBarracksCatalog.Entries)
    if (entry.Kind is BarracksEntryKind.Native or BarracksEntryKind.Ranger)
        prices.Add(entry.Key, new BarracksEntryPrice { Gold = rank++ * 10, EquipmentCount = 1 });

var provisional = EuropeanBarracksCatalog.OrderByLiveCosts(prices);
Check(provisional.Count == 14 && provisional.Select(e => e.Key).Distinct().Count() == 14,
    "unpriced route neither loses nor duplicates a slot");
Check(provisional.FindIndex(e => e.Key == EuropeanBarracksCatalog.HobilarKey) + 1 ==
    provisional.FindIndex(e => e.Key == "native:knight"),
    "unpriced Hobilar stays just before Knight");
Check(provisional[0].Key == "planned:conscript" &&
    provisional[^1].Key == "planned:champion", "fixed first and last slots retained");

prices.Add(EuropeanBarracksCatalog.HobilarKey,
    new BarracksEntryPrice { Gold = 55, EquipmentCount = HobilarUiPolicy.EquipmentRequirementCount });
var live = EuropeanBarracksCatalog.OrderByLiveCosts(prices);
Check(live.Count == 14 && live.Count(e => e.Key == EuropeanBarracksCatalog.HobilarKey) == 1,
    "priced Hobilar occupies exactly its existing slot");
var livePrices = live.Where(e => prices.ContainsKey(e.Key)).Select(e => prices[e.Key].Gold).ToArray();
Check(livePrices.SequenceEqual(livePrices.OrderBy(x => x)),
    "opted-in Hobilar participates in live cost order");
Check(live.FindIndex(e => e.Key == EuropeanBarracksCatalog.HobilarKey) <
    live.FindIndex(e => e.Key == "native:knight"), "synthetic lower live cost sorts before Knight");

Check(HobilarUiPolicy.HoverEquipment ==
    (HobilarHoverEquipment.Spear | HobilarHoverEquipment.LeatherArmour | HobilarHoverEquipment.Horse) &&
    HobilarUiPolicy.EquipmentRequirementCount == 3,
    "hover contract carries spear, leather and stable horse");

Check(HobilarUiPolicy.IsEuropeanEditorUnitsTab(true, 1, 26, 16),
    "European editor Units tab is accepted");
foreach (var wrong in new[] { (false, 1, 26, 16), (true, 0, 26, 16),
    (true, 1, 25, 16), (true, 1, 26, 15) })
    Check(!HobilarUiPolicy.IsEuropeanEditorUnitsTab(wrong.Item1, wrong.Item2, wrong.Item3, wrong.Item4),
        "other editor/game tab is rejected: " + wrong);

const int mapper = HobilarUiPolicy.KnightMapper;
bool Route(string key, int armed = mapper, int requested = mapper,
    bool inGame = false, bool constructing = false, int mouseState = 3,
    bool unitsTab = true, bool canEdit = true, bool ready = true)
    => HobilarUiPolicy.ShouldRouteEditorPlacement(key, armed, requested, inGame,
        constructing, mouseState, unitsTab, canEdit, ready);
Check(Route(EuropeanBarracksCatalog.HobilarKey), "exact armed Hobilar placement routes");
Check(!Route(null) && !Route("native:knight") && !Route(EuropeanBarracksCatalog.RangerKey),
    "ordinary Knight and Ranger mapper sessions never acquire Hobilar identity");
Check(!Route(EuropeanBarracksCatalog.HobilarKey, armed: 270) &&
    !Route(EuropeanBarracksCatalog.HobilarKey, requested: 270) &&
    !Route(EuropeanBarracksCatalog.HobilarKey, inGame: true) &&
    !Route(EuropeanBarracksCatalog.HobilarKey, constructing: true) &&
    !Route(EuropeanBarracksCatalog.HobilarKey, mouseState: 0) &&
    !Route(EuropeanBarracksCatalog.HobilarKey, unitsTab: false) &&
    !Route(EuropeanBarracksCatalog.HobilarKey, canEdit: false) &&
    !Route(EuropeanBarracksCatalog.HobilarKey, ready: false),
    "preview, wrong mapper, mode, tab, and incomplete route fail closed");

var incomplete = new HobilarUiRoute();
Check(!incomplete.IsConfigured, "Hobilar route omitted by current Plugin is inert");
incomplete.IsRuntimeReady = () => true;
incomplete.GetGoldCost = () => 55;
incomplete.CanRecruit = _ => true;
incomplete.CanEdit = () => true;
incomplete.Recruit = _ => { };
incomplete.RunEditorPlacement = original => original();
Check(!incomplete.IsConfigured, "callbacks without final icon paths stay inert");
incomplete.BarracksIconPath = "approved-barracks.png";
incomplete.BarracksHoverIconPath = "approved-hover.png";
incomplete.EditorIconPath = "approved-editor.png";
Check(!incomplete.IsConfigured, "static red-only icon paths cannot complete the contract");
incomplete.TeamColourIconsReady = () => false;
Check(incomplete.IsConfigured, "complete opt-in contract can be recognized");
Check(!incomplete.ServicesReady, "a red-only art candidate cannot activate Hobilar UI");
incomplete.TeamColourIconsReady = () => true;
Check(incomplete.ServicesReady, "verified team-aware art and services can activate");

Console.WriteLine("PASS: 14-slot catalog, live/provisional order, three hover layers, exact editor gate and Knight-safe keyed routing.");
