#!/usr/bin/env sh
# Idempotent runtime bootstrap for the QSP runtime matrix (core/langs.json).
#
#   ./scripts/setup-runtimes.sh --check    # report every registered target: available?, where its runtime lives
#                                         # (persistent = under $HOME, survives a box reimage; ephemeral = on /)
#   ./scripts/setup-runtimes.sh           # user-space setup (no sudo): uv Pythons + the python-numpy venv
#                                         # + JavaScript runtimes (Node.js 20 / 22 LTS, Bun, Deno)
#                                         # + rustup stable toolchain + x86_64-unknown-linux-musl target
#                                         # + Go toolchains 1.22 .. 1.26 (go-1.27 is the base-image Go)
#                                         # + NativeAOT link libraries for the C# variants (zlib1g-dev, extracted
#                                         #   without sudo into ~/.local/share/qsp-runtimes/nativeaot-libs when missing)
#   ./scripts/setup-runtimes.sh --system  # also install apt-only compilers (clang, musl-tools, zlib1g-dev) via sudo apt-get
#
# Persistent user-space locations used here:
#   ~/.local/share/uv/python/          CPython 3.12 / 3.13 / 3.14 / 3.15, free-threaded 3.13t / 3.14t, PyPy 3.11
#                                      (uv python install)
#   ~/.local/share/qsp-venvs/numpy     python-numpy venv (uv venv + numpy), shared by every worktree
#   ~/.dotnet                          .NET SDK + runtimes 8..11
#   ~/.local/share/qsp-runtimes/node-20  Node.js 20 LTS (nodejs.org linux tarball, SHA-256 verified)
#   ~/.local/share/qsp-runtimes/node-22  Node.js 22 LTS (nodejs.org linux tarball, SHA-256 verified)
#   ~/.bun/bin/bun                     Bun (GitHub release zip)
#   ~/.deno/bin/deno                   Deno (dl.deno.land release zip)
#   ~/.rustup, ~/.cargo/bin            rustup + stable toolchain (rust-1.100*) and the musl std target;
#                                      the system /usr/bin/rustc (1.85) is left untouched
#   ~/.local/share/qsp-runtimes/go-1.22 .. go-1.26
#                                      Go 1.22.12 / 1.23.12 / 1.24.13 / 1.25.14 / 1.26.12 (go.dev linux tarball,
#                                      SHA-256 verified); go-1.27 uses the base-image /usr/local/go (Go 1.27.x)
#   ~/.local/share/qsp-runtimes/nativeaot-libs
#                                      zlib1g-dev (libz.so / libz.a + headers) extracted with 'apt-get download' + 'dpkg -x',
#                                      used by langs/csharp/build.sh for NativeAOT when the system linker cannot find -lz
set -eu
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
MODE="setup"
case "${1:-}" in
  --check) MODE="check" ;;
  --system) MODE="system" ;;
  "") ;;
  -h|--help) sed -n '2,14p' "$0"; exit 0 ;;
  *) echo "usage: $0 [--check|--system]" >&2; exit 2 ;;
esac

NUMPY_VENV="${QSP_NUMPY_VENV:-$HOME/.local/share/qsp-venvs/numpy}"
NUMPY_PYTHON="${QSP_NUMPY_PYTHON:-cpython-3.13}"
UV_PYTHONS="cpython-3.12 cpython-3.13 cpython-3.13t cpython-3.14 cpython-3.14t cpython-3.15 pypy-3.11"   # cpython-3.13 backs the python-numpy venv; *t = free-threaded
APT_COMPILERS="clang musl-tools zlib1g-dev"

tool_label() {
  case "$1" in
    */qsp-runtimes/node-20/*) echo node-20 ;;
    */qsp-runtimes/node-22/*) echo node-22 ;;
    */.bun/bin/bun) echo bun ;;
    */.deno/bin/deno) echo deno ;;
    */.cargo/bin/rustup) echo rustup ;;
    */.cargo/bin/rustc) echo rustc-rustup ;;
    */qsp-runtimes/go-1.*/*) basename "$(dirname "$(dirname "$1")")" ;;
    */.dotnet/dotnet) echo dotnet-home ;;
    *) echo "$1" ;;
  esac
}

report() {
  python3 - <<'PY'
import os, shutil, sys
from pathlib import Path
sys.path.insert(0, "core")
import registry
langs = registry.load_languages()
print(f"{'target':18} {'avail':5} {'storage':10} {'runtime location / reason'}")
counts = {"persistent": 0, "ephemeral": 0, "missing": 0}
for name, spec in langs.items():
    ok, why = registry.is_target_available(spec, registry.ROOT)
    cmd = spec.get("cmd") or [""]
    exe = cmd[0]
    loc = shutil.which(exe) if exe and os.sep not in exe else exe
    if loc and not os.path.isabs(loc):
        loc = str((registry.ROOT / spec.get("cwd", ".") / loc).resolve())
    store = registry.persistence(loc) if ok else "missing"
    counts[store] += 1
    built = ""
    if ok and spec.get("build"):
        built = "  [built artifact: " + registry.persistence(loc) + "]"
    print(f"{name:18} {'yes' if ok else 'no':5} {store:10} {loc if ok else why}{built}")
print(f"summary: {counts['persistent']} persistent (/home/box or /workspace), {counts['ephemeral']} ephemeral (root fs, restored by the base image or a rebuild), {counts['missing']} missing")
PY
  echo
  echo "tools:"
  for t in uv gcc clang musl-gcc cargo rustc go node dotnet python3.13 \
           "$HOME/.local/share/qsp-runtimes/node-20/bin/node" "$HOME/.local/share/qsp-runtimes/node-22/bin/node" \
           "$HOME/.bun/bin/bun" "$HOME/.deno/bin/deno" "$HOME/.cargo/bin/rustup" "$HOME/.cargo/bin/rustc" \
           "$HOME/.local/share/qsp-runtimes/go-1.22/bin/go" "$HOME/.local/share/qsp-runtimes/go-1.23/bin/go" \
           "$HOME/.local/share/qsp-runtimes/go-1.24/bin/go" "$HOME/.local/share/qsp-runtimes/go-1.25/bin/go" \
           "$HOME/.local/share/qsp-runtimes/go-1.26/bin/go" \
           "$HOME/.dotnet/dotnet"; do
    p="$(command -v "$t" 2>/dev/null || true)"
    if [ -n "$p" ]; then
      case "$(readlink -f "$p")" in "$HOME"/*) s=persistent ;; *) s=ephemeral ;; esac
      printf '  %-11s %-10s %s\n' "$(tool_label "$t")" "$s" "$p"
    else
      printf '  %-11s %-10s %s\n' "$(tool_label "$t")" "missing" "-"
    fi
  done
}

if [ "$MODE" = check ]; then
  report
  exit 0
fi

if ! command -v uv >/dev/null 2>&1; then
  echo "uv not found on PATH; install uv first (https://docs.astral.sh/uv/)" >&2
  exit 1
fi

echo "== uv Python runtimes ($UV_PYTHONS) =="
for req in $UV_PYTHONS; do
  if uv python find --no-project --managed-python "$req" >/dev/null 2>&1; then
    echo "  $req: present ($(uv python find --no-project --managed-python "$req"))"
  else
    echo "  $req: installing"
    uv python install "$req"
  fi
done

echo "== python-numpy venv ($NUMPY_VENV) =="
MANAGED="$(uv python find --no-project --managed-python "$NUMPY_PYTHON")"
# (Re)create when missing, or when an existing venv is built on an interpreter outside $HOME (e.g. /usr/bin/python3.13),
# which a reimage could replace.
if [ -x "$NUMPY_VENV/bin/python" ]; then
  case "$(readlink -f "$NUMPY_VENV/bin/python")" in
    "$HOME"/*) ;;
    *) echo "  existing venv uses $(readlink -f "$NUMPY_VENV/bin/python") (outside \$HOME); recreating on $MANAGED"
       rm -rf "$NUMPY_VENV" ;;
  esac
fi
if [ ! -x "$NUMPY_VENV/bin/python" ]; then
  mkdir -p "$(dirname "$NUMPY_VENV")"
  uv venv --managed-python --python "$NUMPY_PYTHON" "$NUMPY_VENV"
fi
echo "  interpreter: $(readlink -f "$NUMPY_VENV/bin/python")"
if "$NUMPY_VENV/bin/python" -c "import numpy" >/dev/null 2>&1; then
  echo "  numpy present ($("$NUMPY_VENV/bin/python" -c 'import numpy; print(numpy.__version__)'))"
else
  uv pip install --python "$NUMPY_VENV/bin/python" numpy
fi

# --- JavaScript runtimes (persistent, user-space; no apt) --------------------------------------
NODE_RUNTIMES_DIR="${QSP_NODE_RUNTIMES_DIR:-$HOME/.local/share/qsp-runtimes}"
DL_DIR="$HOME/.cache/qsp-runtime-downloads"
case "$(uname -m)" in
  x86_64|amd64) NODE_ARCH=x64; BUN_ARCH=x64; DENO_ARCH=x86_64 ;;
  aarch64|arm64) NODE_ARCH=arm64; BUN_ARCH=aarch64; DENO_ARCH=aarch64 ;;
  *) NODE_ARCH=""; BUN_ARCH=""; DENO_ARCH="" ;;
esac

fetch() { curl -fsSL --retry 3 -o "$2" "$1"; }

install_node_lts() {  # install_node_lts <major>: latest v<major>.x tarball from nodejs.org, verified against SHASUMS256.txt
  major="$1"; dest="$NODE_RUNTIMES_DIR/node-$major"
  if [ -x "$dest/bin/node" ]; then
    echo "  node-$major: present ($("$dest/bin/node" --version) at $dest/bin/node)"
    return 0
  fi
  base="https://nodejs.org/dist/latest-v$major.x"
  mkdir -p "$DL_DIR"
  fetch "$base/SHASUMS256.txt" "$DL_DIR/SHASUMS-node$major.txt" || { echo "  node-$major: cannot fetch $base/SHASUMS256.txt" >&2; return 1; }
  file="$(awk -v a="linux-$NODE_ARCH.tar.gz" '$2 ~ a"$" {print $2; exit}' "$DL_DIR/SHASUMS-node$major.txt")"
  [ -n "$file" ] || { echo "  node-$major: no linux-$NODE_ARCH tarball listed" >&2; return 1; }
  echo "  node-$major: installing $file"
  fetch "$base/$file" "$DL_DIR/$file"
  ( cd "$DL_DIR" && grep " $file\$" "SHASUMS-node$major.txt" | sha256sum -c --quiet - ) || { echo "  node-$major: SHA-256 mismatch" >&2; return 1; }
  tmp="$(mktemp -d "$NODE_RUNTIMES_DIR/.dl-XXXXXX")"
  tar -xzf "$DL_DIR/$file" -C "$tmp"
  rm -rf "$dest"; mv "$tmp/${file%.tar.gz}" "$dest"; rm -rf "$tmp" "$DL_DIR/$file"
  echo "  node-$major: installed $("$dest/bin/node" --version) at $dest/bin/node"
}

install_bun() {
  dest="$HOME/.bun/bin/bun"
  if [ -x "$dest" ]; then echo "  bun: present ($("$dest" --version) at $dest)"; return 0; fi
  command -v unzip >/dev/null 2>&1 || { echo "  bun: unzip not found" >&2; return 1; }
  tag="$(curl -fsSL --retry 3 https://api.github.com/repos/oven-sh/bun/releases/latest | sed -n 's/.*"tag_name": *"\([^"]*\)".*/\1/p' | head -1)"
  [ -n "$tag" ] || { echo "  bun: cannot resolve the latest release" >&2; return 1; }
  zip="bun-linux-$BUN_ARCH.zip"
  echo "  bun: installing $tag $zip"
  mkdir -p "$DL_DIR"; tmp="$(mktemp -d "$DL_DIR/bun-XXXXXX")"
  fetch "https://github.com/oven-sh/bun/releases/download/$tag/$zip" "$tmp/$zip"
  unzip -qo "$tmp/$zip" -d "$tmp"
  mkdir -p "$(dirname "$dest")"; install -m 755 "$tmp/bun-linux-$BUN_ARCH/bun" "$dest"; rm -rf "$tmp"
  echo "  bun: installed $("$dest" --version) at $dest"
}

install_deno() {
  dest="$HOME/.deno/bin/deno"
  if [ -x "$dest" ]; then echo "  deno: present ($("$dest" --version | head -1) at $dest)"; return 0; fi
  command -v unzip >/dev/null 2>&1 || { echo "  deno: unzip not found" >&2; return 1; }
  ver="$(curl -fsSL --retry 3 https://dl.deno.land/release-latest.txt | tr -d '[:space:]')"
  zip="deno-$DENO_ARCH-unknown-linux-gnu.zip"
  echo "  deno: installing $ver $zip"
  mkdir -p "$DL_DIR"; tmp="$(mktemp -d "$DL_DIR/deno-XXXXXX")"
  fetch "https://dl.deno.land/release/$ver/$zip" "$tmp/$zip"
  unzip -qo "$tmp/$zip" -d "$tmp"
  mkdir -p "$(dirname "$dest")"; install -m 755 "$tmp/deno" "$dest"; rm -rf "$tmp"
  echo "  deno: installed $("$dest" --version | head -1) at $dest"
}

echo "== JavaScript runtimes (Node.js 20 / 22 LTS, Bun, Deno) =="
if [ -z "$NODE_ARCH" ]; then
  echo "  unsupported architecture $(uname -m); install Node.js / Bun / Deno manually" >&2
else
  mkdir -p "$NODE_RUNTIMES_DIR"
  install_node_lts 20 || true
  install_node_lts 22 || true
  install_bun || true
  install_deno || true
fi

# --- Rust toolchains (persistent, user-space rustup; system /usr/bin/rustc untouched) -------------
RUSTUP_BIN="$HOME/.cargo/bin/rustup"
MUSL_TARGET=x86_64-unknown-linux-musl

echo "== Rust toolchains (rustup stable + $MUSL_TARGET) =="
if [ -x "$RUSTUP_BIN" ]; then
  echo "  rustup: present ($("$RUSTUP_BIN" --version 2>/dev/null | head -1) at $RUSTUP_BIN)"
elif command -v curl >/dev/null 2>&1; then
  echo "  rustup: installing stable into $HOME/.rustup + $HOME/.cargo (no PATH changes)"
  curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh -s -- -y --no-modify-path --default-toolchain stable >/dev/null     || echo "  rustup: install failed" >&2
else
  echo "  rustup: curl not found; install rustup manually (https://rustup.rs)" >&2
fi
if [ -x "$RUSTUP_BIN" ]; then
  if "$RUSTUP_BIN" toolchain list 2>/dev/null | grep -q '^stable'; then
    echo "  stable: present ($("$HOME/.cargo/bin/rustc" --version))"
  else
    "$RUSTUP_BIN" toolchain install stable --profile default && echo "  stable: installed"
  fi
  if "$RUSTUP_BIN" target list --installed --toolchain stable 2>/dev/null | grep -qx "$MUSL_TARGET"; then
    echo "  $MUSL_TARGET: present"
  else
    "$RUSTUP_BIN" target add --toolchain stable "$MUSL_TARGET" && echo "  $MUSL_TARGET: installed"
  fi
fi
if [ -x /usr/bin/rustc ]; then echo "  system: $(/usr/bin/rustc --version) at /usr/bin/rustc (base image)"; fi

# --- Go toolchains (persistent, user-space; base-image /usr/local/go = Go 1.27 used by go-1.27*) ----------
# Pinned patch releases with the SHA-256 of the linux/amd64 tarball from https://go.dev/dl/.
GO_TOOLCHAINS="1.22.12:4fa4f869b0f7fc6bb1eb2660e74657fbf04cdd290b5aef905585c86051b34d43
1.23.12:d3847fef834e9db11bf64e3fb34db9c04db14e068eeb064f49af747010454f90
1.24.13:1fc94b57134d51669c72173ad5d49fd62afb0f1db9bf3f798fd98ee423f8d730
1.25.14:a21ae5633a269bcd7e90cf767e48225633795e99d831742cbf3397064fee7712
1.26.12:625e6b3f7170876645a980a9c5813c1bba8b3182ba2d06f002b8dcbb599b9f1f"
case "$(uname -m)" in
  x86_64|amd64) GO_ARCH=amd64 ;;
  aarch64|arm64) GO_ARCH=arm64 ;;
  *) GO_ARCH="" ;;
esac

install_go() {  # install_go <x.y.z> <sha256>: go<x.y.z> -> $NODE_RUNTIMES_DIR/go-<x.y>
  ver="$1"; sum="$2"; minor="${ver%.*}"; dest="$NODE_RUNTIMES_DIR/go-$minor"
  if [ -x "$dest/bin/go" ]; then
    echo "  go-$minor: present ($("$dest/bin/go" version | awk '{print $3}') at $dest/bin/go)"
    return 0
  fi
  file="go$ver.linux-$GO_ARCH.tar.gz"
  echo "  go-$minor: installing $file"
  mkdir -p "$DL_DIR" "$NODE_RUNTIMES_DIR"
  fetch "https://go.dev/dl/$file" "$DL_DIR/$file" || { echo "  go-$minor: cannot fetch https://go.dev/dl/$file" >&2; return 1; }
  if [ "$GO_ARCH" = amd64 ]; then
    echo "$sum  $DL_DIR/$file" | sha256sum -c --quiet - || { echo "  go-$minor: SHA-256 mismatch" >&2; rm -f "$DL_DIR/$file"; return 1; }
  else
    echo "  go-$minor: warning: pinned SHA-256 is for linux/amd64; $GO_ARCH tarball not verified" >&2
  fi
  tmp="$(mktemp -d "$NODE_RUNTIMES_DIR/.dl-XXXXXX")"
  tar -xzf "$DL_DIR/$file" -C "$tmp"
  rm -rf "$dest"; mv "$tmp/go" "$dest"; rm -rf "$tmp" "$DL_DIR/$file"
  echo "  go-$minor: installed $("$dest/bin/go" version | awk '{print $3}') at $dest/bin/go"
}

echo "== Go toolchains (1.22 .. 1.26; 1.27 = base image) =="
if [ -z "$GO_ARCH" ]; then
  echo "  unsupported architecture $(uname -m); install Go toolchains manually" >&2
else
  echo "$GO_TOOLCHAINS" | while IFS=: read -r ver sum; do
    [ -n "$ver" ] && { install_go "$ver" "$sum" || true; }
  done
fi
if [ -x /usr/local/go/bin/go ]; then echo "  go-1.27: $(/usr/local/go/bin/go version | awk '{print $3}') at /usr/local/go/bin/go (base image)"; fi

# --- .NET / NativeAOT link libraries (persistent, user-space; no sudo) --------------------------------
# NativeAOT (langs/csharp csharp-netN-aot) links with clang/gcc and needs the zlib link library (-lz), which on
# Debian/Ubuntu ships in zlib1g-dev (the runtime package only has libz.so.1). .NET 8's NativeAOT linker passes
# -lz explicitly; without libz.so / libz.a the link fails with "cannot find -lz".
AOT_LIBS="${QSP_NATIVEAOT_LIBS:-$NODE_RUNTIMES_DIR/nativeaot-libs}"
case "$(uname -m)" in
  x86_64|amd64) AOT_LIBDIR=x86_64-linux-gnu ;;
  aarch64|arm64) AOT_LIBDIR=aarch64-linux-gnu ;;
  *) AOT_LIBDIR=lib ;;
esac

lz_links() {  # lz_links [libdir]: can the C compiler link -lz (optionally with libdir on LIBRARY_PATH)?
  cc=gcc; command -v clang >/dev/null 2>&1 && cc=clang
  command -v "$cc" >/dev/null 2>&1 || return 1
  probe="$(mktemp -d "${TMPDIR:-/workspace/Temp}/qsp-lz.XXXXXX")"
  printf 'int main(void){return 0;}\n' > "$probe/p.c"
  if [ -n "${1:-}" ]; then
    LIBRARY_PATH="$1" "$cc" "$probe/p.c" -lz -o "$probe/p" >/dev/null 2>&1; rc=$?
  else
    "$cc" "$probe/p.c" -lz -o "$probe/p" >/dev/null 2>&1; rc=$?
  fi
  rm -rf "$probe"
  return $rc
}

echo "== .NET SDKs / NativeAOT prerequisites =="
if command -v dotnet >/dev/null 2>&1 || [ -x "$HOME/.dotnet/dotnet" ]; then
  DN="$(command -v dotnet 2>/dev/null || echo "$HOME/.dotnet/dotnet")"
  echo "  dotnet: $DN (SDKs: $("$DN" --list-sdks 2>/dev/null | awk '{print $1}' | tr '\n' ' '))"
else
  echo "  dotnet: missing (install the .NET SDK 8..11 into ~/.dotnet)"
fi
for t in clang gcc; do command -v "$t" >/dev/null 2>&1 && echo "  $t: present" || echo "  $t: missing"; done
if lz_links; then
  echo "  zlib link library: present (system)"
elif lz_links "$AOT_LIBS/usr/lib/$AOT_LIBDIR"; then
  echo "  zlib link library: present ($AOT_LIBS/usr/lib/$AOT_LIBDIR)"
elif command -v apt-get >/dev/null 2>&1 && command -v dpkg >/dev/null 2>&1; then
  echo "  zlib link library: missing; extracting zlib1g-dev into $AOT_LIBS (apt-get download, no sudo)"
  mkdir -p "$DL_DIR" "$AOT_LIBS"
  if ( cd "$DL_DIR" && apt-get download zlib1g-dev >/dev/null 2>&1 ); then
    for deb in "$DL_DIR"/zlib1g-dev_*.deb; do [ -f "$deb" ] && dpkg -x "$deb" "$AOT_LIBS" && rm -f "$deb"; done
  fi
  if lz_links "$AOT_LIBS/usr/lib/$AOT_LIBDIR"; then
    echo "  zlib link library: installed ($AOT_LIBS/usr/lib/$AOT_LIBDIR)"
  else
    echo "  zlib link library: could not install; run: sudo apt-get install zlib1g-dev (NativeAOT variants are skipped until then)" >&2
  fi
else
  echo "  zlib link library: missing; install zlib1g-dev (NativeAOT variants are skipped until then)" >&2
fi

if [ "$MODE" = system ]; then
  echo "== apt compilers ($APT_COMPILERS) =="
  missing=""
  command -v clang >/dev/null 2>&1 || missing="$missing clang"
  command -v musl-gcc >/dev/null 2>&1 || missing="$missing musl-tools"
  lz_links || missing="$missing zlib1g-dev"
  if [ -z "$missing" ]; then
    echo "  clang, musl-gcc and the zlib link library present"
  elif command -v apt-get >/dev/null 2>&1; then
    SUDO=""; [ "$(id -u)" -eq 0 ] || SUDO="sudo"
    $SUDO apt-get update && $SUDO apt-get install -y $missing
  else
    echo "  apt-get not available; install manually:$missing" >&2
  fi
else
  echo "== apt-only compilers (optional; wiped by a reimage, reinstall with --system) =="
  for t in clang musl-gcc; do
    command -v "$t" >/dev/null 2>&1 && echo "  $t: present" || echo "  $t: missing (./scripts/setup-runtimes.sh --system or: sudo apt-get install clang musl-tools)"
  done
  if lz_links; then echo "  zlib link library: present"
  elif lz_links "$AOT_LIBS/usr/lib/$AOT_LIBDIR"; then echo "  zlib link library: present ($AOT_LIBS, user-space)"
  else echo "  zlib link library: missing (./scripts/setup-runtimes.sh or --system: sudo apt-get install zlib1g-dev)"
  fi
fi

echo
report
