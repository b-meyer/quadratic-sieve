#!/usr/bin/env sh
# Build the C# / .NET CLI variants. Every variant compiles the identical QSP.Cli/Program.cs + src/QSP.Core sources
# with the .NET SDK (~/.dotnet); only the target framework and the compilation mode differ.
#
#   ./build.sh                 # framework-dependent net8.0 .. net11.0 -> QSP.Cli/bin/Release/<tfm>/ (default; unchanged paths)
#   ./build.sh <variant>       # one variant: net8 | net9 | net10 | net11
#                                          net8-r2r | net9-r2r | net10-r2r | net11-r2r   (ReadyToRun, framework-dependent)
#                                          net8-aot | net9-aot | net10-aot | net11-aot   (NativeAOT, linux-x64)
#   ./build.sh all             # every variant above whose SDK / prerequisites are installed (others are skipped)
#   ./build.sh --no-restore    # extra '-...' args are passed through to dotnet
#
# Outputs:
#   netN       QSP.Cli/bin/Release/netN.0/QSP.Cli.dll      run with: dotnet QSP.Cli/bin/Release/netN.0/QSP.Cli.dll
#   netN-r2r   bin/variants/netN-r2r/QSP.Cli               apphost + ReadyToRun images (DOTNET_ReadyToRun=0 falls back to JIT)
#   netN-aot   bin/variants/netN-aot/QSP.Cli               self-contained native executable
#
# deps.json fix: 'dotnet build QSP.sln -c Release' could leave QSP.Cli/bin/Release/<tfm>/QSP.Cli.deps.json without
# its QSP.Core entry (FileNotFoundException: QSP.Core at startup). Each target framework is therefore built by
# building QSP.Cli.csproj directly (-f <tfm>), and afterwards the output is checked to contain QSP.Core.dll and a
# deps.json that lists QSP.Core; a bad output is rebuilt once from scratch (QSP.Cli obj/bin for that tfm removed).
#
# NativeAOT needs a native linker: clang (or gcc) plus the zlib link library (libz.so / libz.a from zlib1g-dev).
# When zlib1g-dev is not installed system-wide, a copy extracted under
# ~/.local/share/qsp-runtimes/nativeaot-libs/usr (./scripts/setup-runtimes.sh, no sudo) is used via LIBRARY_PATH.
set -eu
cd "$(dirname "$0")"
export DOTNET_NOLOGO=1 DOTNET_CLI_TELEMETRY_OPTOUT=1

DOTNET="${DOTNET:-}"
if [ -z "$DOTNET" ]; then
  if command -v dotnet >/dev/null 2>&1; then DOTNET=dotnet
  elif [ -x "$HOME/.dotnet/dotnet" ]; then DOTNET="$HOME/.dotnet/dotnet"
  fi
fi

TFMS="8 9 10 11"
VARIANTS="net8 net9 net10 net11 net8-r2r net9-r2r net10-r2r net11-r2r net8-aot net9-aot net10-aot net11-aot"
RID="linux-$(uname -m | sed 's/x86_64/x64/; s/aarch64/arm64/')"
AOT_LIBS="${QSP_NATIVEAOT_LIBS:-$HOME/.local/share/qsp-runtimes/nativeaot-libs}"
CLI=QSP.Cli/QSP.Cli.csproj
PASSTHRU=""
case "$(uname -m)" in
  x86_64|amd64) RID_LIBDIR=x86_64-linux-gnu ;;
  aarch64|arm64) RID_LIBDIR=aarch64-linux-gnu ;;
  *) RID_LIBDIR=lib ;;
esac
PROBE_DIR=""

skip() { printf '  %-18s skipped (%s)\n' "$1" "$2"; }

have_dotnet() { [ -n "$DOTNET" ] && command -v "$DOTNET" >/dev/null 2>&1; }

# SDK that can target netN.0: an SDK whose major version is >= N.
sdk_for() {
  have_dotnet || return 1
  "$DOTNET" --list-sdks 2>/dev/null | awk -v n="$1" '{split($1, a, "."); if (a[1] + 0 >= n + 0) found = 1} END {exit !found}'
}

runtime_for() {
  have_dotnet || return 1
  "$DOTNET" --list-runtimes 2>/dev/null | awk -v n="$1" '$1 == "Microsoft.NETCore.App" {split($2, a, "."); if (a[1] + 0 == n + 0) found = 1} END {exit !found}'
}

# deps_ok <dir>: QSP.Core.dll present and QSP.Cli.deps.json lists QSP.Core.
deps_ok() {
  [ -f "$1/QSP.Core.dll" ] && [ -f "$1/QSP.Cli.deps.json" ] && grep -q '"QSP.Core/' "$1/QSP.Cli.deps.json"
}

report() {  # report <target> <path> <version command...>
  name="$1"; path="$2"; shift 2
  v="$("$@" --version 2>&1 | head -1)" || true
  printf '  %-18s %s: %s\n' "$name" "$path" "$v"
}

build_fd() {  # framework-dependent netN.0
  n="$1"; tfm="net$n.0"; dir="QSP.Cli/bin/Release/$tfm"
  sdk_for "$n" || { skip "csharp-net$n" "no .NET SDK >= $n installed"; return 0; }
  runtime_for "$n" || { skip "csharp-net$n" ".NET $n runtime not installed"; return 0; }
  # shellcheck disable=SC2086
  "$DOTNET" build "$CLI" -c Release -f "$tfm" $PASSTHRU >/dev/null
  if ! deps_ok "$dir"; then
    echo "  csharp-net$n: $dir/QSP.Cli.deps.json lacks QSP.Core; rebuilding from scratch" >&2
    rm -rf "QSP.Cli/obj/Release/$tfm" "$dir"
    # shellcheck disable=SC2086
    "$DOTNET" build "$CLI" -c Release -f "$tfm" $PASSTHRU >/dev/null
    deps_ok "$dir" || { echo "csharp-net$n: $dir still lacks QSP.Core" >&2; return 1; }
  fi
  report "csharp-net$n" "$dir/QSP.Cli.dll" "$DOTNET" "$dir/QSP.Cli.dll"
}

build_r2r() {
  n="$1"; tfm="net$n.0"; dir="bin/variants/net$n-r2r"
  sdk_for "$n" || { skip "csharp-net$n-r2r" "no .NET SDK >= $n installed"; return 0; }
  runtime_for "$n" || { skip "csharp-net$n-r2r" ".NET $n runtime not installed"; return 0; }
  rm -rf "$dir"
  # shellcheck disable=SC2086
  "$DOTNET" publish "$CLI" -c Release -f "$tfm" -r "$RID" --self-contained false -p:PublishReadyToRun=true -o "$dir" $PASSTHRU >/dev/null
  deps_ok "$dir" || { echo "csharp-net$n-r2r: $dir lacks QSP.Core in deps.json" >&2; return 1; }
  report "csharp-net$n-r2r" "$dir/QSP.Cli" "$dir/QSP.Cli"
}

# aot_library_path: prints "" when the system linker finds -lz, the persistent lib dir when that provides it,
# or returns 1 when neither does. Probed once per invocation with the C compiler NativeAOT links through.
AOT_LIBPATH_CHECKED=""
AOT_LIBPATH=""
aot_library_path() {
  if [ -z "$AOT_LIBPATH_CHECKED" ]; then
    AOT_LIBPATH_CHECKED=1
    cc=gcc; command -v clang >/dev/null 2>&1 && cc=clang
    libdir="$AOT_LIBS/usr/lib/$RID_LIBDIR"
    PROBE_DIR="$(mktemp -d "${TMPDIR:-/workspace/Temp}/qsp-aot-probe.XXXXXX")"
    printf 'int main(void){return 0;}\n' > "$PROBE_DIR/probe.c"
    if "$cc" "$PROBE_DIR/probe.c" -lz -o "$PROBE_DIR/probe" >/dev/null 2>&1; then
      AOT_LIBPATH=""
    elif { [ -e "$libdir/libz.so" ] || [ -e "$libdir/libz.a" ]; } && \
         LIBRARY_PATH="$libdir" "$cc" "$PROBE_DIR/probe.c" -lz -o "$PROBE_DIR/probe" >/dev/null 2>&1; then
      AOT_LIBPATH="$libdir"
    else
      AOT_LIBPATH=missing
    fi
    rm -rf "$PROBE_DIR"
  fi
  [ "$AOT_LIBPATH" != missing ] || return 1
  printf '%s' "$AOT_LIBPATH"
}

build_aot() {
  n="$1"; tfm="net$n.0"; dir="bin/variants/net$n-aot"
  sdk_for "$n" || { skip "csharp-net$n-aot" "no .NET SDK >= $n installed"; return 0; }
  command -v clang >/dev/null 2>&1 || command -v gcc >/dev/null 2>&1 || { skip "csharp-net$n-aot" "no clang / gcc linker (apt: clang)"; return 0; }
  lp="$(aot_library_path)" || { skip "csharp-net$n-aot" "zlib link library missing (apt: zlib1g-dev, or ./scripts/setup-runtimes.sh)"; return 0; }
  rm -rf "$dir"
  # shellcheck disable=SC2086
  LIBRARY_PATH="${lp}${lp:+${LIBRARY_PATH:+:}}${LIBRARY_PATH:-}" \
    "$DOTNET" publish "$CLI" -c Release -f "$tfm" -r "$RID" -p:PublishAot=true -o "$dir" $PASSTHRU >/dev/null
  [ -x "$dir/QSP.Cli" ] || { echo "csharp-net$n-aot: $dir/QSP.Cli not produced" >&2; return 1; }
  rm -f "$dir/QSP.Cli.dbg"
  report "csharp-net$n-aot" "$dir/QSP.Cli" "$dir/QSP.Cli"
}

run_variant() {
  case "$1" in
    net8|net9|net10|net11) build_fd "${1#net}" ;;
    net8-r2r|net9-r2r|net10-r2r|net11-r2r) v="${1#net}"; build_r2r "${v%-r2r}" ;;
    net8-aot|net9-aot|net10-aot|net11-aot) v="${1#net}"; build_aot "${v%-aot}" ;;
    *) echo "unknown variant: $1 (expected one of: $VARIANTS)" >&2; return 2 ;;
  esac
}

build_default() {
  if ! have_dotnet; then echo "dotnet not found (./scripts/setup-runtimes.sh)" >&2; return 1; fi
  failed=0
  for n in $TFMS; do build_fd "$n" || failed=1; done
  return $failed
}

build_all() {
  if ! have_dotnet; then echo "  csharp: skipped (dotnet not found)"; return 0; fi
  failed=0
  for v in $VARIANTS; do run_variant "$v" || failed=1; done
  return $failed
}

mode=""
for a in "$@"; do
  case "$a" in
    -h|--help) mode=help ;;
    -*) PASSTHRU="$PASSTHRU $a" ;;
    *) if [ -z "$mode" ]; then mode="$a"; else echo "unexpected argument: $a" >&2; exit 2; fi ;;
  esac
done

case "${mode:-default}" in
  default) build_default ;;
  all) build_all ;;
  help) sed -n '2,24p' "$0" ;;
  *) run_variant "$mode" ;;
esac
