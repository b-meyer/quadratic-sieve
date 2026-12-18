#!/usr/bin/env sh
# Build the Go CLI. Variant-ready: choose the toolchain and output per variant, e.g.
#   ./build.sh                                  # go -> bin/qsp-cli (default, unchanged)
#   OUT=bin/qsp-cli-go127 ./build.sh
#   GO=go1.26.1 OUT=bin/qsp-cli-go126 ./build.sh   # GOTOOLCHAIN-managed version
set -eu
cd "$(dirname "$0")"
GO="${GO:-go}"
OUT="${OUT:-bin/qsp-cli}"
mkdir -p bin "$(dirname "$OUT")"
"$GO" build -trimpath -ldflags="-s -w" -o "$OUT" .
