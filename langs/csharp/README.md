# QSP — Quadratic Sieve Factorization

QSP implements the [Quadratic Sieve](https://en.wikipedia.org/wiki/Quadratic_sieve) algorithm in C# — a classical method for factoring large semiprimes (numbers that are the product of exactly two primes). It provides two implementations side by side:

- **`UInt64Factorizer`** — optimized for 64-bit integers (spec v2: 128-bit Miller–Rabin guards + ulong log-sieve), ~20 ms on a 16-digit semiprime (one-shot CLI, includes JIT)
- **`BigIntegerFactorizer`** — handles arbitrarily large numbers (same v2 algorithm over `BigInteger`), ~40 ms on a 21-digit semiprime

The primary purpose of this project is **benchmarking those two implementations across .NET 8, 9, and 10** to measure runtime improvements to the BCL's numerics stack.

---

## Prerequisites

- [.NET SDK 10](https://dotnet.microsoft.com/download/dotnet/10.0) (required)
- .NET 8 and .NET 9 runtimes (required for cross-runtime benchmark comparison)
- SQL Server (optional — only needed for the console sample)

Install the runtimes via winget if you don't have them:

```
winget install Microsoft.DotNet.Runtime.8
winget install Microsoft.DotNet.Runtime.9
```

---

## Build

```
./build.sh          # framework-dependent net8.0 .. net11.0 -> QSP.Cli/bin/Release/<tfm>/
./build.sh all      # + ReadyToRun (netN-r2r) and NativeAOT (netN-aot) variants -> bin/variants/<variant>/
```

`build.sh` builds `QSP.Cli/QSP.Cli.csproj` once per target framework (`-f netN.0`) instead of `dotnet build QSP.sln -c Release`,
because a solution build could leave `QSP.Cli.deps.json` without its `QSP.Core` entry (the CLI then fails at startup with
`FileNotFoundException: Could not load file or assembly 'QSP.Core'`). Each output is checked for `QSP.Core` in its deps file.
`dotnet build QSP.sln -c Release` still builds the whole solution (tests, benchmarks, samples).

| Variant | Output | Mode |
|---|---|---|
| `net8` .. `net11` (`csharp-netN`) | `QSP.Cli/bin/Release/netN.0/QSP.Cli.dll` | framework-dependent, CoreCLR JIT (tiered compilation + dynamic PGO) |
| `net8-r2r` .. `net11-r2r` (`csharp-netN-r2r`) | `bin/variants/netN-r2r/QSP.Cli` | ReadyToRun: precompiled native code, framework-dependent, linux-x64 |
| `net8-aot` .. `net11-aot` (`csharp-netN-aot`) | `bin/variants/netN-aot/QSP.Cli` | NativeAOT: self-contained native executable, linux-x64 |

All variants compile the same `QSP.Cli/Program.cs` and `src/QSP.Core` sources. Variants whose SDK, runtime or NativeAOT
prerequisites (clang/gcc + the zlib link library) are missing are skipped with exit code 0.
`QSP.Cli --version` prints the runtime version, the target framework, and `NativeAOT` for AOT builds.

---

## Benchmarks

This is the main thing to run. It measures both factorizers across all three .NET runtimes and produces a comparison table.

`--framework net10.0` tells the CLI which runtime to use as the **host** process. BenchmarkDotNet then spawns three separate child processes — one each for .NET 8, 9, and 10 — based on the `[SimpleJob]` attributes in the benchmark class.

**Full run** (takes ~10 minutes):

```
dotnet run --project benchmarks/QSP.Benchmarks -c Release --framework net10.0
```

**Check what will run without executing** (fast):

```
dotnet run --project benchmarks/QSP.Benchmarks -c Release --framework net10.0 -- --list flat
```

Expected output from `--list flat`:

```
QuadraticSieveFactorizationBenchmarks.Factor_UInt64: .NET 10.0
QuadraticSieveFactorizationBenchmarks.Factor_BigInteger: .NET 10.0
QuadraticSieveFactorizationBenchmarks.Factor_UInt64: .NET 8.0
QuadraticSieveFactorizationBenchmarks.Factor_BigInteger: .NET 8.0
QuadraticSieveFactorizationBenchmarks.Factor_UInt64: .NET 9.0
QuadraticSieveFactorizationBenchmarks.Factor_BigInteger: .NET 9.0
```

Results are saved to `BenchmarkDotNet.Artifacts/` in the solution root, including a GitHub-flavored Markdown table. The fixture is `N = 7,944,981,602,881,637` (= 84,636,077 × 93,872,281).

**Sample results** (AMD Ryzen 9 PRO 7940HS):

| Method | Runtime | Mean | Ratio |
|---|---|---|---|
| `Factor_UInt64` | .NET 10.0 | 651 ms | 1.00 |
| `Factor_BigInteger` | .NET 10.0 | 2,646 ms | 4.06 |
| `Factor_UInt64` | .NET 8.0 | 599 ms | 1.00 |
| `Factor_BigInteger` | .NET 8.0 | 3,115 ms | 5.20 |
| `Factor_UInt64` | .NET 9.0 | 673 ms | 1.00 |
| `Factor_BigInteger` | .NET 9.0 | 3,173 ms | 4.72 |

> If .NET 8 or 9 runtimes are not installed, those rows will show `NA`. Install them with `winget install Microsoft.DotNet.Runtime.8` / `Microsoft.DotNet.Runtime.9`.

---

## Tests

```
dotnet test tests/QSP.Tests
```

Runs 20 tests across .NET 8, 9, and 10 (60 total executions). Covers both factorizers, `BigIntegerMath.Sqrt`, `GodelRelation<T>`, and `Extensions.EnumerateTo`.

---

## Console Sample

The console sample pulls 8-digit primes from a SQL Server database, constructs semiprimes from them, and runs both factorizers, printing each result with elapsed time.

**Requires:** SQL Server at `CIT-CM-56776\SQL2017` with the `GIL_Primes` database and `udf_Primes` function. The connection string is in `samples/QSP.ConsoleSample/appsettings.json`.

```
dotnet run --project samples/QSP.ConsoleSample
```

Expected output:

```
ulong Factorizer
------------------------------------------------------------
N=9462738652237289: 97288033 × 97268633  [623 ms]
N=9472139641236311: 97318733 × 97303633  [641 ms]
...

BigInteger Factorizer
------------------------------------------------------------
N=9462738652237289: 97288033 × 97268633  [2701 ms]
...
```

---

## Using QSP.Core as a Library

`QSP.Core` has no NuGet dependencies and targets net8.0, net9.0, and net10.0. Reference it directly from another project:

```xml
<ProjectReference Include="path/to/QSP.Core.csproj" />
```

```csharp
using QSP;

// Factor a 64-bit semiprime
var factorizer = new UInt64Factorizer();
var (p, q) = factorizer.Factor(7_944_981_602_881_637UL);
// p = 84636077, q = 93872281

// Factor a large semiprime using BigInteger
var bigFactorizer = new BigIntegerFactorizer();
var (p2, q2) = bigFactorizer.Factor(new BigInteger(7_944_981_602_881_637UL));
```

By default, both factorizers build their prime factor base using `SieveOfEratosthenesPrimeSource` with an upper bound of 10,000,000 (covers primes up to 7 digits). For 8-digit semiprimes, pass a larger bound:

```csharp
var primes = new SieveOfEratosthenesPrimeSource(upperBound: 100_000_000);
var factorizer = new UInt64Factorizer(primes);
```

**Constraints:**
- N must be a semiprime (product of exactly two primes). Passing a prime or a composite with more factors will not terminate correctly.
- `UInt64Factorizer` handles N up to `ulong.MaxValue` (~1.8 × 10¹⁹). Use `BigIntegerFactorizer` for larger values.
- Runtime scales with the size of N — 16-digit semiprimes take ~650 ms; expect significantly longer for larger inputs.

---

## Project Structure

```
QSP/
  src/
    QSP.Core/                   — Algorithm library (IFactorizer<T>, both factorizers, prime sources)
    QSP.PrimeSources.SqlServer/ — EF Core + SQL Server prime source
  tests/
    QSP.Tests/                  — xUnit v3 tests; net8.0;net9.0;net10.0
  benchmarks/
    QSP.Benchmarks/             — BenchmarkDotNet 0.15; cross-runtime comparison
  samples/
    QSP.ConsoleSample/          — End-to-end demo using SQL Server primes
```
