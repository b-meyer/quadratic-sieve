# QSP — Quadratic Sieve Portable

QSP implements the [Quadratic Sieve](https://en.wikipedia.org/wiki/Quadratic_sieve)
algorithm for factoring semiprimes (N = p·q, both prime). This repo is organized so
the **abstracted algorithm** lives in one shared place and each **language
implementation** sits beside it, ready to grow to N languages.

## Layout

| Path | What it holds |
|------|---------------|
| [`core/`](core/README.md) | Language-agnostic and shared by every implementation: the spec ([`core/spec/algorithm.md`](core/spec/algorithm.md), which carries the current `spec_version`), the CLI contract ([`core/spec/cli.md`](core/spec/cli.md)), shared test vectors, the language registry ([`core/langs.json`](core/langs.json)) and the runners (`verify.py`, `sweep.py`, `trace.py`, `log_entry.py`). |
| `langs/<lang>/` | One self-contained implementation per directory, each with its own README. Which ones exist, and which runtimes each is run on, is defined by [`core/langs.json`](core/langs.json). |
| [`metrics/`](metrics/) | Recorded results (conformance runs, sweeps, algorithm traces, changelog) written by the `core/` runners. The dashboard reads these. |
| [`web/`](web/README.md) | The Vite+ / Vue 3 dashboard. Its routes are the files in [`web/src/pages/`](web/src/pages/). |
| [`scripts/`](scripts/) | Helpers to set up runtimes and build every compiled target. |
| [`docs/upgrades.md`](docs/upgrades.md) | Roadmap and history of algorithm upgrades. |
| [`docs/paper-readiness.md`](docs/paper-readiness.md) | Evidence and checklists for preparing a peer-reviewed QSP paper. |
| [`.github/workflows/deploy.yml`](.github/workflows/deploy.yml) | CI: check and build of the dashboard, and its publish to GitHub Pages. |

`core/` is the single source of truth for *what* the algorithm does and *which inputs* it
must handle. Each language stays self-contained in its own directory.

## Adding a new language

Follow the porting checklist in [`core/spec/algorithm.md`](core/spec/algorithm.md#7-porting-checklist):

1. `mkdir -p langs/<lang>`; implement the stages and guards from the spec.
2. Expose the CLI from [`core/spec/cli.md`](core/spec/cli.md) and register it in [`core/langs.json`](core/langs.json).
3. Load [`core/vectors/*.json`](core/vectors/) in the language's unit tests (never copy the data).
4. `python3 core/verify.py --lang <lang> --tier all` must pass (it also reports timings).
5. Add `langs/<lang>/README.md`.

List the registered targets and whether each runs on this machine with
`python3 core/verify.py --list`; check them all with `python3 core/verify.py` (fast tier)
or `python3 core/verify.py --tier all`.

## Metrics & web dashboard

Results are recorded into [`metrics/`](metrics/) (each file is versioned by its own
`schema_version`) and browsed in the dashboard under [`web/`](web/README.md). Which runner
writes which file, and what each run covers by default, is in [`core/README.md`](core/README.md).

**Record a run** (appends one snapshot to `metrics/runs.json`: commit, spec version, machine,
per-target runtime version, pass/xfail/fail counts, per-vector timings and factors):

```bash
python3 core/verify.py --tier all --record --note "<what changed>"
```

**Run the dashboard** (toolchain, routes, data flow and deploy are in [`web/README.md`](web/README.md)):

```bash
cd web
corepack enable && vp install   # first time only
vp dev                          # -> http://localhost:51460
vp run build                    # type-check + static prerender -> web/dist
```

CI ([`deploy.yml`](.github/workflows/deploy.yml)) runs the same `vp check`, `pnpm run data:test`
and `vp run build` steps on every pull request to `main`, and publishes the dashboard to GitHub Pages
(<https://b-meyer.github.io/quadratic-sieve/>) on pushes to `main`.

## Results

Current timings, per-language conformance and parity are on the dashboard, computed from
`metrics/`. They are not copied here because they go stale with every spec change; the
roadmap and history of those changes are in [`docs/upgrades.md`](docs/upgrades.md), and each
language's own README covers its build and tests.
