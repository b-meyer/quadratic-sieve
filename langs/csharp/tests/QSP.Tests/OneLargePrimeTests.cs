using System.Numerics;
using QSP.Internal;
using Xunit;

namespace QSP.Tests;

/// <summary>One Large Prime variation (1LP, docs/upgrades.md phase 1); mirrors OneLargePrimeTests in langs/python/tests/test_qsp.py.</summary>
public class OneLargePrimeTests
{
    private static readonly BigInteger N = new BigInteger(1000003) * 1000033;
    private static readonly int Bound = SieveEngine.PrimeBound(N);
    private static readonly long Limit = SieveEngine.LpBound(Bound);
    private static readonly int[] Primes;
    private static readonly BigInteger[] PrimesBig;

    static OneLargePrimeTests()
    {
        Assert.True(SieveEngine.BuildFactorBase(N, Bound, out Primes, out _, out _));
        PrimesBig = [.. Primes.Select(p => new BigInteger(p))];
    }

    /// <summary>(x, Q, exps, c) for every full or partial relation among the first <paramref name="count"/> sieve points.</summary>
    private static IEnumerable<(BigInteger x, BigInteger q, ExpPair[] exps, long c)> Scan(int count)
    {
        var x0 = Spec2.ISqrt(N) + 1;
        for (int i = 0; i < count; i++)
        {
            var x = x0 + i;
            var q = x * x - N;
            if (SieveEngine.TryFactorWithCofactor(q, PrimesBig, Limit, out var exps, out var c))
                yield return (x, q, exps, (long)c);
        }
    }

    private static BigInteger NextPrime(BigInteger n)
    {
        while (!Spec2.IsProbablePrime(n))
            n++;
        return n;
    }

    private static ulong[] Parity(ExpPair[] exps, int fbSize)
    {
        var parity = new ulong[(fbSize + 63) >> 6];
        foreach (var pair in exps)
            if ((pair.Exp & 1) != 0)
                parity[pair.Index >> 6] |= 1UL << (pair.Index & 63);
        return parity;
    }

    [Fact]
    public void SpecV4_ParamTableAndSparseMerge()
    {
        var p3 = SieveEngine.GetSieveParamsForDigits(3);
        var p50 = SieveEngine.GetSieveParamsForDigits(50);
        var p52 = SieveEngine.GetSieveParamsForDigits(52);
        var p70 = SieveEngine.GetSieveParamsForDigits(70);
        var p72 = SieveEngine.GetSieveParamsForDigits(72);
        Assert.Equal(30, p3.Bound);
        Assert.Equal(28000, p50.Bound);
        Assert.Equal(28000 + ((48000 - 28000) * 2) / 5, p52.Bound);
        Assert.Equal(280000, p70.Bound);
        Assert.Equal((((280000L * 115) / 100) * 115) / 100, p72.Bound);
        var merged = SieveEngine.MergeSparse(
            [new ExpPair(0, 1), new ExpPair(2, 3), new ExpPair(5, 1)],
            [new ExpPair(2, 1), new ExpPair(4, 2), new ExpPair(5, 2)]);
        Assert.Equal([new ExpPair(0, 1), new ExpPair(2, 4), new ExpPair(4, 2), new ExpPair(5, 3)], merged);
    }

    [Theory]
    [InlineData(30)]
    [InlineData(31)]
    [InlineData(100)]
    [InlineData(101)]
    [InlineData(360)]
    [InlineData(934)]
    [InlineData(5000)]
    [InlineData(60000)]
    public void LpBound_NeverExceedsBSquared(long b)
    {
        Assert.Equal(Math.Min(b * b, SieveEngine.LpMultiplier * b), SieveEngine.LpBound(b));
        Assert.True(SieveEngine.LpBound(b) <= b * b);
    }

    [Fact]
    public void Cofactor_IsPrimeAndAboveBound()
    {
        var partials = Scan(20000).Where(r => r.c > 1).ToList();
        Assert.NotEmpty(partials);
        foreach (var (_, _, _, c) in partials)
        {
            Assert.True(Spec2.IsProbablePrime(c), $"cofactor {c} is not prime");
            Assert.True(c > Bound && c <= Limit, $"cofactor {c} outside ({Bound}, {Limit}]");
        }
    }

    [Fact]
    public void SlackUnits_AreIntegerFormulaOfTheConstants()
    {
        long ratio = SieveEngine.LpBound(Bound) / Bound;
        int bits = 64 - BitOperations.LeadingZeroCount((ulong)ratio);
        Assert.Equal(SieveEngine.LpSlackFactor * bits * SieveEngine.LogScale / 100, SieveEngine.LpSlackUnits(Bound));
        // B = 360, multiplier 100: bit_length(100) = 7 bits -> 7 * LogScale at 100 %, 75 * 7 * LogScale / 100 at 75 %
        Assert.Equal(7 * SieveEngine.LogScale, SieveEngine.LpSlackUnits(360, 100, 100));
        Assert.Equal(75 * 7 * SieveEngine.LogScale / 100, SieveEngine.LpSlackUnits(360, 100, 75));
        Assert.Equal(0, SieveEngine.LpSlackUnits(360, 100, 0));
    }

    [Fact]
    public void DisabledPath_MatchesV2()
    {
        Assert.Equal(0, SieveEngine.LpBound(Bound, 0));
        Assert.Equal(0, SieveEngine.LpSlackUnits(Bound, 0, 100));
        var prof = new StageProfile();
        var d = SieveEngine.SieveFactor(N, 0, prof, lpMultiplier: 0);
        Assert.True(d > 1 && d < N && (N % d).IsZero);
        Assert.Equal((0, 0), (prof.PartialRelations, prof.CombinedRelations));

        // limit 0 accepts exactly the factor-base-smooth values, with sparse (idx+1, exp) pairs
        for (int q = 2; q < 3000; q++)
        {
            bool found = SieveEngine.TryFactorWithCofactor(new BigInteger(q), PrimesBig, 0, out var exps, out var c);
            Assert.Equal(found, c.IsOne);
            if (found)
            {
                BigInteger product = BigInteger.One;
                foreach (var pair in exps)
                    product *= BigInteger.Pow(Primes[pair.Index - 1], pair.Exp);
                Assert.Equal(new BigInteger(q), product);
            }
        }
    }

    [Fact]
    public void HubPairing_KPartialsGiveKMinus1Combined()
    {
        const long c = 1009;
        var hubs = new Dictionary<long, LargePrimeRelation>();
        var xs = new BigInteger[] { 10, 11, 12, 13, 14 };
        ExpPair[] e1 = [new ExpPair(1, 1)];
        var results = xs.Select(x => SieveEngine.PairPartial(N, hubs, x, e1, c)).ToList();
        Assert.Null(results[0]);
        Assert.Equal(4, results.Count(r => r is not null));
        Assert.Equal(new BigInteger(10), hubs[c].K); // the first partial stays the hub
        for (int i = 1; i < xs.Length; i++)
        {
            var r = results[i]!;
            Assert.Equal(10 * xs[i] % N, r.K);
            Assert.Equal(new[] { new ExpPair(1, 2) }, r.Exponents);
            Assert.Equal(c, r.Cofactor);
        }
        var fresh = new Dictionary<long, LargePrimeRelation>();
        var again = xs.Select(x => SieveEngine.PairPartial(N, fresh, x, e1, c)).ToList();
        for (int i = 0; i < xs.Length; i++) // deterministic
        {
            Assert.Equal(results[i]?.K, again[i]?.K);
            Assert.Equal(results[i]?.Exponents, again[i]?.Exponents);
        }
    }

    [Fact]
    public void CombinedRelations_SatisfyCongruence()
    {
        var hubs = new Dictionary<long, LargePrimeRelation>();
        var combined = new List<LargePrimeRelation>();
        foreach (var (x, _q, exps, c) in Scan(40000))
        {
            if (c > 1 && SieveEngine.PairPartial(N, hubs, x, exps, c) is { } rel)
                combined.Add(rel);
        }
        Assert.True(combined.Count > 10, $"only {combined.Count} combined relations");
        foreach (var rel in combined)
        {
            BigInteger smooth = BigInteger.One;
            foreach (var pair in rel.Exponents)
                smooth *= BigInteger.Pow(Primes[pair.Index - 1], pair.Exp);
            BigInteger rhs = (new BigInteger(rel.Cofactor) * rel.Cofactor * smooth) % N;
            Assert.Equal(BigInteger.ModPow(rel.K, 2, N), rhs);
        }
    }

    [Fact]
    public void SquarePair_WithCombinedRelations()
    {
        var hubs = new Dictionary<long, LargePrimeRelation>();
        var xs = new List<BigInteger>();
        var exps = new List<ExpPair[]>();
        var cofactors = new List<long>();
        var basis = new Gf2Basis(Primes.Length + 1);
        int tested = 0;
        foreach (var (x, _q, e, c) in Scan(60000))
        {
            BigInteger k = x;
            ExpPair[] ex = e;
            long cof = 1;
            if (c > 1)
            {
                if (SieveEngine.PairPartial(N, hubs, x, e, c) is not { } rel)
                    continue;
                (k, ex, cof) = (rel.K, rel.Exponents, rel.Cofactor);
            }
            xs.Add(k);
            exps.Add(ex);
            cofactors.Add(cof);
            if (basis.Add(Parity(ex, Primes.Length + 1)) is { } dep)
            {
                tested++;
                var (a, b) = SieveEngine.SquarePair(N, Primes, xs, exps, cofactors, dep);
                Assert.Equal(a * a % N, b * b % N);
            }
        }
        Assert.True(tested > 0);
        Assert.Contains(cofactors, c => c > 1);
    }

    [Fact]
    public void ProfileCounters_AreConsistentAndMatchAcrossFactorizers()
    {
        var narrow = new StageProfile();
        var wide = new StageProfile();
        var (p, q) = new UInt64Factorizer().Factor((ulong)N, narrow);
        Assert.Equal(N, new BigInteger(p) * q);
        new BigIntegerFactorizer().Factor(N, wide);
        Assert.True(narrow.CombinedRelations <= narrow.Relations);
        Assert.True(narrow.CombinedRelations <= narrow.PartialRelations);
        Assert.Equal(
            (narrow.B, narrow.FbSize, narrow.Relations, narrow.DepsTried, narrow.PartialRelations, narrow.CombinedRelations),
            (wide.B, wide.FbSize, wide.Relations, wide.DepsTried, wide.PartialRelations, wide.CombinedRelations));
    }

    [Theory]
    [InlineData("10000000000", "30000000007")]
    [InlineData("100000000000", "700000000003")]
    [InlineData("123456789012", "987654321098")]
    public void Factors_SemiprimesOf20To25Digits(string pStart, string qStart)
    {
        var p = NextPrime(BigInteger.Parse(pStart));
        var q = NextPrime(BigInteger.Parse(qStart));
        var (a, b) = new BigIntegerFactorizer().Factor(p * q);
        Assert.Equal(p * q, a * b);
        Assert.Equal(new[] { p, q }.Order(), new[] { a, b }.Order());
    }
}
