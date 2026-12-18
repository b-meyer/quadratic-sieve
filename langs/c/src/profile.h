#ifndef QSP_PROFILE_H
#define QSP_PROFILE_H

#include <stddef.h>
#include <stdint.h>

typedef enum {
    STAGE_GUARDS = 0,
    STAGE_FACTOR_BASE = 1,
    STAGE_SIEVE = 2,
    STAGE_GF2 = 3,
    STAGE_EXTRACT = 4
} ProfileStage;

typedef struct {
    uint64_t stage_ns[5];

    uint64_t bound;
    size_t fb_size;
    size_t relations;
    size_t deps_tried;
    size_t partial_relations;
    size_t combined_relations;
    size_t polys;
} Profile;

uint64_t now_ns(void);
void profile_init(Profile *p);
void profile_begin_attempt(Profile *p, uint64_t bound);
void profile_add(Profile *p, ProfileStage stage, uint64_t start_ns);
double ns_to_ms_4(uint64_t ns);

#endif /* QSP_PROFILE_H */
