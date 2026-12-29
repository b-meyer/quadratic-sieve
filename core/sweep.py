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

Modes (--mode full|quick, --quick = --mode quick):
  full   (default) the ladder above -> metrics/sweep.json + core/vectors/sweep.json
  quick  "Quick bench": 7 sparse anchor digits (12, 18, 24, 28, 32, 36, 39) x 3 rotated seeds, 1 vector per seed per
         anchor (21 vectors per runtime), 6 s cutoff by default -> metrics/sweep-quick.json + core/vectors/sweep-quick.json.
         Tracks the full sweep's slope / stage shares / speedup ratios in about a minute for all runtimes.

--merge (either mode): load the existing target file and run ONLY the selected --lang target(s) (default: registered
languages missing from the file) on its exact recorded seeds / vectors / tiers / anchor digits / timeout, then update or
insert those entries in `languages` (core/langs.json order) and write the file back, so timings stay strictly apples to
apples without re-running the other runtimes. --merge always reuses the recorded timeout (e.g. 10 s in a file recorded
before the 6 s quick default), so a merged entry never mixes cutoffs.

Target selection:
  Full sweep (default mode) runs ONE target per language family: the fastest on the recorded Quick bench
  (metrics/sweep-quick.json), scored exactly like the dashboard's "Best" view - the geometric mean inner time per vector
  over the >= 12-digit vectors every member of the family solved. A family without Quick bench data falls back to its
  "headline": true target (or its first target). --all runs every registered target instead.
  Quick bench (--quick) and conformance (core/verify.py) run every registered target (all variants).
  --headline: shortcut for the targets flagged "headline": true in core/langs.json (one per language family).
  --headline and --all cannot be combined with each other or with --lang. With --record, --headline needs --merge (a
  headline-only run must not replace the recorded file). The Full sweep default (best per family) is the intended
  content of metrics/sweep.json, so --record without --merge is allowed there; it replaces the file with the selected
  best-per-family entries (entries of other variants are dropped - use --merge --lang NAME to refresh single entries).

Warm-up (discarded, deterministic): 2 vectors at each of 6..18d (warms the UInt64 path) plus 1 each at 24d and 28d so the
BigInteger / big-int sieve loops compile and tier up (JIT runtimes: PyPy, .NET, later JVM / V8) before timing starts.

Examples:
  python3 core/sweep.py                         # Full sweep: best target per language family, print a summary
  python3 core/sweep.py --all                   # Full sweep: every registered target (all variants)
  python3 core/sweep.py --select                # show which targets Full / Quick would run, and why, then exit
  python3 core/sweep.py --quick --record --note "..."   # Quick bench -> metrics/sweep-quick.json
  python3 core/sweep.py --quick --headline              # 3 latest runtimes only, nothing written (add --merge --record to refresh them in the file)
  python3 core/sweep.py --quick --merge --lang csharp-net11 --record   # refresh one target on the recorded quick vectors
  python3 core/sweep.py --record --note "..."   # also write metrics/sweep.json + core/vectors/sweep.json
  python3 core/sweep.py --seeds 111,222,333     # exact replay of a recorded run
  python3 core/sweep.py --seed-count 3          # 3 rotated seeds
  python3 core/sweep.py --seed 20261217         # one fixed seed (the legacy ladder)
  python3 core/sweep.py --seed random --lang python-pypy3 --max-digits 20
  python3 core/sweep.py --mode max --select        # Max test: show the chosen target per family and why
  python3 core/sweep.py --mode max --record --note "..."   # Max test -> metrics/sweep-max.json

Max test (--mode max):
  Keeps climbing past the Full sweep's 48 digits to find how many digits the best variant of each language family can
  factor within --timeout seconds (60) of inner time. Quick and Full are unchanged.
  Targets: one per family, the fastest variant on the latest recorded Full sweep (metrics/sweep.json), scored like the
  Full sweep default / dashboard Best view: geometric mean inner elapsed_ms over the >= 12-digit vectors every variant
  of the family solved. --lang restricts the run to the named targets.
  Climb: 3 seeded balanced semiprimes per digit count (one per seed, round-robin like the other modes). Start at
  --start-digits (50) and step up by 2. A size passes only if all 3 vectors are factored correctly (p*q == n, both
  factors nontrivial) with inner elapsed_ms <= timeout. After the first failing size, the odd digit counts between the
  last pass and that failure are tried one by one (upward); the climb stops at the first failing size once refined.
  If the start size already fails, the climb refines downward one digit at a time. --ceiling (90) caps the climb.
  Families run one after another. Each vector runs in a fresh warm batch process (same warm-up as Quick / Full), so a
  timeout, crash or out-of-memory kill never leaks into the next vector. The harness kills a vector at the timeout on
  wall time; a result that arrives with inner elapsed_ms above the timeout is also a timeout.
  In Max mode only, Deno and Node get a raised V8 heap: --max-old-space-size = --mem-limit-mb minus 1024 MB (Deno:
  --v8-flags=...). The setting is recorded in each result's runtime_settings.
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
import registry  # noqa: E402
from verify import check_available, list_targets  # noqa: E402

CORE = Path(__file__).resolve().parent
ROOT = CORE.parent
SWEEP_OUT = ROOT / "metrics" / "sweep.json"
VECTORS_OUT = CORE / "vectors" / "sweep.json"
QUICK_OUT = ROOT / "metrics" / "sweep-quick.json"
QUICK_VECTORS_OUT = CORE / "vectors" / "sweep-quick.json"
MAX_OUT = ROOT / "metrics" / "sweep-max.json"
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
# Warm-up plan (digits, vectors per digit): the 6-18d ladder warms the UInt64 path; one vector each at 24d and 28d
# reaches the BigInteger sieve hot loop so JIT runtimes compile / tier up before timing starts. Always discarded.
WARMUP_PLAN = ((6, 2), (8, 2), (10, 2), (12, 2), (14, 2), (16, 2), (18, 2), (24, 1), (28, 1))
WARMUP_DIGITS = tuple(d for d, _ in WARMUP_PLAN)
WARMUP_PER_DIGIT = 2  # of the 6-18d ladder (24d / 28d have 1)
# Quick bench: sparse anchor digits x rotated seeds (1 vector per seed per anchor).
QUICK_DIGITS = (12, 18, 24, 28, 32, 36, 39)
QUICK_SEED_COUNT = 3
QUICK_PER_DIGIT = 3
QUICK_TIMEOUT = 6.0
FULL_TIMEOUT = 40.0
# Max test: climb past the Full sweep range with the best Full-sweep variant per family.
MAX_TIMEOUT = 60.0
MAX_SEED_COUNT = 3
MAX_PER_DIGIT = 3
MAX_START_DIGITS = 50
MAX_STEP = 2
MAX_CEILING = 90
# Threading dimension: this run is single-threaded (ST). A later multi-threaded (MT) run of the same target is stored
# next to it under the key "<target>@mt" in `languages`, with threading "mt" and its thread count in `threads`.
MAX_THREADING = "st"
MAX_THREADS = 1
MAX_MEM_RESERVE_MB = 4096  # kept free for the host daemon, dev servers and other processes on the box
MAX_MEM_GUARD_MB = 768  # machine-level guard: kill the solver when MemAvailable drops below this
MAX_V8_HEADROOM_MB = 1024  # part of the Max RSS cap left to native / external memory outside the V8 old generation


def _mem_total_mb() -> float:
    try:
        for line in Path("/proc/meminfo").read_text().splitlines():
            if line.startswith("MemTotal:"):
                return int(line.split()[1]) / 1024
    except (OSError, ValueError):
        pass
    return 8192.0


def default_mem_limit_mb() -> float:
    """Per-process RSS cap for the Max test: total RAM minus MAX_MEM_RESERVE_MB (about 11.9 GB on a 16 GB box)."""
    return float(int(_mem_total_mb() - MAX_MEM_RESERVE_MB))
# --headline: every target flagged "headline": true in core/langs.json (the dashboard's "Latest per language" set:
# one target per family), derived at start-up so adding a family or moving the flag never drifts from a hardcoded list.
HEADLINE_LANGS = tuple(registry.headline_targets(registry.load_languages(discover=False)))


def max_selection(langs: dict, full_path: Path = SWEEP_OUT, available: set[str] | None = None) -> list[dict]:
    """Max test targets: per family, the fastest variant on the recorded Full sweep (metrics/sweep.json).

    Same scoring as registry.best_per_family (geometric mean inner elapsed_ms over the >= 12-digit vectors every
    variant of the family solved; ties keep registry order), but read from the Full sweep. Each entry also carries
    `scores`: {variant: geomean ms} for every scored variant of the family, fastest first."""
    picks = registry.best_per_family(langs, full_path, available)
    doc = None
    try:
        doc = json.loads(Path(full_path).read_text())
    except (OSError, ValueError):
        doc = None
    fams = registry.families(registry._langs_of(langs))
    scores = registry.quick_scores(doc, fams)
    src = Path(full_path).name
    for p in picks:
        members = fams.get(p["family"], [])
        p["scores"] = {n: round(scores[n], 6) for n in sorted((m for m in members if m in scores), key=lambda m: scores[m])}
        if p["reason"].startswith("sweep-quick.json"):
            p["reason"] = src + p["reason"][len("sweep-quick.json"):]
        elif doc is None:
            p["reason"] += f" ({src} missing)"
    return picks


def select_targets(langs: dict, mode: str, *, lang: list[str] | None = None, headline: bool = False, all_: bool = False,
                   merge: bool = False, existing: dict | None = None, skip_missing: bool = False,
                   quick_path=registry.QUICK_SWEEP_PATH) -> tuple[list[str], str | None]:
    """Targets a sweep run selects, and a one-line summary of the Full sweep default (None otherwise).

    --lang: exactly those. --headline: headline targets. --all: every registered target with a CLI.
    --merge without any of those: registered targets missing from the existing file (unchanged behaviour).
    Quick default: every registered target with a CLI. Full default: the best target per language family
    (registry.best_per_family, from metrics/sweep-quick.json, headline fallback). With skip_missing, only targets
    installed on this machine compete for "best"."""
    every = [n for n, s_ in langs.items() if s_.get("cmd")]
    if lang:
        return list(lang), None
    if headline:
        return list(HEADLINE_LANGS), None
    if all_:
        return every, None
    if merge:
        have = (existing or {}).get("languages", {})
        return [n for n in every if n not in have], None
    if mode == "quick":
        return every, None
    available = None
    if skip_missing:
        available = {n for n in every if registry.is_target_available(langs[n], ROOT)[0]}
    picks = registry.best_per_family(langs, quick_path, available)
    names = [p["target"] for p in picks if p["target"]]
    parts = []
    for p in picks:
        if p["target"] is None:
            parts.append(f"{p['family']}: skipped (no installed target)")
            continue
        why = p["reason"]
        if p["score_ms"] is not None:
            why += f", >=12d geomean {p['score_ms']:.3f} ms"
        if p["skipped"]:
            why += f"; not installed: {', '.join(p['skipped'])}"
        parts.append(f"{p['family']}: {p['target']} ({why})")
    src = Path(quick_path).name if quick_path else "quick sweep"
    return names, f"[full] best target per language family (from {src}): " + "; ".join(parts)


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


def quick_tiers() -> list[dict]:
    """One single-digit tier per anchor digit: [{from: d, to: d, per_digit: 3, trim: 0}, ...]."""
    return [{"from": d, "to": d, "per_digit": QUICK_PER_DIGIT, "trim": 0} for d in QUICK_DIGITS]


def previous_seeds(path: Path = SWEEP_OUT) -> set[int]:
    """Seeds of the previously recorded sweep (so a rotation never repeats them)."""
    try:
        doc = json.loads(path.read_text())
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
    vectors = []
    for d in range(tiers[0]["from"], tiers[-1]["to"] + 1):
        rngs = {s: random.Random(f"qsp-sweep:{s}:{d}") for s in seeds}
        for i in range(tier_of(tiers, d)["per_digit"]):
            seed = seeds[i % len(seeds)]
            n, p, q = balanced_semiprime(rngs[seed], d, taken)
            vectors.append({"id": f"sweep-{d}d-{i + 1}", "digits": d, "seed": seed, "n": str(n), "p": str(p), "q": str(q)})
    return vectors, warmup_vectors(seeds[0], taken)


def warmup_vectors(seed: int, taken: set[int]) -> list[dict]:
    """The discarded warm-up semiprimes (WARMUP_PLAN): deterministic in the first seed, never equal to a timed N."""
    warmup = []
    for d, count in WARMUP_PLAN:
        rng = random.Random(f"qsp-warmup:{seed}:{d}")
        for i in range(count):
            n, p, q = balanced_semiprime(rng, d, taken)
            warmup.append({"id": f"warmup-{d}d-{i + 1}", "digits": d, "n": str(n), "p": str(p), "q": str(q)})
    return warmup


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
                    elapsed_ms=out.get("elapsed_ms"), wall_ms=round(wall_ms, 6),
                    stage_ms=stats.get("stage_ms"), counters=stats.get("counters"),
                )
                print(f"  {d:>2}d {vec['id']:<14} {row['status']:6} inner {out.get('elapsed_ms')} ms", flush=True)
            results.append(row)
    finally:
        proc.close()
    return {**lang_meta(name, lang), "version": version, "vectors": results, "buckets": aggregate(results, tiers), **summarize(results, tiers), "first_timeout_digits": first_timeout_digits}


def _spread(values: list[float]) -> dict:
    return {"median": round(statistics.median(values), 6), "mean": round(statistics.fmean(values), 6), "min": round(min(values), 6), "max": round(max(values), 6)}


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
            b["stage_ms_sum"] = {s: round(sum(r["stage_ms"][s] for r in kept), 6) for s in STAGES}
            b["stage_ms_median"] = {s: round(statistics.median(r["stage_ms"][s] for r in kept), 6) for s in STAGES}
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



# --- Max test -------------------------------------------------------------------------------------
def max_vectors(seeds: list[int], digits: int, taken: set[int]) -> list[dict]:
    """MAX_PER_DIGIT balanced semiprimes of 'digits' digits, drawn round-robin across seeds (as in generate())."""
    rngs = {s: random.Random(f"qsp-sweep:{s}:{digits}") for s in seeds}
    out = []
    for i in range(MAX_PER_DIGIT):
        seed = seeds[i % len(seeds)]
        n, p, q = balanced_semiprime(rngs[seed], digits, taken)
        out.append({"id": f"max-{digits}d-{i + 1}", "digits": digits, "seed": seed, "n": str(n), "p": str(p), "q": str(q)})
    return out


def _proc_tree_rss_mb(pid: int) -> float:
    """Resident memory (MB) of a process and its descendants (e.g. 'dotnet x.dll')."""
    total, todo, seen = 0, [pid], set()
    while todo:
        p = todo.pop()
        if p in seen:
            continue
        seen.add(p)
        try:
            for line in Path(f"/proc/{p}/status").read_text().splitlines():
                if line.startswith("VmRSS:"):
                    total += int(line.split()[1])
            for task in Path(f"/proc/{p}/task").iterdir():
                todo += [int(c) for c in (task / "children").read_text().split()]
        except (OSError, ValueError):
            pass
    return total / 1024


def _mem_available_mb() -> float:
    try:
        for line in Path("/proc/meminfo").read_text().splitlines():
            if line.startswith("MemAvailable:"):
                return int(line.split()[1]) / 1024
    except (OSError, ValueError):
        pass
    return float("inf")


_OOM_MARKERS = ("memoryerror", "out of memory", "outofmemory", "cannot allocate memory", "fatal error: runtime: out of memory", "heap out of memory")


class MaxProcess(BatchProcess):
    """BatchProcess for the Max test: captures stderr (to tell OOM from other crashes) and watches memory."""

    def __init__(self, lang: dict):
        env = dict(os.environ, **lang.get("env", {}))
        self.proc = subprocess.Popen(
            [*lang["cmd"], "--batch"], cwd=ROOT / lang["cwd"], env=env, text=True, bufsize=1,
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        )
        self.lines: queue.Queue = queue.Queue()
        self.err: list[str] = []
        threading.Thread(target=self._pump, daemon=True).start()
        threading.Thread(target=self._pump_err, daemon=True).start()
        self.peak_rss_mb = 0.0

    def _pump_err(self) -> None:
        for line in self.proc.stderr:
            if len(self.err) < 200:
                self.err.append(line)

    def ask_watched(self, n: str, timeout: float, mem_limit_mb: float):
        """(out, wall_ms, failure, peak_rss_mb): failure None | 'timeout' | 'crash' | 'oom-cap' | 'oom-machine' | 'oom-runtime'.

        oom-cap: the harness killed the solver because its RSS passed mem_limit_mb.
        oom-machine: the harness killed it because MemAvailable fell below MAX_MEM_GUARD_MB, or it died on its own
        with SIGKILL (kernel OOM killer).
        oom-runtime: the solver died on its own reporting an out-of-memory error (e.g. the V8 heap limit in Deno)."""
        result: dict = {}

        def run():
            result["r"] = self.ask(n, timeout)

        t = threading.Thread(target=run, daemon=True)
        t.start()
        peak = 0.0
        killed_oom = None
        while t.is_alive():
            t.join(0.25)
            rss = _proc_tree_rss_mb(self.proc.pid)
            peak = max(peak, rss)
            if t.is_alive() and rss > mem_limit_mb:
                killed_oom = "oom-cap"
                self.close()
            elif t.is_alive() and _mem_available_mb() < MAX_MEM_GUARD_MB:
                killed_oom = "oom-machine"
                self.close()
        self.peak_rss_mb = max(self.peak_rss_mb, peak)
        out, wall_ms, failure = result["r"]
        if killed_oom:
            return None, wall_ms, killed_oom, peak
        if failure == "crash":
            try:
                self.proc.wait(timeout=2)
            except Exception:
                pass
            rc = self.proc.returncode
            text = "".join(self.err).lower()
            if any(m in text for m in _OOM_MARKERS):
                failure = "oom-runtime"  # the runtime itself ran out of heap (e.g. V8 heap limit, MemoryError)
            elif rc in (-9, 137):
                failure = "oom-machine"  # killed by the kernel OOM killer
        return out, wall_ms, failure, peak


def _max_start(lang: dict, warmup: list[dict], args) -> MaxProcess:
    proc = MaxProcess(lang)
    for _ in range(args.warmup_passes):
        for vec in warmup:
            _out, _wall, failure = proc.ask(vec["n"], args.timeout)
            if failure:
                return proc
    return proc


def max_runtime_lang(lang: dict, mem_limit_mb: float) -> tuple[dict, dict]:
    """Max test only: raise V8's default heap ceiling (Deno, Node) to just under the per-process RSS cap."""
    cmd = list(lang["cmd"])
    exe = Path(cmd[0]).name if cmd else ""
    heap_mb = int(mem_limit_mb) - MAX_V8_HEADROOM_MB
    if heap_mb < 1:  # a tiny cap: still leave some room outside the V8 heap
        heap_mb = max(1, int(mem_limit_mb) // 2)
    flag = f"--max-old-space-size={heap_mb}"
    if exe == "deno" and len(cmd) > 1 and cmd[1] == "run":
        arg = f"--v8-flags={flag}"
        cmd.insert(2, arg)
    elif exe == "node":
        arg = flag
        cmd.insert(1, arg)
    else:
        return lang, {}
    return {**lang, "cmd": cmd}, {"args": [arg], "v8_max_old_space_size_mb": heap_mb}


def run_max_family(family: str, name: str, lang: dict, seeds: list[int], args) -> dict:
    """Climb one family: see module docstring, 'Max test'."""
    timeout = args.timeout
    start_d, step, ceiling = args.start_digits, MAX_STEP, args.ceiling
    print(f"== max {family}: {name} (timeout {timeout:g}s inner, start {start_d}d, step {step}, ceiling {ceiling}d) ==", flush=True)
    version = _runtime_version(lang)
    lang, runtime_settings = max_runtime_lang(lang, args.mem_limit_mb)
    if runtime_settings:
        print(f"  runtime settings (Max only): {' '.join(runtime_settings['args'])}", flush=True)
    taken: set[int] = set()
    warmup = warmup_vectors(seeds[0], taken)
    sizes: dict[int, dict] = {}
    vectors_by_d: dict[int, list[dict]] = {}

    def run_size(d: int) -> bool:
        vecs = vectors_by_d.setdefault(d, max_vectors(seeds, d, taken))
        rows = []
        passed = True
        for vec in vecs:
            row = {"id": vec["id"], "digits": d, "seed": vec["seed"], "n": vec["n"]}
            if not passed:
                row.update(status="skipped", reason=f"{d}d already failed")
                rows.append(row)
                continue
            proc = _max_start(lang, warmup, args)
            try:
                out, wall_ms, failure, peak = proc.ask_watched(vec["n"], timeout, args.mem_limit_mb)
            finally:
                rc = proc.proc.returncode
                proc.close()
            row["wall_ms"] = round(wall_ms, 3)
            row["peak_rss_mb"] = round(peak, 1)
            if failure:
                row.update(status=failure, reason=failure)
                if failure == "crash" or failure.startswith("oom"):
                    err_lines = "".join(proc.err).strip().splitlines()
                    oom_lines = [ln.strip() for ln in err_lines if any(m in ln.lower() for m in _OOM_MARKERS)][:1]
                    tail = oom_lines + err_lines[-2:] if failure == "oom-runtime" else err_lines[-3:]
                    row["detail"] = f"exit {rc}" + (": " + " | ".join(t[:300] for t in tail) if tail else "")
                    if failure == "oom-cap":
                        row["detail"] = f"RSS passed the {args.mem_limit_mb:g} MB per-process cap; " + row["detail"]
                passed = False
            else:
                err = judge(vec, out or {})
                stats = (out or {}).get("stats") or {}
                inner = (out or {}).get("elapsed_ms")
                row.update(elapsed_ms=inner, stage_ms=stats.get("stage_ms"), counters=stats.get("counters"),
                           p=(out or {}).get("p"), q=(out or {}).get("q"))
                if err is not None:
                    row.update(status="wrong", reason="wrong answer", detail=err)
                    passed = False
                elif inner is None or inner > timeout * 1000:
                    row.update(status="timeout", reason="timeout", detail=f"inner {inner} ms > {timeout:g}s")
                    passed = False
                else:
                    row.update(status="ok")
            msg = f"inner {row['elapsed_ms']:.1f} ms" if row.get("status") == "ok" else row["status"].upper() + (f" ({row['detail']})" if row.get("detail") else "")
            print(f"  {d:>2}d {vec['id']:<12} {msg}  wall {wall_ms / 1000:.1f}s  rss {peak:.0f} MB", flush=True)
            rows.append(row)
        ok = [r for r in rows if r["status"] == "ok"]
        size = {"digits": d, "passed": passed and len(ok) == len(rows), "solved": len(ok), "total": len(rows),
                "failures": sorted({r["reason"] for r in rows if r.get("reason") and r["status"] != "skipped"}),
                "vectors": rows}
        if ok:
            size["elapsed_ms"] = _spread([r["elapsed_ms"] for r in ok])
            size["wall_ms"] = _spread([r["wall_ms"] for r in ok])
        sizes[d] = size
        print(f"  -> {d}d {'PASS' if size['passed'] else 'FAIL ' + ','.join(size['failures'])}", flush=True)
        return size["passed"]

    last_pass: int | None = None
    first_fail: int | None = None
    ceiling_reached = False
    d = start_d
    while True:
        if run_size(d):
            last_pass = d
            if d >= ceiling:
                ceiling_reached = True
                break
            d = min(d + step, ceiling)
        else:
            first_fail = d
            break
    refined: list[int] = []
    if first_fail is not None:
        if last_pass is None:
            # Start size failed: refine downward one digit at a time until a size passes.
            x = first_fail - 1
            while x >= 3:
                refined.append(x)
                if run_size(x):
                    last_pass = x
                    break
                first_fail = x
                x -= 1
        else:
            for x in range(last_pass + 1, first_fail):
                refined.append(x)
                if run_size(x):
                    last_pass = x
                else:
                    first_fail = x
                    break
    order = sorted(sizes)
    fail_size = sizes.get(first_fail) if first_fail is not None else None
    return {
        **lang_meta(name, lang), "version": version, "family": family,
        "target": name, "threading": MAX_THREADING, "threads": MAX_THREADS,
        "mem_limit_mb": args.mem_limit_mb, "mem_guard_mb": MAX_MEM_GUARD_MB, "runtime_settings": runtime_settings,
        "max_digits": last_pass, "ceiling_reached": ceiling_reached,
        "first_fail_digits": first_fail,
        "first_fail_reasons": fail_size["failures"] if fail_size else [],
        "refined_digits": refined,
        "sizes": [sizes[k] for k in order],
    }


def max_vector_list(seeds: list[int], names: list[str], results_out: dict[str, dict]) -> list[dict]:
    """Every Max vector of every recorded result, regenerated deterministically (each target starts from the same
    warm-up `taken` set, exactly as run_max_family does)."""
    out = []
    for key, r in results_out.items():
        taken: set[int] = set()
        warmup_vectors(seeds[0], taken)
        for s_ in r.get("sizes", []):
            for v in max_vectors(seeds, s_["digits"], taken):
                out.append({**{k: v[k] for k in ("id", "digits", "seed", "n", "p", "q")}, "target": r.get("target"),
                            "threading": r.get("threading", MAX_THREADING), "result_key": key})
    return out


def main_max(args, ap) -> int:
    if args.merge:
        ap.error("--merge is not supported in max mode")
    if args.quick:
        ap.error("--quick and --mode max are mutually exclusive")
    if args.all or args.headline:
        ap.error("--all / --headline are not supported in max mode (Max runs the best Full-sweep variant per family)")
    if args.timeout is None:
        args.timeout = MAX_TIMEOUT
    langs = load_languages()
    if args.mem_limit_mb is None:
        args.mem_limit_mb = default_mem_limit_mb()
    if args.seeds:
        seeds = [int(x) for x in args.seeds.split(",") if x.strip()]
        if not seeds or len(set(seeds)) != len(seeds):
            ap.error("--seeds needs distinct integers, e.g. --seeds 111,222,333")
        seed_mode = "multi-fixed" if len(seeds) > 1 else "fixed"
    elif args.seed == "rotate":
        count = args.seed_count if args.seed_count is not None else MAX_SEED_COUNT
        seeds, seed_mode = rotate_seeds(max(1, count), previous_seeds(MAX_OUT)), "multi-rotated"
    elif args.seed == "random":
        count = args.seed_count if args.seed_count is not None else MAX_SEED_COUNT
        seeds, seed_mode = rotate_seeds(max(1, count), set()), "random"
    else:
        seeds, seed_mode = [int(args.seed)], "fixed"
    available = None
    if args.skip_missing:
        available = {n for n, s_ in langs.items() if s_.get("cmd") and registry.is_target_available(s_, ROOT)[0]}
    picks = max_selection(langs, SWEEP_OUT, available)
    if args.lang:
        names = list(args.lang)
    else:
        names = [p["target"] for p in picks if p["target"]]
    fam_of = {n: (langs.get(n) or {}).get("family", n) for n in names}
    print(f"[max] best target per language family (from {SWEEP_OUT.name}, >=12d inner geomean):", flush=True)
    for p in picks:
        sc = ", ".join(f"{n} {v:.3f}" for n, v in p["scores"].items())
        print(f"  {p['family']}: {p['target']} ({p['reason']}) [{sc}]", flush=True)
    if args.select:
        print(f"max selection ({len(names)}): " + ", ".join(names))
        return 0
    unknown = [n for n in names if n not in langs or not langs[n].get("cmd")]
    if unknown:
        print(f"unknown or CLI-less language(s): {', '.join(unknown)}", file=sys.stderr)
        return 2
    rc = check_available(names, langs, explicit=bool(args.lang), skip_missing=args.skip_missing)
    if isinstance(rc, int):
        return rc
    names = rc
    print(f"[max] seeds {seeds} ({seed_mode}): {MAX_PER_DIGIT} vectors per size, timeout {args.timeout:g}s, "
          f"start {args.start_digits}d, ceiling {args.ceiling}d, targets {', '.join(names)}", flush=True)
    t_start = time.perf_counter()
    results_out: dict[str, dict] = {}  # keyed by result key: the target name for ST, "<target>@mt" for a future MT run
    partial = MAX_OUT.with_suffix(".json.partial") if args.record else None

    def snapshot(total_s: float) -> dict:
        now = _dt.datetime.now(_dt.timezone.utc).isoformat(timespec="seconds")
        return {
            "schema_version": SCHEMA_VERSION,
            "id": run_id,
            "recorded_at": now,
            "git_commit": _git("rev-parse", "HEAD"),
            "spec_version": _spec_version(),
            "note": args.note,
            "machine": _machine_info(),
            "mode": "max",
            "seed": seeds[0], "seeds": seeds, "seed_mode": seed_mode,
            "timeout_s": args.timeout,
            "start_digits": args.start_digits, "step": MAX_STEP, "ceiling_digits": args.ceiling,
            "per_digit": MAX_PER_DIGIT, "balance": BALANCE,
            "pass_rule": "a size passes only if every vector is factored correctly (p*q == n, 1 < p,q < n) with inner elapsed_ms <= timeout_s * 1000",
            "selection": {"source": "metrics/sweep.json",
                          "rule": "per family, lowest geometric mean inner elapsed_ms over the >= 12-digit vectors every variant of the family solved",
                          "families": picks},
            "warmup": {"passes": args.warmup_passes, "digits": list(WARMUP_DIGITS), "per_digit": WARMUP_PER_DIGIT,
                       "plan": [[d, c] for d, c in WARMUP_PLAN], "fresh_process_per_vector": True},
            "mem_limit_mb": args.mem_limit_mb,
            "total_wall_s": round(total_s, 1),
            "threading_modes": [MAX_THREADING],
            "vectors": max_vector_list(seeds, names, results_out),
            "languages": dict(results_out),
        }

    run_id = _dt.datetime.now().strftime("%Y%m%dT%H%M%S") + "-" + uuid.uuid4().hex[:6]


    for name in names:
        t0 = time.perf_counter()
        res = run_max_family(fam_of[name], name, langs[name], seeds, args)
        res["sweep_wall_s"] = round(time.perf_counter() - t0, 1)
        res["chosen_because"] = next((p["reason"] for p in picks if p["family"] == fam_of[name]), None)
        results_out[name] = res
        if partial:
            partial.write_text(json.dumps(snapshot(time.perf_counter() - t_start), indent=1) + "\n")
    total_s = time.perf_counter() - t_start
    print("\nsummary (Max test):")
    for n in names:
        r = results_out.get(n)
        if r:
            at = next((s_ for s_ in r["sizes"] if s_["digits"] == r["max_digits"]), None)
            med = f"{at['elapsed_ms']['median']:.1f} ms median inner" if at and at.get("elapsed_ms") else "-"
            print(f"  {r['family']}: {n}: max {r['max_digits']} digits ({med}); first fail {r['first_fail_digits']} {r['first_fail_reasons']}; wall {r['sweep_wall_s']} s")
    print(f"total max test wall time: {total_s:.1f} s for {len(names)} target(s)")
    if args.record:
        doc = snapshot(total_s)
        tmp = MAX_OUT.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(doc, indent=1) + "\n")
        os.replace(tmp, MAX_OUT)
        if partial and partial.exists():
            partial.unlink()
        print(f"recorded max test {doc['id']} -> {MAX_OUT.relative_to(ROOT)}")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--mode", choices=("full", "quick", "max"), default="full", help="'full' (default: the 3-48d ladder -> metrics/sweep.json), 'quick' (Quick bench -> metrics/sweep-quick.json) or 'max' (Max test: climb past 48d with the best Full-sweep variant per family, 60 s -> metrics/sweep-max.json)")
    ap.add_argument("--quick", action="store_true", help="alias for --mode quick")
    ap.add_argument("--merge", action="store_true", help="reuse the recorded seeds / vectors / tiers / timeout of the existing target file and run ONLY --lang target(s) (default: registered languages missing from it); updates their entries in place")
    ap.add_argument("--seed", default="rotate", help="'rotate' (default: --seed-count fresh rotated seeds), 'random' (--seed-count random seeds) or one integer (single fixed seed)")
    ap.add_argument("--seeds", metavar="A,B,C", help="explicit comma-separated seeds (exact replay of a recorded run); overrides --seed")
    ap.add_argument("--seed-count", type=int, default=None, help=f"seeds per run for rotate / random (default {DEFAULT_SEED_COUNT}; {QUICK_SEED_COUNT} in quick mode)")
    ap.add_argument("--lang", action="append", help="language to sweep (repeatable; default: best target per language family for Full, all with a CLI for --quick)")
    ap.add_argument("--all", action="store_true", help="sweep every registered target (all variants); the Full sweep default is the best target per language family (exclusive with --lang / --headline)")
    ap.add_argument("--headline", action="store_true", help="sweep only the headline runtime per language family: " + ", ".join(HEADLINE_LANGS) + " (exclusive with --lang / --all; with --record requires --merge)")
    ap.add_argument("--select", action="store_true", help="print the targets this invocation would run (and why, for the Full sweep default) and exit without running anything")
    ap.add_argument("--min-digits", type=int, default=3)
    ap.add_argument("--max-digits", type=int, default=48)
    ap.add_argument("--low-until", type=int, default=20, help="last digit of the trimmed low tier (default 20)")
    ap.add_argument("--low-per-bucket", type=int, default=10, help="vectors per digit in the low tier (default 10)")
    ap.add_argument("--trim", type=int, default=1, help="fastest AND slowest vectors dropped from low-tier bucket statistics (default 1)")
    ap.add_argument("--mid-until", type=int, default=35, help="last digit of the mid tier (default 35)")
    ap.add_argument("--mid-per-bucket", type=int, default=5, help="vectors per digit in the mid tier (default 5)")
    ap.add_argument("--per-bucket", type=int, default=5, help="vectors per digit above the mid tier (default 5)")
    ap.add_argument("--timeout", type=float, default=None, help=f"seconds per vector (default {FULL_TIMEOUT:g}; {QUICK_TIMEOUT:g} in quick mode; with --merge the recorded timeout is reused)")
    ap.add_argument("--warmup-passes", type=int, default=2)
    ap.add_argument("--record", action="store_true", help="write metrics/sweep.json (metrics/sweep-quick.json in quick mode)")
    ap.add_argument("--note", metavar="TEXT")
    ap.add_argument("--start-digits", type=int, default=MAX_START_DIGITS, help=f"max mode: first digit count of the climb (default {MAX_START_DIGITS})")
    ap.add_argument("--ceiling", type=int, default=MAX_CEILING, help=f"max mode: highest digit count attempted (default {MAX_CEILING})")
    ap.add_argument("--mem-limit-mb", type=float, default=None, help="max mode: kill a solver above this RSS and count the vector as oom-cap (default: total RAM minus 4 GB)")
    ap.add_argument("--list", action="store_true", help="list registered targets with availability (and why not) and exit")
    ap.add_argument("--skip-missing", action="store_true",
                    help="when targets are not named with --lang, skip unavailable targets with a one-line reason instead of failing")
    args = ap.parse_args()

    if args.list:
        rc = list_targets(load_languages())
        names, summary = select_targets(load_languages(), "full", skip_missing=args.skip_missing)
        print("full sweep default: " + ", ".join(names))
        print("quick sweep default: " + ", ".join(n for n, s_ in load_languages().items() if s_.get("cmd")))
        return rc

    mode = "quick" if args.quick else args.mode
    if mode == "max":
        return main_max(args, ap)
    if args.all and (args.lang or args.headline):
        ap.error("--all is mutually exclusive with --lang and --headline")
    if args.headline:
        if args.lang:
            ap.error("--headline and --lang are mutually exclusive (--headline = " + ", ".join(HEADLINE_LANGS) + ")")
        if args.record and not args.merge:
            ap.error("--headline --record would replace the recorded sweep file with only the headline targets; add --merge to refresh just those entries in place")
    out_path = QUICK_OUT if mode == "quick" else SWEEP_OUT
    vectors_out = QUICK_VECTORS_OUT if mode == "quick" else VECTORS_OUT
    langs = load_languages()
    existing: dict | None = None

    if args.merge:
        try:
            existing = json.loads(out_path.read_text())
        except (OSError, ValueError) as e:
            ap.error(f"--merge needs an existing {out_path.relative_to(ROOT)} ({e})")
        if args.seeds or args.seed != "rotate" or args.seed_count is not None:
            ap.error("--merge reuses the recorded seeds; do not pass --seed / --seeds / --seed-count")
        doc_mode = existing.get("mode", "full")
        if doc_mode != mode:
            ap.error(f"{out_path.relative_to(ROOT)} is a {doc_mode!r} sweep, not {mode!r}")
        if args.timeout is not None and args.timeout != existing.get("timeout_s"):
            ap.error(f"--merge keeps the recorded timeout ({existing.get('timeout_s')} s) so timings stay comparable; drop --timeout")
        seeds = [int(x) for x in existing["seeds"]]
        seed, seed_mode = existing.get("seed", seeds[0]), existing.get("seed_mode", "multi-fixed")
        tiers, vectors = existing["tiers"], existing["vectors"]
        args.timeout = float(existing["timeout_s"])
        args.min_digits, args.max_digits = existing.get("min_digits", 3), existing.get("max_digits", 48)
        warmup = warmup_vectors(seeds[0], {int(v["n"]) for v in vectors})
        names, _summary = select_targets(langs, mode, lang=args.lang, headline=args.headline, all_=args.all,
                                         merge=True, existing=existing)
        if not names:
            print(f"nothing to merge: every registered language is already in {out_path.relative_to(ROOT)} (pass --lang NAME to refresh one)")
            return 0
    else:
        if args.timeout is None:
            args.timeout = QUICK_TIMEOUT if mode == "quick" else FULL_TIMEOUT
        seed_count = args.seed_count if args.seed_count is not None else (QUICK_SEED_COUNT if mode == "quick" else DEFAULT_SEED_COUNT)
        if args.seeds:
            seeds = [int(x) for x in args.seeds.split(",") if x.strip()]
            if not seeds or len(set(seeds)) != len(seeds):
                ap.error("--seeds needs distinct integers, e.g. --seeds 111,222,333")
            seed_mode = "multi-fixed" if len(seeds) > 1 else "fixed"
        elif args.seed == "rotate":
            seeds, seed_mode = rotate_seeds(max(1, seed_count), previous_seeds(out_path)), "multi-rotated"
        elif args.seed == "random":
            seeds, seed_mode = rotate_seeds(max(1, seed_count), set()), "random"
        else:
            seeds, seed_mode = [int(args.seed)], "fixed"
        seed = seeds[0]
        if mode == "quick":
            tiers = quick_tiers()
            args.min_digits, args.max_digits = QUICK_DIGITS[0], QUICK_DIGITS[-1]
        else:
            tiers = make_tiers(args.min_digits, args.max_digits, args.low_until, args.low_per_bucket, args.mid_until, args.mid_per_bucket, args.per_bucket, args.trim)
        vectors, warmup = generate(seeds, tiers)
        names, summary = select_targets(langs, mode, lang=args.lang, headline=args.headline, all_=args.all,
                                        skip_missing=args.skip_missing)

    if args.select:
        if not args.merge and summary:
            print(summary)
        kind = ("merge" if args.merge else ("quick" if mode == "quick" else "full")) + (" --all" if args.all else "") + (" --headline" if args.headline else "")
        print(f"{kind} selection ({len(names)}): " + ", ".join(names))
        return 0

    unknown = [n for n in names if n not in langs or not langs[n].get("cmd")]
    if unknown:
        print(f"unknown or CLI-less language(s): {', '.join(unknown)}", file=sys.stderr)
        return 2
    rc = check_available(names, langs, explicit=bool(args.lang), skip_missing=args.skip_missing)
    if isinstance(rc, int):
        return rc
    names = rc
    if not names:
        print("no languages to sweep", file=sys.stderr)
        return 2

    anchors = sorted({t["from"] for t in tiers}) if mode == "quick" else None
    ladder = f"anchors {', '.join(map(str, anchors))}d x{tiers[0]['per_digit']}" if anchors else ", ".join(f"{t['from']}-{t['to']}d x{t['per_digit']}" + (f" (trim {t['trim']}+{t['trim']})" if t["trim"] else "") for t in tiers)
    if not args.merge and summary:
        print(summary, flush=True)
    print(f"[{mode}{' merge' if args.merge else ''}] seeds {seeds} ({seed_mode}): {len(vectors)} vectors, {ladder}, cutoff {args.timeout:g}s, warm-up {len(warmup)} vectors", flush=True)

    default_ladder = mode == "quick" or (args.min_digits, args.max_digits, tiers) == (3, 48, DEFAULT_TIERS)
    if default_ladder and args.record and not args.merge:  # the checked-in ladder of the latest recorded sweep (replay: --seeds ...)
        vectors_out.write_text(json.dumps({
            "schema_version": SCHEMA_VERSION, "mode": mode, "seed": seed, "seeds": seeds, "seed_mode": seed_mode, "balance": BALANCE, "tiers": tiers,
            **({"anchor_digits": anchors} if anchors else {}),
            "min_digits": args.min_digits, "max_digits": args.max_digits,
            "description": ("Quick bench ladder" if mode == "quick" else "N-digit sweep ladder") + " of the latest recorded run (core/sweep.py): balanced semiprimes p*q, distinct odd primes, p < q <= 2p, drawn round-robin across 'seeds'. Replay with 'python3 core/sweep.py" + (" --quick" if mode == "quick" else "") + " --seeds <seeds>'.",
            "vectors": vectors,
        }, indent=1) + "\n")

    t_start = time.perf_counter()
    per_lang = {}
    for name in names:
        t0 = time.perf_counter()
        per_lang[name] = run_language(name, langs[name], vectors, warmup, tiers, args)
        per_lang[name]["sweep_wall_s"] = round(time.perf_counter() - t0, 1)
    total_s = time.perf_counter() - t_start

    shown = anchors if anchors else list(range(args.min_digits, args.max_digits + 1))
    print("\nsummary (median inner ms per digit bucket):")
    print(f"{'digits':>6} " + " ".join(f"{n:>14}" for n in names))
    for d in shown:
        cells = []
        for n in names:
            b = next((b for b in per_lang[n]["buckets"] if b["digits"] == d), None)
            cells.append(f"{b['elapsed_ms']['median']:>8.3f} ({b['solved']}/{b['total']})" if b and b.get("elapsed_ms") else f"{(b or {}).get('status', '-'):>14}")
        print(f"{d:>6} " + " ".join(f"{c:>14}" for c in cells))
    for n in names:
        print(f"  {n}: max digits solved under {args.timeout:g}s = {per_lang[n]['max_digits_solved']}, cutoff = {per_lang[n]['cutoff_digits']}, wall {per_lang[n]['sweep_wall_s']} s")
    print(f"total sweep wall time: {total_s:.1f} s for {len(names)} target(s)")

    if args.record:
        now = _dt.datetime.now(_dt.timezone.utc).isoformat(timespec="seconds")
        warmup_doc = {"passes": args.warmup_passes, "digits": list(WARMUP_DIGITS), "per_digit": WARMUP_PER_DIGIT, "plan": [[d, c] for d, c in WARMUP_PLAN]}
        if args.merge:
            assert existing is not None
            order = [n for n in langs if n in existing["languages"] or n in per_lang]
            order += [n for n in existing["languages"] if n not in order]
            merged = {n: per_lang[n] if n in per_lang else existing["languages"][n] for n in order}
            note = args.note or ((existing.get("note") or "").rstrip() + f" | merged {', '.join(names)} @ {now[:10]}").lstrip(" |")
            doc = {**existing, "mode": mode, "recorded_at": now, "git_commit": _git("rev-parse", "HEAD"), "spec_version": _spec_version(), "note": note,
                   "machine": _machine_info(), "warmup": warmup_doc, "languages": merged,
                   "merges": [*existing.get("merges", []), {"at": now, "languages": names, "git_commit": _git("rev-parse", "HEAD")}]}
        else:
            doc = {
                "schema_version": SCHEMA_VERSION,
                "id": _dt.datetime.now().strftime("%Y%m%dT%H%M%S") + "-" + uuid.uuid4().hex[:6],
                "recorded_at": now,
                "git_commit": _git("rev-parse", "HEAD"),
                "spec_version": _spec_version(),
                "note": args.note,
                "machine": _machine_info(),
                "mode": mode,
                **({"anchor_digits": anchors} if anchors else {}),
                "seed": seed, "seeds": seeds, "seed_mode": seed_mode, "default_seed": seeds == [DEFAULT_SEED],
                "timeout_s": args.timeout, "min_digits": args.min_digits, "max_digits": args.max_digits,
                "tiers": tiers, "balance": BALANCE,
                "warmup": warmup_doc,
                "total_wall_s": round(total_s, 1),
                "vectors": [{k: v[k] for k in ("id", "digits", "seed", "n", "p", "q")} for v in vectors],
                "languages": per_lang,
            }
        tmp = out_path.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(doc, indent=1) + "\n")
        os.replace(tmp, out_path)
        print(f"recorded sweep {doc['id']} -> {out_path.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
