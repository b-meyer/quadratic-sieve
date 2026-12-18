#include "bigint.h"

#include <math.h>
#include <stdlib.h>
#include <string.h>

void bu_free(BigUint *a) {
    if (a->heap) {
        free(a->heap);
        a->heap = NULL;
    }
    a->len = 0;
    a->cap = BIGUINT_INLINE_LIMBS;
}

void bu_reserve(BigUint *a, size_t cap) {
    if (cap <= a->cap) return;
    size_t new_cap = a->cap ? a->cap : BIGUINT_INLINE_LIMBS;
    while (new_cap < cap) new_cap *= 2;
    if (a->heap) {
        uint64_t *p = (uint64_t *)realloc(a->heap, new_cap * sizeof(uint64_t));
        if (!p) abort();
        a->heap = p;
    } else {
        uint64_t *p = (uint64_t *)malloc(new_cap * sizeof(uint64_t));
        if (!p) abort();
        if (a->len > 0) memcpy(p, a->inline_buf, a->len * sizeof(uint64_t));
        a->heap = p;
    }
    a->cap = new_cap;
}

void bu_normalize(BigUint *a) {
    const uint64_t *d = bu_cdata(a);
    while (a->len > 0 && d[a->len - 1] == 0) {
        a->len--;
    }
}

void bu_set_zero(BigUint *a) {
    a->len = 0;
}

void bu_set_u64(BigUint *a, uint64_t v) {
    if (v == 0) {
        a->len = 0;
    } else {
        bu_data(a)[0] = v;
        a->len = 1;
    }
}

void bu_set_u128(BigUint *a, u128 v) {
    if (v == 0) {
        a->len = 0;
        return;
    }
    uint64_t *d = bu_data(a);
    d[0] = (uint64_t)v;
    uint64_t hi = (uint64_t)(v >> 64);
    if (hi != 0) {
        d[1] = hi;
        a->len = 2;
    } else {
        a->len = 1;
    }
}

void bu_copy(BigUint *dst, const BigUint *src) {
    if (dst == src) return;
    bu_reserve(dst, src->len);
    if (src->len > 0) {
        memcpy(bu_data(dst), bu_cdata(src), src->len * sizeof(uint64_t));
    }
    dst->len = src->len;
}

void bu_move(BigUint *dst, BigUint *src) {
    if (dst == src) return;
    bu_free(dst);
    if (src->heap) {
        dst->heap = src->heap;
        dst->len = src->len;
        dst->cap = src->cap;
        src->heap = NULL;
        src->len = 0;
        src->cap = BIGUINT_INLINE_LIMBS;
    } else {
        dst->heap = NULL;
        dst->len = src->len;
        dst->cap = BIGUINT_INLINE_LIMBS;
        if (src->len > 0) {
            memcpy(dst->inline_buf, src->inline_buf, src->len * sizeof(uint64_t));
        }
        src->len = 0;
    }
}

bool bu_from_dec(BigUint *out, const char *s, size_t slen) {
    if (slen == 0) return false;
    bu_set_zero(out);
    size_t i = 0;
    while (i < slen) {
        uint64_t chunk = 0;
        uint64_t mult = 1;
        for (int k = 0; k < 18 && i < slen; k++, i++) {
            char c = s[i];
            if (c < '0' || c > '9') return false;
            chunk = chunk * 10ULL + (uint64_t)(c - '0');
            mult *= 10ULL;
        }
        if (!bu_is_zero(out)) {
            bu_mul_u64(out, out, mult);
        }
        if (chunk != 0) {
            bu_add_u64(out, out, chunk);
        }
    }
    return true;
}

char *bu_to_dec(const BigUint *a) {
    if (bu_is_zero(a)) {
        char *res = (char *)malloc(2);
        if (!res) abort();
        res[0] = '0';
        res[1] = '\0';
        return res;
    }
    /* Upper bound on decimal digits: ceil(bitlen * log10(2)) + 2 */
    size_t bits = bu_bitlen(a);
    size_t max_chunks = (bits / 58) + 4;
    uint64_t *chunks = (uint64_t *)malloc(max_chunks * sizeof(uint64_t));
    if (!chunks) abort();
    size_t nchunks = 0;

    BigUint tmp;
    bu_init(&tmp);
    bu_copy(&tmp, a);
    const uint64_t BASE = 1000000000000000000ULL; /* 10^18 */
    while (!bu_is_zero(&tmp)) {
        if (nchunks == max_chunks) {
            max_chunks *= 2;
            chunks = (uint64_t *)realloc(chunks, max_chunks * sizeof(uint64_t));
            if (!chunks) abort();
        }
        chunks[nchunks++] = bu_divmod_u64(&tmp, &tmp, BASE);
    }
    bu_free(&tmp);

    char *out = (char *)malloc(nchunks * 18 + 2);
    if (!out) abort();
    char *p = out;
    /* Most significant chunk without leading zeros */
    uint64_t ms = chunks[nchunks - 1];
    char buf[20];
    int len = 0;
    do {
        buf[len++] = (char)('0' + (ms % 10));
        ms /= 10;
    } while (ms > 0);
    while (len > 0) *p++ = buf[--len];

    for (size_t i = nchunks - 1; i-- > 0;) {
        uint64_t v = chunks[i];
        for (int k = 17; k >= 0; k--) {
            p[k] = (char)('0' + (v % 10));
            v /= 10;
        }
        p += 18;
    }
    *p = '\0';
    free(chunks);
    return out;
}

size_t bu_bitlen(const BigUint *a) {
    if (a->len == 0) return 0;
    uint64_t top = bu_cdata(a)[a->len - 1];
    return (a->len - 1) * 64 + (size_t)(64 - __builtin_clzll(top));
}

size_t bu_ctz(const BigUint *a) {
    const uint64_t *d = bu_cdata(a);
    for (size_t i = 0; i < a->len; i++) {
        if (d[i] != 0) {
            return i * 64 + (size_t)__builtin_ctzll(d[i]);
        }
    }
    return 0;
}

double bu_to_double(const BigUint *a) {
    if (a->len == 0) return 0.0;
    const uint64_t *d = bu_cdata(a);
    double res = 0.0;
    size_t start = a->len > 3 ? a->len - 3 : 0;
    for (size_t i = a->len; i-- > start;) {
        res = ldexp(res, 64) + (double)d[i];
    }
    if (start > 0) {
        res = ldexp(res, (int)(start * 64));
    }
    return res;
}

uint64_t bu_hash(const BigUint *a) {
    const uint64_t *d = bu_cdata(a);
    uint64_t h = 0x9e3779b97f4a7c15ULL ^ (uint64_t)a->len;
    for (size_t i = 0; i < a->len; i++) {
        uint64_t x = d[i] + 0x9e3779b97f4a7c15ULL;
        x = (x ^ (x >> 30)) * 0xbf58476d1ce4e5b9ULL;
        x = (x ^ (x >> 27)) * 0x94d049bb133111ebULL;
        x ^= (x >> 31);
        h ^= x + 0x9e3779b97f4a7c15ULL + (h << 6) + (h >> 2);
    }
    return h;
}

int bu_cmp(const BigUint *a, const BigUint *b) {
    if (a->len != b->len) return a->len < b->len ? -1 : 1;
    const uint64_t *da = bu_cdata(a);
    const uint64_t *db = bu_cdata(b);
    for (size_t i = a->len; i-- > 0;) {
        if (da[i] != db[i]) return da[i] < db[i] ? -1 : 1;
    }
    return 0;
}

int bu_cmp_u64(const BigUint *a, uint64_t b) {
    if (b == 0) return a->len == 0 ? 0 : 1;
    if (a->len == 0) return -1;
    if (a->len > 1) return 1;
    uint64_t v = bu_cdata(a)[0];
    return v < b ? -1 : (v > b ? 1 : 0);
}

void bu_add(BigUint *out, const BigUint *a, const BigUint *b) {
    if (a->len < b->len) {
        const BigUint *t = a; a = b; b = t;
    }
    size_t alen = a->len, blen = b->len;
    bu_reserve(out, alen + 1);
    const uint64_t *da = bu_cdata(a);
    const uint64_t *db = bu_cdata(b);
    uint64_t *do_ = bu_data(out);
    uint64_t carry = 0;
    size_t i = 0;
    for (; i < blen; i++) {
        u128 s = (u128)da[i] + (u128)db[i] + carry;
        do_[i] = (uint64_t)s;
        carry = (uint64_t)(s >> 64);
    }
    for (; i < alen; i++) {
        u128 s = (u128)da[i] + carry;
        do_[i] = (uint64_t)s;
        carry = (uint64_t)(s >> 64);
    }
    if (carry) {
        do_[alen] = carry;
        out->len = alen + 1;
    } else {
        out->len = alen;
    }
}

void bu_add_u64(BigUint *out, const BigUint *a, uint64_t b) {
    if (b == 0) {
        bu_copy(out, a);
        return;
    }
    if (a->len == 0) {
        bu_set_u64(out, b);
        return;
    }
    size_t alen = a->len;
    bu_reserve(out, alen + 1);
    const uint64_t *da = bu_cdata(a);
    uint64_t *do_ = bu_data(out);
    u128 s = (u128)da[0] + (u128)b;
    do_[0] = (uint64_t)s;
    uint64_t carry = (uint64_t)(s >> 64);
    for (size_t i = 1; i < alen; i++) {
        u128 s2 = (u128)da[i] + carry;
        do_[i] = (uint64_t)s2;
        carry = (uint64_t)(s2 >> 64);
    }
    if (carry) {
        do_[alen] = carry;
        out->len = alen + 1;
    } else {
        out->len = alen;
    }
}

void bu_sub(BigUint *out, const BigUint *a, const BigUint *b) {
    size_t alen = a->len, blen = b->len;
    bu_reserve(out, alen);
    const uint64_t *da = bu_cdata(a);
    const uint64_t *db = bu_cdata(b);
    uint64_t *do_ = bu_data(out);
    uint64_t borrow = 0;
    size_t i = 0;
    for (; i < blen; i++) {
        uint64_t av = da[i];
        uint64_t bv = db[i];
        uint64_t diff = av - bv - borrow;
        borrow = (av < bv) || (borrow && av == bv) ? 1 : 0;
        do_[i] = diff;
    }
    for (; i < alen; i++) {
        uint64_t av = da[i];
        uint64_t diff = av - borrow;
        borrow = (av == 0 && borrow) ? 1 : 0;
        do_[i] = diff;
    }
    out->len = alen;
    bu_normalize(out);
}

void bu_sub_u64(BigUint *out, const BigUint *a, uint64_t b) {
    if (b == 0) {
        bu_copy(out, a);
        return;
    }
    size_t alen = a->len;
    bu_reserve(out, alen);
    const uint64_t *da = bu_cdata(a);
    uint64_t *do_ = bu_data(out);
    uint64_t av = da[0];
    uint64_t borrow = (av < b) ? 1 : 0;
    do_[0] = av - b;
    for (size_t i = 1; i < alen; i++) {
        uint64_t v = da[i];
        do_[i] = v - borrow;
        borrow = (v == 0 && borrow) ? 1 : 0;
    }
    out->len = alen;
    bu_normalize(out);
}

void bu_shl(BigUint *out, const BigUint *a, size_t bits) {
    if (a->len == 0 || bits == 0) {
        bu_copy(out, a);
        return;
    }
    size_t limb_shift = bits / 64;
    unsigned bit_shift = (unsigned)(bits % 64);
    size_t alen = a->len;
    size_t new_len = alen + limb_shift + (bit_shift ? 1 : 0);
    bu_reserve(out, new_len);
    const uint64_t *da = bu_cdata(a);
    uint64_t *do_ = bu_data(out);
    if (bit_shift == 0) {
        memmove(do_ + limb_shift, da, alen * sizeof(uint64_t));
        memset(do_, 0, limb_shift * sizeof(uint64_t));
        out->len = alen + limb_shift;
    } else {
        uint64_t top = da[alen - 1] >> (64 - bit_shift);
        for (size_t i = alen - 1; i > 0; i--) {
            do_[i + limb_shift] = (da[i] << bit_shift) | (da[i - 1] >> (64 - bit_shift));
        }
        do_[limb_shift] = da[0] << bit_shift;
        memset(do_, 0, limb_shift * sizeof(uint64_t));
        if (top) {
            do_[alen + limb_shift] = top;
            out->len = alen + limb_shift + 1;
        } else {
            out->len = alen + limb_shift;
        }
    }
}

void bu_shr(BigUint *out, const BigUint *a, size_t bits) {
    if (a->len == 0 || bits == 0) {
        bu_copy(out, a);
        return;
    }
    size_t limb_shift = bits / 64;
    unsigned bit_shift = (unsigned)(bits % 64);
    if (limb_shift >= a->len) {
        bu_set_zero(out);
        return;
    }
    size_t new_len = a->len - limb_shift;
    bu_reserve(out, new_len);
    const uint64_t *da = bu_cdata(a);
    uint64_t *do_ = bu_data(out);
    if (bit_shift == 0) {
        memmove(do_, da + limb_shift, new_len * sizeof(uint64_t));
    } else {
        for (size_t i = 0; i < new_len - 1; i++) {
            do_[i] = (da[i + limb_shift] >> bit_shift) | (da[i + limb_shift + 1] << (64 - bit_shift));
        }
        do_[new_len - 1] = da[a->len - 1] >> bit_shift;
    }
    out->len = new_len;
    bu_normalize(out);
}

void bu_mul_u64(BigUint *out, const BigUint *a, uint64_t b) {
    if (a->len == 0 || b == 0) {
        bu_set_zero(out);
        return;
    }
    if (b == 1) {
        bu_copy(out, a);
        return;
    }
    size_t alen = a->len;
    bu_reserve(out, alen + 1);
    const uint64_t *da = bu_cdata(a);
    uint64_t *do_ = bu_data(out);
    uint64_t carry = 0;
    for (size_t i = 0; i < alen; i++) {
        u128 p = (u128)da[i] * (u128)b + carry;
        do_[i] = (uint64_t)p;
        carry = (uint64_t)(p >> 64);
    }
    if (carry) {
        do_[alen] = carry;
        out->len = alen + 1;
    } else {
        out->len = alen;
    }
}

void bu_mul(BigUint *out, const BigUint *a, const BigUint *b) {
    if (a->len == 0 || b->len == 0) {
        bu_set_zero(out);
        return;
    }
    if (b->len == 1) {
        bu_mul_u64(out, a, bu_cdata(b)[0]);
        return;
    }
    if (a->len == 1) {
        bu_mul_u64(out, b, bu_cdata(a)[0]);
        return;
    }
    BigUint tmp;
    bu_init(&tmp);
    size_t alen = a->len, blen = b->len;
    size_t rlen = alen + blen;
    bu_reserve(&tmp, rlen);
    uint64_t *dr = bu_data(&tmp);
    memset(dr, 0, rlen * sizeof(uint64_t));
    const uint64_t *da = bu_cdata(a);
    const uint64_t *db = bu_cdata(b);

    for (size_t i = 0; i < alen; i++) {
        u128 ai = da[i];
        uint64_t carry = 0;
        for (size_t j = 0; j < blen; j++) {
            u128 p = ai * (u128)db[j] + (u128)dr[i + j] + carry;
            dr[i + j] = (uint64_t)p;
            carry = (uint64_t)(p >> 64);
        }
        dr[i + blen] += carry;
    }
    tmp.len = rlen;
    bu_normalize(&tmp);
    bu_move(out, &tmp);
}

uint64_t bu_divmod_u64(BigUint *q, const BigUint *a, uint64_t d) {
    if (a->len == 0) {
        if (q) bu_set_zero(q);
        return 0;
    }
    size_t alen = a->len;
    const uint64_t *da = bu_cdata(a);
    uint64_t *dq = NULL;
    if (q) {
        bu_reserve(q, alen);
        da = bu_cdata(a); /* re-read in case q == a and realloc occurred */
        dq = bu_data(q);
    }
    u128 rem = 0;
    for (size_t i = alen; i-- > 0;) {
        u128 cur = (rem << 64) | da[i];
        uint64_t qi = (uint64_t)(cur / d);
        rem = cur % d;
        if (dq) dq[i] = qi;
    }
    if (q) {
        q->len = alen;
        bu_normalize(q);
    }
    return (uint64_t)rem;
}

uint64_t bu_mod_u64(const BigUint *a, uint64_t d) {
    if (a->len == 0) return 0;
    const uint64_t *da = bu_cdata(a);
    if (a->len == 1) return da[0] % d;
    u128 rem = 0;
    for (size_t i = a->len; i-- > 0;) {
        rem = ((rem << 64) | da[i]) % d;
    }
    return (uint64_t)rem;
}

/* Knuth Algorithm D: multi-limb division a / b -> (q, r). */
void bu_divmod(BigUint *q, BigUint *r, const BigUint *a, const BigUint *b) {
    if (b->len == 1) {
        uint64_t rem = bu_divmod_u64(q, a, bu_cdata(b)[0]);
        if (r) bu_set_u64(r, rem);
        return;
    }
    int cmp = bu_cmp(a, b);
    if (cmp < 0) {
        if (r) bu_copy(r, a);
        if (q) bu_set_zero(q);
        return;
    }
    if (cmp == 0) {
        if (q) bu_set_u64(q, 1);
        if (r) bu_set_zero(r);
        return;
    }

    size_t n = b->len;
    size_t m = a->len - n;
    const uint64_t *da = bu_cdata(a);
    const uint64_t *db = bu_cdata(b);

    unsigned shift = (unsigned)__builtin_clzll(db[n - 1]);

    uint64_t stack_vn[16], stack_un[32];
    uint64_t *vn = (n <= 16) ? stack_vn : (uint64_t *)malloc(n * sizeof(uint64_t));
    uint64_t *un = (m + n + 1 <= 32) ? stack_un : (uint64_t *)malloc((m + n + 1) * sizeof(uint64_t));
    if (!vn || !un) abort();

    if (shift == 0) {
        memcpy(vn, db, n * sizeof(uint64_t));
        memcpy(un, da, (m + n) * sizeof(uint64_t));
        un[m + n] = 0;
    } else {
        for (size_t i = n - 1; i > 0; i--) {
            vn[i] = (db[i] << shift) | (db[i - 1] >> (64 - shift));
        }
        vn[0] = db[0] << shift;

        un[m + n] = da[m + n - 1] >> (64 - shift);
        for (size_t i = m + n - 1; i > 0; i--) {
            un[i] = (da[i] << shift) | (da[i - 1] >> (64 - shift));
        }
        un[0] = da[0] << shift;
    }

    BigUint qtmp;
    bu_init(&qtmp);
    uint64_t *dq = NULL;
    if (q) {
        bu_reserve(&qtmp, m + 1);
        dq = bu_data(&qtmp);
    }

    uint64_t vn1 = vn[n - 1];
    uint64_t vn2 = vn[n - 2];

    for (size_t j = m + 1; j-- > 0;) {
        u128 num = ((u128)un[j + n] << 64) | un[j + n - 1];
        u128 qhat = num / vn1;
        u128 rhat = num % vn1;
        while (qhat >= ((u128)1 << 64) ||
               qhat * (u128)vn2 > (rhat << 64) + (u128)un[j + n - 2]) {
            qhat--;
            rhat += vn1;
            if (rhat >= ((u128)1 << 64)) break;
        }

        /* Multiply and subtract qhat * vn from un[j..j+n] */
        u128 carry = 0;
        uint64_t borrow = 0;
        for (size_t i = 0; i < n; i++) {
            u128 p = qhat * (u128)vn[i] + carry;
            uint64_t p_lo = (uint64_t)p;
            carry = p >> 64;
            uint64_t u_val = un[j + i];
            uint64_t diff = u_val - p_lo - borrow;
            borrow = (u_val < p_lo) || (borrow && u_val == p_lo) ? 1 : 0;
            un[j + i] = diff;
        }
        u128 top_sub = carry + borrow;
        uint64_t u_top = un[j + n];
        un[j + n] = u_top - (uint64_t)top_sub;
        if ((u128)u_top < top_sub) {
            /* Add back */
            qhat--;
            uint64_t c = 0;
            for (size_t i = 0; i < n; i++) {
                u128 s = (u128)un[j + i] + (u128)vn[i] + c;
                un[j + i] = (uint64_t)s;
                c = (uint64_t)(s >> 64);
            }
            un[j + n] += c;
        }
        if (dq) dq[j] = (uint64_t)qhat;
    }

    if (q) {
        qtmp.len = m + 1;
        bu_normalize(&qtmp);
        bu_move(q, &qtmp);
    } else {
        bu_free(&qtmp);
    }

    if (r) {
        bu_reserve(r, n);
        uint64_t *dr = bu_data(r);
        if (shift == 0) {
            memcpy(dr, un, n * sizeof(uint64_t));
        } else {
            for (size_t i = 0; i < n - 1; i++) {
                dr[i] = (un[i] >> shift) | (un[i + 1] << (64 - shift));
            }
            dr[n - 1] = un[n - 1] >> shift;
        }
        r->len = n;
        bu_normalize(r);
    }

    if (vn != stack_vn) free(vn);
    if (un != stack_un) free(un);
}

void bu_div(BigUint *q, const BigUint *a, const BigUint *b) {
    bu_divmod(q, NULL, a, b);
}

void bu_mod(BigUint *r, const BigUint *a, const BigUint *b) {
    bu_divmod(NULL, r, a, b);
}

void bu_mod_mul(BigUint *out, const BigUint *a, const BigUint *b, const BigUint *m) {
    BigUint prod;
    bu_init(&prod);
    bu_mul(&prod, a, b);
    bu_mod(out, &prod, m);
    bu_free(&prod);
}

void bu_mod_mul_u64(BigUint *out, const BigUint *a, uint64_t b, const BigUint *m) {
    BigUint prod;
    bu_init(&prod);
    bu_mul_u64(&prod, a, b);
    bu_mod(out, &prod, m);
    bu_free(&prod);
}

void bu_mod_pow(BigUint *out, const BigUint *base, const BigUint *exp, const BigUint *m) {
    if (bu_is_one(m)) {
        bu_set_zero(out);
        return;
    }
    BigUint res, b;
    bu_init(&res);
    bu_init(&b);
    bu_set_u64(&res, 1);
    bu_mod(&b, base, m);

    size_t bits = bu_bitlen(exp);
    const uint64_t *ed = bu_cdata(exp);
    for (size_t i = 0; i < bits; i++) {
        if ((ed[i >> 6] >> (i & 63)) & 1ULL) {
            bu_mod_mul(&res, &res, &b, m);
        }
        if (i + 1 < bits) {
            bu_mod_mul(&b, &b, &b, m);
        }
    }
    bu_move(out, &res);
    bu_free(&b);
}

void bu_mod_pow_u64(BigUint *out, uint64_t base, uint64_t exp, const BigUint *m) {
    BigUint bb, be;
    bu_init(&bb);
    bu_init(&be);
    bu_set_u64(&bb, base);
    bu_set_u64(&be, exp);
    bu_mod_pow(out, &bb, &be, m);
    bu_free(&bb);
    bu_free(&be);
}

void bu_pow_u32(BigUint *out, const BigUint *base, uint32_t exp) {
    BigUint res, b;
    bu_init(&res);
    bu_init(&b);
    bu_set_u64(&res, 1);
    bu_copy(&b, base);
    while (exp > 0) {
        if (exp & 1U) bu_mul(&res, &res, &b);
        exp >>= 1;
        if (exp > 0) bu_mul(&b, &b, &b);
    }
    bu_move(out, &res);
    bu_free(&b);
}

void bu_isqrt(BigUint *out, const BigUint *n) {
    if (bu_is_zero(n)) {
        bu_set_zero(out);
        return;
    }
    if (bu_fits_u64(n)) {
        uint64_t v = bu_to_u64(n);
        uint64_t r = (uint64_t)sqrt((double)v);
        while ((u128)(r + 1) * (r + 1) <= v) r++;
        while ((u128)r * r > v) r--;
        bu_set_u64(out, r);
        return;
    }
    size_t bits = bu_bitlen(n);
    BigUint x, y, q;
    bu_init(&x);
    bu_init(&y);
    bu_init(&q);
    bu_set_u64(&x, 1);
    bu_shl(&x, &x, (bits + 1) / 2);
    for (;;) {
        bu_div(&q, n, &x);
        bu_add(&y, &x, &q);
        bu_shr(&y, &y, 1);
        if (bu_cmp(&y, &x) >= 0) break;
        bu_copy(&x, &y);
    }
    bu_move(out, &x);
    bu_free(&y);
    bu_free(&q);
}

void bu_gcd(BigUint *out, const BigUint *a, const BigUint *b) {
    if (bu_is_zero(a)) { bu_copy(out, b); return; }
    if (bu_is_zero(b)) { bu_copy(out, a); return; }
    BigUint u, v, r;
    bu_init(&u);
    bu_init(&v);
    bu_init(&r);
    bu_copy(&u, a);
    bu_copy(&v, b);
    while (!bu_is_zero(&v)) {
        if (bu_fits_u64(&u) && bu_fits_u64(&v)) {
            uint64_t x = bu_to_u64(&u), y = bu_to_u64(&v);
            while (y != 0) { uint64_t t = x % y; x = y; y = t; }
            bu_set_u64(out, x);
            bu_free(&u); bu_free(&v); bu_free(&r);
            return;
        }
        bu_mod(&r, &u, &v);
        bu_move(&u, &v);
        bu_move(&v, &r);
    }
    bu_move(out, &u);
    bu_free(&v);
    bu_free(&r);
}

/* ---- BigInt ---- */

void bi_set_i64(BigInt *a, int64_t v) {
    if (v < 0) {
        a->neg = true;
        bu_set_u64(&a->mag, (uint64_t)(-(v + 1)) + 1ULL);
    } else {
        a->neg = false;
        bu_set_u64(&a->mag, (uint64_t)v);
    }
}

void bi_set_bu(BigInt *a, const BigUint *u, bool neg) {
    bu_copy(&a->mag, u);
    a->neg = bu_is_zero(u) ? false : neg;
}

void bi_copy(BigInt *dst, const BigInt *src) {
    if (dst == src) return;
    bu_copy(&dst->mag, &src->mag);
    dst->neg = src->neg;
}

void bi_add(BigInt *out, const BigInt *a, const BigInt *b) {
    if (a->neg == b->neg) {
        bu_add(&out->mag, &a->mag, &b->mag);
        out->neg = bu_is_zero(&out->mag) ? false : a->neg;
    } else {
        int cmp = bu_cmp(&a->mag, &b->mag);
        if (cmp == 0) {
            bu_set_zero(&out->mag);
            out->neg = false;
        } else if (cmp > 0) {
            bool neg = a->neg;
            bu_sub(&out->mag, &a->mag, &b->mag);
            out->neg = neg;
        } else {
            bool neg = b->neg;
            bu_sub(&out->mag, &b->mag, &a->mag);
            out->neg = neg;
        }
    }
}

void bi_sub(BigInt *out, const BigInt *a, const BigInt *b) {
    BigInt nb = *b;
    if (!bu_is_zero(&b->mag)) nb.neg = !b->neg;
    /* Note: nb aliases b's heap pointer safely for read-only bi_add as long as out != b;
       handle out == b safely via copy if needed. */
    if (out == b) {
        BigInt bcopy;
        bi_init(&bcopy);
        bi_copy(&bcopy, b);
        if (!bu_is_zero(&bcopy.mag)) bcopy.neg = !bcopy.neg;
        bi_add(out, a, &bcopy);
        bi_free(&bcopy);
    } else {
        bi_add(out, a, &nb);
    }
}

void bi_mul(BigInt *out, const BigInt *a, const BigInt *b) {
    bool neg = (a->neg != b->neg);
    bu_mul(&out->mag, &a->mag, &b->mag);
    out->neg = bu_is_zero(&out->mag) ? false : neg;
}

void bi_mul_i64(BigInt *out, const BigInt *a, int64_t b) {
    if (b == 0 || bi_is_zero(a)) {
        bu_set_zero(&out->mag);
        out->neg = false;
        return;
    }
    bool bneg = b < 0;
    uint64_t bmag = bneg ? ((uint64_t)(-(b + 1)) + 1ULL) : (uint64_t)b;
    bool neg = (a->neg != bneg);
    bu_mul_u64(&out->mag, &a->mag, bmag);
    out->neg = bu_is_zero(&out->mag) ? false : neg;
}

void bi_div_exact_bu(BigInt *q, const BigInt *a, const BigUint *b) {
    bool neg = a->neg;
    bu_div(&q->mag, &a->mag, b);
    q->neg = bu_is_zero(&q->mag) ? false : neg;
}

void bi_mod_bu(BigUint *out, const BigInt *a, const BigUint *n) {
    BigUint r;
    bu_init(&r);
    bu_mod(&r, &a->mag, n);
    if (a->neg && !bu_is_zero(&r)) {
        bu_sub(out, n, &r);
    } else {
        bu_move(out, &r);
    }
    bu_free(&r);
}

i128 bi_to_i128(const BigInt *a) {
    u128 m = bu_to_u128(&a->mag);
    return a->neg ? -(i128)m : (i128)m;
}
