using System.Numerics;
using BenchmarkDotNet.Attributes;
using BenchmarkDotNet.Jobs;
using QSP;

[SimpleJob(RuntimeMoniker.Net80)]
[SimpleJob(RuntimeMoniker.Net90)]
[SimpleJob(RuntimeMoniker.Net10_0)]
[MemoryDiagnoser]
[MarkdownExporterAttribute.GitHub]
public class QuadraticSieveFactorizationBenchmarks
{
    private const ulong FixedN = 7_944_981_602_881_637UL; // 84636077 × 93872281
    private static readonly BigInteger FixedNBig = new(FixedN);

    private readonly BigIntegerFactorizer _big = new();
    private readonly UInt64Factorizer _u64 = new();

    [Benchmark(Baseline = true)]
    public (ulong, ulong) Factor_UInt64() => _u64.Factor(FixedN);

    [Benchmark]
    public (BigInteger, BigInteger) Factor_BigInteger() => _big.Factor(FixedNBig);
}
