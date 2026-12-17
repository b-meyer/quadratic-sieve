"""Quadratic Sieve factorizer implementing core/spec/algorithm.md (spec_version 2).

`QuadraticSieveFactorizer.factor` runs the v2 pipeline (guards, then `sieve.py`).
The small stage functions further down are the v1 reference stages (Goedel scan,
RREF null-space enumeration); `core/trace.py` replays them to feed the Algorithm
visualizer, and they stay valid building blocks (same math, different search).
Python `int` is arbitrary-precision, so a single factorizer covers the C#
`UInt64Factorizer` and `BigIntegerFactorizer`.
"""

from __future__ import annotations

import math
from collections.abc import Iterator
from time import perf_counter_ns

from . import gf2
from .errors import FactorizationFailedError, InvalidInputError
from .intmath import is_perfect_square, is_probable_prime, isqrt, smallest_small_factor
from .sieve import sieve_factor
from .primes import first_primes
from .profile import Profile
from .types import Factorization, GodelRelation


# --- Stage 1 -----------------------------------------------------------------
def smoothness_bound(n: int) -> int:
    """B = floor( 1.25 * (e^sqrt(ln N * ln ln N)) ^ (sqrt(2)/4) )."""
    ln_n = math.log(n)
    exponent = math.sqrt(ln_n * math.log(ln_n))
    try:
        b = math.pow(math.pow(math.e, exponent), math.sqrt(2) / 4) * 1.25
    except OverflowError:  # astronomically large N: same value, computed in log space
        b = math.exp(exponent * math.sqrt(2) / 4) * 1.25
    return int(b)


# --- Stage 2 -----------------------------------------------------------------
def build_factor_base(bound: int) -> list[int]:
    """The first `bound` primes."""
    return first_primes(bound)


# --- Stage 3 -----------------------------------------------------------------
def find_relations(n: int, factor_base: list[int], needed: int) -> list[GodelRelation]:
    """Collect `needed` smooth relations k^2 ≡ r (mod N), scanning k = isqrt(N), +1, ...

    Raises FactorizationFailedError if k reaches N first.
    """
    relations: list[GodelRelation] = []
    primorial = math.prod(factor_base)
    k = isqrt(n)
    while k < n and len(relations) < needed:
        r = k * k % n
        # r == 0 can never be smooth (the C# reference loops forever here).
        if r != 0 and _is_smooth(r, primorial):
            relations.append(_godel_encode(k, r, factor_base))
        k += 1
    if len(relations) < needed:
        raise FactorizationFailedError(
            f"only {len(relations)} of {needed} smooth relations found for N={n}"
        )
    return relations


def _is_smooth(r: int, primorial: int) -> bool:
    """True when r factors completely over the factor base.

    Equivalent to trial division by every factor-base prime, but done with a few
    C-level gcds against the product of the factor base (fast reject in Python).
    """
    g = math.gcd(r, primorial)
    while g > 1:
        r //= g
        g = math.gcd(r, g)
    return r == 1


def _godel_encode(k: int, r: int, factor_base: list[int]) -> GodelRelation:
    """Exponent vector of a (known smooth) r over the factor base."""
    exponents = [0] * len(factor_base)
    remaining = r
    for i, prime in enumerate(factor_base):
        while remaining % prime == 0:
            exponents[i] += 1
            remaining //= prime
        if remaining == 1:
            break
    return GodelRelation(k, r, tuple(exponents))


# --- Stages 6-7 --------------------------------------------------------------
def congruence_of_squares(
    n: int, factor_base: list[int], relations: list[GodelRelation], dependency: int
) -> tuple[int, int]:
    """Stage 6: for a dependency (bitset over relations) return (X, Y) with X^2 ≡ Y^2 (mod N)."""
    x = 1
    totals = [0] * len(factor_base)
    for j, rel in enumerate(relations):
        if dependency >> j & 1:
            x = x * rel.k % n
            for i, e in enumerate(rel.exponents):
                totals[i] += e
    y = 1
    for prime, total in zip(factor_base, totals):
        assert total % 2 == 0, "dependency must have an even exponent total in every coordinate"
        y = y * pow(prime, total // 2, n) % n
    return x, y


def extract_factor(n: int, x: int, y: int) -> int | None:
    """Stage 7: a non-trivial divisor of N from gcd(|X-Y|, N) or gcd(X+Y, N), else None."""
    for d in (math.gcd(abs(x - y), n), math.gcd(x + y, n)):
        if d != 1 and d != n:
            return d
    return None


def dependencies(relations: list[GodelRelation], rows: int) -> Iterator[int]:
    """Stages 4-5: yield dependencies (bitsets over relations) in reference order."""
    matrix = gf2.transpose_parity([rel.exponents for rel in relations], rows)
    reduced = gf2.rref(matrix, len(relations))
    yield from gf2.null_space_vectors(reduced)


class QuadraticSieveFactorizer:
    """Factor N = p*q (p, q prime) with the Quadratic Sieve."""

    def factor(self, n: int, profile: Profile | None = None) -> Factorization:
        """Return a :class:`Factorization` with p * q == n.

        - n not an int >= 2           -> InvalidInputError
        - n prime                     -> Factorization(n, 1, n)   (is_trivial)
        - otherwise                   -> a non-trivial split
        - composite but not split     -> FactorizationFailedError
        """
        if isinstance(n, bool) or not isinstance(n, int) or n < 2:
            raise InvalidInputError(f"N must be an integer >= 2, got {n!r}")

        prof = profile if profile is not None else Profile()
        t0 = perf_counter_ns()
        guarded = _apply_guards(n)
        prof.add("guards", t0)
        if guarded is not None:
            return guarded

        d = sieve_factor(n, profile=prof)  # stages 1-7 (v2)
        return Factorization(n, d, n // d)


def _apply_guards(n: int) -> Factorization | None:
    """Spec v2 guards (section 2), in order; None when N must go on to the sieve."""
    if is_probable_prime(n):  # includes n == 2
        return Factorization(n, 1, n)
    if n % 2 == 0:
        return Factorization(n, 2, n // 2)
    small = smallest_small_factor(n)
    if small is not None:
        return Factorization(n, small, n // small)
    if is_perfect_square(n):
        root = isqrt(n)
        return Factorization(n, root, root)
    return None


def factor(n: int) -> Factorization:
    """Convenience wrapper: `QuadraticSieveFactorizer().factor(n)`."""
    return QuadraticSieveFactorizer().factor(n)
