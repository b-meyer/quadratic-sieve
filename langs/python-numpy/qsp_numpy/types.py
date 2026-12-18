"""Result and relation types."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class GodelRelation:
    """A smooth relation: k^2 ≡ r (mod N) with r = prod(FB[i] ** exponents[i]).

    The exponent vector is the Gödel encoding of r over the factor base.
    (C# reference: `GodelRelation<T>(K, R, Factors)`.)
    """

    k: int
    r: int
    exponents: tuple[int, ...]
    cofactor: int = 1
    """Large-prime multiplier c of a combined 1LP relation (1 for a full relation).

    For a combined relation k^2 ≡ r (mod N) with r = c^2 * prod(FB[i] ** exponents[i]); the square root
    side therefore carries one factor c (stage 6 multiplies it into Y).
    """

    def parity_mask(self) -> int:
        """Exponent vector mod 2 as an integer bitset (bit i = exponent of FB[i] is odd)."""
        mask = 0
        for i, e in enumerate(self.exponents):
            if e & 1:
                mask |= 1 << i
        return mask


@dataclass(frozen=True, slots=True)
class Factorization:
    """Result of factoring `n`: `p * q == n`.

    `p == 1` (and `q == n`) means "no non-trivial factor" — n is prime.
    """

    n: int
    p: int
    q: int

    @property
    def is_trivial(self) -> bool:
        return self.p == 1 or self.q == 1

    @property
    def factors(self) -> tuple[int, int]:
        return (self.p, self.q)
