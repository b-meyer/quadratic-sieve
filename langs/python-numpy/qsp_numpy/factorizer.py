"""Top-level Spec v3 Quadratic Sieve factorizer (NumPy target)."""

from __future__ import annotations

from time import perf_counter_ns

from .errors import InvalidInputError
from .intmath import is_perfect_square, is_probable_prime, isqrt, smallest_small_factor
from .profile import Profile
from .sieve import sieve_factor
from .types import Factorization


class QuadraticSieveFactorizer:
    """Factor N = p*q with the vectorized NumPy Spec v3 Quadratic Sieve."""

    def factor(self, n: int, profile: Profile | None = None) -> Factorization:
        if isinstance(n, bool) or not isinstance(n, int) or n < 2:
            raise InvalidInputError(f"N must be an integer >= 2, got {n!r}")

        prof = profile if profile is not None else Profile()
        t0 = perf_counter_ns()
        guarded = _apply_guards(n)
        prof.add("guards", t0)
        if guarded is not None:
            return guarded

        d = sieve_factor(n, profile=prof)
        return Factorization(n, d, n // d)


def _apply_guards(n: int) -> Factorization | None:
    """Spec v3 guards, in order; None when N must go on to the sieve."""
    if is_probable_prime(n):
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
    """Convenience wrapper: QuadraticSieveFactorizer().factor(n)."""
    return QuadraticSieveFactorizer().factor(n)
