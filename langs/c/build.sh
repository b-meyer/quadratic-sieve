#!/usr/bin/env sh
# Build the C CLI. Every variant compiles the identical src/*.c; only the compiler and flags differ.
#   ./build.sh build                                          # gcc -> bin/qsp-cli (default, unchanged)
#   ./build.sh gcc14                                          # gcc -std=c17 -O3 -flto              -> bin/qsp-cli-gcc14
#   ./build.sh gcc14-native                                   # gcc -std=c17 -O3 -flto -march=native -> bin/qsp-cli-gcc14-native
#   ./build.sh clang                                          # clang -std=c17 -O3 -flto            -> bin/qsp-cli-clang
#   ./build.sh musl                                           # musl-gcc -std=c17 -O3 -flto -static -> bin/qsp-cli-musl
#   ./build.sh all                                            # every variant above whose compiler is installed
#                                                             # (missing compilers are skipped with a note)
#   ./build.sh test | clean
# Environment overrides for 'build' / 'test' (unchanged): CC, OUT, EXTRA_CFLAGS, EXTRA_LDFLAGS, TEST_OUT.
#   OUT=bin/qsp-cli-musl CC=musl-gcc ./build.sh build
set -eu
cd "$(dirname "$0")"
CC="${CC:-gcc}"
OUT="${OUT:-bin/qsp-cli}"
EXTRA_CFLAGS="${EXTRA_CFLAGS:-}"
EXTRA_LDFLAGS="${EXTRA_LDFLAGS:-}"

VARIANTS="gcc14 gcc14-native clang musl simd mt"
WARN="-Wall -Wextra -Werror"
LIB_SRCS="src/bigint.c src/intmath.c src/gf2.c src/profile.c src/sieve.c src/qsp.c"
mkdir -p bin
TEST_OUT="${TEST_OUT:-bin/test_qsp}"

# Version number of a compiler, e.g. 14.2.0 / 19.1.7 (clang has no -dumpfullversion).
cc_number() {
  v="$("$1" -dumpfullversion 2>/dev/null || true)"
  [ -n "$v" ] || v="$("$1" -dumpversion 2>/dev/null || true)"
  printf '%s' "$v"
}

# compile <cc> <out> <cflags> <ldflags> <version-string> <sources...>
compile() {
  cc="$1"; out="$2"; cflags="$3"; ldflags="$4"; ver="$5"; shift 5
  mkdir -p "$(dirname "$out")"
  # shellcheck disable=SC2086
  "$cc" $cflags -DQSP_CC_VERSION="\"$ver\"" -Isrc "$@" -o "$out" $ldflags -lm
}

build_default() {
  CC_VER="$("$CC" --version | head -n 1)"
  # shellcheck disable=SC2086
  compile "$CC" "$OUT" "-std=c17 -O3 -flto $WARN $EXTRA_CFLAGS" "-flto $EXTRA_LDFLAGS" "$CC_VER" $LIB_SRCS src/main.c
}

# variant_cc <variant>: the compiler a named variant needs
variant_cc() {
  case "$1" in
    gcc14|gcc14-native|simd|mt) echo gcc ;;
    clang) echo clang ;;
    musl) echo musl-gcc ;;
  esac
}

build_variant() {
  v="$1"; cc="$(variant_cc "$v")"
  num="$(cc_number "$cc")"
  case "$v" in
    gcc14)        compile "$cc" bin/qsp-cli-gcc14        "-std=c17 -O3 -flto $WARN"                "-flto"         "gcc $num" $LIB_SRCS src/main.c ;;
    gcc14-native) compile "$cc" bin/qsp-cli-gcc14-native "-std=c17 -O3 -flto $WARN -march=native"  "-flto"         "gcc $num (-march=native)" $LIB_SRCS src/main.c ;;
    clang)        compile "$cc" bin/qsp-cli-clang        "-std=c17 -O3 -flto $WARN"                "-flto"         "clang $num" $LIB_SRCS src/main.c ;;
    musl)         compile "$cc" bin/qsp-cli-musl         "-std=c17 -O3 -flto $WARN -static"        "-flto -static" "musl-gcc $num (musl static)" $LIB_SRCS src/main.c ;;
    simd)         compile "$cc" bin/qsp-cli-simd         "-std=c17 -O3 -flto $WARN -mavx2 -DQSP_SIMD" "-flto"      "gcc $num (AVX2 SIMD)" $LIB_SRCS src/main.c ;;
    mt)           compile "$cc" bin/qsp-cli-mt           "-std=c17 -O3 -flto $WARN -DQSP_MT -pthread" "-flto -pthread" "gcc $num (MT)" $LIB_SRCS src/main.c ;;
  esac
  printf '  %-13s %s\n' "c-$v" "bin/qsp-cli-$v: $(./bin/qsp-cli-"$v" --version)"
}

build_all() {
  failed=0
  for v in $VARIANTS; do
    cc="$(variant_cc "$v")"
    if ! command -v "$cc" >/dev/null 2>&1; then
      printf '  %-13s skipped (%s not installed)\n' "c-$v" "$cc"
      continue
    fi
    build_variant "$v" || failed=1
  done
  return $failed
}

case "${1:-build}" in
  build) build_default ;;
  all) build_all ;;
  gcc14|gcc14-native|clang|musl|simd|mt) build_variant "$1" ;;
  test)
    CC_VER="$("$CC" --version | head -n 1)"
    mkdir -p "$(dirname "$TEST_OUT")"
    # shellcheck disable=SC2086
    compile "$CC" "$TEST_OUT" "-std=c17 -O3 -flto $WARN $EXTRA_CFLAGS" "-flto $EXTRA_LDFLAGS" "$CC_VER" $LIB_SRCS tests/test_qsp.c
    "$TEST_OUT"
    ;;
  clean)
    rm -rf bin
    ;;
  *)
    echo "usage: [CC=cc] [OUT=path] [EXTRA_CFLAGS=...] [EXTRA_LDFLAGS=...] $0 [build|all|gcc14|gcc14-native|clang|musl|test|clean]" >&2
    exit 2
    ;;
esac
