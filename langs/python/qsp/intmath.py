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


# --- Spec v2 helpers ---------------------------------------------------------
def primes_upto(limit: int) -> list[int]:
    """All primes <= limit (Sieve of Eratosthenes on a bytearray)."""
    if limit < 2:
        return []
    flags = bytearray(b"\x01") * (limit + 1)
    flags[0] = flags[1] = 0
    for i in range(2, math.isqrt(limit) + 1):
        if flags[i]:
            flags[i * i :: i] = bytes(len(range(i * i, limit + 1, i)))
    return [i for i, f in enumerate(flags) if f]


# Spec v2 guard 3: trial division by every prime below this bound.
TRIAL_DIVISION_BOUND = 100
SMALL_PRIMES = tuple(primes_upto(TRIAL_DIVISION_BOUND - 1))


def smallest_small_factor(n: int) -> int | None:
    """Smallest prime p < TRIAL_DIVISION_BOUND dividing n with p < n, else None."""
    for p in SMALL_PRIMES:
        if p >= n:
            return None
        if n % p == 0:
            return p
    return None


def sqrt_mod_prime(a: int, p: int) -> int | None:
    """Tonelli-Shanks: r with r*r = a (mod p) for an odd prime p, or None if a is a non-residue."""
    a %= p
    if a == 0:
        return 0
    if pow(a, (p - 1) // 2, p) != 1:
        return None
    if p % 4 == 3:
        return pow(a, (p + 1) // 4, p)
    q, s = p - 1, 0
    while q % 2 == 0:
        q //= 2
        s += 1
    z = 2
    while pow(z, (p - 1) // 2, p) != p - 1:  # least quadratic non-residue
        z += 1
    m, c, t, r = s, pow(z, q, p), pow(a, q, p), pow(a, (q + 1) // 2, p)
    while t != 1:
        i, t2 = 0, t
        while t2 != 1:
            t2 = t2 * t2 % p
            i += 1
        b = pow(c, 1 << (m - i - 1), p)
        m, c = i, b * b % p
        t, r = t * c % p, r * b % p
    return r
