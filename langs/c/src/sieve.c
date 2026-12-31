#include "sieve.h"

#include "gf2.h"
#include "intmath.h"

#include <math.h>
#include <stdlib.h>
#include <string.h>

typedef struct {
    uint32_t idx;
    uint16_t exp;
} ExpPair;

typedef struct {
    BigUint k;
    ExpPair *exps;
    size_t nexps;
    uint64_t cofactor;
} Relation;

static void relation_free(Relation *r) {
    bu_free(&r->k);
    free(r->exps);
    r->exps = NULL;
    r->nexps = 0;
}

typedef struct {
    Relation *items;
    size_t len;
    size_t cap;
} RelVec;

static void relvec_push(RelVec *v, Relation r) {
    if (v->len == v->cap) {
        size_t nc = v->cap ? v->cap * 2 : 256;
        Relation *p = (Relation *)realloc(v->items, nc * sizeof(Relation));
        if (!p) abort();
        v->items = p;
        v->cap = nc;
    }
    v->items[v->len++] = r;
}

static void relvec_free(RelVec *v) {
    for (size_t i = 0; i < v->len; i++) relation_free(&v->items[i]);
    free(v->items);
    v->items = NULL;
    v->len = v->cap = 0;
}

typedef struct {
    BitVec *items;
    size_t len;
    size_t cap;
} DepVec;

static void depvec_push(DepVec *v, BitVec bv) {
    if (v->len == v->cap) {
        size_t nc = v->cap ? v->cap * 2 : 32;
        BitVec *p = (BitVec *)realloc(v->items, nc * sizeof(BitVec));
        if (!p) abort();
        v->items = p;
        v->cap = nc;
    }
    v->items[v->len++] = bv;
}

static void depvec_free(DepVec *v) {
    for (size_t i = 0; i < v->len; i++) bv_free(&v->items[i]);
    free(v->items);
    v->items = NULL;
    v->len = v->cap = 0;
}

/* ---- Open-addressing hash map: uint64_t cofactor -> Relation ---- */
typedef struct {
    uint64_t key; /* 0 = empty */
    Relation val;
} HubEntry;

typedef struct {
    HubEntry *entries;
    size_t cap;
    size_t len;
} HubTable;

static inline uint64_t mix64(uint64_t x) {
    x += 0x9e3779b97f4a7c15ULL;
    x = (x ^ (x >> 30)) * 0xbf58476d1ce4e5b9ULL;
    x = (x ^ (x >> 27)) * 0x94d049bb133111ebULL;
    return x ^ (x >> 31);
}

static void hub_init(HubTable *t, size_t cap) {
    t->cap = cap;
    t->len = 0;
    t->entries = (HubEntry *)calloc(cap, sizeof(HubEntry));
    if (!t->entries) abort();
}

static void hub_free(HubTable *t) {
    for (size_t i = 0; i < t->cap; i++) {
        if (t->entries[i].key != 0) relation_free(&t->entries[i].val);
    }
    free(t->entries);
    t->entries = NULL;
    t->cap = t->len = 0;
}

static void hub_grow(HubTable *t) {
    size_t new_cap = t->cap * 2;
    HubEntry *ne = (HubEntry *)calloc(new_cap, sizeof(HubEntry));
    if (!ne) abort();
    size_t mask = new_cap - 1;
    for (size_t i = 0; i < t->cap; i++) {
        if (t->entries[i].key != 0) {
            size_t slot = (size_t)mix64(t->entries[i].key) & mask;
            while (ne[slot].key != 0) slot = (slot + 1) & mask;
            ne[slot] = t->entries[i];
        }
    }
    free(t->entries);
    t->entries = ne;
    t->cap = new_cap;
}

static const Relation *hub_get(const HubTable *t, uint64_t key) {
    size_t mask = t->cap - 1;
    size_t slot = (size_t)mix64(key) & mask;
    while (t->entries[slot].key != 0) {
        if (t->entries[slot].key == key) return &t->entries[slot].val;
        slot = (slot + 1) & mask;
    }
    return NULL;
}

static void hub_insert(HubTable *t, uint64_t key, Relation val) {
    if ((t->len + 1) * 2 >= t->cap) hub_grow(t);
    size_t mask = t->cap - 1;
    size_t slot = (size_t)mix64(key) & mask;
    while (t->entries[slot].key != 0) {
        if (t->entries[slot].key == key) {
            relation_free(&t->entries[slot].val);
            t->entries[slot].val = val;
            return;
        }
        slot = (slot + 1) & mask;
    }
    t->entries[slot].key = key;
    t->entries[slot].val = val;
    t->len++;
}

/* ---- Open-addressing hash set of BigUint ---- */
typedef struct {
    bool used;
    uint64_t hash;
    BigUint key;
} BuSetEntry;

typedef struct {
    BuSetEntry *entries;
    size_t cap;
    size_t len;
} BuSet;

static void buset_init(BuSet *s, size_t cap) {
    s->cap = cap;
    s->len = 0;
    s->entries = (BuSetEntry *)calloc(cap, sizeof(BuSetEntry));
    if (!s->entries) abort();
}

static void buset_free(BuSet *s) {
    for (size_t i = 0; i < s->cap; i++) {
        if (s->entries[i].used) bu_free(&s->entries[i].key);
    }
    free(s->entries);
    s->entries = NULL;
    s->cap = s->len = 0;
}

static void buset_grow(BuSet *s) {
    size_t new_cap = s->cap * 2;
    BuSetEntry *ne = (BuSetEntry *)calloc(new_cap, sizeof(BuSetEntry));
    if (!ne) abort();
    size_t mask = new_cap - 1;
    for (size_t i = 0; i < s->cap; i++) {
        if (s->entries[i].used) {
            size_t slot = (size_t)s->entries[i].hash & mask;
            while (ne[slot].used) slot = (slot + 1) & mask;
            ne[slot] = s->entries[i];
        }
    }
    free(s->entries);
    s->entries = ne;
    s->cap = new_cap;
}

/* Returns true if inserted (was not present), false if already present. */
static bool buset_insert(BuSet *s, const BigUint *key) {
    if ((s->len + 1) * 2 >= s->cap) buset_grow(s);
    uint64_t h = bu_hash(key);
    size_t mask = s->cap - 1;
    size_t slot = (size_t)h & mask;
    while (s->entries[slot].used) {
        if (s->entries[slot].hash == h && bu_cmp(&s->entries[slot].key, key) == 0) {
            return false;
        }
        slot = (slot + 1) & mask;
    }
    s->entries[slot].used = true;
    s->entries[slot].hash = h;
    bu_init(&s->entries[slot].key);
    bu_copy(&s->entries[slot].key, key);
    s->len++;
    return true;
}

/* ---- Open-addressing hash set of sorted A-tuples ---- */
typedef struct {
    bool used;
    uint64_t hash;
    size_t tuple[A_MAX_FACTORS];
} TupleSetEntry;

typedef struct {
    TupleSetEntry *entries;
    size_t cap;
    size_t len;
    size_t s;
} TupleSet;

static uint64_t hash_tuple(const size_t *t, size_t s) {
    uint64_t h = 0x517cc1b727220a95ULL ^ (uint64_t)s;
    for (size_t i = 0; i < s; i++) {
        h ^= mix64((uint64_t)t[i]) + 0x9e3779b97f4a7c15ULL + (h << 6) + (h >> 2);
    }
    return h;
}

static void tupleset_init(TupleSet *ts, size_t s, size_t cap) {
    ts->s = s;
    ts->cap = cap;
    ts->len = 0;
    ts->entries = (TupleSetEntry *)calloc(cap, sizeof(TupleSetEntry));
    if (!ts->entries) abort();
}

static void tupleset_free(TupleSet *ts) {
    free(ts->entries);
    ts->entries = NULL;
    ts->cap = ts->len = 0;
}

static void tupleset_grow(TupleSet *ts) {
    size_t new_cap = ts->cap * 2;
    TupleSetEntry *ne = (TupleSetEntry *)calloc(new_cap, sizeof(TupleSetEntry));
    if (!ne) abort();
    size_t mask = new_cap - 1;
    for (size_t i = 0; i < ts->cap; i++) {
        if (ts->entries[i].used) {
            size_t slot = (size_t)ts->entries[i].hash & mask;
            while (ne[slot].used) slot = (slot + 1) & mask;
            ne[slot] = ts->entries[i];
        }
    }
    free(ts->entries);
    ts->entries = ne;
    ts->cap = new_cap;
}

static bool tupleset_insert(TupleSet *ts, const size_t *tuple) {
    if ((ts->len + 1) * 2 >= ts->cap) tupleset_grow(ts);
    uint64_t h = hash_tuple(tuple, ts->s);
    size_t mask = ts->cap - 1;
    size_t slot = (size_t)h & mask;
    while (ts->entries[slot].used) {
        if (ts->entries[slot].hash == h &&
            memcmp(ts->entries[slot].tuple, tuple, ts->s * sizeof(size_t)) == 0) {
            return false;
        }
        slot = (slot + 1) & mask;
    }
    ts->entries[slot].used = true;
    ts->entries[slot].hash = h;
    memcpy(ts->entries[slot].tuple, tuple, ts->s * sizeof(size_t));
    ts->len++;
    return true;
}

/* ---- Spec v3 parameter helpers ---- */

typedef struct {
    size_t digits;
    uint64_t bound;
    size_t half_width;
    uint64_t lp_multiplier;
    size_t rel_surplus;
} ParamRow;

/* Spec v4 deterministic SIQS parameter table (core/spec/algorithm.md, spec_version 4). */
static const ParamRow PARAM_TABLE[] = {
    { 3, 30ULL, 2048, 30ULL, 32 },
    { 12, 120ULL, 2048, 30ULL, 32 },
    { 15, 270ULL, 4096, 30ULL, 32 },
    { 18, 360ULL, 4096, 40ULL, 32 },
    { 21, 520ULL, 4096, 40ULL, 32 },
    { 24, 930ULL, 8192, 40ULL, 32 },
    { 27, 1500ULL, 8192, 40ULL, 32 },
    { 30, 2400ULL, 16384, 50ULL, 32 },
    { 36, 5700ULL, 16384, 50ULL, 32 },
    { 40, 10000ULL, 32768, 50ULL, 32 },
    { 45, 18000ULL, 65536, 50ULL, 32 },
    { 50, 28000ULL, 65536, 50ULL, 32 },
    { 55, 48000ULL, 65536, 50ULL, 32 },
    { 60, 80000ULL, 131072, 60ULL, 32 },
    { 65, 145000ULL, 131072, 60ULL, 32 },
    { 70, 280000ULL, 196608, 70ULL, 32 },
};

static const size_t PARAM_TABLE_LEN = sizeof(PARAM_TABLE) / sizeof(PARAM_TABLE[0]);

size_t decimal_digits(const BigUint *n) {
    char *s = bu_to_dec(n);
    size_t len = strlen(s);
    free(s);
    return len;
}

static uint64_t v3_prime_bound(const BigUint *n) {
    double ln_n = biguint_ln(n);
    uint64_t b = (uint64_t)ceil(BOUND_FACTOR * exp(0.5 * sqrt(ln_n * log(ln_n))));
    return b < MIN_BOUND ? MIN_BOUND : b;
}

static size_t v3_sieve_half_width(const BigUint *n) {
    size_t bits = bu_bitlen(n);
    if (bits <= 40) return 2048;
    if (bits <= 64) return 4096;
    if (bits <= 96) return 8192;
    if (bits <= 120) return 16384;
    if (bits <= 145) return 32768;
    return 65536;
}

SieveParams sieve_params_for_digits(size_t digits) {
    if (digits <= PARAM_TABLE[0].digits) {
        ParamRow r = PARAM_TABLE[0];
        return (SieveParams){ r.bound, r.half_width, r.lp_multiplier, r.rel_surplus, MAX_SIEVE_EXTENSIONS };
    }
    ParamRow last = PARAM_TABLE[PARAM_TABLE_LEN - 1];
    if (digits >= last.digits) {
        uint64_t b = last.bound;
        for (size_t i = 0; i < digits - last.digits; i++) {
            b = (b * 115ULL) / 100ULL;
        }
        return (SieveParams){ b, last.half_width, last.lp_multiplier, last.rel_surplus, MAX_SIEVE_EXTENSIONS };
    }
    for (size_t i = 0; i + 1 < PARAM_TABLE_LEN; i++) {
        ParamRow r0 = PARAM_TABLE[i];
        ParamRow r1 = PARAM_TABLE[i + 1];
        if (r0.digits <= digits && digits < r1.digits) {
            uint64_t b = r0.bound + ((r1.bound - r0.bound) * (uint64_t)(digits - r0.digits))
                                        / (uint64_t)(r1.digits - r0.digits);
            return (SieveParams){ b, r0.half_width, r0.lp_multiplier, r0.rel_surplus, MAX_SIEVE_EXTENSIONS };
        }
    }
    return (SieveParams){ last.bound, last.half_width, last.lp_multiplier, last.rel_surplus, MAX_SIEVE_EXTENSIONS };
}

SieveParams sieve_params(const BigUint *n) {
    size_t digits = decimal_digits(n);
    if (digits < TABLE_MIN_DIGITS) {
        return (SieveParams){ v3_prime_bound(n), v3_sieve_half_width(n), LP_MULTIPLIER, REL_SURPLUS, 1ULL };
    }
    return sieve_params_for_digits(digits);
}

uint64_t prime_bound(const BigUint *n) {
    return sieve_params(n).bound;
}

size_t sieve_half_width(const BigUint *n) {
    return sieve_params(n).half_width;
}

void int_nth_root(BigUint *out, const BigUint *value, uint32_t n) {
    if (bu_cmp_u64(value, 1) <= 0 || n <= 1) {
        bu_copy(out, value);
        return;
    }
    BigUint lo, hi, mid, p;
    bu_init(&lo);
    bu_init(&hi);
    bu_init(&mid);
    bu_init(&p);
    bu_set_u64(&lo, 1);
    size_t shift = (bu_bitlen(value) + n - 1) / n;
    bu_set_u64(&hi, 1);
    bu_shl(&hi, &hi, shift);
    while (bu_cmp(&lo, &hi) < 0) {
        bu_add(&mid, &lo, &hi);
        bu_add_u64(&mid, &mid, 1);
        bu_shr(&mid, &mid, 1);
        bu_pow_u32(&p, &mid, n);
        if (bu_cmp(&p, value) <= 0) {
            bu_copy(&lo, &mid);
        } else {
            bu_sub_u64(&hi, &mid, 1);
        }
    }
    bu_move(out, &lo);
    bu_free(&hi);
    bu_free(&mid);
    bu_free(&p);
}

static size_t lower_bound_u64(const uint64_t *arr, size_t lo, size_t hi_incl, uint64_t target) {
    size_t l = lo, r = hi_incl + 1;
    while (l < r) {
        size_t m = l + ((r - l) >> 1);
        if (arr[m] < target) l = m + 1;
        else r = m;
    }
    return l;
}

static void choose_s(const uint64_t *primes, size_t nprimes, const BigUint *a_target,
                     size_t *s_out, size_t *lo_out, size_t *hi_out) {
    if (nprimes < 3) {
        *s_out = 0;
        *lo_out = 1;
        *hi_out = nprimes > 0 ? nprimes - 1 : 0;
        return;
    }
    size_t hi_idx = nprimes - 1;
    BigUint prod12;
    bu_init(&prod12);
    bu_set_u128(&prod12, (u128)primes[1] * (u128)primes[2]);
    if (bu_cmp(a_target, &prod12) < 0) {
        bu_free(&prod12);
        *s_out = 0;
        *lo_out = 1;
        *hi_out = hi_idx;
        return;
    }
    bu_free(&prod12);

    size_t lo_idx = lower_bound_u64(primes, 1, hi_idx, A_MIN_PRIME);
    if (hi_idx + 1 < lo_idx + 2) lo_idx = 1;

    size_t avail = hi_idx - lo_idx + 1;
    size_t max_s = avail < A_MAX_FACTORS ? avail : A_MAX_FACTORS;

    uint64_t q_cap_u = A_IDEAL_PRIME;
    if (q_cap_u < primes[lo_idx]) q_cap_u = primes[lo_idx];
    if (q_cap_u > primes[hi_idx]) q_cap_u = primes[hi_idx];

    BigUint q_cap, p_lo, pw;
    bu_init(&q_cap);
    bu_init(&p_lo);
    bu_init(&pw);
    bu_set_u64(&q_cap, q_cap_u);
    bu_set_u64(&p_lo, primes[lo_idx]);

    size_t s = 2;
    while (s < max_s) {
        bu_pow_u32(&pw, &q_cap, (uint32_t)s);
        if (bu_cmp(&pw, a_target) >= 0) break;
        s++;
    }
    while (s > 2) {
        bu_pow_u32(&pw, &p_lo, (uint32_t)s);
        if (bu_cmp(&pw, a_target) <= 0) break;
        s--;
    }
    bu_free(&q_cap);
    bu_free(&p_lo);
    bu_free(&pw);

    *s_out = s;
    *lo_out = lo_idx;
    *hi_out = hi_idx;
}

static size_t nearest_index(const uint64_t *primes, const BigUint *target, size_t lo_idx, size_t hi_idx) {
    if (bu_cmp_u64(target, primes[lo_idx]) <= 0) return lo_idx;
    if (bu_cmp_u64(target, primes[hi_idx]) >= 0) return hi_idx;
    uint64_t t = bu_to_u64(target);
    size_t pos = lower_bound_u64(primes, lo_idx, hi_idx, t);
    if (pos <= lo_idx) return lo_idx;
    if (pos > hi_idx) return hi_idx;
    return (t - primes[pos - 1] <= primes[pos] - t) ? (pos - 1) : pos;
}

/* ---- Deterministic A-tuple iterator ---- */
typedef struct {
    const uint64_t *primes;
    BigUint a_target;
    size_t s;
    size_t lo_idx;
    size_t hi_idx;
    size_t *pool;
    size_t pool_len;
    size_t prefix_len;
    size_t max_pos;
    size_t combo[A_MAX_FACTORS];
    bool combo_active;
    TupleSet seen;
} ATupleIter;

static void aiter_init(ATupleIter *it, const uint64_t *primes, const BigUint *a_target,
                       size_t s, size_t lo_idx, size_t hi_idx) {
    it->primes = primes;
    bu_init(&it->a_target);
    bu_copy(&it->a_target, a_target);
    it->s = s;
    it->lo_idx = lo_idx;
    it->hi_idx = hi_idx;

    BigUint q_ideal;
    bu_init(&q_ideal);
    int_nth_root(&q_ideal, a_target, (uint32_t)s);
    size_t mid = nearest_index(primes, &q_ideal, lo_idx, hi_idx);
    bu_free(&q_ideal);

    size_t cap = hi_idx - lo_idx + 1;
    it->pool = (size_t *)malloc(cap * sizeof(size_t));
    if (!it->pool) abort();
    size_t plen = 0;
    it->pool[plen++] = mid;
    size_t step = 1;
    while (mid + step <= hi_idx || mid >= lo_idx + step) {
        if (mid + step <= hi_idx) it->pool[plen++] = mid + step;
        if (mid >= lo_idx + step) it->pool[plen++] = mid - step;
        step++;
    }
    it->pool_len = plen;
    it->prefix_len = s - 1;
    size_t k = it->prefix_len - 1;
    it->max_pos = it->prefix_len - 1;
    for (size_t i = 0; i < k; i++) it->combo[i] = i;
    it->combo_active = (it->max_pos < it->pool_len);
    tupleset_init(&it->seen, s, 256);
}

static void aiter_free(ATupleIter *it) {
    bu_free(&it->a_target);
    free(it->pool);
    tupleset_free(&it->seen);
}

static void aiter_advance_combo(ATupleIter *it) {
    size_t k = it->prefix_len - 1;
    if (k == 0) {
        it->max_pos++;
        it->combo_active = (it->max_pos < it->pool_len);
        return;
    }
    size_t i = k;
    while (i > 0) {
        i--;
        if (it->combo[i] != i + it->max_pos - k) {
            it->combo[i]++;
            for (size_t j = i + 1; j < k; j++) it->combo[j] = it->combo[j - 1] + 1;
            return;
        }
    }
    it->max_pos++;
    if (it->max_pos < it->pool_len) {
        for (size_t idx = 0; idx < k; idx++) it->combo[idx] = idx;
    } else {
        it->combo_active = false;
    }
}

static bool contains_idx(const size_t *arr, size_t len, size_t val) {
    for (size_t i = 0; i < len; i++) {
        if (arr[i] == val) return true;
    }
    return false;
}

static void sort_small(size_t *arr, size_t n) {
    for (size_t i = 1; i < n; i++) {
        size_t x = arr[i];
        size_t j = i;
        while (j > 0 && arr[j - 1] > x) {
            arr[j] = arr[j - 1];
            j--;
        }
        arr[j] = x;
    }
}

static bool aiter_next(ATupleIter *it, size_t *out_tuple) {
    BigUint prod_prefix, q_last;
    bu_init(&prod_prefix);
    bu_init(&q_last);

    while (it->combo_active) {
        size_t anchor = it->pool[it->max_pos];
        size_t prefix[A_MAX_FACTORS];
        size_t k = it->prefix_len - 1;
        for (size_t i = 0; i < k; i++) prefix[i] = it->pool[it->combo[i]];
        prefix[k] = anchor;
        aiter_advance_combo(it);

        bu_set_u64(&prod_prefix, 1);
        for (size_t i = 0; i < it->prefix_len; i++) {
            bu_mul_u64(&prod_prefix, &prod_prefix, it->primes[prefix[i]]);
        }
        bu_div(&q_last, &it->a_target, &prod_prefix);
        if (bu_is_zero(&q_last)) bu_set_u64(&q_last, 1);

        size_t near = nearest_index(it->primes, &q_last, it->lo_idx, it->hi_idx);
        bool found = false;
        size_t last_idx = 0;
        if (!contains_idx(prefix, it->prefix_len, near)) {
            last_idx = near;
            found = true;
        } else {
            size_t d = 1;
            while (near + d <= it->hi_idx || near >= it->lo_idx + d) {
                if (near + d <= it->hi_idx && !contains_idx(prefix, it->prefix_len, near + d)) {
                    last_idx = near + d;
                    found = true;
                    break;
                }
                if (near >= it->lo_idx + d && !contains_idx(prefix, it->prefix_len, near - d)) {
                    last_idx = near - d;
                    found = true;
                    break;
                }
                d++;
            }
        }
        if (found) {
            memcpy(out_tuple, prefix, it->prefix_len * sizeof(size_t));
            out_tuple[it->prefix_len] = last_idx;
            sort_small(out_tuple, it->s);
            if (tupleset_insert(&it->seen, out_tuple)) {
                bu_free(&prod_prefix);
                bu_free(&q_last);
                return true;
            }
        }
    }
    bu_free(&prod_prefix);
    bu_free(&q_last);
    return false;
}

/* ---- Stage 2 & 3 helpers ---- */

/* Returns true on success, false if a factor-base prime divides N (written to div_out). */
static bool build_factor_base(const BigUint *n, uint64_t bound,
                              uint64_t **primes_out, uint64_t **roots_out, size_t *len_out,
                              BigUint *div_out) {
    size_t nall = 0;
    uint64_t *all = primes_upto(bound, &nall);
    uint64_t *primes = (uint64_t *)malloc((nall / 2 + 16) * sizeof(uint64_t));
    uint64_t *roots = (uint64_t *)malloc((nall / 2 + 16) * sizeof(uint64_t));
    if (!primes || !roots) abort();
    size_t cap = nall / 2 + 16;
    size_t len = 0;

    for (size_t i = 0; i < nall; i++) {
        uint64_t p = all[i];
        uint64_t rem = bu_mod_u64(n, p);
        if (rem == 0) {
            bu_set_u64(div_out, p);
            free(all);
            free(primes);
            free(roots);
            return false;
        }
        if (p == 2) {
            primes[len] = 2;
            roots[len] = 1;
            len++;
            continue;
        }
        int64_t r = sqrt_mod_prime(rem, p);
        if (r >= 0) {
            if (len == cap) {
                cap *= 2;
                primes = (uint64_t *)realloc(primes, cap * sizeof(uint64_t));
                roots = (uint64_t *)realloc(roots, cap * sizeof(uint64_t));
                if (!primes || !roots) abort();
            }
            primes[len] = p;
            roots[len] = (uint64_t)r;
            len++;
        }
    }
    free(all);
    *primes_out = primes;
    *roots_out = roots;
    *len_out = len;
    return true;
}

int log_scale_for(int log2_q_ref) {
    return (log2_q_ref < LOG_SCALE_FALLBACK_BITS) ? LOG_SCALE : 1;
}

uint8_t *scaled_logs(const uint64_t *primes, size_t nprimes, int scale) {
    uint8_t *logs = (uint8_t *)malloc(nprimes ? nprimes : 1);
    if (!logs) abort();
    double s = (double)scale;
    for (size_t i = 0; i < nprimes; i++) {
        logs[i] = (uint8_t)lrint(log2((double)primes[i]) * s);
    }
    return logs;
}

size_t sieve_start_index(const uint64_t *primes, size_t nprimes, uint64_t bound, size_t s) {
    if (s == 0 || bound < SIEVE_SKIP_MIN_BOUND) return 0;
    size_t k = 0;
    while (k < nprimes && primes[k] <= SIEVE_SKIP_MAX) k++;
    return k;
}

uint64_t lp_bound_with(uint64_t bound, uint64_t lp_multiplier) {
    if (lp_multiplier == 0) return 0;
    u128 b_sq = (u128)bound * (u128)bound;
    u128 b_mul = (u128)bound * (u128)lp_multiplier;
    u128 lim = b_sq < b_mul ? b_sq : b_mul;
    return lim > UINT64_MAX ? UINT64_MAX : (uint64_t)lim;
}

uint64_t lp_bound(uint64_t bound) {
    return lp_bound_with(bound, LP_MULTIPLIER);
}

int lp_slack_units(uint64_t bound, int scale, uint64_t lp_multiplier) {
    uint64_t limit = lp_bound_with(bound, lp_multiplier);
    if (limit == 0 || LP_SLACK_FACTOR == 0) return 0;
    uint64_t ratio = limit / bound;
    int bits = ratio ? (64 - __builtin_clzll(ratio)) : 0;
    return LP_SLACK_FACTOR * bits * scale / 100;
}

/* ---- Precomputed Granlund-Montgomery exact-divisibility tables ---- */
typedef struct {
    uint64_t *pinv64;
    uint64_t *pmax64;
    u128 *pinv128;
    u128 *pmax128;
} DivTables;

static void divtables_init(DivTables *dt, const uint64_t *primes, size_t nprimes) {
    dt->pinv64 = (uint64_t *)malloc((nprimes ? nprimes : 1) * sizeof(uint64_t));
    dt->pmax64 = (uint64_t *)malloc((nprimes ? nprimes : 1) * sizeof(uint64_t));
    dt->pinv128 = (u128 *)malloc((nprimes ? nprimes : 1) * sizeof(u128));
    dt->pmax128 = (u128 *)malloc((nprimes ? nprimes : 1) * sizeof(u128));
    if (!dt->pinv64 || !dt->pmax64 || !dt->pinv128 || !dt->pmax128) abort();

    const u128 U128_MAX = ~(u128)0;
    for (size_t k = 0; k < nprimes; k++) {
        uint64_t p = primes[k];
        if (p == 2) {
            dt->pinv64[k] = 0;
            dt->pmax64[k] = 0;
            dt->pinv128[k] = 0;
            dt->pmax128[k] = 0;
            continue;
        }
        uint64_t inv64 = 1;
        for (int i = 0; i < 6; i++) inv64 *= 2ULL - p * inv64;
        dt->pinv64[k] = inv64;
        dt->pmax64[k] = UINT64_MAX / p;

        u128 inv128 = (u128)inv64;
        inv128 *= (u128)2 - (u128)p * inv128;
        dt->pinv128[k] = inv128;
        dt->pmax128[k] = U128_MAX / (u128)p;
    }
}

static void divtables_free(DivTables *dt) {
    free(dt->pinv64);
    free(dt->pmax64);
    free(dt->pinv128);
    free(dt->pmax128);
}

/* ---- Sieve inner loop + vectorized-friendly block threshold scan ---- */
typedef struct {
    size_t *items;
    size_t len;
    size_t cap;
} SizeVec;

static inline void sizevec_push(SizeVec *v, size_t x) {
    if (v->len == v->cap) {
        size_t nc = v->cap ? v->cap * 2 : 1024;
        size_t *p = (size_t *)realloc(v->items, nc * sizeof(size_t));
        if (!p) abort();
        v->items = p;
        v->cap = nc;
    }
    v->items[v->len++] = x;
}

static void sieve_poly(uint8_t * __restrict__ acc, size_t length, SizeVec *hits,
                       const uint64_t * __restrict__ primes, size_t nprimes,
                       const uint8_t * __restrict__ logs,
                       const int32_t * __restrict__ soln1,
                       const int32_t * __restrict__ soln2,
                       int threshold, size_t start_k) {
    memset(acc, 0, length);
    hits->len = 0;

    for (size_t k = start_k; k < nprimes; k++) {
        int32_t r1 = soln1[k];
        if (r1 < 0) continue;
        size_t p = (size_t)primes[k];
        uint8_t lp = logs[k];
        if (p == 2) {
            for (size_t pos = (size_t)r1; pos < length; pos += 2) {
                acc[pos] = (uint8_t)(acc[pos] + lp);
            }
            continue;
        }
        for (size_t pos = (size_t)r1; pos < length; pos += p) {
            acc[pos] = (uint8_t)(acc[pos] + lp);
        }
        for (size_t pos2 = (size_t)soln2[k]; pos2 < length; pos2 += p) {
            acc[pos2] = (uint8_t)(acc[pos2] + lp);
        }
    }

    if (threshold <= 0) {
        if (hits->cap < length) {
            hits->items = (size_t *)realloc(hits->items, length * sizeof(size_t));
            if (!hits->items) abort();
            hits->cap = length;
        }
        for (size_t i = 0; i < length; i++) hits->items[i] = i;
        hits->len = length;
    } else if (threshold <= 255) {
        uint8_t thr = (uint8_t)threshold;
        size_t i = 0;
        for (; i + 64 <= length; i += 64) {
            uint8_t mx = 0;
            for (size_t j = 0; j < 64; j++) {
                uint8_t v = acc[i + j];
                if (v > mx) mx = v;
            }
            if (mx >= thr) {
                for (size_t j = 0; j < 64; j++) {
                    if (acc[i + j] >= thr) sizevec_push(hits, i + j);
                }
            }
        }
        for (; i < length; i++) {
            if (acc[i] >= thr) sizevec_push(hits, i);
        }
    }
}

/* ---- Trial factoring with Granlund-Montgomery exact divisibility ---- */

static inline uint64_t continue_factor_u64(uint64_t q, size_t start_k,
                                           size_t nprimes, const DivTables *dt,
                                           uint64_t limit, ExpPair *out, size_t *out_len) {
    const uint64_t * __restrict__ pinv = dt->pinv64;
    const uint64_t * __restrict__ pmax = dt->pmax64;
    size_t nout = *out_len;
    for (size_t k = start_k; k < nprimes; k++) {
        uint64_t inv = pinv[k];
        uint64_t mx = pmax[k];
        uint64_t q1 = q * inv;
        if (q1 <= mx) {
            uint16_t e = 1;
            q = q1;
            for (;;) {
                uint64_t q2 = q * inv;
                if (q2 <= mx) {
                    e++;
                    q = q2;
                } else {
                    break;
                }
            }
            out[nout++] = (ExpPair){ (uint32_t)(k + 1), e };
            if (q == 1) {
                *out_len = nout;
                return 1;
            }
        }
    }
    *out_len = nout;
    return (limit > 0 && q <= limit) ? q : 0;
}

static inline uint64_t try_factor_u64(uint64_t q, const uint64_t *primes, size_t nprimes,
                                      const DivTables *dt, uint64_t limit,
                                      ExpPair *out, size_t *out_len) {
    size_t nout = 0;
    size_t start_k = 0;
    if (nprimes > 0 && primes[0] == 2) {
        unsigned tz = (unsigned)__builtin_ctzll(q);
        if (tz > 0) {
            q >>= tz;
            out[nout++] = (ExpPair){ 1U, (uint16_t)tz };
            if (q == 1) {
                *out_len = nout;
                return 1;
            }
        }
        start_k = 1;
    }
    *out_len = nout;
    return continue_factor_u64(q, start_k, nprimes, dt, limit, out, out_len);
}

static uint64_t continue_factor_u128(u128 q, size_t start_k,
                                     size_t nprimes, const DivTables *dt,
                                     uint64_t limit, ExpPair *out, size_t *out_len) {
    if (q <= UINT64_MAX) {
        return continue_factor_u64((uint64_t)q, start_k, nprimes, dt, limit, out, out_len);
    }
    const u128 * __restrict__ pinv = dt->pinv128;
    const u128 * __restrict__ pmax = dt->pmax128;
    size_t nout = *out_len;
    for (size_t k = start_k; k < nprimes; k++) {
        u128 inv = pinv[k];
        u128 mx = pmax[k];
        u128 q1 = q * inv;
        if (q1 <= mx) {
            uint16_t e = 1;
            q = q1;
            for (;;) {
                u128 q2 = q * inv;
                if (q2 <= mx) {
                    e++;
                    q = q2;
                } else {
                    break;
                }
            }
            out[nout++] = (ExpPair){ (uint32_t)(k + 1), e };
            if (q == 1) {
                *out_len = nout;
                return 1;
            }
            if (q <= UINT64_MAX) {
                *out_len = nout;
                return continue_factor_u64((uint64_t)q, k + 1, nprimes, dt, limit, out, out_len);
            }
        }
    }
    *out_len = nout;
    return (limit > 0 && q <= (u128)limit) ? (uint64_t)q : 0;
}

static uint64_t try_factor_u128(u128 q, const uint64_t *primes, size_t nprimes,
                                const DivTables *dt, uint64_t limit,
                                ExpPair *out, size_t *out_len) {
    if (q <= UINT64_MAX) {
        return try_factor_u64((uint64_t)q, primes, nprimes, dt, limit, out, out_len);
    }
    size_t nout = 0;
    size_t start_k = 0;
    if (nprimes > 0 && primes[0] == 2) {
        uint64_t lo = (uint64_t)q;
        unsigned tz = lo ? (unsigned)__builtin_ctzll(lo) : (64U + (unsigned)__builtin_ctzll((uint64_t)(q >> 64)));
        if (tz > 0) {
            q >>= tz;
            out[nout++] = (ExpPair){ 1U, (uint16_t)tz };
            if (q == 1) {
                *out_len = nout;
                return 1;
            }
            if (q <= UINT64_MAX) {
                *out_len = nout;
                return continue_factor_u64((uint64_t)q, 1, nprimes, dt, limit, out, out_len);
            }
        }
        start_k = 1;
    }
    *out_len = nout;
    return continue_factor_u128(q, start_k, nprimes, dt, limit, out, out_len);
}

static uint64_t try_factor_biguint(BigUint *q, const uint64_t *primes, size_t nprimes,
                                   const DivTables *dt, uint64_t limit,
                                   ExpPair *out, size_t *out_len) {
    if (bu_fits_u128(q)) {
        return try_factor_u128(bu_to_u128(q), primes, nprimes, dt, limit, out, out_len);
    }
    size_t nout = 0;
    BigUint quot;
    bu_init(&quot);
    for (size_t k = 0; k < nprimes; k++) {
        uint64_t p = primes[k];
        if (p == 2) {
            size_t tz = bu_ctz(q);
            if (tz > 0) {
                bu_shr(q, q, tz);
                out[nout++] = (ExpPair){ (uint32_t)(k + 1), (uint16_t)tz };
                if (bu_is_one(q)) {
                    bu_free(&quot);
                    *out_len = nout;
                    return 1;
                }
                if (bu_fits_u128(q)) {
                    u128 u = bu_to_u128(q);
                    bu_free(&quot);
                    *out_len = nout;
                    return continue_factor_u128(u, k + 1, nprimes, dt, limit, out, out_len);
                }
            }
            continue;
        }
        if (bu_mod_u64(q, p) == 0) {
            uint16_t e = 1;
            bu_divmod_u64(q, q, p);
            while (bu_mod_u64(q, p) == 0) {
                e++;
                bu_divmod_u64(q, q, p);
            }
            out[nout++] = (ExpPair){ (uint32_t)(k + 1), e };
            if (bu_is_one(q)) {
                bu_free(&quot);
                *out_len = nout;
                return 1;
            }
            if (bu_fits_u128(q)) {
                u128 u = bu_to_u128(q);
                bu_free(&quot);
                *out_len = nout;
                return continue_factor_u128(u, k + 1, nprimes, dt, limit, out, out_len);
            }
        }
    }
    bu_free(&quot);
    *out_len = nout;
    if (limit > 0 && bu_fits_u64(q)) {
        uint64_t u = bu_to_u64(q);
        if (u <= limit) return u;
    }
    return 0;
}

/* ---- Exponent merging and parity vectors ---- */

static ExpPair *build_full_exponents(bool sign_bit, const ExpPair *prime_exps, size_t npe,
                                     const size_t *a_indices, size_t s, size_t *out_len) {
    ExpPair *out = (ExpPair *)malloc((npe + s + 1) * sizeof(ExpPair));
    if (!out) abort();
    size_t len = 0;
    if (sign_bit) out[len++] = (ExpPair){ 0U, 1U };
    size_t i = 0, j = 0;
    while (i < npe && j < s) {
        uint32_t ai = (uint32_t)(a_indices[j] + 1);
        if (prime_exps[i].idx < ai) {
            out[len++] = prime_exps[i++];
        } else if (prime_exps[i].idx > ai) {
            out[len++] = (ExpPair){ ai, 1U };
            j++;
        } else {
            out[len++] = (ExpPair){ prime_exps[i].idx, (uint16_t)(prime_exps[i].exp + 1) };
            i++;
            j++;
        }
    }
    while (i < npe) out[len++] = prime_exps[i++];
    while (j < s) out[len++] = (ExpPair){ (uint32_t)(a_indices[j++] + 1), 1U };
    *out_len = len;
    return out;
}

static ExpPair *merge_exponents(const ExpPair *a, size_t na, const ExpPair *b, size_t nb, size_t *out_len) {
    ExpPair *out = (ExpPair *)malloc((na + nb) * sizeof(ExpPair));
    if (!out) abort();
    size_t len = 0, i = 0, j = 0;
    while (i < na && j < nb) {
        if (a[i].idx < b[j].idx) {
            out[len++] = a[i++];
        } else if (a[i].idx > b[j].idx) {
            out[len++] = b[j++];
        } else {
            out[len++] = (ExpPair){ a[i].idx, (uint16_t)(a[i].exp + b[j].exp) };
            i++;
            j++;
        }
    }
    while (i < na) out[len++] = a[i++];
    while (j < nb) out[len++] = b[j++];
    *out_len = len;
    return out;
}

static uint64_t *parity_bits(const ExpPair *exps, size_t nexps, size_t parity_words) {
    uint64_t *mask = (uint64_t *)calloc(parity_words, sizeof(uint64_t));
    if (!mask) abort();
    for (size_t i = 0; i < nexps; i++) {
        if (exps[i].exp & 1U) {
            size_t idx = (size_t)exps[i].idx;
            mask[idx >> 6] |= (1ULL << (idx & 63));
        }
    }
    return mask;
}

/* ---- Stage 6 & 7: square pair and split ---- */

static void square_pair(const BigUint *n, const uint64_t *primes, size_t nprimes,
                        const RelVec *relations, const BitVec *dep,
                        BigUint *x_out, BigUint *y_out) {
    bu_set_u64(x_out, 1);
    bu_set_u64(y_out, 1);
    uint32_t *totals = (uint32_t *)calloc(nprimes + 1, sizeof(uint32_t));
    if (!totals) abort();

    for (size_t w = 0; w < dep->len; w++) {
        uint64_t bits = dep->words[w];
        size_t base = w << 6;
        while (bits != 0) {
            unsigned tz = (unsigned)__builtin_ctzll(bits);
            size_t j = base + tz;
            const Relation *rel = &relations->items[j];
            bu_mod_mul(x_out, x_out, &rel->k, n);
            if (rel->cofactor != 1) {
                bu_mod_mul_u64(y_out, y_out, rel->cofactor, n);
            }
            for (size_t e = 0; e < rel->nexps; e++) {
                totals[rel->exps[e].idx] += rel->exps[e].exp;
            }
            bits &= bits - 1;
        }
    }

    BigUint factor;
    bu_init(&factor);
    for (size_t k = 0; k < nprimes; k++) {
        uint32_t t = totals[k + 1];
        if (t > 0) {
            uint32_t half = t >> 1;
            if (half == 1) {
                bu_mod_mul_u64(y_out, y_out, primes[k], n);
            } else {
                bu_mod_pow_u64(&factor, primes[k], half, n);
                bu_mod_mul(y_out, y_out, &factor, n);
            }
        }
    }
    bu_free(&factor);
    free(totals);
}

static bool split_xy(const BigUint *n, const BigUint *x, const BigUint *y, BigUint *d_out) {
    BigUint diff, d;
    bu_init(&diff);
    bu_init(&d);
    if (bu_cmp(x, y) >= 0) bu_sub(&diff, x, y);
    else bu_sub(&diff, y, x);
    bu_gcd(&d, &diff, n);
    if (!bu_is_one(&d) && bu_cmp(&d, n) != 0) {
        bu_move(d_out, &d);
        bu_free(&diff);
        return true;
    }
    bu_add(&diff, x, y);
    bu_gcd(&d, &diff, n);
    if (!bu_is_one(&d) && bu_cmp(&d, n) != 0) {
        bu_move(d_out, &d);
        bu_free(&diff);
        return true;
    }
    bu_free(&diff);
    bu_free(&d);
    return false;
}

static bool test_dependency(const BigUint *n, const uint64_t *primes, size_t nprimes,
                            const RelVec *relations, BitVec dep, DepVec *earlier,
                            Profile *prof, BigUint *d_out) {
    DepVec cands = { NULL, 0, 0 };
    depvec_push(&cands, bv_clone(&dep));
    size_t len = earlier->len;

    size_t w1_lim = len < MAX_COMBINATIONS_PER_DEPENDENCY ? len : MAX_COMBINATIONS_PER_DEPENDENCY;
    for (size_t i = 0; i < w1_lim; i++) {
        depvec_push(&cands, bv_xor(&dep, &earlier->items[i]));
    }
    if (MAX_COMBINATION_WEIGHT >= 3 && len >= 2) {
        size_t taken = 0;
        for (size_t i = 0; i < len && taken < MAX_COMBINATIONS_PER_DEPENDENCY; i++) {
            BitVec vi = bv_xor(&dep, &earlier->items[i]);
            for (size_t j = i + 1; j < len && taken < MAX_COMBINATIONS_PER_DEPENDENCY; j++) {
                depvec_push(&cands, bv_xor(&vi, &earlier->items[j]));
                taken++;
            }
            bv_free(&vi);
        }
    }

    depvec_push(earlier, dep);

    BigUint x, y;
    bu_init(&x);
    bu_init(&y);
    bool found = false;
    for (size_t i = 0; i < cands.len; i++) {
        prof->deps_tried++;
        square_pair(n, primes, nprimes, relations, &cands.items[i], &x, &y);
        if (split_xy(n, &x, &y, d_out)) {
            found = true;
            break;
        }
    }
    bu_free(&x);
    bu_free(&y);
    depvec_free(&cands);
    return found;
}

/* ---- SIQS polynomial initialization & hit processing ---- */

static inline int32_t rem_euclid_i128(i128 a, i128 p) {
    i128 r = a % p;
    if (r < 0) r += p;
    return (int32_t)r;
}

static void init_a_polynomial(size_t m, const uint64_t *primes, const uint64_t *roots, size_t nprimes,
                              const size_t *a_indices, size_t s,
                              int32_t *soln1, int32_t *soln2, int32_t **b_ainv,
                              BigUint *a_out, BigInt *b_out, BigUint *b_list) {
    bu_set_u64(a_out, 1);
    for (size_t i = 0; i < s; i++) {
        bu_mul_u64(a_out, a_out, primes[a_indices[i]]);
    }

    BigUint b_uint, a_l;
    bu_init(&b_uint);
    bu_init(&a_l);
    for (size_t l = 0; l < s; l++) {
        uint64_t q = primes[a_indices[l]];
        uint64_t t_q = roots[a_indices[l]];
        bu_divmod_u64(&a_l, a_out, q);
        uint64_t a_l_mod_q = bu_mod_u64(&a_l, q);
        uint64_t inv = mod_inverse_u64(a_l_mod_q, q);
        uint64_t gamma = (uint64_t)(((u128)t_q * (u128)inv) % (u128)q);
        if (gamma > q / 2) gamma = q - gamma;
        bu_mul_u64(&b_list[l], &a_l, gamma);
        bu_add(&b_uint, &b_uint, &b_list[l]);
    }
    bu_free(&a_l);

    size_t b_odd = bu_is_odd(&b_uint) ? 1 : 0;
    i128 m_i = (i128)m;
    size_t a_pos = 0;

    for (size_t k = 0; k < nprimes; k++) {
        if (a_pos < s && a_indices[a_pos] == k) {
            soln1[k] = -1;
            soln2[k] = -1;
            a_pos++;
            continue;
        }
        uint64_t p = primes[k];
        if (p == 2) {
            int32_t r = (int32_t)((1 + m + b_odd) & 1U);
            soln1[k] = r;
            soln2[k] = r;
            continue;
        }
        uint64_t a_mod_p = bu_mod_u64(a_out, p);
        i128 a_inv = (i128)mod_inverse_u64(a_mod_p, p);
        i128 t_p = (i128)roots[k];
        i128 b_mod = (i128)bu_mod_u64(&b_uint, p);
        i128 p_i = (i128)p;
        soln1[k] = rem_euclid_i128(a_inv * (t_p - b_mod) + m_i, p_i);
        soln2[k] = rem_euclid_i128(a_inv * (-t_p - b_mod) + m_i, p_i);
        for (size_t l = 1; l < s; l++) {
            i128 bl_mod = (i128)bu_mod_u64(&b_list[l], p);
            b_ainv[l][k] = (int32_t)((2 * bl_mod * a_inv) % p_i);
        }
    }

    bi_set_bu(b_out, &b_uint, false);
    bu_free(&b_uint);
}

static void i128_mod_bu(BigUint *out, i128 val, const BigUint *n) {
    BigUint mag;
    bu_init(&mag);
    if (val >= 0) {
        bu_set_u128(&mag, (u128)val);
        bu_mod(out, &mag, n);
    } else {
        u128 abs_v = (u128)(-(val + 1)) + 1;
        bu_set_u128(&mag, abs_v);
        BigUint r;
        bu_init(&r);
        bu_mod(&r, &mag, n);
        if (bu_is_zero(&r)) bu_set_zero(out);
        else bu_sub(out, n, &r);
        bu_free(&r);
    }
    bu_free(&mag);
}

static bool process_poly_hits(
    const BigUint *n,
    const BigUint *a,
    const BigInt *a_int,
    const BigInt *b,
    const BigInt *c,
    size_t m,
    const size_t *a_indices,
    size_t s,
    const SizeVec *hits,
    const uint64_t *primes,
    size_t nprimes,
    const DivTables *dt,
    uint64_t limit,
    size_t parity_words,
    HubTable *hubs,
    BuSet *seen_lhs,
    RelVec *relations,
    IncrementalBasis *basis,
    DepVec *dependencies,
    ExpPair *exp_scratch,
    Profile *prof,
    BigUint *d_out
) {
    bool fast_i128 = (bu_bitlen(a) <= 90 && bi_bitlen(b) <= 105 && bi_bitlen(c) <= 124);
    i128 a_128 = 0, b_128 = 0, two_b_128 = 0, c_128 = 0;
    BigInt two_b_big, ax, tmp, q_big;
    bi_init(&two_b_big);
    bi_init(&ax);
    bi_init(&tmp);
    bi_init(&q_big);

    if (fast_i128) {
        a_128 = (i128)bu_to_u128(a);
        b_128 = bi_to_i128(b);
        two_b_128 = b_128 << 1;
        c_128 = bi_to_i128(c);
    } else {
        bu_shl(&two_b_big.mag, &b->mag, 1);
        two_b_big.neg = b->neg;
    }

    BigUint lhs, n_minus_lhs, q_abs_big;
    bu_init(&lhs);
    bu_init(&n_minus_lhs);
    bu_init(&q_abs_big);

    bool found = false;
    for (size_t hi = 0; hi < hits->len; hi++) {
        uint64_t t0 = now_ns();
        int64_t x_i64 = (int64_t)hits->items[hi] - (int64_t)m;
        bool sign_bit = false;
        uint64_t cof = 0;
        size_t n_exps = 0;

        if (fast_i128) {
            i128 x = (i128)x_i64;
            i128 q_val = (a_128 * x + two_b_128) * x + c_128;
            if (q_val == 0) {
                profile_add(prof, STAGE_SIEVE, t0);
                continue;
            }
            sign_bit = (q_val < 0);
            u128 q_abs = sign_bit ? ((u128)(-(q_val + 1)) + 1) : (u128)q_val;
            cof = try_factor_u128(q_abs, primes, nprimes, dt, limit, exp_scratch, &n_exps);
            if (cof == 0) {
                profile_add(prof, STAGE_SIEVE, t0);
                continue;
            }
            i128_mod_bu(&lhs, a_128 * x + b_128, n);
        } else {
            bi_mul_i64(&ax, a_int, x_i64);
            bi_add(&tmp, &ax, &two_b_big);
            bi_mul_i64(&q_big, &tmp, x_i64);
            bi_add(&q_big, &q_big, c);
            if (bi_is_zero(&q_big)) {
                profile_add(prof, STAGE_SIEVE, t0);
                continue;
            }
            sign_bit = q_big.neg;
            bu_copy(&q_abs_big, &q_big.mag);
            cof = try_factor_biguint(&q_abs_big, primes, nprimes, dt, limit, exp_scratch, &n_exps);
            if (cof == 0) {
                profile_add(prof, STAGE_SIEVE, t0);
                continue;
            }
            bi_add(&tmp, &ax, b);
            bi_mod_bu(&lhs, &tmp, n);
        }

        bu_sub(&n_minus_lhs, n, &lhs);
        const BigUint *canon = (bu_cmp(&lhs, &n_minus_lhs) <= 0) ? &lhs : &n_minus_lhs;
        if (!buset_insert(seen_lhs, canon)) {
            profile_add(prof, STAGE_SIEVE, t0);
            continue;
        }

        size_t full_len = 0;
        ExpPair *full_exps = build_full_exponents(sign_bit, exp_scratch, n_exps, a_indices, s, &full_len);

        Relation rel;
        bu_init(&rel.k);
        if (cof == 1) {
            bu_copy(&rel.k, &lhs);
            rel.exps = full_exps;
            rel.nexps = full_len;
            rel.cofactor = 1;
        } else {
            prof->partial_relations++;
            const Relation *hub = hub_get(hubs, cof);
            if (hub != NULL) {
                bu_mod_mul(&rel.k, &hub->k, &lhs, n);
                rel.exps = merge_exponents(hub->exps, hub->nexps, full_exps, full_len, &rel.nexps);
                rel.cofactor = cof;
                free(full_exps);
                prof->combined_relations++;
            } else {
                bu_copy(&rel.k, &lhs);
                rel.exps = full_exps;
                rel.nexps = full_len;
                rel.cofactor = cof;
                hub_insert(hubs, cof, rel);
                profile_add(prof, STAGE_SIEVE, t0);
                continue;
            }
        }

        uint64_t *parity = parity_bits(rel.exps, rel.nexps, parity_words);
        relvec_push(relations, rel);
        prof->relations = relations->len;
        profile_add(prof, STAGE_SIEVE, t0);

        uint64_t t_gf2 = now_ns();
        BitVec dep;
        bool has_dep = gf2_add(basis, parity, &dep);
        profile_add(prof, STAGE_GF2, t_gf2);

        if (has_dep) {
            uint64_t t_ex = now_ns();
            bool ok = test_dependency(n, primes, nprimes, relations, dep, dependencies, prof, d_out);
            profile_add(prof, STAGE_EXTRACT, t_ex);
            if (ok) {
                found = true;
                break;
            }
        }
    }

    bi_free(&two_b_big);
    bi_free(&ax);
    bi_free(&tmp);
    bi_free(&q_big);
    bu_free(&lhs);
    bu_free(&n_minus_lhs);
    bu_free(&q_abs_big);
    return found;
}

/* Returns: 1 = divisor found in d_out, 0 = none found (retry with 2*B). */
static int attempt(const BigUint *n, uint64_t bound, const SieveParams *params, Profile *prof, BigUint *d_out) {
    profile_begin_attempt(prof, bound);
    size_t m = params->half_width;
    size_t length = 2 * m + 1;

    BigUint half_n, sq_half, q_ref;
    bu_init(&half_n);
    bu_init(&sq_half);
    bu_init(&q_ref);
    bu_shr(&half_n, n, 1);
    bu_isqrt(&sq_half, &half_n);
    bu_mul_u64(&q_ref, &sq_half, (uint64_t)m);
    if (bu_is_zero(&q_ref)) bu_set_u64(&q_ref, 1);
    int log2_q_ref = (int)bu_bitlen(&q_ref) - 1;
    int scale = log_scale_for(log2_q_ref);
    bu_free(&half_n);
    bu_free(&sq_half);
    bu_free(&q_ref);

    uint64_t t0 = now_ns();
    uint64_t *primes = NULL, *roots = NULL;
    size_t nprimes = 0;
    if (!build_factor_base(n, bound, &primes, &roots, &nprimes, d_out)) {
        profile_add(prof, STAGE_FACTOR_BASE, t0);
        return 1;
    }
    if (nprimes == 0) {
        free(primes);
        free(roots);
        profile_add(prof, STAGE_FACTOR_BASE, t0);
        return 0;
    }
    uint8_t *logs = scaled_logs(primes, nprimes, scale);
    DivTables dt;
    divtables_init(&dt, primes, nprimes);
    profile_add(prof, STAGE_FACTOR_BASE, t0);

    size_t fb_size = nprimes + 1;
    prof->fb_size = fb_size;
    size_t parity_words = (fb_size + 63) >> 6;

    double slack = EXTRA_SLACK_BITS + SLACK_FACTOR * log2((double)bound);
    int extra_units = lp_slack_units(bound, scale, params->lp_multiplier);
    int threshold = (int)ceil(((double)log2_q_ref - slack) * (double)scale) - extra_units;

    uint64_t base_budget = (1ULL << SIEVE_BUDGET_SHIFT) * (uint64_t)(fb_size + 16);
    uint64_t max_budget = base_budget * params->max_sieve_extensions;
    uint64_t limit = lp_bound_with(bound, params->lp_multiplier);

    IncrementalBasis basis;
    gf2_init(&basis, fb_size);
    RelVec relations = { NULL, 0, 0 };
    DepVec dependencies = { NULL, 0, 0 };
    HubTable hubs;
    hub_init(&hubs, 1024);
    BuSet seen_lhs;
    buset_init(&seen_lhs, 1024);

    uint8_t *acc = (uint8_t *)malloc(length);
    if (!acc) abort();
    SizeVec hits = { NULL, 0, 0 };
    ExpPair *exp_scratch = (ExpPair *)malloc((nprimes + 8) * sizeof(ExpPair));
    if (!exp_scratch) abort();

    BigInt n_int;
    bi_init(&n_int);
    bi_set_bu(&n_int, n, false);

    BigUint two_n, sq_two_n, a_target;
    bu_init(&two_n);
    bu_init(&sq_two_n);
    bu_init(&a_target);
    bu_shl(&two_n, n, 1);
    bu_isqrt(&sq_two_n, &two_n);
    bu_divmod_u64(&a_target, &sq_two_n, (uint64_t)m);
    bu_free(&two_n);
    bu_free(&sq_two_n);

    size_t s = 0, lo_idx = 0, hi_idx = 0;
    choose_s(primes, nprimes, &a_target, &s, &lo_idx, &hi_idx);

    int result = 0;

    if (s == 0) {
        BigUint b_u, one_u;
        BigInt b, b_sq, c, one_i;
        bu_init(&b_u);
        bu_init(&one_u);
        bi_init(&b);
        bi_init(&b_sq);
        bi_init(&c);
        bi_init(&one_i);

        bu_isqrt(&b_u, n);
        bu_set_u64(&one_u, 1);
        bi_set_bu(&one_i, &one_u, false);
        bi_set_bu(&b, &b_u, false);
        bi_mul(&b_sq, &b, &b);
        bi_sub(&c, &b_sq, &n_int);

        size_t b_odd = bu_is_odd(&b_u) ? 1 : 0;
        i128 m_i = (i128)m;
        int32_t *soln1 = (int32_t *)malloc(nprimes * sizeof(int32_t));
        int32_t *soln2 = (int32_t *)malloc(nprimes * sizeof(int32_t));
        if (!soln1 || !soln2) abort();

        for (size_t k = 0; k < nprimes; k++) {
            uint64_t p = primes[k];
            if (p == 2) {
                int32_t r = (int32_t)((1 + m + b_odd) & 1U);
                soln1[k] = r;
                soln2[k] = r;
            } else {
                i128 p_i = (i128)p;
                i128 b_mod = (i128)bu_mod_u64(&b_u, p);
                i128 t_p = (i128)roots[k];
                soln1[k] = rem_euclid_i128(t_p - b_mod + m_i, p_i);
                soln2[k] = rem_euclid_i128(-t_p - b_mod + m_i, p_i);
            }
        }
        uint64_t ts = now_ns();
        sieve_poly(acc, length, &hits, primes, nprimes, logs, soln1, soln2, threshold, 0);
        prof->polys++;
        profile_add(prof, STAGE_SIEVE, ts);

        if (process_poly_hits(n, &one_u, &one_i, &b, &c, m, NULL, 0, &hits, primes, nprimes,
                              &dt, limit, parity_words, &hubs, &seen_lhs, &relations, &basis,
                              &dependencies, exp_scratch, prof, d_out)) {
            result = 1;
        }

        free(soln1);
        free(soln2);
        bu_free(&b_u);
        bu_free(&one_u);
        bi_free(&b);
        bi_free(&b_sq);
        bi_free(&c);
        bi_free(&one_i);
    } else {
        size_t start_k = sieve_start_index(primes, nprimes, bound, s);
        size_t upd_start = start_k > 1 ? start_k : 1;
        uint64_t candidates_sieved = 0;
        size_t num_b = (size_t)1 << (s - 1);

        int32_t *soln1 = (int32_t *)malloc(nprimes * sizeof(int32_t));
        int32_t *soln2 = (int32_t *)malloc(nprimes * sizeof(int32_t));
        int32_t **b_ainv = (int32_t **)malloc(s * sizeof(int32_t *));
        if (!soln1 || !soln2 || !b_ainv) abort();
        for (size_t l = 0; l < s; l++) {
            b_ainv[l] = (int32_t *)calloc(nprimes, sizeof(int32_t));
            if (!b_ainv[l]) abort();
        }

        BigUint a;
        BigInt a_int, b, b_sq, num_c, c;
        bu_init(&a);
        bi_init(&a_int);
        bi_init(&b);
        bi_init(&b_sq);
        bi_init(&num_c);
        bi_init(&c);

        BigUint b_list[A_MAX_FACTORS];
        BigInt two_b_list[A_MAX_FACTORS];
        for (size_t l = 0; l < s; l++) {
            bu_init(&b_list[l]);
            bi_init(&two_b_list[l]);
        }

        ATupleIter aiter;
        aiter_init(&aiter, primes, &a_target, s, lo_idx, hi_idx);
        size_t a_indices[A_MAX_FACTORS];

        while (candidates_sieved < max_budget && aiter_next(&aiter, a_indices)) {
            uint64_t ti = now_ns();
            init_a_polynomial(m, primes, roots, nprimes, a_indices, s,
                              soln1, soln2, b_ainv, &a, &b, b_list);
            bi_set_bu(&a_int, &a, false);
            for (size_t l = 0; l < s; l++) {
                bu_shl(&two_b_list[l].mag, &b_list[l], 1);
                two_b_list[l].neg = false;
            }
            profile_add(prof, STAGE_SIEVE, ti);

            for (size_t poly_idx = 0; poly_idx < num_b; poly_idx++) {
                if (candidates_sieved >= max_budget) break;
                if (poly_idx > 0) {
                    uint64_t tu = now_ns();
                    size_t nu = (size_t)__builtin_ctzll((uint64_t)poly_idx) + 1;
                    const int32_t *delta_row = b_ainv[nu];
                    if (((poly_idx >> nu) & 1U) == 0) {
                        bi_sub(&b, &b, &two_b_list[nu]);
                        for (size_t k = upd_start; k < nprimes; k++) {
                            int32_t r1 = soln1[k];
                            if (r1 < 0) continue;
                            int32_t p = (int32_t)primes[k];
                            int32_t d = delta_row[k];
                            int32_t nr1 = r1 + d;
                            if (nr1 >= p) nr1 -= p;
                            soln1[k] = nr1;
                            int32_t nr2 = soln2[k] + d;
                            if (nr2 >= p) nr2 -= p;
                            soln2[k] = nr2;
                        }
                    } else {
                        bi_add(&b, &b, &two_b_list[nu]);
                        for (size_t k = upd_start; k < nprimes; k++) {
                            int32_t r1 = soln1[k];
                            if (r1 < 0) continue;
                            int32_t p = (int32_t)primes[k];
                            int32_t d = delta_row[k];
                            int32_t nr1 = r1 - d;
                            if (nr1 < 0) nr1 += p;
                            soln1[k] = nr1;
                            int32_t nr2 = soln2[k] - d;
                            if (nr2 < 0) nr2 += p;
                            soln2[k] = nr2;
                        }
                    }
                    profile_add(prof, STAGE_SIEVE, tu);
                }

                bi_mul(&b_sq, &b, &b);
                bi_sub(&num_c, &b_sq, &n_int);
                bi_div_exact_bu(&c, &num_c, &a);

                uint64_t ts = now_ns();
                sieve_poly(acc, length, &hits, primes, nprimes, logs, soln1, soln2, threshold, start_k);
                prof->polys++;
                candidates_sieved += (uint64_t)length;
                profile_add(prof, STAGE_SIEVE, ts);

                if (process_poly_hits(n, &a, &a_int, &b, &c, m, a_indices, s, &hits,
                                      primes, nprimes, &dt, limit, parity_words,
                                      &hubs, &seen_lhs, &relations, &basis, &dependencies,
                                      exp_scratch, prof, d_out)) {
                    result = 1;
                    break;
                }
            }
            if (result) break;
        }

        aiter_free(&aiter);
        for (size_t l = 0; l < s; l++) {
            bu_free(&b_list[l]);
            bi_free(&two_b_list[l]);
            free(b_ainv[l]);
        }
        free(b_ainv);
        free(soln1);
        free(soln2);
        bu_free(&a);
        bi_free(&a_int);
        bi_free(&b);
        bi_free(&b_sq);
        bi_free(&num_c);
        bi_free(&c);
    }

    bu_free(&a_target);
    bi_free(&n_int);
    free(exp_scratch);
    free(hits.items);
    free(acc);
    buset_free(&seen_lhs);
    hub_free(&hubs);
    depvec_free(&dependencies);
    relvec_free(&relations);
    gf2_free(&basis);
    divtables_free(&dt);
    free(logs);
    free(primes);
    free(roots);
    return result;
}

bool sieve_factor(const BigUint *n, uint64_t initial_bound, Profile *prof, BigUint *d_out) {
    SieveParams params = sieve_params(n);
    uint64_t b = initial_bound ? initial_bound : params.bound;
    for (int i = 0; i < MAX_BOUND_DOUBLINGS; i++) {
        if (attempt(n, b, &params, prof, d_out)) return true;
        b *= 2;
    }
    return false;
}
