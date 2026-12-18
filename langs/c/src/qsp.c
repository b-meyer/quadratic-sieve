#include "qsp.h"

#include "intmath.h"
#include "sieve.h"

#include <ctype.h>
#include <math.h>
#include <stdlib.h>
#include <string.h>

void fact_init(Factorization *f) {
    bu_init(&f->n);
    bu_init(&f->p);
    bu_init(&f->q);
    f->is_prime = false;
}

void fact_free(Factorization *f) {
    bu_free(&f->n);
    bu_free(&f->p);
    bu_free(&f->q);
}

static bool apply_guards(const BigUint *n, Factorization *out) {
    if (is_probable_prime(n)) {
        bu_copy(&out->n, n);
        bu_set_u64(&out->p, 1);
        bu_copy(&out->q, n);
        out->is_prime = true;
        return true;
    }
    if (bu_is_even(n)) {
        bu_copy(&out->n, n);
        bu_set_u64(&out->p, 2);
        bu_shr(&out->q, n, 1);
        out->is_prime = false;
        return true;
    }
    uint64_t small = smallest_small_factor(n);
    if (small != 0) {
        bu_copy(&out->n, n);
        bu_set_u64(&out->p, small);
        bu_divmod_u64(&out->q, n, small);
        out->is_prime = false;
        return true;
    }
    if (is_perfect_square(n)) {
        BigUint root;
        bu_init(&root);
        bu_isqrt(&root, n);
        bu_copy(&out->n, n);
        bu_copy(&out->p, &root);
        bu_move(&out->q, &root);
        out->is_prime = false;
        return true;
    }
    return false;
}

QspStatus factor_with_profile(const BigUint *n, Profile *prof, Factorization *out, char *err_buf, size_t err_cap) {
    if (bu_cmp_u64(n, 2) < 0) {
        char *ns = bu_to_dec(n);
        snprintf(err_buf, err_cap, "N must be an integer >= 2, got %s", ns);
        free(ns);
        return QSP_ERR_INVALID;
    }

    uint64_t t0 = now_ns();
    bool guarded = apply_guards(n, out);
    profile_add(prof, STAGE_GUARDS, t0);
    if (guarded) return QSP_OK;

    BigUint d;
    bu_init(&d);
    if (!sieve_factor(n, 0, prof, &d)) {
        bu_free(&d);
        char *ns = bu_to_dec(n);
        snprintf(err_buf, err_cap, "no dependency produced a non-trivial factor of N=%s", ns);
        free(ns);
        return QSP_ERR_FAILED;
    }
    bu_copy(&out->n, n);
    bu_div(&out->q, n, &d);
    bu_move(&out->p, &d);
    out->is_prime = bu_is_one(&out->p) || bu_is_one(&out->q);
    return QSP_OK;
}

static void trim_span(const char *raw, const char **start_out, size_t *len_out) {
    const char *s = raw;
    while (*s && isspace((unsigned char)*s)) s++;
    size_t len = strlen(s);
    while (len > 0 && isspace((unsigned char)s[len - 1])) len--;
    *start_out = s;
    *len_out = len;
}

QspStatus parse_n(const char *raw, BigUint *out, char *err_buf, size_t err_cap) {
    const char *s = NULL;
    size_t len = 0;
    trim_span(raw, &s, &len);
    if (len == 0) {
        snprintf(err_buf, err_cap, "not a decimal integer: \"\"");
        return QSP_ERR_INVALID;
    }
    for (size_t i = 0; i < len; i++) {
        if ((unsigned char)s[i] >= 0x80) {
            snprintf(err_buf, err_cap, "not a decimal integer: \"%.*s\"", (int)len, s);
            return QSP_ERR_INVALID;
        }
    }
    bool neg = false;
    const char *digits = s;
    size_t dlen = len;
    if (s[0] == '-') {
        neg = true;
        digits = s + 1;
        dlen = len - 1;
    }
    if (dlen == 0) {
        snprintf(err_buf, err_cap, "not a decimal integer: \"%.*s\"", (int)len, s);
        return QSP_ERR_INVALID;
    }
    for (size_t i = 0; i < dlen; i++) {
        if (digits[i] < '0' || digits[i] > '9') {
            snprintf(err_buf, err_cap, "not a decimal integer: \"%.*s\"", (int)len, s);
            return QSP_ERR_INVALID;
        }
    }
    if (neg) {
        snprintf(err_buf, err_cap, "N must be an integer >= 2, got %.*s", (int)len, s);
        return QSP_ERR_INVALID;
    }
    if (!bu_from_dec(out, digits, dlen)) {
        snprintf(err_buf, err_cap, "not a decimal integer: \"%.*s\"", (int)len, s);
        return QSP_ERR_INVALID;
    }
    return QSP_OK;
}

static void fprint_json_str(FILE *out, const char *s, size_t len) {
    fputc('"', out);
    for (size_t i = 0; i < len; i++) {
        unsigned char c = (unsigned char)s[i];
        switch (c) {
            case '"':  fputs("\\\"", out); break;
            case '\\': fputs("\\\\", out); break;
            case '\n': fputs("\\n", out); break;
            case '\r': fputs("\\r", out); break;
            case '\t': fputs("\\t", out); break;
            default:
                if (c < 0x20) fprintf(out, "\\u%04x", (unsigned)c);
                else fputc((int)c, out);
                break;
        }
    }
    fputc('"', out);
}

int solve_and_print_json(const char *raw, FILE *out) {
    Profile prof;
    profile_init(&prof);
    uint64_t t_start = now_ns();

    BigUint n;
    bu_init(&n);
    char err[512];
    err[0] = '\0';

    const char *trimmed = NULL;
    size_t tlen = 0;
    trim_span(raw, &trimmed, &tlen);

    if (parse_n(raw, &n, err, sizeof(err)) != QSP_OK) {
        fputs("{\"n\": ", out);
        fprint_json_str(out, trimmed, tlen);
        fputs(", \"status\": \"invalid\", \"error\": ", out);
        fprint_json_str(out, err, strlen(err));
        fputs("}\n", out);
        bu_free(&n);
        return EXIT_INVALID;
    }

    Factorization res;
    fact_init(&res);
    QspStatus st = factor_with_profile(&n, &prof, &res, err, sizeof(err));
    uint64_t elapsed_ns = now_ns() - t_start;

    if (st == QSP_OK) {
        double elapsed_ms = round(((double)elapsed_ns / 1e6) * 1000000.0) / 1000000.0;
        char *ns = bu_to_dec(&res.n);
        char *ps = bu_to_dec(&res.p);
        char *qs = bu_to_dec(&res.q);
        fprintf(out,
            "{\"n\": \"%s\", \"status\": \"%s\", \"p\": \"%s\", \"q\": \"%s\", "
            "\"elapsed_ms\": %.10g, \"stats\": {\"stage_ms\": {\"guards\": %.10g, "
            "\"factor_base\": %.10g, \"sieve\": %.10g, \"gf2\": %.10g, \"extract\": %.10g}, "
            "\"counters\": {\"B\": %llu, \"fb_size\": %zu, \"relations\": %zu, "
            "\"deps_tried\": %zu, \"partial_relations\": %zu, \"combined_relations\": %zu, "
            "\"polys\": %zu}}}\n",
            ns, res.is_prime ? "prime" : "factored", ps, qs, elapsed_ms,
            ns_to_ms_4(prof.stage_ns[STAGE_GUARDS]),
            ns_to_ms_4(prof.stage_ns[STAGE_FACTOR_BASE]),
            ns_to_ms_4(prof.stage_ns[STAGE_SIEVE]),
            ns_to_ms_4(prof.stage_ns[STAGE_GF2]),
            ns_to_ms_4(prof.stage_ns[STAGE_EXTRACT]),
            (unsigned long long)prof.bound,
            prof.fb_size, prof.relations, prof.deps_tried,
            prof.partial_relations, prof.combined_relations, prof.polys);
        free(ns);
        free(ps);
        free(qs);
        fact_free(&res);
        bu_free(&n);
        return EXIT_OK;
    } else if (st == QSP_ERR_INVALID) {
        fputs("{\"n\": ", out);
        fprint_json_str(out, trimmed, tlen);
        fputs(", \"status\": \"invalid\", \"error\": ", out);
        fprint_json_str(out, err, strlen(err));
        fputs("}\n", out);
        fact_free(&res);
        bu_free(&n);
        return EXIT_INVALID;
    } else {
        char *ns = bu_to_dec(&n);
        fputs("{\"n\": ", out);
        fprint_json_str(out, ns, strlen(ns));
        fputs(", \"status\": \"failed\", \"error\": ", out);
        fprint_json_str(out, err, strlen(err));
        fputs("}\n", out);
        free(ns);
        fact_free(&res);
        bu_free(&n);
        return EXIT_FAILED;
    }
}
