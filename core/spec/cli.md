# CLI contract (spec_version 2)

Each language provides one command that factors a single integer. The command and
working directory are registered in [`../langs.json`](../langs.json).

```
<command> <N>        # N as a decimal string argument
echo <N> | <command> # or on stdin when no argument is given
<command> --batch    # warm batch mode: one N per stdin line, one JSON line per N
```

Standard output is **one line of JSON**:

| status | exit code | fields |
|---|---|---|
| `factored` | 0 | `n`, `p`, `q`, `elapsed_ms`, `stats` — `p·q = n`, `1 < p,q < n` |
| `prime` | 0 | `n`, `p` = `"1"`, `q` = `n`, `elapsed_ms`, `stats` |
| `invalid` | 2 | `n` (the raw input), `error` |
| `failed` | 1 | `n`, `error` |

- Integers are decimal **strings**. `elapsed_ms` is a number measured inside the
  process around parse + factor (excluding interpreter/runtime start-up).
- Accepted input: optional surrounding whitespace, optional `-`, ASCII digits only.
- Diagnostics go to stderr; stdout carries only the JSON line(s).

## `stats` (optional, backward-compatible)

`factored` and `prime` results carry a `stats` object. Consumers that ignore it keep working.

```json
"stats": {
  "stage_ms": { "guards": 0.03, "factor_base": 0.29, "sieve": 10.42, "gf2": 0.08, "extract": 0.13 },
  "counters": { "B": 934, "fb_size": 81, "relations": 74, "deps_tried": 1 }
}
```

- `stage_ms`: wall milliseconds (4 decimals) spent in each Spec v2 stage, measured with a
  monotonic high-resolution clock (`perf_counter_ns` / `Stopwatch` ticks). Stages:
  `guards` (prime / even / trial division / square checks), `factor_base` (Legendre filter +
  Tonelli-Shanks roots), `sieve` (log-sieve blocks + exact smoothness checks / exponent vectors),
  `gf2` (incremental elimination), `extract` (congruence of squares + gcd, including the
  combination search). Times accumulate over every adaptive bound-doubling attempt; their sum is
  slightly less than `elapsed_ms` (parsing and bookkeeping).
- `counters` describe the **last** sieving attempt: `B` = largest factor-base prime bound,
  `fb_size` = |FB|, `relations` = smooth relations collected, `deps_tried` = candidate (X, Y)
  pairs tested. All four are `0` when a guard answers before sieving (and `fb_size`,
  `relations`, `deps_tried` are `0` when a factor-base prime divides N).
- Two implementations running the same spec produce identical `counters`; `core/verify.py` and
  `core/sweep.py` record them so the dashboard can flag divergence.

## Batch mode (`--batch`)

`<command> --batch` reads one N per line from stdin (blank lines skipped) and writes one JSON
line per N, flushed immediately, in input order. A single process (one JIT / interpreter
start-up) handles the whole stream, so callers can warm it up with throw-away inputs and then
measure with no per-vector start-up cost. Each line is exactly the single-N payload
(an `invalid` or `failed` line is reported in-band); the process exits 0 at end of input.
