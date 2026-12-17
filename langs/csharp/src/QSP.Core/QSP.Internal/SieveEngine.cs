using System.Numerics;

namespace QSP.Internal;

/// <summary>
/// Spec v2 stages 1-7 for an odd, non-square composite that has no prime factor below 100:
/// Legendre-filtered factor base, Tonelli-Shanks roots, log-sieve over blocks, bit-packed GF(2)
/// elimination with online dependencies, basis-then-XOR combinations, and an adaptive bound.
/// Generic over the sieve value type (<c>ulong</c> or <c>BigInteger</c>); the final congruence-of-squares
/// arithmetic always runs in <see cref="BigInteger"/>.
/// </summary>
internal static class SieveEngine
{
    internal const int MinBound = 30;
    internal const double BoundFactor = 3.0;
    internal const double ExtraSlackBits = 4.0;

    /// <summary>Stage 3 log-sieve threshold slack: 4 + 1.1 * log2(B) bits (v2 tuning pass).</summary>
    internal const double SlackFactor = 1.1;

    /// <summary>Stage 3 candidate budget per attempt: 2^16 * (|FB| + 16) positions (v2 tuning pass).</summary>
    internal const int SieveBudgetShift = 16;

    /// <summary>Stage 3 log table scale: accumulators hold round(log2(p) * 16) (integers, identical in every language).</summary>
    internal const int LogScale = 16;
    internal const int FirstBlock = 1 << 10;
    internal const int MaxBlock = 1 << 15;
    internal const int MaxCombinationWeight = 3;
    internal const int MaxCombinationsPerDependency = 256;

    /// <summary>Spec v2 stage 1: B = max(30, ceil(3 * exp(0.5 * sqrt(ln N * ln ln N)))).</summary>
    internal static int PrimeBound(double lnN) =>
        (int)Math.Max(MinBound, Math.Ceiling(BoundFactor * Math.Exp(0.5 * Math.Sqrt(lnN * Math.Log(lnN)))));

    internal static int MaxBoundDoublings { get; set; } = 10;

    /// <summary>Returns a non-trivial divisor of <paramref name="n"/>; <paramref name="bound"/> 0 selects the spec bound.</summary>
    internal static T SieveFactor<T>(T n, int bound = 0, StageProfile? profile = null) where T : struct, IBinaryInteger<T>
    {
        profile ??= new StageProfile();
        var nBig = BigInteger.CreateChecked(n);
        int b = bound > 0 ? bound : PrimeBound(BigInteger.Log(nBig));
        for (int attempt = 0; attempt < MaxBoundDoublings; attempt++, b = checked(b * 2))
        {
            if (TryAttempt(n, nBig, b, profile, out T d))
                return d;
        }
        throw new InvalidOperationException($"No dependency produced a non-trivial factor of N={nBig}.");
    }

    /// <summary>Stage 2: primes p &lt;= bound with (N/p) = 1 (p = 2 for odd N), plus one root each; or a divisor found on the way.</summary>
    internal static bool BuildFactorBase(BigInteger n, int bound, out int[] primes, out int[] roots, out int divisor)
    {
        var ps = new List<int>();
        var rs = new List<int>();
        divisor = 0;
        foreach (int p in Spec2.PrimesUpTo(bound))
        {
            int nm = (int)(n % p);
            if (nm == 0)
            {
                primes = roots = [];
                divisor = p;
                return false;
            }
            if (p == 2)
            {
                ps.Add(2);
                rs.Add(1);
                continue;
            }
            int r = Spec2.SqrtModPrime(nm, p);
            if (r >= 0)
            {
                ps.Add(p);
                rs.Add(r);
            }
        }
        primes = [.. ps];
        roots = [.. rs];
        return true;
    }

    private static bool TryAttempt<T>(T n, BigInteger nBig, int bound, StageProfile prof, out T divisor) where T : struct, IBinaryInteger<T>
    {
        divisor = default;
        prof.BeginAttempt(bound);
        long t0 = StageProfile.Now();
        if (!BuildFactorBase(nBig, bound, out var primes, out var roots, out int small))
        {
            prof.AddFactorBase(t0);
            divisor = T.CreateChecked(small);
            return true;
        }
        if (primes.Length == 0)
        {
            prof.AddFactorBase(t0);
            return false;
        }

        int fb = primes.Length;
        var primeT = new T[fb];
        var logs = new int[fb];
        for (int i = 0; i < fb; i++)
        {
            primeT[i] = T.CreateChecked(primes[i]);
            logs[i] = (int)Math.Round(Math.Log2(primes[i]) * LogScale, MidpointRounding.ToEven);
        }
        prof.FbSize = fb;
        prof.AddFactorBase(t0);
        double slack = ExtraSlackBits + SlackFactor * Math.Log2(bound);
        long budget = (1L << SieveBudgetShift) * (fb + 16);
        T x0 = T.CreateChecked(Spec2.ISqrt(nBig) + 1); // n is not a perfect square, so Q(x0) > 0
        int words = (fb + 63) >> 6;
        var basis = new Gf2Basis(fb);
        var xs = new List<BigInteger>();
        var exps = new List<int[]>();
        var dependencies = new List<ulong[]>();
        var acc = new int[MaxBlock];

        long offset = 0;
        int size = FirstBlock;
        while (offset < budget)
        {
            T start = x0 + T.CreateChecked(offset);
            t0 = StageProfile.Now();
            Array.Clear(acc, 0, size);
            for (int idx = 0; idx < fb; idx++)
            {
                int p = primes[idx], r = roots[idx];
                int sm = int.CreateTruncating(start % primeT[idx]);
                int lp = logs[idx];
                int i0 = (r - sm) % p;
                if (i0 < 0) i0 += p;
                for (int pos = i0; pos < size; pos += p)
                    acc[pos] += lp;
                if (p != 2)
                {
                    int j0 = (p - r - sm) % p;
                    if (j0 < 0) j0 += p;
                    for (int pos = j0; pos < size; pos += p)
                        acc[pos] += lp;
                }
            }
            T qStart = start * start - n;
            double threshold = Math.Ceiling((int.CreateChecked(T.Log2(qStart)) - slack) * LogScale);
            prof.AddSieve(t0);
            for (int i = 0; i < size; i++)
            {
                if (acc[i] < threshold)
                    continue;
                t0 = StageProfile.Now();
                T x = start + T.CreateChecked(i);
                T q = x * x - n;
                var e = new int[fb];
                bool smooth = false;
                for (int k = 0; k < fb; k++)
                {
                    while (T.IsZero(q % primeT[k]))
                    {
                        e[k]++;
                        q /= primeT[k];
                    }
                    if (q == T.One)
                    {
                        smooth = true;
                        break;
                    }
                }
                if (!smooth)
                {
                    prof.AddSieve(t0);
                    continue;
                }
                xs.Add(BigInteger.CreateChecked(x));
                exps.Add(e);
                var parity = new ulong[words];
                for (int k = 0; k < fb; k++)
                {
                    if ((e[k] & 1) != 0)
                        parity[k >> 6] |= 1UL << (k & 63);
                }
                prof.Relations = xs.Count;
                prof.AddSieve(t0);
                t0 = StageProfile.Now();
                var dep = basis.Add(parity);
                prof.AddGf2(t0);
                if (dep is null)
                    continue;
                t0 = StageProfile.Now();
                var d = TestDependency(nBig, primes, xs, exps, dep, dependencies, prof);
                prof.AddExtract(t0);
                if (!d.IsZero)
                {
                    divisor = T.CreateChecked(d);
                    return true;
                }
            }
            offset += size;
            size = Math.Min(size * 2, MaxBlock);
        }
        return false;
    }

    /// <summary>Tests a new basis dependency, then XOR combinations with earlier ones (weights 2 and 3); zero = no split.</summary>
    private static BigInteger TestDependency(BigInteger n, int[] primes, List<BigInteger> xs, List<int[]> exps, ulong[] dep, List<ulong[]> earlier, StageProfile prof)
    {
        var candidates = new List<ulong[]> { dep };
        int count = earlier.Count;
        int taken = 0;
        for (int i = 0; i < count && taken < MaxCombinationsPerDependency; i++, taken++)
            candidates.Add(Gf2Basis.Xor(dep, earlier[i]));
        taken = 0;
        for (int i = 0; i < count && taken < MaxCombinationsPerDependency; i++)
        {
            for (int j = i + 1; j < count && taken < MaxCombinationsPerDependency; j++, taken++)
                candidates.Add(Gf2Basis.Xor(Gf2Basis.Xor(dep, earlier[i]), earlier[j]));
        }
        earlier.Add(dep);
        foreach (var v in candidates)
        {
            prof.DepsTried++;
            var d = Split(n, primes, xs, exps, v);
            if (!d.IsZero)
                return d;
        }
        return BigInteger.Zero;
    }

    /// <summary>Stages 6-7 for one dependency: X = prod x_j, Y = sqrt(prod Q_j) mod n; returns gcd or zero.</summary>
    private static BigInteger Split(BigInteger n, int[] primes, List<BigInteger> xs, List<int[]> exps, ulong[] dependency)
    {
        BigInteger x = BigInteger.One;
        var totals = new long[primes.Length];
        for (int w = 0; w < dependency.Length; w++)
        {
            ulong bits = dependency[w];
            while (bits != 0)
            {
                int j = (w << 6) + BitOperations.TrailingZeroCount(bits);
                bits &= bits - 1;
                x = x * xs[j] % n;
                var e = exps[j];
                for (int i = 0; i < e.Length; i++)
                    totals[i] += e[i];
            }
        }
        BigInteger y = BigInteger.One;
        for (int i = 0; i < primes.Length; i++)
            y = y * BigInteger.ModPow(primes[i], totals[i] >> 1, n) % n;
        var p = BigInteger.GreatestCommonDivisor(BigInteger.Abs(x - y), n);
        if (!p.IsOne && p != n)
            return p;
        var q = BigInteger.GreatestCommonDivisor(x + y, n);
        if (!q.IsOne && q != n)
            return q;
        return BigInteger.Zero;
    }
}
