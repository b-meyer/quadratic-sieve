#define _POSIX_C_SOURCE 200809L
#include "profile.h"

#include <math.h>
#include <string.h>
#include <time.h>

uint64_t now_ns(void) {
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    return (uint64_t)ts.tv_sec * 1000000000ULL + (uint64_t)ts.tv_nsec;
}

void profile_init(Profile *p) {
    memset(p, 0, sizeof(*p));
}

void profile_begin_attempt(Profile *p, uint64_t bound) {
    p->bound = bound;
    p->fb_size = 0;
    p->relations = 0;
    p->deps_tried = 0;
    p->partial_relations = 0;
    p->combined_relations = 0;
    p->polys = 0;
}

void profile_add(Profile *p, ProfileStage stage, uint64_t start_ns) {
    uint64_t dt = now_ns() - start_ns;
    p->stage_ns[(int)stage] += dt;
}

double ns_to_ms_4(uint64_t ns) {
    return round(((double)ns / 1e6) * 1000000.0) / 1000000.0;
}
