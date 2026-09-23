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
    (HobilarHoverEquipment.Spear | HobilarHoverEquipment.LeatherArmour) &&
    (HobilarUiPolicy.HoverEquipment & HobilarHoverEquipment.Horse) == 0 &&
    HobilarUiPolicy.EquipmentRequirementCount == 2,
    "UNIT-05f hover contract carries spear and leather, no stable horse");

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
incomplete.BarracksNeutralIconPath = "approved-barracks-neutral.png";
incomplete.BarracksHoverNeutralIconPath = "approved-hover-neutral.png";
incomplete.EditorNeutralIconPath = "approved-editor-neutral.png";
Check(!incomplete.IsConfigured, "static PNG paths without paired masks cannot complete the contract");
incomplete.BarracksTeamMaskPath = "approved-barracks-mask.png";
incomplete.BarracksHoverTeamMaskPath = "approved-hover-mask.png";
incomplete.EditorTeamMaskPath = "approved-editor-mask.png";
Check(incomplete.IsConfigured && incomplete.ServicesReady,
    "complete service and paired-art path contract is recognized");

static bool Throws<T>(Action run) where T : Exception
{
    try { run(); return false; }
    catch (T) { return true; }
}

var neutral = new HobilarRgbaSurface(2, 2, new byte[]
{
    255, 255, 255, 255, // full-bright team cross
    180, 180, 180, 255, // shaded pennant
    4, 5, 6, 255,       // unmasked outline/detail
    200, 200, 200, 96   // translucent antialiased team edge
});
var mask = new HobilarRgbaSurface(2, 2, new byte[]
{
    255, 0, 0, 255,
    255, 0, 0, 255,
    0, 0, 0, 255,
    128, 0, 0, 96
});
foreach (var team in new[]
{
    (name: "red", r: (byte)204, g: (byte)28, b: (byte)56),
    (name: "blue", r: (byte)15, g: (byte)146, b: (byte)212),
    (name: "yellow", r: (byte)255, g: (byte)210, b: (byte)35)
})
{
    var tinted = HobilarTeamIconComposer.Compose(neutral, mask, team.r, team.g, team.b);
    Check(tinted.Pixels[0] == team.r && tinted.Pixels[1] == team.g &&
        tinted.Pixels[2] == team.b, team.name + " bright cross follows tint");
    Check(tinted.Pixels[4] == (180 * team.r + 127) / 255 &&
        tinted.Pixels[5] == (180 * team.g + 127) / 255 &&
        tinted.Pixels[6] == (180 * team.b + 127) / 255,
        team.name + " shaded pennant preserves texture luminance");
    Check(tinted.Pixels.Skip(8).Take(4).SequenceEqual(neutral.Pixels.Skip(8).Take(4)),
        team.name + " unmasked outline stays byte-identical");
    Check(tinted.Pixels[15] == 96 &&
        (tinted.Pixels[12] != neutral.Pixels[12] || tinted.Pixels[13] != neutral.Pixels[13] ||
         tinted.Pixels[14] != neutral.Pixels[14]),
        team.name + " antialiased edge retains alpha and partial tint");
}
Check(Throws<ArgumentException>(() => HobilarTeamIconComposer.Compose(
    neutral, new HobilarRgbaSurface(1, 4, mask.Pixels), 1, 2, 3)),
    "mismatched dimensions fail closed");
byte[] wrongAlpha = (byte[])mask.Pixels.Clone(); wrongAlpha[3] = 254;
Check(Throws<ArgumentException>(() => HobilarTeamIconComposer.Compose(
    neutral, new HobilarRgbaSurface(2, 2, wrongAlpha), 1, 2, 3)),
    "mask alpha mismatch fails closed");
byte[] wrongChannel = (byte[])mask.Pixels.Clone(); wrongChannel[1] = 1;
Check(Throws<ArgumentException>(() => HobilarTeamIconComposer.Compose(
    neutral, new HobilarRgbaSurface(2, 2, wrongChannel), 1, 2, 3)),
    "non-red mask channels fail closed");
byte[] noTeam = (byte[])mask.Pixels.Clone();
for (int i = 0; i < noTeam.Length; i += 4) noTeam[i] = 0;
Check(Throws<ArgumentException>(() => HobilarTeamIconComposer.Compose(
    neutral, new HobilarRgbaSurface(2, 2, noTeam), 1, 2, 3)),
    "mask with no visible team selection fails closed");

var refresh = new HobilarTeamIconRefresh();
var red = new HobilarTeamIconPalette(1, 1, 204, 28, 56);
Check(refresh.NeedsRefresh(red), "first palette composes");
refresh.Commit(red);
Check(refresh.Ready && refresh.Revision == 1 && !refresh.NeedsRefresh(red),
    "stable palette does not recompose each HUD frame");
foreach (var changed in new[]
{
    new HobilarTeamIconPalette(2, 1, 204, 28, 56), // editor owner changed
    new HobilarTeamIconPalette(1, 2, 204, 28, 56), // game remapping changed
    new HobilarTeamIconPalette(1, 1, 15, 146, 212) // native RGB changed
})
    Check(refresh.NeedsRefresh(changed), "owner, remap or native palette change refreshes");
refresh.Commit(new HobilarTeamIconPalette(2, 2, 15, 146, 212));
Check(refresh.Revision == 2, "second palette composed once");
refresh.Invalidate();
Check(!refresh.Ready && refresh.NeedsRefresh(red),
    "invalid/unavailable native palette clears readiness and permits retry");

Check(HobilarTeamIconOwnerPolicy.TryUniformOwner(new[] { 2 }, out int singleOwner) && singleOwner == 2 &&
    HobilarTeamIconOwnerPolicy.TryUniformOwner(new[] { 3, 3, 3 }, out int groupOwner) && groupOwner == 3,
    "detail and same-owner group use the selected unit owner, not local owner");
Check(!HobilarTeamIconOwnerPolicy.TryUniformOwner(new[] { 2, 3 }, out _) &&
    !HobilarTeamIconOwnerPolicy.TryUniformOwner(new[] { 0 }, out _) &&
    !HobilarTeamIconOwnerPolicy.TryUniformOwner(Array.Empty<int>(), out _),
    "mixed, neutral, and empty groups retain native layout");

var groupNormal = new HobilarRgbaSurface(2, 1, new byte[]
{ 92, 85, 78, 255, 225, 225, 225, 255 }); // native stone plate, neutral rider cross
var groupHover = new HobilarRgbaSurface(2, 1, new byte[]
{ 112, 104, 96, 255, 245, 245, 245, 255 });
var groupMask = new HobilarRgbaSurface(2, 1, new byte[]
{ 0, 0, 0, 255, 255, 0, 0, 255 });
foreach (var team in new[]
{
    (name: "red", owner: 1, r: (byte)204, g: (byte)28, b: (byte)56),
    (name: "blue", owner: 2, r: (byte)15, g: (byte)146, b: (byte)212),
    (name: "yellow", owner: 4, r: (byte)255, g: (byte)210, b: (byte)35)
})
{
    var ownerPalette = new HobilarTeamIconPalette(team.owner, team.owner, team.r, team.g, team.b);
    var detail = HobilarTeamIconComposer.Compose(neutral, mask,
        ownerPalette.Red, ownerPalette.Green, ownerPalette.Blue);
    var normal = HobilarTeamIconComposer.Compose(groupNormal, groupMask,
        ownerPalette.Red, ownerPalette.Green, ownerPalette.Blue);
    var hover = HobilarTeamIconComposer.Compose(groupHover, groupMask,
        ownerPalette.Red, ownerPalette.Green, ownerPalette.Blue);
    Check(detail.Pixels[0] == team.r && detail.Pixels[1] == team.g &&
        detail.Pixels[2] == team.b, team.name + " selected detail takes its owner palette");
    Check(normal.Pixels.Take(4).SequenceEqual(groupNormal.Pixels.Take(4)) &&
        hover.Pixels.Take(4).SequenceEqual(groupHover.Pixels.Take(4)),
        team.name + " normal/hover preserve unmasked Knight stone plate");
    Check(normal.Pixels[4] == (225 * team.r + 127) / 255 &&
        hover.Pixels[4] == (245 * team.r + 127) / 255 &&
        normal.Pixels[7] == 255 && hover.Pixels[7] == 255,
        team.name + " normal/hover tint rider while retaining distinct lighting and alpha");
}

Console.WriteLine("PASS: typed UI; red/blue/yellow Barracks, selected detail and group art; mask/alpha, owner and remap gates.");
