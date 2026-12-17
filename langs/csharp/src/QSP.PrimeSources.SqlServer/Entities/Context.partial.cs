using Microsoft.EntityFrameworkCore;

namespace QSP.PrimeSources.SqlServer.Entities;

public partial class Context : DbContext
{
    private string? ConnectionString { get; set; }

    public Context(string connectionString) : base()
    {
        this.ConnectionString = connectionString;
    }

    protected override void OnConfiguring(DbContextOptionsBuilder optionsBuilder)
    {
        if (!optionsBuilder.IsConfigured && this.ConnectionString != null)
            optionsBuilder.UseSqlServer(this.ConnectionString);
    }

    [DbFunction("udf_Primes")]
    public IQueryable<Prime> udf_Primes(int? Digits, int? Primes)
    {
        return FromExpression(() => udf_Primes(Digits, Primes));
    }
}
