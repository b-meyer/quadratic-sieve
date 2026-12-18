#define _POSIX_C_SOURCE 200809L
#include "qsp.h"

#include <ctype.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#ifndef QSP_CC_VERSION
#define QSP_CC_VERSION "gcc"
#endif

static bool is_blank(const char *s) {
    while (*s) {
        if (!isspace((unsigned char)*s)) return false;
        s++;
    }
    return true;
}

int main(int argc, char **argv) {
    if (argc == 2 && (strcmp(argv[1], "--version") == 0 || strcmp(argv[1], "-V") == 0)) {
        puts(QSP_CC_VERSION);
        return EXIT_OK;
    }
    if (argc == 2 && strcmp(argv[1], "--batch") == 0) {
        char *line = NULL;
        size_t cap = 0;
        while (getline(&line, &cap, stdin) != -1) {
            if (is_blank(line)) continue;
            solve_and_print_json(line, stdout);
            fflush(stdout);
        }
        free(line);
        return EXIT_OK;
    }
    if (argc > 2) {
        fputs("usage: qsp-cli [N | --batch | --version]   (reads N from stdin when omitted)\n", stderr);
        return EXIT_INVALID;
    }
    if (argc == 2) {
        return solve_and_print_json(argv[1], stdout);
    }
    /* Read N from stdin */
    size_t cap = 1024, len = 0;
    char *buf = (char *)malloc(cap);
    if (!buf) abort();
    size_t nr;
    while ((nr = fread(buf + len, 1, cap - len - 1, stdin)) > 0) {
        len += nr;
        if (cap - len - 1 == 0) {
            cap *= 2;
            buf = (char *)realloc(buf, cap);
            if (!buf) abort();
        }
    }
    buf[len] = '\0';
    int code = solve_and_print_json(buf, stdout);
    free(buf);
    return code;
}
