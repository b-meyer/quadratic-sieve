#include "sieve.h"

#include "gf2.h"
#include "intmath.h"

#include <math.h>
#include <stdlib.h>
#include <string.h>

#if defined(QSP_SIMD) && (defined(__AVX2__) || defined(__SSE2__))
#include <immintrin.h>
#endif
#ifdef QSP_MT
#include <pthread.h>
#include <unistd.h>
#endif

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

uint64_t prime_bound(const BigUint *n) {
    double ln_n = biguint_ln(n);
    uint64_t b = (uint64_t)ceil(BOUND_FACTOR * exp(0.5 * sqrt(ln_n * log(ln_n))));
    return b < MIN_BOUND ? MIN_BOUND : b;
}

size_t sieve_half_width(const BigUint *n) {
    size_t bits = bu_bitlen(n);
    if (bits <= 40) return 2048;
    if (bits <= 64) return 4096;
    if (bits <= 96) return 8192;
    if (bits <= 120) return 16384;
    if (bits <= 145) return 32768;
    return 65536;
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

uint64_t lp_bound(uint64_t bound) {
    if (LP_MULTIPLIER == 0) return 0;
    u128 b_sq = (u128)bound * (u128)bound;
    u128 b_mul = (u128)bound * (u128)LP_MULTIPLIER;
    u128 lim = b_sq < b_mul ? b_sq : b_mul;
    return lim > UINT64_MAX ? UINT64_MAX : (uint64_t)lim;
}

int lp_slack_units(uint64_t bound, int scale) {
    uint64_t limit = lp_bound(bound);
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

static inline void gray_update_roots_add(int32_t * __restrict__ soln1,
                                         int32_t * __restrict__ soln2,
                                         const int32_t * __restrict__ delta_row,
                                         const int32_t * __restrict__ primes32,
                                         size_t upd_start, size_t nprimes) {
    size_t k = upd_start;
#if defined(QSP_SIMD) && defined(__AVX2__)
    const __m256i ones = _mm256_set1_epi32(-1);
    for (; k + 8 <= nprimes; k += 8) {
        __m256i r1 = _mm256_loadu_si256((const __m256i *)(soln1 + k));
        __m256i r2 = _mm256_loadu_si256((const __m256i *)(soln2 + k));
        __m256i d = _mm256_loadu_si256((const __m256i *)(delta_row + k));
        __m256i pv = _mm256_loadu_si256((const __m256i *)(primes32 + k));
        __m256i neg_mask = _mm256_srai_epi32(r1, 31);

        __m256i sum1 = _mm256_add_epi32(r1, d);
        __m256i ge1 = _mm256_andnot_si256(_mm256_cmpgt_epi32(pv, sum1), ones);
        __m256i nr1 = _mm256_sub_epi32(sum1, _mm256_and_si256(ge1, pv));
        nr1 = _mm256_or_si256(_mm256_and_si256(neg_mask, r1), _mm256_andnot_si256(neg_mask, nr1));
        _mm256_storeu_si256((__m256i *)(soln1 + k), nr1);

        __m256i sum2 = _mm256_add_epi32(r2, d);
        __m256i ge2 = _mm256_andnot_si256(_mm256_cmpgt_epi32(pv, sum2), ones);
        __m256i nr2 = _mm256_sub_epi32(sum2, _mm256_and_si256(ge2, pv));
        nr2 = _mm256_or_si256(_mm256_and_si256(neg_mask, r2), _mm256_andnot_si256(neg_mask, nr2));
        _mm256_storeu_si256((__m256i *)(soln2 + k), nr2);
    }
#elif defined(QSP_SIMD) && defined(__SSE2__)
    const __m128i ones = _mm_set1_epi32(-1);
    for (; k + 4 <= nprimes; k += 4) {
        __m128i r1 = _mm_loadu_si128((const __m128i *)(soln1 + k));
        __m128i r2 = _mm_loadu_si128((const __m128i *)(soln2 + k));
        __m128i d = _mm_loadu_si128((const __m128i *)(delta_row + k));
        __m128i pv = _mm_loadu_si128((const __m128i *)(primes32 + k));
        __m128i neg_mask = _mm_srai_epi32(r1, 31);

        __m128i sum1 = _mm_add_epi32(r1, d);
        __m128i ge1 = _mm_andnot_si128(_mm_cmpgt_epi32(pv, sum1), ones);
        __m128i nr1 = _mm_sub_epi32(sum1, _mm_and_si128(ge1, pv));
        nr1 = _mm_or_si128(_mm_and_si128(neg_mask, r1), _mm_andnot_si128(neg_mask, nr1));
        _mm_storeu_si128((__m128i *)(soln1 + k), nr1);

        __m128i sum2 = _mm_add_epi32(r2, d);
        __m128i ge2 = _mm_andnot_si128(_mm_cmpgt_epi32(pv, sum2), ones);
        __m128i nr2 = _mm_sub_epi32(sum2, _mm_and_si128(ge2, pv));
        nr2 = _mm_or_si128(_mm_and_si128(neg_mask, r2), _mm_andnot_si128(neg_mask, nr2));
        _mm_storeu_si128((__m128i *)(soln2 + k), nr2);
    }
#endif
    for (; k < nprimes; k++) {
        int32_t r1 = soln1[k];
        if (r1 < 0) continue;
        int32_t p = primes32[k];
        int32_t d = delta_row[k];
        int32_t nr1 = r1 + d;
        if (nr1 >= p) nr1 -= p;
        soln1[k] = nr1;
        int32_t nr2 = soln2[k] + d;
        if (nr2 >= p) nr2 -= p;
        soln2[k] = nr2;
    }
}

static inline void gray_update_roots_sub(int32_t * __restrict__ soln1,
                                         int32_t * __restrict__ soln2,
                                         const int32_t * __restrict__ delta_row,
                                         const int32_t * __restrict__ primes32,
                                         size_t upd_start, size_t nprimes) {
    size_t k = upd_start;
#if defined(QSP_SIMD) && defined(__AVX2__)
    for (; k + 8 <= nprimes; k += 8) {
        __m256i r1 = _mm256_loadu_si256((const __m256i *)(soln1 + k));
        __m256i r2 = _mm256_loadu_si256((const __m256i *)(soln2 + k));
        __m256i d = _mm256_loadu_si256((const __m256i *)(delta_row + k));
        __m256i pv = _mm256_loadu_si256((const __m256i *)(primes32 + k));
        __m256i neg_mask = _mm256_srai_epi32(r1, 31);

        __m256i diff1 = _mm256_sub_epi32(r1, d);
        __m256i lt1 = _mm256_srai_epi32(diff1, 31);
        __m256i nr1 = _mm256_add_epi32(diff1, _mm256_and_si256(lt1, pv));
        nr1 = _mm256_or_si256(_mm256_and_si256(neg_mask, r1), _mm256_andnot_si256(neg_mask, nr1));
        _mm256_storeu_si256((__m256i *)(soln1 + k), nr1);

        __m256i diff2 = _mm256_sub_epi32(r2, d);
        __m256i lt2 = _mm256_srai_epi32(diff2, 31);
        __m256i nr2 = _mm256_add_epi32(diff2, _mm256_and_si256(lt2, pv));
        nr2 = _mm256_or_si256(_mm256_and_si256(neg_mask, r2), _mm256_andnot_si256(neg_mask, nr2));
        _mm256_storeu_si256((__m256i *)(soln2 + k), nr2);
    }
#elif defined(QSP_SIMD) && defined(__SSE2__)
    for (; k + 4 <= nprimes; k += 4) {
        __m128i r1 = _mm_loadu_si128((const __m128i *)(soln1 + k));
        __m128i r2 = _mm_loadu_si128((const __m128i *)(soln2 + k));
        __m128i d = _mm_loadu_si128((const __m128i *)(delta_row + k));
        __m128i pv = _mm_loadu_si128((const __m128i *)(primes32 + k));
        __m128i neg_mask = _mm_srai_epi32(r1, 31);

        __m128i diff1 = _mm_sub_epi32(r1, d);
        __m128i lt1 = _mm_srai_epi32(diff1, 31);
        __m128i nr1 = _mm_add_epi32(diff1, _mm_and_si128(lt1, pv));
        nr1 = _mm_or_si128(_mm_and_si128(neg_mask, r1), _mm_andnot_si128(neg_mask, nr1));
        _mm_storeu_si128((__m128i *)(soln1 + k), nr1);

        __m128i diff2 = _mm_sub_epi32(r2, d);
        __m128i lt2 = _mm_srai_epi32(diff2, 31);
        __m128i nr2 = _mm_add_epi32(diff2, _mm_and_si128(lt2, pv));
        nr2 = _mm_or_si128(_mm_and_si128(neg_mask, r2), _mm_andnot_si128(neg_mask, nr2));
        _mm_storeu_si128((__m128i *)(soln2 + k), nr2);
    }
#endif
    for (; k < nprimes; k++) {
        int32_t r1 = soln1[k];
        if (r1 < 0) continue;
        int32_t p = primes32[k];
        int32_t d = delta_row[k];
        int32_t nr1 = r1 - d;
        if (nr1 < 0) nr1 += p;
        soln1[k] = nr1;
        int32_t nr2 = soln2[k] - d;
        if (nr2 < 0) nr2 += p;
        soln2[k] = nr2;
    }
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
#if defined(QSP_SIMD) && defined(__AVX2__)
            uint16_t pat = (r1 == 0) ? (uint16_t)lp : (uint16_t)((uint16_t)lp << 8);
            __m256i vpat = _mm256_set1_epi16((short)pat);
            size_t pos = 0;
            for (; pos + 32 <= length; pos += 32) {
                __m256i v = _mm256_loadu_si256((const __m256i *)(acc + pos));
                _mm256_storeu_si256((__m256i *)(acc + pos), _mm256_add_epi8(v, vpat));
            }
            for (pos = (pos & ~(size_t)1) + (size_t)r1; pos < length; pos += 2) {
                acc[pos] = (uint8_t)(acc[pos] + lp);
            }
#else
            for (size_t pos = (size_t)r1; pos < length; pos += 2) {
                acc[pos] = (uint8_t)(acc[pos] + lp);
            }
#endif
            continue;
        }
#ifdef QSP_SIMD
        size_t p2 = p + p;
        size_t p3 = p2 + p;
        size_t p4 = p2 + p2;
        size_t pos1 = (size_t)r1;
        size_t pos2 = (size_t)soln2[k];
        while (pos1 + p3 < length && pos2 + p3 < length) {
            acc[pos1] = (uint8_t)(acc[pos1] + lp);
            acc[pos2] = (uint8_t)(acc[pos2] + lp);
            acc[pos1 + p] = (uint8_t)(acc[pos1 + p] + lp);
            acc[pos2 + p] = (uint8_t)(acc[pos2 + p] + lp);
            acc[pos1 + p2] = (uint8_t)(acc[pos1 + p2] + lp);
            acc[pos2 + p2] = (uint8_t)(acc[pos2 + p2] + lp);
            acc[pos1 + p3] = (uint8_t)(acc[pos1 + p3] + lp);
            acc[pos2 + p3] = (uint8_t)(acc[pos2 + p3] + lp);
            pos1 += p4;
            pos2 += p4;
        }
        for (; pos1 < length; pos1 += p) {
            acc[pos1] = (uint8_t)(acc[pos1] + lp);
        }
        for (; pos2 < length; pos2 += p) {
            acc[pos2] = (uint8_t)(acc[pos2] + lp);
        }
#else
        for (size_t pos = (size_t)r1; pos < length; pos += p) {
            acc[pos] = (uint8_t)(acc[pos] + lp);
        }
        for (size_t pos2 = (size_t)soln2[k]; pos2 < length; pos2 += p) {
            acc[pos2] = (uint8_t)(acc[pos2] + lp);
        }
#endif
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
#if defined(QSP_SIMD) && defined(__AVX2__)
        const __m256i vthr = _mm256_set1_epi8((char)thr);
        for (; i + 128 <= length; i += 128) {
            __m256i v0 = _mm256_loadu_si256((const __m256i *)(acc + i));
            __m256i v1 = _mm256_loadu_si256((const __m256i *)(acc + i + 32));
            __m256i v2 = _mm256_loadu_si256((const __m256i *)(acc + i + 64));
            __m256i v3 = _mm256_loadu_si256((const __m256i *)(acc + i + 96));
            __m256i mx = _mm256_max_epu8(_mm256_max_epu8(v0, v1), _mm256_max_epu8(v2, v3));
            uint32_t any = (uint32_t)_mm256_movemask_epi8(
                _mm256_cmpeq_epi8(_mm256_max_epu8(mx, vthr), mx));
            if (__builtin_expect(any != 0, 0)) {
                uint32_t m0 = (uint32_t)_mm256_movemask_epi8(_mm256_cmpeq_epi8(_mm256_max_epu8(v0, vthr), v0));
                while (m0) { int b = __builtin_ctz(m0); sizevec_push(hits, i + (size_t)b); m0 &= m0 - 1; }
                uint32_t m1 = (uint32_t)_mm256_movemask_epi8(_mm256_cmpeq_epi8(_mm256_max_epu8(v1, vthr), v1));
                while (m1) { int b = __builtin_ctz(m1); sizevec_push(hits, i + 32 + (size_t)b); m1 &= m1 - 1; }
                uint32_t m2 = (uint32_t)_mm256_movemask_epi8(_mm256_cmpeq_epi8(_mm256_max_epu8(v2, vthr), v2));
                while (m2) { int b = __builtin_ctz(m2); sizevec_push(hits, i + 64 + (size_t)b); m2 &= m2 - 1; }
                uint32_t m3 = (uint32_t)_mm256_movemask_epi8(_mm256_cmpeq_epi8(_mm256_max_epu8(v3, vthr), v3));
                while (m3) { int b = __builtin_ctz(m3); sizevec_push(hits, i + 96 + (size_t)b); m3 &= m3 - 1; }
            }
        }
        for (; i + 32 <= length; i += 32) {
            __m256i v0 = _mm256_loadu_si256((const __m256i *)(acc + i));
            uint32_t m0 = (uint32_t)_mm256_movemask_epi8(_mm256_cmpeq_epi8(_mm256_max_epu8(v0, vthr), v0));
            while (m0) { int b = __builtin_ctz(m0); sizevec_push(hits, i + (size_t)b); m0 &= m0 - 1; }
        }
#elif defined(QSP_SIMD) && defined(__SSE2__)
        const __m128i vthr = _mm_set1_epi8((char)thr);
        for (; i + 64 <= length; i += 64) {
            __m128i v0 = _mm_loadu_si128((const __m128i *)(acc + i));
            __m128i v1 = _mm_loadu_si128((const __m128i *)(acc + i + 16));
            __m128i v2 = _mm_loadu_si128((const __m128i *)(acc + i + 32));
            __m128i v3 = _mm_loadu_si128((const __m128i *)(acc + i + 48));
            __m128i mx = _mm_max_epu8(_mm_max_epu8(v0, v1), _mm_max_epu8(v2, v3));
            uint32_t any = (uint32_t)_mm_movemask_epi8(_mm_cmpeq_epi8(_mm_max_epu8(mx, vthr), mx));
            if (__builtin_expect(any != 0, 0)) {
                uint32_t m0 = (uint32_t)_mm_movemask_epi8(_mm_cmpeq_epi8(_mm_max_epu8(v0, vthr), v0));
                while (m0) { int b = __builtin_ctz(m0); sizevec_push(hits, i + (size_t)b); m0 &= m0 - 1; }
                uint32_t m1 = (uint32_t)_mm_movemask_epi8(_mm_cmpeq_epi8(_mm_max_epu8(v1, vthr), v1));
                while (m1) { int b = __builtin_ctz(m1); sizevec_push(hits, i + 16 + (size_t)b); m1 &= m1 - 1; }
                uint32_t m2 = (uint32_t)_mm_movemask_epi8(_mm_cmpeq_epi8(_mm_max_epu8(v2, vthr), v2));
                while (m2) { int b = __builtin_ctz(m2); sizevec_push(hits, i + 32 + (size_t)b); m2 &= m2 - 1; }
                uint32_t m3 = (uint32_t)_mm_movemask_epi8(_mm_cmpeq_epi8(_mm_max_epu8(v3, vthr), v3));
                while (m3) { int b = __builtin_ctz(m3); sizevec_push(hits, i + 48 + (size_t)b); m3 &= m3 - 1; }
            }
        }
#else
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
#endif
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

#ifdef QSP_MT
static size_t qsp_num_threads(void) {
    const char *env = getenv("QSP_THREADS");
    if (env && *env) {
        char *end = NULL;
        long v = strtol(env, &end, 10);
        if (end != env && v >= 1) return (size_t)(v > 64 ? 64 : v);
    }
    long ncpu = sysconf(_SC_NPROCESSORS_ONLN);
    if (ncpu < 1) return 1;
    return (size_t)(ncpu > 4 ? 4 : ncpu);
}

typedef struct {
    BigUint lhs;
    ExpPair *full_exps;
    size_t full_len;
    uint64_t cof;
} MtCandidate;

typedef struct {
    MtCandidate *items;
    size_t len;
    size_t cap;
} MtCandVec;

static void mtcandvec_push(MtCandVec *v, MtCandidate c) {
    if (v->len == v->cap) {
        size_t nc = v->cap ? v->cap * 2 : 64;
        MtCandidate *p = (MtCandidate *)realloc(v->items, nc * sizeof(MtCandidate));
        if (!p) abort();
        v->items = p;
        v->cap = nc;
    }
    v->items[v->len++] = c;
}

static void mtcandvec_free(MtCandVec *v) {
    for (size_t i = 0; i < v->len; i++) {
        bu_free(&v->items[i].lhs);
        free(v->items[i].full_exps);
    }
    free(v->items);
    v->items = NULL;
    v->len = v->cap = 0;
}

typedef struct {
    const BigUint *n;
    const BigInt *n_int;
    const BigUint *a;
    const BigInt *a_int;
    const BigInt *b0;
    const BigInt *two_b_list;
    const int32_t *soln1_0;
    const int32_t *soln2_0;
    int32_t *const *b_ainv;
    const size_t *a_indices;
    size_t s;
    size_t m;
    size_t length;
    const uint64_t *primes;
    const int32_t *primes32;
    size_t nprimes;
    const uint8_t *logs;
    const DivTables *dt;
    uint64_t limit;
    int threshold;
    size_t start_k;
    size_t upd_start;
    size_t start_poly;
    size_t end_poly;
    size_t polys_done;
    MtCandVec *poly_cands; /* array of length (end_poly - start_poly) */
} MtWorkerArgs;

static void *mt_sieve_worker(void *arg) {
    MtWorkerArgs *w = (MtWorkerArgs *)arg;
    size_t np = w->nprimes;
    uint8_t *acc = (uint8_t *)malloc(w->length);
    int32_t *soln1 = (int32_t *)malloc(np * sizeof(int32_t));
    int32_t *soln2 = (int32_t *)malloc(np * sizeof(int32_t));
    ExpPair *exp_scratch = (ExpPair *)malloc((np + 16) * sizeof(ExpPair));
    if (!acc || !soln1 || !soln2 || !exp_scratch) abort();
    memcpy(soln1, w->soln1_0, np * sizeof(int32_t));
    memcpy(soln2, w->soln2_0, np * sizeof(int32_t));

    SizeVec hits = { NULL, 0, 0 };
    BigInt b, b_sq, num_c, c, two_b_big, ax, tmp, q_big;
    BigUint lhs, q_abs_big;
    bi_init(&b);
    bi_init(&b_sq);
    bi_init(&num_c);
    bi_init(&c);
    bi_init(&two_b_big);
    bi_init(&ax);
    bi_init(&tmp);
    bi_init(&q_big);
    bu_init(&lhs);
    bu_init(&q_abs_big);

    bi_copy(&b, w->b0);
    /* Gray-code jump-ahead to w->start_poly */
    size_t g = w->start_poly ^ (w->start_poly >> 1);
    for (size_t l = 1; l < w->s; l++) {
        if ((g >> (l - 1)) & 1U) {
            bi_sub(&b, &b, &w->two_b_list[l]);
            gray_update_roots_add(soln1, soln2, w->b_ainv[l], w->primes32, w->upd_start, np);
        }
    }

    for (size_t poly_idx = w->start_poly; poly_idx < w->end_poly; poly_idx++) {
        if (poly_idx > w->start_poly) {
            size_t nu = (size_t)__builtin_ctzll((uint64_t)poly_idx) + 1;
            const int32_t *delta_row = w->b_ainv[nu];
            if (((poly_idx >> nu) & 1U) == 0) {
                bi_sub(&b, &b, &w->two_b_list[nu]);
                gray_update_roots_add(soln1, soln2, delta_row, w->primes32, w->upd_start, np);
            } else {
                bi_add(&b, &b, &w->two_b_list[nu]);
                gray_update_roots_sub(soln1, soln2, delta_row, w->primes32, w->upd_start, np);
            }
        }

        bi_mul(&b_sq, &b, &b);
        bi_sub(&num_c, &b_sq, w->n_int);
        bi_div_exact_bu(&c, &num_c, w->a);

        sieve_poly(acc, w->length, &hits, w->primes, np, w->logs, soln1, soln2, w->threshold, w->start_k);
        w->polys_done++;

        MtCandVec *out_vec = &w->poly_cands[poly_idx - w->start_poly];
        bool fast_i128 = (bu_bitlen(w->a) <= 90 && bi_bitlen(&b) <= 105 && bi_bitlen(&c) <= 124);
        i128 a_128 = 0, b_128 = 0, two_b_128 = 0, c_128 = 0;
        if (fast_i128) {
            a_128 = (i128)bu_to_u128(w->a);
            b_128 = bi_to_i128(&b);
            two_b_128 = b_128 << 1;
            c_128 = bi_to_i128(&c);
        } else {
            bu_shl(&two_b_big.mag, &b.mag, 1);
            two_b_big.neg = b.neg;
        }

        for (size_t hi = 0; hi < hits.len; hi++) {
            int64_t x_i64 = (int64_t)hits.items[hi] - (int64_t)w->m;
            bool sign_bit = false;
            uint64_t cof = 0;
            size_t n_exps = 0;

            if (fast_i128) {
                i128 x = (i128)x_i64;
                i128 q_val = (a_128 * x + two_b_128) * x + c_128;
                if (q_val == 0) continue;
                sign_bit = (q_val < 0);
                u128 q_abs = sign_bit ? ((u128)(-(q_val + 1)) + 1) : (u128)q_val;
                cof = try_factor_u128(q_abs, w->primes, np, w->dt, w->limit, exp_scratch, &n_exps);
                if (cof == 0) continue;
                i128_mod_bu(&lhs, a_128 * x + b_128, w->n);
            } else {
                bi_mul_i64(&ax, w->a_int, x_i64);
                bi_add(&tmp, &ax, &two_b_big);
                bi_mul_i64(&q_big, &tmp, x_i64);
                bi_add(&q_big, &q_big, &c);
                if (bi_is_zero(&q_big)) continue;
                sign_bit = q_big.neg;
                bu_copy(&q_abs_big, &q_big.mag);
                cof = try_factor_biguint(&q_abs_big, w->primes, np, w->dt, w->limit, exp_scratch, &n_exps);
                if (cof == 0) continue;
                bi_add(&tmp, &ax, &b);
                bi_mod_bu(&lhs, &tmp, w->n);
            }

            MtCandidate cand;
            bu_init(&cand.lhs);
            bu_copy(&cand.lhs, &lhs);
            cand.full_len = 0;
            cand.full_exps = build_full_exponents(sign_bit, exp_scratch, n_exps, w->a_indices, w->s, &cand.full_len);
            cand.cof = cof;
            mtcandvec_push(out_vec, cand);
        }
    }

    free(hits.items);
    free(acc);
    free(soln1);
    free(soln2);
    free(exp_scratch);
    bi_free(&b);
    bi_free(&b_sq);
    bi_free(&num_c);
    bi_free(&c);
    bi_free(&two_b_big);
    bi_free(&ax);
    bi_free(&tmp);
    bi_free(&q_big);
    bu_free(&lhs);
    bu_free(&q_abs_big);
    return NULL;
}

static bool merge_mt_candidates(
    const BigUint *n,
    const uint64_t *primes,
    size_t nprimes,
    size_t parity_words,
    MtCandVec *cands,
    HubTable *hubs,
    BuSet *seen_lhs,
    RelVec *relations,
    IncrementalBasis *basis,
    DepVec *dependencies,
    Profile *prof,
    BigUint *d_out
) {
    BigUint n_minus_lhs;
    bu_init(&n_minus_lhs);
    bool found = false;
    for (size_t ci = 0; ci < cands->len; ci++) {
        MtCandidate *cand = &cands->items[ci];
        uint64_t t0 = now_ns();
        bu_sub(&n_minus_lhs, n, &cand->lhs);
        const BigUint *canon = (bu_cmp(&cand->lhs, &n_minus_lhs) <= 0) ? &cand->lhs : &n_minus_lhs;
        if (!buset_insert(seen_lhs, canon)) {
            profile_add(prof, STAGE_SIEVE, t0);
            continue;
        }
        /* Transfer ownership of full_exps to Relation */
        ExpPair *full_exps = cand->full_exps;
        size_t full_len = cand->full_len;
        cand->full_exps = NULL;
        cand->full_len = 0;

        Relation rel;
        bu_init(&rel.k);
        if (cand->cof == 1) {
            bu_copy(&rel.k, &cand->lhs);
            rel.exps = full_exps;
            rel.nexps = full_len;
            rel.cofactor = 1;
        } else {
            prof->partial_relations++;
            const Relation *hub = hub_get(hubs, cand->cof);
            if (hub != NULL) {
                bu_mod_mul(&rel.k, &hub->k, &cand->lhs, n);
                rel.exps = merge_exponents(hub->exps, hub->nexps, full_exps, full_len, &rel.nexps);
                rel.cofactor = cand->cof;
                free(full_exps);
                prof->combined_relations++;
            } else {
                bu_copy(&rel.k, &cand->lhs);
                rel.exps = full_exps;
                rel.nexps = full_len;
                rel.cofactor = cand->cof;
                hub_insert(hubs, cand->cof, rel);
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
    bu_free(&n_minus_lhs);
    return found;
}
#endif /* QSP_MT */

/* Returns: 1 = divisor found in d_out, 0 = none found (retry with 2*B). */
static int attempt(const BigUint *n, uint64_t bound, Profile *prof, BigUint *d_out) {
    profile_begin_attempt(prof, bound);
    size_t m = sieve_half_width(n);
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
    int extra_units = lp_slack_units(bound, scale);
    int threshold = (int)ceil(((double)log2_q_ref - slack) * (double)scale) - extra_units;

    size_t budget = ((size_t)1 << SIEVE_BUDGET_SHIFT) * (fb_size + 16);
    uint64_t limit = lp_bound(bound);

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
        size_t candidates_sieved = 0;
        size_t num_b = (size_t)1 << (s - 1);

        int32_t *soln1 = (int32_t *)malloc(nprimes * sizeof(int32_t));
        int32_t *soln2 = (int32_t *)malloc(nprimes * sizeof(int32_t));
        int32_t *primes32 = (int32_t *)malloc(nprimes * sizeof(int32_t));
        int32_t **b_ainv = (int32_t **)malloc(s * sizeof(int32_t *));
        if (!soln1 || !soln2 || !primes32 || !b_ainv) abort();
        for (size_t k = 0; k < nprimes; k++) primes32[k] = (int32_t)primes[k];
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
#ifdef QSP_MT
        size_t nthreads = qsp_num_threads();
#endif

        while (candidates_sieved < budget && aiter_next(&aiter, a_indices)) {
            uint64_t ti = now_ns();
            init_a_polynomial(m, primes, roots, nprimes, a_indices, s,
                              soln1, soln2, b_ainv, &a, &b, b_list);
            bi_set_bu(&a_int, &a, false);
            for (size_t l = 0; l < s; l++) {
                bu_shl(&two_b_list[l].mag, &b_list[l], 1);
                two_b_list[l].neg = false;
            }
            profile_add(prof, STAGE_SIEVE, ti);

#ifdef QSP_MT
            size_t rem_polys = (budget - candidates_sieved + length - 1) / length;
            size_t batch_polys = num_b < rem_polys ? num_b : rem_polys;
            if (nthreads > 1 && batch_polys >= 2) {
                uint64_t ts = now_ns();
                size_t active = nthreads < batch_polys ? nthreads : batch_polys;
                MtCandVec *all_cands = (MtCandVec *)calloc(batch_polys, sizeof(MtCandVec));
                MtWorkerArgs *wargs = (MtWorkerArgs *)calloc(active, sizeof(MtWorkerArgs));
                pthread_t *tids = (pthread_t *)malloc(active * sizeof(pthread_t));
                if (!all_cands || !wargs || !tids) abort();

                size_t base_chunk = batch_polys / active;
                size_t extra = batch_polys % active;
                size_t cur = 0;
                for (size_t t = 0; t < active; t++) {
                    size_t cnt = base_chunk + (t < extra ? 1 : 0);
                    wargs[t].n = n;
                    wargs[t].n_int = &n_int;
                    wargs[t].a = &a;
                    wargs[t].a_int = &a_int;
                    wargs[t].b0 = &b;
                    wargs[t].two_b_list = two_b_list;
                    wargs[t].soln1_0 = soln1;
                    wargs[t].soln2_0 = soln2;
                    wargs[t].b_ainv = b_ainv;
                    wargs[t].a_indices = a_indices;
                    wargs[t].s = s;
                    wargs[t].m = m;
                    wargs[t].length = length;
                    wargs[t].primes = primes;
                    wargs[t].primes32 = primes32;
                    wargs[t].nprimes = nprimes;
                    wargs[t].logs = logs;
                    wargs[t].dt = &dt;
                    wargs[t].limit = limit;
                    wargs[t].threshold = threshold;
                    wargs[t].start_k = start_k;
                    wargs[t].upd_start = upd_start;
                    wargs[t].start_poly = cur;
                    wargs[t].end_poly = cur + cnt;
                    wargs[t].polys_done = 0;
                    wargs[t].poly_cands = &all_cands[cur];
                    cur += cnt;
                }
                for (size_t t = 1; t < active; t++) {
                    if (pthread_create(&tids[t], NULL, mt_sieve_worker, &wargs[t]) != 0) abort();
                }
                mt_sieve_worker(&wargs[0]);
                for (size_t t = 1; t < active; t++) {
                    pthread_join(tids[t], NULL);
                }
                for (size_t t = 0; t < active; t++) {
                    prof->polys += wargs[t].polys_done;
                    candidates_sieved += wargs[t].polys_done * length;
                }
                profile_add(prof, STAGE_SIEVE, ts);

                for (size_t p_i = 0; p_i < batch_polys; p_i++) {
                    if (merge_mt_candidates(n, primes, nprimes, parity_words, &all_cands[p_i],
                                            &hubs, &seen_lhs, &relations, &basis, &dependencies,
                                            prof, d_out)) {
                        result = 1;
                        break;
                    }
                }
                for (size_t p_i = 0; p_i < batch_polys; p_i++) {
                    mtcandvec_free(&all_cands[p_i]);
                }
                free(all_cands);
                free(wargs);
                free(tids);
                if (result) break;
                continue;
            }
#endif

            for (size_t poly_idx = 0; poly_idx < num_b; poly_idx++) {
                if (candidates_sieved >= budget) break;
                if (poly_idx > 0) {
                    uint64_t tu = now_ns();
                    size_t nu = (size_t)__builtin_ctzll((uint64_t)poly_idx) + 1;
                    const int32_t *delta_row = b_ainv[nu];
                    if (((poly_idx >> nu) & 1U) == 0) {
                        bi_sub(&b, &b, &two_b_list[nu]);
                        gray_update_roots_add(soln1, soln2, delta_row, primes32, upd_start, nprimes);
                    } else {
                        bi_add(&b, &b, &two_b_list[nu]);
                        gray_update_roots_sub(soln1, soln2, delta_row, primes32, upd_start, nprimes);
                    }
                    profile_add(prof, STAGE_SIEVE, tu);
                }

                bi_mul(&b_sq, &b, &b);
                bi_sub(&num_c, &b_sq, &n_int);
                bi_div_exact_bu(&c, &num_c, &a);

                uint64_t ts = now_ns();
                sieve_poly(acc, length, &hits, primes, nprimes, logs, soln1, soln2, threshold, start_k);
                prof->polys++;
                candidates_sieved += length;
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
        free(primes32);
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
    uint64_t b = initial_bound ? initial_bound : prime_bound(n);
    for (int i = 0; i < MAX_BOUND_DOUBLINGS; i++) {
        if (attempt(n, b, prof, d_out)) return true;
        b *= 2;
    }
    return false;
}
