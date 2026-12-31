"""Spec v5 SIQS + 1LP sieving engine (core/spec/algorithm.md, spec_version 5).

Self-Initializing Quadratic Sieve (Contini 1999) with One Large Prime variation:

* Spec v4 deterministic parameter table keyed by decimal digit count of N (derived from msieve and
  YAFU SIQS parameter tables), replacing v3's asymptotic formula and adaptive 2x B-doubling,
* Spec v4 sparse relation storage: sorted (fb_index, exp) pairs (exp > 0) for both full relations
  and 1LP waiting hubs, cutting relation memory by 2-3 orders of magnitude,
* Legendre-filtered factor base with row 0 = -1 (sign) and one Tonelli-Shanks root per prime,
* centered polynomials Q_poly(x) = A*x^2 + 2*B*x + C over [-M, M], where C = (B^2 - N) / A and
  (A*x + B)^2 ≡ A * Q_poly(x) (mod N),
* deterministic A-tuple selection (s distinct odd FB primes near sqrt(2*N) / M) and Contini
  Gray-code B updates with O(1) per-prime root updates across 2^(s-1) polynomials per A,
* uint8 bytearray log-sieve accumulators (LOG_SCALE = 2, stepping down to 1 for log2(q_ref) >= 115)
  with small-prime skipping (p <= 29 for B >= 500) + 1LP hub/star pairing,
* bit-packed online GF(2) elimination and basis-then-XOR dependency testing,
* deterministic sieve-extension fallback: continue the A-tuple stream rather than discarding work
  and doubling B (B doubling only if the deterministic stream itself is exhausted, e.g. tiny N).
"""

from __future__ import annotations

import bisect
import math
from dataclasses import dataclass
from itertools import combinations
from time import perf_counter_ns
from typing import Iterator

from .errors import FactorizationFailedError
from .gf2 import IncrementalBasis
from .intmath import isqrt, primes_upto, sqrt_mod_prime
from .profile import Profile

MIN_BOUND = 30
BOUND_FACTOR = 1.0
# Spec v5 crossover: below 50d use Spec v3 formula + adaptive 2x doubling; at 50d+ use Spec v4 table.
# Measured on Full sweep: v4 table is 1.4-2.3x slower at 45-48d (smaller FB needs 3-4x more polys)
# while winning decisively at 50d+ (+3 to +8 digits on Max across all 6 families).
TABLE_MIN_DIGITS = 50
MAX_BOUND_DOUBLINGS = 10
MAX_SIEVE_EXTENSIONS = 64
EXTRA_SLACK_BITS = 4.0
SLACK_FACTOR = 1.1
SIEVE_BUDGET_SHIFT = 16
LOG_SCALE = 2  # uint8 log-sieve accumulators: round(log2(p) * scale), half-bit resolution
LOG_SCALE_FALLBACK_BITS = 115  # step down to scale=1 when log2(q_ref) >= 115 (~62d+) so uint8 never overflows 255
SIEVE_SKIP_MAX = 29  # skip tiny primes p <= 29 in the inner sieve loop (still trial-divided on hits)
SIEVE_SKIP_MIN_BOUND = 500  # only skip small primes once B >= 500 (~19d+) so small N keeps full yield

# Default 1LP parameters (overridden per digit count by PARAM_TABLE).
LP_MULTIPLIER = 30
LP_SLACK_FACTOR = 0  # percent of bit_length(LP_bound // B) bits added to the sieve slack
REL_SURPLUS = 32  # target full+combined relations = fb_size + REL_SURPLUS

# SIQS polynomial parameters (all deterministic integer rules, bit-exact across languages).
A_MIN_PRIME = 31
A_IDEAL_PRIME = 2000
A_MAX_FACTORS = 12

MAX_COMBINATION_WEIGHT = 3
MAX_COMBINATIONS_PER_DEPENDENCY = 256


@dataclass(frozen=True, slots=True)
class SieveParams:
    """Spec v5 deterministic SIQS parameters for N."""

    bound: int
    half_width: int
    lp_multiplier: int
    rel_surplus: int
    max_sieve_extensions: int = MAX_SIEVE_EXTENSIONS


# Spec v4 parameter table: (digits, B, M, lp_multiplier, rel_surplus)
# Anchored to YAFU (factor/qs/siqs_aux.c) and msieve (mpqs/mpqs.c) SIQS parameter tables,
# converted from target fb_size to prime bound B via pi(B) ≈ 2 * fb_size, with a modest
# 1LP margin above 50 digits (since msieve/YAFU also use 2LP).
# Interpolation between rows (d0, B0, M0, lp0, rs0) and (d1, B1, M1, lp1, rs1) for d0 <= d < d1:
#   B = B0 + ((B1 - B0) * (d - d0)) // (d1 - d0)   (exact integer floor division)
#   M = M0, lp_multiplier = lp0, rel_surplus = rs0 (step function)
# Above 70 digits: M = 196608, lp_multiplier = 70, rel_surplus = 32, and B scales by
# (B * 115) // 100 per additional digit.
PARAM_TABLE: tuple[tuple[int, int, int, int, int], ...] = (
    (3, 30, 2048, 30, 32),
    (12, 120, 2048, 30, 32),
    (15, 270, 4096, 30, 32),
    (18, 360, 4096, 40, 32),
    (21, 520, 4096, 40, 32),
    (24, 930, 8192, 40, 32),
    (27, 1500, 8192, 40, 32),
    (30, 2400, 16384, 50, 32),
    (36, 5700, 16384, 50, 32),
    (40, 10000, 32768, 50, 32),
    (45, 18000, 65536, 50, 32),
    (50, 28000, 65536, 50, 32),
    (55, 48000, 65536, 50, 32),
    (60, 80000, 131072, 60, 32),
    (65, 145000, 131072, 60, 32),
    (70, 280000, 196608, 70, 32),
)


def decimal_digits(n: int) -> int:
    """Exact decimal digit count of positive integer n."""
    return len(str(n))


def sieve_params_for_digits(digits: int) -> SieveParams:
    """Spec v4 stage 1: deterministic table lookup with exact integer linear interpolation on B."""
    if digits <= PARAM_TABLE[0][0]:
        _, b, m, lp, rs = PARAM_TABLE[0]
        return SieveParams(b, m, lp, rs)
    last_d, last_b, last_m, last_lp, last_rs = PARAM_TABLE[-1]
    if digits >= last_d:
        b = last_b
        for _ in range(digits - last_d):
            b = (b * 115) // 100
        return SieveParams(b, last_m, last_lp, last_rs)
    for i in range(len(PARAM_TABLE) - 1):
        d0, b0, m0, lp0, rs0 = PARAM_TABLE[i]
        d1, b1, _, _, _ = PARAM_TABLE[i + 1]
        if d0 <= digits < d1:
            b = b0 + ((b1 - b0) * (digits - d0)) // (d1 - d0)
            return SieveParams(b, m0, lp0, rs0)
    return SieveParams(last_b, last_m, last_lp, last_rs)


def _v3_prime_bound(n: int) -> int:
    """Spec v3 stage 1: B = max(30, ceil(BOUND_FACTOR * exp(0.5 * sqrt(ln N * ln ln N))))."""
    ln_n = math.log(n)
    return max(MIN_BOUND, math.ceil(BOUND_FACTOR * math.exp(0.5 * math.sqrt(ln_n * math.log(ln_n)))))


def _v3_sieve_half_width(n: int) -> int:
    """Spec v3 deterministic SIQS sieve half-width M based on N.bit_length()."""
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


def sieve_params(n: int) -> SieveParams:
    """Spec v5 stage 1: v3 formula + adaptive doubling below TABLE_MIN_DIGITS (50d), v4 table at 50d+."""
    digits = decimal_digits(n)
    if digits < TABLE_MIN_DIGITS:
        return SieveParams(_v3_prime_bound(n), _v3_sieve_half_width(n), LP_MULTIPLIER, REL_SURPLUS, 1)
    return sieve_params_for_digits(digits)


def prime_bound(n: int) -> int:
    """Spec v5 stage 1: factor-base smoothness bound B (v3 formula below 50d, v4 table at 50d+)."""
    return sieve_params(n).bound


def sieve_half_width(n: int) -> int:
    """Spec v5 deterministic SIQS sieve half-width M (v3 bit-length steps below 50d, v4 table at 50d+)."""
    return sieve_params(n).half_width


@dataclass(frozen=True, slots=True)
class SparseRelation:
    """Spec v4 sparse relation: k^2 ≡ c^2 * prod(FB[idx] ** exp) (mod N).

    exponents is a tuple of (fb_index, exp) pairs with exp > 0, strictly sorted by fb_index
    (fb_index = 0 is the sign row -1; fb_index = k + 1 corresponds to primes[k]).
    """

    k: int
    exponents: tuple[tuple[int, int], ...]
    cofactor: int = 1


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


def lp_bound(bound: int, lp_multiplier: int | None = None) -> int:
    """1LP cofactor limit min(B^2, lp_multiplier * B); 0 when 1LP is disabled (lp_multiplier <= 0)."""
    mult = LP_MULTIPLIER if lp_multiplier is None else lp_multiplier
    if mult <= 0:
        return 0
    return min(bound * bound, mult * bound)


def lp_slack_units(bound: int, scale: int = LOG_SCALE, lp_multiplier: int | None = None) -> int:
    """Extra log-sieve slack for single-large-prime candidates, in 1/scale-bit units (0 when 1LP is off)."""
    limit = lp_bound(bound, lp_multiplier)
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


def _factor_with_cofactor(
    q: int, primes: list[int], primorial: int, limit: int
) -> tuple[list[tuple[int, int]], int] | None:
    """Stage 3c with 1LP (Spec v4 sparse): (sorted [(prime_idx+1, exp), ...], cofactor c) for positive q, or None."""
    g = math.gcd(q, primorial)
    rest = q
    while g > 1:
        rest //= g
        g = math.gcd(rest, g)
    if rest != 1 and rest > limit:
        return None
    smooth = q // rest
    pairs: list[tuple[int, int]] = []
    left = smooth
    for i, p in enumerate(primes):
        if left == 1:
            break
        if left % p == 0:
            e = 1
            left //= p
            while left % p == 0:
                e += 1
                left //= p
            pairs.append((i + 1, e))
    return pairs, rest


def _merge_relation_exps(
    sign_bit: int, prime_pairs: list[tuple[int, int]], a_indices: tuple[int, ...]
) -> tuple[tuple[int, int], ...]:
    """Merge sign row (0), sorted prime_pairs [(idx+1, e)], and sorted a_indices into sorted sparse pairs."""
    out: list[tuple[int, int]] = []
    if sign_bit:
        out.append((0, 1))
    i = 0
    j = 0
    n_p = len(prime_pairs)
    n_a = len(a_indices)
    while i < n_p and j < n_a:
        pi, pe = prime_pairs[i]
        ai = a_indices[j] + 1
        if pi < ai:
            out.append((pi, pe))
            i += 1
        elif ai < pi:
            out.append((ai, 1))
            j += 1
        else:
            out.append((pi, pe + 1))
            i += 1
            j += 1
    while i < n_p:
        out.append(prime_pairs[i])
        i += 1
    while j < n_a:
        out.append((a_indices[j] + 1, 1))
        j += 1
    return tuple(out)


def _merge_sparse(
    a: tuple[tuple[int, int], ...], b: tuple[tuple[int, int], ...]
) -> tuple[tuple[int, int], ...]:
    """Sum two sorted sparse (fb_index, exp) tuples into a single sorted sparse tuple."""
    out: list[tuple[int, int]] = []
    i = 0
    j = 0
    na = len(a)
    nb = len(b)
    while i < na and j < nb:
        ia, ea = a[i]
        ib, eb = b[j]
        if ia < ib:
            out.append((ia, ea))
            i += 1
        elif ib < ia:
            out.append((ib, eb))
            j += 1
        else:
            out.append((ia, ea + eb))
            i += 1
            j += 1
    if i < na:
        out.extend(a[i:])
    if j < nb:
        out.extend(b[j:])
    return tuple(out)


def _pair_partial(
    n: int, hubs: dict[int, SparseRelation], x: int, exps: tuple[tuple[int, int], ...], c: int
) -> SparseRelation | None:
    """Hub/star pairing of a sparse partial relation (K, sparse_exps, c)."""
    hub = hubs.get(c)
    if hub is None:
        hubs[c] = SparseRelation(x, exps, c)
        return None
    return SparseRelation(hub.k * x % n, _merge_sparse(hub.exponents, exps), c)


def _parity(exps: tuple[tuple[int, int], ...]) -> int:
    mask = 0
    for i, e in exps:
        if e & 1:
            mask |= 1 << i
    return mask


def _square_pair(n: int, primes: list[int], relations: list[SparseRelation], dependency: int) -> tuple[int, int]:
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
            if rel.cofactor != 1:
                y = y * rel.cofactor % n
            for i, e in rel.exponents:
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
    """Contini SIQS initialization for one A = prod(primes[idx] for idx in a_indices)."""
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
    hubs: dict[int, SparseRelation],
    seen_lhs: set[int],
    relations: list[SparseRelation],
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
        prime_pairs, cof = found
        exps_tuple = _merge_relation_exps(sign_bit, prime_pairs, a_indices)
        lhs = (a * x + b) % n
        canon = lhs if lhs <= n - lhs else n - lhs
        if canon in seen_lhs:
            prof.add("sieve", t0)
            continue
        seen_lhs.add(canon)
        if cof == 1:
            rel = SparseRelation(lhs, exps_tuple)
        else:
            prof.partial_relations += 1
            paired = _pair_partial(n, hubs, lhs, exps_tuple, cof)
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


def _attempt(n: int, bound: int, params: SieveParams, prof: Profile) -> int | None:
    prof.begin_attempt(bound)
    m = params.half_width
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
    extra_units = lp_slack_units(bound, scale, params.lp_multiplier)
    threshold = math.ceil((log2_q_ref - slack) * scale) - extra_units

    base_budget = (1 << SIEVE_BUDGET_SHIFT) * (fb_size + 16)
    max_budget = base_budget * params.max_sieve_extensions
    limit = lp_bound(bound, params.lp_multiplier)
    basis = IncrementalBasis()
    relations: list[SparseRelation] = []
    dependencies: list[int] = []
    hubs: dict[int, SparseRelation] = {}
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

    # Spec v4: deterministically extend along the A-tuple stream (up to max_budget) instead of
    # discarding relations and doubling B when base_budget is reached.
    for a_indices in iter_a_tuples(primes, a_target, s, lo_idx, hi_idx):
        if candidates_sieved >= max_budget:
            break
        t0 = perf_counter_ns()
        a, b, b_list, soln1, soln2, b_ainv = _init_a_polynomial(n, m, primes, roots, a_indices)
        prof.add("sieve", t0)

        for poly_idx in range(num_b):
            if candidates_sieved >= max_budget:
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


def sieve_factor(
    n: int, bound: int | None = None, profile: Profile | None = None, lp_multiplier: int | None = None
) -> int:
    """Return a non-trivial divisor of an odd, non-square composite n (guards already applied)."""
    prof = profile if profile is not None else Profile()
    params = sieve_params(n)
    if lp_multiplier is not None:
        params = SieveParams(params.bound, params.half_width, lp_multiplier, params.rel_surplus, params.max_sieve_extensions)
    b = params.bound if bound is None else bound
    for _ in range(MAX_BOUND_DOUBLINGS):
        try:
            d = _attempt(n, b, params, prof)
        except FactorFound as found:
            return found.divisor
        if d is not None:
            return d
        b *= 2  # last-resort fallback if deterministic polynomial stream exhausted (tiny N)
    raise FactorizationFailedError(f"no dependency produced a non-trivial factor of N={n}")
