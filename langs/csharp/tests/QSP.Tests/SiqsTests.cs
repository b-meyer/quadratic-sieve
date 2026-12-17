using System.Numerics;
using QSP.Internal;
using Xunit;

namespace QSP.Tests;

/// <summary>Spec v3 SIQS unit tests: A-tuple selection, Contini Gray-code B updates, -1 sign row, and 1LP+SIQS.</summary>
public class SiqsTests
{
    private static readonly BigInteger N = BigInteger.Parse("1000000000039") * BigInteger.Parse("1000000000061");

    [Fact]
    public void ChooseS_And_IterATuples_AreDeterministicAndDistinct()
    {
        int bound = SieveEngine.PrimeBound(BigInteger.Log(N));
        Assert.True(SieveEngine.BuildFactorBase(N, bound, out var primes, out _, out _));
        int m = SieveEngine.SieveHalfWidth(N);
        BigInteger aTarget = Spec2.ISqrt(N << 1) / m;
        var (s, lo, hi) = SieveEngine.ChooseS(primes, aTarget);
        Assert.True(s >= 2);
        var tuples1 = SieveEngine.IterATuples(primes, aTarget, s, lo, hi).Take(20).ToList();
        var tuples2 = SieveEngine.IterATuples(primes, aTarget, s, lo, hi).Take(20).ToList();
        Assert.Equal(tuples1.Count, tuples2.Count);
        var seen = new HashSet<string>();
        for (int i = 0; i < tuples1.Count; i++)
        {
            Assert.Equal(tuples1[i], tuples2[i]);
            Assert.Equal(s, tuples1[i].Length);
            Assert.True(seen.Add(string.Join(",", tuples1[i])));
            for (int j = 0; j < s; j++)
            {
                Assert.InRange(tuples1[i][j], lo, hi);
                if (j > 0) Assert.True(tuples1[i][j] > tuples1[i][j - 1]);
            }
        }
    }

    [Fact]
    public void PolynomialIdentity_And_GrayCodeRootUpdates_AreExact()
    {
        int bound = SieveEngine.PrimeBound(BigInteger.Log(N));
        Assert.True(SieveEngine.BuildFactorBase(N, bound, out var primes, out var roots, out _));
        int m = SieveEngine.SieveHalfWidth(N);
        BigInteger aTarget = Spec2.ISqrt(N << 1) / m;
        var (s, lo, hi) = SieveEngine.ChooseS(primes, aTarget);
        int[] aIdx = SieveEngine.IterATuples(primes, aTarget, s, lo, hi).First();
        var aSet = new HashSet<int>(aIdx);
        var (a, b, bList, soln1, soln2, bAinv) = SieveEngine.InitAPolynomial(m, primes, roots, aIdx);

        var seenB = new HashSet<BigInteger>();
        int numB = 1 << (s - 1);
        for (int polyIdx = 0; polyIdx < numB; polyIdx++)
        {
            if (polyIdx > 0)
            {
                int nu = BitOperations.TrailingZeroCount(polyIdx) + 1;
                int[] deltaRow = bAinv[nu];
                if (((polyIdx >> nu) & 1) == 0)
                {
                    b -= bList[nu] << 1;
                    for (int k = 1; k < primes.Length; k++)
                    {
                        if (soln1[k] < 0) continue;
                        int p = primes[k], d = deltaRow[k];
                        soln1[k] = (soln1[k] + d) % p;
                        soln2[k] = (soln2[k] + d) % p;
                    }
                }
                else
                {
                    b += bList[nu] << 1;
                    for (int k = 1; k < primes.Length; k++)
                    {
                        if (soln1[k] < 0) continue;
                        int p = primes[k], d = deltaRow[k];
                        soln1[k] = (soln1[k] - d + p) % p;
                        soln2[k] = (soln2[k] - d + p) % p;
                    }
                }
            }
            Assert.True(seenB.Add(b));
            Assert.True(((b * b - N) % a).IsZero);
            BigInteger c = (b * b - N) / a;
            foreach (long x in new long[] { -m, -17, 0, 17, m })
            {
                BigInteger qVal = (a * x + (b << 1)) * x + c;
                BigInteger axB = a * x + b;
                Assert.Equal(axB * axB - N, a * qVal);
            }
            for (int k = 0; k < primes.Length; k++)
            {
                int p = primes[k];
                if (aSet.Contains(k))
                {
                    Assert.Equal(-1, soln1[k]);
                    continue;
                }
                if (p == 2)
                {
                    Assert.Equal((1 - b + m).IsEven ? 0 : 1, soln1[k]);
                    continue;
                }
                BigInteger aInv = BigInteger.ModPow(a % p, p - 2, p);
                int exp1 = (int)(((aInv * (roots[k] - b) + m) % p + p) % p);
                int exp2 = (int)(((aInv * (-roots[k] - b) + m) % p + p) % p);
                Assert.Equal(exp1, soln1[k]);
                Assert.Equal(exp2, soln2[k]);
            }
        }
        Assert.Equal(numB, seenB.Count);
    }

    [Fact]
    public void Factors_30DigitSemiprime_AndRecordsPolys()
    {
        BigInteger p = BigInteger.Parse("100000000031339");
        BigInteger q = BigInteger.Parse("300000000073327");
        BigInteger n = p * q;
        var prof = new StageProfile();
        var (a, b) = new BigIntegerFactorizer().Factor(n, prof);
        Assert.Equal(n, a * b);
        Assert.Equal(new[] { p, q }.Order(), new[] { a, b }.Order());
        Assert.True(prof.Polys > 0);
        Assert.True(SieveEngine.BuildFactorBase(n, prof.B, out var primes, out _, out _));
        Assert.Equal(primes.Length + 1, prof.FbSize);
    }

    [Fact]
    public void Phase3_LogScaleFor_StepsDownToPreventByteOverflow()
    {
        Assert.Equal(2, SieveEngine.LogScale);
        Assert.Equal(2, SieveEngine.LogScaleFor(0));
        Assert.Equal(2, SieveEngine.LogScaleFor(SieveEngine.LogScaleFallbackBits - 1));
        Assert.Equal(1, SieveEngine.LogScaleFor(SieveEngine.LogScaleFallbackBits));
        Assert.Equal(1, SieveEngine.LogScaleFor(200));

        int bound = SieveEngine.PrimeBound(BigInteger.Log(N));
        Assert.True(SieveEngine.BuildFactorBase(N, bound, out var primes, out _, out _));
        BigInteger limit = BigInteger.One << 114;
        BigInteger prod = BigInteger.One;
        int acc = 0;
        int scale = SieveEngine.LogScaleFor(114);
        foreach (int p in primes)
        {
            if (prod * p >= limit) break;
            prod *= p;
            acc += (int)Math.Round(Math.Log2(p) * scale, MidpointRounding.ToEven);
        }
        Assert.True(acc <= 255);
    }

    [Fact]
    public void Phase3_SieveStartIndex_GatesSmallPrimeSkipping()
    {
        int[] primes = [2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37, 41];
        Assert.Equal(0, SieveEngine.SieveStartIndex(primes, 1000, 0));
        Assert.Equal(0, SieveEngine.SieveStartIndex(primes, SieveEngine.SieveSkipMinBound - 1, 3));
        int idx = SieveEngine.SieveStartIndex(primes, SieveEngine.SieveSkipMinBound, 3);
        Assert.Equal(31, primes[idx]);
        for (int i = 0; i < idx; i++)
            Assert.True(primes[i] <= SieveEngine.SieveSkipMax);
    }

    [Fact]
    public void Phase3_ByteSieve_MatchesReferenceIntSieveWithoutOverflow()
    {
        int bound = SieveEngine.PrimeBound(BigInteger.Log(N));
        Assert.True(SieveEngine.BuildFactorBase(N, bound, out var primes, out var roots, out _));
        int m = SieveEngine.SieveHalfWidth(N);
        int length = 2 * m + 1;
        BigInteger aTarget = Spec2.ISqrt(N << 1) / m;
        var (s, lo, hi) = SieveEngine.ChooseS(primes, aTarget);
        int[] aIdx = SieveEngine.IterATuples(primes, aTarget, s, lo, hi).First();
        var (_, _, _, soln1, soln2, _) = SieveEngine.InitAPolynomial(m, primes, roots, aIdx);

        var logs = new byte[primes.Length];
        for (int i = 0; i < primes.Length; i++)
            logs[i] = (byte)Math.Round(Math.Log2(primes[i]) * SieveEngine.LogScale, MidpointRounding.ToEven);

        int startK = SieveEngine.SieveStartIndex(primes, bound, s);
        var accByte = new byte[length];
        SieveEngine.SievePoly(accByte, length, primes, logs, soln1, soln2, startK);

        var refInt = new int[length];
        for (int k = startK; k < primes.Length; k++)
        {
            int r1 = soln1[k];
            if (r1 < 0) continue;
            int p = primes[k];
            int lp = logs[k];
            if (p == 2) { for (int pos = r1; pos < length; pos += 2) refInt[pos] += lp; continue; }
            for (int pos = r1; pos < length; pos += p) refInt[pos] += lp;
            for (int pos = soln2[k]; pos < length; pos += p) refInt[pos] += lp;
        }
        int maxRef = 0;
        for (int i = 0; i < length; i++)
        {
            if (refInt[i] > maxRef) maxRef = refInt[i];
            Assert.Equal(refInt[i], accByte[i]);
        }
        Assert.True(maxRef <= 255);
    }
}
