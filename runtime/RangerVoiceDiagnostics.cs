using BepInEx.Logging;
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Linq;
using System.Reflection;
using System.Text;

namespace RangerPrototype
{
    /// <summary>
    /// AUDIO-03. Makes "the Ranger stopped speaking" diagnosable from one LogOutput.log.
    ///
    /// Every Archer speech decision, capture, consumption and clip load goes into a bounded ring
    /// buffer (never logged on its own). A Ranger speech event is followed to the end: native
    /// GenerateSpeech resolved a Ranger speaker -> native queued a line -> we captured it -> the
    /// managed speech call consumed our marker -> MyAudioManager.LoadClip served a clip -> the
    /// channel's AudioSource is actually playing that clip with non-zero samples and volume.
    /// An event that stops short logs one <c>RANGER_VOICE_ANOMALY</c> line with the stage, the
    /// full channel state, and (for the first few) the ring buffer.
    ///
    /// Normal-play noise is bounded: the first few decisions and successes, the first time each
    /// decision reason appears, a line when the game context changes, and a counter line at most
    /// once a minute when something changed.
    ///
    /// Threading: native hooks may run off the Unity main thread, so they only record plain data
    /// under <see cref="sync"/>. Every Unity object (AudioSource, AudioClip, MyAudioManager) is
    /// read only from main-thread callers: the managed PlaySpeech/LoadClip detours and Tick.
    /// </summary>
#if RANGER_RELEASE
    /// <summary>
    /// REL-01: the public build compiles AUDIO-03 diagnostics out. This no-op keeps every call
    /// site in RangerAudioRuntime unchanged; it records, logs and allocates nothing. The installer's
    /// Release IL audit rejects a build in which any of these bodies makes a call.
    /// </summary>
    internal sealed class RangerVoiceDiagnostics
    {
        internal sealed class VoiceEvent { }
        internal RangerVoiceDiagnostics(ManualLogSource log, bool silent, Func<string> contextProbe) { }
        internal void OnSelect(int unit, int player, string variant) { }
        internal VoiceEvent OnDecision(string carrier, int category, int target, int scope, int speaker, int localPlayer,
            string reason, bool resolved, string speakerInfo, string selectedCarriers) => null;
        internal void OnDecisionReturned(VoiceEvent ev, string carrier, bool queued) { }
        internal void OnQueue(VoiceEvent ev, string source, string clip, string reason) { }
        internal VoiceEvent OnConsume(int channel, string clip) => null;
        internal void OnLoad(string name, UnityEngine.AudioClip clip, string cacheState) { }
        internal void AfterPlay(VoiceEvent ev, bool silentRoute, Exception failure) { }
        internal void Tick() { }
        internal void LogStats() { }
    }
#else
    internal sealed class RangerVoiceDiagnostics
    {
        internal sealed class VoiceEvent
        {
            internal long Id;
            internal double T0, TQueued, TConsumed, VerifyDeadline;
            internal int Speaker, Channel;
            // UNIT-05d: which variant resolved ("ranger", "hobilar"); counters and texts use it.
            internal string Label = "ranger";
            internal string SpeakerInfo, Source, Clip, Stage = "generated", Load, AfterPlay;
            internal UnityEngine.AudioClip Served;
            internal bool LoadSeen, Done;
        }

        private const int RingSize = 96;
        private const int RingDumpLines = 40;
        private const int InitialDecisionLines = 6;
        private const int InitialOkLines = 3;
        private const int FullDumps = 4;
        private const double ConsumeTimeout = 8.0;
        private const double VerifyTimeout = 0.75;
        private const double AnomalySpacing = 4.0;
        private const double StatsInterval = 60.0;
        private const int NoQueueStreak = 3;

        private readonly ManualLogSource log;
        private readonly bool silent;
        private readonly Func<string> contextProbe;
        private readonly object sync = new object();
        private readonly Stopwatch clock = Stopwatch.StartNew();
        private readonly string[] ring = new string[RingSize];
        private int ringNext, ringCount;
        private readonly List<VoiceEvent> pending = new List<VoiceEvent>();
        private readonly Dictionary<string, long> counters = new Dictionary<string, long>(StringComparer.Ordinal);
        private long nextId, statsVersion, loggedStatsVersion;
        private int decisionLines, okLines, fullDumps, noQueueRun;
        private long suppressedAnomalies;
        private readonly HashSet<string> seenReasons = new HashSet<string>(StringComparer.Ordinal);
        private readonly List<(VoiceEvent ev, string stage, string why)> deferred = new List<(VoiceEvent, string, string)>();
        private string lastDumpedStage, context = "unknown";
        private double lastAnomaly = -1e9, lastStats, lastContextCheck = -1e9;
        private VoiceEvent activeLoad;
        private readonly double[] lastConsumeOnChannel = new double[4];
        // AUDIO-03 (0.8.16): speech-channel busy watchdog, see CheckChannels.
        private const double StuckAfter = 3.0;
        private const double PausedAfter = 10.0;
        private readonly double[] busySince = { -1, -1, -1, -1 };
        private readonly bool[] stuckReported = new bool[4];
        private double pausedSince = -1, lastChannelCheck = -1e9;
        private bool pausedReported;

        // MyAudioManager private state, names from the decompiled Assembly-CSharp
        // (vendor/runtime-research/Serpens66/_inspect/.../MyAudioManager.cs lines 34-58).
        private static readonly FieldInfo[] SourceFields = Fields("speechSource1", "speechSource2", "speechSource3");
        private static readonly FieldInfo[] ClipFields = Fields("speechClip1", "speechClip2", "speechClip3");
        private static readonly FieldInfo[] ModeFields = Fields("speechMode1", "speechMode2", "speechMode3");
        private static readonly FieldInfo PausedField = Fields("speechPaused")[0];
        private static readonly FieldInfo MutingField = Fields("ignoreSpeechMuting")[0];

        private static FieldInfo[] Fields(params string[] names) => names.Select(name =>
            typeof(MyAudioManager).GetField(name, BindingFlags.NonPublic | BindingFlags.Instance)).ToArray();

        internal RangerVoiceDiagnostics(ManualLogSource log, bool silent, Func<string> contextProbe)
        {
            this.log = log;
            this.silent = silent;
            this.contextProbe = contextProbe;
            string missing = string.Join(",", SourceFields.Concat(ClipFields).Concat(ModeFields)
                .Concat(new[] { PausedField, MutingField }).Select((f, i) => f == null ? i.ToString() : null).Where(s => s != null));
            if (missing.Length > 0)
                log.LogWarning("RANGER_VOICE_DIAG: MyAudioManager speech fields missing (index " + missing +
                    "); channel state will read as unknown.");
        }

        private double Now => clock.Elapsed.TotalSeconds;

        private void Count(string key, long by = 1)
        {
            counters.TryGetValue(key, out long value);
            counters[key] = value + by;
            statsVersion++;
        }

        private void Note(string line)
        {
            ring[ringNext] = Now.ToString("0.000") + " " + line;
            ringNext = (ringNext + 1) % RingSize;
            if (ringCount < RingSize) ringCount++;
        }

        private static string Cap(string label) =>
            string.IsNullOrEmpty(label) ? label : char.ToUpperInvariant(label[0]) + label.Substring(1);

        /// <summary>
        /// Unit selection passed through native SelectUnit (any thread). <paramref name="variant"/>
        /// is the voiced variant's label ("ranger", "hobilar") or null for an ordinary unit.
        /// </summary>
        internal void OnSelect(int unit, int player, string variant)
        {
            if (variant == null) return;
            lock (sync) { Count(variant + "Select"); Note($"select unit={unit} player={player} {variant}=true"); }
        }

        /// <summary>
        /// Native GenerateSpeech for a voiced carrier (any thread). Returns the tracked event only
        /// when a variant speaker was resolved; <paramref name="reason"/> is then its label.
        /// UNIT-05d: <paramref name="carrier"/> is "archer" (Ranger) or "knight" (Hobilar); Archer
        /// lines and counters keep their pre-0.8.21 text.
        /// </summary>
        internal VoiceEvent OnDecision(string carrier, int category, int target, int scope, int speaker, int localPlayer,
            string reason, bool resolved, string speakerInfo, string selectedCarriers)
        {
            lock (sync)
            {
                Count(carrier + "Speech");
                Count("decision." + reason);
                string line = $"decision {(carrier == "archer" ? "" : "carrier=" + carrier + " ")}reason={reason} category={category} target={target} scope={scope} " +
                    $"speaker={speaker} localPlayer={localPlayer} [{speakerInfo}] selected{Cap(carrier)}s=[{selectedCarriers}] ctx=[{context}]";
                Note(line);
                // First few of the session, then the first time each distinct reason appears.
                bool firstOfReason = seenReasons.Add(reason);
                if (decisionLines < InitialDecisionLines || firstOfReason)
                {
                    decisionLines++;
                    log.LogInfo("RANGER_VOICE_DECISION " + (firstOfReason ? "(first " + reason + ") " : "") + line);
                }
                if (!resolved) return null;
                var ev = new VoiceEvent { Id = ++nextId, T0 = Now, Speaker = speaker, SpeakerInfo = speakerInfo, Label = reason };
                pending.Add(ev);
                return ev;
            }
        }

        /// <summary>Native GenerateSpeech returned; queued = native called the speech queue.</summary>
        internal void OnDecisionReturned(VoiceEvent ev, string carrier, bool queued)
        {
            lock (sync)
            {
                if (carrier != null) Count(carrier + (queued ? "Queued" : "NotQueued"));
                if (ev == null) return;
                if (!queued && ev.Stage == "generated")
                {
                    Count(ev.Label + ".nativeNoQueue");
                    Note($"event={ev.Id} native returned without queueing a line");
                    ev.Stage = "native-no-queue";
                    ev.Done = true;
                    pending.Remove(ev);
                    // Native may throttle unit speech on purpose [unverified]; only a streak is an anomaly.
                    if (++noQueueRun >= NoQueueStreak)
                        deferred.Add((ev, "native-no-queue", $"{noQueueRun} consecutive {Cap(ev.Label)} speech events queued no line"));
                }
                else if (queued) noQueueRun = 0;
            }
        }

        /// <summary>Speech queue hook (any thread) for a tracked variant (Ranger/Hobilar) event.</summary>
        internal void OnQueue(VoiceEvent ev, string source, string clip, string reason)
        {
            lock (sync)
            {
                Note($"queue event={ev?.Id} source={source} clip={clip ?? "-"} result={reason}");
                if (ev == null) return;
                ev.Source = source;
                ev.TQueued = Now;
                if (clip != null)
                {
                    Count("captured");
                    ev.Clip = clip;
                    ev.Stage = "queued";
                }
                else
                {
                    Count(ev.Label + ".uncaptured." + reason);
                    ev.Stage = "not-captured";
                    ev.Done = true;
                    pending.Remove(ev);
                    deferred.Add((ev, "not-captured", Cap(ev.Label) + " speaker resolved but the queued line was not mapped (" + reason + ")"));
                }
            }
        }

        /// <summary>Main thread: the managed speech call received our marker.</summary>
        internal VoiceEvent OnConsume(int channel, string clip)
        {
            lock (sync)
            {
                Count("consumed");
                VoiceEvent ev = pending.FirstOrDefault(e => e.Stage == "queued" && string.Equals(e.Clip, clip, StringComparison.OrdinalIgnoreCase));
                if (ev == null) { Count("consumedOrphan"); Note($"consume channel={channel} clip={clip} (no tracked event)"); }
                else
                {
                    ev.Channel = channel;
                    ev.TConsumed = Now;
                    if (channel >= 1 && channel <= 3) lastConsumeOnChannel[channel] = ev.TConsumed;
                    ev.Stage = "consumed";
                    Note($"consume event={ev.Id} channel={channel} clip={clip} queuedFor={(ev.TConsumed - ev.TQueued):0.000}s " +
                        $"before=[{ChannelState(channel, null)}]");
                }
                activeLoad = ev;
                return ev;
            }
        }

        /// <summary>Main thread: MyAudioManager.LoadClip detour served (or failed to serve) a marker.</summary>
        internal void OnLoad(string name, UnityEngine.AudioClip clip, string cacheState)
        {
            string described = DescribeClip(clip);
            lock (sync)
            {
                Count("load." + cacheState);
                VoiceEvent ev = activeLoad;
                Note($"load event={ev?.Id} name={name} cache={cacheState} {described}");
                if (ev == null) return;
                ev.LoadSeen = true;
                ev.Served = clip;
                ev.Load = $"name={name} cache={cacheState} {described}";
            }
        }

        /// <summary>Main thread: MyAudioManager.PlaySpeech returned for a consumed marker.</summary>
        internal void AfterPlay(VoiceEvent ev, bool silentRoute, Exception failure)
        {
            lock (sync)
            {
                activeLoad = null;
                if (ev == null) return;
                if (failure != null)
                {
                    ev.Done = true; pending.Remove(ev);
                    Anomaly(ev, "playspeech-threw", failure.GetType().Name + ": " + failure.Message, ev.Channel);
                    return;
                }
                if (silentRoute)
                {
                    ev.Done = true; pending.Remove(ev);
                    Count("okSilent");
                    Note($"event={ev.Id} consumed in silent (batch) mode; no playback expected");
                    return;
                }
                ev.AfterPlay = ChannelState(ev.Channel, ev.Served);
                Note($"played event={ev.Id} after=[{ev.AfterPlay}]");
                if (!ev.LoadSeen)
                {
                    ev.Done = true; pending.Remove(ev);
                    Anomaly(ev, "no-load", "MyAudioManager.PlaySpeech returned without calling LoadClip for the marker", ev.Channel);
                    return;
                }
                string unusable = ClipProblem(ev.Served);
                if (unusable != null)
                {
                    ev.Done = true; pending.Remove(ev);
                    Anomaly(ev, "clip-unusable", unusable, ev.Channel);
                    return;
                }
                ev.Stage = "verifying";
                ev.VerifyDeadline = Now + VerifyTimeout;
                Verify(ev);
            }
        }

        /// <summary>Main thread, once per frame: context changes, watchdog, periodic counters.</summary>
        internal void Tick()
        {
            double now = Now;
            if (now - lastContextCheck >= 1.0)
            {
                lastContextCheck = now;
                string probed;
                try { probed = contextProbe?.Invoke() ?? "none"; }
                catch (Exception error) { probed = "probe failed: " + error.Message; }
                if (probed != context)
                {
                    lock (sync)
                    {
                        log.LogInfo("RANGER_VOICE_CONTEXT " + probed + " (was " + context + ")");
                        Note("context " + probed);
                        context = probed;
                    }
                }
            }
            lock (sync)
            {
                // Native-hook threads never touch Unity objects; their anomalies are raised here.
                foreach (var item in deferred) Anomaly(item.ev, item.stage, item.why, null);
                deferred.Clear();
                if (pending.Count > 0)
                {
                    foreach (VoiceEvent ev in pending.ToArray())
                    {
                        if (ev.Stage == "verifying") Verify(ev);
                        else if ((ev.Stage == "queued" || ev.Stage == "generated") && now - ev.T0 > ConsumeTimeout)
                        {
                            ev.Done = true; pending.Remove(ev);
                            Anomaly(ev, ev.Stage == "queued" ? "never-consumed" : "never-queued",
                                $"no progress past '{ev.Stage}' after {ConsumeTimeout:0}s", null);
                        }
                    }
                }
                if (now - lastChannelCheck >= 0.5) { lastChannelCheck = now; CheckChannels(now); }
                if (statsVersion != loggedStatsVersion && now - lastStats >= StatsInterval)
                    LogStats(now);
            }
        }

        internal void LogStats() { lock (sync) LogStats(Now); }

        /// <summary>
        /// AUDIO-03 (0.8.16). Native unit speech is gated on BOTH managed speech channels being idle:
        /// GenerateSpeech (RVA 0x3BC0, 0x4033-0x405B) skips any line that differs from the last one
        /// when E170(3) or E170(4) reports busy; E170 (RVA 0xE170) reads flags +0x41A4/+0x41A5, which
        /// DLL_RunTick (RVA 0x86680, 0x867BD/0x867CB) overwrites every tick from
        /// MyAudioManager.isSpeechPlaying(1)/(2) = speechMode != 0 (EngineInterface.cs 6783).
        /// So a speechMode that never returns to 0 silences every unit, persistently. It normally
        /// clears in MonitorLoadedSounds once the source stops, unless speechPaused is set.
        /// This logs the first time a channel is busy-but-silent for longer than StuckAfter.
        /// </summary>
        private void CheckChannels(double now)
        {
            MyAudioManager manager = MyAudioManager.Instance;
            if (manager == null) return;
            bool paused = PausedField?.GetValue(manager) is bool p && p;
            if (paused)
            {
                if (pausedSince < 0) pausedSince = now;
                if (!pausedReported && now - pausedSince >= PausedAfter)
                {
                    pausedReported = true;
                    Count("speechPausedLong");
                    log.LogWarning($"RANGER_VOICE_SPEECH_PAUSED speechPaused=true for {(now - pausedSince):0.0}s; " +
                        "MonitorLoadedSounds does not release channels while paused. " + GlobalState() + $" ctx=[{context}]");
                }
            }
            else
            {
                if (pausedReported) log.LogInfo($"RANGER_VOICE_SPEECH_PAUSED cleared after {(now - pausedSince):0.0}s");
                pausedSince = -1; pausedReported = false;
            }
            for (int channel = 1; channel <= 2; channel++)
            {
                ChannelProbe probe = Probe(channel);
                object mode = ModeFields[channel - 1]?.GetValue(manager);
                bool busy = mode is int m && m != 0;
                if (busy && probe.Known && !probe.Playing)
                {
                    if (busySince[channel] < 0) busySince[channel] = now;
                    if (!stuckReported[channel] && now - busySince[channel] >= StuckAfter)
                    {
                        stuckReported[channel] = true;
                        Count("channelStuck" + channel);
                        Note($"channel {channel} stuck: {probe.Text}");
                        log.LogWarning($"RANGER_VOICE_CHANNEL_STUCK channel={channel} busyNotPlayingFor={(now - busySince[channel]):0.0}s " +
                            $"state=[{probe.Text}] {GlobalState()} ctx=[{context}] - native unit speech is gated off while any channel reports busy.");
                        if (fullDumps < FullDumps || lastDumpedStage != "channel-stuck")
                        {
                            fullDumps++;
                            lastDumpedStage = "channel-stuck";
                            LogStats(now);
                            DumpRing();
                        }
                    }
                }
                else
                {
                    if (stuckReported[channel])
                        log.LogInfo($"RANGER_VOICE_CHANNEL_STUCK channel={channel} recovered after {(now - busySince[channel]):0.0}s state=[{probe.Text}]");
                    busySince[channel] = -1; stuckReported[channel] = false;
                }
            }
        }

        private void DumpRing()
        {
            int take = Math.Min(RingDumpLines, ringCount);
            var dump = new StringBuilder("RANGER_VOICE_RING (oldest first, last " + take + " of " + ringCount + "):");
            for (int i = take; i > 0; i--)
                dump.Append("\n  ").Append(ring[(ringNext - i + RingSize) % RingSize]);
            log.LogInfo(dump.ToString());
        }

        private void LogStats(double now)
        {
            lastStats = now;
            loggedStatsVersion = statsVersion;
            log.LogInfo("RANGER_VOICE_STATS " + string.Join(" ", counters.OrderBy(p => p.Key, StringComparer.Ordinal)
                .Select(p => p.Key + "=" + p.Value)) + $" pending={pending.Count} anomaliesSuppressed={suppressedAnomalies} ctx=[{context}]");
        }

        private void Verify(VoiceEvent ev)
        {
            ChannelProbe probe = Probe(ev.Channel);
            bool mine = probe.Clip != null && ReferenceEquals(probe.Clip, ev.Served);
            if (probe.Known && probe.Playing && mine)
            {
                // A paused source reports isPlaying=false, so pause shows up as not-playing instead.
                string inaudible = probe.Mute ? "AudioSource muted"
                    : probe.Volume <= 0f ? "AudioSource volume 0" : UnityEngine.AudioListener.pause ? "AudioListener paused"
                    : UnityEngine.AudioListener.volume <= 0f ? "AudioListener volume 0" : null;
                ev.Done = true; pending.Remove(ev);
                if (inaudible != null) { Anomaly(ev, "playing-inaudible", inaudible, ev.Channel); return; }
                Count("ok");
                noQueueRun = 0;
                string line = $"event={ev.Id} {(ev.Label == "ranger" ? "" : "variant=" + ev.Label + " ")}speaker={ev.Speaker} clip={ev.Clip} channel={ev.Channel} " +
                    $"latency={(Now - ev.T0):0.000}s load=[{ev.Load}] state=[{probe.Text}]";
                Note("ok " + line);
                if (okLines++ < InitialOkLines) log.LogInfo("RANGER_VOICE_OK " + line);
                return;
            }
            if (ev.Channel >= 1 && ev.Channel <= 3 && lastConsumeOnChannel[ev.Channel] > ev.TConsumed)
            {
                ev.Done = true; pending.Remove(ev);
                Count("superseded");
                Note($"event={ev.Id} superseded on channel {ev.Channel} before verification");
                return;
            }
            if (Now < ev.VerifyDeadline) return;
            ev.Done = true; pending.Remove(ev);
            Anomaly(ev, "not-playing", probe.Known
                ? $"channel {ev.Channel} playing={probe.Playing} holdsOurClip={mine} {VerifyTimeout:0.00}s after LoadClip"
                : "channel state unreadable", ev.Channel);
        }

        private void Anomaly(VoiceEvent ev, string stage, string why, int? channel)
        {
            Count("anomaly." + stage);
            double now = Now;
            if (now - lastAnomaly < AnomalySpacing) { suppressedAnomalies++; Note($"anomaly (suppressed) stage={stage} event={ev?.Id} {why}"); return; }
            lastAnomaly = now;
            var text = new StringBuilder();
            text.Append("RANGER_VOICE_ANOMALY stage=").Append(stage).Append(" why=").Append(why);
            if (ev != null)
                text.Append($" event={ev.Id} variant={ev.Label} age={(now - ev.T0):0.000}s speaker={ev.Speaker} [{ev.SpeakerInfo}] source={ev.Source ?? "-"} " +
                    $"clip={ev.Clip ?? "-"} channel={ev.Channel} load=[{ev.Load ?? "none"}] afterPlay=[{ev.AfterPlay ?? "-"}]");
            try
            {
                text.Append(" channels=[");
                for (int c = 1; c <= 3; c++) text.Append(c > 1 ? " | " : "").Append(c).Append(": ").Append(ChannelState(c, ev?.Served));
                text.Append("] ").Append(GlobalState());
            }
            catch (Exception error) { text.Append(" state unreadable: " + error.Message); }
            text.Append($" suppressedSinceLast={suppressedAnomalies} ctx=[{context}]");
            suppressedAnomalies = 0;
            log.LogWarning(text.ToString());
            if (fullDumps < FullDumps || stage != lastDumpedStage)
            {
                fullDumps++;
                lastDumpedStage = stage;
                LogStats(now);
                DumpRing();
            }
        }

        private struct ChannelProbe
        {
            internal bool Known, Playing, Paused, Mute;
            internal float Volume;
            internal UnityEngine.AudioClip Clip;
            internal string Text;
        }

        // Unity objects: main thread only. Probe is reached from Tick, AfterPlay, OnConsume and
        // Anomaly, all of which run there (native-hook anomalies are deferred to Tick).
        private ChannelProbe Probe(int channel)
        {
            var probe = new ChannelProbe { Text = "unknown" };
            MyAudioManager manager = MyAudioManager.Instance;
            int index = channel - 1;
            if (manager == null || index < 0 || index > 2 || SourceFields[index] == null) return probe;
            var source = SourceFields[index].GetValue(manager) as UnityEngine.AudioSource;
            probe.Clip = ClipFields[index]?.GetValue(manager) as UnityEngine.AudioClip;
            object mode = ModeFields[index]?.GetValue(manager);
            bool paused = PausedField?.GetValue(manager) is bool p && p;
            if (source == null) { probe.Text = "source=null mode=" + mode; return probe; }
            probe.Known = true;
            probe.Playing = source.isPlaying;
            probe.Paused = paused && channel != 3;
            probe.Mute = source.mute;
            probe.Volume = source.volume;
            probe.Text = $"mode={mode} playing={source.isPlaying} volume={source.volume:0.###} mute={source.mute} " +
                $"enabled={source.enabled} time={source.time:0.###} speechPaused={paused} clip={DescribeClip(probe.Clip)}";
            return probe;
        }

        private string ChannelState(int channel, UnityEngine.AudioClip ours)
        {
            try
            {
                ChannelProbe probe = Probe(channel);
                return probe.Text + (ours != null ? " holdsOurClip=" + (probe.Clip != null && ReferenceEquals(probe.Clip, ours)) : "");
            }
            catch (Exception error) { return "unreadable: " + error.Message; }
        }

        private static string GlobalState()
        {
            MyAudioManager manager = MyAudioManager.Instance;
            object muting = manager != null ? MutingField?.GetValue(manager) : null;
            return $"global=[manager={(manager != null)} unitSpeechVol={ConfigSettings.Settings_UnitSpeechVolume:0.###} " +
                $"speechVol={ConfigSettings.Settings_SpeechVolume:0.###} master={MyAudioManager.GetMasterVolume():0.###} " +
                $"ignoreSpeechMuting={muting} listenerVol={UnityEngine.AudioListener.volume:0.###} listenerPause={UnityEngine.AudioListener.pause}]";
        }

        private static string DescribeClip(UnityEngine.AudioClip clip)
        {
            if (ReferenceEquals(clip, null)) return "clip=null";
            if (clip == null) return "clip=DESTROYED";
            try
            {
                return $"clip={clip.name} samples={clip.samples} ch={clip.channels} hz={clip.frequency} " +
                    $"len={clip.length:0.###}s loadState={clip.loadState} peak={Peak(clip)}";
            }
            catch (Exception error) { return "clip unreadable: " + error.Message; }
        }

        private static string ClipProblem(UnityEngine.AudioClip clip)
        {
            if (ReferenceEquals(clip, null)) return "LoadClip served null";
            if (clip == null) return "served AudioClip was destroyed";
            if (clip.samples <= 0 || clip.length <= 0f) return "served AudioClip has no samples";
            if (clip.loadState != UnityEngine.AudioDataLoadState.Loaded) return "served AudioClip loadState=" + clip.loadState;
            if (Peak(clip) == "0") return "served AudioClip sample data is all zero in the probed window";
            return null;
        }

        /// <summary>Peak of a short window from the middle of the clip; "0" means silent data.</summary>
        private static string Peak(UnityEngine.AudioClip clip)
        {
            if (clip.loadState != UnityEngine.AudioDataLoadState.Loaded) return "n/a";
            int frames = Math.Min(2048, clip.samples);
            if (frames <= 0) return "n/a";
            var buffer = new float[frames * Math.Max(1, clip.channels)];
            if (!clip.GetData(buffer, Math.Max(0, clip.samples / 2 - frames / 2))) return "getdata-failed";
            float peak = 0f;
            for (int i = 0; i < buffer.Length; i++) peak = Math.Max(peak, Math.Abs(buffer[i]));
            return peak == 0f ? "0" : peak.ToString("0.###");
        }
    }
#endif
}
