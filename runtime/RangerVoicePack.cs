using System;
using System.Collections.Generic;
using System.IO;
using System.Security.Cryptography;
using System.Text;
using UnityEngine;

namespace RangerPrototype
{
    /// <summary>
    /// ASSET-01. Reads `RangerVoices.dat` and turns one clip at a time into a Unity AudioClip,
    /// entirely in memory.
    ///
    /// Why this exists. The mod needs the donor voice lines, but shipping 65 loose
    /// <c>Ranger_*.wav</c> files means shipping 65 byte-identical copies of Firefly's originals in
    /// a folder, ready to drag out. Of everything in the package that is the one artefact with no
    /// argument behind it - the sprites are at least re-rendered from a model, a wav is the
    /// original. Written by <c>scripts/build-voice-pack.py</c>, which holds the format.
    ///
    /// <para><b>This is obfuscation, not security.</b> <see cref="KeyMaterial"/> is right here in
    /// the assembly, and while a line plays its samples are in memory. Anyone determined can
    /// recover the audio and that is accepted. What it changes is that the distributed package
    /// contains no playable audio file, and none is ever written to disk at runtime.</para>
    ///
    /// <para>The keystream is SHA-256(key || nonce || counter) in 32-byte blocks XORed with the
    /// PCM - mirrored exactly in the Python builder, and needing nothing outside the standard
    /// library on either side.</para>
    /// </summary>
    internal sealed class RangerVoicePack : IDisposable
    {
        /// <summary>Ranger marker prefix. <c>MyAudioManager.LoadClip</c> is hooked to recognise it.</summary>
        internal const string RangerPathPrefix = "rangerpack://";
        /// <summary>
        /// UNIT-05d. This container's marker prefix: each variant's pack (Ranger, Hobilar) owns its
        /// own, so one LoadClip detour can tell which container a marker belongs to.
        /// </summary>
        internal string PathPrefix { get; }
        private const string KeyMaterial = "CrusaderDE-Expansion-mod/RangerVoices/v1";
        private static readonly byte[] Magic = Encoding.ASCII.GetBytes("RNGRVOX1");

        private sealed class Entry
        {
            internal int SampleRate;
            internal int Channels;
            internal int Samples;
            internal byte[] Nonce;
            internal byte[] Payload;
        }

        private readonly Dictionary<string, Entry> entries =
            new Dictionary<string, Entry>(StringComparer.OrdinalIgnoreCase);
        private readonly Dictionary<string, AudioClip> built =
            new Dictionary<string, AudioClip>(StringComparer.OrdinalIgnoreCase);
        private readonly byte[] key;
        private bool disposed;

        internal int Count => entries.Count;
        internal IEnumerable<string> Names => entries.Keys;

        private RangerVoicePack(byte[] key, string pathPrefix) { this.key = key; PathPrefix = pathPrefix; }

        /// <summary>Loads the container, or returns null when it is absent or unreadable.</summary>
        internal static RangerVoicePack TryLoad(string path, Action<string> warn,
            string pathPrefix = RangerPathPrefix, string displayName = "Ranger", string fallbackNote = "falling back to loose clips if present")
        {
            try
            {
                if (!File.Exists(path)) return null;
                byte[] raw = File.ReadAllBytes(path);
                if (raw.Length < Magic.Length + 4) throw new InvalidDataException("container too short");
                for (int i = 0; i < Magic.Length; i++)
                    if (raw[i] != Magic[i]) throw new InvalidDataException("bad magic");

                byte[] key;
                using (var sha = SHA256.Create()) key = sha.ComputeHash(Encoding.UTF8.GetBytes(KeyMaterial));
                var pack = new RangerVoicePack(key, pathPrefix);

                int offset = Magic.Length;
                int count = BitConverter.ToInt32(raw, offset); offset += 4;
                if (count <= 0 || count > 4096) throw new InvalidDataException("implausible clip count " + count);
                for (int i = 0; i < count; i++)
                {
                    int nameLength = BitConverter.ToUInt16(raw, offset); offset += 2;
                    string name = Encoding.UTF8.GetString(raw, offset, nameLength); offset += nameLength;
                    var entry = new Entry
                    {
                        SampleRate = BitConverter.ToInt32(raw, offset),
                        Channels = BitConverter.ToUInt16(raw, offset + 4),
                        Samples = BitConverter.ToInt32(raw, offset + 6),
                    };
                    offset += 10;
                    entry.Nonce = new byte[16];
                    Buffer.BlockCopy(raw, offset, entry.Nonce, 0, 16); offset += 16;
                    int payloadLength = BitConverter.ToInt32(raw, offset); offset += 4;
                    if (payloadLength < 0 || offset + payloadLength > raw.Length)
                        throw new InvalidDataException("clip " + name + " runs past the container");
                    entry.Payload = new byte[payloadLength];
                    Buffer.BlockCopy(raw, offset, entry.Payload, 0, payloadLength); offset += payloadLength;
                    if (entry.SampleRate <= 0 || entry.Channels < 1 || entry.Channels > 2 || entry.Samples <= 0)
                        throw new InvalidDataException("clip " + name + " has an implausible header");
                    pack.entries[name] = entry;
                }
                return pack;
            }
            catch (Exception ex)
            {
                warn?.Invoke(displayName + " voice pack could not be read (" + ex.Message +
                             "); " + fallbackNote + ".");
                return null;
            }
        }

        internal bool Contains(string name) => entries.ContainsKey(name);

        /// <summary>
        /// Builds - and then caches - the AudioClip for one clip. Unity requires this on the main
        /// thread, which is where every caller already is.
        /// </summary>
        internal AudioClip GetClip(string name) => GetClip(name, out _);

        /// <summary>
        /// AUDIO-03. Same as <see cref="GetClip(string)"/>, and reports where the clip came from:
        /// <c>hit</c> (cached AudioClip reused), <c>built</c> (first build), <c>rebuilt-destroyed</c>
        /// (a cached clip had been destroyed by Unity and was rebuilt), <c>missing</c>,
        /// <c>short-payload</c> or <c>disposed</c>. Diagnostics only; behaviour is unchanged.
        /// </summary>
        internal AudioClip GetClip(string name, out string cacheState)
        {
            cacheState = "disposed";
            if (disposed) return null;
            bool hadEntry = built.TryGetValue(name, out AudioClip cached);
            // AUDIO-03 root cause (LogOutput 2026-09-23, `cache=hit samples=0 ch=0`): after a
            // speech clip plays, the game's audio manager releases it, leaving a live AudioClip
            // with no samples. Reusing it played silence, and every later use of that line stayed
            // silent. Only a clip that still carries samples is reused; an emptied one is rebuilt.
            bool emptied = hadEntry && cached != null && (cached.samples <= 0 || cached.channels <= 0);
            if (hadEntry && cached != null && !emptied) { cacheState = "hit"; return cached; }
            cacheState = "missing";
            if (!entries.TryGetValue(name, out Entry entry)) return null;
            cacheState = emptied ? "rebuilt-emptied" : hadEntry && !ReferenceEquals(cached, null) ? "rebuilt-destroyed" : hadEntry ? "rebuilt-null" : "built";

            byte[] pcm = new byte[entry.Payload.Length];
            Buffer.BlockCopy(entry.Payload, 0, pcm, 0, pcm.Length);
            using (var sha = SHA256.Create())
            {
                byte[] seed = new byte[key.Length + entry.Nonce.Length + 4];
                Buffer.BlockCopy(key, 0, seed, 0, key.Length);
                Buffer.BlockCopy(entry.Nonce, 0, seed, key.Length, entry.Nonce.Length);
                for (int offset = 0, counter = 0; offset < pcm.Length; offset += 32, counter++)
                {
                    seed[seed.Length - 4] = (byte)counter;
                    seed[seed.Length - 3] = (byte)(counter >> 8);
                    seed[seed.Length - 2] = (byte)(counter >> 16);
                    seed[seed.Length - 1] = (byte)(counter >> 24);
                    byte[] block = sha.ComputeHash(seed);
                    int span = Math.Min(32, pcm.Length - offset);
                    for (int i = 0; i < span; i++) pcm[offset + i] ^= block[i];
                }
            }

            int total = entry.Samples * entry.Channels;
            if (pcm.Length < total * 2)
            {
                cacheState = "short-payload";
                built[name] = null;
                return null;
            }
            float[] samples = new float[total];
            for (int i = 0; i < total; i++)
                samples[i] = BitConverter.ToInt16(pcm, i * 2) / 32768f;
            Array.Clear(pcm, 0, pcm.Length);

            AudioClip clip = AudioClip.Create(Path.GetFileNameWithoutExtension(name),
                entry.Samples, entry.Channels, entry.SampleRate, false);
            clip.SetData(samples, 0);
            built[name] = clip;
            return clip;
        }

        /// <summary>The string handed to the game in place of a file path.</summary>
        internal string MarkerFor(string name) => PathPrefix + name;

        /// <summary>Recovers the clip name from this pack's marker, or null for any other path.</summary>
        internal string NameFromMarker(string path) =>
            path != null && path.StartsWith(PathPrefix, StringComparison.OrdinalIgnoreCase)
                ? path.Substring(PathPrefix.Length) : null;

        public void Dispose()
        {
            if (disposed) return;
            disposed = true;
            foreach (AudioClip clip in built.Values)
                if (clip != null) UnityEngine.Object.Destroy(clip);
            built.Clear();
            entries.Clear();
        }
    }
}
