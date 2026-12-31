#ifndef QSP_SIEVE_H
#define QSP_SIEVE_H

#include "bigint.h"
#include "profile.h"

#define MIN_BOUND 30ULL
#define BOUND_FACTOR 1.0
/* Spec v5 crossover: below 50d use Spec v3 formula + adaptive 2x doubling; at 50d+ use Spec v4 table.
 * Measured on Full sweep: v4 table is 1.4-2.3x slower at 45-48d (smaller FB needs 3-4x more polys)
 * while winning decisively at 50d+ (+3 to +8 digits on Max across all 6 families). */
#define TABLE_MIN_DIGITS 50U
#define MAX_BOUND_DOUBLINGS 10
#define MAX_SIEVE_EXTENSIONS 64ULL
#define EXTRA_SLACK_BITS 4.0
#define SLACK_FACTOR 1.1
#define SIEVE_BUDGET_SHIFT 16U
#define LOG_SCALE 2
#define LOG_SCALE_FALLBACK_BITS 115
#define SIEVE_SKIP_MAX 29ULL
#define SIEVE_SKIP_MIN_BOUND 500ULL

#define LP_MULTIPLIER 30ULL
#define LP_SLACK_FACTOR 0
#define REL_SURPLUS 32

#define A_MIN_PRIME 31ULL
#define A_IDEAL_PRIME 2000ULL
#define A_MAX_FACTORS 12

#define MAX_COMBINATION_WEIGHT 3
#define MAX_COMBINATIONS_PER_DEPENDENCY 256

typedef struct {
    uint64_t bound;
    size_t half_width;
    uint64_t lp_multiplier;
    size_t rel_surplus;
    uint64_t max_sieve_extensions;
} SieveParams;

size_t decimal_digits(const BigUint *n);
SieveParams sieve_params_for_digits(size_t digits);
SieveParams sieve_params(const BigUint *n);
uint64_t prime_bound(const BigUint *n);
size_t sieve_half_width(const BigUint *n);
void int_nth_root(BigUint *out, const BigUint *value, uint32_t n);
int log_scale_for(int log2_q_ref);
uint8_t *scaled_logs(const uint64_t *primes, size_t nprimes, int scale);
size_t sieve_start_index(const uint64_t *primes, size_t nprimes, uint64_t bound, size_t s);
uint64_t lp_bound_with(uint64_t bound, uint64_t lp_multiplier);
uint64_t lp_bound(uint64_t bound);
int lp_slack_units(uint64_t bound, int scale, uint64_t lp_multiplier);

/* Returns true if a non-trivial divisor was found (written to d_out), false on failure. */
bool sieve_factor(const BigUint *n, uint64_t initial_bound, Profile *prof, BigUint *d_out);

#endif /* QSP_SIEVE_H */
