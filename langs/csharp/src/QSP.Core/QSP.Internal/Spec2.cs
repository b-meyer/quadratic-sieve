using System.Numerics;

namespace QSP.Internal;

/// <summary>Spec v2 helpers shared by both factorizers: guards, primality, modular square roots.</summary>
internal static class Spec2
{
    /// <summary>Guard 3: trial division by every prime below this bound.</summary>
    internal const int TrialDivisionBound = 100;

    internal static readonly int[] SmallPrimes = PrimesUpTo(TrialDivisionBound - 1);

    // First 13 primes: deterministic for every n < 3.317e24 (so for all of ulong), strong probable prime above.
    private static readonly int[] MillerRabinBases = [2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37, 41];

    internal static int[] PrimesUpTo(int limit)
    {
        if (limit < 2)
            return [];
        var composite = new bool[limit + 1];
        var primes = new List<int>();
        for (int i = 2; i <= limit; i++)
        {
            if (composite[i])
                continue;
            primes.Add(i);
            for (long j = (long)i * i; j <= limit; j += i)
                composite[j] = true;
        }
        return [.. primes];
    }

    /// <summary>Floor integer square root (Newton iteration, exact for any size).</summary>
    internal static BigInteger ISqrt(BigInteger n)
    {
        if (n.Sign < 0)
            throw new ArgumentOutOfRangeException(nameof(n), "Value must be non-negative.");
        if (n < 2)
            return n;
        var x = BigInteger.One << (int)((n.GetBitLength() + 1) / 2);
        while (true)
        {
            var y = (x + n / x) >> 1;
            if (y >= x)
                return x;
            x = y;
        }
    }

    internal static ulong ISqrt(ulong n)
    {
        if (n < 2)
            return n;
        ulong r = (ulong)Math.Sqrt(n);
        while ((UInt128)r * r > n)
            r--;
        while ((UInt128)(r + 1) * (r + 1) <= n)
            r++;
        return r;
    }

    internal static bool IsProbablePrime(BigInteger n)
    {
        if (n < 2)
            return false;
        foreach (int p in MillerRabinBases)
        {
            if ((n % p).IsZero)
                return n == p;
        }
        var d = n - 1;
        int s = 0;
        while (d.IsEven)
        {
            d >>= 1;
            s++;
        }
        var nMinus1 = n - 1;
        foreach (int a in MillerRabinBases)
        {
            var x = BigInteger.ModPow(a, d, n);
            if (x.IsOne || x == nMinus1)
                continue;
            bool witness = true;
            for (int r = 1; r < s; r++)
            {
                x = x * x % n;
                if (x == nMinus1)
                {
                    witness = false;
                    break;
                }
            }
            if (witness)
                return false;
        }
        return true;
    }

    internal static bool IsProbablePrime(ulong n)
    {
        if (n < 2)
            return false;
        foreach (int p in MillerRabinBases)
        {
            if (n % (ulong)p == 0)
                return n == (ulong)p;
        }
        ulong d = n - 1;
        int s = 0;
        while ((d & 1) == 0)
        {
            d >>= 1;
            s++;
        }
        foreach (int a in MillerRabinBases)
        {
            ulong x = PowMod((ulong)a, d, n);
            if (x == 1 || x == n - 1)
                continue;
            bool witness = true;
            for (int r = 1; r < s; r++)
            {
                x = MulMod(x, x, n);
                if (x == n - 1)
                {
                    witness = false;
                    break;
                }
            }
            if (witness)
                return false;
        }
        return true;
    }

    private static ulong MulMod(ulong a, ulong b, ulong m) => (ulong)((UInt128)a * b % m);

    private static ulong PowMod(ulong b, ulong e, ulong m)
    {
        ulong result = 1;
        b %= m;
        while (e > 0)
        {
            if ((e & 1) == 1)
                result = MulMod(result, b, m);
            b = MulMod(b, b, m);
            e >>= 1;
        }
        return result;
    }

    /// <summary>Smallest prime p &lt; <see cref="TrialDivisionBound"/> with p &lt; n dividing n, or 0.</summary>
    internal static int SmallestSmallFactor(BigInteger n)
    {
        foreach (int p in SmallPrimes)
        {
            if (n <= p)
                return 0;
            if ((n % p).IsZero)
                return p;
        }
        return 0;
    }

    internal static int SmallestSmallFactor(ulong n)
    {
        foreach (int p in SmallPrimes)
        {
            if (n <= (ulong)p)
                return 0;
            if (n % (ulong)p == 0)
                return p;
        }
        return 0;
    }

    private static long PowModLong(long b, long e, long m)
    {
        long result = 1;
        b %= m;
        while (e > 0)
        {
            if ((e & 1) == 1)
                result = result * b % m;
            b = b * b % m;
            e >>= 1;
        }
        return result;
    }

    /// <summary>Tonelli-Shanks: r with r*r ≡ a (mod p) for an odd prime p &lt; 2^31, or -1 if a is a non-residue.</summary>
    internal static int SqrtModPrime(long a, long p)
    {
        a %= p;
        if (a == 0)
            return 0;
        if (PowModLong(a, (p - 1) / 2, p) != 1)
            return -1;
        if (p % 4 == 3)
            return (int)PowModLong(a, (p + 1) / 4, p);
        long q = p - 1;
        int s = 0;
        while ((q & 1) == 0)
        {
            q >>= 1;
            s++;
        }
        long z = 2;
        while (PowModLong(z, (p - 1) / 2, p) != p - 1)
            z++;
        int m = s;
        long c = PowModLong(z, q, p), t = PowModLong(a, q, p), r = PowModLong(a, (q + 1) / 2, p);
        while (t != 1)
        {
            int i = 0;
            long t2 = t;
            while (t2 != 1)
            {
                t2 = t2 * t2 % p;
                i++;
            }
            long b = PowModLong(c, 1L << (m - i - 1), p);
            m = i;
            c = b * b % p;
            t = t * c % p;
            r = r * b % p;
        }
        return (int)r;
    }
}
