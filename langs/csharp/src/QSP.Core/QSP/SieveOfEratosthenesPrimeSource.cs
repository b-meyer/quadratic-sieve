namespace QSP;

/// <summary>
/// Prime source backed by a Sieve of Eratosthenes up to a configurable upper bound.
/// Use an upper bound of at least 100,000,000 to cover 8-digit primes.
/// </summary>
public sealed class SieveOfEratosthenesPrimeSource : IPrimeSource
{
    private readonly int _upperBound;

    /// <summary>Initialises the sieve with the given upper bound (default 10,000,000).</summary>
    public SieveOfEratosthenesPrimeSource(int upperBound = 10_000_000) =>
        _upperBound = upperBound;

    /// <inheritdoc/>
    public IEnumerable<ulong> GetPrimes(int digitCount)
    {
        var composite = new bool[_upperBound + 1];
        for (int i = 2; (long)i * i <= _upperBound; i++)
        {
            if (!composite[i])
            {
                for (int j = i * i; j <= _upperBound; j += i)
                    composite[j] = true;
            }
        }

        long lower = (long)Math.Pow(10, digitCount - 1);
        long upper = Math.Min((long)Math.Pow(10, digitCount) - 1L, _upperBound);
        for (long p = lower; p <= upper; p++)
        {
            if (!composite[p])
                yield return (ulong)p;
        }
    }
}
