#!/usr/bin/env sh
# Build the Rust CLI (cargo build --release). Variant-ready:
#   ./build.sh                                   # -> target/release/qsp-cli (default, unchanged)
#   OUT=bin/qsp-cli-native RUSTFLAGS="-C target-cpu=native" ./build.sh   # copies the binary to OUT
#   TOOLCHAIN=1.86 OUT=bin/qsp-cli-rust186 ./build.sh                    # cargo +1.86 (needs rustup)
#   CARGO_TARGET_DIR=target/variant-x OUT=bin/qsp-cli-x ./build.sh       # separate target dir per variant
set -eu
cd "$(dirname "$0")"
CARGO="${CARGO:-cargo}"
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
