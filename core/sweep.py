#!/usr/bin/env python3
"""Warm N-digit sweep & Max test: Full (3-55d across all targets with repeats) and Max (50d+ per family).

For Full mode, every digit count from --min-digits (3) to --max-digits (55) generates balanced semiprimes
N = p*q (distinct odd primes, p < q <= 2p — RSA-like balance), tiered by size:

  3d-20d   10 per digit; bucket statistics TRIM the single fastest and single slowest vector (middle 8), so
           lucky/unlucky smoothness outliers do not distort the curve (all 10 raw results are kept)
  21d-35d   5 per digit, no trimming
  36d-48d   5 per digit, no trimming (40 s per-vector timeout; all 33 targets run full --repeats)
  49d-55d   3 per digit, no trimming (120 s per-vector timeout; 29 fast targets run full --repeats, while
           targets flagged "slow": true in core/langs.json — the 4 CPython builds — run 1 repeat; reduced-repeat
           cells are recorded in metrics/sweep.json and omit 95% confidence intervals)

Seeds: every run draws DEFAULT_SEED_COUNT (5) fresh rotated seeds (secrets.randbelow(10**8), distinct from each
other and from the seeds of the previous metrics/sweep.json). Each digit bucket is generated round-robin across the
seeds (3d-20d x10 = 2 vectors per seed, 21d-48d x5 = 1 vector per seed; N de-duplicated across all seeds), so the
ladder averages several seeds. All languages still see the exact same combined vector set (strictly apples to
apples), and the recorded `seeds` list replays it exactly (--seeds a,b,c,d,e).

Each language's CLI is started ONCE per repeat in warm batch mode (core/spec/cli.md, `--batch`), warmed up with a
throw-away pass of other semiprimes (discarded), and then timed with no per-vector process or JIT start-up.
Repeated runs (--repeats N, default 3) interleave targets by rotating the target order on each repeat to reduce
thermal/host drift, and report per-bucket median, mean, stdev, min/max, and Student's t 95% CI alongside raw
per-repeat values.

Per-run OS metrics: alongside inner elapsed_ms (primary) and wall_ms (sanity check), the harness captures:
  - Per-vector deltas from /proc/<pid>/{stat,status} in warm batch mode: user_cpu_ms, sys_cpu_ms, cpu_ms,
    cpu_util ((user+sys)/wall), rss_mb, peak_rss_mb (VmHWM), minor/major page faults, voluntary/involuntary
    context switches.
  - Whole-process exact kernel rusage from os.wait4() on batch process exit (microsecond ru_utime/ru_stime,
    ru_maxrss, ru_minflt/ru_majflt, ru_nvcsw/ru_nivcsw, exit_code).
  - In Max mode (fresh process per vector), os.wait4() gives exact per-vector rusage for every vector.
  All 33 registered targets invoke their runtime or native binary directly without wrapper shells, so os.wait4()
  on the direct child captures the solver process (and any waited descendants under standard RUSAGE_CHILDREN).

A vector that takes longer than its tier's timeout (--timeout = 40 s for 3-48d, --top-timeout = 120 s for 49-55d) is marked `timeout`: its process is killed and discarded,
and a fresh one is started and re-warmed for the rest of that digit bucket. As soon as a **majority** of a bucket
has timed out (timeouts > per_digit // 2, e.g. the 3rd of 5) the bucket stops immediately: its remaining vectors and
all higher buckets are `skipped`. Max digits solved is the highest bucket where a majority of vectors passed under
the timeout. Languages run strictly one after another (never two runtimes in parallel on the same CPU).

Vectors finishing in under STABLE_MS (5 ms) are re-run twice more in the same warm process; the median of the
three runs (by elapsed_ms) is recorded so tiny-N timings are free of single-shot GC / scheduler jitter.

Modes (--mode full|max):
  full   (default) all 33 registered targets on the 3-55d ladder -> metrics/sweep.json + core/vectors/sweep.json
  max    highest digit count per language family within 60 s inner time -> metrics/sweep-max.json

--merge (full mode): load the existing metrics/sweep.json and run ONLY the selected --lang target(s) (default:
registered languages missing from the file) on its exact recorded seeds / vectors / tiers / timeout, then update or
insert those entries in `languages` (core/langs.json order) and write the file back.

Target selection:
  Full sweep (default mode) runs every registered target with a CLI (all 33 variants).
  --headline: shortcut for the targets flagged "headline": true in core/langs.json (one per language family).
  Max test (--mode max) picks ONE target per language family from the recorded Full sweep (metrics/sweep.json):
  the variant with the lowest geometric mean inner elapsed_ms over the >= 12-digit vectors solved by every member
  of that family (ties keep registry order; missing Full data falls back to headline then first target).

Examples:
  python3 core/sweep.py --select                           # show targets Full would run, then exit
  python3 core/sweep.py --record --repeats 3 --note "..."  # Full sweep (all 33 targets) -> metrics/sweep.json
  python3 core/sweep.py --lang c-gcc14 --max-digits 20 --repeats 2
  python3 core/sweep.py --merge --lang c-clang --record    # refresh one target on recorded Full vectors
  python3 core/sweep.py --mode max --select                # show Max target per family and scores
  python3 core/sweep.py --mode max --record --note "..."   # Max test -> metrics/sweep-max.json
"""

from __future__ import annotations

import argparse
import datetime as _dt
import json
import math
import os
import platform
import queue
import random
import select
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
from sweep_schema import compact_sweep, expand_sweep  # noqa: E402
from verify import check_available, list_targets  # noqa: E402

CORE = Path(__file__).resolve().parent
ROOT = CORE.parent
SWEEP_OUT = ROOT / "metrics" / "sweep.json"
VECTORS_OUT = CORE / "vectors" / "sweep.json"
MAX_OUT = ROOT / "metrics" / "sweep-max.json"
SCHEMA_VERSION = 2
DEFAULT_SEED = 20261217  # the legacy single-seed ladder (--seed 20261217)
DEFAULT_SEED_COUNT = 5
DEFAULT_REPEATS = 3
SEED_SPACE = 10**8
STAGES = ("guards", "factor_base", "sieve", "gf2", "extract")
COUNTERS = ("B", "fb_size", "relations", "deps_tried", "partial_relations", "combined_relations", "polys")
DEFAULT_MAX_DIGITS = 55
TOP_TIER_TIMEOUT = 120.0
TOP_TIER_SLOW_REPEATS = 1
DEFAULT_TIERS = [
    {"from": 3, "to": 20, "per_digit": 10, "trim": 1},
    {"from": 21, "to": 35, "per_digit": 5, "trim": 0},
    {"from": 36, "to": 48, "per_digit": 5, "trim": 0},
    {"from": 49, "to": 55, "per_digit": 3, "trim": 0, "timeout_s": TOP_TIER_TIMEOUT, "slow_repeats": TOP_TIER_SLOW_REPEATS},
]
BALANCE = 2  # q / p <= BALANCE (RSA-like)
STABLE_MS = 5.0  # re-run tiny vectors this many times and take the median
STABLE_REPEATS = 3
# Warm-up plan (digits, vectors per digit): the 6-18d ladder warms the UInt64 path; one vector each at 24d and 28d
# reaches the BigInteger sieve hot loop so JIT runtimes compile / tier up before timing starts. Always discarded.
WARMUP_PLAN = ((6, 2), (8, 2), (10, 2), (12, 2), (14, 2), (16, 2), (18, 2), (24, 1), (28, 1))
WARMUP_DIGITS = tuple(d for d, _ in WARMUP_PLAN)
WARMUP_PER_DIGIT = 2  # of the 6-18d ladder (24d / 28d have 1)
FULL_TIMEOUT = 40.0
MAX_BUCKET_RESTARTS = 3  # process restarts (after a timeout / crash / failed re-warm-up) allowed per digit bucket
# Max test: climb past the Full sweep range with the best Full-sweep variant per family.
MAX_TIMEOUT = 60.0
MAX_SEED_COUNT = 3
MAX_PER_DIGIT = 3
MAX_START_DIGITS = 50
MAX_STEP = 2
MAX_CEILING = 90
# Threading dimension: this run is single-threaded (ST). A later multi-threaded (MT) run of the same target is stored
# beside it in metrics/sweep-max.json under the result key "<target>@mt" (the schema keeps both).
MAX_THREADING = "st"
MAX_THREADS = 1
MAX_MEM_RESERVE_MB = 4096  # kept free for the host daemon, dev servers and other processes on the box
MAX_MEM_GUARD_MB = 768  # machine-level guard: kill the solver when MemAvailable drops below this
MAX_V8_HEADROOM_MB = 1024  # Max mode: room left outside the V8 heap for native/external allocations

_CLK_TCK = os.sysconf("SC_CLK_TCK") if hasattr(os, "sysconf") else 100

# Two-sided Student's t critical values for 95% confidence (alpha = 0.05, p = 0.975), df = 1..30.
_T_CRIT_95 = {
    1: 12.7062, 2: 4.3027, 3: 3.1824, 4: 2.7764, 5: 2.5706,
    6: 2.4469, 7: 2.3646, 8: 2.3060, 9: 2.2622, 10: 2.2281,
    11: 2.2010, 12: 2.1788, 13: 2.1604, 14: 2.1448, 15: 2.1314,
    16: 2.1199, 17: 2.1098, 18: 2.1009, 19: 2.0930, 20: 2.0860,
    21: 2.0796, 22: 2.0739, 23: 2.0687, 24: 2.0639, 25: 2.0595,
    26: 2.0555, 27: 2.0518, 28: 2.0484, 29: 2.0452, 30: 2.0423,
}


def _t_crit_95(df: int) -> float:
    if df <= 0:
        return 0.0
    if df in _T_CRIT_95:
        return _T_CRIT_95[df]
    # Smooth large-df approximation (Cornish-Fisher) down to z = 1.959964.
    return 1.959964 + 2.372 / df + 2.822 / (df * df)


def _mem_total_mb() -> float:
    try:
        for line in Path("/proc/meminfo").read_text().splitlines():
            if line.startswith("MemTotal:"):
                return int(line.split()[1]) / 1024.0
    except OSError:
        pass
    return 16384.0


def default_mem_limit_mb() -> float:
    """Default per-process RSS cap in Max mode: total RAM minus MAX_MEM_RESERVE_MB (at least 1024 MB)."""
    return round(max(1024.0, _mem_total_mb() - MAX_MEM_RESERVE_MB), 0)


def _os_pretty_name() -> str:
    try:
        for line in Path("/etc/os-release").read_text().splitlines():
            if line.startswith("PRETTY_NAME="):
                return line.split("=", 1)[1].strip().strip('"')
    except OSError:
        pass
    return f"{platform.system()} {platform.release()}".strip()


def _load_avg() -> list[float] | None:
    try:
        return [round(x, 2) for x in os.getloadavg()]
    except OSError:
        return None


def _environment_info(
    runtimes: dict[str, str | None],
    *,
    load_start: list[float] | None = None,
    load_end: list[float] | None = None,
    mode: str = "full",
    recorded_at: str | None = None,
) -> dict:
    """Full environment record embedded in metrics/sweep.json and metrics/sweep-max.json."""
    u = platform.uname()
    return {
        "cpu_model": _cpu_model(),
        "cpu_cores": os.cpu_count(),
        "ram_mb": round(_mem_total_mb(), 1),
        "kernel": f"{u.release} {u.version}".strip(),
        "os": _os_pretty_name(),
        "arch": u.machine,
        "hostname": u.node,
        "git_commit": _git("rev-parse", "HEAD"),
        "recorded_at": recorded_at or _dt.datetime.now(_dt.timezone.utc).isoformat(timespec="seconds"),
        "load_avg_start": load_start,
        "load_avg_end": load_end,
        "timing_method": {
            "primary": "in-process monotonic elapsed_ms around factor(N)",
            "wall": "harness time.perf_counter() round-trip around batch IPC",
            "cpu_and_memory": (
                "per-vector /proc/<pid>/{stat,status} deltas (10 ms tick utime/stime, VmRSS, VmHWM, page faults, "
                "context switches) plus whole-process os.wait4() rusage (microsecond ru_utime/ru_stime, ru_maxrss, "
                "faults, csw) on batch exit"
                if mode == "full"
                else "per-vector fresh-process os.wait4() rusage (microsecond ru_utime/ru_stime, ru_maxrss, "
                     "faults, csw) plus 250 ms /proc/<pid> RSS polling guard"
            ),
            "process_tree": (
                "direct child exec (all 33 registered targets invoke their runtime/binary directly without wrapper "
                "shells); os.wait4() captures direct child and waited descendants (RUSAGE_CHILDREN semantics)"
            ),
        },
        "runtimes": {k: v for k, v in runtimes.items()},
    }


HEADLINE_LANGS = tuple(registry.headline_targets(registry.load_languages(discover=False)))


def max_selection(langs: dict, full_path: Path = SWEEP_OUT, available: set[str] | None = None) -> list[dict]:
    """Max test targets: per family, the fastest variant on the recorded Full sweep (metrics/sweep.json).

    Same scoring as registry.best_per_family (geometric mean inner elapsed_ms over the >= 12-digit vectors every
    variant of the family solved; ties keep registry order), read from the Full sweep. Each entry also carries
    `scores`: {variant: geomean ms} for every scored variant of the family, fastest first."""
    picks = registry.best_per_family(langs, full_path, available)
    doc = None
    try:
        doc = expand_sweep(json.loads(Path(full_path).read_text()))
    except (OSError, ValueError):
        doc = None
    fams = registry.families(registry._langs_of(langs))
    scores = registry.sweep_scores(doc, fams)
    src = Path(full_path).name
    for p in picks:
        members = fams.get(p["family"], [])
        p["scores"] = {n: round(scores[n], 6) for n in sorted((m for m in members if m in scores), key=lambda m: scores[m])}
        if doc is None and p["reason"] in ("headline fallback", "first target fallback"):
            p["reason"] += f" ({src} missing)"
    return picks


def select_targets(langs: dict, mode: str, *, lang: list[str] | None = None, headline: bool = False, all_: bool = False,
                   merge: bool = False, existing: dict | None = None, skip_missing: bool = False,
                   full_path=SWEEP_OUT) -> tuple[list[str], str | None]:
    """Targets a sweep run selects, and an optional one-line summary.

    --lang: exactly those. --headline: headline targets. --all: every registered target with a CLI.
    --merge without any of those: registered targets missing from the existing file.
    Full default: every registered target with a CLI (all variants).
    Max default: the best target per language family from metrics/sweep.json (registry.best_per_family)."""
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
    if mode == "full":
        return every, None
    available = None
    if skip_missing:
        available = {n for n in every if registry.is_target_available(langs[n], ROOT)[0]}
    picks = max_selection(langs, full_path, available)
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
    src = Path(full_path).name if full_path else "sweep.json"
    return names, f"[max] best target per language family (from {src}): " + "; ".join(parts)


def interleaved_order(names: list[str], repeats: int) -> list[list[str]]:
    """Rotated target order per repeat so every target runs early, middle, and late across repeats."""
    if not names or repeats <= 1:
        return [list(names)] * max(1, repeats)
    n = len(names)
    orders: list[list[str]] = []
    for r in range(repeats):
        shift = (r * n // repeats) % n
        orders.append(names[shift:] + names[:shift])
    return orders


# --- vector generation ---------------------------------------------------------------------------
_MR_BASES = (2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37, 41)  # deterministic far beyond 10^16


def is_prime(n: int) -> bool:
    if n < 2:
        return False
    for p in _MR_BASES:
        if n == p:
            return True
        if n % p == 0:
            return False
    d, s = n - 1, 0
    while d % 2 == 0:
        d //= 2
        s += 1
    for a in _MR_BASES:
        x = pow(a, d, n)
        if x == 1 or x == n - 1:
            continue
        for _ in range(s - 1):
            x = pow(x, 2, n)
            if x == n - 1:
                break
        else:
            return False
    return True


def next_prime(n: int, limit: int) -> int | None:
    cand = n | 1
    while cand <= limit:
        if is_prime(cand):
            return cand
        cand += 2
    return None


def balanced_semiprime(rng: random.Random, digits: int, taken: set[int]) -> tuple[int, int, int]:
    """Random N = p*q of exact decimal length 'digits' with distinct odd primes p < q <= BALANCE*p."""
    lo, hi = 10 ** (digits - 1), 10**digits - 1
    p_lo = max(3, math.isqrt((lo + BALANCE - 1) // BALANCE))
    p_hi = math.isqrt(hi)
    for _ in range(10_000):
        p = next_prime(rng.randint(p_lo, p_hi), p_hi)
        if p is None:
            continue
        q_lo = max(p + 2, (lo + p - 1) // p)
        q_hi = min(BALANCE * p, hi // p)
        if q_lo > q_hi:
            continue
        q = next_prime(rng.randint(q_lo, q_hi), q_hi)
        if q is not None and p * q not in taken:
            taken.add(p * q)
            return p * q, p, q
    raise RuntimeError(f"could not draw balanced {digits}-digit semiprime")


def make_tiers(
    min_d: int, max_d: int,
    low_until: int, low_n: int,
    mid_until: int, mid_n: int,
    high_n: int, trim: int,
    *,
    high_until: int = 48,
    top_n: int = 3,
    top_timeout: float | None = TOP_TIER_TIMEOUT,
    top_slow_repeats: int | None = TOP_TIER_SLOW_REPEATS,
) -> list[dict]:
    tiers = []
    for a, b, n, t in ((min_d, min(max_d, low_until), low_n, trim),
                       (max(min_d, low_until + 1), min(max_d, mid_until), mid_n, 0),
                       (max(min_d, mid_until + 1), min(max_d, high_until), high_n, 0)):
        if a <= b:
            tiers.append({"from": a, "to": b, "per_digit": n, "trim": t})
    a, b = max(min_d, high_until + 1), max_d
    if a <= b:
        top: dict = {"from": a, "to": b, "per_digit": top_n, "trim": 0}
        if top_timeout is not None:
            top["timeout_s"] = float(top_timeout)
        if top_slow_repeats is not None:
            top["slow_repeats"] = int(top_slow_repeats)
        tiers.append(top)
    return tiers


def tier_of(tiers: list[dict], d: int) -> dict:
    return next(t for t in tiers if t["from"] <= d <= t["to"])


def tier_timeout(tiers: list[dict], d: int, default_timeout: float) -> float:
    """Per-vector timeout (seconds) for digit count d: tier override if set, else default_timeout."""
    t = tier_of(tiers, d)
    return float(t["timeout_s"]) if t.get("timeout_s") is not None else float(default_timeout)


def repeats_for_tier(tier: dict, lang: dict, total_repeats: int) -> int:
    """How many repeats 'lang' runs in 'tier' (capped by tier slow_repeats / max_repeats)."""
    cap = total_repeats
    if tier.get("max_repeats") is not None:
        cap = min(cap, int(tier["max_repeats"]))
    if lang.get("slow") and tier.get("slow_repeats") is not None:
        cap = min(cap, int(tier["slow_repeats"]))
    return max(1, cap)


def previous_seeds(path: Path = SWEEP_OUT) -> set[int]:
    try:
        doc = json.loads(path.read_text())
        out = {int(s) for s in (doc.get("seeds") or [])}
        if doc.get("seed") is not None:
            out.add(int(doc["seed"]))
        return out
    except (OSError, ValueError, TypeError):
        return set()


def rotate_seeds(count: int, avoid: set[int]) -> list[int]:
    seeds: list[int] = []
    while len(seeds) < count:
        s = secrets.randbelow(SEED_SPACE - 1) + 1
        if s not in avoid and s not in seeds:
            seeds.append(s)
    return seeds


def generate(seeds: list[int], tiers: list[dict]):
    """Generate the timed ladder round-robin across 'seeds' plus a separate warm-up ladder (from seeds[0])."""
    rngs = [random.Random(s) for s in seeds]
    taken: set[int] = set()
    vectors: list[dict] = []
    for t in tiers:
        for d in range(t["from"], t["to"] + 1):
            for i in range(t["per_digit"]):
                si = i % len(seeds)
                n, p, q = balanced_semiprime(rngs[si], d, taken)
                vectors.append({"id": f"{d}d-{i + 1}", "digits": d, "seed": seeds[si], "n": str(n), "p": str(p), "q": str(q)})
    return vectors, warmup_vectors(seeds[0], taken)


def warmup_vectors(seed: int, taken: set[int]) -> list[dict]:
    """Deterministic throw-away semiprimes (disjoint from 'taken') covering the UInt64 and BigInteger sieve paths."""
    rng = random.Random(seed ^ 0x5A5A5A5A)
    warmup = []
    for d, count in WARMUP_PLAN:
        for i in range(count):
            n, p, q = balanced_semiprime(rng, d, taken)
            warmup.append({"id": f"warm-{d}d-{i + 1}", "digits": d, "n": str(n), "p": str(p), "q": str(q)})
    return warmup


# --- Linux /proc + os.wait4 process metrics ------------------------------------------------------
def _read_proc_metrics(pid: int) -> dict | None:
    """Snapshot CPU ticks, RSS/HWM, page faults, and context switches from /proc/<pid>/{stat,status}."""
    try:
        stat_text = Path(f"/proc/{pid}/stat").read_text()
        rparen = stat_text.rindex(")")
        fields = stat_text[rparen + 2:].split()
        minflt = int(fields[7]) + int(fields[8])
        majflt = int(fields[9]) + int(fields[10])
        utime = int(fields[11]) + int(fields[13])
        stime = int(fields[12]) + int(fields[14])
    except (OSError, ValueError, IndexError):
        return None
    rss_mb = 0.0
    peak_rss_mb = 0.0
    nvcsw = 0
    nivcsw = 0
    try:
        for line in Path(f"/proc/{pid}/status").read_text().splitlines():
            if line.startswith("VmRSS:"):
                rss_mb = int(line.split()[1]) / 1024.0
            elif line.startswith("VmHWM:"):
                peak_rss_mb = int(line.split()[1]) / 1024.0
            elif line.startswith("voluntary_ctxt_switches:"):
                nvcsw = int(line.split()[1])
            elif line.startswith("nonvoluntary_ctxt_switches:"):
                nivcsw = int(line.split()[1])
    except (OSError, ValueError, IndexError):
        pass
    return {
        "utime": utime,
        "stime": stime,
        "minflt": minflt,
        "majflt": majflt,
        "rss_mb": rss_mb,
        "peak_rss_mb": peak_rss_mb,
        "nvcsw": nvcsw,
        "nivcsw": nivcsw,
    }


def _diff_proc_metrics(before: dict | None, after: dict | None, wall_ms: float) -> dict:
    if before is None or after is None:
        return {}
    user_ms = round(max(0.0, (after["utime"] - before["utime"]) * 1000.0 / _CLK_TCK), 3)
    sys_ms = round(max(0.0, (after["stime"] - before["stime"]) * 1000.0 / _CLK_TCK), 3)
    cpu_ms = round(user_ms + sys_ms, 3)
    cpu_util = round(cpu_ms / wall_ms, 4) if wall_ms > 0 else None
    return {
        "user_cpu_ms": user_ms,
        "sys_cpu_ms": sys_ms,
        "cpu_ms": cpu_ms,
        "cpu_util": cpu_util,
        "rss_mb": round(after["rss_mb"], 3),
        "peak_rss_mb": round(after["peak_rss_mb"], 3),
        "minflt": max(0, after["minflt"] - before["minflt"]),
        "majflt": max(0, after["majflt"] - before["majflt"]),
        "nvcsw": max(0, after["nvcsw"] - before["nvcsw"]),
        "nivcsw": max(0, after["nivcsw"] - before["nivcsw"]),
    }


def _rusage_dict(ru, exit_code: int | None, wall_ms: float | None = None) -> dict:
    user_ms = round(ru.ru_utime * 1000.0, 3)
    sys_ms = round(ru.ru_stime * 1000.0, 3)
    cpu_ms = round(user_ms + sys_ms, 3)
    out = {
        "exit_code": exit_code,
        "user_cpu_ms": user_ms,
        "sys_cpu_ms": sys_ms,
        "cpu_ms": cpu_ms,
        "peak_rss_mb": round(ru.ru_maxrss / 1024.0, 3),  # Linux ru_maxrss is KiB
        "minflt": int(ru.ru_minflt),
        "majflt": int(ru.ru_majflt),
        "nvcsw": int(ru.ru_nvcsw),
        "nivcsw": int(ru.ru_nivcsw),
    }
    if wall_ms is not None and wall_ms > 0:
        out["wall_ms"] = round(wall_ms, 3)
        out["cpu_util"] = round(cpu_ms / wall_ms, 4)
    return out


def _sum_rusage(items: list[dict], wall_ms: float | None = None) -> dict | None:
    valid = [x for x in items if x]
    if not valid:
        return None
    user_ms = round(sum(x["user_cpu_ms"] for x in valid), 3)
    sys_ms = round(sum(x["sys_cpu_ms"] for x in valid), 3)
    cpu_ms = round(user_ms + sys_ms, 3)
    out = {
        "processes": len(valid),
        "exit_code": valid[-1].get("exit_code"),
        "user_cpu_ms": user_ms,
        "sys_cpu_ms": sys_ms,
        "cpu_ms": cpu_ms,
        "peak_rss_mb": round(max(x["peak_rss_mb"] for x in valid), 3),
        "minflt": sum(x["minflt"] for x in valid),
        "majflt": sum(x["majflt"] for x in valid),
        "nvcsw": sum(x["nvcsw"] for x in valid),
        "nivcsw": sum(x["nivcsw"] for x in valid),
    }
    if wall_ms is not None and wall_ms > 0:
        out["wall_ms"] = round(wall_ms, 3)
        out["cpu_util"] = round(cpu_ms / wall_ms, 4)
    return out


# --- warm batch runner ---------------------------------------------------------------------------
class BatchProcess:
    """One long-lived `<cmd> --batch` process: write one N, read one JSON line (with a deadline)."""

    def __init__(self, lang: dict):
        env = dict(os.environ, **lang.get("env", {}))
        self.proc = subprocess.Popen(
            [*lang["cmd"], "--batch"], cwd=ROOT / lang["cwd"], env=env, text=True, bufsize=1,
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
        )
        self.lines: queue.Queue = queue.Queue()
        self.last_proc_delta: dict = {}
        self.rusage: dict | None = None
        self._reaped = False
        self._started_at = time.perf_counter()
        threading.Thread(target=self._pump, daemon=True).start()

    def _pump(self) -> None:
        assert self.proc.stdout is not None
        for line in self.proc.stdout:
            self.lines.put(line)
        self.lines.put(None)

    def alive(self) -> bool:
        """False once this process was killed by close() (never reaps itself, so wait4 rusage is kept)."""
        return not self._reaped and not getattr(self, "_closed", False)

    def _write_line(self, n: str, timeout: float) -> str | None:
        """Write one request. Returns None on success, 'timeout' if the write blocked past the deadline
        (child not reading stdin), or 'crash' if the pipe is broken / closed."""
        fd = self.proc.stdin.fileno()
        view = memoryview((n + "\n").encode())
        deadline = time.perf_counter() + timeout
        was_blocking = os.get_blocking(fd)
        try:
            os.set_blocking(fd, False)
            while view:
                try:
                    written = os.write(fd, view)
                    view = view[written:]
                except BlockingIOError:
                    remaining = deadline - time.perf_counter()
                    if remaining <= 0:
                        return "timeout"
                    select.select([], [fd], [], min(remaining, 0.5))
            return None
        except (BrokenPipeError, OSError, ValueError):
            return "crash"
        finally:
            try:
                os.set_blocking(fd, was_blocking)
            except (OSError, ValueError):
                pass

    def ask(self, n: str, timeout: float):
        """(parsed JSON | None, round_trip_ms, failure) where failure is None, 'timeout' or 'crash'.

        Every ask is bounded by 'timeout' seconds, including the stdin write; a timeout always kills the child."""
        if not self.alive():
            self.last_proc_delta = {}
            return None, 0.0, "crash"  # already killed (e.g. a failed warm-up): never touch its closed pipes
        before = _read_proc_metrics(self.proc.pid)
        start = time.perf_counter()
        try:
            assert self.proc.stdin is not None
            wfail = self._write_line(n, timeout)
            if wfail == "timeout":
                raise queue.Empty
            if wfail == "crash":
                raise BrokenPipeError
            remaining = max(0.0, timeout - (time.perf_counter() - start))
            line = self.lines.get(timeout=remaining)
        except queue.Empty:
            self.last_proc_delta = {}
            self.close(graceful=False)  # discard the child: it may still be computing and its late answer must never be read
            return None, timeout * 1000, "timeout"
        except (BrokenPipeError, OSError, ValueError):
            wall_ms = (time.perf_counter() - start) * 1000
            self.last_proc_delta = {}
            return None, wall_ms, "crash"
        wall_ms = (time.perf_counter() - start) * 1000
        after = _read_proc_metrics(self.proc.pid)
        self.last_proc_delta = _diff_proc_metrics(before, after, wall_ms)
        if line is None:
            return None, wall_ms, "crash"
        try:
            return json.loads(line), wall_ms, None
        except ValueError:
            return None, wall_ms, "crash"

    def close(self, graceful: bool = False) -> dict | None:
        """Close stdin (if graceful) or kill, then reap via os.wait4() to capture exact kernel rusage."""
        if self._reaped:
            self._closed = True
            return self.rusage
        self._closed = not graceful
        pid = self.proc.pid
        pre_close = _read_proc_metrics(pid)
        try:
            if self.proc.stdin and not self.proc.stdin.closed:
                self.proc.stdin.close()
        except Exception:
            pass
        status = None
        ru = None
        if graceful:
            deadline = time.perf_counter() + 2.0
            while time.perf_counter() < deadline:
                try:
                    wpid, st, r = os.wait4(pid, os.WNOHANG)
                except ChildProcessError:
                    self._reaped = True
                    return self.rusage
                if wpid == pid:
                    status, ru = st, r
                    break
                time.sleep(0.01)
        if ru is None:
            try:
                self.proc.kill()
            except Exception:
                pass
            try:
                _, status, ru = os.wait4(pid, 0)
            except ChildProcessError:
                self._reaped = True
                return self.rusage
        self._reaped = True
        exit_code = os.waitstatus_to_exitcode(status) if status is not None else None
        self.proc.returncode = exit_code
        wall_ms = (time.perf_counter() - self._started_at) * 1000.0
        rd = _rusage_dict(ru, exit_code, wall_ms=wall_ms)
        if pre_close and pre_close.get("peak_rss_mb", 0.0) > 0:
            # Linux fork+exec floors wait4 ru_maxrss at the parent Python RSS; VmHWM is the true post-exec peak.
            rd["ru_maxrss_mb"] = rd["peak_rss_mb"]
            rd["peak_rss_mb"] = round(pre_close["peak_rss_mb"], 3)
        self.rusage = rd
        return self.rusage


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


def _start_warm(lang: dict, warmup: list[dict], args, *, label: str = "") -> BatchProcess | None:
    """Fresh batch process, JIT/interpreter warmed with throw-away semiprimes (results discarded).

    Every warm-up ask has the same per-vector timeout as a timed vector. On a warm-up timeout / crash the
    process is killed and discarded, the failure is logged, and None is returned (never a dead process)."""
    proc = BatchProcess(lang)
    for p_i in range(args.warmup_passes):
        for vec in warmup:
            _out, wall, failure = proc.ask(vec["n"], args.timeout)
            if failure:
                proc.close(graceful=False)
                print(f"  {label}warm-up {failure.upper()} on {vec['id']} (pass {p_i + 1}/{args.warmup_passes}, "
                      f"{wall / 1000:.1f}s, limit {args.timeout:g}s) - process killed and discarded", flush=True)
                return None
    return proc


def _median_run(runs: list[dict]) -> dict:
    """Pick the run whose elapsed_ms is the median of the list (odd length)."""
    ranked = sorted(runs, key=lambda r: r["elapsed_ms"])
    return ranked[len(ranked) // 2]


def _time_one(proc: BatchProcess, n: str, timeout: float) -> tuple[dict | None, float, str | None, dict]:
    """Ask once; on success with elapsed_ms < STABLE_MS, re-run to STABLE_REPEATS and keep the median run."""
    out, wall_ms, failure = proc.ask(n, timeout)
    delta = dict(proc.last_proc_delta)
    if failure or out is None or out.get("elapsed_ms") is None:
        return out, wall_ms, failure, delta
    if out["elapsed_ms"] >= STABLE_MS:
        return out, wall_ms, None, delta
    runs = [{"out": out, "wall_ms": wall_ms, "elapsed_ms": out["elapsed_ms"], "delta": delta}]
    for _ in range(STABLE_REPEATS - 1):
        o, w, f = proc.ask(n, timeout)
        d = dict(proc.last_proc_delta)
        if f or o is None or o.get("elapsed_ms") is None:
            break
        runs.append({"out": o, "wall_ms": w, "elapsed_ms": o["elapsed_ms"], "delta": d})
    if len(runs) == 1:
        return runs[0]["out"], runs[0]["wall_ms"], None, runs[0]["delta"]
    while len(runs) % 2 == 0:
        runs.append(runs[-1])
    pick = _median_run(runs)
    return pick["out"], pick["wall_ms"], None, pick["delta"]


def run_language(name: str, lang: dict, vectors: list[dict], warmup: list[dict], tiers: list[dict], args,
                 *, repeat_idx: int = 0, repeats: int = 1, order_index: int = 0) -> dict:
    """Warm up, then time every vector in order for one repeat.

    A vector over the timeout (or a crash) kills and discards the process and restarts + re-warms it for the rest of
    that digit bucket. As soon as a majority of the current bucket has timed out (timeouts > per_digit // 2) the rest
    of that bucket and all higher buckets are skipped. Every restart and every warm-up failure is logged. At most
    MAX_BUCKET_RESTARTS restarts are made per digit bucket; beyond that the rest of the bucket is marked failed
    (reason "restart limit") and the run moves on to the next bucket.
    """
    scheduled = [v for v in vectors if repeat_idx < repeats_for_tier(tier_of(tiers, v["digits"]), lang, repeats)]
    skipped_tiers = [t for t in tiers if repeat_idx >= repeats_for_tier(t, lang, repeats)]
    skip_note = (
        f" (skipping {', '.join(f'{t["from"]}-{t["to"]}d' for t in skipped_tiers)}: reduced repeats)"
        if skipped_tiers else ""
    )
    rep_tag = f" [repeat {repeat_idx + 1}/{repeats}]" if repeats > 1 else ""
    label = f"{name}{rep_tag}: "
    print(f"== {name}{rep_tag}: warm-up ({args.warmup_passes} x {len(warmup)} vectors) then {len(scheduled)} timed vectors{skip_note} ==", flush=True)
    t0 = time.perf_counter()
    rusages: list[dict] = []
    results: list[dict] = []
    cutoff_digits = None
    first_timeout_digits = None
    proc: BatchProcess | None = None
    start_failures = 0
    while proc is None:
        proc = _start_warm(lang, warmup, args, label=label)
        if proc is None:
            start_failures += 1
            if start_failures > MAX_BUCKET_RESTARTS:
                print(f"  {label}initial warm-up failed {start_failures} times - target marked failed for this repeat", flush=True)
                for vec in scheduled:
                    results.append({"id": vec["id"], "digits": vec["digits"], "seed": vec.get("seed"),
                                    "status": "failed", "reason": "warm-up failed"})
                return _language_result(repeat_idx, order_index, t0, rusages, results, tiers, None)
            print(f"  {label}restart after failed initial warm-up ({start_failures}/{MAX_BUCKET_RESTARTS})", flush=True)
    bucket_timeouts: dict[int, int] = {}
    bucket_restarts: dict[int, int] = {}
    abandoned: set[int] = set()

    def restart_bounded(d: int, why: str) -> BatchProcess | None:
        """Restart + re-warm until ready or the bucket's restart budget is spent (then abandon the bucket)."""
        while True:
            bucket_restarts[d] = bucket_restarts.get(d, 0) + 1
            if bucket_restarts[d] > MAX_BUCKET_RESTARTS:
                abandoned.add(d)
                print(f"  {d:>2}d restart limit ({MAX_BUCKET_RESTARTS}) reached - rest of bucket marked failed, moving on", flush=True)
                return None
            fresh = _restart_warm(label, lang, warmup, args, why=why, attempt=bucket_restarts[d], digits=d)
            if fresh is not None:
                return fresh

    try:
        for vec in scheduled:
            d = vec["digits"]
            vec_timeout = tier_timeout(tiers, d, args.timeout)
            row = {"id": vec["id"], "digits": d, "seed": vec.get("seed")}
            if cutoff_digits is not None and d >= cutoff_digits:
                row.update(status="skipped", reason=f"cutoff at {cutoff_digits}d")
                results.append(row)
                continue
            if d in abandoned:
                row.update(status="failed", reason=f"restart limit ({MAX_BUCKET_RESTARTS}) reached in {d}d bucket")
                results.append(row)
                continue
            if proc is None or not proc.alive():
                if proc is not None:
                    proc = restart_bounded(d, f"before {vec['id']} (process not alive)")
                else:
                    # previous bucket ended without a live process (cutoff / restart limit): start one for this bucket
                    print(f"  {label}starting fresh process + warm-up for {vec['id']}", flush=True)
                    proc = _start_warm(lang, warmup, args, label=label)
                    while proc is None:
                        proc = restart_bounded(d, f"before {vec['id']} (warm-up failed)")
                        if proc is None and d in abandoned:
                            break
                if proc is None:
                    row.update(status="failed", reason=f"restart limit ({MAX_BUCKET_RESTARTS}) reached in {d}d bucket")
                    print(f"  {d:>2}d {vec['id']:<14} FAILED - restart limit ({MAX_BUCKET_RESTARTS}) reached", flush=True)
                    results.append(row)
                    continue
            out, wall_ms, failure, pdelta = _time_one(proc, vec["n"], vec_timeout)
            if failure:
                if first_timeout_digits is None:
                    first_timeout_digits = d
                bucket_timeouts[d] = bucket_timeouts.get(d, 0) + 1
                row.update(status="timeout" if failure == "timeout" else "crash", wall_ms=round(wall_ms, 1))
                size = tier_of(tiers, d)["per_digit"]
                ru = proc.close(graceful=False)
                if ru:
                    rusages.append(ru)
                proc = None
                results.append(row)
                if bucket_timeouts[d] > size // 2:
                    cutoff_digits = d
                    print(f"  {d:>2}d {vec['id']:<14} {failure.upper()} (> {vec_timeout:g}s) - majority timeout ({bucket_timeouts[d]}/{size}), rest of bucket and higher buckets skipped", flush=True)
                    continue
                print(f"  {d:>2}d {vec['id']:<14} {failure.upper()} (> {vec_timeout:g}s) - continuing bucket ({bucket_timeouts[d]}/{size} timeouts)", flush=True)
                proc = restart_bounded(d, f"after {failure} on {vec['id']}")
                continue
            err = judge(vec, out)
            stats = out.get("stats") or {}
            row.update(
                status="ok" if err is None else "failed", error=err,
                elapsed_ms=out.get("elapsed_ms"), wall_ms=round(wall_ms, 6),
                **pdelta,
                stage_ms=stats.get("stage_ms"), counters=stats.get("counters"),
            )
            cpu_str = f"  cpu {pdelta['cpu_ms']:.0f}ms" if pdelta.get("cpu_ms") is not None else ""
            rss_str = f"  rss {pdelta['peak_rss_mb']:.1f}MB" if pdelta.get("peak_rss_mb") is not None else ""
            print(f"  {d:>2}d {vec['id']:<14} {row['status']:6} inner {out.get('elapsed_ms')} ms{cpu_str}{rss_str}", flush=True)
            results.append(row)
    finally:
        if proc is not None:
            ru = proc.close(graceful=True)
            if ru:
                rusages.append(ru)
    return _language_result(repeat_idx, order_index, t0, rusages, results, tiers, first_timeout_digits)


def _restart_warm(label: str, lang: dict, warmup: list[dict], args, *, why: str = "", attempt: int | None = None,
                  digits: int | None = None) -> BatchProcess | None:
    """Log and perform one restart + re-warm-up. Returns None if the re-warm-up failed (logged by _start_warm)."""
    where = f" ({digits}d bucket restart {attempt}/{MAX_BUCKET_RESTARTS})" if attempt is not None else ""
    print(f"  {label}restart {why}{where} - starting fresh process + warm-up", flush=True)
    t = time.perf_counter()
    proc = _start_warm(lang, warmup, args, label=label)
    if proc is not None:
        print(f"  {label}restart ready after {time.perf_counter() - t:.1f}s warm-up", flush=True)
    return proc


def _language_result(repeat_idx: int, order_index: int, t0: float, rusages: list[dict], results: list[dict],
                     tiers: list[dict], first_timeout_digits: int | None) -> dict:
    wall_s = round(time.perf_counter() - t0, 1)
    return {
        "repeat": repeat_idx,
        "order_index": order_index,
        "sweep_wall_s": wall_s,
        "rusage": _sum_rusage(rusages, wall_ms=wall_s * 1000.0),
        "vectors": results,
        "buckets": aggregate(results, tiers),
        **summarize(results, tiers),
        "first_timeout_digits": first_timeout_digits,
    }



def _spread(values: list[float], *, include_ci: bool = True) -> dict:
    n = len(values)
    mean = statistics.fmean(values)
    med = statistics.median(values)
    out: dict = {
        "n": n,
        "median": round(med, 6),
        "mean": round(mean, 6),
        "min": round(min(values), 6),
        "max": round(max(values), 6),
    }
    if n >= 2:
        sd = statistics.stdev(values)
        out["stdev"] = round(sd, 6)
        if include_ci:
            half = _t_crit_95(n - 1) * sd / math.sqrt(n)
            out["ci95_low"] = round(mean - half, 6)
            out["ci95_high"] = round(mean + half, 6)
            out["ci95_half"] = round(half, 6)
    return out


def _trim_rows(ok_rows: list[dict], trim: int) -> list[dict]:
    if trim > 0 and len(ok_rows) > 2 * trim:
        return sorted(ok_rows, key=lambda r: r["elapsed_ms"])[trim:-trim]
    return ok_rows


def aggregate(results: list[dict], tiers: list[dict]) -> list[dict]:
    """Per digit bucket: solved/total, status and spread stats (median/mean/stdev/min/max/95% CI) of solved vectors."""
    by_d: dict[int, list[dict]] = {}
    for r in results:
        by_d.setdefault(r["digits"], []).append(r)
    buckets = []
    for d in sorted(by_d):
        rows = by_d[d]
        ok = [r for r in rows if r["status"] == "ok"]
        skipped = sum(1 for r in rows if r["status"] == "skipped")
        timeouts = sum(1 for r in rows if r["status"] == "timeout")
        crashes = sum(1 for r in rows if r["status"] == "crash")
        failed = sum(1 for r in rows if r["status"] == "failed")
        t = tier_of(tiers, d)
        kept = _trim_rows(ok, t["trim"])
        b: dict = {
            "digits": d, "total": len(rows), "solved": len(ok), "kept": len(kept),
            "trimmed": len(ok) - len(kept),
            "timeouts": timeouts, "crashes": crashes, "failed": failed, "skipped": skipped,
            "status": "ok" if len(ok) == len(rows) else ("skipped" if skipped == len(rows) else ("timeout" if timeouts else "partial")),
        }
        if kept:
            b["elapsed_ms"] = _spread([r["elapsed_ms"] for r in kept])
            b["wall_ms"] = _spread([r["wall_ms"] for r in kept if r.get("wall_ms") is not None])
            for field in ("cpu_ms", "user_cpu_ms", "sys_cpu_ms", "cpu_util", "peak_rss_mb", "rss_mb"):
                vals = [r[field] for r in kept if r.get(field) is not None]
                if vals:
                    b[field] = _spread(vals)
            if all(r.get("stage_ms") for r in kept):
                b["stage_ms_sum"] = {s: round(sum(r["stage_ms"][s] for r in kept), 6) for s in STAGES}
                b["stage_ms_median"] = {s: round(statistics.median(r["stage_ms"][s] for r in kept), 6) for s in STAGES}
            present_counters = [c for c in COUNTERS if all(r.get("counters") and c in r["counters"] for r in kept)]
            if present_counters:
                b["counters_median"] = {c: statistics.median(r["counters"][c] for r in kept) for c in present_counters}
        buckets.append(b)
    return buckets


def aggregate_across_repeats(repeat_runs: list[dict], tiers: list[dict], *, planned_repeats: int | None = None) -> list[dict]:
    """Per digit bucket across repeats: trim each repeat's bucket, then pool kept observations for CI/spread.

    Digits run in fewer repeats than planned_repeats (e.g. slow targets in the 49-55d tier) record their actual
    bucket repeat count, set reduced_repeats=True, and omit 95% CIs when repeats < 2.
    """
    by_d_kept: dict[int, list[dict]] = {}
    by_d_all: dict[int, list[dict]] = {}
    by_d_repeats: dict[int, int] = {}
    for run in repeat_runs:
        per_d: dict[int, list[dict]] = {}
        for r in run["vectors"]:
            per_d.setdefault(r["digits"], []).append(r)
            by_d_all.setdefault(r["digits"], []).append(r)
        for d, rows in per_d.items():
            by_d_repeats[d] = by_d_repeats.get(d, 0) + 1
            ok = [r for r in rows if r["status"] == "ok"]
            t = tier_of(tiers, d)
            by_d_kept.setdefault(d, []).extend(_trim_rows(ok, t["trim"]))
    expected_repeats = planned_repeats if planned_repeats is not None else len(repeat_runs)
    buckets = []
    for d in sorted(by_d_all):
        rows = by_d_all[d]
        ok = [r for r in rows if r["status"] == "ok"]
        kept = by_d_kept.get(d, [])
        bucket_repeats = by_d_repeats[d]
        is_reduced = bucket_repeats < expected_repeats
        include_ci = bucket_repeats >= 2
        skipped = sum(1 for r in rows if r["status"] == "skipped")
        timeouts = sum(1 for r in rows if r["status"] == "timeout")
        crashes = sum(1 for r in rows if r["status"] == "crash")
        failed = sum(1 for r in rows if r["status"] == "failed")
        b: dict = {
            "digits": d, "total": len(rows), "solved": len(ok), "kept": len(kept),
            "trimmed": len(ok) - len(kept), "repeats": bucket_repeats,
            "timeouts": timeouts, "crashes": crashes, "failed": failed, "skipped": skipped,
            "status": "ok" if len(ok) == len(rows) else ("skipped" if skipped == len(rows) else ("timeout" if timeouts else "partial")),
        }
        if is_reduced:
            b["reduced_repeats"] = True
        if kept:
            b["elapsed_ms"] = _spread([r["elapsed_ms"] for r in kept], include_ci=include_ci)
            b["wall_ms"] = _spread([r["wall_ms"] for r in kept if r.get("wall_ms") is not None], include_ci=include_ci)
            for field in ("cpu_ms", "user_cpu_ms", "sys_cpu_ms", "cpu_util", "peak_rss_mb", "rss_mb"):
                vals = [r[field] for r in kept if r.get(field) is not None]
                if vals:
                    b[field] = _spread(vals, include_ci=include_ci)
            if all(r.get("stage_ms") for r in kept):
                b["stage_ms_sum"] = {s: round(sum(r["stage_ms"][s] for r in kept) / bucket_repeats, 6) for s in STAGES}
                b["stage_ms_median"] = {s: round(statistics.median(r["stage_ms"][s] for r in kept), 6) for s in STAGES}
            present_counters = [c for c in COUNTERS if all(r.get("counters") and c in r["counters"] for r in kept)]
            if present_counters:
                b["counters_median"] = {c: statistics.median(r["counters"][c] for r in kept) for c in present_counters}
        buckets.append(b)
    return buckets


def _summarize_rusage_repeats(repeat_runs: list[dict]) -> dict | None:
    rus = [r["rusage"] for r in repeat_runs if r.get("rusage")]
    if not rus:
        return None
    out: dict = {"repeats": len(rus)}
    for field in ("user_cpu_ms", "sys_cpu_ms", "cpu_ms", "cpu_util", "peak_rss_mb", "wall_ms"):
        vals = [x[field] for x in rus if x.get(field) is not None]
        if vals:
            out[field] = _spread(vals)
    for field in ("minflt", "majflt", "nvcsw", "nivcsw"):
        vals = [x[field] for x in rus if x.get(field) is not None]
        if vals:
            out[field] = round(statistics.median(vals), 1)
    return out


def combine_repeats(name: str, lang: dict, version: str | None, repeat_runs: list[dict], vectors: list[dict], tiers: list[dict], *, planned_repeats: int | None = None) -> dict:
    """Combine N repeat runs of one target into the recorded language entry (raw repeats + aggregated vectors/buckets)."""
    by_id: dict[str, list[dict]] = {}
    for run in repeat_runs:
        for row in run["vectors"]:
            by_id.setdefault(row["id"], []).append(row)
    agg_vectors: list[dict] = []
    for vec in vectors:
        vid = vec["id"]
        rows = by_id.get(vid, [])
        ok = [r for r in rows if r["status"] == "ok"]
        out: dict = {"id": vid, "digits": vec["digits"], "seed": vec.get("seed"), "n": vec["n"]}
        if ok and len(ok) > len(rows) / 2:
            out["status"] = "ok"
            out["error"] = None
            out["elapsed_ms"] = round(statistics.median(r["elapsed_ms"] for r in ok), 6)
            out["wall_ms"] = round(statistics.median(r["wall_ms"] for r in ok if r.get("wall_ms") is not None), 6)
            out["repeats_elapsed_ms"] = [r["elapsed_ms"] for r in ok]
            for field in ("user_cpu_ms", "sys_cpu_ms", "cpu_ms", "cpu_util", "rss_mb", "peak_rss_mb"):
                vals = [r[field] for r in ok if r.get(field) is not None]
                if vals:
                    out[field] = round(statistics.median(vals), 4 if field == "cpu_util" else 3)
            cpu_vals = [r["cpu_ms"] for r in ok if r.get("cpu_ms") is not None]
            if cpu_vals:
                out["repeats_cpu_ms"] = cpu_vals
            rss_vals = [r["peak_rss_mb"] for r in ok if r.get("peak_rss_mb") is not None]
            if rss_vals:
                out["repeats_peak_rss_mb"] = rss_vals
            for field in ("minflt", "majflt", "nvcsw", "nivcsw"):
                vals = [r[field] for r in ok if r.get(field) is not None]
                if vals:
                    out[field] = int(round(statistics.median(vals)))
            if all(r.get("stage_ms") for r in ok):
                out["stage_ms"] = {s: round(statistics.median(r["stage_ms"][s] for r in ok), 6) for s in STAGES}
            if all(r.get("counters") for r in ok):
                keys = list(ok[0]["counters"].keys())
                out["counters"] = {c: int(round(statistics.median(r["counters"][c] for r in ok))) for c in keys if all(c in r["counters"] for r in ok)}
        else:
            non_ok = [r for r in rows if r["status"] != "ok"]
            first = non_ok[0] if non_ok else (rows[0] if rows else {"status": "skipped"})
            out["status"] = first.get("status", "skipped")
            if first.get("reason"):
                out["reason"] = first["reason"]
            if first.get("error"):
                out["error"] = first["error"]
            wall_vals = [r["wall_ms"] for r in rows if r.get("wall_ms") is not None]
            if wall_vals:
                out["wall_ms"] = round(statistics.median(wall_vals), 1)
        agg_vectors.append(out)

    buckets = aggregate_across_repeats(repeat_runs, tiers, planned_repeats=planned_repeats)
    reduced = {str(b["digits"]): b["repeats"] for b in buckets if b.get("reduced_repeats")}
    summ = summarize(agg_vectors, tiers)
    first_tos = [r["first_timeout_digits"] for r in repeat_runs if r.get("first_timeout_digits") is not None]
    entry: dict = {
        **lang_meta(name, lang),
        "version": version,
        "sweep_wall_s": round(sum(r["sweep_wall_s"] for r in repeat_runs), 1),
        "rusage": _summarize_rusage_repeats(repeat_runs),
        "vectors": agg_vectors,
        "buckets": buckets,
        "repeats": repeat_runs,
        **summ,
        "first_timeout_digits": min(first_tos) if first_tos else None,
    }
    if reduced:
        entry["reduced_repeats"] = reduced
    return entry


def summarize(results: list[dict], tiers: list[dict]) -> dict:
    """max_digits_solved = highest digit count d where a majority of that bucket's vectors passed under the timeout."""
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
            cutoff = d
            break
    return {"max_digits_solved": solved_through, "cutoff_digits": cutoff}


# --- Max test -------------------------------------------------------------------------------------
def max_vectors(seeds: list[int], digits: int, taken: set[int]) -> list[dict]:
    """MAX_PER_DIGIT balanced semiprimes of 'digits' digits, drawn round-robin across seeds (as in generate())."""
    rngs = [random.Random((s * 1_000_003) ^ (digits * 97_531)) for s in seeds]
    out = []
    for i in range(MAX_PER_DIGIT):
        si = i % len(seeds)
        n, p, q = balanced_semiprime(rngs[si], digits, taken)
        out.append({"id": f"max-{digits}d-{i + 1}", "digits": digits, "seed": seeds[si], "n": str(n), "p": str(p), "q": str(q)})
    return out


def _proc_tree_rss_mb(pid: int) -> float:
    """Current resident set size (MB) of 'pid' and any child processes, read from /proc (Linux)."""
    pids = [pid]
    try:
        for child in Path(f"/proc/{pid}/task/{pid}/children").read_text().split():
            pids.append(int(child))
    except (OSError, ValueError):
        pass
    total_kb = 0
    for p in pids:
        try:
            for line in Path(f"/proc/{p}/status").read_text().splitlines():
                if line.startswith("VmRSS:"):
                    total_kb += int(line.split()[1])
                    break
        except (OSError, ValueError):
            pass
    return total_kb / 1024.0


def _mem_available_mb() -> float:
    try:
        for line in Path("/proc/meminfo").read_text().splitlines():
            if line.startswith("MemAvailable:"):
                return int(line.split()[1]) / 1024.0
    except (OSError, ValueError):
        pass
    return 1e9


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
        self.last_proc_delta: dict = {}
        self.rusage: dict | None = None
        self._reaped = False
        self._started_at = time.perf_counter()
        threading.Thread(target=self._pump, daemon=True).start()
        threading.Thread(target=self._pump_err, daemon=True).start()
        self.peak_rss_mb = 0.0

    def _pump_err(self) -> None:
        assert self.proc.stderr is not None
        for line in self.proc.stderr:
            if len(self.err) < 200:
                self.err.append(line)

    def ask_watched(self, n: str, timeout: float, mem_limit_mb: float):
        """(out, wall_ms, failure, peak_rss_mb): failure None | 'timeout' | 'crash' | 'oom-cap' | 'oom-machine' | 'oom-runtime'."""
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
                self.close(graceful=False)
            elif t.is_alive() and _mem_available_mb() < MAX_MEM_GUARD_MB:
                killed_oom = "oom-machine"
                self.close(graceful=False)
        self.peak_rss_mb = max(self.peak_rss_mb, peak)
        out, wall_ms, failure = result["r"]
        if killed_oom:
            return None, wall_ms, killed_oom, peak
        if failure == "crash":
            self.close(graceful=False)
            rc = self.proc.returncode
            text = "".join(self.err).lower()
            if any(m in text for m in _OOM_MARKERS):
                failure = "oom-runtime"
            elif rc in (-9, 137):
                failure = "oom-machine"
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
    if heap_mb < 1:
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
    """Climb digit counts for one target: start at --start-digits, step by MAX_STEP while passing, then refine by 1."""
    version = _runtime_version(lang)
    run_lang, runtime_settings = max_runtime_lang(lang, args.mem_limit_mb)
    taken: set[int] = set()
    warmup = warmup_vectors(seeds[0], taken)
    timeout = args.timeout
    start_d, step, ceiling = args.start_digits, MAX_STEP, args.ceiling
    extra = f", settings {' '.join(runtime_settings['args'])}" if runtime_settings else ""
    print(f"== [max] {family}: {name} (start {start_d}d, step {step}, ceiling {ceiling}d, timeout {timeout:g}s, mem <= {args.mem_limit_mb:g} MB{extra}) ==", flush=True)
    sizes: dict[int, dict] = {}

    def run_size(d: int) -> bool:
        if d in sizes:
            return sizes[d]["passed"]
        vecs = max_vectors(seeds, d, taken)
        rows = []
        passed = True
        for vec in vecs:
            row: dict = {"id": vec["id"], "digits": d, "seed": vec["seed"], "n": vec["n"]}
            if not passed:
                row.update(status="skipped", reason="earlier vector failed")
                rows.append(row)
                continue
            proc = _max_start(run_lang, warmup, args)
            try:
                out, wall_ms, failure, peak = proc.ask_watched(vec["n"], timeout, args.mem_limit_mb)
            finally:
                ru = proc.close(graceful=(failure is None))
                rc = proc.proc.returncode
            row["wall_ms"] = round(wall_ms, 3)
            ru_peak = ru["peak_rss_mb"] if ru else 0.0
            row["peak_rss_mb"] = round(max(peak, ru_peak), 1)
            if ru:
                row["user_cpu_ms"] = ru["user_cpu_ms"]
                row["sys_cpu_ms"] = ru["sys_cpu_ms"]
                row["cpu_ms"] = ru["cpu_ms"]
                row["cpu_util"] = round(ru["cpu_ms"] / wall_ms, 4) if wall_ms > 0 else None
                row["minflt"] = ru["minflt"]
                row["majflt"] = ru["majflt"]
                row["nvcsw"] = ru["nvcsw"]
                row["nivcsw"] = ru["nivcsw"]
                row["exit_code"] = ru["exit_code"]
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
            cpu_info = f"  cpu {row['cpu_ms']/1000:.1f}s" if row.get("cpu_ms") is not None else ""
            print(f"  {d:>2}d {vec['id']:<12} {msg}  wall {wall_ms / 1000:.1f}s{cpu_info}  rss {row['peak_rss_mb']:.0f} MB", flush=True)
            rows.append(row)
        ok = [r for r in rows if r["status"] == "ok"]
        size = {"digits": d, "passed": passed and len(ok) == len(rows), "solved": len(ok), "total": len(rows),
                "failures": sorted({r["reason"] for r in rows if r.get("reason") and r["status"] != "skipped"}),
                "vectors": rows}
        if ok:
            size["elapsed_ms"] = _spread([r["elapsed_ms"] for r in ok])
            size["wall_ms"] = _spread([r["wall_ms"] for r in ok])
            for field in ("cpu_ms", "cpu_util", "peak_rss_mb"):
                vals = [r[field] for r in ok if r.get(field) is not None]
                if vals:
                    size[field] = _spread(vals)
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
    """Every Max vector of every recorded result, regenerated deterministically."""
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
    load_start = _load_avg()
    t_start = time.perf_counter()
    results_out: dict[str, dict] = {}
    partial = MAX_OUT.with_suffix(".json.partial") if args.record else None
    run_id = _dt.datetime.now().strftime("%Y%m%dT%H%M%S") + "-" + uuid.uuid4().hex[:6]

    def snapshot(total_s: float) -> dict:
        now = _dt.datetime.now(_dt.timezone.utc).isoformat(timespec="seconds")
        runtimes = {k: v.get("version") for k, v in results_out.items()}
        return {
            "schema_version": SCHEMA_VERSION,
            "id": run_id,
            "recorded_at": now,
            "git_commit": _git("rev-parse", "HEAD"),
            "spec_version": _spec_version(),
            "note": args.note,
            "machine": _machine_info(),
            "environment": _environment_info(runtimes, load_start=load_start, load_end=_load_avg(), mode="max", recorded_at=now),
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

    for name in names:
        t0 = time.perf_counter()
        res = run_max_family(fam_of[name], name, langs[name], seeds, args)
        res["sweep_wall_s"] = round(time.perf_counter() - t0, 1)
        res["chosen_because"] = next((p["reason"] for p in picks if p["family"] == fam_of[name]), None)
        results_out[name] = res
        if partial:
            partial.write_text(json.dumps(snapshot(time.perf_counter() - t_start), separators=(",", ":")) + "\n")
    total_s = time.perf_counter() - t_start
    print("\nsummary (Max test):")
    for n in names:
        r = results_out.get(n)
        if r:
            at = next((s_ for s_ in r["sizes"] if s_["digits"] == r["max_digits"]), None)
            med = f"{at['elapsed_ms']['median']:.1f} ms median inner" if at and at.get("elapsed_ms") else "-"
            rss = f", peak RSS {at['peak_rss_mb']['max']:.0f} MB" if at and at.get("peak_rss_mb") else ""
            print(f"  {r['family']}: {n}: max {r['max_digits']} digits ({med}{rss}); first fail {r['first_fail_digits']} {r['first_fail_reasons']}; wall {r['sweep_wall_s']} s")
    print(f"total max test wall time: {total_s:.1f} s for {len(names)} target(s)")
    if args.record:
        doc = snapshot(total_s)
        tmp = MAX_OUT.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(doc, separators=(",", ":")) + "\n")
        os.replace(tmp, MAX_OUT)
        if partial and partial.exists():
            partial.unlink()
        print(f"recorded max test {doc['id']} -> {(MAX_OUT.relative_to(ROOT) if MAX_OUT.is_relative_to(ROOT) else MAX_OUT)}")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--mode", choices=("full", "max"), default="full", help="'full' (default: all 33 targets on the 3-55d ladder -> metrics/sweep.json) or 'max' (Max test: climb from 50d with the best Full-sweep variant per family, 60 s -> metrics/sweep-max.json)")
    ap.add_argument("--merge", action="store_true", help="reuse the recorded seeds / vectors / tiers / timeout of metrics/sweep.json and run ONLY --lang target(s) (default: registered languages missing from it); updates their entries in place")
    ap.add_argument("--seed", default="rotate", help="'rotate' (default: --seed-count fresh rotated seeds), 'random' (--seed-count random seeds) or one integer (single fixed seed)")
    ap.add_argument("--seeds", metavar="A,B,C", help="explicit comma-separated seeds (exact replay of a recorded run); overrides --seed")
    ap.add_argument("--seed-count", type=int, default=None, help=f"seeds per run for rotate / random (default {DEFAULT_SEED_COUNT}; {MAX_SEED_COUNT} in max mode)")
    ap.add_argument("--repeats", type=int, default=DEFAULT_REPEATS, help=f"full mode: interleaved repeats per target (default {DEFAULT_REPEATS})")
    ap.add_argument("--lang", action="append", help="language to sweep (repeatable; default: all registered targets for Full, best per family for Max)")
    ap.add_argument("--all", action="store_true", help="sweep every registered target (default in full mode; exclusive with --lang / --headline)")
    ap.add_argument("--headline", action="store_true", help="sweep only the headline runtime per language family: " + ", ".join(HEADLINE_LANGS) + " (exclusive with --lang / --all; with --record requires --merge)")
    ap.add_argument("--select", action="store_true", help="print the targets this invocation would run and exit without running anything")
    ap.add_argument("--min-digits", type=int, default=3)
    ap.add_argument("--max-digits", type=int, default=DEFAULT_MAX_DIGITS)
    ap.add_argument("--low-until", type=int, default=20, help="last digit of the trimmed low tier (default 20)")
    ap.add_argument("--low-per-bucket", type=int, default=10, help="vectors per digit in the low tier (default 10)")
    ap.add_argument("--trim", type=int, default=1, help="fastest AND slowest vectors dropped from low-tier bucket statistics (default 1)")
    ap.add_argument("--mid-until", type=int, default=35, help="last digit of the mid tier (default 35)")
    ap.add_argument("--mid-per-bucket", type=int, default=5, help="vectors per digit in the mid tier (default 5)")
    ap.add_argument("--high-until", type=int, default=48, help="last digit of the 5-vector high tier (default 48)")
    ap.add_argument("--per-bucket", type=int, default=5, help="vectors per digit in the high tier (default 5)")
    ap.add_argument("--top-per-bucket", type=int, default=3, help="vectors per digit in the top tier above --high-until (default 3)")
    ap.add_argument("--top-timeout", type=float, default=TOP_TIER_TIMEOUT, help=f"per-vector timeout (s) for the top tier above --high-until (default {TOP_TIER_TIMEOUT:g})")
    ap.add_argument("--top-slow-repeats", type=int, default=TOP_TIER_SLOW_REPEATS, help=f"max repeats in the top tier for targets flagged slow in langs.json (default {TOP_TIER_SLOW_REPEATS})")
    ap.add_argument("--timeout", type=float, default=None, help=f"seconds per vector for 3-48d (default {FULL_TIMEOUT:g} in full mode, {MAX_TIMEOUT:g} in max mode; top tier uses --top-timeout; with --merge the recorded timeout is reused)")
    ap.add_argument("--warmup-passes", type=int, default=2)
    ap.add_argument("--record", action="store_true", help="write metrics/sweep.json (or metrics/sweep-max.json in max mode)")
    ap.add_argument("--note", metavar="TEXT")
    ap.add_argument("--resume", action="store_true",
                    help="full mode: continue an interrupted --record run from its checkpoint metrics/sweep.json.partial "
                         "(same seeds, vectors, tiers, timeout, repeats and repeat order; completed (target, repeat) runs are kept)")
    ap.add_argument("--start-digits", type=int, default=MAX_START_DIGITS, help=f"max mode: first digit count of the climb (default {MAX_START_DIGITS})")
    ap.add_argument("--ceiling", type=int, default=MAX_CEILING, help=f"max mode: highest digit count attempted (default {MAX_CEILING})")
    ap.add_argument("--mem-limit-mb", type=float, default=None, help="max mode: kill a solver above this RSS and count the vector as oom-cap (default: total RAM minus 4 GB)")
    ap.add_argument("--list", action="store_true", help="list registered targets with availability (and why not) and exit")
    ap.add_argument("--skip-missing", action="store_true",
                    help="when targets are not named with --lang, skip unavailable targets with a one-line reason instead of failing")
    args = ap.parse_args()

    if args.list:
        rc = list_targets(load_languages())
        full_names, _ = select_targets(load_languages(), "full", skip_missing=args.skip_missing)
        max_names, _ = select_targets(load_languages(), "max", skip_missing=args.skip_missing)
        print("full sweep default (all targets): " + ", ".join(full_names))
        print("max test default (best per family): " + ", ".join(max_names))
        return rc

    mode = args.mode
    if mode == "max":
        return main_max(args, ap)
    if args.repeats < 1:
        ap.error("--repeats must be >= 1")
    resume_doc: dict | None = None
    if args.resume:
        if args.merge:
            ap.error("--resume and --merge are mutually exclusive")
        if not args.record:
            ap.error("--resume continues a recorded run; add --record")
        partial_path = SWEEP_OUT.with_suffix(".json.partial")
        try:
            resume_doc = expand_sweep(json.loads(partial_path.read_text()))
        except (OSError, ValueError) as e:
            ap.error(f"--resume needs a readable checkpoint {partial_path.relative_to(ROOT) if partial_path.is_relative_to(ROOT) else partial_path} ({e})")
        if args.seeds and [int(x) for x in args.seeds.split(",") if x.strip()] != [int(x) for x in resume_doc["seeds"]]:
            ap.error(f"--resume keeps the checkpoint seeds {resume_doc['seeds']}; the given --seeds differ")
        if args.timeout is not None and float(args.timeout) != float(resume_doc["timeout_s"]):
            ap.error(f"--resume keeps the checkpoint timeout ({resume_doc['timeout_s']} s); drop --timeout")
    if args.all and (args.lang or args.headline):
        ap.error("--all is mutually exclusive with --lang and --headline")
    if args.headline:
        if args.lang:
            ap.error("--headline and --lang are mutually exclusive (--headline = " + ", ".join(HEADLINE_LANGS) + ")")
        if args.record and not args.merge:
            ap.error("--headline --record would replace the recorded sweep file with only the headline targets; add --merge to refresh just those entries in place")
    out_path = SWEEP_OUT
    vectors_out = VECTORS_OUT
    langs = load_languages()
    existing: dict | None = None

    if args.merge:
        try:
            existing = expand_sweep(json.loads(out_path.read_text()))
        except (OSError, ValueError) as e:
            ap.error(f"--merge needs an existing {(out_path.relative_to(ROOT) if out_path.is_relative_to(ROOT) else out_path)} ({e})")
        if args.seeds or args.seed != "rotate" or args.seed_count is not None:
            ap.error("--merge reuses the recorded seeds; do not pass --seed / --seeds / --seed-count")
        doc_mode = existing.get("mode", "full")
        if doc_mode != mode:
            ap.error(f"{(out_path.relative_to(ROOT) if out_path.is_relative_to(ROOT) else out_path)} is a {doc_mode!r} sweep, not {mode!r}")
        if args.timeout is not None and args.timeout != existing.get("timeout_s"):
            ap.error(f"--merge keeps the recorded timeout ({existing.get('timeout_s')} s) so timings stay comparable; drop --timeout")
        seeds = [int(x) for x in existing["seeds"]]
        seed, seed_mode = existing.get("seed", seeds[0]), existing.get("seed_mode", "multi-fixed")
        tiers, vectors = existing["tiers"], existing["vectors"]
        args.timeout = float(existing["timeout_s"])
        args.min_digits, args.max_digits = existing.get("min_digits", 3), existing.get("max_digits", 48)
        warmup = warmup_vectors(seeds[0], {int(v["n"]) for v in vectors})
        names, summary = select_targets(langs, mode, lang=args.lang, headline=args.headline, all_=args.all,
                                        merge=True, existing=existing)
        if not names:
            print(f"nothing to merge: every registered language is already in {(out_path.relative_to(ROOT) if out_path.is_relative_to(ROOT) else out_path)} (pass --lang NAME to refresh one)")
            return 0
    elif resume_doc is not None:
        seeds = [int(x) for x in resume_doc["seeds"]]
        seed, seed_mode = resume_doc.get("seed", seeds[0]), resume_doc.get("seed_mode", "multi-fixed")
        tiers, vectors = resume_doc["tiers"], resume_doc["vectors"]
        args.timeout = float(resume_doc["timeout_s"])
        args.min_digits, args.max_digits = resume_doc.get("min_digits", 3), resume_doc.get("max_digits", DEFAULT_MAX_DIGITS)
        args.repeats = int(resume_doc.get("repeats", args.repeats))
        warmup = warmup_vectors(seeds[0], {int(v["n"]) for v in vectors})
        names = list(resume_doc["repeat_order"][0])
        summary = None
    else:
        if args.timeout is None:
            args.timeout = FULL_TIMEOUT
        seed_count = args.seed_count if args.seed_count is not None else DEFAULT_SEED_COUNT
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
        tiers = make_tiers(
            args.min_digits, args.max_digits,
            args.low_until, args.low_per_bucket,
            args.mid_until, args.mid_per_bucket,
            args.per_bucket, args.trim,
            high_until=args.high_until,
            top_n=args.top_per_bucket,
            top_timeout=args.top_timeout,
            top_slow_repeats=args.top_slow_repeats,
        )
        vectors, warmup = generate(seeds, tiers)
        names, summary = select_targets(langs, mode, lang=args.lang, headline=args.headline, all_=args.all,
                                        skip_missing=args.skip_missing)

    if args.select:
        if not args.merge and summary:
            print(summary)
        kind = ("merge" if args.merge else "full") + (" --all" if args.all else "") + (" --headline" if args.headline else "")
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

    ladder = ", ".join(f"{t['from']}-{t['to']}d x{t['per_digit']}" + (f" (trim {t['trim']}+{t['trim']})" if t["trim"] else "") for t in tiers)
    if not args.merge and summary:
        print(summary, flush=True)
    print(f"[full{' merge' if args.merge else ''}] seeds {seeds} ({seed_mode}): {len(vectors)} vectors, {ladder}, "
          f"cutoff {args.timeout:g}s, repeats {args.repeats} (interleaved), warm-up {len(warmup)} vectors, {len(names)} target(s)", flush=True)

    default_ladder = (args.min_digits, args.max_digits, tiers) == (3, DEFAULT_MAX_DIGITS, DEFAULT_TIERS)
    if default_ladder and args.record and not args.merge:
        vectors_out.write_text(json.dumps({
            "schema_version": SCHEMA_VERSION, "mode": mode, "seed": seed, "seeds": seeds, "seed_mode": seed_mode, "balance": BALANCE, "tiers": tiers,
            "min_digits": args.min_digits, "max_digits": args.max_digits,
            "description": "N-digit sweep ladder of the latest recorded run (core/sweep.py): balanced semiprimes p*q, distinct odd primes, p < q <= 2p, drawn round-robin across 'seeds'. Replay with 'python3 core/sweep.py --seeds <seeds>'.",
            "vectors": vectors,
        }, separators=(",", ":")) + "\n")

    load_start = _load_avg()
    versions = {n: _runtime_version(langs[n]) for n in names}
    orders = interleaved_order(names, args.repeats)
    runs_by_lang: dict[str, list[dict]] = {n: [] for n in names}
    t_start = time.perf_counter()
    run_id = _dt.datetime.now().strftime("%Y%m%dT%H%M%S") + "-" + uuid.uuid4().hex[:6]
    partial = out_path.with_suffix(".json.partial") if args.record else None
    prior_wall_s = 0.0
    if resume_doc is not None:
        orders = resume_doc["repeat_order"]
        run_id = resume_doc.get("id", run_id)
        prior_wall_s = float(resume_doc.get("total_wall_s") or 0.0)
        for n, entry in resume_doc.get("languages", {}).items():
            if n in runs_by_lang:
                runs_by_lang[n] = sorted(entry.get("repeats", []), key=lambda r: r["repeat"])
        done = sum(len(v) for v in runs_by_lang.values())
        print(f"[resume] checkpoint {partial.relative_to(ROOT) if partial and partial.is_relative_to(ROOT) else partial}: "
              f"{done}/{len(names) * args.repeats} (target, repeat) runs already complete", flush=True)

    def build_doc(per_lang_map: dict[str, dict], total_s: float) -> dict:
        now = _dt.datetime.now(_dt.timezone.utc).isoformat(timespec="seconds")
        warmup_doc = {"passes": args.warmup_passes, "digits": list(WARMUP_DIGITS), "per_digit": WARMUP_PER_DIGIT, "plan": [[d, c] for d, c in WARMUP_PLAN]}
        env_doc = _environment_info(
            {n: per_lang_map[n].get("version") for n in per_lang_map},
            load_start=load_start, load_end=_load_avg(), mode="full", recorded_at=now,
        )
        if args.merge:
            assert existing is not None
            order = [n for n in langs if n in existing["languages"] or n in per_lang_map]
            order += [n for n in existing["languages"] if n not in order]
            merged = {n: per_lang_map[n] if n in per_lang_map else existing["languages"][n] for n in order}
            note = args.note or ((existing.get("note") or "").rstrip() + f" | merged {', '.join(names)} @ {now[:10]}").lstrip(" |")
            return {
                **existing, "schema_version": SCHEMA_VERSION, "mode": mode, "recorded_at": now,
                "git_commit": _git("rev-parse", "HEAD"), "spec_version": _spec_version(), "note": note,
                "machine": _machine_info(), "environment": env_doc, "warmup": warmup_doc,
                "repeats": args.repeats, "repeat_order": orders,
                "languages": merged,
                "merges": [*existing.get("merges", []), {"at": now, "languages": names, "git_commit": _git("rev-parse", "HEAD")}],
            }
        return {
            "schema_version": SCHEMA_VERSION,
            "id": run_id,
            "recorded_at": now,
            "git_commit": _git("rev-parse", "HEAD"),
            "spec_version": _spec_version(),
            "note": args.note,
            "machine": _machine_info(),
            "environment": env_doc,
            "mode": mode,
            "seed": seed, "seeds": seeds, "seed_mode": seed_mode, "default_seed": seeds == [DEFAULT_SEED],
            "timeout_s": args.timeout, "min_digits": args.min_digits, "max_digits": args.max_digits,
            "tiers": tiers, "balance": BALANCE,
            "repeats": args.repeats, "repeat_order": orders,
            "reduced_repeats": {n: per_lang_map[n]["reduced_repeats"] for n in per_lang_map if per_lang_map[n].get("reduced_repeats")},
            "warmup": warmup_doc,
            "total_wall_s": round(total_s, 1),
            "vectors": [{k: v[k] for k in ("id", "digits", "seed", "n", "p", "q")} for v in vectors],
            "languages": per_lang_map,
        }

    def checkpoint() -> None:
        if not partial:
            return
        interim = {n: combine_repeats(n, langs[n], versions[n], runs_by_lang[n], vectors, tiers, planned_repeats=args.repeats) for n in names if runs_by_lang[n]}
        tmp = partial.with_suffix(".partial.tmp")
        tmp.write_text(json.dumps(compact_sweep(build_doc(interim, prior_wall_s + time.perf_counter() - t_start)), separators=(",", ":")) + "\n")
        os.replace(tmp, partial)

    for r_idx, order in enumerate(orders):
        print(f"\n--- Repeat {r_idx + 1}/{args.repeats} (order: {', '.join(order[:4])}{'...' if len(order) > 4 else ''}) ---", flush=True)
        for o_idx, name in enumerate(order):
            if any(r.get("repeat") == r_idx for r in runs_by_lang[name]):
                print(f"== {name} [repeat {r_idx + 1}/{args.repeats}]: already complete in checkpoint - skipped ==", flush=True)
                continue
            run = run_language(name, langs[name], vectors, warmup, tiers, args,
                               repeat_idx=r_idx, repeats=args.repeats, order_index=o_idx)
            runs_by_lang[name].append(run)
            checkpoint()  # incremental: every completed (target, repeat) is saved

    total_s = prior_wall_s + time.perf_counter() - t_start
    per_lang = {n: combine_repeats(n, langs[n], versions[n], runs_by_lang[n], vectors, tiers, planned_repeats=args.repeats) for n in names}

    shown = list(range(args.min_digits, args.max_digits + 1))
    print("\nsummary (median inner ms per digit bucket):")
    print(f"{'digits':>6} " + " ".join(f"{n:>14}" for n in names))
    for d in shown:
        cells = []
        for n in names:
            b = next((b for b in per_lang[n]["buckets"] if b["digits"] == d), None)
            cells.append(f"{b['elapsed_ms']['median']:>8.3f} ({b['solved']}/{b['total']})" if b and b.get("elapsed_ms") else f"{(b or {}).get('status', '-'):>14}")
        print(f"{d:>6} " + " ".join(f"{c:>14}" for c in cells))
    for n in names:
        ru = per_lang[n].get("rusage") or {}
        rss_s = f", peak RSS {ru['peak_rss_mb']['median']:.1f} MB" if ru.get("peak_rss_mb") else ""
        print(f"  {n}: max digits solved under {args.timeout:g}s = {per_lang[n]['max_digits_solved']}, cutoff = {per_lang[n]['cutoff_digits']}, wall {per_lang[n]['sweep_wall_s']} s{rss_s}")
    print(f"total sweep wall time: {total_s:.1f} s for {len(names)} target(s) x {args.repeats} repeat(s)")

    if args.record:
        doc = build_doc(per_lang, total_s)
        tmp = out_path.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(compact_sweep(doc), separators=(",", ":")) + "\n")
        os.replace(tmp, out_path)
        if partial and partial.exists():
            partial.unlink()
        print(f"recorded sweep {doc['id']} -> {(out_path.relative_to(ROOT) if out_path.is_relative_to(ROOT) else out_path)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
