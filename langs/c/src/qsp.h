#ifndef QSP_H
#define QSP_H

#include "bigint.h"
#include "profile.h"

#include <stdio.h>

#define EXIT_OK 0
#define EXIT_FAILED 1
#define EXIT_INVALID 2

typedef enum {
    QSP_OK = 0,
    QSP_ERR_INVALID = 1,
    QSP_ERR_FAILED = 2
} QspStatus;

typedef struct {
    BigUint n;
    BigUint p;
    BigUint q;
    bool is_prime;
} Factorization;

void fact_init(Factorization *f);
void fact_free(Factorization *f);

QspStatus factor_with_profile(const BigUint *n, Profile *prof, Factorization *out, char *err_buf, size_t err_cap);
QspStatus parse_n(const char *raw, BigUint *out, char *err_buf, size_t err_cap);

/* Formats one JSON result line into stdout/stream and returns CLI exit code. */
int solve_and_print_json(const char *raw, FILE *out);

#endif /* QSP_H */
