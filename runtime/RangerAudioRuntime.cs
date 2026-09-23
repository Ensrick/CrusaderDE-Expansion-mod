using BepInEx.Logging;
using MonoMod.RuntimeDetour;
using PolyHook2.Managed;
using SHCDESE.API;
using SHCDESE.Interop;
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Reflection;
using System.Runtime.InteropServices;
using System.Security.Cryptography;
using System.Text.RegularExpressions;
using System.Threading;

namespace RangerPrototype
{
    /// <summary>
    /// Resolves original SC2 Ranger speech before the native asynchronous speech queue.
    /// No voice table or ordinary Archer sound is replaced. Unity consumes a short marker
    /// containing the already chosen clip, so later selection changes cannot change speakers.
    ///
    /// UNIT-05d: the same hooks serve every voiced variant through a per-variant bank
    /// (<see cref="VariantVoiceDefinition"/>): the Ranger on the Archer carrier and the SH2
    /// Hobilar on the Knight carrier. The Ranger bank is required and behaves exactly as before;
    /// any other bank is optional, and if it fails to load that unit keeps its carrier's voice.
    /// </summary>
    public sealed unsafe class RangerAudioRuntime : IDisposable
    {
        /// <summary>One variant's loaded voice bank. Registration data plus catalog state.</summary>
        private sealed class VoiceBank
        {
            internal VariantVoiceDefinition Def;
            internal eChimps Carrier;
            internal Func<int, bool> Owns;
            internal string Directory;
            internal RangerVoicePack Pack;
            internal readonly Dictionary<string, string> Clips = new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase);
            internal readonly Dictionary<string, string[]> Groups = new Dictionary<string, string[]>(StringComparer.OrdinalIgnoreCase);
            internal readonly Dictionary<string, int> Sequence = new Dictionary<string, int>(StringComparer.OrdinalIgnoreCase);
            internal readonly object CatalogLock = new object();
            internal DateTime LastRecruitBark = DateTime.MinValue;
            internal long Captured, Consumed;
        }
        [UnmanagedFunctionPointer(CallingConvention.Cdecl)]
        private delegate void SelectUnitDelegate(IntPtr manager, int player, int unit, int group);
        [UnmanagedFunctionPointer(CallingConvention.Cdecl)]
        private delegate void SpeechDelegate(IntPtr manager, int chimpType, int category, int target);
        [UnmanagedFunctionPointer(CallingConvention.Cdecl)]
        private delegate void QueueSpeechDelegate(IntPtr manager, IntPtr filename);
        private delegate void PlaySpeechDelegate(SFXManager manager, int channel, string fullpath,
            float volume, bool ignoreSpeechMuting, bool ignorePauseState);

        private readonly ManualLogSource log;
        private readonly Func<bool> enabled;
        private readonly bool silent;
        // UNIT-05d. The Ranger bank is required and always first; others come from AddVariant.
        private readonly VoiceBank ranger;
        private readonly List<VoiceBank> registered = new List<VoiceBank>();
        private VoiceBank[] banks = new VoiceBank[0];
        private readonly ThreadLocal<int> selectionScope = new ThreadLocal<int>(() => 0);
        private readonly ThreadLocal<int> speechScope = new ThreadLocal<int>(() => 0);
        private readonly ThreadLocal<VoiceBank> speechBank = new ThreadLocal<VoiceBank>(() => null);
        private X64ManagedFunctionDetour<SelectUnitDelegate> selectionHook;
        private X64ManagedFunctionDetour<SpeechDelegate> speechHook;
        private X64ManagedFunctionDetour<QueueSpeechDelegate> queueHook;
        private SelectUnitDelegate selectionCallback;
        private SpeechDelegate speechCallback;
        private QueueSpeechDelegate queueCallback;
        private Hook managedHook;
        private PlaySpeechDelegate managedCallback, originalPlaySpeech;
        // ASSET-01. MyAudioManager.LoadClip(string) is the single leaf loader for all speech:
        // everything above it resolves a path, and it turns that path into an AudioClip via
        // UnityWebRequestMultimedia. Hooking it - rather than duplicating PlaySpeech's channel,
        // volume, unit-speech, pause and music-fade logic - means the game keeps doing all of
        // that exactly as it does for its own units, and we only substitute the clip itself.
        private delegate System.Threading.Tasks.Task<UnityEngine.AudioClip> LoadClipDelegate(
            MyAudioManager manager, string path);
        private LoadClipDelegate loadClipCallback, originalLoadClip;
        private Hook loadClipHook;
        private readonly HashSet<string> warnedPackMiss = new HashSet<string>();
        private bool warnedPackFailure;
        private bool disposed, initialized;
        private long ordinaryCount;
        // AUDIO-03 diagnostics: bounded, Info-level, see RangerVoiceDiagnostics.
        private readonly RangerVoiceDiagnostics diag;
        private readonly ThreadLocal<RangerVoiceDiagnostics.VoiceEvent> speechEvent =
            new ThreadLocal<RangerVoiceDiagnostics.VoiceEvent>(() => null);
        private readonly ThreadLocal<int> queueCalls = new ThreadLocal<int>(() => 0);
        /// <summary>Ranger clip count (these counters are the Ranger's, as before UNIT-05d).</summary>
        public int ClipCount => ranger.Clips.Count;
        public long CapturedCount => Interlocked.Read(ref ranger.Captured);
        public long ConsumedCount => Interlocked.Read(ref ranger.Consumed);
        public long OrdinaryCount => Interlocked.Read(ref ordinaryCount);
        public string LastCapturedSource { get; private set; }
        public string LastCapturedClip { get; private set; }
        public int LastCapturedUnit { get; private set; }
        public string LastConsumedClip { get; private set; }

        public RangerAudioRuntime(ManualLogSource log, Func<int, bool> isRanger,
            Func<bool> enabled, string audioDirectory, bool silent = false, Func<string> context = null)
        {
            this.log = log ?? throw new ArgumentNullException(nameof(log));
            if (isRanger == null) throw new ArgumentNullException(nameof(isRanger));
            this.enabled = enabled ?? throw new ArgumentNullException(nameof(enabled));
            ranger = new VoiceBank
            {
                Def = VariantVoiceTable.Ranger(RecruitClip), Carrier = eChimps.CHIMP_TYPE_ARCHER,
                Owns = isRanger, Directory = Path.GetFullPath(audioDirectory),
            };
            registered.Add(ranger);
            // Automated tests resolve/log routes without creating an audible source.
            this.silent = silent || UnityEngine.Application.isBatchMode;
            diag = new RangerVoiceDiagnostics(log, this.silent, context);
        }

        /// <summary>
        /// UNIT-05d. Registers another voiced variant before <see cref="Initialize"/>. Its bank is
        /// optional: a missing or bad pack logs an error and leaves that unit on its carrier's voice.
        /// </summary>
        public void AddVariant(VariantVoiceDefinition definition, eChimps carrier, Func<int, bool> owns, string audioDirectory)
        {
            if (initialized) throw new InvalidOperationException("Voice variants must be registered before Initialize.");
            if (definition == null) throw new ArgumentNullException(nameof(definition));
            if (owns == null) throw new ArgumentNullException(nameof(owns));
            foreach (VoiceBank existing in registered)
            {
                if (string.Equals(existing.Def.VariantKey, definition.VariantKey, StringComparison.OrdinalIgnoreCase)) return;
                if (existing.Def.SpeechMarker == definition.SpeechMarker || existing.Def.PackPathPrefix == definition.PackPathPrefix)
                    throw new InvalidOperationException("Voice marker collision: " + definition.VariantKey);
            }
            registered.Add(new VoiceBank
            {
                Def = definition, Carrier = carrier, Owns = owns, Directory = Path.GetFullPath(audioDirectory),
            });
        }

        /// <summary>AUDIO-03. Main-thread tick: context changes, the playback watchdog, counters.</summary>
        public void Tick()
        {
            if (disposed || !initialized) return;
            try { diag.Tick(); }
            catch (Exception error) { log.LogWarning("RANGER_VOICE_DIAG tick failed: " + error.Message); }
        }

        public void Initialize(IntPtr libraryHandle, ReadOnlySpan<byte> originalMappedImage)
        {
            if (disposed) throw new ObjectDisposedException(nameof(RangerAudioRuntime));
            if (initialized) return;
            // The Ranger bank is required, exactly as before: a failure here aborts Initialize.
            LoadBank(ranger);
            var loaded = new List<VoiceBank> { ranger };
            foreach (VoiceBank bank in registered)
            {
                if (bank == ranger) continue;
                try { LoadBank(bank); loaded.Add(bank); }
                catch (Exception error)
                {
                    bank.Pack?.Dispose();
                    bank.Pack = null;
                    log.LogError($"{bank.Def.DisplayName} voices unavailable; it keeps the native {bank.Def.CarrierLabel} voice: {error.Message}");
                }
            }
            banks = loaded.ToArray();

            // Audited CrusaderDE.dll FBCB93195FC7EFCA9BDAC5204852EFDD76F9818F59A6711750D77C9CEF2831E2.
            // First256 guards include the complete entry-point ABI even where pdata splits a function.
            Guard(libraryHandle, originalMappedImage, 0x3BC0, "6d8dcc0feeea4620711bfa47ac689ff4fb45e5d1e215212e51f36ec43482c372", "40535556574883ec78488b05d8473300");
            Guard(libraryHandle, originalMappedImage, 0xEDF0, "4803d4192539ad72de6d1a35bd0a93b36bacbe51788c4da213c0cd6d2e808fbd", "48895c2408574883ec2083792800488b");
            Guard(libraryHandle, originalMappedImage, 0x1918A0, "6ec891ad1af9a3c223782e12db0e7108821028b004511d542fba0c03c96527ab", "48895c240848896c2410488974241848");
            try
            {
                var method = typeof(SFXManager).GetMethod("playSpeech", BindingFlags.Public | BindingFlags.Instance,
                    null, new[] { typeof(int), typeof(string), typeof(float), typeof(bool), typeof(bool) }, null);
                if (method == null) throw new MissingMethodException("SFXManager.playSpeech");
                managedCallback = PlaySpeech;
                managedHook = new Hook(method, managedCallback);
                originalPlaySpeech = managedHook.GenerateTrampoline<PlaySpeechDelegate>();
                if (banks.Any(bank => bank.Pack != null))
                {
                    // Leaf loader, private instance method on MyAudioManager returning Task<AudioClip>.
                    var loader = typeof(MyAudioManager).GetMethod("LoadClip",
                        BindingFlags.NonPublic | BindingFlags.Instance, null, new[] { typeof(string) }, null);
                    if (loader == null) throw new MissingMethodException("MyAudioManager.LoadClip(string)");
                    loadClipCallback = LoadClipDetour;
                    loadClipHook = new Hook(loader, loadClipCallback);
                    originalLoadClip = loadClipHook.GenerateTrampoline<LoadClipDelegate>();
                }
                queueCallback = QueueSpeech;
                speechCallback = GenerateSpeech;
                selectionCallback = SelectUnit;
                ulong imageBase = unchecked((ulong)libraryHandle.ToInt64());
                queueHook = new X64ManagedFunctionDetour<QueueSpeechDelegate>(imageBase + 0xEDF0, queueCallback, true);
                speechHook = new X64ManagedFunctionDetour<SpeechDelegate>(imageBase + 0x3BC0, speechCallback, true);
                selectionHook = new X64ManagedFunctionDetour<SelectUnitDelegate>(imageBase + 0x1918A0, selectionCallback, true);
                if (queueHook.Trampoline == null || speechHook.Trampoline == null || selectionHook.Trampoline == null ||
                    !queueHook.IsHooked() || !speechHook.IsHooked() || !selectionHook.IsHooked())
                    throw new InvalidOperationException("Ranger speech trampoline unavailable.");
                initialized = true;
                log.LogInfo($"Ranger speech ready: {ranger.Clips.Count} original SC2 clips, native identity capture, queued private markers; silent={this.silent}.");
                foreach (VoiceBank bank in banks)
                {
                    if (bank == ranger) continue;
                    string routes = string.Join(", ", bank.Def.EventMap.Select(pair => pair.Key + "->" + pair.Value +
                        "(" + (bank.Groups.TryGetValue(pair.Value, out string[] choices) ? choices.Length : 0) + ")"));
                    log.LogInfo($"{bank.Def.Label.ToUpperInvariant()}_VOICE_READY variant={bank.Def.VariantKey} carrier={bank.Carrier} " +
                        $"clips={bank.Clips.Count} pack={bank.Def.PackFile} carrierToDonor=[{routes}] recruitClip={bank.Def.RecruitClip} silent={this.silent}.");
                }
            }
            catch { Dispose(); throw; }
        }

        /// <summary>
        /// ASSET-01 / UNIT-05d. Loads one variant's clips: the packed container first (one file, no
        /// playable audio on disk, nothing written at runtime). Only the Ranger keeps the loose-clip
        /// fallback, so an older install, or a broken container, leaves it audible rather than silent.
        /// </summary>
        private void LoadBank(VoiceBank bank)
        {
            VariantVoiceDefinition def = bank.Def;
            Regex clipName = def.ClipName;
            string packPath = Path.Combine(bank.Directory, def.PackFile);
            bank.Pack = RangerVoicePack.TryLoad(packPath, log.LogWarning, def.PackPathPrefix, def.DisplayName,
                def.AllowLooseFallback ? "falling back to loose clips if present" : "no loose fallback; the carrier voice remains");
            if (bank.Pack != null)
            {
                foreach (string name in bank.Pack.Names)
                {
                    if (!clipName.IsMatch(name)) continue;
                    bank.Clips.Add(name, bank.Pack.MarkerFor(name));
                }
                log.LogInfo(def.DisplayName + " voices: packed container, " + bank.Clips.Count +
                            " clips held in memory only; no audio file on disk.");
            }
            else if (def.AllowLooseFallback)
            {
                foreach (string path in System.IO.Directory.GetFiles(bank.Directory, def.DonorPrefix + "*.wav"))
                {
                    string name = Path.GetFileName(path);
                    if (!clipName.IsMatch(name)) continue;
                    using (var reader = new BinaryReader(File.OpenRead(path)))
                    {
                        if (reader.BaseStream.Length < 44 || reader.ReadUInt32() != 0x46464952)
                            throw new InvalidDataException("Invalid " + def.DisplayName + " WAV: " + name);
                        reader.BaseStream.Position = 8;
                        if (reader.ReadUInt32() != 0x45564157) throw new InvalidDataException("Invalid " + def.DisplayName + " WAVE: " + name);
                    }
                    bank.Clips.Add(name, path);
                }
                log.LogWarning(def.DisplayName + " voices: no packed container found; using loose .wav files.");
            }
            else throw new FileNotFoundException("No readable " + def.PackFile + " at " + packPath);
            if (bank.Clips.Count != def.ExpectedClips)
                throw new InvalidDataException("Expected " + def.ExpectedDescription + "; found " + bank.Clips.Count);
            foreach (var group in bank.Clips.Keys.GroupBy(name => VariantVoiceDefinition.EventKey(name, def.DonorPrefix), StringComparer.OrdinalIgnoreCase))
                bank.Groups.Add(group.Key, group.OrderBy(name => name, StringComparer.OrdinalIgnoreCase).ToArray());
            if (!bank.Clips.ContainsKey(def.RecruitClip))
                log.LogWarning($"{def.DisplayName} hire voice {def.RecruitClip} is not in {def.PackFile}; no hire line will play.");
        }

        /// <summary>Ranger catalog lookup. Only the documented ATKH generic-attack alias crosses event names.</summary>
        public bool TryResolveVoice(string carrierFilename, out string donorBasename) =>
            TryResolveVoice(ranger, carrierFilename, out donorBasename);

        /// <summary>
        /// Catalog lookup through the variant's event map. Ranger: SC2 Ranger has no ATKH recording
        /// (DE's ranged attack-here acknowledgement), so its real generic attack response answers - an
        /// intentional semantic approximation, not a source-identical event. Hobilar: the closed
        /// VariantVoiceTable.HobilarKnightEvents table. Cycles each donor event's clips in name order.
        /// </summary>
        private static bool TryResolveVoice(VoiceBank bank, string carrierFilename, out string donorBasename)
        {
            donorBasename = null;
            if (string.IsNullOrEmpty(carrierFilename)) return false;
            string key = bank.Def.DonorEventFor(carrierFilename);
            if (key == null || !bank.Groups.TryGetValue(key, out string[] choices)) return false;
            lock (bank.CatalogLock)
            {
                bank.Sequence.TryGetValue(key, out int index);
                donorBasename = choices[index % choices.Length];
                bank.Sequence[key] = (index + 1) % choices.Length;
            }
            return true;
        }

        /// <summary>
        /// The exact clip played when a Ranger is hired: **"This war is never over."**, which the
        /// user identified by ear as `Ranger_S6.wav`.
        ///
        /// Deliberately one named file, not an event family. SC2's Ranger bank defines 27 events
        /// (milspeech.txt 484-510) and has **no recruit event at all**, so there is nothing to
        /// cycle and guessing a family produced two wrong lines already: CHEER (a cheer, not an
        /// acknowledgement) and then the S family, which would only land on this line 1 time in 10.
        ///
        /// Note S6 also belongs to the selection family DE uses, so the same line can occasionally
        /// be heard when clicking a Ranger. That is inherent to reusing a donor clip and is not a
        /// fault. Change this constant to retune.
        /// </summary>
        private const string RecruitClip = "Ranger_S6.wav";
        /// <summary>Speech channel for the hire bark. MyAudioManager has exactly two (1 and 2).</summary>
        private const int RecruitChannel = 2;
        private const double RecruitDebounceSeconds = 1.25;

        /// <summary>
        /// Play the Ranger's "just hired" line. DE plays no Archer voice on recruitment at all,
        /// so this is additive rather than a substitution, and there is no native call to hook.
        ///
        /// Deliberately passes force:false, so MyAudioManager skips the call outright when that
        /// speech channel is already busy: a hire bark must never cut off a selection or order
        /// acknowledgement, and hiring several at once must not stack voices. The debounce is
        /// only to stop log spam from a burst.
        /// </summary>
        public bool PlayRecruitAcknowledgement() => PlayRecruitAcknowledgement(ranger);

        /// <summary>
        /// UNIT-05q. The same hire line for another voiced variant (Hobilar: its configured
        /// Cavalry_*.wav), with the Ranger's channel, force:false and per-variant debounce.
        /// Returns false when the variant has no loaded voice bank.
        /// </summary>
        public bool PlayRecruitAcknowledgement(string variantKey)
        {
            if (disposed || !initialized) return false;
            foreach (VoiceBank bank in banks)
                if (string.Equals(bank.Def.VariantKey, variantKey, StringComparison.OrdinalIgnoreCase))
                    return PlayRecruitAcknowledgement(bank);
            return false;
        }

        private bool PlayRecruitAcknowledgement(VoiceBank bank)
        {
            if (disposed || !initialized) return false;
            VariantVoiceDefinition def = bank.Def;
            if (silent)
            {
                // Batch mode never auditions clips, but log that the recruiter's event reached the
                // voice pack - otherwise a headless run proves only that this compiles.
                log.LogInfo(def.RecruitLogTag + " suppressed: batch mode is silent; recruitment event " +
                    "reached the voice pack and would have played " + def.RecruitClip + ".");
                return false;
            }
            try
            {
                if (!enabled() || GameNetworkAPI.IsMultiplayerGame()) return false;
                DateTime now = DateTime.UtcNow;
                if ((now - bank.LastRecruitBark).TotalSeconds < RecruitDebounceSeconds) return false;
                if (!bank.Clips.TryGetValue(def.RecruitClip, out string path))
                {
                    log.LogWarning(def.DisplayName + " hire voice missing from the installed pack: " + def.RecruitClip);
                    return false;
                }
                bank.LastRecruitBark = now;
                MyAudioManager.Instance.PlaySpeech(RecruitChannel, "*", path, false, true, false, false);
                log.LogInfo($"{def.RecruitLogTag}: clip={def.RecruitClip} channel={RecruitChannel} " +
                    "(skipped by the audio manager if that channel is busy).");
                return true;
            }
            catch (Exception error)
            {
                log.LogWarning(def.DisplayName + " hire voice failed: " + error.Message);
                return false;
            }
        }

        private void SelectUnit(IntPtr manager, int player, int unit, int group)
        {
            int previous = selectionScope.Value;
            selectionScope.Value = unit;
            try { if (!disposed && unit > 0) diag.OnSelect(unit, player, VariantOf(unit)?.Def.Label); }
            catch (Exception error) { log.LogDebug("Ranger selection diagnostics unavailable: " + error.Message); }
            try { selectionHook.Trampoline(manager, player, unit, group); }
            finally { selectionScope.Value = previous; }
        }

        /// <summary>The voiced variant that owns a unit, or null for an ordinary unit.</summary>
        private VoiceBank VariantOf(int unit)
        {
            foreach (VoiceBank bank in banks) if (bank.Owns(unit)) return bank;
            return null;
        }

        /// <summary>
        /// The speaking unit for native speech of one carrier type. A unit being clicked (native
        /// SelectUnit, which speaks with the clicked unit's own type) wins; otherwise the first
        /// selected, alive, local unit OF THAT CARRIER in ascending ID order. UNIT-05d: before this,
        /// only the Archer carrier was scanned; the Knight carrier (Hobilar) now gets its own scan,
        /// so in a mixed Ranger/Hobilar/Knight/Archer selection each native speech call is resolved
        /// among units of the type native actually chose to speak as.
        /// </summary>
        private int SelectedSpeaker(eChimps carrier)
        {
            if (selectionScope.Value > 0) return selectionScope.Value;
            int player = GamePlayerManagerAPI.Instance.GetLocalPlayerId();
            Span<GameUnit> units = GameUnitManagerAPI.Instance.GetUnitsAsSpan();
            for (int index = 0; index < units.Length; index++)
            {
                ref GameUnit unit = ref units[index];
                // Match native18D460's first selected Archer order anchor (IDs ascend from1).
                // The owner check is a native WORD at0x92, not just the exposed low byte.
                if ((int)unit.r_AliveState == 2 && unit.r_UnitChimp == carrier &&
                    (ushort)unit.r_UnitSelected != 0 && (ushort)unit.N0000019A == 0 &&
                    (unit.r_ControllableForPlayerId | (unit.N00000569 << 8)) == player)
                    return index + 1;
            }
            return 0;
        }

        /// <summary>AUDIO-03. One unit's speaker-relevant fields for a decision line.</summary>
        private string DescribeUnit(int id)
        {
            if (id <= 0) return "unit=none";
            Span<GameUnit> units = GameUnitManagerAPI.Instance.GetUnitsAsSpan();
            if (id > units.Length) return "unit=" + id + " out-of-range";
            ref GameUnit unit = ref units[id - 1];
            return $"unit={id} owner={(unit.r_ControllableForPlayerId | (unit.N00000569 << 8))} alive={(int)unit.r_AliveState} " +
                $"chimp={unit.r_UnitChimp} selected={(ushort)unit.r_UnitSelected} n19A={(ushort)unit.N0000019A} global={unit.r_GlobalId}";
        }

        /// <summary>
        /// AUDIO-03. Every selected alive unit of the carrier regardless of owner (first 6), so a
        /// decision that found no local speaker shows whether ownership was the reason (editor
        /// player switching, editor-owned units). UNIT-05d: per carrier; each unit is tagged with
        /// every variant riding that carrier (Archer: "ranger=", Knight: "hobilar=").
        /// </summary>
        private string DescribeSelected(eChimps carrier, VoiceBank[] carrierBanks)
        {
            var parts = new List<string>();
            int total = 0;
            Span<GameUnit> units = GameUnitManagerAPI.Instance.GetUnitsAsSpan();
            for (int index = 0; index < units.Length; index++)
            {
                ref GameUnit unit = ref units[index];
                if ((int)unit.r_AliveState != 2 || unit.r_UnitChimp != carrier || (ushort)unit.r_UnitSelected == 0) continue;
                if (++total > 6) continue;
                string tags = string.Concat(carrierBanks.Select(bank => "/" + bank.Def.Label + "=" + bank.Owns(index + 1)));
                parts.Add($"{index + 1}/owner={(unit.r_ControllableForPlayerId | (unit.N00000569 << 8))}/n19A={(ushort)unit.N0000019A}{tags}");
            }
            return total == 0 ? "none" : string.Join(" ", parts) + (total > 6 ? $" (+{total - 6} more)" : "");
        }

        /// <summary>Voiced banks riding a native carrier type, or null when none does.</summary>
        private VoiceBank[] BanksFor(int chimpType)
        {
            VoiceBank[] found = null;
            foreach (VoiceBank bank in banks)
            {
                if ((int)bank.Carrier != chimpType) continue;
                found = found == null ? new[] { bank } : found.Concat(new[] { bank }).ToArray();
            }
            return found;
        }

        private void GenerateSpeech(IntPtr manager, int chimpType, int category, int target)
        {
            int previous = speechScope.Value;
            var previousBank = speechBank.Value;
            var previousEvent = speechEvent.Value;
            speechScope.Value = 0;
            speechBank.Value = null;
            speechEvent.Value = null;
            // UNIT-05d: every voiced carrier (Archer for the Ranger, Knight for the Hobilar) takes
            // this path; any other carrier passes straight through as before.
            VoiceBank[] carrierBanks = disposed ? null : BanksFor(chimpType);
            string carrierLabel = carrierBanks?[0].Def.CarrierLabel;
            RangerVoiceDiagnostics.VoiceEvent tracked = null;
            try
            {
                // Same gate and resolution as before AUDIO-03; the reason is only recorded.
                if (!disposed && carrierBanks != null)
                {
                    eChimps carrier = carrierBanks[0].Carrier;
                    bool on = enabled(), multiplayer = GameNetworkAPI.IsMultiplayerGame();
                    int scope = selectionScope.Value, speaker = 0;
                    VoiceBank variant = null;
                    if (on && !multiplayer)
                    {
                        speaker = SelectedSpeaker(carrier);
                        if (speaker > 0)
                            foreach (VoiceBank bank in carrierBanks)
                                if (bank.Owns(speaker)) { variant = bank; break; }
                        if (variant != null) { speechScope.Value = speaker; speechBank.Value = variant; }
                    }
                    string reason = !on ? "disabled" : multiplayer ? "multiplayer"
                        : speaker <= 0 ? "no-selected-local-" + carrierLabel
                        : variant == null ? "speaker-not-" + string.Join("-or-", carrierBanks.Select(bank => bank.Def.Label))
                        : variant.Def.Label;
                    int localPlayer = -1;
                    try { localPlayer = GamePlayerManagerAPI.Instance.GetLocalPlayerId(); } catch { }
                    tracked = diag.OnDecision(carrierLabel, category, target, scope, speaker, localPlayer, reason, variant != null,
                        DescribeUnit(speaker), variant != null ? "-" : DescribeSelected(carrier, carrierBanks));
                    speechEvent.Value = tracked;
                }
            }
            catch (Exception error) { log.LogWarning("Ranger speech identity unavailable: " + error.Message); }
            int queuedBefore = queueCalls.Value;
            try { speechHook.Trampoline(manager, chimpType, category, target); }
            finally
            {
                speechScope.Value = previous;
                speechBank.Value = previousBank;
                speechEvent.Value = previousEvent;
                try { if (carrierBanks != null && !disposed) diag.OnDecisionReturned(tracked, carrierLabel, queueCalls.Value != queuedBefore); }
                catch (Exception error) { log.LogDebug("Ranger speech diagnostics unavailable: " + error.Message); }
            }
        }

        private void QueueSpeech(IntPtr manager, IntPtr filename)
        {
            IntPtr marker = IntPtr.Zero;
            queueCalls.Value++;
            var tracked = speechEvent.Value;
            try
            {
                int speaker = speechScope.Value;
                VoiceBank bank = speechBank.Value;
                if (bank == null) speaker = 0;
                if (!disposed && speaker > 0 && filename == IntPtr.Zero) diag.OnQueue(tracked, null, null, "null-filename");
                if (!disposed && speaker > 0 && filename != IntPtr.Zero)
                {
                    string source = Marshal.PtrToStringAnsi(filename);
                    if (!TryResolveVoice(bank, source, out string donor)) diag.OnQueue(tracked, source, null, "unmapped-source");
                    else
                    {
                        string queued = bank.Def.SpeechMarker + donor;
                        if (queued.Length >= 80) throw new InvalidDataException(bank.Def.DisplayName + " speech marker exceeds the private bound.");
                        marker = Marshal.StringToHGlobalAnsi(queued);
                        if (bank == ranger)
                        {
                            LastCapturedSource = source;
                            LastCapturedClip = donor;
                            LastCapturedUnit = speaker;
                        }
                        Interlocked.Increment(ref bank.Captured);
                        log.LogDebug($"{bank.Def.DisplayName} speech captured: unit={speaker} source={source} clip={donor}");
                        diag.OnQueue(tracked, source, donor, "captured");
                    }
                }
            }
            catch (Exception error) { log.LogWarning("Ranger speech capture unavailable: " + error.Message); }
            try { queueHook.Trampoline(manager, marker == IntPtr.Zero ? filename : marker); }
            finally { if (marker != IntPtr.Zero) Marshal.FreeHGlobal(marker); }
        }

        /// <summary>
        /// ASSET-01. Returns a Ranger clip built in memory when the path is one of our markers, and
        /// otherwise hands straight back to the game. Completing synchronously is fine: the caller
        /// awaits a Task, and a finished one simply resumes immediately - the engine's own path
        /// awaits a web request only because it is reading a file.
        /// </summary>
        private System.Threading.Tasks.Task<UnityEngine.AudioClip> LoadClipDetour(
            MyAudioManager manager, string path)
        {
            try
            {
                foreach (VoiceBank bank in banks)
                {
                    RangerVoicePack pack = bank.Pack;
                    string name = pack?.NameFromMarker(path);
                    if (name == null) continue;
                    UnityEngine.AudioClip clip = pack.GetClip(name, out string cacheState);
                    try { diag.OnLoad(name, clip, cacheState); }
                    catch (Exception error) { log.LogDebug("Ranger load diagnostics unavailable: " + error.Message); }
                    if (clip != null)
                        return System.Threading.Tasks.Task.FromResult(clip);
                    if (warnedPackMiss.Add(name))
                        log.LogWarning(bank.Def.DisplayName + " voice clip " + name + " is not in the container.");
                    return System.Threading.Tasks.Task.FromResult<UnityEngine.AudioClip>(null);
                }
            }
            catch (Exception error)
            {
                if (!warnedPackFailure)
                {
                    warnedPackFailure = true;
                    log.LogError("Ranger voice pack playback failed; the line is skipped: " + error);
                }
                return System.Threading.Tasks.Task.FromResult<UnityEngine.AudioClip>(null);
            }
            return originalLoadClip(manager, path);
        }

        private void PlaySpeech(SFXManager manager, int channel, string fullpath, float volume,
            bool ignoreSpeechMuting, bool ignorePauseState)
        {
            VoiceBank bank = null;
            if (fullpath != null)
                foreach (VoiceBank candidate in banks)
                    if (fullpath.StartsWith(candidate.Def.SpeechMarker, StringComparison.Ordinal)) { bank = candidate; break; }
            if (bank != null)
            {
                string basename = fullpath.Substring(bank.Def.SpeechMarker.Length);
                if (!bank.Clips.TryGetValue(basename, out string path))
                { log.LogWarning("Unknown private " + bank.Def.DisplayName + " voice marker: " + basename); return; }
                if (bank == ranger) LastConsumedClip = basename;
                Interlocked.Increment(ref bank.Consumed);
                log.LogDebug($"{bank.Def.DisplayName} speech consumed: channel={channel} clip={basename} silent={silent}");
                RangerVoiceDiagnostics.VoiceEvent tracked = null;
                try { tracked = diag.OnConsume(channel, basename); }
                catch (Exception error) { log.LogDebug("Ranger consume diagnostics unavailable: " + error.Message); }
                Exception failure = null;
                try
                {
                    if (!silent)
                        MyAudioManager.Instance.PlaySpeech(channel, "*", path, true, true, ignoreSpeechMuting, ignorePauseState);
                }
                catch (Exception error) { failure = error; }
                try { diag.AfterPlay(tracked, silent, failure); }
                catch (Exception error) { log.LogDebug("Ranger playback diagnostics unavailable: " + error.Message); }
                if (failure != null) throw failure;
                return;
            }
            Interlocked.Increment(ref ordinaryCount);
            // The test fixture also exercises ordinary selections. Keep those tests silent;
            // normal interactive sessions always retain the original playback call below.
            if (silent) return;
            originalPlaySpeech(manager, channel, fullpath, volume, ignoreSpeechMuting, ignorePauseState);
        }

        private static void Guard(IntPtr handle, ReadOnlySpan<byte> image, int rva, string expected, string prologueHex)
        {
            if (handle == IntPtr.Zero || image.Length < rva + 256) throw new InvalidOperationException("Missing Ranger audio native image.");
            string actual;
            using (SHA256 sha = SHA256.Create()) actual = BitConverter.ToString(sha.ComputeHash(image.Slice(rva, 256).ToArray())).Replace("-", "").ToLowerInvariant();
            if (actual != expected) throw new InvalidOperationException("Ranger audio native fingerprint differs at " + rva.ToString("X") + ": " + actual);
            byte[] prologue = Enumerable.Range(0, prologueHex.Length / 2).Select(i => Convert.ToByte(prologueHex.Substring(i * 2, 2), 16)).ToArray();
            byte[] live = new byte[prologue.Length];
            Marshal.Copy(IntPtr.Add(handle, rva), live, 0, live.Length);
            if (!live.SequenceEqual(prologue)) throw new InvalidOperationException("Another hook changed Ranger audio entry point " + rva.ToString("X"));
        }

        public void Dispose()
        {
            if (disposed) return;
            disposed = true;
            try { diag?.LogStats(); } catch { }
            selectionHook?.Dispose();
            speechHook?.Dispose();
            queueHook?.Dispose();
            managedHook?.Dispose();
            // ASSET-01. Release the leaf-loader hook before the pack, so no in-flight detour can
            // reach a disposed container, and destroy the built AudioClips rather than leaking them.
            loadClipHook?.Dispose();
            foreach (VoiceBank bank in registered) bank.Pack?.Dispose();
            // Delegates remain rooted until the owner releases this disposed helper.
            log.LogInfo($"Ranger speech stopped: captured={CapturedCount}, consumed={ConsumedCount}, ordinary={OrdinaryCount}.");
            foreach (VoiceBank bank in banks)
                if (bank != ranger)
                    log.LogInfo($"{bank.Def.DisplayName} speech stopped: captured={Interlocked.Read(ref bank.Captured)}, consumed={Interlocked.Read(ref bank.Consumed)}.");
        }
    }
}
