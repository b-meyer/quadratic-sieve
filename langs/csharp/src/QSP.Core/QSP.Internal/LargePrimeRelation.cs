using System.Numerics;

namespace QSP.Internal;

/// <summary>
/// A 1LP relation: K^2 ≡ R (mod N) with R = Cofactor^2 * prod(FB[i] ^ Exponents[i]) for a combined relation, or a
/// partial relation (K = x, R = Q(x) = Cofactor * prod(FB[i] ^ Exponents[i])) while it waits as a hub.
/// Stage 6 multiplies <see cref="Cofactor"/> into Y (no modular inverse needed).
/// </summary>
internal sealed record LargePrimeRelation(BigInteger K, BigInteger R, int[] Exponents, long Cofactor);
