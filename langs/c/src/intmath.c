#include "intmath.h"

#include <math.h>
#include <stdlib.h>
#include <string.h>

const uint64_t SMALL_PRIMES[25] = {
    2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37, 41, 43, 47, 53, 59, 61, 67, 71, 73, 79, 83, 89, 97
};

static const uint64_t MILLER_RABIN_BASES[13] = {
    2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37, 41
};

double biguint_ln(const BigUint *n) {
    size_t bits = bu_bitlen(n);
    if (bits <= 1020) {
        double f = bu_to_double(n);
        if (isfinite(f) && f > 0.0) {
            return log(f);
        }
    }
    size_t shift = bits - 64;
    BigUint top;
    bu_init(&top);
    bu_shr(&top, n, shift);
    double top_f = bu_to_double(&top);
    bu_free(&top);
    return log(top_f) + (double)shift * 0.693147180559945309417232121458176568;
}

bool is_perfect_square(const BigUint *n) {
    BigUint r, sq;
    bu_init(&r);
    bu_init(&sq);
    bu_isqrt(&r, n);
    bu_mul(&sq, &r, &r);
    bool eq = (bu_cmp(&sq, n) == 0);
    bu_free(&r);
    bu_free(&sq);
    return eq;
}

static inline uint64_t mul_mod_u64(uint64_t a, uint64_t b, uint64_t m) {
    return (uint64_t)(((u128)a * (u128)b) % (u128)m);
}

uint64_t pow_mod_u64(uint64_t base, uint64_t exp, uint64_t m) {
    uint64_t res = 1;
    base %= m;
    while (exp > 0) {
        if (exp & 1ULL) res = mul_mod_u64(res, base, m);
        base = mul_mod_u64(base, base, m);
        exp >>= 1;
    }
    return res;
}

bool is_probable_prime_u64(uint64_t n) {
    if (n < 2) return false;
    for (size_t i = 0; i < 13; i++) {
        uint64_t p = MILLER_RABIN_BASES[i];
        if (n % p == 0) return n == p;
    }
    uint64_t d = n - 1;
    unsigned s = (unsigned)__builtin_ctzll(d);
    d >>= s;
    uint64_t n_minus_1 = n - 1;
    for (size_t i = 0; i < 13; i++) {
        uint64_t a = MILLER_RABIN_BASES[i];
        uint64_t x = pow_mod_u64(a, d, n);
        if (x == 1 || x == n_minus_1) continue;
        bool composite = true;
        for (unsigned r = 1; r < s; r++) {
            x = mul_mod_u64(x, x, n);
            if (x == n_minus_1) {
                composite = false;
                break;
            }
        }
        if (composite) return false;
    }
    return true;
}

bool is_probable_prime(const BigUint *n) {
    if (bu_fits_u64(n)) {
        return is_probable_prime_u64(bu_to_u64(n));
    }
    for (size_t i = 0; i < 13; i++) {
        if (bu_mod_u64(n, MILLER_RABIN_BASES[i]) == 0) {
            return false;
        }
    }
    BigUint n_minus_1, d, ba, x;
    bu_init(&n_minus_1);
    bu_init(&d);
    bu_init(&ba);
    bu_init(&x);
    bu_sub_u64(&n_minus_1, n, 1);
    size_t s = bu_ctz(&n_minus_1);
    bu_shr(&d, &n_minus_1, s);

    bool probable = true;
    for (size_t i = 0; i < 13; i++) {
        bu_set_u64(&ba, MILLER_RABIN_BASES[i]);
        bu_mod_pow(&x, &ba, &d, n);
        if (bu_is_one(&x) || bu_cmp(&x, &n_minus_1) == 0) continue;
        bool composite = true;
        for (size_t r = 1; r < s; r++) {
            bu_mod_mul(&x, &x, &x, n);
            if (bu_cmp(&x, &n_minus_1) == 0) {
                composite = false;
                break;
            }
        }
        if (composite) {
            probable = false;
            break;
        }
    }
    bu_free(&n_minus_1);
    bu_free(&d);
    bu_free(&ba);
    bu_free(&x);
    return probable;
}

uint64_t smallest_small_factor(const BigUint *n) {
    if (bu_fits_u64(n)) {
        uint64_t u = bu_to_u64(n);
        for (size_t i = 0; i < 25; i++) {
            uint64_t p = SMALL_PRIMES[i];
            if (p >= u) return 0;
            if (u % p == 0) return p;
        }
        return 0;
    }
    for (size_t i = 0; i < 25; i++) {
        if (bu_mod_u64(n, SMALL_PRIMES[i]) == 0) return SMALL_PRIMES[i];
    }
    return 0;
}

uint64_t *primes_upto(uint64_t limit, size_t *out_len) {
    if (limit < 2) {
        *out_len = 0;
        return NULL;
    }
    size_t lim = (size_t)limit;
    uint8_t *is_prime = (uint8_t *)malloc(lim + 1);
    if (!is_prime) abort();
    memset(is_prime, 1, lim + 1);
    is_prime[0] = 0;
    is_prime[1] = 0;
    for (size_t i = 2; i * i <= lim; i++) {
        if (is_prime[i]) {
            for (size_t j = i * i; j <= lim; j += i) {
                is_prime[j] = 0;
            }
        }
    }
    size_t count = 0;
    for (size_t i = 2; i <= lim; i++) count += is_prime[i];
    uint64_t *out = (uint64_t *)malloc(count * sizeof(uint64_t));
    if (!out) abort();
    size_t pos = 0;
    for (size_t i = 2; i <= lim; i++) {
        if (is_prime[i]) out[pos++] = (uint64_t)i;
    }
    free(is_prime);
    *out_len = count;
    return out;
}

uint64_t mod_inverse_u64(uint64_t a, uint64_t m) {
    i128 t = 0, new_t = 1;
    i128 r = (i128)m, new_r = (i128)(a % m);
    while (new_r != 0) {
        i128 q = r / new_r;
        i128 tmp_t = t - q * new_t;
        t = new_t;
        new_t = tmp_t;
        i128 tmp_r = r - q * new_r;
        r = new_r;
        new_r = tmp_r;
    }
    if (t < 0) t += (i128)m;
    return (uint64_t)t;
}

int64_t sqrt_mod_prime(uint64_t a_in, uint64_t p) {
    uint64_t a = a_in % p;
    if (a == 0) return 0;
    if (pow_mod_u64(a, (p - 1) >> 1, p) != 1) return -1;
    if ((p & 3ULL) == 3ULL) {
        return (int64_t)pow_mod_u64(a, (p + 1) >> 2, p);
    }
    uint64_t q = p - 1;
    unsigned s = (unsigned)__builtin_ctzll(q);
    q >>= s;

    uint64_t z = 2;
    while (pow_mod_u64(z, (p - 1) >> 1, p) != p - 1) z++;

    unsigned m = s;
    uint64_t c = pow_mod_u64(z, q, p);
    uint64_t t = pow_mod_u64(a, q, p);
    uint64_t r = pow_mod_u64(a, (q + 1) >> 1, p);
    while (t != 1) {
        unsigned i = 0;
        uint64_t t2 = t;
        while (t2 != 1) {
            t2 = mul_mod_u64(t2, t2, p);
            i++;
        }
        uint64_t b = pow_mod_u64(c, 1ULL << (m - i - 1), p);
        m = i;
        c = mul_mod_u64(b, b, p);
        t = mul_mod_u64(t, c, p);
        r = mul_mod_u64(r, b, p);
    }
    return (int64_t)r;
}
