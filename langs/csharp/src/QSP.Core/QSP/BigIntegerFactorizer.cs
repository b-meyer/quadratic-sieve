using System.Numerics;
using QSP.Internal;

namespace QSP;

/// <summary>
/// Quadratic Sieve factorizer for arbitrarily large <see cref="BigInteger"/> values (spec v2,
/// see core/spec/algorithm.md): guards, then a BigInteger log-sieve (<see cref="SieveEngine"/>).
/// </summary>
public sealed class BigIntegerFactorizer : IFactorizer<BigInteger>
{
    /// <summary>Returns (p, q) such that p * q == N; (1, N) when N is prime.</summary>
    /// <exception cref="ArgumentOutOfRangeException">N &lt; 2.</exception>
    public (BigInteger p, BigInteger q) Factor(BigInteger N) => Factor(N, null);

    /// <summary>Same as <see cref="Factor(BigInteger)"/>, additionally recording per-stage timings and counters into <paramref name="profile"/>.</summary>
    public (BigInteger p, BigInteger q) Factor(BigInteger N, StageProfile? profile)
    {
        profile ??= new StageProfile();
        long t0 = StageProfile.Now();
        var guarded = Guards(N);
        profile.AddGuards(t0);
        if (guarded is { } g)
            return g;

        var d = SieveEngine.SieveFactor(N, 0, profile);
        return (d, N / d);
    }

    private static (BigInteger p, BigInteger q)? Guards(BigInteger N)
    {
        if (N < 2)
            throw new ArgumentOutOfRangeException(nameof(N), N, "N must be >= 2.");
        if (Spec2.IsProbablePrime(N))
            return (BigInteger.One, N);
        if (N.IsEven)
            return (2, N / 2);
        int small = Spec2.SmallestSmallFactor(N);
        if (small != 0)
            return (small, N / small);
        var root = Spec2.ISqrt(N);
        if (root * root == N)
            return (root, root);
        return null;
    }
}
