#!/usr/bin/env python3
"""Cross-language QSP conformance + timing runner (zero dependencies, Python 3.8+).

Reads core/vectors/semiprimes.json and runs every registered language's CLI
(core/langs.json, or an executable langs/<lang>/qsp-cli) once per vector, as
specified in core/spec/cli.md:  <cmd> <N>  ->  one JSON line on stdout.

Examples:
  python3 core/verify.py                         # all languages with a CLI, fast tier
  python3 core/verify.py --lang python --tier all
  python3 core/verify.py --tier standard --json timings.json
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path

CORE = Path(__file__).resolve().parent
ROOT = CORE.parent
PASS, FAIL, XFAIL, XPASS, TIMEOUT = "PASS", "FAIL", "XFAIL", "XPASS", "TIMEOUT"


def load_languages() -> dict:
    registry = json.loads((CORE / "langs.json").read_text())["languages"]
    langs = {name: dict(spec) for name, spec in registry.items()}
    for cli in sorted((ROOT / "langs").glob("*/qsp-cli")):  # auto-discovery
        name = cli.parent.name
        if os.access(cli, os.X_OK):
            langs.setdefault(name, {"cwd": f"langs/{name}", "cmd": [str(cli)]})
    return langs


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


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--lang", action="append", help="language to test (repeatable; default: all with a CLI)")
    ap.add_argument("--tier", choices=["fast", "standard", "all"], default="fast")
    ap.add_argument("--kind", action="append", help="only vectors of this kind (repeatable)")
    ap.add_argument("--timeout", type=float, default=120.0, help="seconds per vector (default 120)")
    ap.add_argument("--json", metavar="FILE", help="also write results/timings as JSON")
    ap.add_argument("--quiet", action="store_true", help="only print the summary")
    args = ap.parse_args()

    vectors = json.loads((CORE / "vectors" / "semiprimes.json").read_text())["vectors"]
    vectors = [v for v in vectors if args.tier == "all" or v["tier"] == args.tier]
    if args.kind:
        vectors = [v for v in vectors if v["kind"] in args.kind]

    langs = load_languages()
    names = args.lang or [n for n, s in langs.items() if s.get("cmd")]
    unknown = [n for n in names if n not in langs]
    if unknown:
        print(f"unknown language(s): {', '.join(unknown)}; registered: {', '.join(langs)}", file=sys.stderr)
        return 2
    for n in names:
        if not langs[n].get("cmd"):
            print(f"{n}: no CLI registered (cmd is null) - skipped", file=sys.stderr)
    names = [n for n in names if langs[n].get("cmd")]
    if not names:
        print("no languages to test", file=sys.stderr)
        return 2

    results, failed = [], False
    for name in names:
        counts = {PASS: 0, FAIL: 0, XFAIL: 0, XPASS: 0, TIMEOUT: 0}
        total_wall = total_self = 0.0
        print(f"== {name}  ({len(vectors)} vectors, tier={args.tier}) ==")
        for vec in vectors:
            known = vec.get("known_failures", {}).get(name)
            self_ms = None
            try:
                proc, wall_ms = run_cli(langs[name], vec["n"], args.timeout)
                err = judge(vec, proc)
                if not err and vec["expect"] != "invalid":
                    self_ms = json.loads(proc.stdout.strip().splitlines()[-1]).get("elapsed_ms")
                outcome = (XPASS if known else PASS) if not err else (XFAIL if known else FAIL)
            except subprocess.TimeoutExpired:
                wall_ms, err, outcome = args.timeout * 1000, f"timeout after {args.timeout:g}s", (XFAIL if known else TIMEOUT)
            counts[outcome] += 1
            total_wall += wall_ms
            total_self += self_ms or 0
            results.append({"lang": name, "id": vec["id"], "n": vec["n"], "kind": vec["kind"], "tier": vec["tier"],
                            "outcome": outcome, "wall_ms": round(wall_ms, 1), "elapsed_ms": self_ms, "error": err})
            if not args.quiet:
                t = f"{wall_ms:9.0f} ms wall" + (f" {self_ms:10.1f} ms inner" if self_ms is not None else "")
                label = vec["n"] if len(vec["n"]) <= 24 else vec["n"][:21] + "..."
                print(f"  {outcome:7} {vec['kind']:15} {label or '(empty)':24} {t}" + (f"   {err}" if err else ""))
        print(f"  -> {name}: " + ", ".join(f"{v} {k}" for k, v in counts.items() if v)
              + f"   (wall {total_wall/1000:.2f}s, inner {total_self/1000:.2f}s)")
        failed |= bool(counts[FAIL] or counts[TIMEOUT])

    if args.json:
        Path(args.json).write_text(json.dumps(results, indent=2) + "\n")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
