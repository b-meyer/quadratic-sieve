#!/usr/bin/env python3
"""Cross-language QSP conformance + timing runner (zero dependencies, Python 3.8+).

Reads core/vectors/semiprimes.json and runs every registered language's CLI
(core/langs.json, or an executable langs/<lang>/qsp-cli) once per vector, as
specified in core/spec/cli.md:  <cmd> <N>  ->  one JSON line on stdout.

Examples:
  python3 core/verify.py                         # all languages with a CLI, fast tier
  python3 core/verify.py --lang python-3.14 --tier all
  python3 core/verify.py --tier standard --json timings.json
  python3 core/verify.py --tier all --record --note "Baseline: Python spec v1"
"""

from __future__ import annotations

import argparse
import datetime as _dt
import json
import os
import platform
import subprocess
import sys
import time
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import registry  # noqa: E402  (shared core/langs.json loader: family defaults, ~ / uv: resolution)

CORE = Path(__file__).resolve().parent
ROOT = CORE.parent
METRICS = ROOT / "metrics" / "runs.json"
METRICS_SCHEMA_VERSION = 1
PASS, FAIL, XFAIL, XPASS, TIMEOUT = "PASS", "FAIL", "XFAIL", "XPASS", "TIMEOUT"


def load_languages() -> dict:
    return registry.load_languages(root=ROOT)


def run_cli(lang: dict, n: str, timeout: float):
    env = dict(os.environ, **lang.get("env", {}))
    start = time.perf_counter()
    proc = subprocess.run(
        [*lang["cmd"], n], cwd=ROOT / lang["cwd"], env=env,
        capture_output=True, text=True, timeout=timeout,
    )
    wall_ms = (time.perf_counter() - start) * 1000
    return proc, wall_ms


def judge(vec: dict, proc: subprocess.CompletedProcess):
    """Return an error string, or None when the CLI output satisfies the vector."""
    try:
        out = json.loads(proc.stdout.strip().splitlines()[-1])
    except (ValueError, IndexError):
        return f"stdout is not a JSON line (exit {proc.returncode}): {proc.stdout.strip()[:80]!r} {proc.stderr.strip()[-120:]!r}"
    expect, status = vec["expect"], out.get("status")
    if expect == "invalid":
        if status != "invalid" or proc.returncode != 2:
            return f"expected invalid/exit 2, got status={status!r} exit={proc.returncode}"
        return None
    if proc.returncode != 0:
        return f"exit code {proc.returncode}, status={status!r}: {out.get('error', '')}"
    n = int(vec["n"])
    try:
        p, q, got_n = int(out["p"]), int(out["q"]), int(out["n"])
    except (KeyError, ValueError):
        return f"missing/invalid n,p,q in {out}"
    if got_n != n or p * q != n:
        return f"p*q != n ({p} * {q} != {n})"
    if expect == "prime":
        return None if {p, q} == {1, n} else f"expected prime ({{1,n}}), got {p} x {q}"
    if not (1 < p < n and 1 < q < n):
        return f"trivial factors {p} x {q}"
    if "p" in vec and {p, q} != {int(vec["p"]), int(vec["q"])}:
        return f"expected {vec['p']} x {vec['q']}, got {p} x {q}"
    return None


def _last_json_line(proc: subprocess.CompletedProcess):
    try:
        return json.loads(proc.stdout.strip().splitlines()[-1])
    except (ValueError, IndexError):
        return None


def _digits(n: str):
    s = n.strip().lstrip("-")
    return len(s) if s.isdigit() else None


def _git(*args: str):
    try:
        return subprocess.run(["git", *args], cwd=ROOT, capture_output=True,
                              text=True, timeout=10).stdout.strip() or None
    except Exception:
        return None


def _cpu_model():
    try:
        for line in Path("/proc/cpuinfo").read_text().splitlines():
            if line.lower().startswith("model name"):
                return line.split(":", 1)[1].strip()
    except Exception:
        pass
    return platform.processor() or None


def _machine_info() -> dict:
    return {"os": f"{platform.system()} {platform.release()}".strip(),
            "arch": platform.machine(), "cpu": _cpu_model()}


def _runtime_version(lang: dict):
    """Best-effort runtime version string for the language's CLI (never fatal)."""
    cmd = lang.get("cmd") or []
    if not cmd:
        return None
    runtime = str(lang.get("runtime") or "")
    if Path(cmd[0]).name.startswith("dotnet") and runtime.startswith("net"):
        # 'dotnet --version' reports the SDK; report the shared runtime this TFM actually rolls forward to.
        major = runtime[3:].split(".")[0]
        try:
            p = subprocess.run([cmd[0], "--list-runtimes"], capture_output=True, text=True, timeout=15,
                               env=dict(os.environ, **lang.get("env", {})))
            vers = [ln.split()[1] for ln in p.stdout.splitlines()
                    if ln.startswith("Microsoft.NETCore.App ") and ln.split()[1].split(".")[0] == major]
            if vers:
                best = max(vers, key=lambda v: [int(x) if x.isdigit() else -1 for x in v.split("-")[0].split(".")])
                return f".NET {best} ({runtime})"
        except Exception:
            pass
    if Path(cmd[0]).name.startswith(("python", "pypy")):
        # 'python --version' on PyPy reports the language level only ("Python 3.11.17 (...)"); ask the interpreter.
        probe = ("import platform, sys; i = sys.implementation; v = '.'.join(map(str, sys.version_info[:3])); "
                 "print(f'{platform.python_implementation()} {v}' + (f' (PyPy {i.version.major}.{i.version.minor}.{i.version.micro})' if i.name == 'pypy' else ''))")
        try:
            p = subprocess.run([cmd[0], "-c", probe], capture_output=True, text=True, timeout=15,
                               env=dict(os.environ, **lang.get("env", {})))
            if p.returncode == 0 and p.stdout.strip():
                return p.stdout.strip().splitlines()[0]
        except Exception:
            pass
    for flag in ("--version", "version"):
        try:
            p = subprocess.run([cmd[0], flag], cwd=ROOT / lang["cwd"],
                               env=dict(os.environ, **lang.get("env", {})),
                               capture_output=True, text=True, timeout=15)
            out = (p.stdout + p.stderr).strip().splitlines()
            if out:
                return out[0].strip()
        except Exception:
            continue
    return None


META_KEYS = ("family", "label", "runtime", "headline")


def lang_meta(name: str, lang: dict) -> dict:
    """family / label / runtime / headline for a registered target (core/langs.json); inferred when absent."""
    family = lang.get("family") or name.split("-", 1)[0]
    return {
        "family": family,
        "label": lang.get("label") or name,
        "runtime": lang.get("runtime"),
        "headline": bool(lang.get("headline", True)),
    }


def _spec_version():
    try:
        return registry.load_registry().get("spec_version")
    except Exception:
        return None


def _record_run(tier: str, note, machine, lang_summaries: dict) -> str:
    """Append a run snapshot to metrics/runs.json atomically. Returns the run id."""
    METRICS.parent.mkdir(parents=True, exist_ok=True)
    if METRICS.exists():
        doc = json.loads(METRICS.read_text())
        doc.setdefault("schema_version", METRICS_SCHEMA_VERSION)
        doc.setdefault("runs", [])
    else:
        doc = {"schema_version": METRICS_SCHEMA_VERSION, "runs": []}
    run_id = _dt.datetime.now().strftime("%Y%m%dT%H%M%S") + "-" + uuid.uuid4().hex[:6]
    doc["runs"].append({
        "id": run_id,
        "recorded_at": _dt.datetime.now(_dt.timezone.utc).isoformat(timespec="seconds"),
        "git_commit": _git("rev-parse", "HEAD"),
        "git_subject": _git("log", "-1", "--format=%s"),
        "spec_version": _spec_version(),
        "tier": tier,
        "note": note,
        "machine": machine,
        "languages": lang_summaries,
    })
    tmp = METRICS.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(doc, separators=(",", ":")) + "\n")
    os.replace(tmp, METRICS)  # atomic on POSIX
    return run_id


def list_targets(langs: dict) -> int:
    head = set(registry.headline_targets(langs))
    default_sv = _spec_version()
    print(f"{'target':14} {'family':8} {'spec':4} {'headline':8} {'avail':5} reason / command")
    for name, spec in langs.items():
        ok, why = registry.is_target_available(spec, ROOT)
        detail = why if not ok else " ".join(spec.get("cmd") or [])
        sv = f"v{spec.get('spec_version', default_sv)}"
        print(f"{name:14} {str(spec.get('family') or '-'):8} {sv:4} {'yes' if name in head else '':8} {'yes' if ok else 'no':5} {detail}")
    return 0


def check_available(names: list, langs: dict, explicit: bool, skip_missing: bool):
    """Drop or reject unavailable targets. Returns the kept names, or an exit code (int) on error.
    Explicit --lang on a missing target always fails; otherwise missing targets fail unless --skip-missing."""
    kept = []
    for n in names:
        ok, why = registry.is_target_available(langs[n], ROOT)
        if ok:
            kept.append(n)
        elif skip_missing and not explicit:
            print(f"SKIP {n}: {why}", file=sys.stderr)
        else:
            print(f"{n}: unavailable: {why}" + ("" if explicit or skip_missing else " (pass --skip-missing to skip unavailable targets)"),
                  file=sys.stderr)
            return 2
    return kept


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--lang", action="append", help="language to test (repeatable; default: all with a CLI)")
    ap.add_argument("--tier", choices=["fast", "standard", "all"], default="fast")
    ap.add_argument("--kind", action="append", help="only vectors of this kind (repeatable)")
    ap.add_argument("--timeout", type=float, default=120.0, help="seconds per vector (default 120)")
    ap.add_argument("--json", metavar="FILE", help="also write results/timings as JSON")
    ap.add_argument("--record", action="store_true", help="append a run snapshot to metrics/runs.json")
    ap.add_argument("--note", metavar="TEXT", help="note stored with a --record snapshot")
    ap.add_argument("--quiet", action="store_true", help="only print the summary")
    ap.add_argument("--spec", type=int, help="only run targets whose spec_version matches N (e.g. --spec 5 or --spec 4)")
    ap.add_argument("--list", action="store_true", help="list registered targets with availability (and why not) and exit")
    ap.add_argument("--skip-missing", action="store_true",
                    help="when no --lang is given, skip unavailable targets with a one-line reason instead of failing")
    args = ap.parse_args()

    vectors = json.loads((CORE / "vectors" / "semiprimes.json").read_text())["vectors"]
    vectors = [v for v in vectors if args.tier == "all" or v["tier"] == args.tier]
    if args.kind:
        vectors = [v for v in vectors if v["kind"] in args.kind]

    langs = load_languages()
    if args.list:
        return list_targets(langs)
    names = args.lang or [n for n, s in langs.items() if s.get("cmd")]
    if args.spec is not None:
        default_sv = _spec_version()
        names = [n for n in names if langs[n].get("spec_version", default_sv) == args.spec]
    unknown = [n for n in names if n not in langs]
    if unknown:
        print(f"unknown language(s): {', '.join(unknown)}; registered: {', '.join(langs)}", file=sys.stderr)
        return 2
    for n in names:
        if not langs[n].get("cmd"):
            print(f"{n}: no CLI registered (cmd is null) - skipped", file=sys.stderr)
    names = [n for n in names if langs[n].get("cmd")]
    rc = check_available(names, langs, explicit=bool(args.lang), skip_missing=args.skip_missing)
    if isinstance(rc, int):
        return rc
    names = rc
    if not names:
        print("no languages to test", file=sys.stderr)
        return 2

    results, failed = [], False
    lang_summaries: dict = {}
    for name in names:
        counts = {PASS: 0, FAIL: 0, XFAIL: 0, XPASS: 0, TIMEOUT: 0}
        total_wall = total_self = 0.0
        snapshot_vectors = []
        print(f"== {name}  ({len(vectors)} vectors, tier={args.tier}) ==")
        for vec in vectors:
            kf = vec.get("known_failures", {})
            known = kf.get(name, kf.get(lang_meta(name, langs[name])["family"]))  # per target, else per family
            self_ms = None
            factors = None
            stats = None
            try:
                proc, wall_ms = run_cli(langs[name], vec["n"], args.timeout)
                err = judge(vec, proc)
                out = _last_json_line(proc)
                if out is not None:
                    if not err and vec["expect"] != "invalid":
                        self_ms = out.get("elapsed_ms")
                    if "p" in out and "q" in out:
                        factors = [str(out["p"]), str(out["q"])]
                    if not err and isinstance(out.get("stats"), dict):
                        stats = out["stats"]  # per-stage ms + counters (core/spec/cli.md)
                outcome = (XPASS if known else PASS) if not err else (XFAIL if known else FAIL)
            except subprocess.TimeoutExpired:
                wall_ms, err, outcome = args.timeout * 1000, f"timeout after {args.timeout:g}s", (XFAIL if known else TIMEOUT)
            counts[outcome] += 1
            total_wall += wall_ms
            total_self += self_ms or 0
            results.append({"lang": name, "id": vec["id"], "n": vec["n"], "kind": vec["kind"], "tier": vec["tier"],
                            "outcome": outcome, "wall_ms": round(wall_ms, 1), "elapsed_ms": self_ms, "error": err})
            snapshot_vectors.append({
                "id": vec["id"], "n": vec["n"], "digits": _digits(vec["n"]),
                "kind": vec["kind"], "tier": vec["tier"], "status": outcome,
                "inner_ms": round(self_ms, 6) if self_ms is not None else None,
                "wall_ms": round(wall_ms, 1), "factors": factors, "error": err,
                "stage_ms": stats.get("stage_ms") if stats else None,
                "counters": stats.get("counters") if stats else None,
            })
            if not args.quiet:
                t = f"{wall_ms:9.0f} ms wall" + (f" {self_ms:10.1f} ms inner" if self_ms is not None else "")
                label = vec["n"] if len(vec["n"]) <= 24 else vec["n"][:21] + "..."
                print(f"  {outcome:7} {vec['kind']:15} {label or '(empty)':24} {t}" + (f"   {err}" if err else ""))
        print(f"  -> {name}: " + ", ".join(f"{v} {k}" for k, v in counts.items() if v)
              + f"   (wall {total_wall/1000:.2f}s, inner {total_self/1000:.2f}s)")
        failed |= bool(counts[FAIL] or counts[TIMEOUT])
        total = sum(counts.values())
        lang_summaries[name] = {
            **lang_meta(name, langs[name]),
            "version": _runtime_version(langs[name]),
            "pass": counts[PASS], "xpass": counts[XPASS], "xfail": counts[XFAIL],
            "fail": counts[FAIL], "timeout": counts[TIMEOUT], "total": total,
            "wall_ms": round(total_wall, 1), "inner_ms": round(total_self, 1),
            "vectors": snapshot_vectors,
        }

    if args.json:
        Path(args.json).write_text(json.dumps(results, separators=(",", ":")) + "\n")

    if args.record:
        run_id = _record_run(args.tier, args.note, _machine_info(), lang_summaries)
        print(f"recorded run {run_id} -> {METRICS.relative_to(ROOT)} ({len(names)} language(s), tier={args.tier})")

    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
