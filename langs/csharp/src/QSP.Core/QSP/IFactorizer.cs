namespace QSP;

/// <summary>Factors a semiprime N into its two prime components.</summary>
public interface IFactorizer<T> where T : struct
{
    /// <summary>Returns (p, q) such that p * q == N.</summary>
    (T p, T q) Factor(T N);
}
