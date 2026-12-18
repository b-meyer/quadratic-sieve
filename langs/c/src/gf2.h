#ifndef QSP_GF2_H
#define QSP_GF2_H

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

typedef struct {
    uint64_t *words;
    size_t len;
} BitVec;

typedef struct {
    size_t width;
    size_t parity_words;
    uint64_t **rows;     /* length width; NULL if no pivot */
    BitVec *history;     /* length width; words == NULL if no pivot */
    size_t count;
    size_t rank;
} IncrementalBasis;

void bv_free(BitVec *v);
BitVec bv_clone(const BitVec *v);
BitVec bv_xor(const BitVec *a, const BitVec *b);

void gf2_init(IncrementalBasis *b, size_t width);
void gf2_free(IncrementalBasis *b);
/* Takes ownership of parity (array of parity_words uint64_t). Returns true and sets *dep_out if dependent. */
bool gf2_add(IncrementalBasis *b, uint64_t *parity, BitVec *dep_out);

#endif /* QSP_GF2_H */
