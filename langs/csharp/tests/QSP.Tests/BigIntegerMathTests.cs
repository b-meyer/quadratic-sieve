using System.Numerics;
using Xunit;
using QSP.Internal;

namespace QSP.Tests;

public class BigIntegerMathTests
{
    [Theory]
    [InlineData(0, 0)]
    [InlineData(1, 1)]
    [InlineData(4, 2)]
    [InlineData(9, 3)]
    [InlineData(10, 3)]
    [InlineData(16, 4)]
    [InlineData(99, 9)]
    [InlineData(100, 10)]
    public void Sqrt_ReturnsFloor(ulong value, ulong expected)
    {
        Assert.Equal((BigInteger)expected, BigIntegerMath.Sqrt(new BigInteger(value)));
    }

    [Fact]
    public void Sqrt_Negative_Throws()
    {
        Assert.Throws<ArgumentOutOfRangeException>(() => BigIntegerMath.Sqrt(BigInteger.MinusOne));
    }
}
