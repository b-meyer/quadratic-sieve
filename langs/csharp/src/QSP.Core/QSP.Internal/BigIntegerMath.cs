using System.Numerics;

namespace QSP.Internal;

internal static class BigIntegerMath
{
    /// <summary>Returns the integer square root (floor) of <paramref name="value"/>.</summary>
    internal static BigInteger Sqrt(BigInteger value)
    {
        if (value <= 4503599761588223UL)
        {
            if (value.Sign < 0)
                throw new ArgumentOutOfRangeException(nameof(value), "Value must be non-negative.");
            return (ulong)Math.Sqrt((ulong)value);
        }

        BigInteger root;
        var byteLen = value.ToByteArray().Length;
        if (byteLen < 128)
            root = (BigInteger)Math.Sqrt((double)value);
        else
            root = (BigInteger)Math.Sqrt((double)(value >> (byteLen - 127) * 8)) << (byteLen - 127) * 4;

        while (true)
        {
            var root2 = value / root + root >> 1;
            if ((root2 == root || root2 == root + 1) && IsSqrt(value, root))
                return root;
            root = value / root2 + root2 >> 1;
            if ((root == root2 || root == root2 + 1) && IsSqrt(value, root2))
                return root2;
        }
    }

    private static bool IsSqrt(BigInteger value, BigInteger root)
    {
        var lowerBound = root * root;
        return value >= lowerBound && value <= lowerBound + (root << 1);
    }
}
