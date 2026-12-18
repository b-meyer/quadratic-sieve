#ifndef QSP_BIGINT_H
#define QSP_BIGINT_H

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

typedef unsigned __int128 u128;
typedef __int128 i128;

#define BIGUINT_INLINE_LIMBS 8

/* Realloc-safe arbitrary-precision unsigned integer (little-endian 64-bit limbs). */
typedef struct {
    uint64_t *heap;
    size_t len;
    size_t cap;
    uint64_t inline_buf[BIGUINT_INLINE_LIMBS];
} BigUint;

typedef struct {
    BigUint mag;
    bool neg;
} BigInt;

static inline uint64_t *bu_data(BigUint *a) {
    return a->heap ? a->heap : a->inline_buf;
}

static inline const uint64_t *bu_cdata(const BigUint *a) {
    return a->heap ? a->heap : a->inline_buf;
}

static inline void bu_init(BigUint *a) {
    a->heap = NULL;
    a->len = 0;
    a->cap = BIGUINT_INLINE_LIMBS;
}

void bu_free(BigUint *a);
void bu_reserve(BigUint *a, size_t cap);
void bu_normalize(BigUint *a);
void bu_set_zero(BigUint *a);
void bu_set_u64(BigUint *a, uint64_t v);
void bu_set_u128(BigUint *a, u128 v);
void bu_copy(BigUint *dst, const BigUint *src);
void bu_move(BigUint *dst, BigUint *src);

bool bu_from_dec(BigUint *out, const char *s, size_t slen);
char *bu_to_dec(const BigUint *a); /* caller frees */

static inline bool bu_is_zero(const BigUint *a) { return a->len == 0; }
static inline bool bu_is_one(const BigUint *a) { return a->len == 1 && bu_cdata(a)[0] == 1; }
static inline bool bu_is_even(const BigUint *a) { return a->len == 0 || (bu_cdata(a)[0] & 1ULL) == 0; }
static inline bool bu_is_odd(const BigUint *a) { return a->len > 0 && (bu_cdata(a)[0] & 1ULL) != 0; }
static inline bool bu_fits_u64(const BigUint *a) { return a->len <= 1; }
static inline bool bu_fits_u128(const BigUint *a) { return a->len <= 2; }

static inline uint64_t bu_to_u64(const BigUint *a) {
    return a->len == 0 ? 0 : bu_cdata(a)[0];
}

static inline u128 bu_to_u128(const BigUint *a) {
    const uint64_t *d = bu_cdata(a);
    if (a->len == 0) return 0;
    if (a->len == 1) return (u128)d[0];
    return ((u128)d[1] << 64) | (u128)d[0];
}

size_t bu_bitlen(const BigUint *a);
size_t bu_ctz(const BigUint *a);
double bu_to_double(const BigUint *a);
uint64_t bu_hash(const BigUint *a);

int bu_cmp(const BigUint *a, const BigUint *b);
int bu_cmp_u64(const BigUint *a, uint64_t b);

void bu_add(BigUint *out, const BigUint *a, const BigUint *b);
void bu_add_u64(BigUint *out, const BigUint *a, uint64_t b);
void bu_sub(BigUint *out, const BigUint *a, const BigUint *b); /* assumes a >= b */
void bu_sub_u64(BigUint *out, const BigUint *a, uint64_t b);   /* assumes a >= b */
void bu_shl(BigUint *out, const BigUint *a, size_t bits);
void bu_shr(BigUint *out, const BigUint *a, size_t bits);

void bu_mul(BigUint *out, const BigUint *a, const BigUint *b);
void bu_mul_u64(BigUint *out, const BigUint *a, uint64_t b);
uint64_t bu_divmod_u64(BigUint *q, const BigUint *a, uint64_t d); /* q may be NULL or == a */
uint64_t bu_mod_u64(const BigUint *a, uint64_t d);

void bu_divmod(BigUint *q, BigUint *r, const BigUint *a, const BigUint *b); /* q or r may be NULL */
void bu_div(BigUint *q, const BigUint *a, const BigUint *b);
void bu_mod(BigUint *r, const BigUint *a, const BigUint *b);

void bu_mod_mul(BigUint *out, const BigUint *a, const BigUint *b, const BigUint *m);
void bu_mod_mul_u64(BigUint *out, const BigUint *a, uint64_t b, const BigUint *m);
void bu_mod_pow(BigUint *out, const BigUint *base, const BigUint *exp, const BigUint *m);
void bu_mod_pow_u64(BigUint *out, uint64_t base, uint64_t exp, const BigUint *m);
void bu_pow_u32(BigUint *out, const BigUint *base, uint32_t exp);

void bu_isqrt(BigUint *out, const BigUint *n);
void bu_gcd(BigUint *out, const BigUint *a, const BigUint *b);

/* BigInt helpers */
static inline void bi_init(BigInt *a) {
    bu_init(&a->mag);
    a->neg = false;
}

static inline void bi_free(BigInt *a) {
    bu_free(&a->mag);
    a->neg = false;
}

static inline bool bi_is_zero(const BigInt *a) { return bu_is_zero(&a->mag); }
static inline size_t bi_bitlen(const BigInt *a) { return bu_bitlen(&a->mag); }

void bi_set_i64(BigInt *a, int64_t v);
void bi_set_bu(BigInt *a, const BigUint *u, bool neg);
void bi_copy(BigInt *dst, const BigInt *src);
void bi_add(BigInt *out, const BigInt *a, const BigInt *b);
void bi_sub(BigInt *out, const BigInt *a, const BigInt *b);
void bi_mul(BigInt *out, const BigInt *a, const BigInt *b);
void bi_mul_i64(BigInt *out, const BigInt *a, int64_t b);
void bi_div_exact_bu(BigInt *q, const BigInt *a, const BigUint *b); /* truncating / exact division by positive b */
void bi_mod_bu(BigUint *out, const BigInt *a, const BigUint *n);   /* Euclidean remainder in [0, n) */
i128 bi_to_i128(const BigInt *a);

#endif /* QSP_BIGINT_H */
