using BepInEx.Logging;
using SHCDESE.API;
using SHCDESE.Interop;
using System;
using System.Reflection;
using System.Runtime.InteropServices;
using System.Security.Cryptography;

namespace RangerPrototype
{
    /// <summary>Silent native selection/queue contract audit on the disposable gameplay fixture.</summary>
    public sealed unsafe class HeadlessVoiceAudit
    {
        [UnmanagedFunctionPointer(CallingConvention.Cdecl)]
        private delegate void SelectDelegate(IntPtr manager, int player, int unit, int group);
        [UnmanagedFunctionPointer(CallingConvention.Cdecl)]
        private delegate void SpeechDelegate(IntPtr manager, int chimpType, int category, int target);
        [UnmanagedFunctionPointer(CallingConvention.Cdecl)]
        private delegate int SelectedDelegate(IntPtr manager, int startingUnit);
        [UnmanagedFunctionPointer(CallingConvention.Cdecl)]
        private delegate void SelectGroupDelegate(IntPtr manager, int group);
        private readonly ManualLogSource log;
        private readonly RangerAudioRuntime voices;
        private readonly Func<int, bool> isRanger;
        private readonly object engineLock;
        private readonly IntPtr units, sound, queuedFilename;
        private readonly SelectDelegate select;
        private readonly SpeechDelegate speech;
        private readonly SelectedDelegate selected;
        private readonly SelectGroupDelegate selectGroup;
        private bool completed;

        public HeadlessVoiceAudit(ManualLogSource log, RangerAudioRuntime voices, Func<int, bool> isRanger,
            IntPtr module, ReadOnlySpan<byte> image)
        {
            if (!UnityEngine.Application.isBatchMode) throw new InvalidOperationException("Voice audit requires batch mode.");
            this.log = log; this.voices = voices ?? throw new ArgumentNullException(nameof(voices)); this.isRanger = isRanger;
            engineLock = typeof(EngineInterface).GetField("threadLock", BindingFlags.NonPublic | BindingFlags.Static).GetValue(null);
            string actual;
            using (var hash = SHA256.Create())
                actual = BitConverter.ToString(hash.ComputeHash(image.Slice(0x18D460, 256).ToArray())).Replace("-", "").ToLowerInvariant();
            if (actual != "f587b4cd734d322a05198da91ac5d6eec405b816d6609fafe291187d73aa1083")
                throw new InvalidOperationException("Voice audit selected-unit anchor differs from audited binary.");
            using (var hash = SHA256.Create())
                actual = BitConverter.ToString(hash.ComputeHash(image.Slice(0x191A50, 256).ToArray())).Replace("-", "").ToLowerInvariant();
            if (actual != "76ff8f8a05c2ecf0ecf891c5fd092eaa95a3486775585d968be187811dcc6787")
                throw new InvalidOperationException("Voice audit native group-selection function differs from audited binary.");
            // The voice runtime has already fingerprinted the selection and speech entries.
            select = Marshal.GetDelegateForFunctionPointer<SelectDelegate>(IntPtr.Add(module, 0x1918A0));
            speech = Marshal.GetDelegateForFunctionPointer<SpeechDelegate>(IntPtr.Add(module, 0x3BC0));
            selected = Marshal.GetDelegateForFunctionPointer<SelectedDelegate>(IntPtr.Add(module, 0x18D460));
            selectGroup = Marshal.GetDelegateForFunctionPointer<SelectGroupDelegate>(IntPtr.Add(module, 0x191A50));
            units = IntPtr.Add(module, 0x67E8400);
            sound = IntPtr.Add(module, 0x64C4490);
            // EDF0 copies the filename into this speech-manager buffer immediately.
            queuedFilename = IntPtr.Add(module, 0x88E72D0 + 0x41A6);
        }

        public void Run()
        {
            if (completed) return;
            if (!UnityEngine.Application.isBatchMode || GameNetworkAPI.IsMultiplayerGame())
                throw new InvalidOperationException("Voice audit requires disposable singleplayer batch fixture.");
            lock (engineLock)
            {
                int rangerId = 0, ordinaryId = 0;
                Span<GameUnit> span = GameUnitManagerAPI.Instance.GetUnitsAsSpan();
                for (int i = 0; i < span.Length; i++)
                {
                    ref GameUnit unit = ref span[i];
                    if ((int)unit.r_AliveState != 2 || unit.r_UnitChimp != eChimps.CHIMP_TYPE_ARCHER || unit.r_ControllableForPlayerId != 1) continue;
                    if (isRanger(i + 1)) rangerId = i + 1; else ordinaryId = i + 1;
                }
                Require(rangerId > 0 && ordinaryId > 0, "Voice fixture needs its exact Ranger and ordinary Archer.");
                ref GameUnit ranger = ref span[rangerId - 1];
                ref GameUnit ordinary = ref span[ordinaryId - 1];
                int rangerGroup = checked((int)GameTribeManagerAPI.Instance.Create(1));
                int ordinaryGroup = checked((int)GameTribeManagerAPI.Instance.Create(1));
                Require(rangerGroup > 0 && ordinaryGroup > 0, "Native selection requires valid player-owned groups.");

                long captured = voices.CapturedCount;
                select(units, 1, rangerId, rangerGroup);
                Require(voices.CapturedCount == captured + 1 && voices.LastCapturedUnit == rangerId,
                    "Native Ranger selection did not capture its exact speaker.");
                string retainedMarker = Marshal.PtrToStringAnsi(queuedFilename);
                string retainedClip = voices.LastCapturedClip;
                Require(retainedMarker == "ranger:" + retainedClip, "Native speech queue did not copy the exact Ranger marker.");
                Require((ushort)ranger.r_UnitSelected != 0, "Native Ranger selection did not select the unit.");

                captured = voices.CapturedCount;
                select(units, 1, ordinaryId, ordinaryGroup);
                Require(voices.CapturedCount == captured, "Native ordinary selection acquired a Ranger voice.");
                string ordinaryQueued = Marshal.PtrToStringAnsi(queuedFilename);
                Require(!ordinaryQueued.StartsWith("ranger:", StringComparison.Ordinal), "Ordinary native queue retained a Ranger marker.");
                long ordinaryCalls = voices.OrdinaryCount;
                SFXManager.instance.playSpeech(1, ordinaryQueued, 1f);
                Require(voices.OrdinaryCount == ordinaryCalls + 1, "Ordinary speech did not retain the ordinary managed route.");

                // The original native string has now been overwritten by ordinary selection.
                // Consume the retained queue snapshot as GameMap's async render-state does.
                long consumed = voices.ConsumedCount;
                SFXManager.instance.playSpeech(1, retainedMarker, 1f);
                Require(voices.ConsumedCount == consumed + 1 && voices.LastConsumedClip == retainedClip,
                    "Delayed Ranger queue snapshot changed voice after ordinary selection.");

                // Native group selection clears the prior selected flags and selects the
                // actual group's members. Exercise each variant alone before mixed selection.
                selectGroup(units, rangerGroup);
                Require(selected(units, 1) == rangerId, "Native Ranger-only group selected another anchor.");
                VerifyOrderQueue(rangerId, true);
                selectGroup(units, ordinaryGroup);
                Require(selected(units, 1) == ordinaryId, "Native ordinary-only group selected another anchor.");
                VerifyOrderQueue(ordinaryId, false);
                int mixedGroup = checked((int)GameTribeManagerAPI.Instance.Create(1));
                Require(mixedGroup > 0, "Could not allocate the mixed-selection Ranger group.");
                select(units, 1, rangerId, mixedGroup);

                // Native18D460 is the order command's actual first-per-type anchor;
                // do not infer this from the most recent individual selection.
                int anchor = selected(units, 1);
                Require(anchor == ordinaryId || anchor == rangerId, "Mixed selection chose an unexpected troop anchor.");
                bool customAnchor = isRanger(anchor);
                VerifyOrderQueue(anchor, customAnchor);
                completed = true;
                log.LogInfo($"RANGER_VOICE_AUDIT_PASS: actual native selection+queue Ranger={rangerId}/{ranger.r_GlobalId}, ordinary={ordinaryId}/{ordinary.r_GlobalId}; delayed marker retained {retainedClip} after ordinary selection; Ranger-only/ordinary-only group orders and native mixed anchor={anchor}, custom={customAnchor}; silent managed consumption verified, audible playback untested.");
            }
        }

        private void VerifyOrderQueue(int anchor, bool custom)
        {
            string before = Marshal.PtrToStringAnsi(queuedFilename);
            long captured = voices.CapturedCount;
            // Native category6 is the move acknowledgement with three actual Arch_M clips.
            // Category1 has zero clips and would silently leave the previous queue unchanged.
            speech(sound, (int)eChimps.CHIMP_TYPE_ARCHER, 6, 0);
            string queued = Marshal.PtrToStringAnsi(queuedFilename);
            Require(queued != before, "Native move-order speech did not replace the queued filename.");
            Require(voices.CapturedCount == captured + (custom ? 1 : 0), "Native order voice did not follow its exact selected anchor.");
            Require(queued.StartsWith("ranger:", StringComparison.Ordinal) == custom, "Native order queue has the wrong variant.");
            if (custom) Require(voices.LastCapturedUnit == anchor, "Native order captured another Ranger.");
            SFXManager.instance.playSpeech(1, queued, 1f);
        }

        private static void Require(bool value, string reason)
        {
            if (!value) throw new InvalidOperationException(reason);
        }
    }
}
