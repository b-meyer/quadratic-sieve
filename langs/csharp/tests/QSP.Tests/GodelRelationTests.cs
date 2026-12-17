using Xunit;
using QSP.Internal;

namespace QSP.Tests;

public class GodelRelationTests
{
    [Fact]
    public void Constructor_SetsProperties()
    {
        var factors = new[] { 1, 2, 3 };
        var relation = new GodelRelation<int>(42, 7, factors);

        Assert.Equal(42, relation.K);
        Assert.Equal(7, relation.R);
        Assert.Same(factors, relation.Factors);
    }

    [Fact]
    public void Record_EqualityByValue()
    {
        var a = new GodelRelation<int>(1, 2, new[] { 3 });
        var b = new GodelRelation<int>(1, 2, new[] { 3 });

        Assert.Equal(a.K, b.K);
        Assert.Equal(a.R, b.R);
    }
}
