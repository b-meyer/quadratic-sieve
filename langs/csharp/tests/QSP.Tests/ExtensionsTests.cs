using Xunit;
using QSP;

namespace QSP.Tests;

public class ExtensionsTests
{
    [Fact]
    public void EnumerateTo_InclusiveRange()
    {
        Assert.Equal(new[] { 0, 1, 2, 3, 4 }, 0.EnumerateTo(4));
    }

    [Fact]
    public void EnumerateTo_SingleElement()
    {
        Assert.Equal(new[] { 5 }, 5.EnumerateTo(5));
    }

    [Fact]
    public void EnumerateTo_EmptyWhenStartExceedsEnd()
    {
        Assert.Empty(3.EnumerateTo(1));
    }
}
