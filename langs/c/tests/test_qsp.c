#define _POSIX_C_SOURCE 200809L
#include "bigint.h"
#include "gf2.h"
#include "intmath.h"
#include "profile.h"
#include "qsp.h"
#include "sieve.h"

#include <assert.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static int g_passed = 0;

#define RUN_TEST(fn) do { fn(); g_passed++; printf("  PASS  %s\n", #fn); } while (0)

static BigUint bu_dec(const char *s) {
    BigUint x;
    bu_init(&x);
    bool ok = bu_from_dec(&x, s, strlen(s));
    assert(ok);
    return x;
}

static void assert_bu_eq_dec(const BigUint *a, const char *expected) {
    char *got = bu_to_dec(a);
    if (strcmp(got, expected) != 0) {
        fprintf(stderr, "MISMATCH: got %s, expected %s\n", got, expected);
        free(got);
        abort();
    }
    free(got);
}

static void test_biguint_basic_and_dec(void) {
    BigUint a = bu_dec("1234567890123456789012345678901234567890");
    BigUint b = bu_dec("9876543210987654321098765432109876543210");
    BigUint sum, diff, prod;
    bu_init(&sum); bu_init(&diff); bu_init(&prod);

    bu_add(&sum, &a, &b);
    assert_bu_eq_dec(&sum, "11111111101111111110111111111011111111100");
    bu_sub(&diff, &b, &a);
    assert_bu_eq_dec(&diff, "8641975320864197532086419753208641975320");
    bu_mul(&prod, &a, &b);
    assert_bu_eq_dec(&prod, "12193263113702179522618503273386678859448712086533622923332237463801111263526900");

    BigUint q, r;
    bu_init(&q); bu_init(&r);
    bu_divmod(&q, &r, &prod, &a);
    assert(bu_cmp(&q, &b) == 0);
    assert(bu_is_zero(&r));

    /* Check heap growth > 512 bits (160+ decimal digits) */
    BigUint big, big2, q2, r2;
    bu_init(&big); bu_init(&big2); bu_init(&q2); bu_init(&r2);
    bu_mul(&big, &prod, &prod);
    assert(big.heap != NULL);
    bu_add_u64(&big2, &big, 123456789ULL);
    bu_divmod(&q2, &r2, &big2, &prod);
    assert(bu_cmp(&q2, &prod) == 0);
    assert(bu_cmp_u64(&r2, 123456789ULL) == 0);

    bu_free(&a); bu_free(&b); bu_free(&sum); bu_free(&diff); bu_free(&prod);
    bu_free(&q); bu_free(&r); bu_free(&big); bu_free(&big2); bu_free(&q2); bu_free(&r2);
}

static void test_biguint_divmod_knuth_edge_cases(void) {
    const char *cases[][2] = {
        { "340282366920938463463374607431768211455", "18446744073709551616" },
        { "6277101735386680763835789423207666416102355444464034512895", "340282366920938463463374607431768211455" },
        { "100000000000000000000000000000000000000000000000000000000000", "9999999999999999999999999999999999999999" },
        { "170141183460469231731687303715884105728", "170141183460469231731687303715884105729" },
        { "170141183460469231731687303715884105729", "170141183460469231731687303715884105729" },
    };
    for (size_t i = 0; i < sizeof(cases) / sizeof(cases[0]); i++) {
        BigUint a = bu_dec(cases[i][0]);
        BigUint b = bu_dec(cases[i][1]);
        BigUint q, r, check, prod;
        bu_init(&q); bu_init(&r); bu_init(&check); bu_init(&prod);
        bu_divmod(&q, &r, &a, &b);
        assert(bu_cmp(&r, &b) < 0);
        bu_mul(&prod, &q, &b);
        bu_add(&check, &prod, &r);
        assert(bu_cmp(&check, &a) == 0);
        bu_free(&a); bu_free(&b); bu_free(&q); bu_free(&r); bu_free(&check); bu_free(&prod);
    }

    /* Crafted Knuth add-back trigger */
    BigUint v, u, q, r, prod, check;
    bu_init(&v); bu_init(&u); bu_init(&q); bu_init(&r); bu_init(&prod); bu_init(&check);
    bu_reserve(&v, 2);
    bu_data(&v)[0] = UINT64_MAX;
    bu_data(&v)[1] = 1ULL << 63;
    v.len = 2;

    bu_reserve(&u, 3);
    bu_data(&u)[0] = 0;
    bu_data(&u)[1] = UINT64_MAX - 1;
    bu_data(&u)[2] = (1ULL << 63) - 1;
    u.len = 3;

    bu_divmod(&q, &r, &u, &v);
    assert(bu_cmp(&r, &v) < 0);
    bu_mul(&prod, &q, &v);
    bu_add(&check, &prod, &r);
    assert(bu_cmp(&check, &u) == 0);
    bu_free(&v); bu_free(&u); bu_free(&q); bu_free(&r); bu_free(&prod); bu_free(&check);
}

static void test_biguint_shifts_and_bitops(void) {
    BigUint a = bu_dec("12345678901234567890123456789");
    BigUint s, back;
    bu_init(&s); bu_init(&back);
    size_t shifts[] = { 0, 1, 7, 63, 64, 65, 130 };
    for (size_t i = 0; i < sizeof(shifts) / sizeof(shifts[0]); i++) {
        bu_shl(&s, &a, shifts[i]);
        bu_shr(&back, &s, shifts[i]);
        assert(bu_cmp(&back, &a) == 0);
        assert(bu_bitlen(&s) == bu_bitlen(&a) + shifts[i]);
    }
    bu_free(&a); bu_free(&s); bu_free(&back);
}

static void test_biguint_isqrt_gcd_modpow(void) {
    BigUint a = bu_dec("10000000000000000000000000000000000000000");
    BigUint r;
    bu_init(&r);
    bu_isqrt(&r, &a);
    assert_bu_eq_dec(&r, "100000000000000000000");

    BigUint am1;
    bu_init(&am1);
    bu_sub_u64(&am1, &a, 1);
    bu_isqrt(&r, &am1);
    assert_bu_eq_dec(&r, "99999999999999999999");

    BigUint g, x = bu_dec("107100000000000000000000000"), y = bu_dec("46200000000000000000000000");
    bu_init(&g);
    bu_gcd(&g, &x, &y);
    assert_bu_eq_dec(&g, "2100000000000000000000000");

    BigUint base, exp, mod, pw;
    bu_init(&base); bu_init(&exp); bu_init(&mod); bu_init(&pw);
    bu_set_u64(&base, 2);
    bu_set_u64(&exp, 100);
    bu_set_u64(&mod, 1000000007ULL);
    bu_mod_pow(&pw, &base, &exp, &mod);
    assert(bu_to_u64(&pw) == 976371285ULL);

    bu_free(&a); bu_free(&am1); bu_free(&r); bu_free(&g); bu_free(&x); bu_free(&y);
    bu_free(&base); bu_free(&exp); bu_free(&mod); bu_free(&pw);
}

static void test_bigint_signed_ops(void) {
    BigInt a, b, s, d, p, q;
    bi_init(&a); bi_init(&b); bi_init(&s); bi_init(&d); bi_init(&p); bi_init(&q);
    bi_set_i64(&a, -1000000000000LL);
    bi_set_i64(&b, 350000000000LL);
    bi_add(&s, &a, &b);
    assert(s.neg && bu_to_u64(&s.mag) == 650000000000ULL);
    bi_sub(&d, &b, &a);
    assert(!d.neg && bu_to_u64(&d.mag) == 1350000000000ULL);
    bi_mul(&p, &a, &b);
    assert(p.neg);
    BigUint div, modn, rem;
    bu_init(&div); bu_init(&modn); bu_init(&rem);
    bu_set_u64(&div, 350000000000ULL);
    bi_div_exact_bu(&q, &p, &div);
    assert(q.neg && bu_to_u64(&q.mag) == 1000000000000ULL);

    bu_set_u64(&modn, 97);
    bi_mod_bu(&rem, &a, &modn);
    assert(bu_to_u64(&rem) == (97 - (1000000000000ULL % 97)) % 97);

    bi_free(&a); bi_free(&b); bi_free(&s); bi_free(&d); bi_free(&p); bi_free(&q);
    bu_free(&div); bu_free(&modn); bu_free(&rem);
}

static void test_intmath_primality_and_tonelli(void) {
    assert(!is_probable_prime_u64(0));
    assert(!is_probable_prime_u64(1));
    assert(is_probable_prime_u64(2));
    assert(is_probable_prime_u64(3));
    assert(!is_probable_prime_u64(4));
    assert(is_probable_prime_u64(1000000007ULL));
    assert(!is_probable_prime_u64(561ULL));
    assert(!is_probable_prime_u64(341550071728321ULL));

    BigUint p128 = bu_dec("170141183460469231731687303715884105727");
    assert(is_probable_prime(&p128));
    BigUint c128 = bu_dec("170141183460469231731687303715884105729");
    assert(!is_probable_prime(&c128));
    bu_free(&p128); bu_free(&c128);

    uint64_t test_primes[] = { 3, 5, 7, 13, 17, 41, 97, 257, 1009, 65537 };
    for (size_t i = 0; i < sizeof(test_primes) / sizeof(test_primes[0]); i++) {
        uint64_t p = test_primes[i];
        for (uint64_t a = 1; a < 20 && a < p; a++) {
            int64_t r = sqrt_mod_prime(a, p);
            uint64_t leg = pow_mod_u64(a, (p - 1) >> 1, p);
            if (leg == 1) {
                assert(r >= 0);
                assert(((u128)r * (u128)r) % p == a % p);
            } else {
                assert(r == -1);
            }
        }
    }
    assert((mod_inverse_u64(17, 1000000007ULL) * 17ULL) % 1000000007ULL == 1ULL);
}

static void test_gf2_basis(void) {
    IncrementalBasis basis;
    gf2_init(&basis, 130);

    uint64_t *v0 = (uint64_t *)calloc(3, sizeof(uint64_t));
    v0[0] = 0b1011ULL; v0[2] = 1ULL;
    BitVec dep;
    assert(!gf2_add(&basis, v0, &dep));

    uint64_t *v1 = (uint64_t *)calloc(3, sizeof(uint64_t));
    v1[0] = 0b0110ULL; v1[2] = 1ULL;
    assert(!gf2_add(&basis, v1, &dep));

    uint64_t *v2 = (uint64_t *)calloc(3, sizeof(uint64_t));
    v2[0] = 0b1101ULL; v2[2] = 0ULL;
    assert(gf2_add(&basis, v2, &dep));
    assert(dep.words[0] == 0b111ULL);
    bv_free(&dep);
    gf2_free(&basis);
}

static void test_guards_and_invalid(void) {
    char err[256];
    BigUint n;
    bu_init(&n);
    assert(parse_n("", &n, err, sizeof(err)) == QSP_ERR_INVALID);
    assert(parse_n("abc", &n, err, sizeof(err)) == QSP_ERR_INVALID);
    assert(parse_n("-15", &n, err, sizeof(err)) == QSP_ERR_INVALID);
    assert(parse_n("15", &n, err, sizeof(err)) == QSP_OK);

    Profile prof;
    Factorization res;
    fact_init(&res);

    bu_set_u64(&n, 1);
    profile_init(&prof);
    assert(factor_with_profile(&n, &prof, &res, err, sizeof(err)) == QSP_ERR_INVALID);

    bu_set_u64(&n, 1000000007ULL);
    profile_init(&prof);
    assert(factor_with_profile(&n, &prof, &res, err, sizeof(err)) == QSP_OK);
    assert(res.is_prime && bu_is_one(&res.p) && bu_cmp(&res.q, &n) == 0);

    bu_set_u64(&n, 1000000008ULL);
    profile_init(&prof);
    assert(factor_with_profile(&n, &prof, &res, err, sizeof(err)) == QSP_OK);
    assert(!res.is_prime && bu_to_u64(&res.p) == 2 && bu_to_u64(&res.q) == 500000004ULL);

    bu_set_u64(&n, 97ULL * 1000003ULL);
    profile_init(&prof);
    assert(factor_with_profile(&n, &prof, &res, err, sizeof(err)) == QSP_OK);
    assert(!res.is_prime && bu_to_u64(&res.p) == 97 && bu_to_u64(&res.q) == 1000003ULL);

    bu_set_u64(&n, 10007ULL * 10007ULL);
    profile_init(&prof);
    assert(factor_with_profile(&n, &prof, &res, err, sizeof(err)) == QSP_OK);
    assert(!res.is_prime && bu_to_u64(&res.p) == 10007 && bu_to_u64(&res.q) == 10007);

    fact_free(&res);
    bu_free(&n);
}

static void test_phase3_sieve_helpers(void) {
    assert(log_scale_for(80) == 2);
    assert(log_scale_for(114) == 2);
    assert(log_scale_for(115) == 1);
    assert(log_scale_for(140) == 1);

    uint64_t ps[] = { 2, 3, 5, 7, 11, 29, 31, 37 };
    uint8_t *logs = scaled_logs(ps, 8, 2);
    assert(logs[0] == 2);
    assert(logs[1] == 3);
    free(logs);

    assert(sieve_start_index(ps, 8, 499, 2) == 0);
    assert(sieve_start_index(ps, 8, 500, 0) == 0);
    assert(sieve_start_index(ps, 8, 500, 2) == 6);

    assert(lp_bound(30) == 900);
    assert(lp_bound(1000) == 30000);
}

static void test_int_nth_root(void) {
    BigUint v = bu_dec("1000000000000000000"); /* 10^18 */
    BigUint r;
    bu_init(&r);
    int_nth_root(&r, &v, 3);
    assert_bu_eq_dec(&r, "1000000");
    BigUint vm1;
    bu_init(&vm1);
    bu_sub_u64(&vm1, &v, 1);
    int_nth_root(&r, &vm1, 3);
    assert_bu_eq_dec(&r, "999999");
    bu_free(&v); bu_free(&vm1); bu_free(&r);
}

static void verify_factorization_dec(const char *n_str, bool require_sieve, bool require_1lp) {
    BigUint n = bu_dec(n_str);
    Profile prof;
    profile_init(&prof);
    Factorization res;
    fact_init(&res);
    char err[256];
    QspStatus st = factor_with_profile(&n, &prof, &res, err, sizeof(err));
    assert(st == QSP_OK);
    assert(!res.is_prime);
    assert(bu_cmp_u64(&res.p, 1) > 0);
    assert(bu_cmp_u64(&res.q, 1) > 0);
    BigUint prod;
    bu_init(&prod);
    bu_mul(&prod, &res.p, &res.q);
    assert(bu_cmp(&prod, &n) == 0);
    if (require_sieve) assert(prof.polys >= 1);
    if (require_1lp) {
        assert(prof.partial_relations > 0);
        assert(prof.combined_relations > 0);
    }
    bu_free(&prod);
    fact_free(&res);
    bu_free(&n);
}

static void test_siqs_small_and_medium(void) {
    /* 5d small-N fallback: 103 * 149 = 15347 */
    verify_factorization_dec("15347", true, false);
    /* 19d semiprime: 1000000007 * 1000000009 = 1000000016000000063 */
    verify_factorization_dec("1000000016000000063", true, false);
}

static void test_siqs_30d_and_39d_with_1lp(void) {
    /* 31d semiprime: 1000000000000037 * 1000000000000091 */
    verify_factorization_dec("1000000000000128000000000003367", true, true);
    /* 39d semiprime: 10000000000000000051 * 10000000000000000087 */
    verify_factorization_dec("100000000000000001380000000000000004437", true, true);
}

static void test_cli_json_output(void) {
    FILE *tmp = tmpfile();
    assert(tmp != NULL);
    int code = solve_and_print_json("15347", tmp);
    assert(code == EXIT_OK);
    rewind(tmp);
    char buf[1024];
    size_t nr = fread(buf, 1, sizeof(buf) - 1, tmp);
    buf[nr] = '\0';
    fclose(tmp);
    assert(strstr(buf, "\"status\": \"factored\"") != NULL);
    assert(strstr(buf, "\"polys\":") != NULL);
    assert(strstr(buf, "\"partial_relations\":") != NULL);

    FILE *tmp2 = tmpfile();
    assert(tmp2 != NULL);
    int code2 = solve_and_print_json("-7", tmp2);
    assert(code2 == EXIT_INVALID);
    rewind(tmp2);
    nr = fread(buf, 1, sizeof(buf) - 1, tmp2);
    buf[nr] = '\0';
    fclose(tmp2);
    assert(strstr(buf, "\"status\": \"invalid\"") != NULL);
}

int main(void) {
    printf("Running QSP C17 unit tests...\n");
    RUN_TEST(test_biguint_basic_and_dec);
    RUN_TEST(test_biguint_divmod_knuth_edge_cases);
    RUN_TEST(test_biguint_shifts_and_bitops);
    RUN_TEST(test_biguint_isqrt_gcd_modpow);
    RUN_TEST(test_bigint_signed_ops);
    RUN_TEST(test_intmath_primality_and_tonelli);
    RUN_TEST(test_gf2_basis);
    RUN_TEST(test_guards_and_invalid);
    RUN_TEST(test_phase3_sieve_helpers);
    RUN_TEST(test_int_nth_root);
    RUN_TEST(test_siqs_small_and_medium);
    RUN_TEST(test_siqs_30d_and_39d_with_1lp);
    RUN_TEST(test_cli_json_output);
    printf("All %d C17 unit tests PASSED.\n", g_passed);
    return 0;
}
