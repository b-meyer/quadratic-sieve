namespace QSP.Internal;

/// <summary>
/// Spec v2 stage 5: bit-packed (ulong[]) GF(2) elimination that reports dependencies online.
/// Each added parity vector is reduced against pivot rows (pivot = highest set bit). When it reduces
/// to zero, the combination of relations that produced it is returned as a bitset over relation indices.
/// Every report is a distinct null-space basis vector, so any nullity works and no <c>1 &lt;&lt; Nullity</c> exists.
/// </summary>
internal sealed class Gf2Basis(int width)
{
    private readonly ulong[]?[] _rows = new ulong[]?[width];
    private readonly ulong[]?[] _history = new ulong[]?[width];

    internal int Count { get; private set; }

    internal int Rank { get; private set; }

    /// <summary>Adds a relation (its <paramref name="parity"/> array is consumed). Returns a dependency or null.</summary>
    internal ulong[]? Add(ulong[] parity)
    {
        var history = new ulong[(Count >> 6) + 1];
        history[Count >> 6] |= 1UL << (Count & 63);
        Count++;
        while (true)
        {
            int pivot = HighestBit(parity);
            if (pivot < 0)
                return history;
            var row = _rows[pivot];
            if (row is null)
            {
                _rows[pivot] = parity;
                _history[pivot] = history;
                Rank++;
                return null;
            }
            for (int w = 0; w < parity.Length; w++)
                parity[w] ^= row[w];
            history = Xor(history, _history[pivot]!);
        }
    }

    internal static ulong[] Xor(ulong[] a, ulong[] b)
    {
        var longer = a.Length >= b.Length ? a : b;
        var shorter = ReferenceEquals(longer, a) ? b : a;
        var result = (ulong[])longer.Clone();
        for (int i = 0; i < shorter.Length; i++)
            result[i] ^= shorter[i];
        return result;
    }

    private static int HighestBit(ulong[] v)
    {
        for (int w = v.Length - 1; w >= 0; w--)
        {
            if (v[w] != 0)
                return (w << 6) + 63 - System.Numerics.BitOperations.LeadingZeroCount(v[w]);
        }
        return -1;
    }
}
