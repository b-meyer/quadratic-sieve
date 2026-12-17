using Xunit;
using QSP;

namespace QSP.Tests;

public class UInt64FactorizerTests
{
    private readonly UInt64Factorizer _sut = new();

    [Theory]
    [InlineData(10403UL, 101UL, 103UL)]
    [InlineData(14351UL, 113UL, 127UL)]
    public void Factor_SmallSemiprime_ReturnsKnownFactors(ulong N, ulong expectedP, ulong expectedQ)
    {
        var (p, q) = _sut.Factor(N);

        Assert.Equal(N, p * q);
        Assert.True(
            (p == expectedP && q == expectedQ) || (p == expectedQ && q == expectedP),
            $"Expected {expectedP}×{expectedQ} but got {p}×{q}");
    }

    [Fact]
    public void Factor_LargeN_ReturnsNonTrivialFactors()
    {
        const ulong N = 7944981602881637UL;
        var (p, q) = _sut.Factor(N);

        Assert.Equal(N, p * q);
        Assert.True(p > 1UL && p < N, $"p={p} is trivial");
        Assert.True(q > 1UL && q < N, $"q={q} is trivial");
    }
}
