CC      ?= gcc
OUT     ?= $(BIN_DIR)/qsp-cli
EXTRA_CFLAGS  ?=
EXTRA_LDFLAGS ?=
CC_VER  := $(shell $(CC) --version | head -n 1)
CFLAGS  := -std=c17 -O3 -flto -Wall -Wextra -Werror $(EXTRA_CFLAGS) -DQSP_CC_VERSION='"$(CC_VER)"'
LDFLAGS := -flto $(EXTRA_LDFLAGS)
LDLIBS  := -lm

BIN_DIR := bin
CLI_BIN := $(OUT)
TST_BIN := $(BIN_DIR)/test_qsp

LIB_SRCS := src/bigint.c src/intmath.c src/gf2.c src/profile.c src/sieve.c src/qsp.c

.PHONY: all test clean

all: $(CLI_BIN)

$(BIN_DIR):
	mkdir -p $(BIN_DIR)

$(CLI_BIN): $(LIB_SRCS) src/main.c | $(BIN_DIR)
	mkdir -p $(dir $@)
	$(CC) $(CFLAGS) -Isrc $(LIB_SRCS) src/main.c -o $@ $(LDFLAGS) $(LDLIBS)

$(TST_BIN): $(LIB_SRCS) tests/test_qsp.c | $(BIN_DIR)
	$(CC) $(CFLAGS) -Isrc $(LIB_SRCS) tests/test_qsp.c -o $@ $(LDFLAGS) $(LDLIBS)

test: $(TST_BIN)
	./$(TST_BIN)

clean:
	rm -rf $(BIN_DIR)
