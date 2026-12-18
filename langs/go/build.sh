#!/usr/bin/env sh
# Build the Go CLI. Every variant compiles the identical main.go; only the Go toolchain (and, for pgo, the
# profile-guided optimization profile) differs. GOTOOLCHAIN=local pins each build to the chosen toolchain.
#   ./build.sh                                  # go -> bin/qsp-cli (default, unchanged)
#   OUT=bin/qsp-cli-go127 ./build.sh
#   GO=go1.26.1 OUT=bin/qsp-cli-go126 ./build.sh   # GOTOOLCHAIN-managed version
# Named variants (output bin/qsp-cli-<variant>):
#   ./build.sh 1.22 | 1.23 | 1.24 | 1.25 | 1.26   # ~/.local/share/qsp-runtimes/go-1.xx/bin/go
#   ./build.sh 1.27                              # base-image Go 1.27 (/usr/local/go/bin/go, or 'go' on PATH)
#   ./build.sh 1.27-pgo                          # Go 1.27 + -pgo=pgo/qsp.pgo (profile in pgo/qsp.pgo)
#   ./build.sh all                               # every variant above whose toolchain is installed (others skipped)
#   ./build.sh pgo-profile                       # regenerate pgo/qsp.pgo with the Go 1.27 toolchain (see pgo/)
set -eu
cd "$(dirname "$0")"
GO="${GO:-go}"
OUT="${OUT:-bin/qsp-cli}"
export GOTOOLCHAIN=local

RUNTIMES_DIR="${QSP_GO_RUNTIMES_DIR:-$HOME/.local/share/qsp-runtimes}"
SYSTEM_GO="${QSP_SYSTEM_GO:-/usr/local/go/bin/go}"
PGO_PROFILE=pgo/qsp.pgo

build_default() {
  mkdir -p bin "$(dirname "$OUT")"
  "$GO" build -trimpath -ldflags="-s -w" -o "$OUT" .
}

go_minor() {  # "1.27" from "go version go1.27.3 linux/amd64"
  "$1" version 2>/dev/null | awk '{v=$3; sub(/^go/, "", v); split(v, a, "."); print a[1] "." a[2]}'
}

# go127: path of the Go 1.27 toolchain (base image first, then PATH, then a persistent copy), or empty.
go127() {
  for g in "$SYSTEM_GO" "$(command -v go 2>/dev/null || true)" "$RUNTIMES_DIR/go-1.27/bin/go"; do
    if [ -n "$g" ] && [ -x "$g" ] && [ "$(go_minor "$g")" = "1.27" ]; then echo "$g"; return 0; fi
  done
  echo ""
}

# build_variant <variant> <go binary> <pgo profile or ""> <version suffix>
build_variant() {
  v="$1"; g="$2"; pgo="$3"; suffix="$4"
  mkdir -p bin
  ldflags="-s -w"
  [ -n "$suffix" ] && ldflags="$ldflags -X main.variantSuffix=$suffix"
  if [ -n "$pgo" ]; then
    "$g" build -trimpath -pgo="$pgo" -ldflags="$ldflags" -o "bin/qsp-cli-$v" .
  else
    "$g" build -trimpath -ldflags="$ldflags" -o "bin/qsp-cli-$v" .
  fi
  printf '  %-18s %s\n' "go-$v" "bin/qsp-cli-$v: $(./bin/qsp-cli-"$v" --version)"
}

run_variant() {
  v="$1"
  case "$v" in
    1.22|1.23|1.24|1.25|1.26)
      g="$RUNTIMES_DIR/go-$v/bin/go"
      [ -x "$g" ] || { printf '  %-18s skipped (%s not installed; ./scripts/setup-runtimes.sh)\n' "go-$v" "$g"; return 0; }
      build_variant "$v" "$g" "" "" ;;
    1.27|1.27-pgo|simd)
      g="$(go127)"
      [ -n "$g" ] || { printf '  %-18s skipped (Go 1.27 not found)\n' "go-$v"; return 0; }
      if [ "$v" = 1.27-pgo ]; then
        [ -f "$PGO_PROFILE" ] || { printf '  %-18s skipped (%s missing)\n' "go-$v" "$PGO_PROFILE"; return 0; }
        build_variant "$v" "$g" "$PGO_PROFILE" pgo
      elif [ "$v" = simd ]; then
        mkdir -p bin
        "$g" build -trimpath -tags simd -ldflags="-s -w -X main.variantSuffix=avx2-simd" -o "bin/qsp-cli-simd" .
        printf '  %-18s %s\n' "go-simd" "bin/qsp-cli-simd: $(./bin/qsp-cli-simd --version)"
      else
        build_variant "$v" "$g" "" ""
      fi ;;
    *) echo "unknown variant: $v" >&2; return 2 ;;
  esac
}

build_all() {
  failed=0
  for v in 1.22 1.23 1.24 1.25 1.26 1.27 1.27-pgo simd; do
    run_variant "$v" || failed=1
  done
  return $failed
}

# Regenerate pgo/qsp.pgo: CPU profile of pgo/profile_workload_test.go over the sweep vectors (12d..39d),
# collected with the Go 1.27 toolchain. Deterministic input, but profiles vary slightly between collections.
pgo_profile() {
  g="$(go127)"
  [ -n "$g" ] || { echo "Go 1.27 not found" >&2; return 1; }
  mkdir -p pgo
  python3 - <<'PY' > pgo/.workload.txt
import json
d = json.load(open("../../core/vectors/sweep.json"))
ns = [v["n"] for v in d["vectors"] if 12 <= v["digits"] <= 39]
print("\n".join(ns * 2))
PY
  QSP_PGO_VECTORS="$PWD/pgo/.workload.txt" "$g" test -run TestPGOProfileWorkload -cpuprofile "$PWD/pgo/qsp.pgo" . >/dev/null
  rm -f pgo/.workload.txt
  echo "  wrote $PGO_PROFILE ($("$g" tool pprof -top "$PGO_PROFILE" 2>/dev/null | sed -n 's/^Duration: //p'))"
}

case "${1:-build}" in
  build) build_default ;;
  all) build_all ;;
  pgo-profile) pgo_profile ;;
  -h|--help) sed -n '2,15p' "$0" ;;
  *) run_variant "$1" ;;
esac
