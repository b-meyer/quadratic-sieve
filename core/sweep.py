#!/usr/bin/env python3
"""Warm N-digit sweep: every registered language factors the same balanced semiprimes, digit count by digit count.

For every digit count from --min-digits (3) to --max-digits (48) it generates balanced semiprimes
N = p*q (distinct odd primes, p < q <= 2p — RSA-like balance), tiered by size:

  3d-20d   10 per digit; bucket statistics TRIM the single fastest and single slowest vector (middle 8), so
           lucky/unlucky smoothness outliers do not distort the curve (all 10 raw results are kept)
  21d-35d   5 per digit, no trimming
  36d-48d   5 per digit, no trimming (the wide top end exposes run-to-run variance and separates the ceilings)

Seeds: every run draws DEFAULT_SEED_COUNT (5) fresh rotated seeds (secrets.randbelow(10**8), distinct from each
other and from the seeds of the previous metrics/sweep.json). Each digit bucket is generated round-robin across the
seeds (3d-20d x10 = 2 vectors per seed, 21d-48d x5 = 1 vector per seed; N de-duplicated across all seeds), so the
ladder averages several seeds. All languages still see the exact same combined vector set (strictly apples to
apples), and the recorded `seeds` list replays it exactly (--seeds a,b,c,d,e).
Each language's CLI is started ONCE in warm batch mode (core/spec/cli.md, `--batch`), warmed up with a
throw-away pass of other semiprimes (discarded), and then timed with no per-vector process or JIT start-up.

A vector that takes longer than --timeout seconds (40) is marked `timeout`: its process is killed and discarded,
and a fresh one is started and re-warmed for the rest of that digit bucket. As soon as a **majority** of a bucket
has timed out (timeouts > per_digit // 2, e.g. the 3rd of 5) the bucket stops immediately: its remaining vectors and
all higher buckets are `skipped`. Max digits solved is the highest bucket where a majority of vectors passed under
the timeout. Languages run strictly one after another (never two runtimes in parallel on the same CPU).

Vectors finishing in under STABLE_MS (5 ms) are re-run twice more in the same warm process; the median of the
three runs (by elapsed_ms) is recorded so tiny-N timings are free of single-shot GC / scheduler jitter.

Examples:
  python3 core/sweep.py                         # 5 fresh rotated seeds, print a summary
  python3 core/sweep.py --record --note "..."   # also write metrics/sweep.json + core/vectors/sweep.json
  python3 core/sweep.py --seeds 111,222,333     # exact replay of a recorded run
  python3 core/sweep.py --seed-count 3          # 3 rotated seeds
  python3 core/sweep.py --seed 20261217         # one fixed seed (the legacy ladder)
  python3 core/sweep.py --seed random --lang python-pypy3 --max-digits 20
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
from verify import _cpu_model, _git, _machine_info, _runtime_version, _spec_version, lang_meta, load_languages  # noqa: E402

CORE = Path(__file__).resolve().parent
ROOT = CORE.parent
SWEEP_OUT = ROOT / "metrics" / "sweep.json"
VECTORS_OUT = CORE / "vectors" / "sweep.json"
SCHEMA_VERSION = 1
DEFAULT_SEED = 20261217  # the legacy single-seed ladder (--seed 20261217)
DEFAULT_SEED_COUNT = 5
SEED_SPACE = 10**8
STAGES = ("guards", "factor_base", "sieve", "gf2", "extract")
COUNTERS = ("B", "fb_size", "relations", "deps_tried")
DEFAULT_TIERS = [
    {"from": 3, "to": 20, "per_digit": 10, "trim": 1},
    {"from": 21, "to": 35, "per_digit": 5, "trim": 0},
    {"from": 36, "to": 48, "per_digit": 5, "trim": 0},
]
BALANCE = 2  # q / p <= BALANCE (RSA-like)
STABLE_MS = 5.0  # re-run tiny vectors this many times and take the median
STABLE_REPEATS = 3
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


def previous_seeds() -> set[int]:
    """Seeds of the previously recorded sweep (so a rotation never repeats them)."""
    try:
        doc = json.loads(SWEEP_OUT.read_text())
    except (OSError, ValueError):
        return set()
    seeds = doc.get("seeds") or ([doc["seed"]] if "seed" in doc else [])
    return {int(x) for x in seeds if isinstance(x, int)}


def rotate_seeds(count: int, avoid: set[int]) -> list[int]:
    """`count` fresh seeds: distinct from each other and from `avoid`."""
    seeds: list[int] = []
    while len(seeds) < count:
        s = secrets.randbelow(SEED_SPACE)
        if s not in seeds and s not in avoid:
            seeds.append(s)
    return seeds


def generate(seeds: list[int], tiers: list[dict]):
    """(measured vectors, warm-up vectors) - deterministic in (seeds, digits, index).

    Each digit bucket is drawn round-robin across `seeds` (vector i comes from seeds[i % len(seeds)]); every
    (seed, digits) pair has its own RNG stream and N is de-duplicated across all seeds. With one seed this is
    exactly the legacy single-seed ladder.
    """
    taken: set[int] = set()
    vectors, warmup = [], []
    for d in range(tiers[0]["from"], tiers[-1]["to"] + 1):
        rngs = {s: random.Random(f"qsp-sweep:{s}:{d}") for s in seeds}
        for i in range(tier_of(tiers, d)["per_digit"]):
            seed = seeds[i % len(seeds)]
            n, p, q = balanced_semiprime(rngs[seed], d, taken)
            vectors.append({"id": f"sweep-{d}d-{i + 1}", "digits": d, "seed": seed, "n": str(n), "p": str(p), "q": str(q)})
    for d in WARMUP_DIGITS:
        rng = random.Random(f"qsp-warmup:{seeds[0]}:{d}")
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


def _median_run(runs: list[dict]) -> dict:
    """Pick the run whose elapsed_ms is the median of the list (odd length)."""
    ranked = sorted(runs, key=lambda r: r["elapsed_ms"])
    return ranked[len(ranked) // 2]


def _time_one(proc: BatchProcess, n: str, timeout: float) -> tuple[dict | None, float, str | None]:
    """Ask once; on success with elapsed_ms < STABLE_MS, re-run to STABLE_REPEATS and keep the median run."""
    out, wall_ms, failure = proc.ask(n, timeout)
    if failure or out is None or out.get("elapsed_ms") is None:
        return out, wall_ms, failure
    if out["elapsed_ms"] >= STABLE_MS:
        return out, wall_ms, None
    runs = [{"out": out, "wall_ms": wall_ms, "elapsed_ms": out["elapsed_ms"]}]
    for _ in range(STABLE_REPEATS - 1):
        o, w, f = proc.ask(n, timeout)
        if f or o is None or o.get("elapsed_ms") is None:
            # A crash/timeout mid-stabilization: fall back to what we already have if anything finished.
            break
        runs.append({"out": o, "wall_ms": w, "elapsed_ms": o["elapsed_ms"]})
    if len(runs) == 1:
        return runs[0]["out"], runs[0]["wall_ms"], None
    # Pad to an odd count with the last run if a mid-stabilization miss left us even.
    while len(runs) % 2 == 0:
        runs.append(runs[-1])
    pick = _median_run(runs)
    return pick["out"], pick["wall_ms"], None


def run_language(name: str, lang: dict, vectors: list[dict], warmup: list[dict], tiers: list[dict], args) -> dict:
    """Warm up, then time every vector in order.

    A vector over the timeout (or a crash) kills and discards the process and restarts + re-warms it for the rest of
    that digit bucket. As soon as a majority of the current bucket has timed out (timeouts > per_digit // 2) the rest
    of that bucket and all higher buckets are `skipped`. Tiny vectors (< STABLE_MS) are median-of-STABLE_REPEATS in the same warm process.
    """
    print(f"== {name}: warm-up ({args.warmup_passes} x {len(warmup)} vectors) then {len(vectors)} timed vectors ==", flush=True)
    version = _runtime_version(lang)
    proc = _start_warm(lang, warmup, args)
    results: list[dict] = []
    cutoff_digits = None
    first_timeout_digits = None
    try:
        # Track per-bucket timeout counts so we only stop on a majority.
        bucket_timeouts: dict[int, int] = {}
        bucket_totals: dict[int, int] = {}
        for vec in vectors:
            d = vec["digits"]
            bucket_totals[d] = bucket_totals.get(d, 0) + 1
            row = {"id": vec["id"], "digits": d, "seed": vec.get("seed"), "n": vec["n"]}
            if cutoff_digits is not None and d >= cutoff_digits:  # rest of the cutoff bucket and everything above it
                row.update(status="skipped", reason=f"cutoff at {cutoff_digits}d")
                results.append(row)
                continue
            out, wall_ms, failure = _time_one(proc, vec["n"], args.timeout)
            if failure:
                if first_timeout_digits is None:
                    first_timeout_digits = d
                bucket_timeouts[d] = bucket_timeouts.get(d, 0) + 1
                row.update(status="timeout" if failure == "timeout" else "crash", wall_ms=round(wall_ms, 1))
                size = tier_of(tiers, d)["per_digit"]
                # Early stop: the moment timeouts > per_digit // 2 the bucket is lost (majority rule unchanged).
                if bucket_timeouts[d] > size // 2:
                    cutoff_digits = d
                    print(f"  {d:>2}d {vec['id']:<14} {failure.upper()} (> {args.timeout:g}s) - majority timeout ({bucket_timeouts[d]}/{size}), rest of bucket and higher buckets skipped", flush=True)
                    proc.close()
                    results.append(row)
                    continue
                print(f"  {d:>2}d {vec['id']:<14} {failure.upper()} (> {args.timeout:g}s) - continuing bucket ({bucket_timeouts[d]}/{size} timeouts)", flush=True)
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
                print(f"  {d:>2}d {vec['id']:<14} {row['status']:6} inner {out.get('elapsed_ms')} ms", flush=True)
            results.append(row)
    finally:
        proc.close()
    return {**lang_meta(name, lang), "version": version, "vectors": results, "buckets": aggregate(results, tiers), **summarize(results, tiers), "first_timeout_digits": first_timeout_digits}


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
        size = tier_of(tiers, d)["per_digit"]
        timeouts = sum(1 for r in rows if r["status"] in ("timeout", "crash"))
        if all(r["status"] == "skipped" for r in rows):
            b["status"] = "skipped"
        elif timeouts > size / 2:
            b["status"] = "cutoff"
        elif len(ok) == len(rows):
            b["status"] = "ok"
        elif len(ok) > size / 2:
            b["status"] = "ok"  # majority passed under the timeout (some vectors still timed out)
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


def summarize(results: list[dict], tiers: list[dict]) -> dict:
    """max_digits_solved = highest digit count d where a majority of that bucket's vectors passed under the timeout.

    A contiguous prefix: the first bucket where timeouts > size/2 (or crashes dominate) is the cutoff.
    """
    solved_through, cutoff = None, None
    by_d: dict[int, list[dict]] = {}
    for r in results:
        by_d.setdefault(r["digits"], []).append(r)
    for d in sorted(by_d):
        rows = by_d[d]
        if all(r["status"] == "skipped" for r in rows):
            break
        size = tier_of(tiers, d)["per_digit"]
        timeouts = sum(1 for r in rows if r["status"] in ("timeout", "crash"))
        ok = sum(1 for r in rows if r["status"] == "ok")
        if timeouts > size / 2:
            cutoff = d
            break
        if ok > size / 2:
            solved_through = d
        else:
            # Partial bucket that neither majority-passed nor majority-timed-out (e.g. mostly failed).
            cutoff = d
            break
    return {"max_digits_solved": solved_through, "cutoff_digits": cutoff}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--seed", default="rotate", help="'rotate' (default: --seed-count fresh rotated seeds), 'random' (--seed-count random seeds) or one integer (single fixed seed)")
    ap.add_argument("--seeds", metavar="A,B,C", help="explicit comma-separated seeds (exact replay of a recorded run); overrides --seed")
    ap.add_argument("--seed-count", type=int, default=DEFAULT_SEED_COUNT, help=f"seeds per run for rotate / random (default {DEFAULT_SEED_COUNT})")
    ap.add_argument("--lang", action="append", help="language to sweep (repeatable; default: all with a CLI)")
    ap.add_argument("--min-digits", type=int, default=3)
    ap.add_argument("--max-digits", type=int, default=48)
    ap.add_argument("--low-until", type=int, default=20, help="last digit of the trimmed low tier (default 20)")
    ap.add_argument("--low-per-bucket", type=int, default=10, help="vectors per digit in the low tier (default 10)")
    ap.add_argument("--trim", type=int, default=1, help="fastest AND slowest vectors dropped from low-tier bucket statistics (default 1)")
    ap.add_argument("--mid-until", type=int, default=35, help="last digit of the mid tier (default 35)")
    ap.add_argument("--mid-per-bucket", type=int, default=5, help="vectors per digit in the mid tier (default 5)")
    ap.add_argument("--per-bucket", type=int, default=5, help="vectors per digit above the mid tier (default 5)")
    ap.add_argument("--timeout", type=float, default=40.0, help="seconds per vector (default 40)")
    ap.add_argument("--warmup-passes", type=int, default=2)
    ap.add_argument("--record", action="store_true", help="write metrics/sweep.json")
    ap.add_argument("--note", metavar="TEXT")
    args = ap.parse_args()

    if args.seeds:
        seeds = [int(x) for x in args.seeds.split(",") if x.strip()]
        if not seeds or len(set(seeds)) != len(seeds):
            ap.error("--seeds needs distinct integers, e.g. --seeds 111,222,333")
        seed_mode = "multi-fixed" if len(seeds) > 1 else "fixed"
    elif args.seed == "rotate":
        seeds, seed_mode = rotate_seeds(max(1, args.seed_count), previous_seeds()), "multi-rotated"
    elif args.seed == "random":
        seeds, seed_mode = rotate_seeds(max(1, args.seed_count), set()), "random"
    else:
        seeds, seed_mode = [int(args.seed)], "fixed"
    seed = seeds[0]
    tiers = make_tiers(args.min_digits, args.max_digits, args.low_until, args.low_per_bucket, args.mid_until, args.mid_per_bucket, args.per_bucket, args.trim)
    vectors, warmup = generate(seeds, tiers)
    default_ladder = (args.min_digits, args.max_digits, tiers) == (3, 48, DEFAULT_TIERS)
    print(f"seeds {seeds} ({seed_mode}): {len(vectors)} vectors, {args.min_digits}d..{args.max_digits}d " + ", ".join(f"{t['from']}-{t['to']}d x{t['per_digit']}" + (f" (trim {t['trim']}+{t['trim']})" if t["trim"] else "") for t in tiers), flush=True)

    if default_ladder and args.record:  # the checked-in ladder of the latest recorded sweep (replay: --seeds ...)
        VECTORS_OUT.write_text(json.dumps({
            "schema_version": SCHEMA_VERSION, "seed": seed, "seeds": seeds, "seed_mode": seed_mode, "balance": BALANCE, "tiers": tiers,
            "min_digits": args.min_digits, "max_digits": args.max_digits,
            "description": "N-digit sweep ladder of the latest recorded run (core/sweep.py): balanced semiprimes p*q, distinct odd primes, p < q <= 2p, drawn round-robin across 'seeds'. Replay with 'python3 core/sweep.py --seeds <seeds>'.",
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
            "seed": seed, "seeds": seeds, "seed_mode": seed_mode, "default_seed": seeds == [DEFAULT_SEED],
            "timeout_s": args.timeout, "min_digits": args.min_digits, "max_digits": args.max_digits,
            "tiers": tiers, "balance": BALANCE,
            "warmup": {"passes": args.warmup_passes, "digits": list(WARMUP_DIGITS), "per_digit": WARMUP_PER_DIGIT},
            "vectors": [{k: v[k] for k in ("id", "digits", "seed", "n", "p", "q")} for v in vectors],
            "languages": per_lang,
        }
        tmp = SWEEP_OUT.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(doc, indent=1) + "\n")
        os.replace(tmp, SWEEP_OUT)
        print(f"recorded sweep {doc['id']} -> {SWEEP_OUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
