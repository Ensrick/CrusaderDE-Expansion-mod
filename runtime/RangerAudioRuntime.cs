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
        private bool disposed, initialized;
        private long capturedCount, consumedCount, ordinaryCount;
        public int ClipCount => clips.Count;
        public long CapturedCount => Interlocked.Read(ref capturedCount);
        public long ConsumedCount => Interlocked.Read(ref consumedCount);
        public long OrdinaryCount => Interlocked.Read(ref ordinaryCount);
        public string LastCapturedSource { get; private set; }
        public string LastCapturedClip { get; private set; }
        public int LastCapturedUnit { get; private set; }
        public string LastConsumedClip { get; private set; }

        public RangerAudioRuntime(ManualLogSource log, Func<int, bool> isRanger,
            Func<bool> enabled, string audioDirectory, bool silent = false)
        {
            this.log = log ?? throw new ArgumentNullException(nameof(log));
            this.isRanger = isRanger ?? throw new ArgumentNullException(nameof(isRanger));
            this.enabled = enabled ?? throw new ArgumentNullException(nameof(enabled));
            directory = Path.GetFullPath(audioDirectory);
            // Automated tests resolve/log routes without creating an audible source.
            this.silent = silent || UnityEngine.Application.isBatchMode;
        }

        public void Initialize(IntPtr libraryHandle, ReadOnlySpan<byte> originalMappedImage)
        {
            if (disposed) throw new ObjectDisposedException(nameof(RangerAudioRuntime));
            if (initialized) return;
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
        /// Donor event used for "just hired". The SC2 Ranger bank defines 27 events
        /// (milspeech.txt IDs 484-510) and **none of them is a recruit/ready/created event**, so
        /// this is a judgement call, not a documented recruit line.
        ///
        /// 0.3.2 used CHEER (491). The user heard it and rejected it: it is a cheer, not the
        /// "ready for action" acknowledgement a newly hired soldier should give. S (510) is the
        /// selection/acknowledgement family - the "yes, ready" line - and is the closest thing the
        /// bank has, with 10 variants so repeated hiring does not repeat one line.
        ///
        /// Remaining candidates if this is wrong too: GUARD (496), AGGRESSIVE (484),
        /// DEFENSIVE (493), PATROL (509). Change this one constant.
        /// </summary>
        private const string RecruitEventKey = "S";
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
                    "reached the voice pack and would have played donor " + RecruitEventKey + ".");
                return false;
            }
            try
            {
                if (!enabled() || GameNetworkAPI.IsMultiplayerGame()) return false;
                DateTime now = DateTime.UtcNow;
                if ((now - lastRecruitBark).TotalSeconds < RecruitDebounceSeconds) return false;
                string basename;
                lock (catalogLock)
                {
                    if (!groups.TryGetValue(RecruitEventKey, out string[] choices) || choices.Length == 0)
                    {
                        log.LogWarning("Ranger hire voice unavailable: no donor " + RecruitEventKey + " recordings.");
                        return false;
                    }
                    sequence.TryGetValue(RecruitEventKey, out int index);
                    basename = choices[index % choices.Length];
                    sequence[RecruitEventKey] = (index + 1) % choices.Length;
                }
                if (!clips.TryGetValue(basename, out string path))
                {
                    log.LogWarning("Ranger hire voice missing on disk: " + basename);
                    return false;
                }
                lastRecruitBark = now;
                MyAudioManager.Instance.PlaySpeech(RecruitChannel, "*", path, false, true, false, false);
                log.LogInfo($"RANGER_HIRE_VOICE: clip={basename} channel={RecruitChannel} " +
                    $"(donor {RecruitEventKey}; skipped by the audio manager if that channel is busy).");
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

        private void GenerateSpeech(IntPtr manager, int chimpType, int category, int target)
        {
            int previous = speechScope.Value;
            speechScope.Value = 0;
            try
            {
                if (!disposed && enabled() && !GameNetworkAPI.IsMultiplayerGame() && chimpType == (int)eChimps.CHIMP_TYPE_ARCHER)
                {
                    int speaker = SelectedSpeaker();
                    if (speaker > 0 && isRanger(speaker)) speechScope.Value = speaker;
                }
            }
            catch (Exception error) { log.LogWarning("Ranger speech identity unavailable: " + error.Message); }
            try { speechHook.Trampoline(manager, chimpType, category, target); }
            finally { speechScope.Value = previous; }
        }

        private void QueueSpeech(IntPtr manager, IntPtr filename)
        {
            IntPtr marker = IntPtr.Zero;
            try
            {
                int speaker = speechScope.Value;
                if (!disposed && speaker > 0 && filename != IntPtr.Zero)
                {
                    string source = Marshal.PtrToStringAnsi(filename);
                    if (TryResolveVoice(source, out string donor))
                    {
                        string queued = Marker + donor;
                        if (queued.Length >= 80) throw new InvalidDataException("Ranger speech marker exceeds the private bound.");
                        marker = Marshal.StringToHGlobalAnsi(queued);
                        LastCapturedSource = source;
                        LastCapturedClip = donor;
                        LastCapturedUnit = speaker;
                        Interlocked.Increment(ref capturedCount);
                        log.LogDebug($"Ranger speech captured: unit={speaker} source={source} clip={donor}");
                    }
                }
            }
            catch (Exception error) { log.LogWarning("Ranger speech capture unavailable: " + error.Message); }
            try { queueHook.Trampoline(manager, marker == IntPtr.Zero ? filename : marker); }
            finally { if (marker != IntPtr.Zero) Marshal.FreeHGlobal(marker); }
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
                if (!silent)
                    MyAudioManager.Instance.PlaySpeech(channel, "*", path, true, true, ignoreSpeechMuting, ignorePauseState);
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
            selectionHook?.Dispose();
            speechHook?.Dispose();
            queueHook?.Dispose();
            managedHook?.Dispose();
            // Delegates remain rooted until the owner releases this disposed helper.
            log.LogInfo($"Ranger speech stopped: captured={CapturedCount}, consumed={ConsumedCount}, ordinary={OrdinaryCount}.");
        }
    }
}
