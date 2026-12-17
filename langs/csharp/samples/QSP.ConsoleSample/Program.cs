using System.Diagnostics;
using System.Numerics;
using Microsoft.Extensions.Configuration;
using QSP;
using QSP.PrimeSources.SqlServer;

var config = new ConfigurationBuilder()
    .SetBasePath(Directory.GetCurrentDirectory())
    .AddJsonFile("appsettings.json", optional: false)
    .Build();

var connStr = config.GetConnectionString("GIL_Primes")!;

using var primeSource = new SqlServerPrimeSource(connStr);

var u64 = new UInt64Factorizer();
var big = new BigIntegerFactorizer();

var stopwatch = new Stopwatch();
var primes = primeSource.GetPrimes(8).Take(20).ToList();

Console.WriteLine("ulong Factorizer");
Console.WriteLine(new string('-', 60));
for (int i = 0; i < primes.Count - 1; i += 2)
{
    ulong N = primes[i] * primes[i + 1];
    stopwatch.Restart();
    var (p, q) = u64.Factor(N);
    stopwatch.Stop();
    Console.WriteLine($"N={N}: {p} × {q}  [{stopwatch.ElapsedMilliseconds} ms]");
}

Console.WriteLine();
Console.WriteLine("BigInteger Factorizer");
Console.WriteLine(new string('-', 60));
for (int i = 0; i < primes.Count - 1; i += 2)
{
    BigInteger N = (BigInteger)primes[i] * primes[i + 1];
    stopwatch.Restart();
    var (p, q) = big.Factor(N);
    stopwatch.Stop();
    Console.WriteLine($"N={N}: {p} × {q}  [{stopwatch.ElapsedMilliseconds} ms]");
}
