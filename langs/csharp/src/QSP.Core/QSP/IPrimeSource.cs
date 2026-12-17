namespace QSP;

/// <summary>Supplies a sequence of primes for use as a factor base or test input.</summary>
public interface IPrimeSource
{
    /// <summary>Returns primes whose decimal representation has exactly <paramref name="digitCount"/> digits.</summary>
    IEnumerable<ulong> GetPrimes(int digitCount);
}
