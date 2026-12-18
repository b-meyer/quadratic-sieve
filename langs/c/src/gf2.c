#include "gf2.h"

#include <stdlib.h>
#include <string.h>

void bv_free(BitVec *v) {
    free(v->words);
    v->words = NULL;
    v->len = 0;
}

BitVec bv_clone(const BitVec *v) {
    BitVec out;
    out.len = v->len;
    out.words = (uint64_t *)malloc(v->len * sizeof(uint64_t));
    if (!out.words && v->len > 0) abort();
    if (v->len > 0) memcpy(out.words, v->words, v->len * sizeof(uint64_t));
    return out;
}

BitVec bv_xor(const BitVec *a, const BitVec *b) {
    const BitVec *longer = (a->len >= b->len) ? a : b;
    const BitVec *shorter = (a->len >= b->len) ? b : a;
    BitVec out = bv_clone(longer);
    for (size_t i = 0; i < shorter->len; i++) {
        out.words[i] ^= shorter->words[i];
    }
    return out;
}

static void bv_xor_into(BitVec *dst, const BitVec *src) {
    if (src->len > dst->len) {
        uint64_t *p = (uint64_t *)realloc(dst->words, src->len * sizeof(uint64_t));
        if (!p) abort();
        memset(p + dst->len, 0, (src->len - dst->len) * sizeof(uint64_t));
        dst->words = p;
        dst->len = src->len;
    }
    for (size_t i = 0; i < src->len; i++) {
        dst->words[i] ^= src->words[i];
    }
}

static ptrdiff_t highest_bit(const uint64_t *v, size_t nwords) {
    for (size_t w = nwords; w-- > 0;) {
        uint64_t word = v[w];
        if (word != 0) {
            return (ptrdiff_t)((w << 6) + 63 - (size_t)__builtin_clzll(word));
        }
    }
    return -1;
}

void gf2_init(IncrementalBasis *b, size_t width) {
    b->width = width;
    b->parity_words = (width + 63) >> 6;
    b->rows = (uint64_t **)calloc(width, sizeof(uint64_t *));
    b->history = (BitVec *)calloc(width, sizeof(BitVec));
    if (!b->rows || !b->history) abort();
    b->count = 0;
    b->rank = 0;
}

void gf2_free(IncrementalBasis *b) {
    for (size_t i = 0; i < b->width; i++) {
        free(b->rows[i]);
        free(b->history[i].words);
    }
    free(b->rows);
    free(b->history);
    b->rows = NULL;
    b->history = NULL;
    b->width = 0;
    b->count = 0;
    b->rank = 0;
}

bool gf2_add(IncrementalBasis *b, uint64_t *parity, BitVec *dep_out) {
    size_t hlen = (b->count >> 6) + 1;
    BitVec hist;
    hist.len = hlen;
    hist.words = (uint64_t *)calloc(hlen, sizeof(uint64_t));
    if (!hist.words) abort();
    hist.words[b->count >> 6] |= (1ULL << (b->count & 63));
    b->count++;

    size_t pw = b->parity_words;
    for (;;) {
        ptrdiff_t pivot = highest_bit(parity, pw);
        if (pivot < 0) {
            free(parity);
            *dep_out = hist;
            return true;
        }
        size_t p = (size_t)pivot;
        if (b->rows[p] == NULL) {
            b->rows[p] = parity;
            b->history[p] = hist;
            b->rank++;
            return false;
        }
        const uint64_t *row = b->rows[p];
        uint64_t any = 0;
        for (size_t w = 0; w < pw; w++) {
            parity[w] ^= row[w];
            any |= parity[w];
        }
        bv_xor_into(&hist, &b->history[p]);
        if (any == 0) {
            free(parity);
            *dep_out = hist;
            return true;
        }
    }
}
