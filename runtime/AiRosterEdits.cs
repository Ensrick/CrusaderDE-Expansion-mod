using System;
using System.Collections.Generic;
using System.Reflection;
using System.Runtime.InteropServices;
using BepInEx.Logging;
using SHCDESE.API;
using SHCDESE.Interop;

namespace RangerPrototype
{
    /// <summary>
    /// AI-08. Per-lord edits to the live AIC table (`gAILordManager`, RVA 0x404C950, 0x5E4 bytes per
    /// lord, indexed by `AILords`; SE exposes it as `GameAIManagerAPI.GetAICArray()` over
    /// `InternalAIC`). The table is filled once at DLL load and read live by the AI, so a write
    /// lasts the whole game session: every entry snapshots the value it found first, writes only
    /// when the field still holds that original (cooperative, the Serpens66 AIAttackTest rule:
    /// change only owned fields, never accumulate), and puts the original back on unload.
    /// First use: give Bullseye an Archer defender slot so he can field Rangers (AI_LORDS.md 3.3).
    /// </summary>
    internal sealed unsafe class AiRosterEdits : IDisposable
    {
        private sealed class Entry
        {
            internal global::Enums.AILords Lord;
            internal string Field;
            internal int Offset, Value, Original;
            internal bool Snapshotted, Written;
        }

        private readonly ManualLogSource log;
        private readonly object engineLock;
        private readonly List<Entry> entries = new List<Entry>();
        private bool disposed;

        internal AiRosterEdits(ManualLogSource log, IEnumerable<AiRosterEdit> edits)
        {
            this.log = log ?? throw new ArgumentNullException(nameof(log));
            engineLock = typeof(global::EngineInterface).GetField("threadLock", BindingFlags.Static | BindingFlags.NonPublic)?.GetValue(null)
                ?? throw new MissingFieldException("EngineInterface.threadLock");
            foreach (AiRosterEdit edit in edits ?? new AiRosterEdit[0])
            {
                if (!Enum.TryParse(edit.Lord, false, out global::Enums.AILords lord) ||
                    !Enum.IsDefined(typeof(global::Enums.AILords), lord) || (int)lord <= 0)
                {
                    log.LogWarning("AI_ROSTER_EDIT ignored: unknown lord " + edit.Lord + ".");
                    continue;
                }
                FieldInfo field = typeof(InternalAIC).GetField(edit.Field ?? "", BindingFlags.Public | BindingFlags.Instance);
                if (field == null || field.FieldType != typeof(int))
                {
                    log.LogWarning("AI_ROSTER_EDIT ignored: " + edit.Lord + "." + edit.Field + " is not an InternalAIC Int32 field.");
                    continue;
                }
                entries.Add(new Entry
                {
                    Lord = lord, Field = edit.Field, Value = edit.Value,
                    Offset = (int)Marshal.OffsetOf(typeof(InternalAIC), edit.Field)
                });
            }
        }

        internal int Count => entries.Count;

        /// <summary>Writes every entry whose field still holds the original value. Safe to call at each map start.</summary>
        internal void Apply(string when)
        {
            if (disposed || entries.Count == 0) return;
            lock (engineLock)
            {
                Span<InternalAIC> table;
                try { table = GameAIManagerAPI.Instance.GetAICArray().AsSpan(); }
                catch (Exception error)
                {
                    log.LogWarning("AI_ROSTER_EDIT unavailable (" + when + "): AIC table not readable: " + error.Message);
                    return;
                }
                foreach (Entry entry in entries)
                {
                    int index = (int)entry.Lord;
                    if (index <= 0 || index >= table.Length)
                    {
                        log.LogWarning("AI_ROSTER_EDIT skipped: " + entry.Lord + " is outside the AIC table (" + table.Length + " records).");
                        continue;
                    }
                    fixed (InternalAIC* record = &table[index])
                    {
                        int* field = (int*)((byte*)record + entry.Offset);
                        int current = *field;
                        if (!entry.Snapshotted) { entry.Original = current; entry.Snapshotted = true; }
                        if (current == entry.Value)
                        {
                            if (!entry.Written)
                            {
                                entry.Written = true;
                                log.LogInfo("AI_ROSTER_EDIT " + when + ": " + entry.Lord + "." + entry.Field + " already " + current + "; nothing written.");
                            }
                            continue;
                        }
                        if (current != entry.Original)
                        {
                            log.LogWarning("AI_ROSTER_EDIT " + when + ": " + entry.Lord + "." + entry.Field + " is " + current +
                                " (another mod changed it from " + entry.Original + "); left alone.");
                            continue;
                        }
                        *field = entry.Value;
                        entry.Written = true;
                        log.LogInfo("AI_ROSTER_EDIT " + when + ": " + entry.Lord + "." + entry.Field + " (+0x" + entry.Offset.ToString("X") + ") " +
                            current + " -> " + entry.Value + ".");
                    }
                }
            }
        }

        /// <summary>Puts back every original still shadowed by this mod's value.</summary>
        internal void Restore(string when)
        {
            if (entries.Count == 0) return;
            lock (engineLock)
            {
                Span<InternalAIC> table;
                try { table = GameAIManagerAPI.Instance.GetAICArray().AsSpan(); }
                catch (Exception error)
                {
                    log.LogWarning("AI_ROSTER_EDIT restore unavailable (" + when + "): " + error.Message);
                    return;
                }
                foreach (Entry entry in entries)
                {
                    if (!entry.Written) continue;
                    int index = (int)entry.Lord;
                    if (index <= 0 || index >= table.Length) continue;
                    fixed (InternalAIC* record = &table[index])
                    {
                        int* field = (int*)((byte*)record + entry.Offset);
                        if (*field == entry.Value)
                        {
                            *field = entry.Original;
                            log.LogInfo("AI_ROSTER_EDIT restored (" + when + "): " + entry.Lord + "." + entry.Field + " " + entry.Value + " -> " + entry.Original + ".");
                        }
                        else
                            log.LogWarning("AI_ROSTER_EDIT not restored (" + when + "): " + entry.Lord + "." + entry.Field + " is " + *field +
                                ", not this mod's " + entry.Value + "; left alone.");
                        entry.Written = false;
                    }
                }
            }
        }

        public void Dispose()
        {
            if (disposed) return;
            try { Restore("unload"); }
            catch (Exception error) { log.LogWarning("AI_ROSTER_EDIT restore failed on unload: " + error.Message); }
            disposed = true;
        }
    }
}
