"""Spec v2 sieving engine (core/spec/algorithm.md, spec_version 2).

Stages 1-3 and the online dependency search of stages 4-7:

* Legendre-filtered factor base with one Tonelli-Shanks square root per prime,
* log-sieve over blocks [x0, x0 + S): step each prime from its two roots, add log2(p),
  trial-factor only positions whose accumulated scaled integer log clears the threshold,
* bit-packed GF(2) elimination reporting dependencies as soon as they appear,
* basis dependencies are tested first, then XOR combinations (no 1 << nullity),
* adaptive fallback: when the candidate budget runs out the bound B is doubled.

Stage 1 / stage 3 constants follow the v2 tuning pass (core/spec/algorithm.md): the log-sieve
threshold uses slack = 4 + 1.1 * log2(B) and each attempt may examine 2^16 * (|FB| + 16)
candidate positions before the bound is widened.
"""

from __future__ import annotations

import math
from itertools import combinations
from time import perf_counter_ns

from .errors import FactorizationFailedError
from .gf2 import IncrementalBasis
from .intmath import isqrt, primes_upto, sqrt_mod_prime
from .profile import Profile
from .types import GodelRelation

MIN_BOUND = 30
BOUND_FACTOR = 3.0
MAX_BOUND_DOUBLINGS = 10
EXTRA_SLACK_BITS = 4.0
SLACK_FACTOR = 1.1
SIEVE_BUDGET_SHIFT = 16
LOG_SCALE = 16  # log-sieve accumulators are integers: round(log2(p) * LOG_SCALE)

# One Large Prime variation (1LP, docs/upgrades.md phase 1). All integer math, reproducible bit-exactly in C#.
#   LP_bound  = min(B*B, LP_MULTIPLIER * B)      B = the bound of the current attempt (after any doubling)
#   extra_slack_units = LP_SLACK_FACTOR * bit_length(LP_bound // B) * LOG_SCALE // 100   (1/16-bit units)
#   threshold T = ceil((floor(log2 Q(s)) - slack) * LOG_SCALE) - extra_slack_units
# LP_MULTIPLIER = 0 disables 1LP: LP_bound = 0, extra slack = 0, and the sieve is exactly the v2 sieve.
LP_MULTIPLIER = 30
LP_SLACK_FACTOR = 0  # percent of bit_length(LP_bound // B) bits added to the sieve slack
MAX_COMBINATION_WEIGHT = 3
MAX_COMBINATIONS_PER_DEPENDENCY = 256
FIRST_BLOCK = 1 << 10
MAX_BLOCK = 1 << 15


def prime_bound(n: int) -> int:
    """Spec v2 stage 1: B = max(30, ceil(3 * exp(0.5 * sqrt(ln N * ln ln N)))) (largest factor-base prime)."""
    ln_n = math.log(n)
    return max(MIN_BOUND, math.ceil(BOUND_FACTOR * math.exp(0.5 * math.sqrt(ln_n * math.log(ln_n)))))


class FactorFound(Exception):
    """A factor-base prime divides N (free split); carries the divisor."""

    def __init__(self, divisor: int) -> None:
        self.divisor = divisor


def build_factor_base(n: int, bound: int) -> tuple[list[int], list[int]]:
    """Stage 2: primes p <= bound with (N/p) = 1 (and p = 2 for odd N) and one root of x^2 = N (mod p)."""
    primes: list[int] = []
    roots: list[int] = []
    for p in primes_upto(bound):
        if n % p == 0:
            raise FactorFound(p)
        if p == 2:
            primes.append(2)
            roots.append(1)
            continue
        r = sqrt_mod_prime(n, p)
        if r is not None:
            primes.append(p)
            roots.append(r)
    return primes, roots


def scaled_logs(primes: list[int]) -> list[int]:
    """Stage 3 log table: round(log2(p) * LOG_SCALE) per factor-base prime (integers, identical in every language)."""
    return [round(math.log2(p) * LOG_SCALE) for p in primes]


def lp_bound(bound: int) -> int:
    """1LP cofactor limit min(B^2, LP_MULTIPLIER * B); 0 when 1LP is disabled (LP_MULTIPLIER <= 0).

    Every prime <= B that is missing from the factor base is a Legendre non-residue of N (or divides N, which
    build_factor_base already reported), so it cannot divide Q(x) = x^2 - N. A cofactor c left after trial
    division therefore has only prime factors > B; with c <= LP_bound <= B^2 it cannot have two of them, so
    c is prime (and c > B).
    """
    if LP_MULTIPLIER <= 0:
        return 0
    return min(bound * bound, LP_MULTIPLIER * bound)


def lp_slack_units(bound: int) -> int:
    """Extra log-sieve slack for single-large-prime candidates, in 1/LOG_SCALE-bit units (0 when 1LP is off)."""
    limit = lp_bound(bound)
    if limit == 0:
        return 0
    return LP_SLACK_FACTOR * (limit // bound).bit_length() * LOG_SCALE // 100


def _sieve_block(n: int, start: int, size: int, primes, roots, logs, slack: float, extra_units: int = 0) -> list[int]:
    """Stage 3 (log sieve): offsets i in [0, size) whose x = start + i accumulates enough log2(p)."""
    acc = [0] * size
    for p, r, lp in zip(primes, roots, logs):
        i = (r - start) % p
        if p == 2:
            for pos in range(i, size, 2):
                acc[pos] += lp
            continue
        for pos in range(i, size, p):
            acc[pos] += lp
        j = (p - r - start) % p
        for pos in range(j, size, p):
            acc[pos] += lp
    q_start = max(start * start - n, 1)
    threshold = math.ceil(((q_start.bit_length() - 1) - slack) * LOG_SCALE) - extra_units
    return [i for i, v in enumerate(acc) if v >= threshold]


def _factor_over_base(q: int, primes: list[int], primorial: int) -> tuple[int, ...] | None:
    """Exponent vector of q over the factor base, or None if q is not smooth."""
    g = math.gcd(q, primorial)
    rest = q
    while g > 1:
        rest //= g
        g = math.gcd(rest, g)
    if rest != 1:
        return None
    exps = [0] * len(primes)
    rest = q
    for i, p in enumerate(primes):
        while rest % p == 0:
            exps[i] += 1
            rest //= p
        if rest == 1:
            break
    return tuple(exps)


def _factor_with_cofactor(q: int, primes: list[int], primorial: int, limit: int) -> tuple[tuple[int, ...], int] | None:
    """Stage 3c with 1LP: (exponents over the factor base, cofactor c) or None.

    c == 1 is a full relation; 1 < c <= limit (see lp_bound) is a partial relation whose exponent vector covers
    q / c; anything else (not smooth, cofactor too large) is None. limit == 0 reproduces _factor_over_base.
    """
    g = math.gcd(q, primorial)
    rest = q
    while g > 1:
        rest //= g
        g = math.gcd(rest, g)
    if rest != 1 and rest > limit:
        return None
    smooth = q // rest
    exps = [0] * len(primes)
    left = smooth
    for i, p in enumerate(primes):
        while left % p == 0:
            exps[i] += 1
            left //= p
        if left == 1:
            break
    return tuple(exps), rest


def _pair_partial(
    n: int, hubs: dict[int, GodelRelation], x: int, q: int, exps: tuple[int, ...], c: int
) -> GodelRelation | None:
    """Hub/star pairing of a partial relation (x, Q(x), e, c), visited in increasing x.

    The first partial with cofactor c becomes the hub hubs[c] (never replaced) and yields None. Every later
    partial (x2, Q2, e2, c) is merged with that hub (x1, Q1, e1, c) into one full relation:
    X = x1 * x2 mod N, e = e1 + e2, r = Q1 * Q2 = c^2 * prod(FB^e); the cofactor c rides along so that stage 6
    multiplies it into Y (no modular inverse). Hence X^2 = Q1 * Q2 = (c * prod FB^(e/2))^2 (mod N).
    k partials with the same c give k - 1 combined relations.
    """
    hub = hubs.get(c)
    if hub is None:
        hubs[c] = GodelRelation(x, q, exps, c)
        return None
    return GodelRelation(hub.k * x % n, hub.r * q, tuple(a + b for a, b in zip(hub.exponents, exps)), c)


def _parity(exps: tuple[int, ...]) -> int:
    mask = 0
    for i, e in enumerate(exps):
        if e & 1:
            mask |= 1 << i
    return mask


def _square_pair(n: int, primes: list[int], relations: list[GodelRelation], dependency: int) -> tuple[int, int]:
    """Stage 6 for a dependency bitset: (X, Y) with X^2 = Y^2 (mod N)."""
    x = 1
    y = 1
    totals = [0] * len(primes)
    j = 0
    rest = dependency
    while rest:
        if rest & 1:
            rel = relations[j]
            x = x * rel.k % n
            y = y * rel.cofactor % n
            for i, e in enumerate(rel.exponents):
                totals[i] += e
        rest >>= 1
        j += 1
    for p, t in zip(primes, totals):
        y = y * pow(p, t >> 1, n) % n
    return x, y  # y includes the large-prime cofactor of every combined relation


def _split(n: int, x: int, y: int) -> int | None:
    """Stage 7."""
    for d in (math.gcd(abs(x - y), n), math.gcd(x + y, n)):
        if d != 1 and d != n:
            return d
    return None


def _attempt(n: int, bound: int, prof: Profile) -> int | None:
    prof.begin_attempt(bound)
    t0 = perf_counter_ns()
    try:
        primes, roots = build_factor_base(n, bound)  # may raise FactorFound
        if not primes:
            return None
        logs = scaled_logs(primes)
        primorial = math.prod(primes)
    finally:
        prof.add("factor_base", t0)
    prof.fb_size = len(primes)
    slack = EXTRA_SLACK_BITS + SLACK_FACTOR * math.log2(bound)
    budget = (1 << SIEVE_BUDGET_SHIFT) * (len(primes) + 16)
    x0 = isqrt(n) + 1  # n is not a perfect square, so Q(x0) > 0
    basis = IncrementalBasis()
    relations: list[GodelRelation] = []
    dependencies: list[int] = []
    limit = lp_bound(bound)
    extra_units = lp_slack_units(bound)
    hubs: dict[int, GodelRelation] = {}  # cofactor c -> first (hub) partial relation with that c, never replaced
    offset, size = 0, FIRST_BLOCK
    while offset < budget:
        start = x0 + offset
        t0 = perf_counter_ns()
        hits = _sieve_block(n, start, size, primes, roots, logs, slack, extra_units)
        prof.add("sieve", t0)
        for i in hits:
            t0 = perf_counter_ns()
            x = start + i
            q = x * x - n
            found = _factor_with_cofactor(q, primes, primorial, limit)
            if found is None:
                prof.add("sieve", t0)
                continue
            exps, c = found
            if c == 1:
                rel = GodelRelation(x, q, exps)
            else:
                prof.partial_relations += 1
                paired = _pair_partial(n, hubs, x, q, exps, c)
                if paired is None:
                    prof.add("sieve", t0)
                    continue
                rel = paired
                exps = rel.exponents
                prof.combined_relations += 1
            relations.append(rel)
            parity = _parity(exps)
            prof.relations = len(relations)
            prof.add("sieve", t0)
            t0 = perf_counter_ns()
            dep = basis.add(parity)
            prof.add("gf2", t0)
            if dep is None:
                continue
            t0 = perf_counter_ns()
            d = _test_dependency(n, primes, relations, dep, dependencies, prof)
            prof.add("extract", t0)
            if d is not None:
                return d
        offset += size
        size = min(size * 2, MAX_BLOCK)
    return None


def _test_dependency(n, primes, relations, dep, earlier: list[int], prof: Profile | None = None) -> int | None:
    """Test a new basis dependency, then its XOR combinations with earlier ones; remember it."""
    candidates = [dep]
    for weight in range(1, MAX_COMBINATION_WEIGHT):
        taken = 0
        for combo in combinations(range(len(earlier)), weight):
            v = dep
            for idx in combo:
                v ^= earlier[idx]
            candidates.append(v)
            taken += 1
            if taken >= MAX_COMBINATIONS_PER_DEPENDENCY:
                break
    earlier.append(dep)
    for v in candidates:
        if prof is not None:
            prof.deps_tried += 1
        x, y = _square_pair(n, primes, relations, v)
        d = _split(n, x, y)
        if d is not None:
            return d
    return None


def sieve_factor(n: int, bound: int | None = None, profile: Profile | None = None) -> int:
    """Return a non-trivial divisor of an odd, non-square composite n (guards already applied)."""
    prof = profile if profile is not None else Profile()
    b = prime_bound(n) if bound is None else bound
    for _ in range(MAX_BOUND_DOUBLINGS):
        try:
            d = _attempt(n, b, prof)
        except FactorFound as found:
            return found.divisor
        if d is not None:
            return d
        b *= 2  # adaptive fallback: widen the smoothness bound
    raise FactorizationFailedError(f"no dependency produced a non-trivial factor of N={n}")
