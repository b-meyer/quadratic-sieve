use num_bigint::BigUint;
use qsp::cli::{run_batch, solve_json, EXIT_INVALID, EXIT_OK, VERSION_STR};
use qsp::gf2::{xor_vecs, IncrementalBasis};
use qsp::intmath::{
    biguint_ln, is_perfect_square, is_probable_prime, isqrt, mod_inverse_u64, primes_upto,
    smallest_small_factor, sqrt_mod_prime,
};
use qsp::profile::Profile;
use qsp::sieve::{
    build_factor_base, choose_s, int_nth_root, log_scale_for, lp_bound, prime_bound, scaled_logs,
    sieve_half_width, sieve_start_index, LOG_SCALE, LOG_SCALE_FALLBACK_BITS, LP_MULTIPLIER,
    SIEVE_SKIP_MAX, SIEVE_SKIP_MIN_BOUND,
};
use qsp::{factor, factor_with_profile, QspError};

fn bu(s: &str) -> BigUint {
    BigUint::parse_bytes(s.as_bytes(), 10).unwrap()
}

// --- Guards & Input Validation -----------------------------------------------

#[test]
fn guards_reject_invalid_inputs() {
    for &n in &[0u64, 1] {
        let err = factor(&BigUint::from(n)).unwrap_err();
        assert!(matches!(err, QspError::InvalidInput(_)));
    }
}

#[test]
fn guards_identify_primes() {
    for &s in &[
        "2",
        "3",
        "5",
        "97",
        "7919",
        "1000003",
        "2305843009213693951",
        "618970019642690137449562111",
    ] {
        let n = bu(s);
        let mut prof = Profile::new();
        let res = factor_with_profile(&n, &mut prof).unwrap();
        assert!(res.is_trivial());
        assert_eq!(res.p, BigUint::from(1u64));
        assert_eq!(res.q, n);
        assert_eq!(prof.bound, 0);
        assert_eq!(prof.polys, 0);
    }
}

#[test]
fn guards_handle_even_composites() {
    for &n in &[4u64, 6, 100, 1_000_000] {
        let bn = BigUint::from(n);
        let res = factor(&bn).unwrap();
        assert!(!res.is_trivial());
        assert_eq!(&res.p * &res.q, bn);
        assert_eq!(res.p, BigUint::from(2u64));
    }
}

#[test]
fn guards_handle_small_odd_factors() {
    for &(n, expected_small) in &[(15u64, 3u64), (21, 3), (35, 5), (77, 7), (143, 11), (221, 13), (2743, 13)] {
        let bn = BigUint::from(n);
        let res = factor(&bn).unwrap();
        assert_eq!(res.p, BigUint::from(expected_small));
        assert_eq!(&res.p * &res.q, bn);
    }
}

#[test]
fn guards_handle_perfect_squares() {
    for &(root, expected) in &[(3u64, 9u64), (5, 25), (101, 10201), (1_000_003, 1_000_006_000_009)] {
        let bn = BigUint::from(expected);
        let res = factor(&bn).unwrap();
        assert_eq!(&res.p * &res.q, bn);
        if root >= 100 {
            assert_eq!(res.p, BigUint::from(root));
            assert_eq!(res.q, BigUint::from(root));
        }
    }
}

// --- Math Helpers ------------------------------------------------------------

#[test]
fn intmath_isqrt_and_squares() {
    for &x in &[0u64, 1, 2, 3, 4, 8, 9, 15, 16, 10_000, 999_999] {
        let bx = BigUint::from(x);
        let r = isqrt(&bx);
        assert!(&r * &r <= bx);
        let r1 = &r + 1u64;
        assert!(&r1 * &r1 > bx);
    }
    assert!(is_perfect_square(&bu("1000006000009")));
    assert!(!is_perfect_square(&bu("1000006000010")));
}

#[test]
fn intmath_primality_and_small_factors() {
    assert!(!is_probable_prime(&bu("0")));
    assert!(!is_probable_prime(&bu("1")));
    assert!(is_probable_prime(&bu("2")));
    assert!(is_probable_prime(&bu("104729")));
    assert!(!is_probable_prime(&bu("561"))); // Carmichael
    assert!(!is_probable_prime(&bu("341550071728321"))); // strong pseudoprime to first 7 bases
    assert_eq!(smallest_small_factor(&bu("97")), None);
    assert_eq!(smallest_small_factor(&bu("9409")), Some(97));
    assert_eq!(smallest_small_factor(&bu("10403")), None); // 101 * 103
}

#[test]
fn intmath_primes_and_tonelli_shanks() {
    let ps = primes_upto(30);
    assert_eq!(ps, vec![2, 3, 5, 7, 11, 13, 17, 19, 23, 29]);
    assert_eq!(primes_upto(1), Vec::<u64>::new());

    for &p in &[3u64, 5, 7, 11, 13, 17, 29, 41, 97, 1009] {
        for a in 0..p {
            if let Some(r) = sqrt_mod_prime(a, p) {
                assert_eq!((r * r) % p, a % p);
            }
        }
    }
    assert_eq!((mod_inverse_u64(3, 11) * 3) % 11, 1);
    assert_eq!((mod_inverse_u64(17, 1009) * 17) % 1009, 1);
}

#[test]
fn intmath_biguint_ln_accuracy() {
    let small = bu("1000000000000");
    assert!((biguint_ln(&small) - (1e12f64).ln()).abs() < 1e-12);
    // > 1024 bits (beyond f64::MAX)
    let huge = BigUint::from(1u64) << 1200u32;
    let expected = 1200.0 * std::f64::consts::LN_2;
    assert!((biguint_ln(&huge) - expected).abs() < 1e-9);
}

// --- SIQS & Phase 3 Helpers --------------------------------------------------

#[test]
fn sieve_parameters_and_nth_root() {
    assert_eq!(prime_bound(&bu("10403")), 50); // 5 digits -> 30 + (90*2)/9 = 50
    assert_eq!(sieve_half_width(&bu("10403")), 2048);
    assert_eq!(sieve_half_width(&(BigUint::from(1u64) << 50u32)), 4096); // 16 digits
    assert_eq!(sieve_half_width(&(BigUint::from(1u64) << 80u32)), 8192); // 25 digits
    assert_eq!(sieve_half_width(&(BigUint::from(1u64) << 110u32)), 16384); // 34 digits
    assert_eq!(sieve_half_width(&(BigUint::from(1u64) << 130u32)), 32768); // 40 digits
    assert_eq!(sieve_half_width(&(BigUint::from(1u64) << 160u32)), 65536); // 49 digits

    assert_eq!(int_nth_root(&bu("1000"), 3), bu("10"));
    assert_eq!(int_nth_root(&bu("999"), 3), bu("9"));
    assert_eq!(int_nth_root(&bu("65536"), 4), bu("16"));
}

#[test]
fn phase3_byte_sieve_scale_and_skip() {
    assert_eq!(log_scale_for(50), LOG_SCALE);
    assert_eq!(log_scale_for(LOG_SCALE_FALLBACK_BITS - 1), LOG_SCALE);
    assert_eq!(log_scale_for(LOG_SCALE_FALLBACK_BITS), 1);
    assert_eq!(log_scale_for(200), 1);

    // Overflow safety: max log_p at scale=1 for p <= 10^6 is ~20, and sum <= log2(q_ref) <= 255
    let logs2 = scaled_logs(&[2, 3, 5, 7, 11], 2);
    assert_eq!(logs2, vec![2, 3, 5, 6, 7]);
    let logs1 = scaled_logs(&[2, 3, 5, 7, 11], 1);
    assert_eq!(logs1, vec![1, 2, 2, 3, 3]);

    let fb = primes_upto(100);
    assert_eq!(sieve_start_index(&fb, 1000, 0), 0); // s == 0 never skips
    assert_eq!(sieve_start_index(&fb, SIEVE_SKIP_MIN_BOUND - 1, 3), 0); // B < 500 never skips
    let start = sieve_start_index(&fb, SIEVE_SKIP_MIN_BOUND, 3);
    assert!(fb[start] > SIEVE_SKIP_MAX);
    assert!(fb[start - 1] <= SIEVE_SKIP_MAX);

    assert_eq!(lp_bound(10), 100); // min(100, 300)
    assert_eq!(lp_bound(100), 100 * LP_MULTIPLIER);
}

#[test]
fn factor_base_detects_direct_divisor() {
    // 101 * 103 = 10403; bound = 110 includes 101
    let res = build_factor_base(&bu("10403"), 110);
    assert_eq!(res, Err(bu("101")));
}

#[test]
fn choose_s_fallback_and_multi_prime() {
    let primes = primes_upto(500);
    let (s_small, _, _) = choose_s(&primes, &bu("5"));
    assert_eq!(s_small, 0);
    let (s_med, lo, hi) = choose_s(&primes, &bu("10000000"));
    assert!(s_med >= 2);
    assert!(primes[lo] >= 31);
    assert_eq!(hi, primes.len() - 1);
}

// --- GF(2) Incremental Basis -------------------------------------------------

#[test]
fn gf2_incremental_basis_finds_dependency() {
    let mut basis = IncrementalBasis::new(8);
    assert!(basis.add(vec![0b0101]).is_none());
    assert!(basis.add(vec![0b0011]).is_none());
    assert_eq!(basis.rank, 2);
    // 0b0110 = 0b0101 ^ 0b0011 -> dependency over relations {0, 1, 2} = 0b111
    let dep = basis.add(vec![0b0110]).unwrap();
    assert_eq!(dep, vec![0b111]);
    // Zero-parity relation (already a perfect square) is immediately a dependency on itself
    let zero_dep = basis.add(vec![0]).unwrap();
    assert_eq!(zero_dep, vec![0b1000]);
    assert_eq!(xor_vecs(&[0b1010], &[0b1100]), vec![0b0110]);
}

// --- End-to-End SIQS + 1LP Factorizations ------------------------------------

#[test]
fn factor_semiprimes_small_medium_and_large() {
    let cases = [
        // s == 0 small-N fallback
        ("10403", "101", "103"),
        ("14351", "113", "127"),
        ("1022117", "1009", "1013"),
        ("100160063", "10007", "10009"),
        // multi-prime SIQS
        ("100010280019171", "10000019", "10001009"),
        ("100010000300019000209", "10000000019", "10001000011"),
        // 30d semiprime (exercises Phase 3 small-prime skipping & 1LP)
        ("10000000000009800000000002077", "100000000000031", "100000000000067"),
    ];
    for &(n_str, p_str, q_str) in &cases {
        let n = bu(n_str);
        let mut prof = Profile::new();
        let res = factor_with_profile(&n, &mut prof).unwrap();
        assert!(!res.is_trivial());
        assert_eq!(&res.p * &res.q, n);
        let mut got = vec![res.p.to_string(), res.q.to_string()];
        got.sort();
        let mut exp = vec![p_str.to_string(), q_str.to_string()];
        exp.sort();
        assert_eq!(got, exp, "failed for N={}", n_str);
        assert!(prof.polys >= 1);
    }
}

#[test]
fn factor_30d_exercises_1lp_and_multi_poly() {
    // 100000000000031 * 100000000000067 = 10000000000009800000000002077 (30d semiprime)
    let n = bu("10000000000009800000000002077");
    let mut prof = Profile::new();
    let res = factor_with_profile(&n, &mut prof).unwrap();
    assert_eq!(&res.p * &res.q, n);
    assert!(prof.bound >= SIEVE_SKIP_MIN_BOUND);
    assert!(prof.polys >= 1);
    assert!(prof.partial_relations > 0);
}

// --- CLI JSON Contract -------------------------------------------------------

#[test]
fn cli_json_contract_and_batch() {
    assert!(VERSION_STR.contains("rustc"));

    let (j_ok, code_ok) = solve_json("10403");
    assert_eq!(code_ok, EXIT_OK);
    assert!(j_ok.contains("\"status\": \"factored\""));
    assert!(j_ok.contains("\"partial_relations\":"));
    assert!(j_ok.contains("\"combined_relations\":"));
    assert!(j_ok.contains("\"polys\":"));

    let (j_prime, code_prime) = solve_json("7919");
    assert_eq!(code_prime, EXIT_OK);
    assert!(j_prime.contains("\"status\": \"prime\""));
    assert!(j_prime.contains("\"p\": \"1\""));

    for bad in ["0", "1", "-7", "abc", "12.5", "1e3", "", "   "] {
        let (j_bad, code_bad) = solve_json(bad);
        assert_eq!(code_bad, EXIT_INVALID, "expected EXIT_INVALID for {:?}", bad);
        assert!(j_bad.contains("\"status\": \"invalid\""));
    }

    let input = b"\n15\n\n7919\nabc\n10403\n";
    let mut output = Vec::new();
    let code = run_batch(&input[..], &mut output);
    assert_eq!(code, EXIT_OK);
    let out_str = String::from_utf8(output).unwrap();
    let lines: Vec<&str> = out_str.lines().collect();
    assert_eq!(lines.len(), 4);
    assert!(lines[0].contains("\"status\": \"factored\""));
    assert!(lines[1].contains("\"status\": \"prime\""));
    assert!(lines[2].contains("\"status\": \"invalid\""));
    assert!(lines[3].contains("\"status\": \"factored\""));
}
