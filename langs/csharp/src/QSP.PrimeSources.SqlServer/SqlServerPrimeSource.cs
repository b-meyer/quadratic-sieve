using QSP.PrimeSources.SqlServer.Entities;

namespace QSP.PrimeSources.SqlServer;

/// <summary>Prime source backed by SQL Server via EF Core.</summary>
public sealed class SqlServerPrimeSource : IPrimeSource, IDisposable
{
    private readonly Context _ctx;

    /// <summary>Initialises the source with the given SQL Server connection string.</summary>
    public SqlServerPrimeSource(string connectionString) => _ctx = new(connectionString);

    /// <inheritdoc/>
    public IEnumerable<ulong> GetPrimes(int digitCount) =>
        _ctx.udf_Primes(digitCount, null).Select(p => ulong.Parse(p.PRM_Value));

    /// <inheritdoc/>
    public void Dispose() => _ctx.Dispose();
}
