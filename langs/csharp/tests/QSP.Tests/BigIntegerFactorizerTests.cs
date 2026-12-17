using System.Numerics;
using Xunit;
using QSP;

namespace QSP.Tests;

public class BigIntegerFactorizerTests
{
    private readonly BigIntegerFactorizer _sut = new();

    [Theory]
    [InlineData(10403UL, 101UL, 103UL)]
    [InlineData(14351UL, 113UL, 127UL)]
    public void Factor_SmallSemiprime_ReturnsKnownFactors(ulong n, ulong expectedP, ulong expectedQ)
    {
        var N = new BigInteger(n);
        var ep = new BigInteger(expectedP);
        var eq = new BigInteger(expectedQ);

        var (p, q) = _sut.Factor(N);

        Assert.Equal(N, p * q);
        Assert.True(
            (p == ep && q == eq) || (p == eq && q == ep),
            $"Expected {ep}×{eq} but got {p}×{q}");
    }

    [Fact]
    public void Factor_LargeN_ReturnsNonTrivialFactors()
    {
        var N = new BigInteger(7944981602881637UL);
        var (p, q) = _sut.Factor(N);

        Assert.Equal(N, p * q);
        Assert.True(p > BigInteger.One && p < N, $"p={p} is trivial");
        Assert.True(q > BigInteger.One && q < N, $"q={q} is trivial");
    }
}
