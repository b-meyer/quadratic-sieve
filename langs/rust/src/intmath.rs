//! Integer math helpers for Spec v3: guards, Miller-Rabin, Tonelli-Shanks, primes.

use num_bigint::BigUint;
use num_integer::Integer;
use num_traits::{One, ToPrimitive, Zero};

/// Spec v2/v3 guard 3: trial division by every prime below this bound.
pub const TRIAL_DIVISION_BOUND: u64 = 100;

/// Primes below 100.
pub const SMALL_PRIMES: &[u64] = &[
    2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37, 41, 43, 47, 53, 59, 61, 67, 71, 73, 79, 83, 89, 97,
];

/// First 13 primes: deterministic Miller-Rabin for n < 3.317e24, strong probable prime above.
const MILLER_RABIN_BASES: &[u64] = &[2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37, 41];

/// Floor integer square root.
#[inline]
pub fn isqrt(n: &BigUint) -> BigUint {
    n.sqrt()
}

/// True when `n` is a perfect square.
pub fn is_perfect_square(n: &BigUint) -> bool {
    let r = n.sqrt();
    &r * &r == *n
}

/// Natural logarithm of a positive BigUint with full f64 precision.
pub fn biguint_ln(n: &BigUint) -> f64 {
    let bits = n.bits();
    if bits <= 1020 {
        if let Some(f) = n.to_f64() {
            if f.is_finite() && f > 0.0 {
                return f.ln();
            }
        }
    }
    let shift = bits - 64;
    let top: BigUint = n >> shift;
    let top_f = top.to_f64().unwrap();
    top_f.ln() + (shift as f64) * std::f64::consts::LN_2
}

#[inline]
fn mul_mod_u64(a: u64, b: u64, m: u64) -> u64 {
    ((a as u128 * b as u128) % m as u128) as u64
}

#[inline]
pub fn pow_mod_u64(mut base: u64, mut exp: u64, m: u64) -> u64 {
    let mut res = 1u64;
    base %= m;
    while exp > 0 {
        if (exp & 1) == 1 {
            res = mul_mod_u64(res, base, m);
        }
        base = mul_mod_u64(base, base, m);
        exp >>= 1;
    }
    res
}

/// Miller-Rabin primality test (u64 fast path).
pub fn is_probable_prime_u64(n: u64) -> bool {
    if n < 2 {
        return false;
    }
    for &p in MILLER_RABIN_BASES {
        if n % p == 0 {
            return n == p;
        }
    }
    let mut d = n - 1;
    let s = d.trailing_zeros();
    d >>= s;
    let n_minus_1 = n - 1;
    'outer: for &a in MILLER_RABIN_BASES {
        let mut x = pow_mod_u64(a, d, n);
        if x == 1 || x == n_minus_1 {
            continue;
        }
        for _ in 1..s {
            x = mul_mod_u64(x, x, n);
            if x == n_minus_1 {
                continue 'outer;
            }
        }
        return false;
    }
    true
}

/// Miller-Rabin primality test for arbitrary-precision BigUint.
pub fn is_probable_prime(n: &BigUint) -> bool {
    if let Some(u) = n.to_u64() {
        return is_probable_prime_u64(u);
    }
    let one = BigUint::one();
    if *n <= one {
        return false;
    }
    for &p in MILLER_RABIN_BASES {
        let bp = BigUint::from(p);
        if (n % &bp).is_zero() {
            return *n == bp;
        }
    }
    let n_minus_1 = n - &one;
    let s = n_minus_1.trailing_zeros().unwrap_or(0);
    let d = &n_minus_1 >> s;

    'outer: for &a in MILLER_RABIN_BASES {
        let ba = BigUint::from(a);
        let mut x = ba.modpow(&d, n);
        if x == one || x == n_minus_1 {
            continue;
        }
        for _ in 1..s {
            x = (&x * &x) % n;
            if x == n_minus_1 {
                continue 'outer;
            }
        }
        return false;
    }
    true
}

/// Smallest prime p < 100 with p < n dividing n, or None.
pub fn smallest_small_factor(n: &BigUint) -> Option<u64> {
    if let Some(u) = n.to_u64() {
        for &p in SMALL_PRIMES {
            if p >= u {
                return None;
            }
            if u % p == 0 {
                return Some(p);
            }
        }
        return None;
    }
    for &p in SMALL_PRIMES {
        if (n % p).is_zero() {
            return Some(p);
        }
    }
    None
}

/// All primes <= limit via Sieve of Eratosthenes.
pub fn primes_upto(limit: u64) -> Vec<u64> {
    if limit < 2 {
        return Vec::new();
    }
    let lim = limit as usize;
    let mut is_prime = vec![true; lim + 1];
    is_prime[0] = false;
    is_prime[1] = false;
    let mut i = 2usize;
    while i * i <= lim {
        if is_prime[i] {
            let mut j = i * i;
            while j <= lim {
                is_prime[j] = false;
                j += i;
            }
        }
        i += 1;
    }
    let mut out = Vec::with_capacity(lim / 8 + 16);
    for (idx, &flag) in is_prime.iter().enumerate() {
        if flag {
            out.push(idx as u64);
        }
    }
    out
}

/// Modular inverse of a modulo m (m > 0, gcd(a, m) == 1).
#[inline]
pub fn mod_inverse_u64(a: u64, m: u64) -> u64 {
    let mut t: i128 = 0;
    let mut new_t: i128 = 1;
    let mut r: i128 = m as i128;
    let mut new_r: i128 = (a % m) as i128;
    while new_r != 0 {
        let q = r / new_r;
        let tmp_t = t - q * new_t;
        t = new_t;
        new_t = tmp_t;
        let tmp_r = r - q * new_r;
        r = new_r;
        new_r = tmp_r;
    }
    if t < 0 {
        (t + m as i128) as u64
    } else {
        t as u64
    }
}

/// Tonelli-Shanks: r with r*r = a (mod p) for odd prime p, or None if a is a non-residue.
pub fn sqrt_mod_prime(a_in: u64, p: u64) -> Option<u64> {
    let a = a_in % p;
    if a == 0 {
        return Some(0);
    }
    if pow_mod_u64(a, (p - 1) >> 1, p) != 1 {
        return None;
    }
    if (p & 3) == 3 {
        return Some(pow_mod_u64(a, (p + 1) >> 2, p));
    }
    let mut q = p - 1;
    let s = q.trailing_zeros();
    q >>= s;

    let mut z = 2u64;
    while pow_mod_u64(z, (p - 1) >> 1, p) != p - 1 {
        z += 1;
    }
    let mut m = s;
    let mut c = pow_mod_u64(z, q, p);
    let mut t = pow_mod_u64(a, q, p);
    let mut r = pow_mod_u64(a, (q + 1) >> 1, p);
    while t != 1 {
        let mut i = 0u32;
        let mut t2 = t;
        while t2 != 1 {
            t2 = mul_mod_u64(t2, t2, p);
            i += 1;
        }
        let b = pow_mod_u64(c, 1u64 << (m - i - 1), p);
        m = i;
        c = mul_mod_u64(b, b, p);
        t = mul_mod_u64(t, c, p);
        r = mul_mod_u64(r, b, p);
    }
    Some(r)
}

/// GCD of two BigUints.
#[inline]
pub fn gcd_biguint(a: &BigUint, b: &BigUint) -> BigUint {
    a.gcd(b)
}
