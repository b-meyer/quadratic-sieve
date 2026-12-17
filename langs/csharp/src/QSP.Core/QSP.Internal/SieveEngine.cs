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

    // One Large Prime variation (1LP, docs/upgrades.md phase 1), integer math identical to langs/python/qsp/sieve.py:
    //   LP_bound          = min(B*B, LpMultiplier * B)    B = the bound of the current attempt (after any doubling)
    //   extra_slack_units = LpSlackFactor * bit_length(LP_bound / B) * LogScale / 100   (1/16-bit units)
    //   threshold T       = ceil((floor(log2 Q(s)) - slack) * LogScale) - extra_slack_units
    // LpMultiplier = 0 disables 1LP: LP_bound = 0, extra slack = 0, and the sieve is exactly the v2 sieve.
    internal const int LpMultiplier = 30;

    /// <summary>Percent of bit_length(LP_bound / B) bits added to the sieve slack.</summary>
    internal const int LpSlackFactor = 0;

    /// <summary>Spec v2 stage 1: B = max(30, ceil(3 * exp(0.5 * sqrt(ln N * ln ln N)))).</summary>
    internal static int PrimeBound(double lnN) =>
        (int)Math.Max(MinBound, Math.Ceiling(BoundFactor * Math.Exp(0.5 * Math.Sqrt(lnN * Math.Log(lnN)))));

    internal static int MaxBoundDoublings { get; set; } = 10;

    /// <summary>
    /// 1LP cofactor limit min(B^2, <paramref name="multiplier"/> * B); 0 when 1LP is disabled (multiplier &lt;= 0).
    /// Every prime &lt;= B missing from the factor base is a Legendre non-residue of N (or divides N, which
    /// <see cref="BuildFactorBase"/> already reported), so it cannot divide Q(x) = x^2 - N. A cofactor c left after trial
    /// division therefore has only prime factors &gt; B; with c &lt;= LP_bound &lt;= B^2 it cannot have two, so c is prime.
    /// </summary>
    internal static long LpBound(long bound, int multiplier = LpMultiplier) =>
        multiplier <= 0 ? 0 : Math.Min(bound * bound, multiplier * bound);

    /// <summary>Extra log-sieve slack for single-large-prime candidates, in 1/<see cref="LogScale"/>-bit units (0 when 1LP is off).</summary>
    internal static int LpSlackUnits(long bound, int multiplier = LpMultiplier, int slackFactor = LpSlackFactor)
    {
        long limit = LpBound(bound, multiplier);
        if (limit == 0)
            return 0;
        int bits = 64 - BitOperations.LeadingZeroCount((ulong)(limit / bound));
        return slackFactor * bits * LogScale / 100;
    }

    /// <summary>
    /// Stage 3c with 1LP: trial-divides <paramref name="q"/> by the factor base. True with <paramref name="cofactor"/> 1 for a
    /// full relation, or with 1 &lt; cofactor &lt;= <paramref name="limit"/> (see <see cref="LpBound"/>) for a partial relation
    /// whose <paramref name="exponents"/> cover q / cofactor; false otherwise. Limit 0 accepts only full relations.
    /// </summary>
    internal static bool TryFactorWithCofactor<T>(T q, T[] primes, long limit, out int[] exponents, out T cofactor) where T : struct, IBinaryInteger<T>
    {
        exponents = new int[primes.Length];
        for (int k = 0; k < primes.Length; k++)
        {
            while (T.IsZero(q % primes[k]))
            {
                exponents[k]++;
                q /= primes[k];
            }
            if (q == T.One)
                break;
        }
        cofactor = q;
        return q == T.One || (limit > 0 && q <= T.CreateChecked(limit));
    }

    /// <summary>
    /// Hub/star pairing of a partial relation (x, Q(x), e, c), visited in increasing x. The first partial with cofactor c
    /// becomes the hub (never replaced) and yields null. Every later partial (x2, Q2, e2, c) merges with that hub
    /// (x1, Q1, e1, c) into one full relation: K = x1 * x2 mod N, e = e1 + e2, R = Q1 * Q2 = c^2 * prod(FB^e), and c rides
    /// along so stage 6 multiplies it into Y. k partials with the same c give k - 1 combined relations.
    /// </summary>
    internal static LargePrimeRelation? PairPartial(BigInteger n, Dictionary<long, LargePrimeRelation> hubs, BigInteger x, BigInteger q, int[] exponents, long cofactor)
    {
        if (!hubs.TryGetValue(cofactor, out var hub))
        {
            hubs.Add(cofactor, new LargePrimeRelation(x, q, exponents, cofactor));
            return null;
        }
        var sum = new int[exponents.Length];
        for (int i = 0; i < sum.Length; i++)
            sum[i] = hub.Exponents[i] + exponents[i];
        return new LargePrimeRelation(hub.K * x % n, hub.R * q, sum, cofactor);
    }

    /// <summary>
    /// Returns a non-trivial divisor of <paramref name="n"/>; <paramref name="bound"/> 0 selects the spec bound.
    /// <paramref name="lpMultiplier"/> and <paramref name="lpSlackFactor"/> override the 1LP constants (0 disables 1LP).
    /// </summary>
    internal static T SieveFactor<T>(T n, int bound = 0, StageProfile? profile = null, int lpMultiplier = LpMultiplier, int lpSlackFactor = LpSlackFactor)
        where T : struct, IBinaryInteger<T>
    {
        profile ??= new StageProfile();
        var nBig = BigInteger.CreateChecked(n);
        int b = bound > 0 ? bound : PrimeBound(BigInteger.Log(nBig));
        for (int attempt = 0; attempt < MaxBoundDoublings; attempt++, b = checked(b * 2))
        {
            if (TryAttempt(n, nBig, b, profile, lpMultiplier, lpSlackFactor, out T d))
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

    private static bool TryAttempt<T>(T n, BigInteger nBig, int bound, StageProfile prof, int lpMultiplier, int lpSlackFactor, out T divisor)
        where T : struct, IBinaryInteger<T>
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
        var cofactors = new List<long>(); // 1 for a full relation, c for a combined 1LP relation
        long lpLimit = LpBound(bound, lpMultiplier);
        int extraUnits = LpSlackUnits(bound, lpMultiplier, lpSlackFactor);
        var hubs = new Dictionary<long, LargePrimeRelation>(); // cofactor c -> first (hub) partial with that c, never replaced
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
            double threshold = Math.Ceiling((int.CreateChecked(T.Log2(qStart)) - slack) * LogScale) - extraUnits;
            prof.AddSieve(t0);
            for (int i = 0; i < size; i++)
            {
                if (acc[i] < threshold)
                    continue;
                t0 = StageProfile.Now();
                T x = start + T.CreateChecked(i);
                T q = x * x - n;
                if (!TryFactorWithCofactor(q, primeT, lpLimit, out var e, out T rest))
                {
                    prof.AddSieve(t0);
                    continue;
                }
                var xk = BigInteger.CreateChecked(x);
                long c = 1;
                if (rest != T.One)
                {
                    prof.PartialRelations++;
                    var paired = PairPartial(nBig, hubs, xk, BigInteger.CreateChecked(q), e, long.CreateChecked(rest));
                    if (paired is null)
                    {
                        prof.AddSieve(t0);
                        continue;
                    }
                    xk = paired.K;
                    e = paired.Exponents;
                    c = paired.Cofactor;
                    prof.CombinedRelations++;
                }
                xs.Add(xk);
                exps.Add(e);
                cofactors.Add(c);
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
                var d = TestDependency(nBig, primes, xs, exps, cofactors, dep, dependencies, prof);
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
    private static BigInteger TestDependency(BigInteger n, int[] primes, List<BigInteger> xs, List<int[]> exps, List<long> cofactors, ulong[] dep, List<ulong[]> earlier, StageProfile prof)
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
            var d = Split(n, primes, xs, exps, cofactors, v);
            if (!d.IsZero)
                return d;
        }
        return BigInteger.Zero;
    }

    /// <summary>Stages 6-7 for one dependency: X = prod x_j, Y = sqrt(prod Q_j) mod n; returns gcd or zero.</summary>
    private static BigInteger Split(BigInteger n, int[] primes, List<BigInteger> xs, List<int[]> exps, List<long> cofactors, ulong[] dependency)
    {
        var (x, y) = SquarePair(n, primes, xs, exps, cofactors, dependency);
        var p = BigInteger.GreatestCommonDivisor(BigInteger.Abs(x - y), n);
        if (!p.IsOne && p != n)
            return p;
        var q = BigInteger.GreatestCommonDivisor(x + y, n);
        if (!q.IsOne && q != n)
            return q;
        return BigInteger.Zero;
    }

    /// <summary>Stage 6 for a dependency bitset: (X, Y) with X^2 ≡ Y^2 (mod n); Y carries the large-prime cofactor of every combined relation.</summary>
    internal static (BigInteger X, BigInteger Y) SquarePair(BigInteger n, int[] primes, List<BigInteger> xs, List<int[]> exps, List<long> cofactors, ulong[] dependency)
    {
        BigInteger x = BigInteger.One;
        BigInteger y = BigInteger.One;
        var totals = new long[primes.Length];
        for (int w = 0; w < dependency.Length; w++)
        {
            ulong bits = dependency[w];
            while (bits != 0)
            {
                int j = (w << 6) + BitOperations.TrailingZeroCount(bits);
                bits &= bits - 1;
                x = x * xs[j] % n;
                y = y * cofactors[j] % n;
                var e = exps[j];
                for (int i = 0; i < e.Length; i++)
                    totals[i] += e[i];
            }
        }
        for (int i = 0; i < primes.Length; i++)
            y = y * BigInteger.ModPow(primes[i], totals[i] >> 1, n) % n;
        return (x, y);
    }
}
