using System.Numerics;

namespace QSP;

/// <summary>General-purpose extension methods.</summary>
public static class Extensions
{
    /// <summary>Enumerates integers from <paramref name="start"/> to <paramref name="end"/> inclusive.</summary>
    public static IEnumerable<T> EnumerateTo<T>(this T start, T end) where T : IBinaryInteger<T>
    {
        for (T i = start; i <= end; i++)
            yield return i;
    }
}
