using System.Diagnostics;

namespace QSP;

/// <summary>
/// Per-stage wall time (high-resolution <see cref="Stopwatch"/> ticks) and algorithmic counters for one factorization
/// (core/spec/cli.md, <c>stats</c>). Stage times accumulate over every bound-doubling attempt; counters describe the last attempt.
/// </summary>
public sealed class StageProfile
{
    private long _guards, _factorBase, _sieve, _gf2, _extract;

    /// <summary>Largest factor-base prime bound of the last attempt (0 when the guards answered).</summary>
    public int B { get; internal set; }

    /// <summary>Factor-base size of the last attempt (including row 0 = -1).</summary>
    public int FbSize { get; internal set; }

    /// <summary>Smooth relations collected in the last attempt.</summary>
    public int Relations { get; internal set; }

    /// <summary>Congruence-of-squares candidates (X, Y) tested in the last attempt.</summary>
    public int DepsTried { get; internal set; }

    /// <summary>1LP partial relations (one large prime cofactor) found in the last attempt, hubs included.</summary>
    public int PartialRelations { get; internal set; }

    /// <summary>Full relations built from two partials sharing a large prime in the last attempt (counted in <see cref="Relations"/>).</summary>
    public int CombinedRelations { get; internal set; }

    /// <summary>SIQS polynomials sieved in the last attempt.</summary>
    public int Polys { get; internal set; }

    /// <summary>Accumulated milliseconds in this stage.</summary>
    public double GuardsMs => ToMs(_guards);
    /// <summary>Accumulated milliseconds in this stage.</summary>
    public double FactorBaseMs => ToMs(_factorBase);
    /// <summary>Accumulated milliseconds in this stage.</summary>
    public double SieveMs => ToMs(_sieve);
    /// <summary>Accumulated milliseconds in this stage.</summary>
    public double Gf2Ms => ToMs(_gf2);
    /// <summary>Accumulated milliseconds in this stage.</summary>
    public double ExtractMs => ToMs(_extract);

    internal static long Now() => Stopwatch.GetTimestamp();

    internal void AddGuards(long start) => _guards += Stopwatch.GetTimestamp() - start;
    internal void AddFactorBase(long start) => _factorBase += Stopwatch.GetTimestamp() - start;
    internal void AddSieve(long start) => _sieve += Stopwatch.GetTimestamp() - start;
    internal void AddGf2(long start) => _gf2 += Stopwatch.GetTimestamp() - start;
    internal void AddExtract(long start) => _extract += Stopwatch.GetTimestamp() - start;

    internal void BeginAttempt(int bound)
    {
        B = bound;
        FbSize = 0;
        Relations = 0;
        DepsTried = 0;
        PartialRelations = 0;
        CombinedRelations = 0;
        Polys = 0;
    }

    private static double ToMs(long ticks) => ticks * 1000.0 / Stopwatch.Frequency;
}
