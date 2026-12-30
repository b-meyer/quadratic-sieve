"""Vectorized NumPy Spec v5 SIQS + 1LP sieving engine (core/spec/algorithm.md, spec_version 5).

Self-Initializing Quadratic Sieve (Contini 1997) with One Large Prime variation:

* Legendre-filtered factor base with row 0 = -1 (sign) and one Tonelli-Shanks root per prime,
* centered polynomials Q_poly(x) = A*x^2 + 2*B*x + C over [-M, M],
* deterministic A-tuple selection and vectorized Contini Gray-code B/root updates across
  all active odd factor-base primes in a single NumPy pass,
* hybrid vectorized np.uint8 log-sieve:
  - small/medium primes (p < p_cut): strided C ufunc adds acc[r::p] += lp,
  - large primes (p >= p_cut): vectorized position generation + single C np.bincount,
  - SIMD np.flatnonzero(acc >= threshold) hit extraction,
* 100% 7-counter parity with stdlib langs/python, C#, Rust, and C.
"""

from __future__ import annotations

import bisect
import math
from dataclasses import dataclass
from itertools import combinations
from time import perf_counter_ns
from typing import Iterator

import numpy as np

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
LOG_SCALE = 2
LOG_SCALE_FALLBACK_BITS = 115
SIEVE_SKIP_MAX = 29
SIEVE_SKIP_MIN_BOUND = 500

LP_MULTIPLIER = 30
LP_SLACK_FACTOR = 0
REL_SURPLUS = 32

A_MIN_PRIME = 31
A_IDEAL_PRIME = 2000
A_MAX_FACTORS = 12

MAX_COMBINATION_WEIGHT = 3
MAX_COMBINATIONS_PER_DEPENDENCY = 256
_CHUNK_SIZE = 32
_BINCOUNT_MIN_PRIME = 2048


@dataclass(slots=True)
class _SparseRelation:
    """Compact relation storing only non-zero (fb_row, exponent) entries and precomputed GF(2) parity."""

    k: int
    sparse_exps: tuple[tuple[int, int], ...]
    parity: int
    cofactor: int = 1


@dataclass(frozen=True, slots=True)
class SieveParams:
    """Spec v5 deterministic SIQS parameters for N."""

    bound: int
    half_width: int
    lp_multiplier: int
    rel_surplus: int
    max_sieve_extensions: int = MAX_SIEVE_EXTENSIONS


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
    """Choose (s, lo_idx, hi_idx) for A = prod of s distinct odd primes in primes[lo_idx..hi_idx]."""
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
    """Stage 3 log table: round(log2(p) * scale) per factor-base prime (uint8-safe)."""
    return [round(math.log2(p) * scale) for p in primes]


def sieve_start_index(primes: list[int], bound: int, s: int) -> int:
    """First factor-base index sieved in the inner loop."""
    if s == 0 or bound < SIEVE_SKIP_MIN_BOUND:
        return 0
    return bisect.bisect_right(primes, SIEVE_SKIP_MAX)


def lp_bound(bound: int, lp_multiplier: int = LP_MULTIPLIER) -> int:
    """1LP cofactor limit min(B^2, lp_multiplier * B); 0 when 1LP is disabled."""
    if lp_multiplier <= 0:
        return 0
    return min(bound * bound, lp_multiplier * bound)


def lp_slack_units(bound: int, scale: int = LOG_SCALE, lp_multiplier: int = LP_MULTIPLIER) -> int:
    """Extra log-sieve slack for single-large-prime candidates, in 1/scale-bit units."""
    limit = lp_bound(bound, lp_multiplier)
    if limit == 0:
        return 0
    return LP_SLACK_FACTOR * (limit // bound).bit_length() * scale // 100


def gray_code_step_numpy(
    s1: np.ndarray,
    s2: np.ndarray,
    p_act: np.ndarray,
    delta: np.ndarray,
    add: bool,
) -> None:
    """Vectorized in-place Contini Gray-code root update across all active odd FB primes."""
    if add:
        s1 += delta
        np.subtract(s1, p_act, out=s1, where=s1 >= p_act)
        s2 += delta
        np.subtract(s2, p_act, out=s2, where=s2 >= p_act)
    else:
        s1 -= delta
        np.add(s1, p_act, out=s1, where=s1 < 0)
        s2 -= delta
        np.add(s2, p_act, out=s2, where=s2 < 0)


def sieve_poly_numpy(
    acc: np.ndarray,
    p_list: list[int],
    lp_list: list[int],
    p_act: np.ndarray,
    logs_f64: np.ndarray,
    s1: np.ndarray,
    s2: np.ndarray,
    threshold: int,
    r2_pos: int = -1,
    lp2: int = 0,
    hi_idx: int | None = None,
) -> list[int]:
    """Hybrid vectorized uint8 log-sieve for one SIQS polynomial over [0, len(acc)).

    * p == 2 (when active): single strided ufunc add acc[r2_pos::2] += lp2.
    * p < p_cut (indices < hi_idx): strided C slice adds acc[r1::p] += lp and acc[r2::p] += lp.
    * p >= p_cut (indices >= hi_idx): vectorized hit-position generation + single C np.bincount.
      (Weights are exact small integers and every sum is < 256, so float64 bincount is bit-exact.)
    * Threshold scan: SIMD np.flatnonzero(acc >= threshold).
    """
    acc.fill(0)
    length = acc.shape[0]
    if r2_pos >= 0:
        acc[r2_pos::2] += lp2

    num_act = len(p_list)
    cut = num_act if hi_idx is None else hi_idx
    if cut > 0:
        r1_lo = s1[:cut].tolist()
        r2_lo = s2[:cut].tolist()
        for k in range(cut):
            p = p_list[k]
            lp = lp_list[k]
            acc[r1_lo[k] :: p] += lp
            acc[r2_lo[k] :: p] += lp

    if cut < num_act:
        p_hi = p_act[cut:]
        w_hi = logs_f64[cut:]
        max_h = (length - 1) // p_list[cut] + 1
        idx_parts: list[np.ndarray] = []
        w_parts: list[np.ndarray] = []
        cur1 = s1[cut:].copy()
        cur2 = s2[cut:].copy()
        for _ in range(max_h):
            m1 = cur1 < length
            any1 = bool(m1.any())
            if any1:
                idx_parts.append(cur1[m1])
                w_parts.append(w_hi[m1])
            m2 = cur2 < length
            any2 = bool(m2.any())
            if any2:
                idx_parts.append(cur2[m2])
                w_parts.append(w_hi[m2])
            if not (any1 or any2):
                break
            cur1 += p_hi
            cur2 += p_hi
        if idx_parts:
            all_idx = np.concatenate(idx_parts) if len(idx_parts) > 1 else idx_parts[0]
            all_w = np.concatenate(w_parts) if len(w_parts) > 1 else w_parts[0]
            acc += np.bincount(all_idx, weights=all_w, minlength=length).astype(np.uint8)

    return np.flatnonzero(acc >= threshold).tolist()


def _build_prime_chunks(primes: list[int]) -> list[tuple[int, int, int]]:
    """Precompute (product, lo, hi) chunks for fast smooth exponent extraction."""
    chunks: list[tuple[int, int, int]] = []
    n = len(primes)
    for lo in range(0, n, _CHUNK_SIZE):
        hi = min(lo + _CHUNK_SIZE, n)
        chunks.append((math.prod(primes[lo:hi]), lo, hi))
    return chunks


def _factor_with_cofactor_sparse(
    q: int,
    primes: list[int],
    primorial: int,
    prime_chunks: list[tuple[int, int, int]],
    limit: int,
    sign_bit: int,
    a_indices: tuple[int, ...],
) -> tuple[tuple[tuple[int, int], ...], int, int] | None:
    """Stage 3c with 1LP: return (sparse_exps, parity_mask, cofactor) or None.

    Row 0 is the sign -1; row k + 1 is primes[k]. Includes A's prime factors from a_indices.
    """
    g = math.gcd(q, primorial)
    rest = q
    while g > 1:
        rest //= g
        g = math.gcd(rest, g)
    if rest != 1 and rest > limit:
        return None
    left = q // rest

    prime_pairs: list[tuple[int, int]] = []
    parity = 1 if sign_bit else 0

    if left > 1:
        for c_prod, c_lo, c_hi in prime_chunks:
            if math.gcd(left, c_prod) == 1:
                continue
            for i in range(c_lo, c_hi):
                p = primes[i]
                if left % p == 0:
                    e = 1
                    left //= p
                    while left % p == 0:
                        e += 1
                        left //= p
                    row = i + 1
                    prime_pairs.append((row, e))
                    if e & 1:
                        parity |= 1 << row
                    if left == 1:
                        break
            if left == 1:
                break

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
            parity ^= 1 << ai
            j += 1
        else:
            out.append((pi, pe + 1))
            parity ^= 1 << ai
            i += 1
            j += 1
    while i < n_p:
        out.append(prime_pairs[i])
        i += 1
    while j < n_a:
        ai = a_indices[j] + 1
        out.append((ai, 1))
        parity ^= 1 << ai
        j += 1

    return tuple(out), parity, rest


def _merge_sparse(
    a: tuple[tuple[int, int], ...], b: tuple[tuple[int, int], ...]
) -> tuple[tuple[int, int], ...]:
    """Sorted merge of two strictly sorted sparse (fb_index, exp) tuples, summing matching indices."""
    out: list[tuple[int, int]] = []
    i = 0
    j = 0
    n_a = len(a)
    n_b = len(b)
    while i < n_a and j < n_b:
        ai, ae = a[i]
        bi, be = b[j]
        if ai < bi:
            out.append((ai, ae))
            i += 1
        elif bi < ai:
            out.append((bi, be))
            j += 1
        else:
            out.append((ai, ae + be))
            i += 1
            j += 1
    while i < n_a:
        out.append(a[i])
        i += 1
    while j < n_b:
        out.append(b[j])
        j += 1
    return tuple(out)


def _pair_partial(
    n: int,
    hubs: dict[int, _SparseRelation],
    x: int,
    sparse_exps: tuple[tuple[int, int], ...],
    parity: int,
    c: int,
) -> _SparseRelation | None:
    """Hub/star pairing of a partial relation."""
    hub = hubs.get(c)
    if hub is None:
        hubs[c] = _SparseRelation(x, sparse_exps, parity, c)
        return None
    return _SparseRelation(hub.k * x % n, _merge_sparse(hub.sparse_exps, sparse_exps), hub.parity ^ parity, c)


def _square_pair(n: int, primes: list[int], relations: list[_SparseRelation], dependency: int) -> tuple[int, int]:
    """Stage 6 for a dependency bitset: (X, Y) with X^2 = Y^2 (mod N)."""
    x = 1
    y = 1
    totals: dict[int, int] = {}
    j = 0
    rest = dependency
    while rest:
        if rest & 1:
            rel = relations[j]
            x = x * rel.k % n
            if rel.cofactor != 1:
                y = y * rel.cofactor % n
            for row, e in rel.sparse_exps:
                if row > 0:
                    totals[row] = totals.get(row, 0) + e
        rest >>= 1
        j += 1
    for row, t in totals.items():
        if t:
            y = y * pow(primes[row - 1], t >> 1, n) % n
    return x, y


def _split(n: int, x: int, y: int) -> int | None:
    """Stage 7."""
    for d in (math.gcd(abs(x - y), n), math.gcd(x + y, n)):
        if d != 1 and d != n:
            return d
    return None


def _init_a_polynomial_numpy(
    m: int,
    length: int,
    primes: list[int],
    roots: list[int],
    logs: list[int],
    start_k: int,
    a_indices: tuple[int, ...],
) -> tuple[
    int,
    int,
    list[int],
    int,
    int,
    list[int],
    list[int],
    np.ndarray,
    np.ndarray,
    np.ndarray,
    np.ndarray,
    np.ndarray,
    int,
]:
    """Vectorized Contini SIQS initialization for one A = prod(primes[idx] for idx in a_indices)."""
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

    r2_pos = (1 - b + m) & 1 if (start_k == 0 and primes[0] == 2) else -1
    lp2 = logs[0] if r2_pos >= 0 else 0

    a_set = set(a_indices)
    upd_start = max(1, start_k) if primes[0] == 2 else start_k

    p_list: list[int] = []
    lp_list: list[int] = []
    t_list: list[int] = []
    ainv_list: list[int] = []
    b_mod_list: list[int] = []

    for k in range(upd_start, len(primes)):
        if k in a_set:
            continue
        p = primes[k]
        p_list.append(p)
        lp_list.append(logs[k])
        t_list.append(roots[k])
        ainv_list.append(pow(a % p, -1, p))
        b_mod_list.append(b % p)

    p_act = np.array(p_list, dtype=np.int64)
    logs_f64 = np.array(lp_list, dtype=np.float64)
    t_act = np.array(t_list, dtype=np.int64)
    ainv_arr = np.array(ainv_list, dtype=np.int64)
    b_mod_arr = np.array(b_mod_list, dtype=np.int64)

    s1 = (ainv_arr * (t_act - b_mod_arr) + m) % p_act
    s2 = (ainv_arr * (-t_act - b_mod_arr) + m) % p_act

    b_ainv_act = np.zeros((s, len(p_list)), dtype=np.int64)
    for l in range(1, s):
        bl = b_list[l]
        bl_mod = np.array([bl % p for p in p_list], dtype=np.int64)
        b_ainv_act[l] = (2 * bl_mod * ainv_arr) % p_act

    p_cut = max(_BINCOUNT_MIN_PRIME, length // 32)
    hi_idx = bisect.bisect_left(p_list, p_cut)
    return a, b, b_list, r2_pos, lp2, p_list, lp_list, p_act, logs_f64, s1, s2, b_ainv_act, hi_idx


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
    prime_chunks: list[tuple[int, int, int]],
    limit: int,
    hubs: dict[int, _SparseRelation],
    seen_lhs: set[int],
    relations: list[_SparseRelation],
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
        found = _factor_with_cofactor_sparse(q_abs, primes, primorial, prime_chunks, limit, sign_bit, a_indices)
        if found is None:
            prof.add("sieve", t0)
            continue
        sparse_exps, parity, cof = found
        lhs = (a * x + b) % n
        canon = lhs if lhs <= n - lhs else n - lhs
        if canon in seen_lhs:
            prof.add("sieve", t0)
            continue
        seen_lhs.add(canon)
        if cof == 1:
            rel = _SparseRelation(lhs, sparse_exps, parity)
        else:
            prof.partial_relations += 1
            paired = _pair_partial(n, hubs, lhs, sparse_exps, parity, cof)
            if paired is None:
                prof.add("sieve", t0)
                continue
            rel = paired
            prof.combined_relations += 1
        relations.append(rel)
        prof.relations = len(relations)
        prof.add("sieve", t0)
        t0 = perf_counter_ns()
        dep = basis.add(rel.parity)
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
        primes, roots = build_factor_base(n, bound)
        if not primes:
            return None
        logs = scaled_logs(primes, scale)
        primorial = math.prod(primes)
        prime_chunks = _build_prime_chunks(primes)
    finally:
        prof.add("factor_base", t0)
    fb_size = len(primes) + 1
    prof.fb_size = fb_size

    slack = EXTRA_SLACK_BITS + SLACK_FACTOR * math.log2(bound)
    extra_units = lp_slack_units(bound, scale, params.lp_multiplier)
    threshold = math.ceil((log2_q_ref - slack) * scale) - extra_units

    base_budget = (1 << SIEVE_BUDGET_SHIFT) * (fb_size + 16)
    max_budget = base_budget * params.max_sieve_extensions
    limit = lp_bound(bound, params.lp_multiplier)
    basis = IncrementalBasis()
    relations: list[_SparseRelation] = []
    dependencies: list[int] = []
    hubs: dict[int, _SparseRelation] = {}
    seen_lhs: set[int] = set()

    acc = np.empty(length, dtype=np.uint8)
    a_target = isqrt(2 * n) // m
    s, lo_idx, hi_idx = choose_s(primes, a_target)

    if s == 0:
        b = isqrt(n)
        c = b * b - n
        has_two = primes[0] == 2
        r2_pos = (1 - b + m) & 1 if has_two else -1
        lp2 = logs[0] if has_two else 0
        odd_start = 1 if has_two else 0
        p_list = primes[odd_start:]
        lp_list = logs[odd_start:]
        p_act = np.array(p_list, dtype=np.int64)
        logs_f64 = np.array(lp_list, dtype=np.float64)
        s1 = np.array([(roots[k] - b + m) % primes[k] for k in range(odd_start, len(primes))], dtype=np.int64)
        s2 = np.array([(-roots[k] - b + m) % primes[k] for k in range(odd_start, len(primes))], dtype=np.int64)
        p_cut = max(_BINCOUNT_MIN_PRIME, length // 32)
        cut = bisect.bisect_left(p_list, p_cut)
        t0 = perf_counter_ns()
        hits = sieve_poly_numpy(acc, p_list, lp_list, p_act, logs_f64, s1, s2, threshold, r2_pos, lp2, cut)
        prof.polys += 1
        prof.add("sieve", t0)
        return _process_poly_hits(
            n, 1, b, c, m, (), hits, primes, primorial, prime_chunks, limit, hubs, seen_lhs, relations, basis, dependencies, prof
        )

    start_k = sieve_start_index(primes, bound, s)
    candidates_sieved = 0
    num_b = 1 << (s - 1)

    for a_indices in iter_a_tuples(primes, a_target, s, lo_idx, hi_idx):
        if candidates_sieved >= max_budget:
            break
        t0 = perf_counter_ns()
        (
            a,
            b,
            b_list,
            r2_pos,
            lp2,
            p_list,
            lp_list,
            p_act,
            logs_f64,
            s1,
            s2,
            b_ainv_act,
            cut,
        ) = _init_a_polynomial_numpy(m, length, primes, roots, logs, start_k, a_indices)
        prof.add("sieve", t0)

        for poly_idx in range(num_b):
            if candidates_sieved >= max_budget:
                break
            if poly_idx > 0:
                t0 = perf_counter_ns()
                nu = (poly_idx & -poly_idx).bit_length()
                if ((poly_idx >> nu) & 1) == 0:
                    b -= 2 * b_list[nu]
                    gray_code_step_numpy(s1, s2, p_act, b_ainv_act[nu], add=True)
                else:
                    b += 2 * b_list[nu]
                    gray_code_step_numpy(s1, s2, p_act, b_ainv_act[nu], add=False)
                prof.add("sieve", t0)

            c = (b * b - n) // a
            t0 = perf_counter_ns()
            hits = sieve_poly_numpy(acc, p_list, lp_list, p_act, logs_f64, s1, s2, threshold, r2_pos, lp2, cut)
            prof.polys += 1
            candidates_sieved += length
            prof.add("sieve", t0)

            d = _process_poly_hits(
                n, a, b, c, m, a_indices, hits, primes, primorial, prime_chunks, limit, hubs, seen_lhs, relations, basis, dependencies, prof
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
        b *= 2
    raise FactorizationFailedError(f"could not factor {n} after {MAX_BOUND_DOUBLINGS} bound doublings (last B={b // 2})")
