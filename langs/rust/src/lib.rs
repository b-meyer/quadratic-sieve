//! Quadratic Sieve (Spec v3: SIQS + 1LP + Phase 3 byte sieve) in native Rust.

pub mod cli;
pub mod gf2;
pub mod intmath;
pub mod profile;
pub mod sieve;

use std::fmt;
use std::time::Instant;

use num_bigint::BigUint;
use num_integer::Integer;
use num_traits::One;

use crate::intmath::{is_perfect_square, is_probable_prime, isqrt, smallest_small_factor};
use crate::profile::{Profile, Stage};
use crate::sieve::sieve_factor;

#[derive(Debug, Clone, PartialEq, Eq)]
pub enum QspError {
    InvalidInput(String),
    FactorizationFailed(String),
}

impl fmt::Display for QspError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            QspError::InvalidInput(msg) | QspError::FactorizationFailed(msg) => {
                f.write_str(msg)
            }
        }
    }
}

impl std::error::Error for QspError {}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Factorization {
    pub n: BigUint,
    pub p: BigUint,
    pub q: BigUint,
}

impl Factorization {
    pub fn is_trivial(&self) -> bool {
        self.p.is_one() || self.q.is_one()
    }
}

/// Apply Spec v2/v3 guards in exact order; returns None when N must go on to the sieve.
fn apply_guards(n: &BigUint) -> Option<Factorization> {
    if is_probable_prime(n) {
        return Some(Factorization {
            n: n.clone(),
            p: BigUint::one(),
            q: n.clone(),
        });
    }
    if n.is_even() {
        let two = BigUint::from(2u64);
        return Some(Factorization {
            n: n.clone(),
            q: n / &two,
            p: two,
        });
    }
    if let Some(small) = smallest_small_factor(n) {
        let p = BigUint::from(small);
        return Some(Factorization {
            n: n.clone(),
            q: n / &p,
            p,
        });
    }
    if is_perfect_square(n) {
        let root = isqrt(n);
        return Some(Factorization {
            n: n.clone(),
            p: root.clone(),
            q: root,
        });
    }
    None
}

/// Factor N >= 2 using Spec v3 Quadratic Sieve (guards + SIQS + 1LP + Phase 3 byte sieve).
pub fn factor_with_profile(n: &BigUint, prof: &mut Profile) -> Result<Factorization, QspError> {
    let two = BigUint::from(2u64);
    if *n < two {
        return Err(QspError::InvalidInput(format!(
            "N must be an integer >= 2, got {}",
            n
        )));
    }

    let t0 = Instant::now();
    let guarded = apply_guards(n);
    prof.add(Stage::Guards, t0);
    if let Some(res) = guarded {
        return Ok(res);
    }

    let d = sieve_factor(n, None, prof)?;
    let q = n / &d;
    Ok(Factorization {
        n: n.clone(),
        p: d,
        q,
    })
}

/// Convenience wrapper without an external Profile.
pub fn factor(n: &BigUint) -> Result<Factorization, QspError> {
    let mut prof = Profile::new();
    factor_with_profile(n, &mut prof)
}
