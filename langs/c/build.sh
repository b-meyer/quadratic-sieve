#!/usr/bin/env sh
# Build the C CLI. Variant-ready: pick the compiler and output per variant without clobbering others, e.g.
#   ./build.sh build                                          # gcc -> bin/qsp-cli (default, unchanged)
#   OUT=bin/qsp-cli-musl CC=musl-gcc ./build.sh build         # static musl build
#   OUT=bin/qsp-cli-clang CC=clang ./build.sh build
#   OUT=bin/qsp-cli-native EXTRA_CFLAGS="-march=native" ./build.sh build
set -eu
cd "$(dirname "$0")"
CC="${CC:-gcc}"
OUT="${OUT:-bin/qsp-cli}"
EXTRA_CFLAGS="${EXTRA_CFLAGS:-}"
EXTRA_LDFLAGS="${EXTRA_LDFLAGS:-}"
CC_VER="$("$CC" --version | head -n 1)"
# shellcheck disable=SC2086
CFLAGS="-std=c17 -O3 -flto -Wall -Wextra -Werror $EXTRA_CFLAGS"
LIB_SRCS="src/bigint.c src/intmath.c src/gf2.c src/profile.c src/sieve.c src/qsp.c"
mkdir -p bin "$(dirname "$OUT")"
TEST_OUT="${TEST_OUT:-bin/test_qsp}"

case "${1:-build}" in
  build)
    # shellcheck disable=SC2086
    "$CC" $CFLAGS -DQSP_CC_VERSION="\"$CC_VER\"" -Isrc $LIB_SRCS src/main.c -o "$OUT" -flto $EXTRA_LDFLAGS -lm
    ;;
  test)
    mkdir -p "$(dirname "$TEST_OUT")"
    # shellcheck disable=SC2086
    "$CC" $CFLAGS -DQSP_CC_VERSION="\"$CC_VER\"" -Isrc $LIB_SRCS tests/test_qsp.c -o "$TEST_OUT" -flto $EXTRA_LDFLAGS -lm
    "$TEST_OUT"
    ;;
  clean)
    rm -rf bin
    ;;
  *)
    echo "usage: [CC=cc] [OUT=path] [EXTRA_CFLAGS=...] [EXTRA_LDFLAGS=...] $0 [build|test|clean]" >&2
    exit 2
    ;;
esac
