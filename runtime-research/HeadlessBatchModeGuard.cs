using System;
using System.IO;
using BepInEx.Logging;

namespace RangerPrototype
{
    /// <summary>
    /// SE-01 root-cause guard, headless runs only. In batch mode the game's own FPS overlay
    /// (CodeStage.AdvancedFPSCounter.AFPSCounter, CodeStage.AFPSCounter.Runtime.dll) throws a
    /// NullReferenceException on every frame (AFPSCounter.Update -> ProcessHotKey ->
    /// AFPSInputProxy.GetHotKeyDown: no keyboard device). Every managed NullReferenceException
    /// begins as a hardware access violation, and SE 2.8.0's native crash handler is a
    /// first-position vectored exception handler that writes a full ~188 MB minidump for each
    /// one before Mono turns it into the managed exception. Measured 2026-09-24 (run
    /// 20260924-034419): one .log + .dmp pair every ~1.0s, the Unity main thread at ~1 FPS,
    /// three native ticks per frame. Disabling the overlay component removes the exception,
    /// so the crash handler never fires. Nothing SE-side is touched.
    /// </summary>
    public sealed class HeadlessBatchModeGuard
    {
        public const string CounterTypeName = "CodeStage.AdvancedFPSCounter.AFPSCounter";
        private const float ScanIntervalSeconds = 1f;
        private readonly ManualLogSource log;
        private Type counterType;
        private bool typeSearched;
        private float nextScan;
        private int disabledTotal;

        public HeadlessBatchModeGuard(ManualLogSource log)
        {
            this.log = log ?? throw new ArgumentNullException(nameof(log));
        }

        /// <summary>SE 2.8.0 writes its per-exception reports here (BepInEx/crashdumps).</summary>
        public static string CrashDumpDirectory => Path.Combine(BepInEx.Paths.BepInExRootPath, "crashdumps");

        /// <summary>Files in the crash-dump folder, or -1 when unreadable. Cheap: a flat listing.</summary>
        public static int CountCrashDumpFiles()
        {
            try
            {
                string directory = CrashDumpDirectory;
                return Directory.Exists(directory) ? Directory.GetFiles(directory).Length : 0;
            }
            catch (Exception) { return -1; }
        }

        /// <summary>Unity thread. Finds and disables every live FPS-overlay component; rescans each
        /// second because scene changes can recreate it.</summary>
        public void Tick()
        {
            if (!UnityEngine.Application.isBatchMode) return;
            float now = UnityEngine.Time.realtimeSinceStartup;
            if (now < nextScan) return;
            nextScan = now + ScanIntervalSeconds;
            if (!typeSearched)
            {
                typeSearched = true;
                foreach (System.Reflection.Assembly assembly in AppDomain.CurrentDomain.GetAssemblies())
                {
                    try { counterType = assembly.GetType(CounterTypeName, false); }
                    catch (Exception) { counterType = null; }
                    if (counterType != null) break;
                }
                if (counterType == null)
                    log.LogWarning("RANGER_BATCH_GUARD: " + CounterTypeName + " not found in any loaded assembly; the per-frame " +
                        "exception guard is inactive. If RANGER_TICK_PACING shows ~1 frame/s and crashDumps growing, this is why.");
            }
            if (counterType == null) return;
            UnityEngine.Object[] counters;
            try { counters = UnityEngine.Object.FindObjectsOfType(counterType); }
            catch (Exception error)
            {
                log.LogWarning("RANGER_BATCH_GUARD: scan failed: " + error.Message);
                return;
            }
            foreach (UnityEngine.Object candidate in counters)
            {
                if (!(candidate is UnityEngine.Behaviour behaviour) || !behaviour.enabled) continue;
                try
                {
                    behaviour.enabled = false;
                    disabledTotal++;
                    log.LogInfo("RANGER_BATCH_GUARD: disabled " + CounterTypeName + " on '" + behaviour.gameObject.name +
                        "' (batch mode has no keyboard device; its per-frame NullReferenceException made SE 2.8.0's crash " +
                        "handler write a minidump every frame). Disabled so far: " + disabledTotal + ".");
                }
                catch (Exception error)
                {
                    log.LogWarning("RANGER_BATCH_GUARD: could not disable " + CounterTypeName + ": " + error.Message);
                }
            }
        }
    }
}
