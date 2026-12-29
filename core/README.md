# core/ — shared, language-agnostic parts

The single source of truth for every implementation under `langs/`. The runnable code here
includes the conformance runner, the benchmark sweep, and the trace generator.

| file | purpose |
|---|---|
| `spec/algorithm.md` | The abstracted Quadratic Sieve (`spec_version: 3`): contract, prime-source abstraction, 7 stages, invariants, edge cases, reference deviations, porting checklist |
| `spec/cli.md` | The tiny CLI every language exposes (`<cmd> <N>` → one JSON line) |
| `vectors/semiprimes.json` | Conformance vectors (semiprimes, primes, even composites, squares, invalid input) in `fast` and `standard` tiers |
| `vectors/isqrt.json` | Integer square-root vectors |
| `langs.json` | Registry mapping a language name to its CLI command |
| `verify.py` | Runs every registered CLI against the vectors; checks results and prints timings |
| `sweep.py` | Runs the Full sweep and Quick bench performance measurements |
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
| `core/sweep.py --quick` (Quick bench) | every registered target (all variants) | `--lang`, `--headline` |
| `core/sweep.py` (Full sweep) | **best target per language family** | `--all` (every variant), `--lang`, `--headline` |

The Full sweep default picks, for each family, the target that is fastest on the recorded Quick bench
(`metrics/sweep-quick.json`), scored exactly like the dashboard's **Best** view: the geometric mean inner time per
vector over the >= 12-digit vectors every member of the family solved. A family with no Quick bench data (file missing,
or a newly added family) falls back to its `"headline": true` target, or its first target. The run prints one line
saying which target was picked per family and why. With `--skip-missing` only targets installed on this machine
compete, so an uninstalled winner is replaced by the fastest installed member of its family (a family with nothing
installed is skipped). `--select` prints the selection without running anything; `--list` shows both defaults.
`--merge` without `--lang` still runs the registered targets missing from the recorded file. `--headline --record`
still requires `--merge`; the Full sweep default with `--record` does not.

```
python3 core/sweep.py --select            # Full: best per family, with the reason per family
python3 core/sweep.py --quick --select    # Quick: every registered target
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
