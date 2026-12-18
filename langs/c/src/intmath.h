#ifndef QSP_INTMATH_H
#define QSP_INTMATH_H

#include "bigint.h"

#define TRIAL_DIVISION_BOUND 100ULL

extern const uint64_t SMALL_PRIMES[25];

double biguint_ln(const BigUint *n);
bool is_perfect_square(const BigUint *n);
bool is_probable_prime_u64(uint64_t n);
bool is_probable_prime(const BigUint *n);
uint64_t smallest_small_factor(const BigUint *n); /* 0 if none */

uint64_t *primes_upto(uint64_t limit, size_t *out_len); /* caller frees */
uint64_t pow_mod_u64(uint64_t base, uint64_t exp, uint64_t m);
uint64_t mod_inverse_u64(uint64_t a, uint64_t m);
int64_t sqrt_mod_prime(uint64_t a, uint64_t p); /* returns -1 if non-residue */

#endif /* QSP_INTMATH_H */
