"""Spec v3 SIQS + 1LP sieving engine (core/spec/algorithm.md, spec_version 3).

Self-Initializing Quadratic Sieve (Contini 1999) with One Large Prime variation:

* Legendre-filtered factor base with row 0 = -1 (sign) and one Tonelli-Shanks root per prime,
* centered polynomials Q_poly(x) = A*x^2 + 2*B*x + C over [-M, M], where C = (B^2 - N) / A and
  (A*x + B)^2 ≡ A * Q_poly(x) (mod N),
* deterministic A-tuple selection (s distinct odd FB primes near sqrt(2*N) / M) and Contini
  Gray-code B updates with O(1) per-prime root updates across 2^(s-1) polynomials per A,
* uint8 bytearray log-sieve accumulators (LOG_SCALE = 2, stepping down to 1 for log2(q_ref) >= 115)
  with small-prime skipping (p <= 29 for B >= 500) + 1LP hub/star pairing (LP_MULTIPLIER = 30),
* bit-packed online GF(2) elimination and basis-then-XOR dependency testing,
* adaptive fallback: when the candidate budget runs out, B is doubled.
"""

from __future__ import annotations

import bisect
import math
from itertools import combinations
from time import perf_counter_ns
from typing import Iterator

from .errors import FactorizationFailedError
from .gf2 import IncrementalBasis
from .intmath import isqrt, primes_upto, sqrt_mod_prime
from .profile import Profile
from .types import GodelRelation

MIN_BOUND = 30
BOUND_FACTOR = 1.0
MAX_BOUND_DOUBLINGS = 10
EXTRA_SLACK_BITS = 4.0
SLACK_FACTOR = 1.1
SIEVE_BUDGET_SHIFT = 16
LOG_SCALE = 2  # uint8 log-sieve accumulators: round(log2(p) * scale), half-bit resolution
LOG_SCALE_FALLBACK_BITS = 115  # step down to scale=1 when log2(q_ref) >= 115 (~62d+) so uint8 never overflows 255
SIEVE_SKIP_MAX = 29  # skip tiny primes p <= 29 in the inner sieve loop (still trial-divided on hits)
SIEVE_SKIP_MIN_BOUND = 500  # only skip small primes once B >= 500 (~19d+) so small N keeps full yield

# One Large Prime variation (1LP, docs/upgrades.md phase 1). All integer math, reproducible bit-exactly in C#.
LP_MULTIPLIER = 30
LP_SLACK_FACTOR = 0  # percent of bit_length(LP_bound // B) bits added to the sieve slack

# SIQS polynomial parameters (all deterministic integer rules, bit-exact across languages).
A_MIN_PRIME = 31
A_IDEAL_PRIME = 2000
A_MAX_FACTORS = 12

MAX_COMBINATION_WEIGHT = 3
MAX_COMBINATIONS_PER_DEPENDENCY = 256


def prime_bound(n: int) -> int:
    """Spec v3 stage 1: B = max(30, ceil(BOUND_FACTOR * exp(0.5 * sqrt(ln N * ln ln N))))."""
    ln_n = math.log(n)
    return max(MIN_BOUND, math.ceil(BOUND_FACTOR * math.exp(0.5 * math.sqrt(ln_n * math.log(ln_n)))))


def sieve_half_width(n: int) -> int:
    """Deterministic SIQS sieve half-width M based on N.bit_length() (interval [-M, M], length 2*M + 1)."""
    bits = n.bit_length()
    if bits <= 40:
        return 2048
    if bits <= 64:
        return 4096
    if bits <= 96:
        return 8192
    if bits <= 120:
        return 16384
    if bits <= 145:
        return 32768
    return 65536


def _int_nth_root(value: int, n: int) -> int:
    """Exact floor(value ** (1 / n)) using pure integer binary search."""
    if value <= 1 or n <= 1:
        return value
    lo, hi = 1, 1 << ((value.bit_length() + n - 1) // n)
    while lo < hi:
        mid = (lo + hi + 1) // 2
        if mid**n <= value:
            lo = mid
        else:
            hi = mid - 1
    return lo


def choose_s(primes: list[int], a_target: int) -> tuple[int, int, int]:
    """Choose (s, lo_idx, hi_idx) for A = prod of s distinct odd primes in primes[lo_idx..hi_idx].

    Returns s = 0 when A_target is too small for multi-prime SIQS (small-N fallback to A = 1).
    """
    hi_idx = len(primes) - 1
    if hi_idx < 2 or a_target < primes[1] * primes[2]:
        return 0, 1, hi_idx
    lo_idx = bisect.bisect_left(primes, A_MIN_PRIME, 1)
    if hi_idx - lo_idx + 1 < 2:
        lo_idx = 1
    max_s = min(A_MAX_FACTORS, hi_idx - lo_idx + 1)
    q_cap = min(max(A_IDEAL_PRIME, primes[lo_idx]), primes[hi_idx])
    s = 2
    while s < max_s and q_cap**s < a_target:
        s += 1
    while s > 2 and primes[lo_idx] ** s > a_target:
        s -= 1
    return s, lo_idx, hi_idx


def _nearest_index(primes: list[int], target: int, lo_idx: int, hi_idx: int) -> int:
    """Index in [lo_idx, hi_idx] whose prime is closest to target (ties break toward lower index)."""
    pos = bisect.bisect_left(primes, target, lo_idx, hi_idx + 1)
    if pos <= lo_idx:
        return lo_idx
    if pos > hi_idx:
        return hi_idx
    if target - primes[pos - 1] <= primes[pos] - target:
        return pos - 1
    return pos


def iter_a_tuples(primes: list[int], a_target: int, s: int, lo_idx: int, hi_idx: int) -> Iterator[tuple[int, ...]]:
    """Deterministic generator of distinct sorted s-tuples of indices into primes with prod ≈ a_target."""
    q_ideal = _int_nth_root(a_target, s)
    mid = _nearest_index(primes, q_ideal, lo_idx, hi_idx)

    # Expanding pool around mid: [mid, mid+1, mid-1, mid+2, mid-2, ...]
    pool: list[int] = [mid]
    step = 1
    while mid + step <= hi_idx or mid - step >= lo_idx:
        if mid + step <= hi_idx:
            pool.append(mid + step)
        if mid - step >= lo_idx:
            pool.append(mid - step)
        step += 1

    seen: set[tuple[int, ...]] = set()
    prefix_len = s - 1
    for max_pos in range(prefix_len - 1, len(pool)):
        anchor = pool[max_pos]
        for head in combinations(pool[:max_pos], prefix_len - 1):
            prefix = head + (anchor,)
            prod_prefix = 1
            for idx in prefix:
                prod_prefix *= primes[idx]
            q_last = max(1, a_target // prod_prefix)
            near = _nearest_index(primes, q_last, lo_idx, hi_idx)
            # Walk outward from near until an index not in prefix is found
            last_idx = -1
            if near not in prefix:
                last_idx = near
            else:
                d = 1
                while near + d <= hi_idx or near - d >= lo_idx:
                    if near + d <= hi_idx and (near + d) not in prefix:
                        last_idx = near + d
                        break
                    if near - d >= lo_idx and (near - d) not in prefix:
                        last_idx = near - d
                        break
                    d += 1
            if last_idx < 0:
                continue
            cand = tuple(sorted(prefix + (last_idx,)))
            if cand not in seen:
                seen.add(cand)
                yield cand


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


def log_scale_for(log2_q_ref: int) -> int:
    """Effective uint8 log scale: LOG_SCALE (2) for log2(q_ref) < 115, else 1 to prevent uint8 overflow."""
    return LOG_SCALE if log2_q_ref < LOG_SCALE_FALLBACK_BITS else 1


def scaled_logs(primes: list[int], scale: int = LOG_SCALE) -> list[int]:
    """Stage 3 log table: round(log2(p) * scale) per factor-base prime (uint8-safe, identical in every language)."""
    return [round(math.log2(p) * scale) for p in primes]


def sieve_start_index(primes: list[int], bound: int, s: int) -> int:
    """First factor-base index sieved in the inner loop (skips p <= SIEVE_SKIP_MAX when s > 0 and B >= SIEVE_SKIP_MIN_BOUND)."""
    if s == 0 or bound < SIEVE_SKIP_MIN_BOUND:
        return 0
    return bisect.bisect_right(primes, SIEVE_SKIP_MAX)


def lp_bound(bound: int) -> int:
    """1LP cofactor limit min(B^2, LP_MULTIPLIER * B); 0 when 1LP is disabled (LP_MULTIPLIER <= 0)."""
    if LP_MULTIPLIER <= 0:
        return 0
    return min(bound * bound, LP_MULTIPLIER * bound)


def lp_slack_units(bound: int, scale: int = LOG_SCALE) -> int:
    """Extra log-sieve slack for single-large-prime candidates, in 1/scale-bit units (0 when 1LP is off)."""
    limit = lp_bound(bound)
    if limit == 0:
        return 0
    return LP_SLACK_FACTOR * (limit // bound).bit_length() * scale // 100


def _sieve_poly(
    length: int,
    primes: list[int],
    logs: list[int],
    soln1: list[int],
    soln2: list[int],
    threshold: int,
    start_k: int = 0,
) -> list[int]:
    """Log-sieve one SIQS polynomial into a uint8 bytearray over [0, length), skipping primes[:start_k] and p | A."""
    acc = bytearray(length)
    num_primes = len(primes)
    for k in range(start_k, num_primes):
        r1 = soln1[k]
        if r1 < 0:
            continue
        p = primes[k]
        lp = logs[k]
        if p == 2:
            for pos in range(r1, length, 2):
                acc[pos] += lp
            continue
        for pos in range(r1, length, p):
            acc[pos] += lp
        r2 = soln2[k]
        for pos in range(r2, length, p):
            acc[pos] += lp
    return [i for i, v in enumerate(acc) if v >= threshold]


def _factor_over_base(q: int, primes: list[int], primorial: int) -> tuple[int, ...] | None:
    """Exponent vector of positive q over primes, or None if q is not smooth."""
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
    """Stage 3c with 1LP: (exponents over primes, cofactor c) for positive q, or None."""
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
    """Hub/star pairing of a partial relation (K, R, e, c)."""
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
    """Stage 6 for a dependency bitset: (X, Y) with X^2 = Y^2 (mod N).

    Index 0 of exponents is the sign -1 (total is guaranteed even by GF(2), so (-1)^total = +1);
    index k + 1 corresponds to primes[k].
    """
    x = 1
    y = 1
    totals = [0] * (len(primes) + 1)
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
    for k, p in enumerate(primes):
        t = totals[k + 1]
        if t:
            y = y * pow(p, t >> 1, n) % n
    return x, y


def _split(n: int, x: int, y: int) -> int | None:
    """Stage 7."""
    for d in (math.gcd(abs(x - y), n), math.gcd(x + y, n)):
        if d != 1 and d != n:
            return d
    return None


def _init_a_polynomial(
    n: int,
    m: int,
    primes: list[int],
    roots: list[int],
    a_indices: tuple[int, ...],
) -> tuple[int, int, list[int], list[int], list[int], list[list[int]]]:
    """Contini SIQS initialization for one A = prod(primes[idx] for idx in a_indices).

    Returns (A, B_initial, B_l_list, soln1, soln2, b_ainv) where:
      B_initial = sum(B_l),
      soln1[k], soln2[k] are sieve indices in [0, 2*M] (or -1 if primes[k] | A),
      b_ainv[l][k] = (2 * B_l * A^{-1}) mod primes[k] for l = 0..s-1.
    """
    s = len(a_indices)
    a = 1
    for idx in a_indices:
        a *= primes[idx]
    b_list: list[int] = []
    for idx in a_indices:
        q = primes[idx]
        t_q = roots[idx]
        a_l = a // q
        gamma = (t_q * pow(a_l % q, -1, q)) % q
        if gamma > q // 2:
            gamma = q - gamma
        b_list.append(a_l * gamma)
    b = sum(b_list)

    a_set = set(a_indices)
    num_primes = len(primes)
    soln1 = [-1] * num_primes
    soln2 = [-1] * num_primes
    b_ainv = [[0] * num_primes for _ in range(s)]

    for k, p in enumerate(primes):
        if k in a_set:
            continue
        if p == 2:
            soln1[k] = (1 - b + m) & 1
            soln2[k] = soln1[k]
            continue
        a_inv = pow(a % p, -1, p)
        t_p = roots[k]
        b_mod = b % p
        soln1[k] = (a_inv * (t_p - b_mod) + m) % p
        soln2[k] = (a_inv * (-t_p - b_mod) + m) % p
        for l in range(1, s):
            b_ainv[l][k] = (2 * (b_list[l] % p) * a_inv) % p

    return a, b, b_list, soln1, soln2, b_ainv


def _process_poly_hits(
    n: int,
    a: int,
    b: int,
    c: int,
    m: int,
    a_indices: tuple[int, ...],
    hits: list[int],
    primes: list[int],
    primorial: int,
    limit: int,
    hubs: dict[int, GodelRelation],
    seen_lhs: set[int],
    relations: list[GodelRelation],
    basis: IncrementalBasis,
    dependencies: list[int],
    prof: Profile,
) -> int | None:
    """Trial-factor sieve hits for one polynomial, update 1LP hubs and GF(2), return divisor or None."""
    for i in hits:
        t0 = perf_counter_ns()
        x = i - m
        q_val = (a * x + 2 * b) * x + c
        if q_val == 0:
            prof.add("sieve", t0)
            continue
        sign_bit = 1 if q_val < 0 else 0
        q_abs = -q_val if sign_bit else q_val
        found = _factor_with_cofactor(q_abs, primes, primorial, limit)
        if found is None:
            prof.add("sieve", t0)
            continue
        prime_exps, cof = found
        # Build full exponent vector: [sign_bit, *prime_exps] + A's prime factors
        full_exps = [sign_bit, *prime_exps]
        for idx in a_indices:
            full_exps[idx + 1] += 1
        exps_tuple = tuple(full_exps)
        lhs = (a * x + b) % n
        canon = lhs if lhs <= n - lhs else n - lhs
        if canon in seen_lhs:
            prof.add("sieve", t0)
            continue
        seen_lhs.add(canon)
        if cof == 1:
            rel = GodelRelation(lhs, a * q_val, exps_tuple)
        else:
            prof.partial_relations += 1
            paired = _pair_partial(n, hubs, lhs, a * q_val, exps_tuple, cof)
            if paired is None:
                prof.add("sieve", t0)
                continue
            rel = paired
            exps_tuple = rel.exponents
            prof.combined_relations += 1
        relations.append(rel)
        parity = _parity(exps_tuple)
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
    return None


def _attempt(n: int, bound: int, prof: Profile) -> int | None:
    prof.begin_attempt(bound)
    m = sieve_half_width(n)
    length = 2 * m + 1
    q_ref = max(1, isqrt(n >> 1) * m)
    log2_q_ref = q_ref.bit_length() - 1
    scale = log_scale_for(log2_q_ref)

    t0 = perf_counter_ns()
    try:
        primes, roots = build_factor_base(n, bound)  # may raise FactorFound
        if not primes:
            return None
        logs = scaled_logs(primes, scale)
        primorial = math.prod(primes)
    finally:
        prof.add("factor_base", t0)
    fb_size = len(primes) + 1  # index 0 = -1, indices 1..len(primes) = primes
    prof.fb_size = fb_size

    slack = EXTRA_SLACK_BITS + SLACK_FACTOR * math.log2(bound)
    extra_units = lp_slack_units(bound, scale)
    threshold = math.ceil((log2_q_ref - slack) * scale) - extra_units

    budget = (1 << SIEVE_BUDGET_SHIFT) * (fb_size + 16)
    limit = lp_bound(bound)
    basis = IncrementalBasis()
    relations: list[GodelRelation] = []
    dependencies: list[int] = []
    hubs: dict[int, GodelRelation] = {}
    seen_lhs: set[int] = set()

    a_target = isqrt(2 * n) // m
    s, lo_idx, hi_idx = choose_s(primes, a_target)

    if s == 0:
        # Small-N fallback: single centered polynomial A = 1, B = isqrt(N), C = B^2 - N
        b = isqrt(n)
        c = b * b - n
        soln1 = [(roots[k] - b + m) % p if p > 2 else ((1 - b + m) & 1) for k, p in enumerate(primes)]
        soln2 = [(-roots[k] - b + m) % p if p > 2 else soln1[k] for k, p in enumerate(primes)]
        t0 = perf_counter_ns()
        hits = _sieve_poly(length, primes, logs, soln1, soln2, threshold)
        prof.polys += 1
        prof.add("sieve", t0)
        return _process_poly_hits(
            n, 1, b, c, m, (), hits, primes, primorial, limit, hubs, seen_lhs, relations, basis, dependencies, prof
        )

    start_k = sieve_start_index(primes, bound, s)
    upd_start = max(1, start_k)
    candidates_sieved = 0
    num_b = 1 << (s - 1)
    num_primes = len(primes)

    for a_indices in iter_a_tuples(primes, a_target, s, lo_idx, hi_idx):
        if candidates_sieved >= budget:
            break
        t0 = perf_counter_ns()
        a, b, b_list, soln1, soln2, b_ainv = _init_a_polynomial(n, m, primes, roots, a_indices)
        prof.add("sieve", t0)

        for poly_idx in range(num_b):
            if candidates_sieved >= budget:
                break
            if poly_idx > 0:
                t0 = perf_counter_ns()
                # Contini Gray-code B update: nu = ctz(poly_idx) + 1 (1..s-1)
                nu = (poly_idx & -poly_idx).bit_length()
                delta_row = b_ainv[nu]
                if ((poly_idx >> nu) & 1) == 0:
                    b -= 2 * b_list[nu]
                    for k in range(upd_start, num_primes):
                        r1 = soln1[k]
                        if r1 < 0:
                            continue
                        p = primes[k]
                        d = delta_row[k]
                        r1 += d
                        if r1 >= p:
                            r1 -= p
                        soln1[k] = r1
                        r2 = soln2[k] + d
                        if r2 >= p:
                            r2 -= p
                        soln2[k] = r2
                else:
                    b += 2 * b_list[nu]
                    for k in range(upd_start, num_primes):
                        r1 = soln1[k]
                        if r1 < 0:
                            continue
                        p = primes[k]
                        d = delta_row[k]
                        r1 -= d
                        if r1 < 0:
                            r1 += p
                        soln1[k] = r1
                        r2 = soln2[k] - d
                        if r2 < 0:
                            r2 += p
                        soln2[k] = r2
                prof.add("sieve", t0)

            c = (b * b - n) // a
            t0 = perf_counter_ns()
            hits = _sieve_poly(length, primes, logs, soln1, soln2, threshold, start_k)
            prof.polys += 1
            candidates_sieved += length
            prof.add("sieve", t0)

            d = _process_poly_hits(
                n, a, b, c, m, a_indices, hits, primes, primorial, limit, hubs, seen_lhs, relations, basis, dependencies, prof
            )
            if d is not None:
                return d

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
