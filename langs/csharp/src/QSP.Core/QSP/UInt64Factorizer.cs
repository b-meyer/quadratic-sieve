using QSP.Internal;

namespace QSP;

/// <summary>
/// Quadratic Sieve factorizer optimized for 64-bit unsigned integers (spec v2, see core/spec/algorithm.md):
/// 128-bit Miller-Rabin and trial-division guards, then a ulong log-sieve (<see cref="SieveEngine"/>).
/// </summary>
public sealed class UInt64Factorizer : IFactorizer<ulong>
{
    /// <summary>Returns (p, q) such that p * q == N; (1, N) when N is prime.</summary>
    /// <exception cref="ArgumentOutOfRangeException">N &lt; 2.</exception>
    public (ulong p, ulong q) Factor(ulong N) => Factor(N, null);

    /// <summary>Same as <see cref="Factor(ulong)"/>, additionally recording per-stage timings and counters into <paramref name="profile"/>.</summary>
    public (ulong p, ulong q) Factor(ulong N, StageProfile? profile)
    {
        profile ??= new StageProfile();
        long t0 = StageProfile.Now();
        var guarded = Guards(N);
        profile.AddGuards(t0);
        if (guarded is { } g)
            return g;

        ulong d = SieveEngine.SieveFactor(N, 0, profile);
        return (d, N / d);
    }

    private static (ulong p, ulong q)? Guards(ulong N)
    {
        if (N < 2)
            throw new ArgumentOutOfRangeException(nameof(N), N, "N must be >= 2.");
        if (Spec2.IsProbablePrime(N))
            return (1, N);
        if ((N & 1) == 0)
            return (2, N / 2);
        int small = Spec2.SmallestSmallFactor(N);
        if (small != 0)
            return ((ulong)small, N / (ulong)small);
        ulong root = Spec2.ISqrt(N);
        if (root * root == N)
            return (root, root);
        return null;
    }
}
