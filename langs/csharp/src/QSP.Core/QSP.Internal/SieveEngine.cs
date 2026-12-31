using System.Numerics;

namespace QSP.Internal;

/// <summary>Spec v5 deterministic SIQS parameters for N.</summary>
internal readonly record struct SieveParams(int Bound, int HalfWidth, int LpMultiplier, int RelSurplus, int MaxSieveExtensions = SieveEngine.MaxSieveExtensions);

/// <summary>
/// Spec v5 SIQS + 1LP sieving engine (core/spec/algorithm.md, spec_version 5):
/// deterministic digit-keyed parameter table (derived from msieve and YAFU), sparse sorted
/// (fb_index, exp) relation storage, Legendre-filtered factor base with row 0 = -1 (sign),
/// Contini SIQS centered polynomials Q_poly(x) = A*x^2 + 2*B*x + C over [-M, M] with Gray-code B
/// updates, uint8 byte[] log-sieve accumulators (LogScale = 2, stepping down to 1 for
/// log2(q_ref) &gt;= 115), small-prime skipping (p &lt;= 29 for B &gt;= 500), 1LP hub/star pairing,
/// canonical |A*x + B| deduplication, bit-packed online GF(2) elimination, and deterministic
/// sieve-extension fallback.
/// </summary>
internal static class SieveEngine
{
    internal const int MinBound = 30;
    internal const double BoundFactor = 1.0;
    // Spec v5 crossover: below 50d use Spec v3 formula + adaptive 2x doubling; at 50d+ use Spec v4 table.
    // Measured on Full sweep: v4 table is 1.4-2.3x slower at 45-48d (smaller FB needs 3-4x more polys)
    // while winning decisively at 50d+ (+3 to +8 digits on Max across all 6 families).
    internal const int TableMinDigits = 50;
    internal const double ExtraSlackBits = 4.0;
    internal const double SlackFactor = 1.1;
    internal const int SieveBudgetShift = 16;
    internal const int MaxSieveExtensions = 64;
    internal const int LogScale = 2;
    internal const int LogScaleFallbackBits = 115;
    internal const int SieveSkipMax = 29;
    internal const int SieveSkipMinBound = 500;
    internal const int MaxCombinationWeight = 3;
    internal const int MaxCombinationsPerDependency = 256;

    // Default 1LP parameters (overridden per digit count by ParamTable).
    internal const int LpMultiplier = 30;
    internal const int LpSlackFactor = 0;
    internal const int RelSurplus = 32;

    // SIQS polynomial parameters (all deterministic integer rules, bit-exact with Python).
    internal const int AMinPrime = 31;
    internal const int AIdealPrime = 2000;
    internal const int AMaxFactors = 12;

    // Spec v4 parameter table: (digits, B, M, lp_multiplier, rel_surplus)
    // Exact match to langs/python/qsp/sieve.py PARAM_TABLE.
    internal static readonly (int Digits, int Bound, int HalfWidth, int LpMult, int RelSurplus)[] ParamTable =
    [
        (3, 30, 2048, 30, 32),
        (12, 120, 2048, 30, 32),
        (15, 270, 4096, 30, 32),
        (18, 360, 4096, 40, 32),
        (21, 520, 4096, 40, 32),
        (24, 930, 8192, 40, 32),
        (27, 1500, 8192, 40, 32),
        (30, 2400, 16384, 50, 32),
        (36, 5700, 16384, 50, 32),
        (40, 10000, 32768, 50, 32),
        (45, 18000, 65536, 50, 32),
        (50, 28000, 65536, 50, 32),
        (55, 48000, 65536, 50, 32),
        (60, 80000, 131072, 60, 32),
        (65, 145000, 131072, 60, 32),
        (70, 280000, 196608, 70, 32),
    ];

    internal static int DecimalDigits(BigInteger n) => n.ToString().Length;

    /// <summary>Spec v4 stage 1: deterministic table lookup with exact integer linear interpolation on B.</summary>
    internal static SieveParams GetSieveParamsForDigits(int digits)
    {
        if (digits <= ParamTable[0].Digits)
        {
            var r = ParamTable[0];
            return new SieveParams(r.Bound, r.HalfWidth, r.LpMult, r.RelSurplus);
        }
        var last = ParamTable[^1];
        if (digits >= last.Digits)
        {
            long b = last.Bound;
            for (int i = 0; i < digits - last.Digits; i++)
                b = (b * 115) / 100;
            return new SieveParams((int)b, last.HalfWidth, last.LpMult, last.RelSurplus);
        }
        for (int i = 0; i < ParamTable.Length - 1; i++)
        {
            var r0 = ParamTable[i];
            var r1 = ParamTable[i + 1];
            if (r0.Digits <= digits && digits < r1.Digits)
            {
                int b = r0.Bound + (int)((long)(r1.Bound - r0.Bound) * (digits - r0.Digits) / (r1.Digits - r0.Digits));
                return new SieveParams(b, r0.HalfWidth, r0.LpMult, r0.RelSurplus);
            }
        }
        return new SieveParams(last.Bound, last.HalfWidth, last.LpMult, last.RelSurplus);
    }

    /// <summary>Spec v3 stage 1: B = max(30, ceil(BoundFactor * exp(0.5 * sqrt(ln N * ln ln N)))).</summary>
    private static int V3PrimeBound(double lnN) =>
        (int)Math.Max(MinBound, Math.Ceiling(BoundFactor * Math.Exp(0.5 * Math.Sqrt(lnN * Math.Log(lnN)))));

    /// <summary>Spec v3 deterministic SIQS sieve half-width M based on N.GetBitLength().</summary>
    private static int V3SieveHalfWidth(BigInteger n)
    {
        long bits = n.GetBitLength();
        if (bits <= 40) return 2048;
        if (bits <= 64) return 4096;
        if (bits <= 96) return 8192;
        if (bits <= 120) return 16384;
        if (bits <= 145) return 32768;
        return 65536;
    }

    /// <summary>Spec v5 stage 1: v3 formula + adaptive doubling below TableMinDigits (50d), v4 table at 50d+.</summary>
    internal static SieveParams GetSieveParams(BigInteger n)
    {
        int digits = DecimalDigits(n);
        if (digits < TableMinDigits)
            return new SieveParams(V3PrimeBound(BigInteger.Log(n)), V3SieveHalfWidth(n), LpMultiplier, RelSurplus, 1);
        return GetSieveParamsForDigits(digits);
    }

    /// <summary>Spec v5 stage 1: factor-base smoothness bound B (v3 formula below 50d, v4 table at 50d+).</summary>
    internal static int PrimeBound(BigInteger n) => GetSieveParams(n).Bound;

    internal static int MaxBoundDoublings { get; set; } = 10;

    /// <summary>Spec v5 deterministic SIQS sieve half-width M (v3 bit-length steps below 50d, v4 table at 50d+).</summary>
    internal static int SieveHalfWidth(BigInteger n) => GetSieveParams(n).HalfWidth;

    internal static long LpBound(long bound, int multiplier = LpMultiplier) =>
        multiplier <= 0 ? 0 : Math.Min(bound * bound, multiplier * bound);

    internal static int LogScaleFor(int log2QRef) =>
        log2QRef < LogScaleFallbackBits ? LogScale : 1;

    internal static int SieveStartIndex(int[] primes, int bound, int s)
    {
        if (s == 0 || bound < SieveSkipMinBound)
            return 0;
        int idx = 0;
        while (idx < primes.Length && primes[idx] <= SieveSkipMax)
            idx++;
        return idx;
    }

    internal static int LpSlackUnits(long bound, int multiplier = LpMultiplier, int slackFactor = LpSlackFactor, int scale = LogScale)
    {
        long limit = LpBound(bound, multiplier);
        if (limit == 0)
            return 0;
        int bits = 64 - BitOperations.LeadingZeroCount((ulong)(limit / bound));
        return slackFactor * bits * scale / 100;
    }

    /// <summary>Exact floor(value^(1/n)) via pure integer binary search.</summary>
    internal static BigInteger IntNthRoot(BigInteger value, int n)
    {
        if (value <= BigInteger.One || n <= 1)
            return value;
        int shift = ((int)value.GetBitLength() + n - 1) / n;
        BigInteger lo = BigInteger.One;
        BigInteger hi = BigInteger.One << shift;
        while (lo < hi)
        {
            BigInteger mid = (lo + hi + BigInteger.One) >> 1;
            if (BigInteger.Pow(mid, n) <= value)
                lo = mid;
            else
                hi = mid - BigInteger.One;
        }
        return lo;
    }

    internal static (int S, int LoIdx, int HiIdx) ChooseS(int[] primes, BigInteger aTarget)
    {
        int hiIdx = primes.Length - 1;
        if (hiIdx < 2 || aTarget < (BigInteger)primes[1] * primes[2])
            return (0, 1, hiIdx);
        int loIdx = LowerBound(primes, AMinPrime, 1, primes.Length);
        if (hiIdx - loIdx + 1 < 2)
            loIdx = 1;
        int maxS = Math.Min(AMaxFactors, hiIdx - loIdx + 1);
        int qCap = Math.Min(Math.Max(AIdealPrime, primes[loIdx]), primes[hiIdx]);
        int s = 2;
        while (s < maxS && BigInteger.Pow(qCap, s) < aTarget)
            s++;
        while (s > 2 && BigInteger.Pow(primes[loIdx], s) > aTarget)
            s--;
        return (s, loIdx, hiIdx);
    }

    private static int LowerBound(int[] arr, int target, int lo, int hi)
    {
        while (lo < hi)
        {
            int mid = lo + ((hi - lo) >> 1);
            if (arr[mid] < target) lo = mid + 1;
            else hi = mid;
        }
        return lo;
    }

    private static int NearestIndex(int[] primes, BigInteger target, int loIdx, int hiIdx)
    {
        if (target <= primes[loIdx]) return loIdx;
        if (target >= primes[hiIdx]) return hiIdx;
        int t = (int)target;
        int pos = LowerBound(primes, t, loIdx, hiIdx + 1);
        if (pos <= loIdx) return loIdx;
        if (pos > hiIdx) return hiIdx;
        return (t - primes[pos - 1] <= primes[pos] - t) ? pos - 1 : pos;
    }

    /// <summary>Deterministic generator of distinct sorted s-tuples of indices into primes with prod ≈ aTarget.</summary>
    internal static IEnumerable<int[]> IterATuples(int[] primes, BigInteger aTarget, int s, int loIdx, int hiIdx)
    {
        BigInteger qIdeal = IntNthRoot(aTarget, s);
        int mid = NearestIndex(primes, qIdeal, loIdx, hiIdx);

        var pool = new List<int>(hiIdx - loIdx + 1) { mid };
        int step = 1;
        while (mid + step <= hiIdx || mid - step >= loIdx)
        {
            if (mid + step <= hiIdx) pool.Add(mid + step);
            if (mid - step >= loIdx) pool.Add(mid - step);
            step++;
        }

        var seen = new HashSet<int[]>(IntArrayComparer.Instance);
        int prefixLen = s - 1;
        var headIdx = new int[prefixLen - 1];
        var prefix = new int[prefixLen];

        for (int maxPos = prefixLen - 1; maxPos < pool.Count; maxPos++)
        {
            int anchor = pool[maxPos];
            int k = prefixLen - 1;
            if (k == 0)
            {
                prefix[0] = anchor;
                var cand = TryCompleteATuple(primes, aTarget, loIdx, hiIdx, prefix, s, seen);
                if (cand is not null) yield return cand;
                continue;
            }
            for (int i = 0; i < k; i++) headIdx[i] = i;
            while (true)
            {
                for (int i = 0; i < k; i++) prefix[i] = pool[headIdx[i]];
                prefix[k] = anchor;
                var cand = TryCompleteATuple(primes, aTarget, loIdx, hiIdx, prefix, s, seen);
                if (cand is not null) yield return cand;

                int pos = k - 1;
                while (pos >= 0 && headIdx[pos] == maxPos - k + pos) pos--;
                if (pos < 0) break;
                headIdx[pos]++;
                for (int j = pos + 1; j < k; j++) headIdx[j] = headIdx[j - 1] + 1;
            }
        }
    }

    private static int[]? TryCompleteATuple(int[] primes, BigInteger aTarget, int loIdx, int hiIdx, int[] prefix, int s, HashSet<int[]> seen)
    {
        BigInteger prodPrefix = BigInteger.One;
        for (int i = 0; i < prefix.Length; i++)
            prodPrefix *= primes[prefix[i]];
        BigInteger qLast = aTarget / prodPrefix;
        if (qLast < BigInteger.One) qLast = BigInteger.One;
        int near = NearestIndex(primes, qLast, loIdx, hiIdx);

        int lastIdx = -1;
        if (!Contains(prefix, near))
        {
            lastIdx = near;
        }
        else
        {
            int d = 1;
            while (near + d <= hiIdx || near - d >= loIdx)
            {
                if (near + d <= hiIdx && !Contains(prefix, near + d)) { lastIdx = near + d; break; }
                if (near - d >= loIdx && !Contains(prefix, near - d)) { lastIdx = near - d; break; }
                d++;
            }
        }
        if (lastIdx < 0) return null;

        var cand = new int[s];
        Array.Copy(prefix, cand, prefix.Length);
        cand[s - 1] = lastIdx;
        Array.Sort(cand);
        return seen.Add(cand) ? cand : null;
    }

    private static bool Contains(int[] arr, int val)
    {
        for (int i = 0; i < arr.Length; i++)
            if (arr[i] == val) return true;
        return false;
    }

    private sealed class IntArrayComparer : IEqualityComparer<int[]>
    {
        public static readonly IntArrayComparer Instance = new();
        public bool Equals(int[]? x, int[]? y)
        {
            if (ReferenceEquals(x, y)) return true;
            if (x is null || y is null || x.Length != y.Length) return false;
            for (int i = 0; i < x.Length; i++)
                if (x[i] != y[i]) return false;
            return true;
        }
        public int GetHashCode(int[] obj)
        {
            var hc = new HashCode();
            for (int i = 0; i < obj.Length; i++) hc.Add(obj[i]);
            return hc.ToHashCode();
        }
    }

    private static long ModInverse(long a, long m)
    {
        a %= m;
        if (a < 0) a += m;
        long t = 0, newT = 1;
        long r = m, newR = a;
        while (newR != 0)
        {
            long q = r / newR;
            (t, newT) = (newT, t - q * newT);
            (r, newR) = (newR, r - q * newR);
        }
        return t < 0 ? t + m : t;
    }

    private static int Mod(long x, int p)
    {
        int r = (int)(x % p);
        return r < 0 ? r + p : r;
    }

    private static BigInteger Mod(BigInteger x, BigInteger n)
    {
        var r = x % n;
        return r.Sign < 0 ? r + n : r;
    }

    /// <summary>Stage 3c with 1LP (Spec v4 sparse): outputs sorted (prime_idx + 1, exp) pairs.</summary>
    internal static bool TryFactorWithCofactor<T>(T q, T[] primes, long limit, out ExpPair[] exponents, out T cofactor) where T : struct, IBinaryInteger<T>
    {
        var list = new List<ExpPair>(16);
        for (int k = 0; k < primes.Length; k++)
        {
            if (q == T.One)
                break;
            int e = 0;
            while (T.IsZero(q % primes[k]))
            {
                e++;
                q /= primes[k];
            }
            if (e > 0)
                list.Add(new ExpPair(k + 1, e));
        }
        cofactor = q;
        if (q == T.One || (limit > 0 && q <= T.CreateChecked(limit)))
        {
            exponents = [.. list];
            return true;
        }
        exponents = [];
        return false;
    }

    /// <summary>Fast sparse trial division over int[] primes for positive BigInteger q using ulong / UInt128 fast paths.</summary>
    private static bool TryFactorPositive(BigInteger q, int[] primes, long limit, List<ExpPair> scratch, out long cofactor)
    {
        scratch.Clear();
        if (q <= ulong.MaxValue)
            return ContinueFactorU64((ulong)q, 0, primes, limit, scratch, out cofactor);
        if (q <= (BigInteger)UInt128.MaxValue)
            return ContinueFactorU128((UInt128)q, 0, primes, limit, scratch, out cofactor);
        for (int k = 0; k < primes.Length; k++)
        {
            int p = primes[k];
            int e = 0;
            while ((q % p).IsZero)
            {
                e++;
                q /= p;
            }
            if (e > 0)
                scratch.Add(new ExpPair(k + 1, e));
            if (q.IsOne)
            {
                cofactor = 1;
                return true;
            }
            if (q <= (BigInteger)UInt128.MaxValue)
                return ContinueFactorU128((UInt128)q, k + 1, primes, limit, scratch, out cofactor);
        }
        if (limit > 0 && q <= limit)
        {
            cofactor = (long)q;
            return true;
        }
        cofactor = 0;
        return false;
    }

    private static bool ContinueFactorU64(ulong q, int startIdx, int[] primes, long limit, List<ExpPair> scratch, out long cofactor)
    {
        int len = primes.Length;
        for (int k = startIdx; k < len; k++)
        {
            ulong p = (ulong)primes[k];
            if (q % p == 0)
            {
                int e = 1;
                q /= p;
                while (q % p == 0)
                {
                    e++;
                    q /= p;
                }
                scratch.Add(new ExpPair(k + 1, e));
                if (q == 1)
                {
                    cofactor = 1;
                    return true;
                }
            }
        }
        if (limit > 0 && q <= (ulong)limit)
        {
            cofactor = (long)q;
            return true;
        }
        cofactor = 0;
        return false;
    }

    private static bool ContinueFactorU128(UInt128 q, int startIdx, int[] primes, long limit, List<ExpPair> scratch, out long cofactor)
    {
        int len = primes.Length;
        for (int k = startIdx; k < len; k++)
        {
            uint p = (uint)primes[k];
            if (q % p == 0)
            {
                int e = 1;
                q /= p;
                while (q % p == 0)
                {
                    e++;
                    q /= p;
                }
                scratch.Add(new ExpPair(k + 1, e));
                if (q == 1)
                {
                    cofactor = 1;
                    return true;
                }
                if (q <= ulong.MaxValue)
                    return ContinueFactorU64((ulong)q, k + 1, primes, limit, scratch, out cofactor);
            }
        }
        if (limit > 0 && q <= (ulong)limit)
        {
            cofactor = (long)q;
            return true;
        }
        cofactor = 0;
        return false;
    }

    /// <summary>Merge sign row (0), sorted primePairs (idx+1, exp), and sorted aIndices into sorted ExpPair[].</summary>
    internal static ExpPair[] MergeRelationExps(int signBit, List<ExpPair> primePairs, int[] aIndices)
    {
        int np = primePairs.Count;
        int na = aIndices.Length;
        var buf = new List<ExpPair>(signBit + np + na);
        if (signBit != 0)
            buf.Add(new ExpPair(0, 1));
        int i = 0, j = 0;
        while (i < np && j < na)
        {
            var pp = primePairs[i];
            int ai = aIndices[j] + 1;
            if (pp.Index < ai)
            {
                buf.Add(pp);
                i++;
            }
            else if (ai < pp.Index)
            {
                buf.Add(new ExpPair(ai, 1));
                j++;
            }
            else
            {
                buf.Add(new ExpPair(pp.Index, pp.Exp + 1));
                i++;
                j++;
            }
        }
        while (i < np) buf.Add(primePairs[i++]);
        while (j < na) buf.Add(new ExpPair(aIndices[j++] + 1, 1));
        return [.. buf];
    }

    /// <summary>Sum two sorted sparse ExpPair[] arrays into a single sorted ExpPair[].</summary>
    internal static ExpPair[] MergeSparse(ExpPair[] a, ExpPair[] b)
    {
        int na = a.Length, nb = b.Length;
        var buf = new List<ExpPair>(na + nb);
        int i = 0, j = 0;
        while (i < na && j < nb)
        {
            var pa = a[i];
            var pb = b[j];
            if (pa.Index < pb.Index)
            {
                buf.Add(pa);
                i++;
            }
            else if (pb.Index < pa.Index)
            {
                buf.Add(pb);
                j++;
            }
            else
            {
                buf.Add(new ExpPair(pa.Index, pa.Exp + pb.Exp));
                i++;
                j++;
            }
        }
        while (i < na) buf.Add(a[i++]);
        while (j < nb) buf.Add(b[j++]);
        return [.. buf];
    }

    internal static LargePrimeRelation? PairPartial(BigInteger n, Dictionary<long, LargePrimeRelation> hubs, BigInteger x, ExpPair[] exponents, long cofactor)
    {
        if (!hubs.TryGetValue(cofactor, out var hub))
        {
            hubs.Add(cofactor, new LargePrimeRelation(x, exponents, cofactor));
            return null;
        }
        return new LargePrimeRelation(hub.K * x % n, MergeSparse(hub.Exponents, exponents), cofactor);
    }

    internal static T SieveFactor<T>(T n, int bound = 0, StageProfile? profile = null, int lpMultiplier = -1, int lpSlackFactor = LpSlackFactor)
        where T : struct, IBinaryInteger<T>
    {
        profile ??= new StageProfile();
        var nBig = BigInteger.CreateChecked(n);
        var p = GetSieveParams(nBig);
        int b = bound > 0 ? bound : p.Bound;
        int effectiveLp = lpMultiplier >= 0 ? lpMultiplier : p.LpMultiplier;
        for (int attempt = 0; attempt < MaxBoundDoublings; attempt++, b = checked(b * 2))
        {
            if (TryAttempt(nBig, b, p, profile, effectiveLp, lpSlackFactor, out BigInteger d))
                return T.CreateChecked(d);
        }
        throw new InvalidOperationException($"No dependency produced a non-trivial factor of N={nBig}.");
    }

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

    /// <summary>Contini SIQS initialization for one A = prod(primes[idx] for idx in aIndices).</summary>
    internal static (BigInteger A, BigInteger B, BigInteger[] BList, int[] Soln1, int[] Soln2, int[][] BAinv)
        InitAPolynomial(int m, int[] primes, int[] roots, int[] aIndices)
    {
        int s = aIndices.Length;
        BigInteger a = BigInteger.One;
        for (int i = 0; i < s; i++)
            a *= primes[aIndices[i]];

        var bList = new BigInteger[s];
        BigInteger b = BigInteger.Zero;
        for (int i = 0; i < s; i++)
        {
            int idx = aIndices[i];
            int q = primes[idx];
            int tq = roots[idx];
            BigInteger al = a / q;
            long gamma = (tq * ModInverse((long)(al % q), q)) % q;
            if (gamma > q / 2)
                gamma = q - gamma;
            bList[i] = al * gamma;
            b += bList[i];
        }

        int numPrimes = primes.Length;
        var soln1 = new int[numPrimes];
        var soln2 = new int[numPrimes];
        Array.Fill(soln1, -1);
        Array.Fill(soln2, -1);
        var bAinv = new int[s][];
        for (int l = 0; l < s; l++)
            bAinv[l] = new int[numPrimes];

        var aMask = new bool[numPrimes];
        for (int i = 0; i < s; i++) aMask[aIndices[i]] = true;

        for (int k = 0; k < numPrimes; k++)
        {
            if (aMask[k]) continue;
            int p = primes[k];
            if (p == 2)
            {
                int r = (1 - b + m).IsEven ? 0 : 1;
                soln1[k] = r;
                soln2[k] = r;
                continue;
            }
            long aInv = ModInverse((long)(a % p), p);
            int tp = roots[k];
            int bMod = Mod((long)(b % p), p);
            soln1[k] = Mod(aInv * (tp - bMod) + m, p);
            soln2[k] = Mod(aInv * (-tp - bMod) + m, p);
            for (int l = 1; l < s; l++)
            {
                int blMod = Mod((long)(bList[l] % p), p);
                bAinv[l][k] = Mod(2L * blMod * aInv, p);
            }
        }

        return (a, b, bList, soln1, soln2, bAinv);
    }

    internal static void SievePoly(byte[] acc, int length, int[] primes, byte[] logs, int[] soln1, int[] soln2, int startK = 0)
    {
        Array.Clear(acc, 0, length);
        int numPrimes = primes.Length;
        for (int k = startK; k < numPrimes; k++)
        {
            int r1 = soln1[k];
            if (r1 < 0) continue;
            int p = primes[k];
            byte lp = logs[k];
            if (p == 2)
            {
                for (int pos = r1; pos < length; pos += 2)
                    acc[pos] += lp;
                continue;
            }
            for (int pos = r1; pos < length; pos += p)
                acc[pos] += lp;
            int r2 = soln2[k];
            for (int pos = r2; pos < length; pos += p)
                acc[pos] += lp;
        }
    }

    private static bool TryAttempt(BigInteger nBig, int bound, SieveParams param, StageProfile prof, int lpMultiplier, int lpSlackFactor, out BigInteger divisor)
    {
        divisor = BigInteger.Zero;
        prof.BeginAttempt(bound);
        long t0 = StageProfile.Now();
        if (!BuildFactorBase(nBig, bound, out var primes, out var roots, out int small))
        {
            prof.AddFactorBase(t0);
            divisor = small;
            return true;
        }
        if (primes.Length == 0)
        {
            prof.AddFactorBase(t0);
            return false;
        }

        int m = param.HalfWidth;
        int length = 2 * m + 1;
        BigInteger qRef = BigInteger.Max(BigInteger.One, Spec2.ISqrt(nBig >> 1) * m);
        int log2QRef = (int)qRef.GetBitLength() - 1;
        int scale = LogScaleFor(log2QRef);

        int numPrimes = primes.Length;
        var logs = new byte[numPrimes];
        for (int i = 0; i < numPrimes; i++)
            logs[i] = (byte)Math.Round(Math.Log2(primes[i]) * scale, MidpointRounding.ToEven);
        int fbSize = numPrimes + 1; // index 0 = -1, indices 1..numPrimes = primes
        prof.FbSize = fbSize;
        prof.AddFactorBase(t0);

        double slack = ExtraSlackBits + SlackFactor * Math.Log2(bound);
        int extraUnits = LpSlackUnits(bound, lpMultiplier, lpSlackFactor, scale);
        int threshold = (int)Math.Ceiling((log2QRef - slack) * scale) - extraUnits;

        long baseBudget = (1L << SieveBudgetShift) * (fbSize + 16);
        long maxBudget = baseBudget * param.MaxSieveExtensions;
        long lpLimit = LpBound(bound, lpMultiplier);
        int words = (fbSize + 63) >> 6;
        var basis = new Gf2Basis(fbSize);
        var xs = new List<BigInteger>();
        var exps = new List<ExpPair[]>();
        var cofactors = new List<long>();
        var hubs = new Dictionary<long, LargePrimeRelation>();
        var seenLhs = new HashSet<BigInteger>();
        var dependencies = new List<ulong[]>();
        var acc = new byte[length];
        var scratch = new List<ExpPair>(32);

        BigInteger aTarget = Spec2.ISqrt(nBig << 1) / m;
        var (s, loIdx, hiIdx) = ChooseS(primes, aTarget);

        if (s == 0)
        {
            // Small-N fallback: single centered polynomial A = 1, B = isqrt(N), C = B^2 - N
            BigInteger b = Spec2.ISqrt(nBig);
            BigInteger c = b * b - nBig;
            var soln1 = new int[numPrimes];
            var soln2 = new int[numPrimes];
            for (int k = 0; k < numPrimes; k++)
            {
                int p = primes[k];
                if (p == 2)
                {
                    int r = (1 - b + m).IsEven ? 0 : 1;
                    soln1[k] = r;
                    soln2[k] = r;
                }
                else
                {
                    int bMod = Mod((long)(b % p), p);
                    soln1[k] = Mod(roots[k] - bMod + m, p);
                    soln2[k] = Mod(-roots[k] - bMod + m, p);
                }
            }
            t0 = StageProfile.Now();
            SievePoly(acc, length, primes, logs, soln1, soln2);
            prof.Polys++;
            prof.AddSieve(t0);
            return ProcessPolyHits(nBig, BigInteger.One, b, c, m, [], acc, length, threshold, primes, lpLimit,
                words, scratch, hubs, seenLhs, xs, exps, cofactors, basis, dependencies, prof, out divisor);
        }

        int startK = SieveStartIndex(primes, bound, s);
        int updStart = Math.Max(1, startK);
        long candidatesSieved = 0;
        int numB = 1 << (s - 1);

        // Spec v4: deterministically extend along the A-tuple stream (up to maxBudget) instead of
        // discarding relations and doubling B when baseBudget is reached.
        foreach (int[] aIndices in IterATuples(primes, aTarget, s, loIdx, hiIdx))
        {
            if (candidatesSieved >= maxBudget) break;
            t0 = StageProfile.Now();
            var (a, b, bList, soln1, soln2, bAinv) = InitAPolynomial(m, primes, roots, aIndices);
            prof.AddSieve(t0);

            for (int polyIdx = 0; polyIdx < numB; polyIdx++)
            {
                if (candidatesSieved >= maxBudget) break;
                if (polyIdx > 0)
                {
                    t0 = StageProfile.Now();
                    int nu = BitOperations.TrailingZeroCount(polyIdx) + 1;
                    int[] deltaRow = bAinv[nu];
                    if (((polyIdx >> nu) & 1) == 0)
                    {
                        b -= bList[nu] << 1;
                        for (int k = updStart; k < numPrimes; k++)
                        {
                            int r1 = soln1[k];
                            if (r1 < 0) continue;
                            int p = primes[k];
                            int d = deltaRow[k];
                            r1 += d;
                            if (r1 >= p) r1 -= p;
                            soln1[k] = r1;
                            int r2 = soln2[k] + d;
                            if (r2 >= p) r2 -= p;
                            soln2[k] = r2;
                        }
                    }
                    else
                    {
                        b += bList[nu] << 1;
                        for (int k = updStart; k < numPrimes; k++)
                        {
                            int r1 = soln1[k];
                            if (r1 < 0) continue;
                            int p = primes[k];
                            int d = deltaRow[k];
                            r1 -= d;
                            if (r1 < 0) r1 += p;
                            soln1[k] = r1;
                            int r2 = soln2[k] - d;
                            if (r2 < 0) r2 += p;
                            soln2[k] = r2;
                        }
                    }
                    prof.AddSieve(t0);
                }

                BigInteger c = (b * b - nBig) / a;
                t0 = StageProfile.Now();
                SievePoly(acc, length, primes, logs, soln1, soln2, startK);
                prof.Polys++;
                candidatesSieved += length;
                prof.AddSieve(t0);

                if (ProcessPolyHits(nBig, a, b, c, m, aIndices, acc, length, threshold, primes, lpLimit,
                    words, scratch, hubs, seenLhs, xs, exps, cofactors, basis, dependencies, prof, out divisor))
                    return true;
            }
        }
        return false;
    }

    private static bool ProcessPolyHits(
        BigInteger nBig, BigInteger a, BigInteger b, BigInteger c, int m, int[] aIndices,
        byte[] acc, int length, int threshold, int[] primes, long lpLimit, int words,
        List<ExpPair> scratch,
        Dictionary<long, LargePrimeRelation> hubs, HashSet<BigInteger> seenLhs,
        List<BigInteger> xs, List<ExpPair[]> exps, List<long> cofactors,
        Gf2Basis basis, List<ulong[]> dependencies, StageProfile prof, out BigInteger divisor)
    {
        divisor = BigInteger.Zero;
        BigInteger twoB = b << 1;

        for (int i = 0; i < length; i++)
        {
            if (acc[i] < threshold) continue;
            long t0 = StageProfile.Now();
            long x = i - m;
            BigInteger qVal = (a * x + twoB) * x + c;
            if (qVal.IsZero)
            {
                prof.AddSieve(t0);
                continue;
            }
            int signBit = qVal.Sign < 0 ? 1 : 0;
            BigInteger qAbs = signBit != 0 ? -qVal : qVal;
            if (!TryFactorPositive(qAbs, primes, lpLimit, scratch, out long cof))
            {
                prof.AddSieve(t0);
                continue;
            }
            var fullExps = MergeRelationExps(signBit, scratch, aIndices);

            BigInteger lhs = Mod(a * x + b, nBig);
            BigInteger negLhs = nBig - lhs;
            BigInteger canon = lhs <= negLhs ? lhs : negLhs;
            if (!seenLhs.Add(canon))
            {
                prof.AddSieve(t0);
                continue;
            }

            BigInteger xk = lhs;
            ExpPair[] e = fullExps;
            long relCof = 1;
            if (cof != 1)
            {
                prof.PartialRelations++;
                var paired = PairPartial(nBig, hubs, lhs, fullExps, cof);
                if (paired is null)
                {
                    prof.AddSieve(t0);
                    continue;
                }
                xk = paired.K;
                e = paired.Exponents;
                relCof = paired.Cofactor;
                prof.CombinedRelations++;
            }

            xs.Add(xk);
            exps.Add(e);
            cofactors.Add(relCof);
            var parity = new ulong[words];
            for (int k = 0; k < e.Length; k++)
            {
                if ((e[k].Exp & 1) != 0)
                {
                    int idx = e[k].Index;
                    parity[idx >> 6] |= 1UL << (idx & 63);
                }
            }
            prof.Relations = xs.Count;
            prof.AddSieve(t0);

            t0 = StageProfile.Now();
            var dep = basis.Add(parity);
            prof.AddGf2(t0);
            if (dep is null) continue;

            t0 = StageProfile.Now();
            var d = TestDependency(nBig, primes, xs, exps, cofactors, dep, dependencies, prof);
            prof.AddExtract(t0);
            if (!d.IsZero)
            {
                divisor = d;
                return true;
            }
        }
        return false;
    }

    private static BigInteger TestDependency(BigInteger n, int[] primes, List<BigInteger> xs, List<ExpPair[]> exps, List<long> cofactors, ulong[] dep, List<ulong[]> earlier, StageProfile prof)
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

    private static BigInteger Split(BigInteger n, int[] primes, List<BigInteger> xs, List<ExpPair[]> exps, List<long> cofactors, ulong[] dependency)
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

    /// <summary>Stage 6 for a dependency bitset: (X, Y) with X^2 ≡ Y^2 (mod n); index 0 is sign -1 (even total).</summary>
    internal static (BigInteger X, BigInteger Y) SquarePair(BigInteger n, int[] primes, List<BigInteger> xs, List<ExpPair[]> exps, List<long> cofactors, ulong[] dependency)
    {
        BigInteger x = BigInteger.One;
        BigInteger y = BigInteger.One;
        var totals = new long[primes.Length + 1];
        for (int w = 0; w < dependency.Length; w++)
        {
            ulong bits = dependency[w];
            while (bits != 0)
            {
                int j = (w << 6) + BitOperations.TrailingZeroCount(bits);
                bits &= bits - 1;
                x = x * xs[j] % n;
                if (cofactors[j] != 1)
                    y = y * cofactors[j] % n;
                var e = exps[j];
                for (int i = 0; i < e.Length; i++)
                    totals[e[i].Index] += e[i].Exp;
            }
        }
        for (int k = 0; k < primes.Length; k++)
        {
            long t = totals[k + 1];
            if (t != 0)
                y = y * BigInteger.ModPow(primes[k], t >> 1, n) % n;
        }
        return (x, y);
    }
}
