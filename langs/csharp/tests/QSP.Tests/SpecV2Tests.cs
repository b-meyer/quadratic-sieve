using System.Numerics;
using System.Text.Json;
using QSP.Internal;
using Xunit;

namespace QSP.Tests;

/// <summary>Spec v2 (core/spec/algorithm.md): guards, Legendre factor base, Tonelli-Shanks, GF(2), overflow-free null space.</summary>
public class SpecV2Tests
{
    private static readonly UInt64Factorizer U = new();
    private static readonly BigIntegerFactorizer Big = new();

    private static bool NaivePrime(int n)
    {
        if (n < 2) return false;
        for (int d = 2; (long)d * d <= n; d++)
            if (n % d == 0) return false;
        return true;
    }

    private static string FindVectors()
    {
        for (var dir = new DirectoryInfo(AppContext.BaseDirectory); dir is not null; dir = dir.Parent)
        {
            var candidate = Path.Combine(dir.FullName, "core", "vectors", "semiprimes.json");
            if (File.Exists(candidate)) return candidate;
        }
        throw new FileNotFoundException("core/vectors/semiprimes.json not found above " + AppContext.BaseDirectory);
    }

    private static void AssertSplit(BigInteger n, (BigInteger p, BigInteger q) r)
    {
        Assert.Equal(n, r.p * r.q);
        Assert.True(r.p > 1 && r.p < n && r.q > 1 && r.q < n, $"trivial split {r.p} x {r.q} of {n}");
    }

    [Fact]
    public void SharedVectors_AllPass_InBothFactorizers()
    {
        using var doc = JsonDocument.Parse(File.ReadAllText(FindVectors()));
        Assert.Equal(2, doc.RootElement.GetProperty("spec_version").GetInt32());
        int checkedCount = 0;
        foreach (var v in doc.RootElement.GetProperty("vectors").EnumerateArray())
        {
            string id = v.GetProperty("id").GetString()!;
            string expect = v.GetProperty("expect").GetString()!;
            Assert.False(v.TryGetProperty("known_failures", out _), $"{id}: v2 has no known failures");
            if (!BigInteger.TryParse(v.GetProperty("n").GetString(), out var n) || v.GetProperty("n").GetString()!.Any(c => !char.IsAsciiDigit(c) && c != '-'))
                continue; // non-numeric invalid vectors are the CLI's job
            if (expect == "invalid")
            {
                Assert.Throws<ArgumentOutOfRangeException>(() => Big.Factor(n));
                continue;
            }
            var results = new List<(BigInteger, BigInteger)> { Big.Factor(n) };
            if (n <= ulong.MaxValue)
            {
                var (up, uq) = U.Factor((ulong)n);
                results.Add((up, uq));
            }
            foreach (var (p, q) in results)
            {
                Assert.True(p * q == n, id);
                if (expect == "prime")
                    Assert.True(p.IsOne && q == n, id);
                else
                {
                    Assert.True(p > 1 && p < n && q > 1 && q < n, id);
                    if (v.TryGetProperty("p", out var pe) && !v.TryGetProperty("any_split", out _))
                    {
                        var ep = BigInteger.Parse(pe.GetString()!);
                        var eq = BigInteger.Parse(v.GetProperty("q").GetString()!);
                        Assert.True((p == ep && q == eq) || (p == eq && q == ep), $"{id}: {p} x {q}");
                    }
                }
            }
            checkedCount++;
        }
        Assert.True(checkedCount >= 37, $"only {checkedCount} vectors checked");
    }

    [Theory]
    [InlineData(0UL)]
    [InlineData(1UL)]
    public void BelowTwo_Throws(ulong n)
    {
        Assert.Throws<ArgumentOutOfRangeException>(() => U.Factor(n));
        Assert.Throws<ArgumentOutOfRangeException>(() => Big.Factor(n));
    }

    [Fact]
    public void Two_IsPrime()
    {
        Assert.Equal((1UL, 2UL), U.Factor(2));
        Assert.Equal((BigInteger.One, new BigInteger(2)), Big.Factor(2));
    }

    [Theory]
    [InlineData(4UL)]
    [InlineData(6UL)]
    [InlineData(100UL)]
    [InlineData(1000000UL)]
    public void EvenComposite_SplitsOffTwo(ulong n)
    {
        Assert.Equal((2UL, n / 2), U.Factor(n));
        Assert.Equal((new BigInteger(2), new BigInteger(n / 2)), Big.Factor(n));
    }

    [Theory]
    [InlineData(9UL, 3UL)]
    [InlineData(25UL, 5UL)]
    [InlineData(10201UL, 101UL)]
    [InlineData(1000006000009UL, 1000003UL)]
    [InlineData(18446744030759878681UL, 4294967291UL)] // largest prime below 2^32, squared
    public void PerfectSquare_ReturnsRootTwice(ulong n, ulong root)
    {
        Assert.Equal((root, root), U.Factor(n));
        Assert.Equal((new BigInteger(root), new BigInteger(root)), Big.Factor(n));
    }

    [Theory]
    [InlineData(69UL, 3UL, 23UL)]
    [InlineData(2743UL, 13UL, 211UL)]
    [InlineData(785UL, 5UL, 157UL)]
    [InlineData(1671UL, 3UL, 557UL)]
    [InlineData(3000009UL, 3UL, 1000003UL)]
    public void SmallFactor_FoundByTrialDivision(ulong n, ulong p, ulong q)
    {
        Assert.Equal((p, q), U.Factor(n));
        Assert.Equal((new BigInteger(p), new BigInteger(q)), Big.Factor(n));
    }

    [Theory]
    [InlineData(2305843009213693951UL)] // 2^61 - 1
    [InlineData(3215031751UL)] // strong pseudoprime to 2,3,5,7 (composite): must NOT be prime
    public void PrimalityGuard(ulong n)
    {
        bool isPrime = n == 2305843009213693951UL;
        Assert.Equal(isPrime, Spec2.IsProbablePrime(n));
        Assert.Equal(isPrime, Spec2.IsProbablePrime((BigInteger)n));
        var (p, q) = U.Factor(n);
        Assert.Equal(isPrime, p == 1);
        Assert.Equal(n, p * q);
    }

    [Fact]
    public void Primality_MatchesTrialDivision_BelowTenThousand()
    {
        for (int n = 0; n < 10000; n++)
        {
            Assert.Equal(NaivePrime(n), Spec2.IsProbablePrime((ulong)n));
            Assert.Equal(NaivePrime(n), Spec2.IsProbablePrime((BigInteger)n));
        }
        var mersenne89 = BigInteger.Pow(2, 89) - 1;
        Assert.True(Spec2.IsProbablePrime(mersenne89));
        Assert.Equal((BigInteger.One, mersenne89), Big.Factor(mersenne89));
        Assert.False(Spec2.IsProbablePrime(4294967297UL)); // F5 = 641 * 6700417
        Assert.False(Spec2.IsProbablePrime((BigInteger)4294967297UL));
    }

    [Fact]
    public void EveryNBelow3000_SplitsOrIsPrime_InBothFactorizers()
    {
        for (ulong n = 2; n < 3000; n++)
        {
            var (p, q) = U.Factor(n);
            Assert.Equal(n, p * q);
            Assert.Equal(NaivePrime((int)n), p == 1);
            if (p != 1) Assert.True(p > 1 && p < n && q > 1 && q < n);
            var (bp, bq) = Big.Factor(n);
            Assert.Equal((BigInteger)n, bp * bq);
            Assert.Equal(NaivePrime((int)n), bp.IsOne);
        }
    }

    [Theory]
    [InlineData(3000001570000187UL)] // nullity 32 in v1
    [InlineData(140739635773439UL)]  // nullity 31 in v1
    public void HighNullity_NoThirtyTwoBitOverflow(ulong n)
    {
        var (up, uq) = U.Factor(n);
        AssertSplit(n, (up, uq));
        AssertSplit(n, Big.Factor(n));
    }

    [Fact]
    public void Gf2Basis_ReportsEveryNullVector_EvenBeyondNullity31()
    {
        var basis = new Gf2Basis(8);
        for (int i = 0; i < 70; i++)
        {
            var dep = basis.Add(new ulong[1]); // zero vector: always a dependency
            Assert.NotNull(dep);
            Assert.Equal(1UL << (i & 63), dep![i >> 6]);
        }
        Assert.Equal(0, basis.Rank);
    }

    [Fact]
    public void Gf2Basis_DependenciesSumToZero()
    {
        var rnd = new Random(5);
        var rows = Enumerable.Range(0, 40).Select(_ => (ulong)rnd.Next(1 << 12)).ToArray();
        var basis = new Gf2Basis(12);
        int deps = 0;
        for (int i = 0; i < rows.Length; i++)
        {
            var dep = basis.Add([rows[i]]);
            if (dep is null) continue;
            deps++;
            ulong acc = 0;
            for (int j = 0; j <= i; j++)
                if ((dep[j >> 6] >> (j & 63) & 1) != 0) acc ^= rows[j];
            Assert.Equal(0UL, acc);
        }
        Assert.Equal(40, deps + basis.Rank);
        Assert.True(basis.Rank <= 12);
    }

    [Fact]
    public void SqrtModPrime_RootsAreCorrect_AndNonResiduesRejected()
    {
        foreach (int p in new[] { 3, 5, 7, 13, 17, 41, 97, 193, 257, 7681, 65537, 2147483647 })
        {
            int step = Math.Max(1, p / 300);
            for (long a = 0; a < p; a += step)
            {
                int r = Spec2.SqrtModPrime(a, p);
                if (r < 0)
                    Assert.NotEqual(1L, (long)BigInteger.ModPow(a, (p - 1) / 2, p));
                else
                    Assert.Equal(a % p, (long)r * r % p);
            }
        }
    }

    [Fact]
    public void FactorBase_IsLegendreFiltered_WithRoots()
    {
        var n = new BigInteger(10403);
        Assert.True(SieveEngine.BuildFactorBase(n, 100, out var primes, out var roots, out _));
        Assert.Equal(2, primes[0]);
        for (int i = 0; i < primes.Length; i++)
        {
            Assert.True(((long)roots[i] * roots[i] - 10403) % primes[i] == 0);
            if (primes[i] > 2)
                Assert.Equal(BigInteger.One, BigInteger.ModPow(n, (primes[i] - 1) / 2, primes[i]));
        }
        foreach (int p in Spec2.PrimesUpTo(100).Where(p => p > 2 && !primes.Contains(p)))
            Assert.Equal(p - 1, (int)BigInteger.ModPow(n, (p - 1) / 2, p));
    }

    [Fact]
    public void FactorBase_ReportsPrimeDividingN()
    {
        Assert.False(SieveEngine.BuildFactorBase(1009 * 1013, 1100, out _, out _, out int divisor));
        Assert.Equal(1009, divisor);
    }

    [Fact]
    public void PrimeBound_GrowsWithN()
    {
        Assert.Equal(30, SieveEngine.PrimeBound(101));
        Assert.Equal(30, SieveEngine.PrimeBound(10403)); // < 50d uses Spec v3 formula
        Assert.True(SieveEngine.PrimeBound(BigInteger.Pow(10, 21)) > SieveEngine.PrimeBound(BigInteger.Pow(10, 12)));
        Assert.True(SieveEngine.PrimeBound(BigInteger.Pow(10, 65)) > SieveEngine.PrimeBound(BigInteger.Pow(10, 50)));
        var p49 = SieveEngine.GetSieveParams(BigInteger.Pow(10, 48)); // 49 digits
        var p50 = SieveEngine.GetSieveParams(BigInteger.Pow(10, 49)); // 50 digits
        Assert.Equal(1, p49.MaxSieveExtensions);
        Assert.Equal(SieveEngine.LpMultiplier, p49.LpMultiplier);
        Assert.Equal(28000, p50.Bound);
        Assert.Equal(SieveEngine.MaxSieveExtensions, p50.MaxSieveExtensions);
    }

    [Theory]
    [InlineData(10403UL)]
    [InlineData(14351UL)]
    [InlineData(100160063UL)]
    [InlineData(7944981602881637UL)]
    public void TinyBound_IsWidenedAdaptively(ulong n)
    {
        ulong d = SieveEngine.SieveFactor(n, bound: 3);
        Assert.True(d > 1 && d < n && n % d == 0);
        var db = SieveEngine.SieveFactor((BigInteger)n, bound: 3);
        Assert.True(db > 1 && db < n && n % db == 0);
    }

    [Fact]
    public void ISqrt_IsFloor()
    {
        var rnd = new Random(1);
        for (int i = 0; i < 300; i++)
        {
            var x = new BigInteger(rnd.NextInt64()) * rnd.NextInt64() + rnd.Next();
            var r = Spec2.ISqrt(x);
            Assert.True(r * r <= x && x < (r + 1) * (r + 1));
        }
        Assert.Equal(4294967295UL, Spec2.ISqrt(ulong.MaxValue));
        Assert.Equal(4294967295UL, Spec2.ISqrt(18446744065119617025UL));
    }

    [Fact]
    public void RandomSemiprimes_RoundTrip()
    {
        var rnd = new Random(2026);
        var primes = Spec2.PrimesUpTo(60000).Where(p => p > 100).ToArray();
        for (int i = 0; i < 60; i++)
        {
            ulong p = (ulong)primes[rnd.Next(primes.Length)], q = (ulong)primes[rnd.Next(primes.Length)];
            ulong n = p * q;
            var (a, b) = U.Factor(n);
            Assert.Equal(n, a * b);
            Assert.True(a > 1 && b > 1);
            if (p != q) Assert.True((a == p && b == q) || (a == q && b == p));
        }
    }

    [Fact]
    public void BigInteger_TwentyEightDigitSemiprime()
    {
        var p = BigInteger.Parse("100000000000031"); // prime
        var q = BigInteger.Parse("99999999999973");  // prime
        Assert.True(Spec2.IsProbablePrime(p) && Spec2.IsProbablePrime(q));
        var n = p * q;
        AssertSplit(n, Big.Factor(n));
    }
}

