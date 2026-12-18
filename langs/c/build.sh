#!/usr/bin/env sh
set -eu
cd "$(dirname "$0")"
CC="${CC:-gcc}"
CC_VER="$("$CC" --version | head -n 1)"
CFLAGS="-std=c17 -O3 -flto -Wall -Wextra -Werror"
LIB_SRCS="src/bigint.c src/intmath.c src/gf2.c src/profile.c src/sieve.c src/qsp.c"
mkdir -p bin

case "${1:-build}" in
  build)
    "$CC" $CFLAGS -DQSP_CC_VERSION="\"$CC_VER\"" -Isrc $LIB_SRCS src/main.c -o bin/qsp-cli -flto -lm
    ;;
  test)
    "$CC" $CFLAGS -DQSP_CC_VERSION="\"$CC_VER\"" -Isrc $LIB_SRCS tests/test_qsp.c -o bin/test_qsp -flto -lm
    ./bin/test_qsp
    ;;
  clean)
    rm -rf bin
    ;;
  *)
    echo "usage: $0 [build|test|clean]" >&2
    exit 2
    ;;
esac
