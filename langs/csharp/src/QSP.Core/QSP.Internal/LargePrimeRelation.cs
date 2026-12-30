using System.Numerics;

namespace QSP.Internal;

/// <summary>Spec v4 sparse factor-base exponent entry: (fb_index, exp) with exp &gt; 0.</summary>
internal readonly record struct ExpPair(int Index, int Exp);

/// <summary>
/// A Spec v4 sparse 1LP relation: K^2 ≡ Cofactor^2 * prod(FB[p.Index] ^ p.Exp) (mod N) for a combined
/// relation, or a partial relation while it waits as a hub. Exponents are strictly sorted by Index
/// (Index 0 is the sign row -1; Index k + 1 corresponds to primes[k]).
/// Stage 6 multiplies <see cref="Cofactor"/> into Y (no modular inverse needed).
/// </summary>
internal sealed record LargePrimeRelation(BigInteger K, ExpPair[] Exponents, long Cofactor);
