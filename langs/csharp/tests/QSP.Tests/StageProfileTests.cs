using System.Numerics;
using Xunit;

namespace QSP.Tests;

/// <summary>Per-stage telemetry (core/spec/cli.md, <c>stats</c>).</summary>
public class StageProfileTests
{
    [Fact]
    public void UInt64Factorizer_RecordsStagesAndCounters()
    {
        var profile = new StageProfile();
        var (p, q) = new UInt64Factorizer().Factor(7944981602881637UL, profile);
        Assert.Equal(7944981602881637UL, p * q);
        Assert.True(profile.GuardsMs >= 0 && profile.FactorBaseMs > 0 && profile.SieveMs > 0 && profile.Gf2Ms >= 0 && profile.ExtractMs >= 0);
        Assert.True(profile.B > 0 && profile.FbSize > 0 && profile.Relations > 0 && profile.DepsTried >= 1 && profile.Polys >= 1);
    }

    [Fact]
    public void BigIntegerFactorizer_MatchesUInt64Counters()
    {
        var narrow = new StageProfile();
        var wide = new StageProfile();
        new UInt64Factorizer().Factor(7944981602881637UL, narrow);
        new BigIntegerFactorizer().Factor(new BigInteger(7944981602881637UL), wide);
        Assert.Equal(
            (narrow.B, narrow.FbSize, narrow.Relations, narrow.DepsTried, narrow.PartialRelations, narrow.CombinedRelations, narrow.Polys),
            (wide.B, wide.FbSize, wide.Relations, wide.DepsTried, wide.PartialRelations, wide.CombinedRelations, wide.Polys));
    }

    [Fact]
    public void GuardAnswers_LeaveCountersAtZero()
    {
        var profile = new StageProfile();
        Assert.Equal((3UL, 5UL), new UInt64Factorizer().Factor(15, profile));
        Assert.Equal((0, 0, 0, 0, 0, 0, 0), (profile.B, profile.FbSize, profile.Relations, profile.DepsTried, profile.PartialRelations, profile.CombinedRelations, profile.Polys));
        Assert.Equal(0.0, profile.SieveMs);
    }
}
