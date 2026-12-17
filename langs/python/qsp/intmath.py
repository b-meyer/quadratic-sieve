"""Small integer helpers (C# reference: `BigIntegerMath.Sqrt`)."""

from __future__ import annotations

import math


def isqrt(value: int) -> int:
    """Return floor(sqrt(value)); raise `ValueError` for negative input.

    Mirrors `BigIntegerMath.Sqrt`: exact for arbitrary-precision integers.
    """
    return math.isqrt(value)


def is_perfect_square(value: int) -> bool:
    """True when `value` is a perfect square (0 and 1 included)."""
    if value < 0:
        return False
    root = isqrt(value)
    return root * root == value


def enumerate_to(start: int, end: int) -> range:
    """Integers from `start` to `end` inclusive (C# `Extensions.EnumerateTo`)."""
    return range(start, end + 1)


def is_probable_prime(n: int) -> bool:
    """Miller-Rabin primality test.

    Deterministic for n < 3.317e24 (first 13 prime bases); beyond that it is
    probabilistic with 13 fixed bases, which is ample for a pre-check guard.
    """
    if n < 2:
        return False
    small = (2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37, 41)
    for p in small:
        if n % p == 0:
            return n == p
    d, s = n - 1, 0
    while d % 2 == 0:
        d //= 2
        s += 1
    for a in small:
        x = pow(a, d, n)
        if x in (1, n - 1):
            continue
        for _ in range(s - 1):
            x = x * x % n
            if x == n - 1:
                break
        else:
            return False
    return True
