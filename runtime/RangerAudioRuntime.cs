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
    /// </summary>
    public sealed unsafe class RangerAudioRuntime : IDisposable
    {
        private const string Marker = "ranger:";
        [UnmanagedFunctionPointer(CallingConvention.Cdecl)]
        private delegate void SelectUnitDelegate(IntPtr manager, int player, int unit, int group);
        [UnmanagedFunctionPointer(CallingConvention.Cdecl)]
        private delegate void SpeechDelegate(IntPtr manager, int chimpType, int category, int target);
        [UnmanagedFunctionPointer(CallingConvention.Cdecl)]
        private delegate void QueueSpeechDelegate(IntPtr manager, IntPtr filename);
        private delegate void PlaySpeechDelegate(SFXManager manager, int channel, string fullpath,
            float volume, bool ignoreSpeechMuting, bool ignorePauseState);

        private readonly ManualLogSource log;
        private readonly Func<int, bool> isRanger;
        private readonly Func<bool> enabled;
        private readonly string directory;
        private readonly bool silent;
        private readonly Dictionary<string, string> clips = new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase);
        private readonly Dictionary<string, string[]> groups = new Dictionary<string, string[]>(StringComparer.OrdinalIgnoreCase);
        private readonly Dictionary<string, int> sequence = new Dictionary<string, int>(StringComparer.OrdinalIgnoreCase);
        private readonly object catalogLock = new object();
        private readonly ThreadLocal<int> selectionScope = new ThreadLocal<int>(() => 0);
        private readonly ThreadLocal<int> speechScope = new ThreadLocal<int>(() => 0);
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
        private RangerVoicePack pack;
        private readonly HashSet<string> warnedPackMiss = new HashSet<string>();
        private bool warnedPackFailure;
        private bool disposed, initialized;
        private long capturedCount, consumedCount, ordinaryCount;
        // AUDIO-03 diagnostics: bounded, Info-level, see RangerVoiceDiagnostics.
        private readonly RangerVoiceDiagnostics diag;
        private readonly ThreadLocal<RangerVoiceDiagnostics.VoiceEvent> speechEvent =
            new ThreadLocal<RangerVoiceDiagnostics.VoiceEvent>(() => null);
        private readonly ThreadLocal<int> queueCalls = new ThreadLocal<int>(() => 0);
        public int ClipCount => clips.Count;
        public long CapturedCount => Interlocked.Read(ref capturedCount);
        public long ConsumedCount => Interlocked.Read(ref consumedCount);
        public long OrdinaryCount => Interlocked.Read(ref ordinaryCount);
        public string LastCapturedSource { get; private set; }
        public string LastCapturedClip { get; private set; }
        public int LastCapturedUnit { get; private set; }
        public string LastConsumedClip { get; private set; }

        public RangerAudioRuntime(ManualLogSource log, Func<int, bool> isRanger,
            Func<bool> enabled, string audioDirectory, bool silent = false, Func<string> context = null)
        {
            this.log = log ?? throw new ArgumentNullException(nameof(log));
            this.isRanger = isRanger ?? throw new ArgumentNullException(nameof(isRanger));
            this.enabled = enabled ?? throw new ArgumentNullException(nameof(enabled));
            directory = Path.GetFullPath(audioDirectory);
            // Automated tests resolve/log routes without creating an audible source.
            this.silent = silent || UnityEngine.Application.isBatchMode;
            diag = new RangerVoiceDiagnostics(log, this.silent, context);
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
            // ASSET-01. Prefer the packed container: one file, no playable audio on disk, nothing
            // written at runtime. Loose clips remain a fallback so an older install, or a broken
            // container, leaves the Ranger audible rather than silent.
            pack = RangerVoicePack.TryLoad(Path.Combine(directory, "RangerVoices.dat"), log.LogWarning);
            if (pack != null)
            {
                foreach (string name in pack.Names)
                {
                    if (!Regex.IsMatch(name, @"^Ranger_[A-Za-z_]+[0-9]*\.wav$", RegexOptions.IgnoreCase)) continue;
                    clips.Add(name, RangerVoicePack.MarkerFor(name));
                }
                log.LogInfo("Ranger voices: packed container, " + clips.Count +
                            " clips held in memory only; no audio file on disk.");
            }
            else
            {
                foreach (string path in Directory.GetFiles(directory, "Ranger_*.wav"))
                {
                    string name = Path.GetFileName(path);
                    if (!Regex.IsMatch(name, @"^Ranger_[A-Za-z_]+[0-9]*\.wav$", RegexOptions.IgnoreCase)) continue;
                    using (var reader = new BinaryReader(File.OpenRead(path)))
                    {
                        if (reader.BaseStream.Length < 44 || reader.ReadUInt32() != 0x46464952)
                            throw new InvalidDataException("Invalid Ranger WAV: " + name);
                        reader.BaseStream.Position = 8;
                        if (reader.ReadUInt32() != 0x45564157) throw new InvalidDataException("Invalid Ranger WAVE: " + name);
                    }
                    clips.Add(name, path);
                }
                log.LogWarning("Ranger voices: no packed container found; using loose .wav files.");
            }
            if (clips.Count != 65) throw new InvalidDataException("Expected the 65 original SC2 English Ranger clips; found " + clips.Count);
            foreach (var group in clips.Keys.GroupBy(name => EventKey(name, "Ranger_"), StringComparer.OrdinalIgnoreCase))
                groups.Add(group.Key, group.OrderBy(name => name, StringComparer.OrdinalIgnoreCase).ToArray());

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
                if (pack != null)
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
                log.LogInfo($"Ranger speech ready: {clips.Count} original SC2 clips, native identity capture, queued private markers; silent={this.silent}.");
            }
            catch { Dispose(); throw; }
        }

        private static string EventKey(string name, string prefix)
        {
            string basename = Path.GetFileNameWithoutExtension(name.Replace('\\', '/'));
            if (!basename.StartsWith(prefix, StringComparison.OrdinalIgnoreCase)) return null;
            return Regex.Replace(basename.Substring(prefix.Length), "[0-9]+$", "").ToUpperInvariant();
        }

        /// <summary>Catalog lookup. Only the documented ATKH generic-attack alias crosses event names.</summary>
        public bool TryResolveVoice(string carrierFilename, out string donorBasename)
        {
            donorBasename = null;
            if (string.IsNullOrEmpty(carrierFilename)) return false;
            string key = EventKey(carrierFilename, "Arch_");
            // SC2 Ranger has no ATKH recording (DE's ranged attack-here acknowledgement).
            // Use its real generic attack response instead of briefly reverting to Archer.
            // This is an intentional semantic approximation, not a source-identical event.
            if (key == "ATKH") key = "ATKM";
            if (key == null || !groups.TryGetValue(key, out string[] choices)) return false;
            lock (catalogLock)
            {
                sequence.TryGetValue(key, out int index);
                donorBasename = choices[index % choices.Length];
                sequence[key] = (index + 1) % choices.Length;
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
        private DateTime lastRecruitBark = DateTime.MinValue;

        /// <summary>
        /// Play the Ranger's "just hired" line. DE plays no Archer voice on recruitment at all,
        /// so this is additive rather than a substitution, and there is no native call to hook.
        ///
        /// Deliberately passes force:false, so MyAudioManager skips the call outright when that
        /// speech channel is already busy: a hire bark must never cut off a selection or order
        /// acknowledgement, and hiring several at once must not stack voices. The debounce is
        /// only to stop log spam from a burst.
        /// </summary>
        public bool PlayRecruitAcknowledgement()
        {
            if (disposed || !initialized) return false;
            if (silent)
            {
                // Batch mode never auditions clips, but log that the recruiter's event reached the
                // voice pack - otherwise a headless run proves only that this compiles.
                log.LogInfo("RANGER_HIRE_VOICE suppressed: batch mode is silent; recruitment event " +
                    "reached the voice pack and would have played " + RecruitClip + ".");
                return false;
            }
            try
            {
                if (!enabled() || GameNetworkAPI.IsMultiplayerGame()) return false;
                DateTime now = DateTime.UtcNow;
                if ((now - lastRecruitBark).TotalSeconds < RecruitDebounceSeconds) return false;
                if (!clips.TryGetValue(RecruitClip, out string path))
                {
                    log.LogWarning("Ranger hire voice missing from the installed pack: " + RecruitClip);
                    return false;
                }
                lastRecruitBark = now;
                MyAudioManager.Instance.PlaySpeech(RecruitChannel, "*", path, false, true, false, false);
                log.LogInfo($"RANGER_HIRE_VOICE: clip={RecruitClip} channel={RecruitChannel} " +
                    "(skipped by the audio manager if that channel is busy).");
                return true;
            }
            catch (Exception error)
            {
                log.LogWarning("Ranger hire voice failed: " + error.Message);
                return false;
            }
        }

        private void SelectUnit(IntPtr manager, int player, int unit, int group)
        {
            int previous = selectionScope.Value;
            selectionScope.Value = unit;
            try { if (!disposed && unit > 0) diag.OnSelect(unit, player, isRanger(unit)); }
            catch (Exception error) { log.LogDebug("Ranger selection diagnostics unavailable: " + error.Message); }
            try { selectionHook.Trampoline(manager, player, unit, group); }
            finally { selectionScope.Value = previous; }
        }

        private int SelectedSpeaker()
        {
            if (selectionScope.Value > 0) return selectionScope.Value;
            int player = GamePlayerManagerAPI.Instance.GetLocalPlayerId();
            Span<GameUnit> units = GameUnitManagerAPI.Instance.GetUnitsAsSpan();
            for (int index = 0; index < units.Length; index++)
            {
                ref GameUnit unit = ref units[index];
                // Match native18D460's first selected Archer order anchor (IDs ascend from1).
                // The owner check is a native WORD at0x92, not just the exposed low byte.
                if ((int)unit.r_AliveState == 2 && unit.r_UnitChimp == eChimps.CHIMP_TYPE_ARCHER &&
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
        /// AUDIO-03. Every selected alive Archer carrier regardless of owner (first 6), so a
        /// decision that found no local speaker shows whether ownership was the reason (editor
        /// player switching, editor-owned units).
        /// </summary>
        private string DescribeSelectedArchers()
        {
            var parts = new List<string>();
            int total = 0;
            Span<GameUnit> units = GameUnitManagerAPI.Instance.GetUnitsAsSpan();
            for (int index = 0; index < units.Length; index++)
            {
                ref GameUnit unit = ref units[index];
                if ((int)unit.r_AliveState != 2 || unit.r_UnitChimp != eChimps.CHIMP_TYPE_ARCHER || (ushort)unit.r_UnitSelected == 0) continue;
                if (++total > 6) continue;
                parts.Add($"{index + 1}/owner={(unit.r_ControllableForPlayerId | (unit.N00000569 << 8))}/n19A={(ushort)unit.N0000019A}/ranger={isRanger(index + 1)}");
            }
            return total == 0 ? "none" : string.Join(" ", parts) + (total > 6 ? $" (+{total - 6} more)" : "");
        }

        private void GenerateSpeech(IntPtr manager, int chimpType, int category, int target)
        {
            int previous = speechScope.Value;
            var previousEvent = speechEvent.Value;
            speechScope.Value = 0;
            speechEvent.Value = null;
            bool archer = chimpType == (int)eChimps.CHIMP_TYPE_ARCHER;
            RangerVoiceDiagnostics.VoiceEvent tracked = null;
            try
            {
                // Same gate and resolution as before AUDIO-03; the reason is only recorded.
                if (!disposed && archer)
                {
                    bool on = enabled(), multiplayer = GameNetworkAPI.IsMultiplayerGame();
                    int scope = selectionScope.Value, speaker = 0;
                    bool ranger = false;
                    if (on && !multiplayer)
                    {
                        speaker = SelectedSpeaker();
                        ranger = speaker > 0 && isRanger(speaker);
                        if (ranger) speechScope.Value = speaker;
                    }
                    string reason = !on ? "disabled" : multiplayer ? "multiplayer"
                        : speaker <= 0 ? "no-selected-local-archer" : !ranger ? "speaker-not-ranger" : "ranger";
                    int localPlayer = -1;
                    try { localPlayer = GamePlayerManagerAPI.Instance.GetLocalPlayerId(); } catch { }
                    tracked = diag.OnDecision(category, target, scope, speaker, localPlayer, reason,
                        DescribeUnit(speaker), ranger ? "-" : DescribeSelectedArchers());
                    speechEvent.Value = tracked;
                }
            }
            catch (Exception error) { log.LogWarning("Ranger speech identity unavailable: " + error.Message); }
            int queuedBefore = queueCalls.Value;
            try { speechHook.Trampoline(manager, chimpType, category, target); }
            finally
            {
                speechScope.Value = previous;
                speechEvent.Value = previousEvent;
                try { if (archer && !disposed) diag.OnDecisionReturned(tracked, true, queueCalls.Value != queuedBefore); }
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
                if (!disposed && speaker > 0 && filename == IntPtr.Zero) diag.OnQueue(tracked, null, null, "null-filename");
                if (!disposed && speaker > 0 && filename != IntPtr.Zero)
                {
                    string source = Marshal.PtrToStringAnsi(filename);
                    if (!TryResolveVoice(source, out string donor)) diag.OnQueue(tracked, source, null, "unmapped-source");
                    else
                    {
                        string queued = Marker + donor;
                        if (queued.Length >= 80) throw new InvalidDataException("Ranger speech marker exceeds the private bound.");
                        marker = Marshal.StringToHGlobalAnsi(queued);
                        LastCapturedSource = source;
                        LastCapturedClip = donor;
                        LastCapturedUnit = speaker;
                        Interlocked.Increment(ref capturedCount);
                        log.LogDebug($"Ranger speech captured: unit={speaker} source={source} clip={donor}");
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
                string name = RangerVoicePack.NameFromMarker(path);
                if (name != null && pack != null)
                {
                    UnityEngine.AudioClip clip = pack.GetClip(name, out string cacheState);
                    try { diag.OnLoad(name, clip, cacheState); }
                    catch (Exception error) { log.LogDebug("Ranger load diagnostics unavailable: " + error.Message); }
                    if (clip != null)
                        return System.Threading.Tasks.Task.FromResult(clip);
                    if (warnedPackMiss.Add(name))
                        log.LogWarning("Ranger voice clip " + name + " is not in the container.");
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
            if (fullpath != null && fullpath.StartsWith(Marker, StringComparison.Ordinal))
            {
                string basename = fullpath.Substring(Marker.Length);
                if (!clips.TryGetValue(basename, out string path))
                { log.LogWarning("Unknown private Ranger voice marker: " + basename); return; }
                LastConsumedClip = basename;
                Interlocked.Increment(ref consumedCount);
                log.LogDebug($"Ranger speech consumed: channel={channel} clip={basename} silent={silent}");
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
            pack?.Dispose();
            // Delegates remain rooted until the owner releases this disposed helper.
            log.LogInfo($"Ranger speech stopped: captured={CapturedCount}, consumed={ConsumedCount}, ordinary={OrdinaryCount}.");
        }
    }
}
