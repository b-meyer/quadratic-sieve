namespace QSP;

/// <summary>Prime source backed by a caller-supplied in-memory list.</summary>
public sealed class InMemoryPrimeSource : IPrimeSource
{
    private readonly IReadOnlyList<ulong> _primes;

    /// <summary>Initialises the source with the given list of primes.</summary>
    public InMemoryPrimeSource(IReadOnlyList<ulong> primes) => _primes = primes;

    /// <inheritdoc/>
    public IEnumerable<ulong> GetPrimes(int digitCount) =>
        _primes.Where(p => p.ToString().Length == digitCount);
}
