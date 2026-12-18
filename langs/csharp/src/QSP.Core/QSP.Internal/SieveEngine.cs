using System.Numerics;
using System.Runtime.InteropServices;
using System.Runtime.Intrinsics;
using System.Runtime.Intrinsics.X86;

namespace QSP.Internal;

/// <summary>
/// Spec v3 SIQS + 1LP sieving engine (core/spec/algorithm.md, spec_version 3):
/// Legendre-filtered factor base with row 0 = -1 (sign), Contini SIQS centered polynomials
/// Q_poly(x) = A*x^2 + 2*B*x + C over [-M, M] with Gray-code B updates, uint8 byte[] log-sieve
/// accumulators (LogScale = 2, stepping down to 1 for log2(q_ref) >= 115), small-prime skipping
/// (p &lt;= 29 for B &gt;= 500), 1LP hub/star pairing (LpMultiplier = 30), canonical |A*x + B|
/// deduplication, bit-packed online GF(2) elimination, and adaptive bound doubling.
/// </summary>
internal static class SieveEngine
{
    internal const int MinBound = 30;
    internal const double BoundFactor = 1.0;
    internal const double ExtraSlackBits = 4.0;
    internal const double SlackFactor = 1.1;
    internal const int SieveBudgetShift = 16;
    internal const int LogScale = 2;
    internal const int LogScaleFallbackBits = 115;
    internal const int SieveSkipMax = 29;
    internal const int SieveSkipMinBound = 500;
    internal const int MaxCombinationWeight = 3;
    internal const int MaxCombinationsPerDependency = 256;

    // One Large Prime variation (1LP), integer math identical to langs/python/qsp/sieve.py.
    internal const int LpMultiplier = 30;
    internal const int LpSlackFactor = 0;

    // SIQS polynomial parameters (all deterministic integer rules, bit-exact with Python).
    internal const int AMinPrime = 31;
    internal const int AIdealPrime = 2000;
    internal const int AMaxFactors = 12;

    private static readonly bool UseSimd = ReadSimdEnv();
    private static readonly int NumThreads = ReadThreadsEnv();

    private static bool ReadSimdEnv()
    {
        string? v = Environment.GetEnvironmentVariable("QSP_SIMD");
        return v is "1" or "true" or "TRUE" or "yes";
    }

    private static int ReadThreadsEnv()
    {
        string? v = Environment.GetEnvironmentVariable("QSP_THREADS");
        if (!string.IsNullOrWhiteSpace(v) && int.TryParse(v.Trim(), out int n) && n >= 1)
            return Math.Min(n, 64);
        return 1;
    }

    /// <summary>Spec v3 stage 1: B = max(30, ceil(BoundFactor * exp(0.5 * sqrt(ln N * ln ln N)))).</summary>
    internal static int PrimeBound(double lnN) =>
        (int)Math.Max(MinBound, Math.Ceiling(BoundFactor * Math.Exp(0.5 * Math.Sqrt(lnN * Math.Log(lnN)))));

    internal static int MaxBoundDoublings { get; set; } = 10;

    /// <summary>Deterministic SIQS sieve half-width M based on N.GetBitLength() (interval [-M, M], length 2*M + 1).</summary>
    internal static int SieveHalfWidth(BigInteger n)
    {
        long bits = n.GetBitLength();
        if (bits <= 40) return 2048;
        if (bits <= 64) return 4096;
        if (bits <= 96) return 8192;
        if (bits <= 120) return 16384;
        if (bits <= 145) return 32768;
        return 65536;
    }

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

    /// <summary>Choose (s, loIdx, hiIdx) for A = prod of s distinct odd primes in primes[loIdx..hiIdx]; s = 0 for small-N fallback.</summary>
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

    /// <summary>Stage 3c with 1LP (generic overload kept for tests and fallback).</summary>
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

    /// <summary>Fast trial division over int[] primes for positive BigInteger q using ulong / UInt128 fast paths.</summary>
    private static bool TryFactorPositive(BigInteger q, int[] primes, long limit, out int[] exponents, out long cofactor)
    {
        if (q <= ulong.MaxValue)
            return TryFactorU64((ulong)q, primes, limit, out exponents, out cofactor);
        if (q <= (BigInteger)UInt128.MaxValue)
            return TryFactorU128((UInt128)q, primes, limit, out exponents, out cofactor);
        exponents = new int[primes.Length];
        for (int k = 0; k < primes.Length; k++)
        {
            int p = primes[k];
            while ((q % p).IsZero)
            {
                exponents[k]++;
                q /= p;
            }
            if (q.IsOne)
            {
                cofactor = 1;
                return true;
            }
            if (q <= (BigInteger)UInt128.MaxValue)
                return ContinueFactorU128((UInt128)q, k + 1, primes, limit, exponents, out cofactor);
        }
        if (limit > 0 && q <= limit)
        {
            cofactor = (long)q;
            return true;
        }
        cofactor = 0;
        return false;
    }

    private static bool TryFactorU64(ulong q, int[] primes, long limit, out int[] exponents, out long cofactor)
    {
        exponents = new int[primes.Length];
        return ContinueFactorU64(q, 0, primes, limit, exponents, out cofactor);
    }

    private static bool ContinueFactorU64(ulong q, int startIdx, int[] primes, long limit, int[] exponents, out long cofactor)
    {
        int len = primes.Length;
        for (int k = startIdx; k < len; k++)
        {
            ulong p = (ulong)primes[k];
            while (q % p == 0)
            {
                exponents[k]++;
                q /= p;
            }
            if (q == 1)
            {
                cofactor = 1;
                return true;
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

    private static bool TryFactorU128(UInt128 q, int[] primes, long limit, out int[] exponents, out long cofactor)
    {
        exponents = new int[primes.Length];
        return ContinueFactorU128(q, 0, primes, limit, exponents, out cofactor);
    }

    private static bool ContinueFactorU128(UInt128 q, int startIdx, int[] primes, long limit, int[] exponents, out long cofactor)
    {
        int len = primes.Length;
        for (int k = startIdx; k < len; k++)
        {
            uint p = (uint)primes[k];
            while (q % p == 0)
            {
                exponents[k]++;
                q /= p;
            }
            if (q == 1)
            {
                cofactor = 1;
                return true;
            }
            if (q <= ulong.MaxValue)
                return ContinueFactorU64((ulong)q, k + 1, primes, limit, exponents, out cofactor);
        }
        if (limit > 0 && q <= (ulong)limit)
        {
            cofactor = (long)q;
            return true;
        }
        cofactor = 0;
        return false;
    }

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

    internal static T SieveFactor<T>(T n, int bound = 0, StageProfile? profile = null, int lpMultiplier = LpMultiplier, int lpSlackFactor = LpSlackFactor)
        where T : struct, IBinaryInteger<T>
    {
        profile ??= new StageProfile();
        var nBig = BigInteger.CreateChecked(n);
        int b = bound > 0 ? bound : PrimeBound(BigInteger.Log(nBig));
        for (int attempt = 0; attempt < MaxBoundDoublings; attempt++, b = checked(b * 2))
        {
            if (TryAttempt(nBig, b, profile, lpMultiplier, lpSlackFactor, out BigInteger d))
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

    private static void GrayUpdateRootsAdd(int[] soln1, int[] soln2, int[] deltaRow, int[] primes, int updStart)
    {
        int n = primes.Length;
        int k = updStart;
        if (UseSimd && Avx2.IsSupported && n - k >= 8)
        {
            ref int r1Ref = ref MemoryMarshal.GetArrayDataReference(soln1);
            ref int r2Ref = ref MemoryMarshal.GetArrayDataReference(soln2);
            ref int dRef = ref MemoryMarshal.GetArrayDataReference(deltaRow);
            ref int pRef = ref MemoryMarshal.GetArrayDataReference(primes);
            var ones = Vector256.Create(-1);
            for (; k + 8 <= n; k += 8)
            {
                nuint off = (nuint)k;
                var r1 = Vector256.LoadUnsafe(ref r1Ref, off);
                var r2 = Vector256.LoadUnsafe(ref r2Ref, off);
                var d = Vector256.LoadUnsafe(ref dRef, off);
                var pv = Vector256.LoadUnsafe(ref pRef, off);
                var negMask = Avx2.ShiftRightArithmetic(r1, 31);

                var sum1 = Avx2.Add(r1, d);
                var ge1 = Avx2.AndNot(Avx2.CompareGreaterThan(pv, sum1), ones);
                var nr1 = Avx2.Subtract(sum1, Avx2.And(ge1, pv));
                nr1 = Vector256.ConditionalSelect(negMask, r1, nr1);
                nr1.StoreUnsafe(ref r1Ref, off);

                var sum2 = Avx2.Add(r2, d);
                var ge2 = Avx2.AndNot(Avx2.CompareGreaterThan(pv, sum2), ones);
                var nr2 = Avx2.Subtract(sum2, Avx2.And(ge2, pv));
                nr2 = Vector256.ConditionalSelect(negMask, r2, nr2);
                nr2.StoreUnsafe(ref r2Ref, off);
            }
        }
        for (; k < n; k++)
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

    private static void GrayUpdateRootsSub(int[] soln1, int[] soln2, int[] deltaRow, int[] primes, int updStart)
    {
        int n = primes.Length;
        int k = updStart;
        if (UseSimd && Avx2.IsSupported && n - k >= 8)
        {
            ref int r1Ref = ref MemoryMarshal.GetArrayDataReference(soln1);
            ref int r2Ref = ref MemoryMarshal.GetArrayDataReference(soln2);
            ref int dRef = ref MemoryMarshal.GetArrayDataReference(deltaRow);
            ref int pRef = ref MemoryMarshal.GetArrayDataReference(primes);
            for (; k + 8 <= n; k += 8)
            {
                nuint off = (nuint)k;
                var r1 = Vector256.LoadUnsafe(ref r1Ref, off);
                var r2 = Vector256.LoadUnsafe(ref r2Ref, off);
                var d = Vector256.LoadUnsafe(ref dRef, off);
                var pv = Vector256.LoadUnsafe(ref pRef, off);
                var negMask = Avx2.ShiftRightArithmetic(r1, 31);

                var diff1 = Avx2.Subtract(r1, d);
                var lt1 = Avx2.ShiftRightArithmetic(diff1, 31);
                var nr1 = Avx2.Add(diff1, Avx2.And(lt1, pv));
                nr1 = Vector256.ConditionalSelect(negMask, r1, nr1);
                nr1.StoreUnsafe(ref r1Ref, off);

                var diff2 = Avx2.Subtract(r2, d);
                var lt2 = Avx2.ShiftRightArithmetic(diff2, 31);
                var nr2 = Avx2.Add(diff2, Avx2.And(lt2, pv));
                nr2 = Vector256.ConditionalSelect(negMask, r2, nr2);
                nr2.StoreUnsafe(ref r2Ref, off);
            }
        }
        for (; k < n; k++)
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

    private static void ScanThreshold(byte[] acc, int length, int threshold, List<int> hits)
    {
        hits.Clear();
        if (threshold <= 0)
        {
            for (int j = 0; j < length; j++) hits.Add(j);
            return;
        }
        if (threshold > 255) return;

        byte thr = (byte)threshold;
        int i = 0;
        if (UseSimd && Avx2.IsSupported)
        {
            ref byte accRef = ref MemoryMarshal.GetArrayDataReference(acc);
            var vthr = Vector256.Create(thr);
            for (; i + 128 <= length; i += 128)
            {
                var v0 = Vector256.LoadUnsafe(ref accRef, (nuint)i);
                var v1 = Vector256.LoadUnsafe(ref accRef, (nuint)(i + 32));
                var v2 = Vector256.LoadUnsafe(ref accRef, (nuint)(i + 64));
                var v3 = Vector256.LoadUnsafe(ref accRef, (nuint)(i + 96));
                var mx = Avx2.Max(Avx2.Max(v0, v1), Avx2.Max(v2, v3));
                uint any = Vector256.Equals(Avx2.Max(mx, vthr), mx).ExtractMostSignificantBits();
                if (any != 0)
                {
                    uint m0 = Vector256.Equals(Avx2.Max(v0, vthr), v0).ExtractMostSignificantBits();
                    while (m0 != 0) { hits.Add(i + BitOperations.TrailingZeroCount(m0)); m0 &= m0 - 1; }
                    uint m1 = Vector256.Equals(Avx2.Max(v1, vthr), v1).ExtractMostSignificantBits();
                    while (m1 != 0) { hits.Add(i + 32 + BitOperations.TrailingZeroCount(m1)); m1 &= m1 - 1; }
                    uint m2 = Vector256.Equals(Avx2.Max(v2, vthr), v2).ExtractMostSignificantBits();
                    while (m2 != 0) { hits.Add(i + 64 + BitOperations.TrailingZeroCount(m2)); m2 &= m2 - 1; }
                    uint m3 = Vector256.Equals(Avx2.Max(v3, vthr), v3).ExtractMostSignificantBits();
                    while (m3 != 0) { hits.Add(i + 96 + BitOperations.TrailingZeroCount(m3)); m3 &= m3 - 1; }
                }
            }
            for (; i + 32 <= length; i += 32)
            {
                var v0 = Vector256.LoadUnsafe(ref accRef, (nuint)i);
                uint m0 = Vector256.Equals(Avx2.Max(v0, vthr), v0).ExtractMostSignificantBits();
                while (m0 != 0) { hits.Add(i + BitOperations.TrailingZeroCount(m0)); m0 &= m0 - 1; }
            }
        }
        else if (UseSimd && Sse2.IsSupported)
        {
            ref byte accRef = ref MemoryMarshal.GetArrayDataReference(acc);
            var vthr = Vector128.Create(thr);
            for (; i + 64 <= length; i += 64)
            {
                var v0 = Vector128.LoadUnsafe(ref accRef, (nuint)i);
                var v1 = Vector128.LoadUnsafe(ref accRef, (nuint)(i + 16));
                var v2 = Vector128.LoadUnsafe(ref accRef, (nuint)(i + 32));
                var v3 = Vector128.LoadUnsafe(ref accRef, (nuint)(i + 48));
                var mx = Sse2.Max(Sse2.Max(v0, v1), Sse2.Max(v2, v3));
                uint any = Vector128.Equals(Sse2.Max(mx, vthr), mx).ExtractMostSignificantBits();
                if (any != 0)
                {
                    uint m0 = Vector128.Equals(Sse2.Max(v0, vthr), v0).ExtractMostSignificantBits();
                    while (m0 != 0) { hits.Add(i + BitOperations.TrailingZeroCount(m0)); m0 &= m0 - 1; }
                    uint m1 = Vector128.Equals(Sse2.Max(v1, vthr), v1).ExtractMostSignificantBits();
                    while (m1 != 0) { hits.Add(i + 16 + BitOperations.TrailingZeroCount(m1)); m1 &= m1 - 1; }
                    uint m2 = Vector128.Equals(Sse2.Max(v2, vthr), v2).ExtractMostSignificantBits();
                    while (m2 != 0) { hits.Add(i + 32 + BitOperations.TrailingZeroCount(m2)); m2 &= m2 - 1; }
                    uint m3 = Vector128.Equals(Sse2.Max(v3, vthr), v3).ExtractMostSignificantBits();
                    while (m3 != 0) { hits.Add(i + 48 + BitOperations.TrailingZeroCount(m3)); m3 &= m3 - 1; }
                }
            }
        }
        for (; i < length; i++)
        {
            if (acc[i] >= thr) hits.Add(i);
        }
    }

    internal static void SievePoly(byte[] acc, int length, int[] primes, byte[] logs, int[] soln1, int[] soln2, int startK = 0)
    {
        Array.Clear(acc, 0, length);
        int numPrimes = primes.Length;
        bool simd = UseSimd;
        for (int k = startK; k < numPrimes; k++)
        {
            int r1 = soln1[k];
            if (r1 < 0) continue;
            int p = primes[k];
            byte lp = logs[k];
            if (p == 2)
            {
                if (simd && Avx2.IsSupported)
                {
                    ushort pat = r1 == 0 ? lp : (ushort)(lp << 8);
                    var vpat = Vector256.Create(pat).AsByte();
                    ref byte accRef = ref MemoryMarshal.GetArrayDataReference(acc);
                    int pos = 0;
                    for (; pos + 32 <= length; pos += 32)
                    {
                        var v = Vector256.LoadUnsafe(ref accRef, (nuint)pos);
                        Avx2.Add(v, vpat).StoreUnsafe(ref accRef, (nuint)pos);
                    }
                    for (pos = (pos & ~1) + r1; pos < length; pos += 2)
                        acc[pos] += lp;
                }
                else
                {
                    for (int pos = r1; pos < length; pos += 2)
                        acc[pos] += lp;
                }
                continue;
            }
            if (simd)
            {
                int p2 = p + p;
                int p3 = p2 + p;
                int p4 = p2 + p2;
                int pos1 = r1;
                int pos2 = soln2[k];
                while (pos1 + p3 < length && pos2 + p3 < length)
                {
                    acc[pos1] += lp;
                    acc[pos2] += lp;
                    acc[pos1 + p] += lp;
                    acc[pos2 + p] += lp;
                    acc[pos1 + p2] += lp;
                    acc[pos2 + p2] += lp;
                    acc[pos1 + p3] += lp;
                    acc[pos2 + p3] += lp;
                    pos1 += p4;
                    pos2 += p4;
                }
                for (; pos1 < length; pos1 += p) acc[pos1] += lp;
                for (; pos2 < length; pos2 += p) acc[pos2] += lp;
            }
            else
            {
                for (int pos = r1; pos < length; pos += p)
                    acc[pos] += lp;
                int r2 = soln2[k];
                for (int pos = r2; pos < length; pos += p)
                    acc[pos] += lp;
            }
        }
    }

    private static bool TryAttempt(BigInteger nBig, int bound, StageProfile prof, int lpMultiplier, int lpSlackFactor, out BigInteger divisor)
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

        int m = SieveHalfWidth(nBig);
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

        long budget = (1L << SieveBudgetShift) * (fbSize + 16);
        long lpLimit = LpBound(bound, lpMultiplier);
        int words = (fbSize + 63) >> 6;
        var basis = new Gf2Basis(fbSize);
        var xs = new List<BigInteger>();
        var exps = new List<int[]>();
        var cofactors = new List<long>();
        var hubs = new Dictionary<long, LargePrimeRelation>();
        var seenLhs = new HashSet<BigInteger>();
        var dependencies = new List<ulong[]>();
        var acc = new byte[length];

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
                words, hubs, seenLhs, xs, exps, cofactors, basis, dependencies, prof, out divisor);
        }

        int startK = SieveStartIndex(primes, bound, s);
        int updStart = Math.Max(1, startK);
        long candidatesSieved = 0;
        int numB = 1 << (s - 1);

        foreach (int[] aIndices in IterATuples(primes, aTarget, s, loIdx, hiIdx))
        {
            if (candidatesSieved >= budget) break;
            t0 = StageProfile.Now();
            var (a, b, bList, soln1, soln2, bAinv) = InitAPolynomial(m, primes, roots, aIndices);
            prof.AddSieve(t0);

            long remPolys = (budget - candidatesSieved + length - 1) / length;
            int batchPolys = (int)Math.Min(numB, remPolys);
            if (NumThreads > 1 && batchPolys >= 2)
            {
                t0 = StageProfile.Now();
                int active = Math.Min(NumThreads, batchPolys);
                var twoBList = new BigInteger[s];
                for (int l = 0; l < s; l++) twoBList[l] = bList[l] << 1;

                var allCands = new List<MtCandidate>[batchPolys];
                int baseChunk = batchPolys / active;
                int extra = batchPolys % active;
                Parallel.For(0, active, new ParallelOptions { MaxDegreeOfParallelism = active }, worker =>
                {
                    int startPoly = worker * baseChunk + Math.Min(worker, extra);
                    int cnt = baseChunk + (worker < extra ? 1 : 0);
                    int endPoly = startPoly + cnt;

                    var wAcc = new byte[length];
                    var wHits = new List<int>(256);
                    var wSoln1 = (int[])soln1.Clone();
                    var wSoln2 = (int[])soln2.Clone();
                    BigInteger wB = b;

                    int g = startPoly ^ (startPoly >> 1);
                    for (int l = 1; l < s; l++)
                    {
                        if (((g >> (l - 1)) & 1) != 0)
                        {
                            wB -= twoBList[l];
                            GrayUpdateRootsAdd(wSoln1, wSoln2, bAinv[l], primes, updStart);
                        }
                    }

                    int fbSize = primes.Length + 1;
                    for (int polyIdx = startPoly; polyIdx < endPoly; polyIdx++)
                    {
                        if (polyIdx > startPoly)
                        {
                            int nu = BitOperations.TrailingZeroCount(polyIdx) + 1;
                            int[] deltaRow = bAinv[nu];
                            if (((polyIdx >> nu) & 1) == 0)
                            {
                                wB -= twoBList[nu];
                                GrayUpdateRootsAdd(wSoln1, wSoln2, deltaRow, primes, updStart);
                            }
                            else
                            {
                                wB += twoBList[nu];
                                GrayUpdateRootsSub(wSoln1, wSoln2, deltaRow, primes, updStart);
                            }
                        }

                        BigInteger c = (wB * wB - nBig) / a;
                        SievePoly(wAcc, length, primes, logs, wSoln1, wSoln2, startK);
                        ScanThreshold(wAcc, length, threshold, wHits);

                        var list = new List<MtCandidate>();
                        BigInteger twoB = wB << 1;
                        for (int hi = 0; hi < wHits.Count; hi++)
                        {
                            long x = wHits[hi] - m;
                            BigInteger qVal = (a * x + twoB) * x + c;
                            if (qVal.IsZero) continue;
                            int signBit = qVal.Sign < 0 ? 1 : 0;
                            BigInteger qAbs = signBit != 0 ? -qVal : qVal;
                            if (!TryFactorPositive(qAbs, primes, lpLimit, out var primeExps, out long cof))
                                continue;
                            var fullExps = new int[fbSize];
                            fullExps[0] = signBit;
                            Array.Copy(primeExps, 0, fullExps, 1, primeExps.Length);
                            for (int j = 0; j < aIndices.Length; j++)
                                fullExps[aIndices[j] + 1]++;
                            BigInteger lhs = Mod(a * x + wB, nBig);
                            list.Add(new MtCandidate(lhs, a * qVal, fullExps, cof));
                        }
                        allCands[polyIdx] = list;
                    }
                });

                prof.Polys += batchPolys;
                candidatesSieved += (long)batchPolys * length;
                prof.AddSieve(t0);

                for (int pIdx = 0; pIdx < batchPolys; pIdx++)
                {
                    if (MergeMtCandidates(nBig, primes, words, allCands[pIdx], hubs, seenLhs, xs, exps, cofactors, basis, dependencies, prof, out divisor))
                        return true;
                }
                continue;
            }

            for (int polyIdx = 0; polyIdx < numB; polyIdx++)
            {
                if (candidatesSieved >= budget) break;
                if (polyIdx > 0)
                {
                    t0 = StageProfile.Now();
                    int nu = BitOperations.TrailingZeroCount(polyIdx) + 1;
                    int[] deltaRow = bAinv[nu];
                    if (((polyIdx >> nu) & 1) == 0)
                    {
                        b -= bList[nu] << 1;
                        GrayUpdateRootsAdd(soln1, soln2, deltaRow, primes, updStart);
                    }
                    else
                    {
                        b += bList[nu] << 1;
                        GrayUpdateRootsSub(soln1, soln2, deltaRow, primes, updStart);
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
                    words, hubs, seenLhs, xs, exps, cofactors, basis, dependencies, prof, out divisor))
                    return true;
            }
        }
        return false;
    }

    private static bool ProcessPolyHits(
        BigInteger nBig, BigInteger a, BigInteger b, BigInteger c, int m, int[] aIndices,
        byte[] acc, int length, int threshold, int[] primes, long lpLimit, int words,
        Dictionary<long, LargePrimeRelation> hubs, HashSet<BigInteger> seenLhs,
        List<BigInteger> xs, List<int[]> exps, List<long> cofactors,
        Gf2Basis basis, List<ulong[]> dependencies, StageProfile prof, out BigInteger divisor)
    {
        divisor = BigInteger.Zero;
        BigInteger twoB = b << 1;
        int fbSize = primes.Length + 1;

        List<int>? simdHits = null;
        if (UseSimd)
        {
            simdHits = new List<int>(256);
            long tScan = StageProfile.Now();
            ScanThreshold(acc, length, threshold, simdHits);
            prof.AddSieve(tScan);
        }
        int totalIter = simdHits is not null ? simdHits.Count : length;
        for (int idx = 0; idx < totalIter; idx++)
        {
            int i;
            if (simdHits is not null)
            {
                i = simdHits[idx];
            }
            else
            {
                if (acc[idx] < threshold) continue;
                i = idx;
            }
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
            if (!TryFactorPositive(qAbs, primes, lpLimit, out var primeExps, out long cof))
            {
                prof.AddSieve(t0);
                continue;
            }
            var fullExps = new int[fbSize];
            fullExps[0] = signBit;
            Array.Copy(primeExps, 0, fullExps, 1, primeExps.Length);
            for (int j = 0; j < aIndices.Length; j++)
                fullExps[aIndices[j] + 1]++;

            BigInteger lhs = Mod(a * x + b, nBig);
            BigInteger negLhs = nBig - lhs;
            BigInteger canon = lhs <= negLhs ? lhs : negLhs;
            if (!seenLhs.Add(canon))
            {
                prof.AddSieve(t0);
                continue;
            }

            BigInteger xk = lhs;
            int[] e = fullExps;
            long relCof = 1;
            if (cof != 1)
            {
                prof.PartialRelations++;
                var paired = PairPartial(nBig, hubs, lhs, a * qVal, fullExps, cof);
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
            for (int k = 0; k < fbSize; k++)
            {
                if ((e[k] & 1) != 0)
                    parity[k >> 6] |= 1UL << (k & 63);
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

    private readonly record struct MtCandidate(BigInteger Lhs, BigInteger AqVal, int[] FullExps, long Cofactor);

    private static bool MergeMtCandidates(
        BigInteger nBig, int[] primes, int words, List<MtCandidate> cands,
        Dictionary<long, LargePrimeRelation> hubs, HashSet<BigInteger> seenLhs,
        List<BigInteger> xs, List<int[]> exps, List<long> cofactors,
        Gf2Basis basis, List<ulong[]> dependencies, StageProfile prof, out BigInteger divisor)
    {
        divisor = BigInteger.Zero;
        int fbSize = primes.Length + 1;
        for (int ci = 0; ci < cands.Count; ci++)
        {
            var cand = cands[ci];
            long t0 = StageProfile.Now();
            BigInteger negLhs = nBig - cand.Lhs;
            BigInteger canon = cand.Lhs <= negLhs ? cand.Lhs : negLhs;
            if (!seenLhs.Add(canon))
            {
                prof.AddSieve(t0);
                continue;
            }

            BigInteger xk = cand.Lhs;
            int[] e = cand.FullExps;
            long relCof = 1;
            if (cand.Cofactor != 1)
            {
                prof.PartialRelations++;
                var paired = PairPartial(nBig, hubs, cand.Lhs, cand.AqVal, cand.FullExps, cand.Cofactor);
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
            for (int k = 0; k < fbSize; k++)
            {
                if ((e[k] & 1) != 0)
                    parity[k >> 6] |= 1UL << (k & 63);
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

    /// <summary>Stage 6 for a dependency bitset: (X, Y) with X^2 ≡ Y^2 (mod n); index 0 is sign -1 (even total).</summary>
    internal static (BigInteger X, BigInteger Y) SquarePair(BigInteger n, int[] primes, List<BigInteger> xs, List<int[]> exps, List<long> cofactors, ulong[] dependency)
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
                y = y * cofactors[j] % n;
                var e = exps[j];
                for (int i = 0; i < e.Length; i++)
                    totals[i] += e[i];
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
