//! Spec v5 SIQS + 1LP + hybrid parameter selection + sparse relations engine (core/spec/algorithm.md, spec_version 5).

use std::collections::{HashMap, HashSet};
use std::time::Instant;

use num_bigint::{BigInt, BigUint, Sign};
use num_integer::Integer;
use num_traits::{One, Signed, ToPrimitive, Zero};

use crate::gf2::{xor_vecs, IncrementalBasis};
use crate::intmath::{
    biguint_ln, gcd_biguint, isqrt, mod_inverse_u64, primes_upto, sqrt_mod_prime,
};
use crate::profile::{Profile, Stage};
use crate::QspError;

pub const MIN_BOUND: u64 = 30;
pub const BOUND_FACTOR: f64 = 1.0;
/// Spec v5 crossover: below 50d use Spec v3 formula + adaptive 2x doubling; at 50d+ use Spec v4 table.
/// Measured on Full sweep: v4 table is 1.4-2.3x slower at 45-48d (smaller FB needs 3-4x more polys)
/// while winning decisively at 50d+ (+3 to +8 digits on Max across all 6 families).
pub const TABLE_MIN_DIGITS: usize = 50;
pub const MAX_BOUND_DOUBLINGS: usize = 10;
pub const MAX_SIEVE_EXTENSIONS: u64 = 64;
pub const EXTRA_SLACK_BITS: f64 = 4.0;
pub const SLACK_FACTOR: f64 = 1.1;
pub const SIEVE_BUDGET_SHIFT: u32 = 16;
pub const LOG_SCALE: i32 = 2;
pub const LOG_SCALE_FALLBACK_BITS: i32 = 115;
pub const SIEVE_SKIP_MAX: u64 = 29;
pub const SIEVE_SKIP_MIN_BOUND: u64 = 500;

pub const LP_MULTIPLIER: u64 = 30;
pub const LP_SLACK_FACTOR: i32 = 0;
pub const REL_SURPLUS: usize = 32;

pub const A_MIN_PRIME: u64 = 31;
pub const A_IDEAL_PRIME: u64 = 2000;
pub const A_MAX_FACTORS: usize = 12;

pub const MAX_COMBINATION_WEIGHT: usize = 3;
pub const MAX_COMBINATIONS_PER_DEPENDENCY: usize = 256;

/// Spec v5 deterministic SIQS parameters for N.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct SieveParams {
    pub bound: u64,
    pub half_width: usize,
    pub lp_multiplier: u64,
    pub rel_surplus: usize,
    pub max_sieve_extensions: u64,
}

/// Spec v4 parameter table: (digits, B, M, lp_multiplier, rel_surplus).
pub const PARAM_TABLE: [(usize, u64, usize, u64, usize); 16] = [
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
];

/// Smooth or combined 1LP relation: k^2 ≡ c^2 * prod(FB[idx]^exp) (mod N),
/// with strictly sorted sparse (fb_index, exp) pairs (exp > 0).
/// Index 0 is the sign -1; index k + 1 corresponds to primes[k].
#[derive(Debug, Clone)]
struct Relation {
    k: BigUint,
    exponents: Vec<(u32, u16)>,
    cofactor: u64,
}

/// Exact decimal digit count of positive integer n.
pub fn decimal_digits(n: &BigUint) -> usize {
    n.to_string().len()
}

fn v3_prime_bound(n: &BigUint) -> u64 {
    let ln_n = biguint_ln(n);
    let b = (BOUND_FACTOR * (0.5 * (ln_n * ln_n.ln()).sqrt()).exp()).ceil() as u64;
    b.max(MIN_BOUND)
}

fn v3_sieve_half_width(n: &BigUint) -> usize {
    let bits = n.bits();
    if bits <= 40 {
        2048
    } else if bits <= 64 {
        4096
    } else if bits <= 96 {
        8192
    } else if bits <= 120 {
        16384
    } else if bits <= 145 {
        32768
    } else {
        65536
    }
}

/// Spec v4/v5 table lookup with exact integer linear interpolation on B.
pub fn sieve_params_for_digits(digits: usize) -> SieveParams {
    let first = PARAM_TABLE[0];
    if digits <= first.0 {
        return SieveParams {
            bound: first.1,
            half_width: first.2,
            lp_multiplier: first.3,
            rel_surplus: first.4,
            max_sieve_extensions: MAX_SIEVE_EXTENSIONS,
        };
    }
    let last = PARAM_TABLE[PARAM_TABLE.len() - 1];
    if digits >= last.0 {
        let mut b = last.1;
        for _ in 0..(digits - last.0) {
            b = (b * 115) / 100;
        }
        return SieveParams {
            bound: b,
            half_width: last.2,
            lp_multiplier: last.3,
            rel_surplus: last.4,
            max_sieve_extensions: MAX_SIEVE_EXTENSIONS,
        };
    }
    for w in PARAM_TABLE.windows(2) {
        let (d0, b0, m0, lp0, rs0) = w[0];
        let (d1, b1, _, _, _) = w[1];
        if d0 <= digits && digits < d1 {
            let b = b0 + ((b1 - b0) * ((digits - d0) as u64)) / ((d1 - d0) as u64);
            return SieveParams {
                bound: b,
                half_width: m0,
                lp_multiplier: lp0,
                rel_surplus: rs0,
                max_sieve_extensions: MAX_SIEVE_EXTENSIONS,
            };
        }
    }
    SieveParams {
        bound: last.1,
        half_width: last.2,
        lp_multiplier: last.3,
        rel_surplus: last.4,
        max_sieve_extensions: MAX_SIEVE_EXTENSIONS,
    }
}

/// Spec v5 stage 1: v3 formula + adaptive doubling below TABLE_MIN_DIGITS (50d), v4 table at 50d+.
pub fn sieve_params(n: &BigUint) -> SieveParams {
    let digits = decimal_digits(n);
    if digits < TABLE_MIN_DIGITS {
        return SieveParams {
            bound: v3_prime_bound(n),
            half_width: v3_sieve_half_width(n),
            lp_multiplier: LP_MULTIPLIER,
            rel_surplus: REL_SURPLUS,
            max_sieve_extensions: 1,
        };
    }
    sieve_params_for_digits(digits)
}

/// Spec v5 stage 1: factor-base smoothness bound B (v3 formula below 50d, v4 table at 50d+).
pub fn prime_bound(n: &BigUint) -> u64 {
    sieve_params(n).bound
}

/// Spec v5 deterministic SIQS sieve half-width M (v3 bit-length steps below 50d, v4 table at 50d+).
pub fn sieve_half_width(n: &BigUint) -> usize {
    sieve_params(n).half_width
}

/// Exact floor(value^(1/n)) using pure integer binary search.
pub fn int_nth_root(value: &BigUint, n: u32) -> BigUint {
    let one = BigUint::one();
    if *value <= one || n <= 1 {
        return value.clone();
    }
    let mut lo = one.clone();
    let shift = (value.bits() + n as u64 - 1) / n as u64;
    let mut hi = BigUint::one() << shift;
    while lo < hi {
        let mid: BigUint = (&lo + &hi + &one) >> 1u32;
        if mid.pow(n) <= *value {
            lo = mid;
        } else {
            hi = mid - &one;
        }
    }
    lo
}

/// Choose (s, lo_idx, hi_idx) for A = prod of s distinct odd primes in primes[lo_idx..=hi_idx].
/// Returns s = 0 when A_target is too small for multi-prime SIQS (small-N fallback to A = 1).
pub fn choose_s(primes: &[u64], a_target: &BigUint) -> (usize, usize, usize) {
    if primes.len() < 3 {
        return (0, 1, primes.len().saturating_sub(1));
    }
    let hi_idx = primes.len() - 1;
    let prod12 = BigUint::from(primes[1]) * BigUint::from(primes[2]);
    if *a_target < prod12 {
        return (0, 1, hi_idx);
    }
    let mut lo_idx = primes[1..].partition_point(|&p| p < A_MIN_PRIME) + 1;
    if hi_idx + 1 < lo_idx + 2 {
        lo_idx = 1;
    }
    let max_s = A_MAX_FACTORS.min(hi_idx - lo_idx + 1);
    let q_cap = BigUint::from(A_IDEAL_PRIME.max(primes[lo_idx]).min(primes[hi_idx]));
    let mut s = 2usize;
    while s < max_s && q_cap.pow(s as u32) < *a_target {
        s += 1;
    }
    let p_lo = BigUint::from(primes[lo_idx]);
    while s > 2 && p_lo.pow(s as u32) > *a_target {
        s -= 1;
    }
    (s, lo_idx, hi_idx)
}

fn nearest_index(primes: &[u64], target: &BigUint, lo_idx: usize, hi_idx: usize) -> usize {
    if *target <= BigUint::from(primes[lo_idx]) {
        return lo_idx;
    }
    if *target >= BigUint::from(primes[hi_idx]) {
        return hi_idx;
    }
    let t = target.to_u64().unwrap();
    let pos = lo_idx + primes[lo_idx..=hi_idx].partition_point(|&p| p < t);
    if pos <= lo_idx {
        return lo_idx;
    }
    if pos > hi_idx {
        return hi_idx;
    }
    if t - primes[pos - 1] <= primes[pos] - t {
        pos - 1
    } else {
        pos
    }
}

/// Deterministic generator of distinct sorted s-tuples of indices into primes with prod ≈ a_target.
struct ATupleIter<'a> {
    primes: &'a [u64],
    a_target: BigUint,
    lo_idx: usize,
    hi_idx: usize,
    pool: Vec<usize>,
    prefix_len: usize,
    max_pos: usize,
    combo: Vec<usize>,
    combo_active: bool,
    seen: HashSet<Vec<usize>>,
}

impl<'a> ATupleIter<'a> {
    fn new(
        primes: &'a [u64],
        a_target: &BigUint,
        s: usize,
        lo_idx: usize,
        hi_idx: usize,
    ) -> Self {
        let q_ideal = int_nth_root(a_target, s as u32);
        let mid = nearest_index(primes, &q_ideal, lo_idx, hi_idx);

        let mut pool = Vec::with_capacity(hi_idx - lo_idx + 1);
        pool.push(mid);
        let mut step = 1usize;
        while mid + step <= hi_idx || mid >= lo_idx + step {
            if mid + step <= hi_idx {
                pool.push(mid + step);
            }
            if mid >= lo_idx + step {
                pool.push(mid - step);
            }
            step += 1;
        }

        let prefix_len = s - 1;
        let k = prefix_len - 1;
        let max_pos = prefix_len - 1;
        let combo: Vec<usize> = (0..k).collect();
        let combo_active = max_pos < pool.len();

        Self {
            primes,
            a_target: a_target.clone(),
            lo_idx,
            hi_idx,
            pool,
            prefix_len,
            max_pos,
            combo,
            combo_active,
            seen: HashSet::new(),
        }
    }

    fn advance_combo(&mut self) {
        let k = self.prefix_len - 1;
        if k == 0 {
            self.max_pos += 1;
            self.combo_active = self.max_pos < self.pool.len();
            return;
        }
        // Standard next lexicographical combination of size k from 0..self.max_pos
        let mut i = k;
        while i > 0 {
            i -= 1;
            if self.combo[i] != i + self.max_pos - k {
                self.combo[i] += 1;
                for j in (i + 1)..k {
                    self.combo[j] = self.combo[j - 1] + 1;
                }
                return;
            }
        }
        // Exhausted combinations for this max_pos; advance max_pos
        self.max_pos += 1;
        if self.max_pos < self.pool.len() {
            for idx in 0..k {
                self.combo[idx] = idx;
            }
        } else {
            self.combo_active = false;
        }
    }
}

impl<'a> Iterator for ATupleIter<'a> {
    type Item = Vec<usize>;

    fn next(&mut self) -> Option<Self::Item> {
        let one = BigUint::one();
        while self.combo_active {
            let anchor = self.pool[self.max_pos];
            let mut prefix = Vec::with_capacity(self.prefix_len);
            for &c in &self.combo {
                prefix.push(self.pool[c]);
            }
            prefix.push(anchor);
            self.advance_combo();

            let mut prod_prefix = BigUint::one();
            for &idx in &prefix {
                prod_prefix *= self.primes[idx];
            }
            let q_last = (&self.a_target / &prod_prefix).max(one.clone());
            let near = nearest_index(self.primes, &q_last, self.lo_idx, self.hi_idx);

            let mut last_idx: Option<usize> = None;
            if !prefix.contains(&near) {
                last_idx = Some(near);
            } else {
                let mut d = 1usize;
                while near + d <= self.hi_idx || near >= self.lo_idx + d {
                    if near + d <= self.hi_idx && !prefix.contains(&(near + d)) {
                        last_idx = Some(near + d);
                        break;
                    }
                    if near >= self.lo_idx + d && !prefix.contains(&(near - d)) {
                        last_idx = Some(near - d);
                        break;
                    }
                    d += 1;
                }
            }
            if let Some(last) = last_idx {
                let mut cand = prefix;
                cand.push(last);
                cand.sort_unstable();
                if self.seen.insert(cand.clone()) {
                    return Some(cand);
                }
            }
        }
        None
    }
}

/// Stage 2: primes p <= bound with (N/p) = 1 (and p = 2 for odd N) and one root of x^2 = N (mod p).
/// Returns Err(divisor) if a factor-base prime divides N.
pub fn build_factor_base(n: &BigUint, bound: u64) -> Result<(Vec<u64>, Vec<u64>), BigUint> {
    let all_primes = primes_upto(bound);
    let mut primes = Vec::with_capacity(all_primes.len() / 2 + 16);
    let mut roots = Vec::with_capacity(all_primes.len() / 2 + 16);
    for p in all_primes {
        let rem = (n % p).to_u64().unwrap();
        if rem == 0 {
            return Err(BigUint::from(p));
        }
        if p == 2 {
            primes.push(2);
            roots.push(1);
            continue;
        }
        if let Some(r) = sqrt_mod_prime(rem, p) {
            primes.push(p);
            roots.push(r);
        }
    }
    Ok((primes, roots))
}

/// Effective uint8 log scale: LOG_SCALE (2) for log2(q_ref) < 115, else 1 to prevent uint8 overflow.
#[inline]
pub fn log_scale_for(log2_q_ref: i32) -> i32 {
    if log2_q_ref < LOG_SCALE_FALLBACK_BITS {
        LOG_SCALE
    } else {
        1
    }
}

/// Stage 3 log table: round(log2(p) * scale) per factor-base prime (round-half-to-even).
pub fn scaled_logs(primes: &[u64], scale: i32) -> Vec<u8> {
    let s = scale as f64;
    primes
        .iter()
        .map(|&p| ((p as f64).log2() * s).round_ties_even() as u8)
        .collect()
}

/// First factor-base index sieved in the inner loop (skips p <= 29 when s > 0 and B >= 500).
pub fn sieve_start_index(primes: &[u64], bound: u64, s: usize) -> usize {
    if s == 0 || bound < SIEVE_SKIP_MIN_BOUND {
        return 0;
    }
    primes.partition_point(|&p| p <= SIEVE_SKIP_MAX)
}

/// 1LP cofactor limit min(B^2, lp_multiplier * B); 0 when 1LP is disabled.
#[inline]
pub fn lp_bound_with(bound: u64, lp_multiplier: u64) -> u64 {
    if lp_multiplier == 0 {
        return 0;
    }
    let b_sq = bound.saturating_mul(bound);
    let b_mul = bound.saturating_mul(lp_multiplier);
    b_sq.min(b_mul)
}

/// 1LP cofactor limit using default LP_MULTIPLIER.
#[inline]
pub fn lp_bound(bound: u64) -> u64 {
    lp_bound_with(bound, LP_MULTIPLIER)
}

#[inline]
pub fn lp_slack_units(bound: u64, scale: i32, lp_multiplier: u64) -> i32 {
    let limit = lp_bound_with(bound, lp_multiplier);
    if limit == 0 || LP_SLACK_FACTOR == 0 {
        return 0;
    }
    let ratio = limit / bound;
    let bits = (64 - ratio.leading_zeros()) as i32;
    LP_SLACK_FACTOR * bits * scale / 100
}

/// Log-sieve one SIQS polynomial into a reusable uint8 buffer over [0, length).
fn sieve_poly(
    acc: &mut [u8],
    hits: &mut Vec<usize>,
    primes: &[u64],
    logs: &[u8],
    soln1: &[i32],
    soln2: &[i32],
    threshold: i32,
    start_k: usize,
) {
    let length = acc.len();
    acc.fill(0);
    hits.clear();

    for k in start_k..primes.len() {
        let r1 = soln1[k];
        if r1 < 0 {
            continue;
        }
        let p = primes[k] as usize;
        let lp = logs[k];
        if p == 2 {
            let mut pos = r1 as usize;
            while pos < length {
                acc[pos] = acc[pos].wrapping_add(lp);
                pos += 2;
            }
            continue;
        }
        let mut pos = r1 as usize;
        while pos < length {
            acc[pos] = acc[pos].wrapping_add(lp);
            pos += p;
        }
        let mut pos2 = soln2[k] as usize;
        while pos2 < length {
            acc[pos2] = acc[pos2].wrapping_add(lp);
            pos2 += p;
        }
    }

    if threshold <= 0 {
        hits.extend(0..length);
    } else if threshold <= 255 {
        let thr = threshold as u8;
        for (i, &v) in acc.iter().enumerate() {
            if v >= thr {
                hits.push(i);
            }
        }
    }
}

/// Trial-factor positive u64 q over primes with 1LP cofactor limit.
#[inline]
fn try_factor_u64(
    mut q: u64,
    primes: &[u64],
    limit: u64,
    out: &mut Vec<(u32, u16)>,
) -> Option<u64> {
    out.clear();
    for (k, &p) in primes.iter().enumerate() {
        if p == 2 {
            let tz = q.trailing_zeros();
            if tz > 0 {
                q >>= tz;
                out.push(((k + 1) as u32, tz as u16));
                if q == 1 {
                    return Some(1);
                }
            }
            continue;
        }
        if q % p == 0 {
            let mut e = 1u16;
            q /= p;
            while q % p == 0 {
                e += 1;
                q /= p;
            }
            out.push(((k + 1) as u32, e));
            if q == 1 {
                return Some(1);
            }
        }
    }
    if limit > 0 && q <= limit {
        Some(q)
    } else {
        None
    }
}

/// Trial-factor positive u128 q over primes with 1LP cofactor limit (drops to u64 as soon as q fits).
fn try_factor_u128(
    mut q: u128,
    primes: &[u64],
    limit: u64,
    out: &mut Vec<(u32, u16)>,
) -> Option<u64> {
    if q <= u64::MAX as u128 {
        return try_factor_u64(q as u64, primes, limit, out);
    }
    out.clear();
    for (k, &p) in primes.iter().enumerate() {
        if p == 2 {
            let tz = q.trailing_zeros();
            if tz > 0 {
                q >>= tz;
                out.push(((k + 1) as u32, tz as u16));
                if q == 1 {
                    return Some(1);
                }
                if q <= u64::MAX as u128 {
                    return continue_factor_u64(q as u64, k + 1, primes, limit, out);
                }
            }
            continue;
        }
        let p128 = p as u128;
        if q % p128 == 0 {
            let mut e = 1u16;
            q /= p128;
            while q % p128 == 0 {
                e += 1;
                q /= p128;
            }
            out.push(((k + 1) as u32, e));
            if q == 1 {
                return Some(1);
            }
            if q <= u64::MAX as u128 {
                return continue_factor_u64(q as u64, k + 1, primes, limit, out);
            }
        }
    }
    if limit > 0 && q <= limit as u128 {
        Some(q as u64)
    } else {
        None
    }
}

#[inline]
fn continue_factor_u64(
    mut q: u64,
    start_k: usize,
    primes: &[u64],
    limit: u64,
    out: &mut Vec<(u32, u16)>,
) -> Option<u64> {
    for (offset, &p) in primes[start_k..].iter().enumerate() {
        if q % p == 0 {
            let mut e = 1u16;
            q /= p;
            while q % p == 0 {
                e += 1;
                q /= p;
            }
            out.push(((start_k + offset + 1) as u32, e));
            if q == 1 {
                return Some(1);
            }
        }
    }
    if limit > 0 && q <= limit {
        Some(q)
    } else {
        None
    }
}

fn continue_factor_u128(
    mut q: u128,
    start_k: usize,
    primes: &[u64],
    limit: u64,
    out: &mut Vec<(u32, u16)>,
) -> Option<u64> {
    if q <= u64::MAX as u128 {
        return continue_factor_u64(q as u64, start_k, primes, limit, out);
    }
    for (offset, &p) in primes[start_k..].iter().enumerate() {
        let p128 = p as u128;
        if q % p128 == 0 {
            let mut e = 1u16;
            q /= p128;
            while q % p128 == 0 {
                e += 1;
                q /= p128;
            }
            out.push(((start_k + offset + 1) as u32, e));
            if q == 1 {
                return Some(1);
            }
            if q <= u64::MAX as u128 {
                return continue_factor_u64(q as u64, start_k + offset + 1, primes, limit, out);
            }
        }
    }
    if limit > 0 && q <= limit as u128 {
        Some(q as u64)
    } else {
        None
    }
}

/// Trial-factor positive BigUint q over primes with 1LP cofactor limit.
fn try_factor_biguint(
    mut q: BigUint,
    primes: &[u64],
    limit: u64,
    out: &mut Vec<(u32, u16)>,
) -> Option<u64> {
    if let Some(u) = q.to_u128() {
        return try_factor_u128(u, primes, limit, out);
    }
    out.clear();
    let one = BigUint::one();
    for (k, &p) in primes.iter().enumerate() {
        if p == 2 {
            let tz = q.trailing_zeros().unwrap_or(0);
            if tz > 0 {
                q >>= tz;
                out.push(((k + 1) as u32, tz as u16));
                if q == one {
                    return Some(1);
                }
                if let Some(u) = q.to_u128() {
                    return continue_factor_u128(u, k + 1, primes, limit, out);
                }
            }
            continue;
        }
        let (quot, rem) = q.div_rem(&BigUint::from(p));
        if rem.is_zero() {
            let mut e = 1u16;
            q = quot;
            loop {
                let (q2, r2) = q.div_rem(&BigUint::from(p));
                if r2.is_zero() {
                    e += 1;
                    q = q2;
                } else {
                    break;
                }
            }
            out.push(((k + 1) as u32, e));
            if q == one {
                return Some(1);
            }
            if let Some(u) = q.to_u128() {
                return continue_factor_u128(u, k + 1, primes, limit, out);
            }
        }
    }
    if limit > 0 {
        if let Some(u) = q.to_u64() {
            if u <= limit {
                return Some(u);
            }
        }
    }
    None
}

/// Build sorted sparse exponent vector with optional sign bit (index 0) and A's prime factors (+1 each).
fn build_full_exponents(
    sign_bit: bool,
    prime_exps: &[(u32, u16)],
    a_indices: &[usize],
) -> Vec<(u32, u16)> {
    let mut out = Vec::with_capacity(prime_exps.len() + a_indices.len() + 1);
    if sign_bit {
        out.push((0, 1));
    }
    // Merge sorted prime_exps and sorted a_indices (each mapped to (idx + 1, 1))
    let mut i = 0;
    let mut j = 0;
    while i < prime_exps.len() && j < a_indices.len() {
        let pe = prime_exps[i];
        let ai = (a_indices[j] + 1) as u32;
        if pe.0 < ai {
            out.push(pe);
            i += 1;
        } else if pe.0 > ai {
            out.push((ai, 1));
            j += 1;
        } else {
            out.push((pe.0, pe.1 + 1));
            i += 1;
            j += 1;
        }
    }
    out.extend_from_slice(&prime_exps[i..]);
    for &idx in &a_indices[j..] {
        out.push(((idx + 1) as u32, 1));
    }
    out
}

/// Merge two sorted sparse exponent vectors by summing exponents.
fn merge_exponents(a: &[(u32, u16)], b: &[(u32, u16)]) -> Vec<(u32, u16)> {
    let mut out = Vec::with_capacity(a.len() + b.len());
    let mut i = 0;
    let mut j = 0;
    while i < a.len() && j < b.len() {
        if a[i].0 < b[j].0 {
            out.push(a[i]);
            i += 1;
        } else if a[i].0 > b[j].0 {
            out.push(b[j]);
            j += 1;
        } else {
            out.push((a[i].0, a[i].1 + b[j].1));
            i += 1;
            j += 1;
        }
    }
    out.extend_from_slice(&a[i..]);
    out.extend_from_slice(&b[j..]);
    out
}

/// Convert sparse exponents to bit-packed parity vector of length ceil(fb_size / 64).
fn parity_bits(exps: &[(u32, u16)], words: usize) -> Vec<u64> {
    let mut mask = vec![0u64; words];
    for &(idx, e) in exps {
        if (e & 1) != 0 {
            let i = idx as usize;
            mask[i >> 6] |= 1u64 << (i & 63);
        }
    }
    mask
}

/// Stage 6: compute (X, Y) with X^2 ≡ Y^2 (mod N) for a dependency bitset over relations.
fn square_pair(
    n: &BigUint,
    primes: &[u64],
    relations: &[Relation],
    dep: &[u64],
) -> (BigUint, BigUint) {
    let mut x = BigUint::one();
    let mut y = BigUint::one();
    let mut totals = vec![0u32; primes.len() + 1];

    for (w, &word) in dep.iter().enumerate() {
        let mut bits = word;
        let base = w << 6;
        while bits != 0 {
            let tz = bits.trailing_zeros() as usize;
            let j = base + tz;
            let rel = &relations[j];
            x = (&x * &rel.k) % n;
            if rel.cofactor != 1 {
                y = (&y * rel.cofactor) % n;
            }
            for &(idx, e) in &rel.exponents {
                totals[idx as usize] += e as u32;
            }
            bits &= bits - 1;
        }
    }

    for (k, &p) in primes.iter().enumerate() {
        let t = totals[k + 1];
        if t > 0 {
            let half = t >> 1;
            if half == 1 {
                y = (&y * p) % n;
            } else {
                let factor = BigUint::from(p).modpow(&BigUint::from(half), n);
                y = (&y * &factor) % n;
            }
        }
    }
    (x, y)
}

/// Stage 7: extract non-trivial divisor from (X, Y).
fn split(n: &BigUint, x: &BigUint, y: &BigUint) -> Option<BigUint> {
    let one = BigUint::one();
    let diff = if x >= y { x - y } else { y - x };
    let d1 = gcd_biguint(&diff, n);
    if d1 != one && d1 != *n {
        return Some(d1);
    }
    let sum = x + y;
    let d2 = gcd_biguint(&sum, n);
    if d2 != one && d2 != *n {
        return Some(d2);
    }
    None
}

/// Test a new basis dependency, then its weight-1 and weight-2 XOR combinations with earlier ones.
fn test_dependency(
    n: &BigUint,
    primes: &[u64],
    relations: &[Relation],
    dep: Vec<u64>,
    earlier: &mut Vec<Vec<u64>>,
    prof: &mut Profile,
) -> Option<BigUint> {
    let mut candidates = Vec::new();
    candidates.push(dep.clone());
    let len = earlier.len();

    // weight = 1
    let w1_lim = len.min(MAX_COMBINATIONS_PER_DEPENDENCY);
    for i in 0..w1_lim {
        candidates.push(xor_vecs(&dep, &earlier[i]));
    }
    // weight = 2 (MAX_COMBINATION_WEIGHT = 3 -> weights 1, 2)
    if MAX_COMBINATION_WEIGHT >= 3 && len >= 2 {
        let mut taken = 0usize;
        'w2: for i in 0..len {
            let vi = xor_vecs(&dep, &earlier[i]);
            for j in (i + 1)..len {
                candidates.push(xor_vecs(&vi, &earlier[j]));
                taken += 1;
                if taken >= MAX_COMBINATIONS_PER_DEPENDENCY {
                    break 'w2;
                }
            }
        }
    }

    earlier.push(dep);

    for v in &candidates {
        prof.deps_tried += 1;
        let (x, y) = square_pair(n, primes, relations, v);
        if let Some(d) = split(n, &x, &y) {
            return Some(d);
        }
    }
    None
}

/// Contini SIQS initialization for one A = prod(primes[idx] for idx in a_indices).
fn init_a_polynomial(
    m: usize,
    primes: &[u64],
    roots: &[u64],
    a_indices: &[usize],
    soln1: &mut [i32],
    soln2: &mut [i32],
    b_ainv: &mut [Vec<i32>],
) -> (BigUint, BigInt, Vec<BigUint>) {
    let s = a_indices.len();
    let mut a = BigUint::one();
    for &idx in a_indices {
        a *= primes[idx];
    }

    let mut b_list = Vec::with_capacity(s);
    let mut b_uint = BigUint::zero();
    for &idx in a_indices {
        let q = primes[idx];
        let t_q = roots[idx];
        let a_l = &a / q;
        let a_l_mod_q = (&a_l % q).to_u64().unwrap();
        let inv = mod_inverse_u64(a_l_mod_q, q);
        let mut gamma = ((t_q as u128 * inv as u128) % q as u128) as u64;
        if gamma > q / 2 {
            gamma = q - gamma;
        }
        let b_l = &a_l * gamma;
        b_uint += &b_l;
        b_list.push(b_l);
    }

    let num_primes = primes.len();
    let b_odd = b_uint.is_odd() as usize;
    let m_i = m as i128;

    let mut a_pos = 0usize;
    for k in 0..num_primes {
        if a_pos < s && a_indices[a_pos] == k {
            soln1[k] = -1;
            soln2[k] = -1;
            a_pos += 1;
            continue;
        }
        let p = primes[k];
        if p == 2 {
            let r = ((1 + m + b_odd) & 1) as i32;
            soln1[k] = r;
            soln2[k] = r;
            continue;
        }
        let a_mod_p = (&a % p).to_u64().unwrap();
        let a_inv = mod_inverse_u64(a_mod_p, p) as i128;
        let t_p = roots[k] as i128;
        let b_mod = (&b_uint % p).to_u64().unwrap() as i128;
        let p_i = p as i128;
        soln1[k] = (a_inv * (t_p - b_mod) + m_i).rem_euclid(p_i) as i32;
        soln2[k] = (a_inv * (-t_p - b_mod) + m_i).rem_euclid(p_i) as i32;
        for l in 1..s {
            let bl_mod = (&b_list[l] % p).to_u64().unwrap() as i128;
            b_ainv[l][k] = ((2 * bl_mod * a_inv) % p_i) as i32;
        }
    }

    (a, BigInt::from(b_uint), b_list)
}

#[inline]
fn bigint_mod_biguint(val: &BigInt, n: &BigUint, n_int: &BigInt) -> BigUint {
    let mut r = val % n_int;
    if r.is_negative() {
        r += n_int;
    }
    let (_, mag) = r.into_parts();
    debug_assert!(mag < *n);
    mag
}

#[inline]
fn i128_mod_biguint(val: i128, n: &BigUint) -> BigUint {
    if val >= 0 {
        BigUint::from(val as u128) % n
    } else {
        let mag = BigUint::from(val.unsigned_abs()) % n;
        if mag.is_zero() {
            mag
        } else {
            n - mag
        }
    }
}

#[allow(clippy::too_many_arguments)]
fn process_poly_hits(
    n: &BigUint,
    n_int: &BigInt,
    a: &BigUint,
    a_int: &BigInt,
    b: &BigInt,
    c: &BigInt,
    m: usize,
    a_indices: &[usize],
    hits: &[usize],
    primes: &[u64],
    limit: u64,
    parity_words: usize,
    hubs: &mut HashMap<u64, Relation>,
    seen_lhs: &mut HashSet<BigUint>,
    relations: &mut Vec<Relation>,
    basis: &mut IncrementalBasis,
    dependencies: &mut Vec<Vec<u64>>,
    exp_scratch: &mut Vec<(u32, u16)>,
    prof: &mut Profile,
) -> Option<BigUint> {
    // Fast i128 path when A, B, C are guaranteed not to overflow i128 for x in [-m, m].
    let fast_i128 = a.bits() <= 90 && b.bits() <= 105 && c.bits() <= 124;
    let (a_128, b_128, two_b_128, c_128) = if fast_i128 {
        let a1 = a.to_u128().unwrap() as i128;
        let b1 = b.to_i128().unwrap();
        let c1 = c.to_i128().unwrap();
        (a1, b1, b1 << 1, c1)
    } else {
        (0, 0, 0, 0)
    };
    let two_b_big = if fast_i128 { None } else { Some(b << 1) };

    for &i in hits {
        let t0 = Instant::now();
        let x_i64 = (i as i64) - (m as i64);

        let (sign_bit, cof) = if fast_i128 {
            let x = x_i64 as i128;
            let q_val = (a_128 * x + two_b_128) * x + c_128;
            if q_val == 0 {
                prof.add(Stage::Sieve, t0);
                continue;
            }
            let sb = q_val < 0;
            let q_abs = q_val.unsigned_abs();
            match try_factor_u128(q_abs, primes, limit, exp_scratch) {
                Some(c_val) => (sb, c_val),
                None => {
                    prof.add(Stage::Sieve, t0);
                    continue;
                }
            }
        } else {
            let x_big = BigInt::from(x_i64);
            let q_val: BigInt = (a_int * &x_big + two_b_big.as_ref().unwrap()) * &x_big + c;
            if q_val.is_zero() {
                prof.add(Stage::Sieve, t0);
                continue;
            }
            let sb = q_val.sign() == Sign::Minus;
            let (_, q_abs) = q_val.into_parts();
            match try_factor_biguint(q_abs, primes, limit, exp_scratch) {
                Some(c_val) => (sb, c_val),
                None => {
                    prof.add(Stage::Sieve, t0);
                    continue;
                }
            }
        };

        let lhs = if fast_i128 {
            i128_mod_biguint(a_128 * (x_i64 as i128) + b_128, n)
        } else {
            let val = a_int * x_i64 + b;
            bigint_mod_biguint(&val, n, n_int)
        };

        let n_minus_lhs = n - &lhs;
        let canon = if lhs <= n_minus_lhs {
            lhs.clone()
        } else {
            n_minus_lhs
        };
        if !seen_lhs.insert(canon) {
            prof.add(Stage::Sieve, t0);
            continue;
        }

        let full_exps = build_full_exponents(sign_bit, exp_scratch, a_indices);

        let rel = if cof == 1 {
            Relation {
                k: lhs,
                exponents: full_exps,
                cofactor: 1,
            }
        } else {
            prof.partial_relations += 1;
            if let Some(hub) = hubs.get(&cof) {
                let combined = Relation {
                    k: (&hub.k * &lhs) % n,
                    exponents: merge_exponents(&hub.exponents, &full_exps),
                    cofactor: cof,
                };
                prof.combined_relations += 1;
                combined
            } else {
                hubs.insert(
                    cof,
                    Relation {
                        k: lhs,
                        exponents: full_exps,
                        cofactor: cof,
                    },
                );
                prof.add(Stage::Sieve, t0);
                continue;
            }
        };

        let parity = parity_bits(&rel.exponents, parity_words);
        relations.push(rel);
        prof.relations = relations.len();
        prof.add(Stage::Sieve, t0);

        let t0 = Instant::now();
        let dep = basis.add(parity);
        prof.add(Stage::Gf2, t0);

        if let Some(dep_vec) = dep {
            let t0 = Instant::now();
            let d = test_dependency(n, primes, relations, dep_vec, dependencies, prof);
            prof.add(Stage::Extract, t0);
            if d.is_some() {
                return d;
            }
        }
    }
    None
}

fn attempt(
    n: &BigUint,
    bound: u64,
    params: &SieveParams,
    prof: &mut Profile,
) -> Result<Option<BigUint>, BigUint> {
    prof.begin_attempt(bound);
    let m = params.half_width;
    let length = 2 * m + 1;
    let q_ref = (isqrt(&(n >> 1)) * BigUint::from(m as u64)).max(BigUint::one());
    let log2_q_ref = (q_ref.bits() as i32) - 1;
    let scale = log_scale_for(log2_q_ref);

    let t0 = Instant::now();
    let fb_res = build_factor_base(n, bound);
    let (primes, roots) = match fb_res {
        Ok(pair) => {
            if pair.0.is_empty() {
                prof.add(Stage::FactorBase, t0);
                return Ok(None);
            }
            pair
        }
        Err(divisor) => {
            prof.add(Stage::FactorBase, t0);
            return Err(divisor);
        }
    };
    let logs = scaled_logs(&primes, scale);
    prof.add(Stage::FactorBase, t0);

    let fb_size = primes.len() + 1; // index 0 = -1, 1..=len = primes
    prof.fb_size = fb_size;
    let parity_words = (fb_size + 63) >> 6;

    let slack = EXTRA_SLACK_BITS + SLACK_FACTOR * (bound as f64).log2();
    let extra_units = lp_slack_units(bound, scale, params.lp_multiplier);
    let threshold = (((log2_q_ref as f64) - slack) * (scale as f64)).ceil() as i32 - extra_units;

    let base_budget = (1u64 << SIEVE_BUDGET_SHIFT) * ((fb_size + 16) as u64);
    let max_budget = base_budget * params.max_sieve_extensions;
    let limit = lp_bound_with(bound, params.lp_multiplier);
    let mut basis = IncrementalBasis::new(fb_size);
    let mut relations: Vec<Relation> = Vec::with_capacity(fb_size + 64);
    let mut dependencies: Vec<Vec<u64>> = Vec::new();
    let mut hubs: HashMap<u64, Relation> = HashMap::new();
    let mut seen_lhs: HashSet<BigUint> = HashSet::new();
    let mut acc = vec![0u8; length];
    let mut hits: Vec<usize> = Vec::with_capacity(1024);
    let mut exp_scratch: Vec<(u32, u16)> = Vec::with_capacity(32);

    let n_int = BigInt::from(n.clone());
    let a_target = isqrt(&(n << 1)) / BigUint::from(m as u64);
    let (s, lo_idx, hi_idx) = choose_s(&primes, &a_target);

    if s == 0 {
        // Small-N fallback: single centered polynomial A = 1, B = isqrt(N), C = B^2 - N
        let b_u = isqrt(n);
        let b = BigInt::from(b_u.clone());
        let c = &b * &b - &n_int;
        let b_odd = b_u.is_odd() as usize;
        let m_i = m as i128;
        let mut soln1 = vec![0i32; primes.len()];
        let mut soln2 = vec![0i32; primes.len()];
        for (k, &p) in primes.iter().enumerate() {
            if p == 2 {
                let r = ((1 + m + b_odd) & 1) as i32;
                soln1[k] = r;
                soln2[k] = r;
            } else {
                let p_i = p as i128;
                let b_mod = (&b_u % p).to_u64().unwrap() as i128;
                let t_p = roots[k] as i128;
                soln1[k] = (t_p - b_mod + m_i).rem_euclid(p_i) as i32;
                soln2[k] = (-t_p - b_mod + m_i).rem_euclid(p_i) as i32;
            }
        }
        let t0 = Instant::now();
        sieve_poly(&mut acc, &mut hits, &primes, &logs, &soln1, &soln2, threshold, 0);
        prof.polys += 1;
        prof.add(Stage::Sieve, t0);
        let one_u = BigUint::one();
        let one_i = BigInt::one();
        return Ok(process_poly_hits(
            n,
            &n_int,
            &one_u,
            &one_i,
            &b,
            &c,
            m,
            &[],
            &hits,
            &primes,
            limit,
            parity_words,
            &mut hubs,
            &mut seen_lhs,
            &mut relations,
            &mut basis,
            &mut dependencies,
            &mut exp_scratch,
            prof,
        ));
    }

    let start_k = sieve_start_index(&primes, bound, s);
    let upd_start = start_k.max(1);
    let mut candidates_sieved = 0u64;
    let num_b = 1usize << (s - 1);
    let num_primes = primes.len();

    let mut soln1 = vec![-1i32; num_primes];
    let mut soln2 = vec![-1i32; num_primes];
    let mut b_ainv = vec![vec![0i32; num_primes]; s];

    for a_indices in ATupleIter::new(&primes, &a_target, s, lo_idx, hi_idx) {
        if candidates_sieved >= max_budget {
            break;
        }
        let t0 = Instant::now();
        let (a, mut b, b_list) = init_a_polynomial(
            m,
            &primes,
            &roots,
            &a_indices,
            &mut soln1,
            &mut soln2,
            &mut b_ainv,
        );
        let a_int = BigInt::from(a.clone());
        let two_b_list: Vec<BigInt> = b_list.iter().map(|bl| BigInt::from(bl << 1)).collect();
        prof.add(Stage::Sieve, t0);

        for poly_idx in 0..num_b {
            if candidates_sieved >= max_budget {
                break;
            }
            if poly_idx > 0 {
                let t0 = Instant::now();
                let nu = (poly_idx.trailing_zeros() as usize) + 1;
                let delta_row = &b_ainv[nu];
                if ((poly_idx >> nu) & 1) == 0 {
                    b -= &two_b_list[nu];
                    for k in upd_start..num_primes {
                        let r1 = soln1[k];
                        if r1 < 0 {
                            continue;
                        }
                        let p = primes[k] as i32;
                        let d = delta_row[k];
                        let mut nr1 = r1 + d;
                        if nr1 >= p {
                            nr1 -= p;
                        }
                        soln1[k] = nr1;
                        let mut nr2 = soln2[k] + d;
                        if nr2 >= p {
                            nr2 -= p;
                        }
                        soln2[k] = nr2;
                    }
                } else {
                    b += &two_b_list[nu];
                    for k in upd_start..num_primes {
                        let r1 = soln1[k];
                        if r1 < 0 {
                            continue;
                        }
                        let p = primes[k] as i32;
                        let d = delta_row[k];
                        let mut nr1 = r1 - d;
                        if nr1 < 0 {
                            nr1 += p;
                        }
                        soln1[k] = nr1;
                        let mut nr2 = soln2[k] - d;
                        if nr2 < 0 {
                            nr2 += p;
                        }
                        soln2[k] = nr2;
                    }
                }
                prof.add(Stage::Sieve, t0);
            }

            let c = (&b * &b - &n_int) / &a_int;
            let t0 = Instant::now();
            sieve_poly(
                &mut acc,
                &mut hits,
                &primes,
                &logs,
                &soln1,
                &soln2,
                threshold,
                start_k,
            );
            prof.polys += 1;
            candidates_sieved += length as u64;
            prof.add(Stage::Sieve, t0);

            if let Some(d) = process_poly_hits(
                n,
                &n_int,
                &a,
                &a_int,
                &b,
                &c,
                m,
                &a_indices,
                &hits,
                &primes,
                limit,
                parity_words,
                &mut hubs,
                &mut seen_lhs,
                &mut relations,
                &mut basis,
                &mut dependencies,
                &mut exp_scratch,
                prof,
            ) {
                return Ok(Some(d));
            }
        }
    }

    Ok(None)
}

/// Return a non-trivial divisor of an odd, non-square composite n (guards already applied).
pub fn sieve_factor(
    n: &BigUint,
    initial_bound: Option<u64>,
    prof: &mut Profile,
) -> Result<BigUint, QspError> {
    let params = sieve_params(n);
    let mut b = initial_bound.unwrap_or(params.bound);
    for _ in 0..MAX_BOUND_DOUBLINGS {
        match attempt(n, b, &params, prof) {
            Err(divisor) => return Ok(divisor),
            Ok(Some(d)) => return Ok(d),
            Ok(None) => b *= 2,
        }
    }
    Err(QspError::FactorizationFailed(format!(
        "no dependency produced a non-trivial factor of N={}",
        n
    )))
}
