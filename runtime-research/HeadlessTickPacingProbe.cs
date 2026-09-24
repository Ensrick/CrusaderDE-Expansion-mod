using System;
using System.Collections.Generic;
using System.Globalization;
using System.Reflection;
using System.Runtime.InteropServices;
using System.Threading;
using BepInEx.Logging;
using SHCDESE.API;

namespace RangerPrototype
{
    /// <summary>
    /// SE-01 pacing witness, headless runs only. Every five seconds of wall clock it logs how many
    /// Director ticks were counted, how many of those reached the native game update (SE's OnTick
    /// fires from inside the native update loop, so it counts real updates), how many Unity frames
    /// ran, and the Director's private pacing state: fixed-timer period, low-FPS skip level, frame
    /// backlog, per-tick cost, and the six-slot render buffer pool that EngineInterface.run needs a
    /// free entry of before it will call DLL_RunTick. Reads only; the only subscription is SE's
    /// public OnTick. With "-ranger-pacing-experiment" it also applies, one at a time and logged,
    /// the harness-side mitigations under test so a single run separates the hypotheses.
    /// </summary>
    public sealed class HeadlessTickPacingProbe : IDisposable
    {
        public const float IntervalSeconds = 5f;
        private const float ExperimentPhaseSeconds = 45f;
        /// <summary>Render rate the headless driver applies instead of its 30 FPS default while non-zero.</summary>
        public static int RenderRateOverride;
        private readonly ManualLogSource log;
        private readonly bool experiment;
        private readonly FieldInfo framesToProcess, lowFpsLevel, lowFpsCount, engineFrameTime, pendingTimerChange,
            tickTimingCount, totalMs, highestTickTime, bufferPool;
        private int nativeTicks, nativeLastSimTick;
        private int lastNativeTicks, lastSimTick, lastFrame, lastTimingCount, lastGameTime, lastCrashDumps;
        private long lastTotalMs;
        private float lastWall = -1f, simStarted = -1f, longestFrame;
        private int phase, degradedSamples;
        private bool disposed, degradedReported;

        [DllImport("ntdll.dll")]
        private static extern int NtQueryTimerResolution(out uint minimum, out uint maximum, out uint current);

        public HeadlessTickPacingProbe(ManualLogSource log, bool experiment)
        {
            this.log = log ?? throw new ArgumentNullException(nameof(log));
            this.experiment = experiment;
            const BindingFlags flags = BindingFlags.Instance | BindingFlags.NonPublic;
            Type director = typeof(Director);
            framesToProcess = director.GetField("FramesToProcess", flags);
            lowFpsLevel = director.GetField("lowFPSCompensationLevel", flags);
            lowFpsCount = director.GetField("lowFPSCount", flags);
            engineFrameTime = director.GetField("engineFrameTime", flags);
            pendingTimerChange = director.GetField("pendingTimerChange", flags);
            tickTimingCount = director.GetField("tickTimingCount", flags);
            totalMs = director.GetField("totalMS", flags);
            highestTickTime = director.GetField("highestTickTime", flags);
            bufferPool = typeof(MemoryBuffers).GetField("bufferPool", flags);
            GameTimeManagerAPI.Instance.OnTick += OnTick;
            string resolution = "unavailable";
            try
            {
                if (NtQueryTimerResolution(out uint minimum, out uint maximum, out uint current) == 0)
                    resolution = Ms(current) + "ms (coarsest " + Ms(minimum) + ", finest " + Ms(maximum) + ")";
            }
            catch (Exception error) { resolution = "error: " + error.GetType().Name; }
            log.LogInfo("RANGER_TICK_PACING enabled: experiment=" + experiment + ", timerResolution=" + resolution +
                ", processors=" + Environment.ProcessorCount +
                ", priority=" + System.Diagnostics.Process.GetCurrentProcess().PriorityClass +
                ", configuredGameSpeed=" + ConfigSettings.Settings_GameSpeed + ", missingFields=" + MissingFields());
        }

        private static string Ms(uint hundredNanoseconds) => (hundredNanoseconds / 10000.0).ToString("F2", CultureInfo.InvariantCulture);

        private string MissingFields()
        {
            var missing = new List<string>();
            if (framesToProcess == null) missing.Add("FramesToProcess");
            if (lowFpsLevel == null) missing.Add("lowFPSCompensationLevel");
            if (lowFpsCount == null) missing.Add("lowFPSCount");
            if (engineFrameTime == null) missing.Add("engineFrameTime");
            if (pendingTimerChange == null) missing.Add("pendingTimerChange");
            if (tickTimingCount == null) missing.Add("tickTimingCount");
            if (totalMs == null) missing.Add("totalMS");
            if (highestTickTime == null) missing.Add("highestTickTime");
            if (bufferPool == null) missing.Add("bufferPool");
            return missing.Count == 0 ? "none" : string.Join(",", missing);
        }

        /// <summary>SE raises this from inside the native update loop: one call per real engine update.</summary>
        private void OnTick(int tick)
        {
            Interlocked.Increment(ref nativeTicks);
            Volatile.Write(ref nativeLastSimTick, tick);
        }

        /// <summary>Unity thread, once per rendered frame.</summary>
        public void Tick()
        {
            if (disposed) return;
            Director director = Director.instance;
            if (director == null) return;
            float now = UnityEngine.Time.realtimeSinceStartup;
            longestFrame = Math.Max(longestFrame, UnityEngine.Time.unscaledDeltaTime);
            if (director.SimRunning && simStarted < 0f) simStarted = now;
            if (lastWall < 0f) { Sample(director, now); return; }
            if (now - lastWall < IntervalSeconds) return;
            float wall = now - lastWall;
            int simTick = director.getSimTickCount();
            int native = Volatile.Read(ref nativeTicks);
            int frame = UnityEngine.Time.frameCount;
            int timing = ReadInt(tickTimingCount, director);
            long ms = ReadLong(totalMs, director);
            int simDelta = simTick - lastSimTick, nativeDelta = native - lastNativeTicks, frameDelta = frame - lastFrame;
            int timingDelta = timing - lastTimingCount;
            long msDelta = ms - lastTotalMs;
            double frameTime = ReadDouble(engineFrameTime, director);
            int level = ReadInt(lowFpsLevel, director);
            var state = GameData.Instance != null ? GameData.Instance.lastGameState : null;
            int gameTime = state != null ? state.game_time : 0;
            ThreadPool.GetAvailableThreads(out int workers, out int io);
            ThreadPool.GetMaxThreads(out int maxWorkers, out int maxIo);
            int crashDumps = HeadlessBatchModeGuard.CountCrashDumpFiles();
            log.LogInfo(string.Format(CultureInfo.InvariantCulture,
                "RANGER_TICK_PACING wall={0:F1}s simTicks=+{1} ({2:F1}/s) nativeTicks=+{3} ({4:F1}/s, {5:F2} simTicks each) " +
                "frames=+{6} ({7:F1}/s, longest {8:F0}ms) gameTime=+{9} engineHz={10} timerPeriod={11:F1}ms pendingTimer={12:F1}ms " +
                "lowFpsLevel={13} lowFpsCount={14} backlog={15} tickCost={16:F1}ms (max {17}ms over {18} timed) buffers[{19}] " +
                "numTiles={20} paused={21} simRunning={22} nativeLastSimTick={23} targetFps={24} vsync={25} pool={26}/{27} io={28}/{29} " +
                "crashDumps={30} (+{31})",
                wall, simDelta, simDelta / wall, nativeDelta, nativeDelta / wall,
                nativeDelta > 0 ? (double)simDelta / nativeDelta : 0.0,
                frameDelta, frameDelta / wall, longestFrame * 1000f, gameTime - lastGameTime,
                director.EngineFrameRate, level > 0 ? frameTime / level * 1000.0 : 0.0, ReadDouble(pendingTimerChange, director) * 1000.0,
                level, ReadInt(lowFpsCount, director), ReadInt(framesToProcess, director),
                timingDelta > 0 ? (double)msDelta / timingDelta : 0.0, ReadLong(highestTickTime, director), timingDelta,
                DescribeBuffers(), director.NumTiles, director.Paused, director.SimRunning, Volatile.Read(ref nativeLastSimTick),
                UnityEngine.Application.targetFrameRate, UnityEngine.QualitySettings.vSyncCount, workers, maxWorkers, io, maxIo,
                crashDumps, crashDumps - lastCrashDumps));
            // A running map below 5 frames/s for three samples is the SE-01 signature: the native engine
            // can only advance up to three ticks per Unity frame, whatever the configured game speed.
            if (director.SimRunning && frameDelta / wall < 5.0 && nativeDelta / wall < 15.0) degradedSamples++;
            else degradedSamples = 0;
            if (degradedSamples >= 3 && !degradedReported)
            {
                degradedReported = true;
                log.LogWarning(string.Format(CultureInfo.InvariantCulture,
                    "RANGER_TICK_PACING degraded: Unity main thread at {0:F1} frames/s starves the six render buffers, so the " +
                    "native engine advances at most three ticks per frame ({1:F1}/s against the configured {2} Hz). " +
                    "Look for a per-frame exception (Unity log) and a growing crashDumps count (SE 2.8.0 writes a minidump per " +
                    "access violation, including every managed NullReferenceException); the wall-clock budgets of every headless " +
                    "stage are sized for the configured rate.", frameDelta / wall, nativeDelta / wall, ConfigSettings.Settings_GameSpeed));
            }
            Sample(director, now);
            if (experiment && simStarted >= 0f && director.SimRunning) RunExperiment(director, now - simStarted);
        }

        private void Sample(Director director, float now)
        {
            lastWall = now;
            lastSimTick = director.getSimTickCount();
            lastNativeTicks = Volatile.Read(ref nativeTicks);
            lastFrame = UnityEngine.Time.frameCount;
            lastTimingCount = ReadInt(tickTimingCount, director);
            lastTotalMs = ReadLong(totalMs, director);
            var state = GameData.Instance != null ? GameData.Instance.lastGameState : null;
            lastGameTime = state != null ? state.game_time : 0;
            lastCrashDumps = HeadlessBatchModeGuard.CountCrashDumpFiles();
            longestFrame = 0f;
        }

        /// <summary>
        /// Phase A re-applies the configured engine rate (what FatControler does at startup): if the
        /// low-FPS skip level or a stale timer period was the cause, pacing recovers here. Phase B lifts
        /// the harness's 30 FPS render cap: if render buffers were starving DLL_RunTick, it recovers
        /// here. Phase C restores the cap as the control.
        /// </summary>
        private void RunExperiment(Director director, float simElapsed)
        {
            if (phase == 0 && simElapsed >= ExperimentPhaseSeconds)
            {
                phase = 1;
                int speed = ConfigSettings.Settings_GameSpeed;
                director.SetEngineFrameRate(speed);
                log.LogInfo("RANGER_TICK_PACING experiment A: Director.SetEngineFrameRate(" + speed + ") re-applied; engineHz=" +
                    director.EngineFrameRate + ", lowFpsLevel=" + ReadInt(lowFpsLevel, director));
            }
            else if (phase == 1 && simElapsed >= 2 * ExperimentPhaseSeconds)
            {
                phase = 2;
                RenderRateOverride = -1;
                log.LogInfo("RANGER_TICK_PACING experiment B: render cap lifted (Application.targetFrameRate = -1).");
            }
            else if (phase == 2 && simElapsed >= 3 * ExperimentPhaseSeconds)
            {
                phase = 3;
                RenderRateOverride = 30;
                log.LogInfo("RANGER_TICK_PACING experiment C: render cap restored to 30 FPS (control).");
            }
        }

        private string DescribeBuffers()
        {
            if (bufferPool == null || MemoryBuffers.instance == null) return "unavailable";
            if (!(bufferPool.GetValue(MemoryBuffers.instance) is List<MemoryBuffers.MemBuffer> pool)) return "unavailable";
            int free = 0, ready = 0, locked = 0, filling = 0;
            foreach (MemoryBuffers.MemBuffer buffer in pool)
            {
                if (buffer.locked) locked++;
                if (buffer.beingFilled) filling++;
                if (!buffer.locked && !buffer.gotData) free++;
                else if (buffer.gotData && !buffer.locked) ready++;
            }
            return "free=" + free + " ready=" + ready + " locked=" + locked + " filling=" + filling + " of " + pool.Count;
        }

        private static int ReadInt(FieldInfo field, Director director) => field != null && field.GetValue(director) is int value ? value : -1;
        private static long ReadLong(FieldInfo field, Director director) => field != null && field.GetValue(director) is long value ? value : -1L;
        private static double ReadDouble(FieldInfo field, Director director) => field != null && field.GetValue(director) is double value ? value : -1.0;

        public void Dispose()
        {
            if (disposed) return;
            disposed = true;
            RenderRateOverride = 0;
            GameTimeManagerAPI.Instance.OnTick -= OnTick;
        }
    }
}
