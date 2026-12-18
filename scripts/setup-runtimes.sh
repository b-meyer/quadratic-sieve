#!/usr/bin/env sh
# Idempotent runtime bootstrap for the QSP runtime matrix (core/langs.json).
#
#   ./scripts/setup-runtimes.sh --check    # report every registered target: available?, where its runtime lives
#                                         # (persistent = under $HOME, survives a box reimage; ephemeral = on /)
#   ./scripts/setup-runtimes.sh           # user-space setup (no sudo): uv Pythons + the python-numpy venv
#   ./scripts/setup-runtimes.sh --system  # also install apt-only compilers (clang, musl-tools) via sudo apt-get
#
# Persistent user-space locations used here:
#   ~/.local/share/uv/python/          CPython 3.12 / 3.14, PyPy 3.11 (uv python install)
#   ~/.local/share/qsp-venvs/numpy     python-numpy venv (uv venv + numpy), shared by every worktree
#   ~/.dotnet                          .NET SDK + runtimes 8..11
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
UV_PYTHONS="cpython-3.12 cpython-3.13 cpython-3.14 pypy-3.11"   # cpython-3.13 backs the python-numpy venv
APT_COMPILERS="clang musl-tools"

report() {
  python3 - <<'PY'
import os, shutil, sys
from pathlib import Path
sys.path.insert(0, "core")
import registry
langs = registry.load_languages()
print(f"{'target':14} {'avail':5} {'storage':10} {'runtime location / reason'}")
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
    print(f"{name:14} {'yes' if ok else 'no':5} {store:10} {loc if ok else why}{built}")
print(f"summary: {counts['persistent']} persistent (/home/box or /workspace), {counts['ephemeral']} ephemeral (root fs, restored by the base image or a rebuild), {counts['missing']} missing")
PY
  echo
  echo "tools:"
  for t in uv gcc clang musl-gcc cargo rustc go node dotnet python3.13; do
    p="$(command -v "$t" 2>/dev/null || true)"
    if [ -n "$p" ]; then
      case "$(readlink -f "$p")" in "$HOME"/*) s=persistent ;; *) s=ephemeral ;; esac
      printf '  %-11s %-10s %s\n' "$t" "$s" "$p"
    else
      printf '  %-11s %-10s %s\n' "$t" "missing" "-"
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

if [ "$MODE" = system ]; then
  echo "== apt compilers ($APT_COMPILERS) =="
  missing=""
  command -v clang >/dev/null 2>&1 || missing="$missing clang"
  command -v musl-gcc >/dev/null 2>&1 || missing="$missing musl-tools"
  if [ -z "$missing" ]; then
    echo "  clang and musl-gcc present"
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
fi

echo
report
