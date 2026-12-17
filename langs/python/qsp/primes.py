"""Prime-source abstraction (C# reference: `IPrimeSource` and implementations).

A prime source supplies primes with an exact number of decimal digits. In the
C# reference it is used to *generate test inputs* (semiprimes), not by the
factorizers themselves, whose factor base is "the first B primes"
(`first_primes`).
"""

from __future__ import annotations

from collections.abc import Iterable, Iterator, Sequence
from typing import Protocol, runtime_checkable


@runtime_checkable
class PrimeSource(Protocol):
    """Supplies primes whose decimal representation has exactly `digit_count` digits."""

    def get_primes(self, digit_count: int) -> Iterable[int]: ...


class InMemoryPrimeSource:
    """Prime source backed by a caller-supplied list."""

    def __init__(self, primes: Sequence[int]) -> None:
        self._primes = list(primes)

    def get_primes(self, digit_count: int) -> Iterator[int]:
        return (p for p in self._primes if len(str(p)) == digit_count)


class SieveOfEratosthenesPrimeSource:
    """Prime source backed by a Sieve of Eratosthenes up to `upper_bound` (default 10,000,000)."""

    def __init__(self, upper_bound: int = 10_000_000) -> None:
        self._upper_bound = upper_bound

    def get_primes(self, digit_count: int) -> Iterator[int]:
        n = self._upper_bound
        composite = bytearray(n + 1)
        i = 2
        while i * i <= n:
            if not composite[i]:
                composite[i * i :: i] = b"\x01" * len(range(i * i, n + 1, i))
            i += 1
        lower = 10 ** (digit_count - 1)
        upper = min(10**digit_count - 1, n)
        for p in range(max(lower, 2), upper + 1):
            if not composite[p]:
                yield p


def first_primes(count: int) -> list[int]:
    """The first `count` primes (spec stage 2), by trial division against earlier primes."""
    primes: list[int] = []
    candidate = 2
    while len(primes) < count:
        if all(candidate % p for p in primes):
            primes.append(candidate)
        candidate += 1
    return primes
