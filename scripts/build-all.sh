#!/usr/bin/env sh
# Build every compiled target registered in core/langs.json (families c, rust, go, csharp), skipping any whose
# compiler is not installed, then print a summary table.
#   ./scripts/build-all.sh
set -u
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

# One family per line: family|compiler probe|build command (run in the family's cwd)
FAMILIES="c|gcc|./build.sh all
rust|cargo|./build.sh all
go|go|./build.sh all
csharp|dotnet|./build.sh all"

TABLE="$(mktemp "${TMPDIR:-/workspace/Temp}/qsp-build-all.XXXXXX" 2>/dev/null || echo "$ROOT/.build-all-rows")"
trap 'rm -f "$TABLE"' EXIT
FAILED=0

fam_info() {  # $1 family, $2 "cwd" | "targets"
  python3 - "$1" "$2" <<'PY'
import sys
sys.path.insert(0, "core")
import registry
fam, what = sys.argv[1], sys.argv[2]
items = [(n, s) for n, s in registry.load_languages().items() if s.get("family") == fam]
if what == "cwd":
    print(items[0][1].get("cwd", "") if items else "")
else:
    print(" ".join(n for n, _ in items))
PY
}

fam_status() {  # availability of every target in the family
  python3 - "$1" <<'PY'
import sys
from pathlib import Path
sys.path.insert(0, "core")
import registry
fam = sys.argv[1]
out = []
for n, s in registry.load_languages().items():
    if s.get("family") == fam:
        ok, why = registry.is_target_available(s, Path(".").resolve())
        out.append(n + ("" if ok else " [" + why + "]"))
print(", ".join(out))
PY
}

while IFS= read -r spec; do
  [ -n "$spec" ] || continue
  fam="${spec%%|*}"; rest="${spec#*|}"; probe="${rest%%|*}"; build="${rest#*|}"
  cwd="$(fam_info "$fam" cwd)"
  targets="$(fam_info "$fam" targets)"
  if [ -z "$cwd" ]; then
    echo "$fam|skipped|no targets registered" >> "$TABLE"; continue
  fi
  if ! command -v "$probe" >/dev/null 2>&1; then
    echo "$fam|skipped|$probe not installed ($targets)" >> "$TABLE"; continue
  fi
  printf '== %s: (cd %s && %s)\n' "$fam" "$cwd" "$build"
  if (cd "$cwd" && $build); then status="built"; else status="FAILED"; FAILED=1; fi
  detail="$(fam_status "$fam")"
  case "$detail" in *"["*) [ "$status" = built ] && { status="incomplete"; FAILED=1; } ;; esac
  echo "$fam|$status|$detail" >> "$TABLE"
done <<EOF_FAMS
$FAMILIES
EOF_FAMS

echo
printf '%-8s %-11s %s\n' "family" "status" "targets"
printf '%-8s %-11s %s\n' "------" "------" "-------"
while IFS='|' read -r a b c; do
  [ -n "$a" ] && printf '%-8s %-11s %s\n' "$a" "$b" "$c"
done < "$TABLE"
exit $FAILED
