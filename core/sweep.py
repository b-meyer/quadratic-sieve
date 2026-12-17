#!/usr/bin/env python3
"""Warm N-digit sweep: every registered language factors the same balanced semiprimes, digit count by digit count.

For every digit count from --min-digits (3) to --max-digits (45) it generates balanced semiprimes
N = p*q (distinct odd primes, p < q <= 6p, N has exactly that many digits), tiered by size:

  3d-20d   10 per digit; bucket statistics TRIM the single fastest and single slowest vector (middle 8), so
           lucky/unlucky smoothness outliers do not distort the curve (all 10 raw results are kept)
  21d-30d   5 per digit, no trimming
  31d-45d   3 per digit, no trimming

Everything comes from one shared, deterministic seed, so all languages see byte-identical inputs and reruns
reproduce the ladder.
Each language's CLI is started ONCE in warm batch mode (core/spec/cli.md, `--batch`), warmed up with a
throw-away pass of other semiprimes (discarded), and then timed with no per-vector process or JIT start-up.

A vector that takes longer than --timeout seconds (15) is marked `timeout`: its process is killed and discarded,
a fresh one is started and re-warmed for the rest of that digit bucket, and every higher bucket is
`skipped`, so the run stays short and the language's "max digits solved" (highest bucket where all vectors
passed under the timeout) is read straight off the result.

Examples:
  python3 core/sweep.py                         # default seed, print a summary
  python3 core/sweep.py --record --note "..."   # also write metrics/sweep.json
  python3 core/sweep.py --seed random --lang python --max-digits 20
"""

from __future__ import annotations

import argparse
import datetime as _dt
import json
import os
import queue
import random
import secrets
import statistics
import subprocess
import sys
import threading
import time
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from verify import _cpu_model, _git, _machine_info, _runtime_version, _spec_version, load_languages  # noqa: E402

CORE = Path(__file__).resolve().parent
ROOT = CORE.parent
SWEEP_OUT = ROOT / "metrics" / "sweep.json"
VECTORS_OUT = CORE / "vectors" / "sweep.json"
SCHEMA_VERSION = 1
DEFAULT_SEED = 20261217
STAGES = ("guards", "factor_base", "sieve", "gf2", "extract")
COUNTERS = ("B", "fb_size", "relations", "deps_tried")
DEFAULT_TIERS = [
    {"from": 3, "to": 20, "per_digit": 10, "trim": 1},
    {"from": 21, "to": 30, "per_digit": 5, "trim": 0},
    {"from": 31, "to": 45, "per_digit": 3, "trim": 0},
]
BALANCE = 6  # q / p <= BALANCE
WARMUP_DIGITS = (6, 8, 10, 12, 14, 16, 18)
WARMUP_PER_DIGIT = 2


# --- vector generation ---------------------------------------------------------------------------
_MR_BASES = (2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37, 41)  # deterministic far beyond 10^16


def is_prime(n: int) -> bool:
    if n < 2:
        return False
    for p in _MR_BASES:
        if n % p == 0:
            return n == p
    d, s = n - 1, 0
    while d % 2 == 0:
        d //= 2
        s += 1
    for a in _MR_BASES:
        x = pow(a, d, n)
        if x in (1, n - 1):
            continue
        for _ in range(s - 1):
            x = x * x % n
            if x == n - 1:
                break
        else:
            return False
    return True


def next_prime(n: int, limit: int) -> int | None:
    n = max(n, 3) | 1
    while n <= limit:
        if is_prime(n):
            return n
        n += 2
    return None


def balanced_semiprime(rng: random.Random, digits: int, taken: set[int]) -> tuple[int, int, int]:
    """One N = p*q with exactly `digits` digits, distinct odd primes p < q <= BALANCE*p."""
    lo, hi = 10 ** (digits - 1), 10**digits - 1
    for _ in range(100000):
        x = int(10 ** rng.uniform((digits - 1) / 2 - 0.3, digits / 2 + 0.3))
        p = next_prime(x, hi // 3)
        if p is None:
            continue
        q_lo, q_hi = max(-(-lo // p), p + 2), min(hi // p, BALANCE * p)
        if q_lo > q_hi:
            continue
        q = next_prime(rng.randint(q_lo, q_hi), q_hi)
        if q is None or q == p or p * q in taken:
            continue
        taken.add(p * q)
        return p * q, p, q
    raise RuntimeError(f"could not generate a {digits}-digit balanced semiprime")


def make_tiers(min_d: int, max_d: int, low_until: int, low_n: int, mid_until: int, mid_n: int, high_n: int, trim: int) -> list[dict]:
    """Digit tiers: [{from, to, per_digit, trim}] (trim = vectors dropped from EACH end of a bucket's sorted times)."""
    tiers = []
    for lo, hi, n, tr in ((min_d, low_until, low_n, trim), (max(min_d, low_until + 1), mid_until, mid_n, 0), (max(min_d, mid_until + 1), max_d, high_n, 0)):
        hi = min(hi, max_d)
        if lo <= hi:
            tiers.append({"from": lo, "to": hi, "per_digit": n, "trim": tr})
    return tiers


def tier_of(tiers: list[dict], d: int) -> dict:
    return next((t for t in tiers if t["from"] <= d <= t["to"]), {"per_digit": 0, "trim": 0})


def generate(seed: int, tiers: list[dict]):
    """(measured vectors, warm-up vectors) - deterministic in (seed, digits, index)."""
    taken: set[int] = set()
    vectors, warmup = [], []
    for d in range(tiers[0]["from"], tiers[-1]["to"] + 1):
        rng = random.Random(f"qsp-sweep:{seed}:{d}")
        for i in range(tier_of(tiers, d)["per_digit"]):
            n, p, q = balanced_semiprime(rng, d, taken)
            vectors.append({"id": f"sweep-{d}d-{i + 1}", "digits": d, "n": str(n), "p": str(p), "q": str(q)})
    for d in WARMUP_DIGITS:
        rng = random.Random(f"qsp-warmup:{seed}:{d}")
        for i in range(WARMUP_PER_DIGIT):
            n, p, q = balanced_semiprime(rng, d, taken)
            warmup.append({"id": f"warmup-{d}d-{i + 1}", "digits": d, "n": str(n), "p": str(p), "q": str(q)})
    return vectors, warmup


# --- warm batch process ---------------------------------------------------------------------------
class BatchProcess:
    """One long-lived `<cmd> --batch` process: write one N, read one JSON line (with a deadline)."""

    def __init__(self, lang: dict):
        env = dict(os.environ, **lang.get("env", {}))
        self.proc = subprocess.Popen(
            [*lang["cmd"], "--batch"], cwd=ROOT / lang["cwd"], env=env, text=True, bufsize=1,
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
        )
        self.lines: queue.Queue = queue.Queue()
        threading.Thread(target=self._pump, daemon=True).start()

    def _pump(self) -> None:
        for line in self.proc.stdout:
            self.lines.put(line)
        self.lines.put(None)

    def ask(self, n: str, timeout: float):
        """(parsed JSON | None, round_trip_ms, failure) where failure is None, 'timeout' or 'crash'."""
        start = time.perf_counter()
        try:
            self.proc.stdin.write(n + "\n")
            self.proc.stdin.flush()
            line = self.lines.get(timeout=timeout)
        except queue.Empty:
            self.close()  # discard the child: it may still be computing and its late answer must never be read
            return None, timeout * 1000, "timeout"
        except (BrokenPipeError, OSError):
            return None, (time.perf_counter() - start) * 1000, "crash"
        wall_ms = (time.perf_counter() - start) * 1000
        if line is None:
            return None, wall_ms, "crash"
        try:
            return json.loads(line), wall_ms, None
        except ValueError:
            return None, wall_ms, "crash"

    def close(self) -> None:
        try:
            self.proc.kill()
        except Exception:
            pass
        try:
            self.proc.wait(timeout=5)
        except Exception:
            pass


def judge(vec: dict, out: dict) -> str | None:
    if out.get("status") != "factored":
        return f"status {out.get('status')!r}: {out.get('error', '')}"
    try:
        p, q, n = int(out["p"]), int(out["q"]), int(vec["n"])
    except (KeyError, ValueError):
        return "missing p/q"
    if p * q != n or not (1 < p < n and 1 < q < n):
        return f"wrong factors {p} x {q}"
    return None


def _start_warm(lang: dict, warmup: list[dict], args) -> BatchProcess:
    """Fresh batch process, JIT/interpreter warmed with throw-away semiprimes (results discarded)."""
    proc = BatchProcess(lang)
    for _ in range(args.warmup_passes):
        for vec in warmup:
            _out, _wall, failure = proc.ask(vec["n"], args.timeout)
            if failure:
                return proc  # dead process: the next timed vector reports a crash and restarts it
    return proc


def run_language(name: str, lang: dict, vectors: list[dict], warmup: list[dict], tiers: list[dict], args) -> dict:
    """Warm up, then time every vector in order.

    A vector over the timeout (or a crash) kills and discards the process, restarts + re-warms it for the rest of
    that digit bucket, and marks every higher bucket `skipped`.
    """
    print(f"== {name}: warm-up ({args.warmup_passes} x {len(warmup)} vectors) then {len(vectors)} timed vectors ==", flush=True)
    version = _runtime_version(lang)
    proc = _start_warm(lang, warmup, args)
    results: list[dict] = []
    cutoff_digits = None
    try:
        for vec in vectors:
            row = {"id": vec["id"], "digits": vec["digits"], "n": vec["n"]}
            if cutoff_digits is not None and vec["digits"] > cutoff_digits:
                row.update(status="skipped", reason=f"cutoff at {cutoff_digits}d")
                results.append(row)
                continue
            out, wall_ms, failure = proc.ask(vec["n"], args.timeout)
            if failure:
                cutoff_digits = vec["digits"]
                row.update(status="timeout" if failure == "timeout" else "crash", wall_ms=round(wall_ms, 1))
                print(f"  {vec['digits']:>2}d {vec['id']:<14} {failure.upper()} (> {args.timeout:g}s) - finishing this bucket, higher buckets skipped", flush=True)
                proc.close()
                proc = _start_warm(lang, warmup, args)
            else:
                err = judge(vec, out)
                stats = out.get("stats") or {}
                row.update(
                    status="ok" if err is None else "failed", error=err,
                    elapsed_ms=out.get("elapsed_ms"), wall_ms=round(wall_ms, 3),
                    stage_ms=stats.get("stage_ms"), counters=stats.get("counters"),
                )
                print(f"  {vec['digits']:>2}d {vec['id']:<14} {row['status']:6} inner {out.get('elapsed_ms')} ms", flush=True)
            results.append(row)
    finally:
        proc.close()
    return {"version": version, "vectors": results, "buckets": aggregate(results, tiers), **summarize(results)}


def _spread(values: list[float]) -> dict:
    return {"median": round(statistics.median(values), 4), "mean": round(statistics.fmean(values), 4), "min": round(min(values), 4), "max": round(max(values), 4)}


def aggregate(results: list[dict], tiers: list[dict]) -> list[dict]:
    """Per digit bucket: solved/total, status and median / mean / min / max of the (trimmed) solved vectors.

    Buckets in a trimming tier drop the `trim` fastest and `trim` slowest solved vectors (ranked by inner
    time) from every statistic; the raw per-vector results stay in `vectors`.
    """
    buckets = []
    for d in sorted({r["digits"] for r in results}):
        rows = [r for r in results if r["digits"] == d]
        ok = [r for r in rows if r["status"] == "ok"]
        b: dict = {"digits": d, "total": len(rows), "solved": len(ok)}
        if all(r["status"] == "skipped" for r in rows):
            b["status"] = "skipped"
        elif len(ok) == len(rows):
            b["status"] = "ok"
        elif any(r["status"] in ("timeout", "crash") for r in rows):
            b["status"] = "cutoff"
        else:
            b["status"] = "partial"
        if ok:
            trim = tier_of(tiers, d)["trim"]
            ranked = sorted(ok, key=lambda r: r["elapsed_ms"])
            if trim and len(ranked) > 2 * trim:
                kept, dropped = ranked[trim:len(ranked) - trim], ranked[:trim] + ranked[len(ranked) - trim:]
            else:
                trim, kept, dropped = 0, ranked, []
            b.update(sample_count=len(ok), trimmed=trim, trimmed_count=len(kept), trimmed_ids=[r["id"] for r in dropped])
            b["elapsed_ms"] = _spread([r["elapsed_ms"] for r in kept])
            b["wall_ms"] = _spread([r["wall_ms"] for r in kept])
            b["stage_ms_sum"] = {s: round(sum(r["stage_ms"][s] for r in kept), 4) for s in STAGES}
            b["stage_ms_median"] = {s: round(statistics.median(r["stage_ms"][s] for r in kept), 4) for s in STAGES}
            b["counters_median"] = {c: statistics.median(r["counters"][c] for r in kept) for c in COUNTERS}
        buckets.append(b)
    return buckets


def summarize(results: list[dict]) -> dict:
    """max_digits_solved = highest digit count d with every vector of 1..d solved (a contiguous prefix)."""
    solved_through, cutoff = None, None
    by_d: dict[int, list[dict]] = {}
    for r in results:
        by_d.setdefault(r["digits"], []).append(r)
    for d in sorted(by_d):
        if all(r["status"] == "ok" for r in by_d[d]):
            solved_through = d
        else:
            cutoff = d
            break
    return {"max_digits_solved": solved_through, "cutoff_digits": cutoff}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--seed", default=str(DEFAULT_SEED), help=f"integer seed or 'random' (default {DEFAULT_SEED})")
    ap.add_argument("--lang", action="append", help="language to sweep (repeatable; default: all with a CLI)")
    ap.add_argument("--min-digits", type=int, default=3)
    ap.add_argument("--max-digits", type=int, default=45)
    ap.add_argument("--low-until", type=int, default=20, help="last digit of the trimmed low tier (default 20)")
    ap.add_argument("--low-per-bucket", type=int, default=10, help="vectors per digit in the low tier (default 10)")
    ap.add_argument("--trim", type=int, default=1, help="fastest AND slowest vectors dropped from low-tier bucket statistics (default 1)")
    ap.add_argument("--mid-until", type=int, default=30, help="last digit of the mid tier (default 30)")
    ap.add_argument("--mid-per-bucket", type=int, default=5, help="vectors per digit in the mid tier (default 5)")
    ap.add_argument("--per-bucket", type=int, default=3, help="vectors per digit above the mid tier (default 3)")
    ap.add_argument("--timeout", type=float, default=15.0, help="seconds per vector (default 15)")
    ap.add_argument("--warmup-passes", type=int, default=2)
    ap.add_argument("--record", action="store_true", help="write metrics/sweep.json")
    ap.add_argument("--note", metavar="TEXT")
    args = ap.parse_args()

    seed_mode = "random" if args.seed == "random" else "fixed"
    seed = secrets.randbelow(2**31) if args.seed == "random" else int(args.seed)
    tiers = make_tiers(args.min_digits, args.max_digits, args.low_until, args.low_per_bucket, args.mid_until, args.mid_per_bucket, args.per_bucket, args.trim)
    vectors, warmup = generate(seed, tiers)
    default_ladder = (seed, tiers) == (DEFAULT_SEED, DEFAULT_TIERS)
    print(f"seed {seed} ({seed_mode}): {len(vectors)} vectors, {args.min_digits}d..{args.max_digits}d " + ", ".join(f"{t['from']}-{t['to']}d x{t['per_digit']}" + (f" (trim {t['trim']}+{t['trim']})" if t["trim"] else "") for t in tiers), flush=True)

    if default_ladder:  # the checked-in canonical ladder every language is held to
        VECTORS_OUT.write_text(json.dumps({
            "schema_version": SCHEMA_VERSION, "seed": seed, "balance": BALANCE, "tiers": tiers,
            "min_digits": args.min_digits, "max_digits": args.max_digits,
            "description": "Deterministic N-digit sweep ladder (core/sweep.py): balanced semiprimes p*q, distinct odd primes, p < q <= 6p. Regenerate with 'python3 core/sweep.py'.",
            "vectors": vectors,
        }, indent=1) + "\n")

    langs = load_languages()
    names = args.lang or [n for n, s in langs.items() if s.get("cmd")]
    unknown = [n for n in names if n not in langs or not langs[n].get("cmd")]
    if unknown:
        print(f"unknown or CLI-less language(s): {', '.join(unknown)}", file=sys.stderr)
        return 2

    per_lang = {name: run_language(name, langs[name], vectors, warmup, tiers, args) for name in names}

    print("\nsummary (median inner ms per digit bucket):")
    print(f"{'digits':>6} " + " ".join(f"{n:>14}" for n in names))
    for d in range(args.min_digits, args.max_digits + 1):
        cells = []
        for n in names:
            b = next((b for b in per_lang[n]["buckets"] if b["digits"] == d), None)
            cells.append(f"{b['elapsed_ms']['median']:>8.3f} ({b['solved']}/{b['total']})" if b and b.get("elapsed_ms") else f"{(b or {}).get('status', '-'):>14}")
        print(f"{d:>6} " + " ".join(f"{c:>14}" for c in cells))
    for n in names:
        print(f"  {n}: max digits solved under {args.timeout:g}s = {per_lang[n]['max_digits_solved']}, cutoff = {per_lang[n]['cutoff_digits']}")

    if args.record:
        doc = {
            "schema_version": SCHEMA_VERSION,
            "id": _dt.datetime.now().strftime("%Y%m%dT%H%M%S") + "-" + uuid.uuid4().hex[:6],
            "recorded_at": _dt.datetime.now(_dt.timezone.utc).isoformat(timespec="seconds"),
            "git_commit": _git("rev-parse", "HEAD"),
            "spec_version": _spec_version(),
            "note": args.note,
            "machine": _machine_info(),
            "seed": seed, "seed_mode": seed_mode, "default_seed": seed == DEFAULT_SEED,
            "timeout_s": args.timeout, "min_digits": args.min_digits, "max_digits": args.max_digits,
            "tiers": tiers, "balance": BALANCE,
            "warmup": {"passes": args.warmup_passes, "digits": list(WARMUP_DIGITS), "per_digit": WARMUP_PER_DIGIT},
            "vectors": [{k: v[k] for k in ("id", "digits", "n", "p", "q")} for v in vectors],
            "languages": per_lang,
        }
        tmp = SWEEP_OUT.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(doc, indent=1) + "\n")
        os.replace(tmp, SWEEP_OUT)
        print(f"recorded sweep {doc['id']} -> {SWEEP_OUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
