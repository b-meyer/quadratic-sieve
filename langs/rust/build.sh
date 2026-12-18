#!/usr/bin/env sh
# Build the Rust CLI (cargo build --release). Every variant compiles the identical src/*.rs; only the
# toolchain, RUSTFLAGS and target triple differ. Each variant uses its own target dir
# (target/variants/<variant>) so differing flags / toolchains never rebuild or clobber each other's cache.
#   ./build.sh                                   # -> target/release/qsp-cli (default, unchanged)
#   OUT=bin/qsp-cli-native RUSTFLAGS="-C target-cpu=native" ./build.sh   # copies the binary to OUT
#   TOOLCHAIN=1.86 OUT=bin/qsp-cli-rust186 ./build.sh                    # cargo +1.86 (needs rustup)
#   CARGO_TARGET_DIR=target/variant-x OUT=bin/qsp-cli-x ./build.sh       # separate target dir per variant
# Named variants (output bin/qsp-cli-<variant>):
#   ./build.sh 1.85            # system /usr/bin/cargo (rustc 1.85), release LTO
#   ./build.sh 1.85-native     # system /usr/bin/cargo + RUSTFLAGS="-C target-cpu=native"
#   ./build.sh <latest>        # rustup stable (~/.cargo/bin/cargo), release LTO        e.g. ./build.sh 1.100
#   ./build.sh <latest>-native # rustup stable + RUSTFLAGS="-C target-cpu=native"
#   ./build.sh musl            # rustup stable --target x86_64-unknown-linux-musl (static)
#   ./build.sh all             # every variant above whose toolchain / target is installed (others skipped)
set -eu
cd "$(dirname "$0")"
CARGO="${CARGO:-cargo}"

SYSTEM_CARGO="${QSP_SYSTEM_CARGO:-/usr/bin/cargo}"
RUSTUP_CARGO="${QSP_RUSTUP_CARGO:-$HOME/.cargo/bin/cargo}"
MUSL_TARGET=x86_64-unknown-linux-musl

# "1.100" from "cargo 1.100.1 (...)"
cargo_minor() {
  "$1" --version 2>/dev/null | awk '{split($2, a, "."); print a[1] "." a[2]}'
}
LATEST=""
[ -x "$RUSTUP_CARGO" ] && LATEST="$(cargo_minor "$RUSTUP_CARGO")"

rustc_of() {  # rustc binary matching a cargo binary
  d="$(dirname "$1")"
  if [ -x "$d/rustc" ]; then echo "$d/rustc"; else echo rustc; fi
}

musl_installed() {
  ru="$(dirname "$RUSTUP_CARGO")/rustup"
  [ -x "$ru" ] || return 1
  "$ru" target list --installed --toolchain stable 2>/dev/null | grep -qx "$MUSL_TARGET"
}

build_default() {
  if [ -n "${TOOLCHAIN:-}" ]; then
    "$CARGO" "+$TOOLCHAIN" build --release
  else
    "$CARGO" build --release
  fi
  BIN="${CARGO_TARGET_DIR:-target}/release/qsp-cli"
  if [ -n "${OUT:-}" ] && [ "$OUT" != "$BIN" ]; then
    mkdir -p "$(dirname "$OUT")"
    cp -f "$BIN" "$OUT"
  fi
}

# build_variant <variant-name> <cargo> <rustflags> <target-triple or ""> <version-suffix> [extra cargo args...]
build_variant() {
  v="$1"; cargo="$2"; flags="$3"; triple="$4"; suffix="$5"; shift 5
  tdir="target/variants/$v"
  if [ -n "$triple" ]; then
    CARGO_TARGET_DIR="$tdir" RUSTFLAGS="$flags" RUSTC="$(rustc_of "$cargo")" QSP_RUST_VARIANT="$suffix" \
      "$cargo" build --release --locked --target "$triple" "$@"
    bin="$tdir/$triple/release/qsp-cli"
  else
    CARGO_TARGET_DIR="$tdir" RUSTFLAGS="$flags" RUSTC="$(rustc_of "$cargo")" QSP_RUST_VARIANT="$suffix" \
      "$cargo" build --release --locked "$@"
    bin="$tdir/release/qsp-cli"
  fi
  mkdir -p bin
  cp -f "$bin" "bin/qsp-cli-$v"
  printf '  %-18s %s\n' "rust-$v" "bin/qsp-cli-$v: $(./bin/qsp-cli-"$v" --version)"
}

# Resolve a named variant; returns 1 (with a note) when its toolchain / target is missing.
run_variant() {
  v="$1"; quiet="${2:-}"
  case "$v" in
    1.85)
      [ -x "$SYSTEM_CARGO" ] || { printf '  %-18s skipped (%s not installed)\n' "rust-$v" "$SYSTEM_CARGO"; return 0; }
      build_variant 1.85 "$SYSTEM_CARGO" "" "" "" ;;
    1.85-native)
      [ -x "$SYSTEM_CARGO" ] || { printf '  %-18s skipped (%s not installed)\n' "rust-$v" "$SYSTEM_CARGO"; return 0; }
      build_variant 1.85-native "$SYSTEM_CARGO" "-C target-cpu=native" "" "target-cpu=native" ;;
    musl)
      if [ -z "$LATEST" ]; then printf '  %-18s skipped (%s not installed)\n' "rust-musl" "$RUSTUP_CARGO"; return 0; fi
      musl_installed || { printf '  %-18s skipped (%s target not installed; rustup target add %s)\n' "rust-musl" "$MUSL_TARGET" "$MUSL_TARGET"; return 0; }
      build_variant musl "$RUSTUP_CARGO" "" "$MUSL_TARGET" "musl static" ;;
    simd)
      if [ -z "$LATEST" ]; then printf '  %-18s skipped (%s not installed)\n' "rust-simd" "$RUSTUP_CARGO"; return 0; fi
      build_variant simd "$RUSTUP_CARGO" "" "" "AVX2 SIMD" --features simd ;;
    mt)
      if [ -z "$LATEST" ]; then printf '  %-18s skipped (%s not installed)\n' "rust-mt" "$RUSTUP_CARGO"; return 0; fi
      build_variant mt "$RUSTUP_CARGO" "" "" "MT" --features mt ;;
    *)
      if [ -n "$LATEST" ] && { [ "$v" = "$LATEST" ] || [ "$v" = "$LATEST-native" ]; }; then
        if [ "$v" = "$LATEST-native" ]; then
          build_variant "$v" "$RUSTUP_CARGO" "-C target-cpu=native" "" "target-cpu=native"
        else
          build_variant "$v" "$RUSTUP_CARGO" "" "" ""
        fi
      elif [ -z "$LATEST" ] && [ -z "$quiet" ]; then
        printf '  %-18s skipped (%s not installed)\n' "rust-$v" "$RUSTUP_CARGO"; return 0
      else
        echo "unknown variant: $v" >&2; return 2
      fi ;;
  esac
}

build_all() {
  failed=0
  run_variant 1.85 || failed=1
  run_variant 1.85-native || failed=1
  if [ -n "$LATEST" ]; then
    run_variant "$LATEST" || failed=1
    run_variant "$LATEST-native" || failed=1
    run_variant simd || failed=1
    run_variant mt || failed=1
  else
    printf '  %-18s skipped (%s not installed; ./scripts/setup-runtimes.sh)\n' "rust-<latest>" "$RUSTUP_CARGO"
  fi
  run_variant musl || failed=1
  return $failed
}

case "${1:-build}" in
  build) build_default ;;
  all) build_all ;;
  -h|--help) sed -n '2,17p' "$0" ;;
  *) run_variant "$1" ;;
esac
