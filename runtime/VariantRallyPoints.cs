using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text;

namespace RangerPrototype
{
    /// <summary>
    /// RALLY-01. Each unit variant's own Barracks assembly point, per player, exactly as native
    /// keeps one per troop category: a tile (x, y) where 0 means "no flag, use the training
    /// grounds", plus the formation counter native keeps beside it. Pure managed state; the
    /// native side (<c>NativeVariantRally</c>) swaps these into the carrier's slot for the span of
    /// one native call and restores the carrier's own flag afterwards. Saved with the mod's
    /// save-data handler so a flag survives save/load like a native one.
    /// </summary>
    internal sealed class VariantRallyPoints
    {
        private const int Magic = 0x594C4C52; // "RLLY"
        private const int Version = 1;
        private const int MaxPlayers = 9;   // native player blocks are 0..8 (0 unused)
        private const int MaxVariants = 64;
        private const int MaxKeyBytes = 128;
        private static readonly UTF8Encoding StrictUtf8 = new UTF8Encoding(false, true);
        private readonly object gate = new object();
        private Dictionary<string, Slot[]> slots = new Dictionary<string, Slot[]>(StringComparer.Ordinal);

        private struct Slot
        {
            public short X, Y;
            public int Counter;
        }

        /// <summary>True with the flag tile when this variant has a flag for the player; (0,0) and false otherwise.</summary>
        public bool TryGet(string variantKey, int player, out short x, out short y)
        {
            x = y = 0;
            if (string.IsNullOrEmpty(variantKey) || player < 0 || player >= MaxPlayers) return false;
            lock (gate)
            {
                if (!slots.TryGetValue(variantKey, out Slot[] perPlayer)) return false;
                x = perPlayer[player].X; y = perPlayer[player].Y;
                return x != 0 || y != 0;
            }
        }

        /// <summary>Stores a flag; (0,0) clears it, which is what native writes when the flag is
        /// dropped on the player's own Barracks.</summary>
        public void Set(string variantKey, int player, short x, short y)
        {
            ValidateKey(variantKey);
            if (player < 0 || player >= MaxPlayers) throw new ArgumentOutOfRangeException(nameof(player));
            if (x < 0 || y < 0) throw new ArgumentOutOfRangeException("Rally tiles are never negative.");
            lock (gate)
            {
                Slot[] perPlayer = Ensure(variantKey);
                perPlayer[player].X = x; perPlayer[player].Y = y;
            }
        }

        public int GetCounter(string variantKey, int player)
        {
            if (string.IsNullOrEmpty(variantKey) || player < 0 || player >= MaxPlayers) return 0;
            lock (gate) return slots.TryGetValue(variantKey, out Slot[] perPlayer) ? perPlayer[player].Counter : 0;
        }

        public void SetCounter(string variantKey, int player, int counter)
        {
            ValidateKey(variantKey);
            if (player < 0 || player >= MaxPlayers) throw new ArgumentOutOfRangeException(nameof(player));
            lock (gate) Ensure(variantKey)[player].Counter = counter;
        }

        public int Count { get { lock (gate) return slots.Values.Sum(p => p.Count(s => s.X != 0 || s.Y != 0)); } }

        public void Clear() { lock (gate) slots.Clear(); }

        private Slot[] Ensure(string variantKey)
        {
            if (!slots.TryGetValue(variantKey, out Slot[] perPlayer))
            {
                if (slots.Count >= MaxVariants) throw new InvalidOperationException("Too many rally variants.");
                slots[variantKey] = perPlayer = new Slot[MaxPlayers];
            }
            return perPlayer;
        }

        public byte[] Save()
        {
            lock (gate)
            using (var stream = new MemoryStream())
            using (var writer = new BinaryWriter(stream))
            {
                // v1: magic, version, variant count, then per variant (sorted by key): UTF-8 key,
                // and for players 0..8: x (int16), y (int16), counter (int32).
                writer.Write(Magic); writer.Write(Version);
                writer.Write(slots.Count);
                foreach (var pair in slots.OrderBy(pair => pair.Key, StringComparer.Ordinal))
                {
                    byte[] key = StrictUtf8.GetBytes(pair.Key);
                    writer.Write(key.Length); writer.Write(key);
                    for (int player = 0; player < MaxPlayers; player++)
                    {
                        writer.Write(pair.Value[player].X);
                        writer.Write(pair.Value[player].Y);
                        writer.Write(pair.Value[player].Counter);
                    }
                }
                return stream.ToArray();
            }
        }

        public void Load(byte[] data)
        {
            if (data == null) throw new ArgumentNullException(nameof(data));
            using (var stream = new MemoryStream(data, false))
            using (var reader = new BinaryReader(stream))
            {
                try
                {
                    if (reader.ReadInt32() != Magic) throw new InvalidDataException("Unsupported rally save data.");
                    if (reader.ReadInt32() != Version) throw new InvalidDataException("Unsupported rally save version.");
                    int count = reader.ReadInt32();
                    if (count < 0 || count > MaxVariants) throw new InvalidDataException("Invalid rally variant count.");
                    var loaded = new Dictionary<string, Slot[]>(StringComparer.Ordinal);
                    for (int i = 0; i < count; i++)
                    {
                        int keyBytes = reader.ReadInt32();
                        if (keyBytes <= 0 || keyBytes > MaxKeyBytes) throw new InvalidDataException("Invalid rally variant key.");
                        byte[] bytes = reader.ReadBytes(keyBytes);
                        if (bytes.Length != keyBytes) throw new InvalidDataException("Truncated rally variant key.");
                        string key;
                        try { key = StrictUtf8.GetString(bytes); }
                        catch (DecoderFallbackException error) { throw new InvalidDataException("Invalid rally key encoding.", error); }
                        if (!IsValidKey(key) || loaded.ContainsKey(key)) throw new InvalidDataException("Invalid or duplicate rally variant key.");
                        var perPlayer = new Slot[MaxPlayers];
                        for (int player = 0; player < MaxPlayers; player++)
                        {
                            perPlayer[player].X = reader.ReadInt16();
                            perPlayer[player].Y = reader.ReadInt16();
                            perPlayer[player].Counter = reader.ReadInt32();
                            if (perPlayer[player].X < 0 || perPlayer[player].Y < 0 || perPlayer[player].X >= 800 || perPlayer[player].Y >= 800)
                                throw new InvalidDataException("Rally tile out of range.");
                        }
                        loaded.Add(key, perPlayer);
                    }
                    if (stream.Position != stream.Length) throw new InvalidDataException("Trailing rally save data.");
                    lock (gate) slots = loaded;
                }
                catch (EndOfStreamException error)
                {
                    throw new InvalidDataException("Truncated rally save data.", error);
                }
            }
        }

        private static void ValidateKey(string key)
        {
            if (!IsValidKey(key)) throw new ArgumentException("Invalid variant key.", nameof(key));
        }

        // Same namespace:name shape VariantIdentities accepts.
        private static bool IsValidKey(string key)
        {
            if (string.IsNullOrEmpty(key) || key.Length > MaxKeyBytes) return false;
            int separator = key.IndexOf(':');
            if (separator <= 0 || separator >= key.Length - 1 || key.IndexOf(':', separator + 1) >= 0) return false;
            for (int i = 0; i < key.Length; i++)
            {
                if (i == separator) continue;
                char c = key[i];
                if (!((c >= 'a' && c <= 'z') || (c >= '0' && c <= '9') ||
                      (i != 0 && i != separator + 1 && (c == '-' || c == '_' || c == '.')))) return false;
            }
            return true;
        }
    }
}
