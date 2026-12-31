#!/usr/bin/env python3
"""Shared loader for the language / runtime registry (core/langs.json).

Used by core/verify.py and core/sweep.py (and scripts/setup-runtimes.sh) so every reader sees the same,
fully resolved targets:

  * family defaults  - optional top-level "families": {"<family>": {...}} merged into each target of that
                       family; target keys win, and "env" dicts are merged (target env wins per variable).
  * path expansion   - "~", "$HOME" / "${HOME}" in "cmd" entries are expanded, so paths stay portable.
  * uv interpreters  - "uv:<request>" (e.g. "uv:cpython-3.12", "uv:pypy-3.11") resolves to the interpreter
                       uv installed under ~/.local/share/uv/python (minor-version symlink when uv made one,
                       otherwise the newest matching patch directory - PyPy has no minor symlink), falling
                       back to `uv python find`. Resolved once per process.
  * fallbacks        - optional "cmd_fallback": [[...], ...] lists tried in order when cmd[0] is missing
                       (python-numpy: reimage-proof venv first, then the system interpreter).

Helpers: load_registry(), load_languages(), headline_targets(), is_target_available(), families(), best_per_family().
Zero dependencies (Python 3.8+).
"""

from __future__ import annotations

import glob
import json
import math
import os
import re
import shutil
import subprocess
from functools import lru_cache
from pathlib import Path

CORE = Path(__file__).resolve().parent
ROOT = CORE.parent
REGISTRY_PATH = CORE / "langs.json"
PERSISTENT_ROOTS = (os.path.expanduser("~"), "/workspace")
UV_PREFIX = "uv:"


def expand_path(value: str) -> str:
    """Expand a leading ~ and $HOME / ${HOME} (other variables are left alone)."""
    home = os.path.expanduser("~")
    value = value.replace("${HOME}", home).replace("$HOME", home)
    if value == "~" or value.startswith("~/"):
        value = home + value[1:]
    return value


def _uv_python_dir() -> Path:
    env = os.environ.get("UV_PYTHON_INSTALL_DIR")
    if env:
        return Path(expand_path(env))
    data = os.environ.get("XDG_DATA_HOME")
    base = Path(expand_path(data)) if data else Path(os.path.expanduser("~")) / ".local" / "share"
    return base / "uv" / "python"


def _version_key(name: str):
    return [int(x) if x.isdigit() else -1 for x in re.split(r"[.+-]", name)]


@lru_cache(maxsize=None)
def resolve_uv(request: str) -> str | None:
    """Resolve "cpython-3.12" / "pypy-3.11" / free-threaded "cpython-3.13t" to an interpreter path installed by uv
    (None if not found)."""
    root = _uv_python_dir()
    candidates: list[Path] = []
    # Free-threaded builds: uv's request "cpython-3.13t" installs "cpython-3.13+freethreaded-<platform>".
    ft = re.fullmatch(r"(cpython-\d+\.\d+)t", request)
    pattern = f"{ft.group(1)}+freethreaded" if ft else request
    exact = sorted(root.glob(f"{pattern}-*"), key=lambda p: _version_key(p.name), reverse=True)
    for d in exact:  # minor-version symlink first (uv keeps it pointing at the newest patch)
        if d.is_symlink():
            candidates.append(d)
    candidates += [d for d in exact if not d.is_symlink()]
    if not exact:  # patch-pinned or wildcard-free request not found: try "<impl>-<minor>.<patch>-*"
        candidates += sorted(root.glob(f"{pattern}.*"), key=lambda p: _version_key(p.name), reverse=True)
    impl = request.split("-", 1)[0]
    exe_names = ["pypy3", "pypy"] if impl == "pypy" else ["python3", "python"]
    minor = request.split("-", 1)[1] if "-" in request else ""
    if minor:
        exe_names = ([f"pypy{minor}"] if impl == "pypy" else [f"python{minor}"]) + exe_names
    for d in candidates:
        for name in exe_names:
            exe = d / "bin" / name
            if exe.exists():
                return str(exe)
        for exe in sorted((d / "bin").glob("python*")) + sorted((d / "bin").glob("pypy*")):
            if exe.is_file() and os.access(exe, os.X_OK) and not exe.name.endswith("-config"):
                return str(exe)
    uv = shutil.which("uv")
    if uv:
        try:
            p = subprocess.run([uv, "python", "find", "--no-project", request], capture_output=True, text=True, timeout=20)
            found = p.stdout.strip()
            if p.returncode == 0 and found and Path(found).exists():
                return found
        except Exception:
            pass
    return None


def _resolve_cmd(cmd):
    if not cmd:
        return cmd
    out = []
    for i, part in enumerate(cmd):
        if i == 0 and part.startswith(UV_PREFIX):
            out.append(resolve_uv(part[len(UV_PREFIX):]) or part)  # unresolved: keep token so availability reports it
        else:
            out.append(expand_path(part) if ("~" in part or "$HOME" in part) else part)
    return out


def _merge(family: dict, target: dict) -> dict:
    merged = {k: (dict(v) if isinstance(v, dict) else v) for k, v in family.items()}
    for k, v in target.items():
        if k == "env" and isinstance(v, dict) and isinstance(merged.get("env"), dict):
            merged["env"] = {**merged["env"], **v}
        else:
            merged[k] = v
    return merged


def load_registry(path: Path | str | None = None) -> dict:
    """Full registry document with family defaults merged and cmd paths resolved."""
    doc = json.loads(Path(path or REGISTRY_PATH).read_text())
    families = doc.get("families") or {}
    languages = {}
    for name, spec in doc.get("languages", {}).items():
        fam = spec.get("family")
        merged = _merge(families.get(fam, {}), spec) if fam in families else dict(spec)
        if merged.get("cmd"):
            fallbacks = merged.pop("cmd_fallback", None) or []
            options = [_resolve_cmd(merged["cmd"])] + [_resolve_cmd(f) for f in fallbacks]
            chosen = next((c for c in options if _exe_exists(c[0], ROOT / merged.get("cwd", "."))), options[0])
            merged["cmd"] = chosen
            if fallbacks:
                merged["cmd_options"] = options
        languages[name] = merged
    doc["languages"] = languages
    return doc


def load_languages(path: Path | str | None = None, discover: bool = True, root: Path | None = None) -> dict:
    """{name: target} with family defaults merged, paths resolved, plus auto-discovered langs/*/qsp-cli."""
    root = root or ROOT
    langs = {name: dict(spec) for name, spec in load_registry(path)["languages"].items()}
    if discover:
        for cli in sorted((root / "langs").glob("*/qsp-cli")):
            name = cli.parent.name
            if os.access(cli, os.X_OK):
                langs.setdefault(name, {"cwd": f"langs/{name}", "cmd": [str(cli)]})
    return langs


def headline_targets(registry) -> list[str]:
    """Target names flagged "headline": true, in registry order. Accepts the full doc or a languages dict."""
    langs = registry.get("languages", registry) if isinstance(registry, dict) else {}
    return [n for n, s in langs.items() if isinstance(s, dict) and s.get("cmd") and s.get("headline") is True]


def _exe_exists(exe: str, cwd: Path) -> bool:
    if not exe or exe.startswith(UV_PREFIX):
        return False
    if os.sep in exe or exe.startswith("."):
        p = Path(exe) if os.path.isabs(exe) else cwd / exe
        return p.is_file() and os.access(p, os.X_OK)
    return shutil.which(exe) is not None


ENTRY_SUFFIXES = (".dll", ".mjs", ".js", ".cjs", ".ts", ".py", ".jar")
# Launcher subcommands that precede the script (e.g. "deno run --quiet qsp.mjs").
LAUNCHER_SUBCOMMANDS = {"run"}


def _entrypoint_arg(cmd) -> str | None:
    """The script / assembly a launcher runs, if cmd names one: the first argument after cmd[0], skipping
    launcher subcommands ("run") and flags ("--quiet"). None when that argument is not a file-like entrypoint
    (e.g. "python -m qsp", or a compiled binary invoked directly)."""
    for arg in cmd[1:]:
        if arg in LAUNCHER_SUBCOMMANDS:
            continue
        if arg.startswith("-"):
            continue
        if arg.endswith(ENTRY_SUFFIXES) or os.sep in arg:
            return arg
        return None
    return None


def is_target_available(target: dict, repo_root: Path | str | None = None) -> tuple[bool, str]:
    """(available, reason). Checks cmd[0] (PATH or filesystem, relative to the target cwd) and, for launchers
    such as dotnet / node / bun / 'deno run' running a script or assembly, that entrypoint file."""
    root = Path(repo_root or ROOT)
    cmd = target.get("cmd")
    if not cmd:
        return False, "no CLI registered (cmd is null)"
    cwd = root / target.get("cwd", ".")
    exe = cmd[0]
    if exe.startswith(UV_PREFIX):
        return False, f"{exe} not installed (run: uv python install {exe[len(UV_PREFIX):]})"
    if not _exe_exists(exe, cwd):
        hint = f"; build with: {target['build']}" if target.get("build") and (os.sep in exe) else ""
        if not hint and target.get("install"):
            hint = f"; install with: {target['install']}"
        return False, f"executable not found: {exe}{hint}"
    entry_arg = _entrypoint_arg(cmd)
    if entry_arg is not None:
        entry = Path(entry_arg) if os.path.isabs(entry_arg) else cwd / entry_arg
        if not entry.is_file():
            hint = f"; build with: {target['build']}" if target.get("build") else ""
            return False, f"entrypoint not found: {target.get('cwd', '.')}/{entry_arg}{hint}"
    launcher = Path(exe).name
    if launcher.startswith("dotnet") and str(target.get("runtime") or "").startswith("net"):
        major = str(target["runtime"])[3:].split(".")[0]
        if major not in _dotnet_majors(exe):
            return False, f".NET {major} runtime not installed"
    if launcher.startswith(("python", "pypy")) and len(cmd) > 2 and cmd[1] == "-m":
        mod = cwd / cmd[2]
        if not (mod.is_dir() or mod.with_suffix(".py").is_file()):
            return False, f"module not found: {target.get('cwd', '.')}/{cmd[2]}"
        if target.get("requires_module"):
            ok, why = _python_has_module(exe, target["requires_module"])
            if not ok:
                inst = f"; install with: {target['install']}" if target.get("install") else ""
                return False, why + inst
    if not cwd.is_dir():
        return False, f"cwd not found: {target.get('cwd')}"
    return True, "ok"


@lru_cache(maxsize=None)
def _dotnet_majors(dotnet: str) -> frozenset:
    try:
        p = subprocess.run([dotnet, "--list-runtimes"], capture_output=True, text=True, timeout=20)
        return frozenset(ln.split()[1].split(".")[0] for ln in p.stdout.splitlines() if ln.startswith("Microsoft.NETCore.App "))
    except Exception:
        return frozenset()


@lru_cache(maxsize=None)
def _python_has_module(python: str, module: str) -> tuple[bool, str]:
    try:
        p = subprocess.run([python, "-c", f"import {module}"], capture_output=True, text=True, timeout=30)
        if p.returncode == 0:
            return True, "ok"
    except Exception:
        pass
    return False, f"{module} not importable by {python}"


def persistence(path: str | None) -> str:
    """'persistent' if an executable lives on the persistent disk (/home/box, /workspace; survives a box reimage),
    else 'ephemeral' (root filesystem: /, /usr, /usr/local, /opt). A venv interpreter symlinked to a root-fs
    Python counts as ephemeral, because the venv breaks if that Python is replaced."""
    if not path:
        return "missing"
    real = os.path.realpath(path)
    for base in PERSISTENT_ROOTS:
        b = os.path.realpath(base)
        if real == b or real.startswith(b + os.sep):
            return "persistent"
    home = os.path.realpath(os.path.expanduser("~"))
    return "ephemeral"


# --- best target per language family (Max test selection from Full sweep) --------------------------
FULL_SWEEP_PATH = ROOT / "metrics" / "sweep.json"
BEST_MIN_DIGITS = 12


def _langs_of(registry) -> dict:
    return registry.get("languages", registry) if isinstance(registry, dict) else {}


def family_of(name: str, spec: dict) -> str:
    """Language family of a target: its "family", else the key prefix before the first '-'."""
    return spec.get("family") or name.split("-", 1)[0]


def families(registry) -> dict[str, list[str]]:
    """{family: [targets with a CLI]} in registry order (families ordered by first appearance)."""
    out: dict[str, list[str]] = {}
    for name, spec in _langs_of(registry).items():
        if isinstance(spec, dict) and spec.get("cmd"):
            out.setdefault(family_of(name, spec), []).append(name)
    return out


def _geomean(values: list) -> float:
    vals = [v for v in values if v is not None and v > 0 and math.isfinite(v)]
    return math.exp(sum(math.log(v) for v in vals) / len(vals)) if vals else math.nan


def sweep_scores(sweep_doc: dict | None, members_by_family: dict[str, list[str]], metric: str = "inner") -> dict[str, float]:
    """Score every target that has Full sweep timings, matching the dashboard's Best view: per family, the geometric
    mean time per vector over the >= BEST_MIN_DIGITS vectors that every scored member of the family solved (if no
    vector was solved by all of them, each member's own >= 12d vectors).
    metric: "inner" (elapsed_ms, the dashboard default) or "wall" (wall_ms)."""
    key = "wall_ms" if metric == "wall" else "elapsed_ms"
    langs = (sweep_doc or {}).get("languages") or {}
    samples: dict[str, list[tuple[str, float]]] = {}
    for members in members_by_family.values():
        for n in members:
            vs = (langs.get(n) or {}).get("vectors") or []
            got = [(str(v.get("id")), v.get(key)) for v in vs
                   if v.get("status") == "ok" and v.get(key) is not None and (v.get("digits") or 0) >= BEST_MIN_DIGITS]
            if got:
                samples[n] = got
    scores: dict[str, float] = {}
    for members in members_by_family.values():
        scored = [n for n in members if n in samples]
        if not scored:
            continue
        common = set.intersection(*({i for i, _ in samples[n]} for n in scored))
        for n in scored:
            own = samples[n]
            used = [t for i, t in own if i in common] if common else own
            g = _geomean(used)
            if math.isfinite(g):
                scores[n] = g
    return scores


def best_per_family(registry, sweep_path=FULL_SWEEP_PATH, available=None) -> list[dict]:
    """One target per language family, in family (registry) order: the fastest on the recorded Full sweep.

    Returns [{"family", "target", "reason", "score_ms", "skipped": [names]}]:
      * target  - the family's member with the lowest Full sweep score (see sweep_scores); on a tie the earlier
                  registered target wins.
      * reason  - "sweep.json" (or the sweep file's basename) when picked by score; "headline fallback" when the
                  family has no qualifying Full sweep data (file missing / unreadable / family absent) and its
                  "headline": true target is used; "first target fallback" when it has no headline target either.
      * available - optional set of targets installed on this machine (pass it with --skip-missing): only those
                  compete, so an uninstalled winner is replaced by the fastest installed member (or the headline /
                  first installed member); target is None when no member of the family is installed.
      * skipped - members left out because they are not in 'available'.
    """
    langs = _langs_of(registry)
    fams = families(langs)
    doc = None
    src = Path(sweep_path).name if sweep_path else "sweep.json"
    if sweep_path:
        try:
            from sweep_schema import expand_sweep  # local: keeps registry import-light

            doc = expand_sweep(json.loads(Path(sweep_path).read_text()))
        except (OSError, ValueError):
            doc = None
    avail = None if available is None else set(available)
    pool = {f: [n for n in ms if avail is None or n in avail] for f, ms in fams.items()}
    scores = sweep_scores(doc, pool)
    out = []
    for f, members in fams.items():
        cand = pool[f]
        skipped = [n for n in members if n not in cand]
        pick: dict = {"family": f, "target": None, "reason": "no installed target", "score_ms": None, "skipped": skipped}
        if cand:
            scored = sorted((n for n in cand if n in scores), key=lambda n: scores[n])  # stable: ties keep registry order
            if scored:
                pick.update(target=scored[0], reason=src, score_ms=scores[scored[0]])
            else:
                heads = [n for n in cand if langs[n].get("headline") is True]
                pick.update(target=heads[0] if heads else cand[0],
                            reason="headline fallback" if heads else "first target fallback")
            if skipped and pick["reason"] == src:
                pick["reason"] += ", installed only"
        out.append(pick)
    return out


if __name__ == "__main__":  # python3 core/registry.py [--json] : availability table
    import sys
    langs = load_languages()
    rows = []
    for name, spec in langs.items():
        ok, why = is_target_available(spec, ROOT)
        exe = (spec.get("cmd") or [""])[0]
        loc = shutil.which(exe) if exe and os.sep not in exe else exe
        rows.append((name, "yes" if ok else "no", persistence(loc) if ok else "-", (spec.get("cmd") or [""])[0], why))
    if "--json" in sys.argv:
        print(json.dumps([dict(zip(("target", "available", "storage", "cmd0", "reason"), r)) for r in rows], indent=2))
    else:
        head = headline_targets(langs)
        print(f"{'target':14} {'avail':5} {'storage':10} reason")
        for r in rows:
            print(f"{r[0]:14} {r[1]:5} {r[2]:10} {r[4] if r[1] == 'no' else r[3]}")
        print("headline targets: " + ", ".join(head))
