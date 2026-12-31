# core/ — shared, language-agnostic parts

The single source of truth for every implementation under `langs/`. The runnable code here
includes the conformance runner, the benchmark sweep, and the trace generator.

| file | purpose |
|---|---|
| `spec/algorithm.md` | The abstracted Quadratic Sieve (`spec_version: 5`): contract, prime-source abstraction, 7 stages, invariants, edge cases, reference deviations, porting checklist |
| `spec/cli.md` | The tiny CLI every language exposes (`<cmd> <N>` → one JSON line) |
| `vectors/semiprimes.json` | Conformance vectors (semiprimes, primes, even composites, squares, invalid input) in `fast` and `standard` tiers |
| `vectors/isqrt.json` | Integer square-root vectors |
| `langs.json` | Registry mapping a language name to its CLI command |
| `verify.py` | Runs every registered CLI against the vectors; checks results and prints timings |
| `sweep.py` | Runs the Full sweep (3–55d across all targets with repeats) and Max test (50d+ per family) |
| `trace.py` | Generates the algorithm traces used by the Algorithm page |

```
python3 core/verify.py                                # all registered languages, fast tier
python3 core/verify.py --lang python --tier all       # one language, all vectors
python3 core/verify.py --tier standard --json t.json  # heavy vectors, machine-readable timings
```

When the algorithm changes, update `spec/` (bump `spec_version`), then `vectors/` if the
inputs change, then every language, ideally in one commit so history shows the abstract
change next to the concrete ports.

## Runtime registry

`langs.json` may define top-level `families` defaults (`cwd`, `env`, `build`, `notes`, ...); each target inherits its
family's defaults and overrides any key (`env` dicts merge). `registry.py` is the shared loader used by `verify.py`,
`sweep.py` and `scripts/`: it merges those defaults, expands `~` / `$HOME` in `cmd`, resolves `uv:<request>`
(e.g. `uv:cpython-3.12`, `uv:pypy-3.11`) to the uv-managed interpreter, and tries optional `cmd_fallback` commands when
`cmd[0]` is missing. `--headline` in `sweep.py` is every target flagged `"headline": true`.

## Which targets each run covers

| run | default targets | override |
|---|---|---|
| `core/verify.py` (conformance) | every registered target (all variants) | `--lang NAME` |
| `core/sweep.py` (Full sweep) | **every registered target (all 33 variants)** | `--lang`, `--headline` |
| `core/sweep.py --mode max` (Max test) | **best target per language family on the recorded Full sweep** (`metrics/sweep.json`) | `--lang` |

The Full sweep default runs **every registered target with a CLI** (all 33 variants) on the 3–55d ladder
(3–20d ×10 trimmed, 21–35d ×5, 36–48d ×5 at 40 s timeout; 49–55d ×3 at 120 s timeout) with `--repeats N`
(default 3) in interleaved order (rotating the target order each repeat to reduce host/thermal drift). In the
49–55d top tier, the 29 fast targets run all 3 repeats while targets flagged `"slow": true` in `core/langs.json`
(the 4 CPython builds: `python-3.12`–`3.15`) run 1 repeat; reduced-repeat `(target, digit)` cells are recorded in
`reduced_repeats` (top-level and per-target) and on each bucket (`repeats`, `reduced_repeats: true`), and omit 95%
confidence intervals. Each run records:
- Primary inner `elapsed_ms` and harness round-trip `wall_ms`.
- Per-vector Linux `/proc/<pid>/{stat,status}` deltas: `user_cpu_ms`, `sys_cpu_ms`, `cpu_ms`, `cpu_util`, `rss_mb`,
  `peak_rss_mb` (`VmHWM`), minor/major page faults (`minflt`/`majflt`), and voluntary/involuntary context switches
  (`nvcsw`/`nivcsw`).
- Whole-process exact kernel `os.wait4()` `rusage` on batch process exit (microsecond `ru_utime`/`ru_stime`, `ru_maxrss`,
  faults, context switches, exit code). All 33 targets invoke their runtime or native binary directly without wrapper
  shells, so `os.wait4()` captures the solver process tree (`RUSAGE_CHILDREN` semantics).
- Per-bucket `median`, `mean`, `stdev`, `min`, `max`, and Student's *t* 95% CI (`ci95_low`, `ci95_high`, `ci95_half`)
  for `elapsed_ms`, `wall_ms`, `cpu_ms`, `cpu_util`, and `peak_rss_mb`, plus raw per-repeat results and an `environment`
  block (CPU model, core count, RAM, kernel, OS, runtime versions, git SHA, timestamp, load averages, timing method).
Storage format: metrics/sweep.json (and its --resume checkpoint metrics/sweep.json.partial) is written as
minified JSON in the lossless compact schema v3 (core/sweep_schema.py). Only raw per-repeat vector records are
stored. Each top-level vectors entry also carries that vector's counters (the same for every target and repeat).
Raw records omit counters when they match the vector's, omit digits / seed when they match the top-level vector,
and omit "error": null on solved records. The per-target aggregated vectors / buckets and the per-repeat buckets
are not stored. A target whose solver writes JSON object keys sorted (Go) records counters_key_order so the original
key order is restored. expand_sweep() rebuilds the schema v2 document exactly (same keys, key order and values) by
rerunning the harness aggregation. --resume, --merge and Max target selection expand on read. The web data build
expands with the TypeScript port web/src/lib/sweepSchema.ts, so the dashboard and the downloadable
qsp-dataset-full.json still see schema v2. Schema v1 / v2 files are read unchanged. metrics/sweep-max.json and
core/vectors/sweep.json stay schema v2.

The Max test (`--mode max`) finds how many digits the best variant of each family can factor within 60 s of inner
time. It picks, per family, the fastest variant on the recorded Full sweep (`metrics/sweep.json`), scored the same way
(>= 12-digit inner geometric mean over the vectors every variant of the family solved), and prints every variant's
score. It starts at 50 digits with 3 seeded balanced semiprimes per size and steps up by 2. A size passes only if all 3
vectors factor correctly within 60 s. After the first failing size it tries the digit counts in between one at a time,
and the result is the highest size that passed. The climb stops at 90 digits. Families run one after another, and each
vector gets a fresh warm batch process. With `--record` the result goes to `metrics/sweep-max.json`. Each result
carries `threading: "st"` and `threads: 1`, so a later multi-threaded run of the same target can sit beside it under
the key `<target>@mt`. `--merge`, `--all` and `--headline` are not supported in max mode. Full and Max are the only two sweep modes (Quick mode was removed).
Memory is recorded too: every vector stores `peak_rss_mb` (peak resident memory of the solver process). The harness
kills a solver whose RSS passes `--mem-limit-mb` (default: total RAM minus 4 GB) and records `oom-cap`; it kills a
solver when the machine's `MemAvailable` drops below 768 MB, or when the kernel OOM killer ends it, and records
`oom-machine`; a solver that dies on its own with an out-of-memory error (for example Deno's V8 heap limit) is
`oom-runtime`. Each family result records the `mem_limit_mb` it ran with. There is no `--merge` for max mode, so
re-running single families means merging their entries into `metrics/sweep-max.json` afterwards.
Runtime heap settings (Max mode only): Deno's V8 engine stops at a default heap limit (about 4 GB of V8 heap on the
recorded machine), well below the Max memory cap. The Max test therefore starts Deno with
`--v8-flags=--max-old-space-size=<MB>` and, when a Node target is run by name with `--lang`, Node with
`--max-old-space-size=<MB>`, where <MB> is `--mem-limit-mb` minus 1024 MB (for a cap of 12000 MB: 10976 MB). The
remaining 1024 MB is for native and external memory. The heap size follows the cap automatically, and each Max result
records the added arguments in `runtime_settings` (empty for other runtimes). PyPy, Go and .NET keep their defaults:
PyPy and Go have no fixed default heap limit, and .NET's default GC heap limit inside a container is 75% of the
container's memory limit (`DOTNET_GCHeapHardLimit` changes it). Full keeps the registry commands and the
runtime defaults.

```
python3 core/sweep.py --mode max --select          # Max: chosen target per family, with every variant's score
python3 core/sweep.py --mode max --record --note "..."   # Max test -> metrics/sweep-max.json
python3 core/sweep.py --mode max --seeds A,B,C     # replay a recorded Max test's vectors
```

`--merge` without `--lang` still runs the registered targets missing from the recorded file. `--headline --record`
still requires `--merge`; the Full sweep default with `--record` does not.

```
python3 core/sweep.py --select            # Full: every registered target (all 33)
python3 core/sweep.py --all --select      # Full: every registered target
```

```
python3 core/verify.py --list                 # targets + availability
python3 core/verify.py --tier all --skip-missing   # skip unavailable runtimes with a one-line reason
python3 core/registry.py                      # availability + persistent (/home/box, /workspace) vs ephemeral (/) storage
./scripts/build-all.sh                        # build all compiled targets whose compiler is installed
./scripts/setup-runtimes.sh [--check|--system] # user-space runtimes + ~/.local/share/qsp-venvs/numpy
python3 -m unittest discover -s core -p 'test_*.py'
```

## White paper statistics

Generate the white paper's benchmark tables, JSON data, and three SVG figures without rerunning benchmarks:

```bash
python3 core/paper_stats.py --output docs/white-paper-stats
python3 core/paper_stats.py --output docs/white-paper-stats --check
```

The generator uses only the Python standard library and reads `metrics/sweep.json` and `metrics/sweep-max.json`.

The generated outputs are not committed yet. They will be generated into `docs/white-paper-stats/` after the final Spec v5 data (the planned rerun with corrected seeds) is recorded.
